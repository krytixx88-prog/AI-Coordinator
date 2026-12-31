"""Modèles de données purs (sans dépendance Qt) pour AI Coordinator V0.2."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


class ModuleAvailability:
    """Statut d'intégration d'un module métier dans l'interface."""

    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    DEGRADED = "degraded"


@dataclass(frozen=True)
class ModuleDescriptor:
    """Description honnête de la disponibilité d'un module fonctionnel."""

    module_id: str
    title: str
    availability: str
    summary: str
    reason: str
    expected_contract: str
    owner_scope: str

    @property
    def is_available(self) -> bool:
        return self.availability == ModuleAvailability.AVAILABLE


@dataclass(frozen=True)
class ProjectDiscovery:
    """Informations détectées en lecture seule dans un dossier projet."""

    root_path: str
    name: str
    description: str = ""
    tags: tuple[str, ...] = ()
    git_branch: str | None = None
    git_commit: str | None = None
    git_remote: str | None = None
    config_candidates: tuple[str, ...] = ()   # configurations de l'exécuteur AI Coordinator
    project_configs: tuple[str, ...] = ()     # configurations du projet, jamais utilisées comme telles
    source_count: int = 0
    languages: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()
    discovered: bool = False


PROJECT_KINDS = {"unspecified": "À préciser", "software": "Logiciel / application / mod",
                 "artifact": "Document, tableau ou autre livrable", "operation": "Opération réelle"}


PROJECT_PHASE_LABELS = {
    "artifact": {"vision": "Objectif du livrable", "exigences": "Contenu attendu et critères",
                 "architecture": "Organisation et format", "route": "Étapes à réaliser",
                 "developpement": "Production du livrable", "qualite": "Vérification du résultat", "livraison": "Résultat final"},
    "operation": {"vision": "Résultat attendu", "exigences": "Périmètre et précautions",
                  "architecture": "Moyens et ressources", "route": "Plan d'action",
                  "developpement": "Actions réalisées ou en cours", "qualite": "Mesures et vérifications", "livraison": "Bilan et résultats"},
}


def normalize_project_kind(value) -> str:
    return value if isinstance(value, str) and value in PROJECT_KINDS else "unspecified"


PROJECT_LIFECYCLE = {"active": "En cours", "completed": "Terminé (déclaré)", "archived": "Archivé"}
LIFECYCLE_TRANSITIONS = {"active": {"completed"}, "completed": {"archived", "active"}, "archived": {"active"}}


@dataclass(frozen=True)
class ProjectLifecycleEvent:
    state: str
    at: str
    note: str
    facts: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {"state": self.state, "at": self.at, "note": self.note, "facts": list(self.facts)}


def _lifecycle_events(raw) -> tuple[ProjectLifecycleEvent, ...]:
    if not isinstance(raw, list):
        return ()
    events, state = [], "active"
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get("state"), str) or item["state"] not in LIFECYCLE_TRANSITIONS[state]:
            return ()  # a damaged history does not silently declare the project completed
        when, note = item.get("at"), item.get("note")
        try:
            datetime.fromisoformat(when)
        except (ValueError, TypeError):
            return ()
        if not isinstance(note, str) or not note.strip():
            return ()
        facts = item.get("facts", [])
        if not isinstance(facts, list) or not all(isinstance(f, str) for f in facts):
            return ()
        state = item["state"]
        events.append(ProjectLifecycleEvent(state, when, note, tuple(facts)))
    return tuple(events)


@dataclass(frozen=True)
class ProjectRecord:
    """Projet enregistré localement par son dossier, ou une configuration externe (compatibilité)."""

    project_id: str
    name: str
    config_path: str = ""
    description: str = ""
    owner: str = ""          # conservé pour relire les registres existants, plus affiché
    tags: tuple[str, ...] = ()
    root_path: str = ""
    git_branch: str = ""
    git_commit: str = ""
    git_remote: str = ""
    coordination_id: str = ""   # identifiant du projet dans le Store de cadrage
    created_at: str = ""
    updated_at: str = ""
    kind: str = "unspecified"
    lifecycle: tuple[ProjectLifecycleEvent, ...] = ()

    @property
    def lifecycle_state(self) -> str:
        return self.lifecycle[-1].state if self.lifecycle else "active"

    @property
    def archived(self) -> bool:
        return self.lifecycle_state == "archived"

    @property
    def location(self) -> str:
        """Dossier du projet, ou dossier de la configuration pour un ancien enregistrement."""
        if self.root_path:
            return self.root_path
        return str(Path(self.config_path).parent) if self.config_path else ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "name": self.name,
            "config_path": self.config_path,
            "description": self.description,
            "owner": self.owner,
            "tags": list(self.tags),
            "root_path": self.root_path,
            "git_branch": self.git_branch,
            "git_commit": self.git_commit,
            "git_remote": self.git_remote,
            "coordination_id": self.coordination_id,
            "kind": normalize_project_kind(self.kind),
            "lifecycle": [event.to_dict() for event in self.lifecycle],
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> ProjectRecord:
        tags_raw = raw.get("tags")
        tags = (
            tuple(str(t).strip() for t in tags_raw if str(t).strip())
            if isinstance(tags_raw, list)
            else ()
        )
        return cls(
            project_id=str(raw.get("project_id", "")).strip(),
            name=str(raw.get("name", "")).strip(),
            config_path=str(raw.get("config_path", "")).strip(),
            description=str(raw.get("description", "")).strip(),
            owner=str(raw.get("owner", "")).strip(),
            tags=tags,
            root_path=str(raw.get("root_path", "")).strip(),
            git_branch=str(raw.get("git_branch", "")).strip(),
            git_commit=str(raw.get("git_commit", "")).strip(),
            git_remote=str(raw.get("git_remote", "")).strip(),
            coordination_id=str(raw.get("coordination_id", "")).strip(),
            kind=normalize_project_kind(raw.get("kind")),
            lifecycle=_lifecycle_events(raw.get("lifecycle")),
            created_at=str(raw.get("created_at", "")).strip(),
            updated_at=str(raw.get("updated_at", "")).strip(),
        )


@dataclass(frozen=True)
class ConfigValidationResult:
    """Résultat réel de validation d'un fichier executor.toml."""

    valid: bool
    config_path: str
    error: str | None = None
    repo_path: str | None = None
    remote: str | None = None
    branch: str | None = None
    state_dir: str | None = None
    reports_dir: str | None = None
    command_ids: tuple[str, ...] = ()
    commands_fingerprint: str | None = None
    allowed_repos_count: int = 0
    poll_interval_s: float | None = None
    isolated_from_repo: bool = False
    est_config_projet: bool = False   # TOML du projet, pas de l'exécuteur : découverte seule


@dataclass(frozen=True)
class ReportSummary:
    """Résumé d'un rapport JSON réel produit par ai_coordinator.executor."""

    path: str
    filename: str
    run_id: str
    mode: str
    status: str
    started_at: str | None
    finished_at: str | None
    duration_s: float
    tested_commit: str | None
    active_branch: str | None
    confinement_ok: bool
    cleanup_ok: bool
    concurrent_change_detected: bool
    repo_dirty_after_tests: bool
    command_count: int
    error_count: int
    warning_count: int
    is_latest: bool = False


@dataclass(frozen=True)
class ProjectLiveSnapshot:
    """État en direct d'un projet, lu uniquement depuis la config, Git et les rapports réels."""

    project: ProjectRecord
    validation: ConfigValidationResult
    git_branch: str | None = None
    git_commit: str | None = None
    git_dirty_entries: tuple[str, ...] = ()
    git_error: str | None = None
    last_status: str = "unknown"
    last_tested_commit: str | None = None
    last_finished_at: str | None = None
    last_duration_s: float | None = None
    last_report_path: str | None = None
    in_progress: dict[str, Any] | None = None
    cleanup_failed: bool = False
    cleanup_unconfirmed: bool = False
    suspended: bool = False
    locked: bool = False
    lock_info: dict[str, Any] | None = None
    state_warning: str | None = None
    report_count: int = 0

    @property
    def executor_available(self) -> bool:
        """L'exécuteur peut tourner : un TOML est enregistré et valide."""
        return bool(self.project.config_path) and bool(self.validation.valid)

    @property
    def project_usable(self) -> bool:
        """Le projet reste utilisable pour la découverte et l'analyse."""
        return bool(self.project.root_path or self.project.config_path)

    @property
    def display_status(self) -> str:
        if not self.project.config_path or self.validation.est_config_projet:
            # Pas de TOML d'exécuteur : découverte et analyse restent possibles,
            # ce n'est pas une configuration invalide.
            return "discovery_only"
        if not self.validation.valid:
            return "config_error"
        if self.suspended:
            return "cleanup_suspended"
        if self.locked:
            return "running"
        return self.last_status or "unknown"


@dataclass(frozen=True)
class ExecutorActionResult:
    """Résultat d'une action explicite déclenchée sur ai_coordinator.executor."""

    ok: bool
    action: str
    status: str
    exit_code: int
    message: str
    report_path: str | None = None
    report: dict[str, Any] | None = None
    errors: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class DashboardSummary:
    """Indicateurs globaux calculés exclusivement à partir des données réelles."""

    total_projects: int
    valid_configs: int
    passed_projects: int
    failed_or_alert_projects: int
    suspended_projects: int
    locked_projects: int
    total_reports: int
    available_modules: int
    unavailable_modules: int
    snapshots: tuple[ProjectLiveSnapshot, ...] = field(default_factory=tuple)


# ---------------------------------------------------------------------------
# Modèles V0.3 : distinction préparation technique / avancement métier
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TechnicalReadinessSummary:
    """Préparation technique vérifiable localement (exécuteur + Git + configuration)."""

    analyzed: bool
    completed_steps: int
    total_steps: int
    percent: int | None
    label: str
    steps: tuple[tuple[str, bool], ...] = ()
    # Vérifications qui exigent un exécuteur configuré, gardées à part.
    executor_configured: bool = True
    executor_steps: tuple[tuple[str, bool], ...] = ()


@dataclass(frozen=True)
class BusinessProgressSummary:
    """Avancement métier (distinct de la préparation technique ; jamais fictif)."""

    available: bool
    percent: int | None
    label: str
    detail: str


@dataclass(frozen=True)
class PriorityItem:
    """Priorité déduite des données réelles du projet sélectionné."""

    level: str  # "high" | "medium" | "low" | "info"
    title: str
    detail: str
    target_view: str
    action_id: str | None = None


@dataclass(frozen=True)
class BlockerItem:
    """Blocage réel constaté sur le projet sélectionné."""

    blocker_id: str
    title: str
    detail: str
    target_view: str
    requires_explicit_confirmation: bool = False


@dataclass(frozen=True)
class ContextualSuggestion:
    """Action ou lecture suggérée à partir de l'état réel du projet."""

    suggestion_id: str
    title: str
    reason: str
    target_view: str
    action_id: str | None = None
    tone: str = "neutral"


@dataclass(frozen=True)
class IntentDraftResult:
    """Retour explicite lors de l'enregistrement d'une intention utilisateur."""

    saved: bool
    delivered: bool
    message: str
    draft_text: str


@dataclass(frozen=True)
class ProjectHomeSummary:
    """Synthèse V0.3 centrée sur le projet actif avec divulgation progressive."""

    snapshot: ProjectLiveSnapshot | None
    technical_readiness: TechnicalReadinessSummary
    business_progress: BusinessProgressSummary
    workstreams_headline: str
    workstreams_detail: str
    workstreams_available: bool
    agents_headline: str
    agents_detail: str
    agents_available: bool
    priorities: tuple[PriorityItem, ...]
    blockers: tuple[BlockerItem, ...]
    blockers_analyzed: bool
    blockers_empty_message: str
    suggestions: tuple[ContextualSuggestion, ...]
    saved_intent_draft: str
    scoping_available: bool
    technical_details: dict[str, str]
    all_projects_count: int = 0
