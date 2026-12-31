"""Couche ViewModel V0.2 (logique de présentation pure, sans dépendance Qt)."""

from __future__ import annotations

from pathlib import Path
import threading
from typing import Any

from .models import (
    ConfigValidationResult,
    DashboardSummary,
    ExecutorActionResult,
    IntentDraftResult,
    ModuleDescriptor,
    ProjectDiscovery,
    ProjectHomeSummary,
    ProjectLiveSnapshot,
    ProjectRecord,
    ReportSummary,
)
from .services.executor_adapter import ExecutorAdapter
from .services.project_discovery import discover_project
from .services.home_insights import build_project_home_summary
from .services.module_registry import ModuleRegistry
from .services.project_store import ProjectStore, ProjectStoreError

_ALERT_STATUSES = frozenset(
    {
        "failed",
        "error",
        "config_error",
        "concurrent_change",
        "interrupted",
        "cleanup_failed",
        "cleanup_suspended",
    }
)


class CoordinatorViewModel:
    """Orchestre les services métier pour les 6 vues PySide6 (100 % testable sans Qt)."""

    def __init__(
        self,
        *,
        project_store: ProjectStore,
        executor_adapter: ExecutorAdapter | None = None,
        module_registry: ModuleRegistry | None = None,
        coordinator_store=None,
        coordination=None,
    ) -> None:
        self.project_store = project_store
        self.coordinator_store = coordinator_store
        self.coordination = coordination
        self.executor_adapter = executor_adapter or ExecutorAdapter()
        self.module_registry = module_registry or ModuleRegistry(
            executor_available=self.executor_adapter.is_available(),
            scoping_available=coordinator_store is not None,
        )
        self._active_project_id: str | None = self.project_store.get_last_selected_project_id()
        self._last_store_warning: str | None = None

    @property
    def last_store_warning(self) -> str | None:
        return self._last_store_warning

    @property
    def active_project_id(self) -> str | None:
        return self._active_project_id

    def set_active_project(self, project_id: str | None) -> None:
        with self.project_store.locked():
            if project_id and any(r.project_id == project_id and r.archived for r in self.project_store.load()[0]):
                return  # archive selectable only through explicit reopening
            self._active_project_id = project_id
            self.project_store.set_last_selected_project_id(project_id)

    def list_modules(self) -> tuple[ModuleDescriptor, ...]:
        return self.module_registry.list_modules()

    def get_module(self, module_id: str) -> ModuleDescriptor:
        return self.module_registry.get(module_id)

    def list_projects(self) -> list[ProjectRecord]:
        with self.project_store.locked():
            records, warn = self.project_store.load()
            self._last_store_warning = warn
            if warn:
                # Une lecture impossible ne prouve ni suppression ni archivage.
                return records
            selectable = [r for r in records if not r.archived]
            if not selectable:
                self._active_project_id = None
                return records
            if self._active_project_id is None:
                remembered = self.project_store.get_last_selected_project_id()
                if remembered and any(r.project_id == remembered for r in selectable):
                    self._active_project_id = remembered
                else:
                    self._active_project_id = selectable[0].project_id
            elif all(r.project_id != self._active_project_id for r in selectable):
                self._active_project_id = selectable[0].project_id
            return records

    def get_active_project(self) -> ProjectRecord | None:
        with self.project_store.locked():
            records = self.list_projects()
            for rec in records:
                if rec.project_id == self._active_project_id:
                    return rec
            return None

    def validate_config_path(self, config_path: str | Path) -> ConfigValidationResult:
        return self.executor_adapter.validate_config(config_path)

    def discover_project(self, folder: str | Path) -> ProjectDiscovery:
        """Découverte en lecture seule d'un dossier, avant tout enregistrement."""
        return discover_project(folder)

    def add_project(
        self,
        *,
        name: str,
        root_path: str = "",
        config_path: str = "",
        description: str = "",
        owner: str = "",
        tags: tuple[str, ...] = (),
        git_branch: str = "",
        git_commit: str = "",
        git_remote: str = "",
        kind: str | None = None,
    ) -> ProjectRecord:
        with self.project_store.locked():
            rec = self.project_store.add_project(
                name=name,
                root_path=root_path,
                config_path=config_path,
                description=description,
                owner=owner,
                tags=tags,
                git_branch=git_branch,
                git_commit=git_commit,
                git_remote=git_remote,
                kind=kind,
            )
            self._active_project_id = rec.project_id
            return rec

    def update_project(
        self,
        project_id: str,
        *,
        name: str,
        root_path: str = "",
        config_path: str = "",
        description: str = "",
        owner: str = "",
        tags: tuple[str, ...] = (),
        git_branch: str = "",
        git_commit: str = "",
        git_remote: str = "",
        kind: str | None = None,
    ) -> ProjectRecord:
        self.require_active_lifecycle(project_id)
        return self.project_store.update_project(
            project_id,
            name=name,
            root_path=root_path,
            config_path=config_path,
            description=description,
            owner=owner,
            tags=tags,
            git_branch=git_branch,
            git_commit=git_commit,
            git_remote=git_remote,
            kind=kind,
        )

    def remove_project(self, project_id: str) -> None:
        with self.project_store.locked():
            self.project_store.remove_project(project_id)
            remaining = [r for r in self.list_projects() if not r.archived]
            self._active_project_id = remaining[0].project_id if remaining else None

    def lifecycle_context(self, project_id: str) -> tuple[str, ...]:
        """No new IA call. Completed is a user's declaration, not a proof of 100% completion."""
        rec = self._projet(project_id)
        if not self.coordination or not rec.coordination_id:
            return ("Aucune qualification de mission enregistrée pour ce projet.",)
        from method import ACTIVE, PAST, ACCEPTE, plus_tard
        service = self.coordination
        runs = service.runs.runs(rec.coordination_id)
        if any(run["state"] in ACTIVE for run in runs):
            raise ProjectStoreError("Des missions sont encore actives, suspendues ou en attente. Résolvez-les avant de terminer le projet.")
        if any(service.planned_control(run["id"]) for run in runs):
            raise ProjectStoreError("Un contrôle complémentaire est encore prévu ou en cours. Terminez-le ou annulez-le avant la clôture.")
        proposals = service.store.framings(rec.coordination_id)
        if proposals and proposals[-1]["decision"] is None:
            raise ProjectStoreError("Une proposition attend encore une décision. Traitez-la avant de terminer le projet.")
        ref = service.method(rec.coordination_id, runs=runs, affichage=True)
        route = [item for item in ref["items"] if item["phase"] == "route" and item["state"] != "retiré"]
        parents = {item.get("parent") for item in route if item.get("parent")}
        later = plus_tard(ref["items"])
        leaves = [item for item in route if item["id"] not in parents and item["id"] not in later]
        done = sum(item["state"] in (PAST, ACCEPTE, "terminé") for item in leaves)
        pending = sum(run["state"] == "delivered" and service._dans_le_projet(run) is not True and not service.analyse_seule(run) for run in runs)
        facts = [f"{done}/{len(leaves)} étapes répertoriées de la version courante annoncées réalisées ou acceptées ; {len(leaves)-done} restantes.",
                 f"{pending} livraison(s) dont la présence dans le projet reste à vérifier ou intégrer.",
                 "Ces compteurs ne prouvent pas à eux seuls la conformité ou l'exhaustivité."]
        return tuple(facts)

    def transition_lifecycle(self, project_id: str, state: str, note: str) -> ProjectRecord:
        facts = self.lifecycle_context(project_id) if state in ("completed", "archived") else ()
        with self.project_store.locked():
            record = self.project_store.transition_lifecycle(project_id, state, note, facts=facts)
            if state == "active":
                self.set_active_project(project_id)
            else:
                self.list_projects()  # archive switches active selection safely
            return record

    def require_active_lifecycle(self, project_id: str) -> None:
        if self._projet(project_id).lifecycle_state != "active":
            raise ProjectStoreError("Ce projet est terminé ou archivé. Rouvrez-le pour une évolution.")

    def require_run_lifecycle(self, run_id: str) -> None:
        if self.coordination is None:
            return
        run = self.coordination.runs.run(run_id)
        owners = [p for p in self.list_projects() if p.coordination_id and p.coordination_id == run.get("project_id")]
        if owners and all(p.lifecycle_state != "active" for p in owners):
            raise ProjectStoreError("Projet terminé ou archivé. Rouvrez-le avant de modifier cette mission.")

    def refresh_dashboard(self) -> DashboardSummary:
        records = self.list_projects()
        snapshots: list[ProjectLiveSnapshot] = []
        valid_configs = 0
        passed_projects = 0
        failed_or_alert = 0
        suspended_projects = 0
        locked_projects = 0
        total_reports = 0

        for rec in records:
            if rec.archived:
                snapshots.append(ProjectLiveSnapshot(project=rec, validation=ConfigValidationResult(
                    valid=False, config_path=rec.config_path, error="Projet archivé : aucune lecture du dossier.")))
                continue
            snap = self.executor_adapter.inspect_project(rec)
            snapshots.append(snap)
            if snap.validation.valid:
                valid_configs += 1
            if snap.suspended:
                suspended_projects += 1
            if snap.locked:
                locked_projects += 1
            status = snap.display_status
            if status == "passed":
                passed_projects += 1
            elif status in _ALERT_STATUSES:
                failed_or_alert += 1
            total_reports += snap.report_count

        modules = self.list_modules()
        available_count = sum(1 for m in modules if m.is_available)
        unavailable_count = len(modules) - available_count

        return DashboardSummary(
            total_projects=sum(not r.archived for r in records),
            valid_configs=valid_configs,
            passed_projects=passed_projects,
            failed_or_alert_projects=failed_or_alert,
            suspended_projects=suspended_projects,
            locked_projects=locked_projects,
            total_reports=total_reports,
            available_modules=available_count,
            unavailable_modules=unavailable_count,
            snapshots=tuple(snapshots),
        )

    def build_home_summary(
        self,
        dashboard: DashboardSummary | None = None,
    ) -> ProjectHomeSummary:
        summary = dashboard if dashboard is not None else self.refresh_dashboard()
        active_id = self._active_project_id
        snap: ProjectLiveSnapshot | None = None
        # L'inventaire lu peut être plus ancien que la sélection. Celle-ci
        # appartient au registre des projets, pas à un résultat de lecture.
        if summary.snapshots:
            for item in summary.snapshots:
                if item.project.project_id == active_id:
                    snap = item
                    break
        draft = self.project_store.get_intent_draft(snap.project.project_id if snap else None)
        return build_project_home_summary(
            snap,
            executor_available=self.module_registry.executor_available,
            scoping_available=self.get_module("scoping").is_available,
            agents_available=self.get_module("agents").is_available,
            saved_intent_draft=draft,
            all_projects_count=summary.total_projects,
        )

    # ------------------------------------------------------- cadrage et missions

    def _projet(self, project_id: str) -> ProjectRecord:
        for rec in self.list_projects():
            if rec.project_id == project_id:
                return rec
        raise ValueError(f"Projet introuvable : {project_id}")

    def _store_cadrage(self):
        if self.coordinator_store is None:
            raise RuntimeError("Le registre de cadrage n'est pas disponible.")
        return self.coordinator_store

    def coordination_project_id(self, project_id: str) -> str:
        """Identifiant du projet dans le Store de cadrage, créé une fois si absent.

        Le Store reste la source de vérité : le registre GUI ne garde que cet
        identifiant. Aucune mission n'est créée ici.
        """
        rec = self._projet(project_id)
        if rec.coordination_id:
            return rec.coordination_id
        store = self._store_cadrage()
        identifiant = None
        if rec.git_remote:
            with store.transaction() as db:
                row = db.execute('SELECT id FROM projects WHERE repository=? '
                                 'ORDER BY rowid LIMIT 1', (rec.git_remote,)).fetchone()
            identifiant = row[0] if row else None
        if identifiant is None:
            identifiant = store.add_project(
                rec.name, rec.git_remote or rec.root_path or rec.name,
                rec.git_branch or 'developpement')
        self.project_store.set_coordination_id(project_id, identifiant)
        return identifiant

    def sources_cadrage(self, project_id: str, *, paths=None, max_chars: int = 30000):
        """Lis les sources réelles du projet (objets Git du HEAD), sans le modifier."""
        rec = self._projet(project_id)
        if not rec.root_path:
            raise ValueError("Aucun dossier de projet enregistré pour ce projet.")
        from framing_sources import collect_sources

        # paths=None : sélection générique des documents du projet, routage et
        # priorités d'abord, sans dépendre de la structure documentaire d'un projet.
        return collect_sources(rec.root_path, paths, max_chars=max_chars)

    def fournisseur_cadrage(self):
        """Fournisseur IA existant, configuré par l'environnement (aucun secret en clair)."""
        from ai_provider import provider_from_env

        return provider_from_env()

    def generer_cadrage(self, project_id: str, idea: str, sources: dict,
                        missing_sources: list, *, provider=None, repair: bool = True,
                        parent_id: str | None = None) -> str:
        """Génère un brouillon de cadrage via framing.py ; aucune mission créée."""
        store = self._store_cadrage()
        self.require_active_lifecycle(project_id)
        coordination_id = self.coordination_project_id(project_id)
        provider = provider if provider is not None else self.fournisseur_cadrage()
        from framing import analyze

        return analyze(store, coordination_id, idea, sources, missing_sources,
                       provider, parent_id=parent_id, repair=repair)

    def poursuivre_cadrage(self, project_id: str, message: str,
                           parent_id: str | None = None, *, choix_gratuit=None) -> str:
        """Première demande, ou réponse à la proposition ``parent_id``.

        La réponse est enregistrée avant l'appel à l'IA : un échec ne la perd pas, et un
        nouvel envoi reprend la même proposition.
        """
        if self.coordination is None:
            raise RuntimeError("La coordination n'est pas disponible.")
        self.require_active_lifecycle(project_id)
        rec = self._projet(project_id)
        if not rec.root_path:
            raise ValueError("Aucun dossier de projet enregistré pour ce projet.")
        coordination_id = self.coordination_project_id(project_id)
        idea = message
        if parent_id is not None:
            store = self._store_cadrage()
            parent = next(f for f in store.framings(coordination_id) if f["id"] == parent_id)
            idea = parent["idea"]
            if parent["decision"] is None:
                store.decide_framing(parent_id, "correction", "Utilisateur", message)
            elif parent["reason"] != message:
                store.amend_correction(parent_id, message)
        options = {"choix_gratuit": (message, choix_gratuit)} if choix_gratuit is not None else {}
        if rec.kind != "unspecified":
            options["project_kind"] = rec.kind
        return self.coordination.reflect(coordination_id, rec.root_path, idea, parent_id, **options)

    def cadrages(self, project_id: str) -> list:
        """Brouillons de cadrage du projet, du plus ancien au plus récent."""
        rec = self._projet(project_id)
        if not rec.coordination_id:
            return []
        return self._store_cadrage().framings(rec.coordination_id)

    def decider_cadrage(self, framing_id: str, decision: str, *,
                        acteur: str = "Joueur", raison: str) -> None:
        return self._store_cadrage().decide_framing(framing_id, decision, acteur, raison)

    def creer_missions_cadrage(self, framing_id: str) -> list[str]:
        """Crée les missions en attente d'un cadrage approuvé, une seule fois."""
        store = self._store_cadrage()
        for project in self.list_projects():
            if project.lifecycle_state != "active" and project.coordination_id:
                if any(f["id"] == framing_id for f in store.framings(project.coordination_id)):
                    self.require_active_lifecycle(project.project_id)
        return store.create_framing_missions(framing_id)

    def save_intent_draft(self, project_id: str | None, text: str) -> IntentDraftResult:
        cleaned = text.strip()
        try:
            self.project_store.save_intent_draft(project_id, cleaned)
        except ProjectStoreError as exc:
            return IntentDraftResult(saved=False, delivered=False, message=str(exc), draft_text=cleaned)
        if not cleaned:
            return IntentDraftResult(
                saved=True,
                delivered=False,
                message="Brouillon effacé.",
                draft_text="",
            )
        scoping_ok = self.get_module("scoping").is_available
        if scoping_ok:
            msg = "Intention enregistrée localement. Envoyez-la depuis Projet pour la traiter."
        else:
            msg = (
                "Intention enregistrée localement en brouillon. "
                "Le module de cadrage intelligent n'étant pas encore raccordé, "
                "elle n'a été transmise à aucun agent."
            )
        return IntentDraftResult(
            saved=True,
            delivered=False,
            message=msg,
            draft_text=cleaned,
        )

    def list_reports_for_project(self, project_id: str | None) -> tuple[ReportSummary, ...]:
        if not project_id:
            return ()
        for rec in self.list_projects():
            if rec.project_id == project_id:
                if not rec.config_path:
                    return ()
                validation = self.executor_adapter.validate_config(rec.config_path)
                if not validation.valid or not validation.reports_dir:
                    return ()
                return self.executor_adapter.list_reports(validation.reports_dir)
        return ()

    def read_report_detail(self, report_path: str | Path) -> dict[str, Any]:
        return self.executor_adapter.read_report(report_path)

    def run_executor_action(
        self,
        project_id: str,
        *,
        action: str,
        stop_event: threading.Event | None = None,
    ) -> ExecutorActionResult:
        for rec in self.list_projects():
            if rec.project_id == project_id:
                if rec.lifecycle_state != "active":
                    return ExecutorActionResult(ok=False, action=action, status="error", exit_code=1,
                                                message="Rouvrez ce projet pour une évolution.", errors=("Projet terminé ou archivé.",))
                if not rec.config_path:
                    return ExecutorActionResult(
                        ok=False, action=action, status="config_error", exit_code=1,
                        message="Aucune configuration TOML enregistrée pour ce projet.",
                        errors=("Ajoutez un fichier de configuration de l'exécuteur.",),
                    )
                return self.executor_adapter.run_action(
                    rec.config_path,
                    action=action,
                    stop_event=stop_event,
                )
        return ExecutorActionResult(
            ok=False,
            action=action,
            status="error",
            exit_code=1,
            message=f"Projet introuvable : {project_id}",
            errors=("Projet introuvable.",),
        )
