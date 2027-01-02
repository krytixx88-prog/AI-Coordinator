"""Fenêtre principale : navigation permanente et projet actif commun à tous les écrans."""

from __future__ import annotations

import os
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

import telemetrie

from . import __version__
from .hints import explain
from .models import DashboardSummary
from .theme import PALETTE
from .viewmodels import CoordinatorViewModel
from .views.agents_view import AgentsView
from .views.catalog_view import CatalogView
from .views.dashboard_view import DashboardView
from .views.missions_view import ACTIVE, MissionsView
from .views.projects_view import ProjectsView
from .views.quality_view import QualityView
from .views.scoping_view import ScopingView
from .views.settings_view import SettingsView
from .views.structure_view import StructureView
from .views.workspace_dialogs import CleanupDialog, InspectionDialog, PCDiagnosticDialog
from .widgets.add_project import AddProjectDialog
from .widgets.graphite_canvas import GraphiteCanvas
from .widgets.icons import icon
from .widgets.sidebar import PARENTS, Header, Sidebar
from .workers import TaskRunner

# Écrans secondaires : leur nom, dans la barre du haut, à côté du retour.
SUB_PAGES: dict[str, str] = {"projects": "Changer de projet", "scoping": "Demande", "quality": "Vérifications"}


class MainWindow(QMainWindow):
    def __init__(self, viewmodel: CoordinatorViewModel, *, preview: bool = False) -> None:
        super().__init__()
        self._vm = viewmodel
        self._preview = preview
        self._page = "dashboard"
        self._quality_parent = "settings"
        self._seen: object = None
        self._workspace: tuple[str, dict | None] = ("", None)
        self._latest_summary: DashboardSummary | None = None
        self._updating_combo = False

        self.setWindowTitle("AI Coordinator")
        self.resize(1240, 800)
        self.setMinimumSize(960, 640)

        # Surface centrale à texture graphite minérale non répétitive (1bde5aa),
        # rétablie : aucune couleur pleine ne doit masquer le fond peint.
        central = GraphiteCanvas()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        revision = os.environ.get("AIC_DEV_REVISION", "")[:12] if self._preview else ""
        suffix = (" · APERÇU DEV " + revision).rstrip() if self._preview else ""
        root.addWidget(Header(__version__ + suffix))
        outer = QHBoxLayout()
        outer.setSpacing(0)
        root.addLayout(outer, 1)

        self.sidebar = Sidebar()
        self.sidebar.page_selected.connect(self.navigate_to)
        outer.addWidget(self.sidebar)

        content_col = QVBoxLayout()
        content_col.setContentsMargins(0, 0, 0, 0)
        content_col.setSpacing(0)

        # Retour, seulement sur les écrans ouverts depuis un autre
        self.top_bar = QFrame()
        self.top_bar.setObjectName("TopBar")
        tb = QHBoxLayout(self.top_bar)
        tb.setContentsMargins(16, 12, 24, 0)
        self.back_btn = QPushButton()
        self.back_btn.setObjectName("GhostButton")
        self.back_btn.setIcon(icon("retour", PALETTE["text_secondary"], 14))
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.clicked.connect(lambda: self.navigate_to(self._quality_parent if self._page == "quality" else PARENTS[self._page]))
        tb.addWidget(self.back_btn)
        tb.addStretch()
        content_col.addWidget(self.top_bar)

        self.stack = QStackedWidget()
        self.dashboard_view = DashboardView()
        self.project_combo = self.dashboard_view.project_combo
        self.project_combo.currentIndexChanged.connect(self._on_project_combo_changed)
        self.dashboard_view.refresh_btn.clicked.connect(self._reread)
        self.projects_view = ProjectsView(self._vm)
        self.quality_view = QualityView(self._vm)
        self.scoping_view = ScopingView(self._vm)
        self.agents_view = AgentsView(self._vm)
        self.missions_view = MissionsView(self._vm)
        self.catalog_view = CatalogView(self._vm, preview=self._preview)
        self.structure_view = StructureView()
        self.settings_view = SettingsView(self._vm)

        self._pages: dict[str, QWidget] = {
            "dashboard": self.dashboard_view,
            "projects": self.projects_view,
            "quality": self.quality_view,
            "scoping": self.scoping_view,
            "missions": self.missions_view,
            "agents": self.agents_view,
            "catalog": self.catalog_view,
            "structure": self.structure_view,
            "settings": self.settings_view,
        }
        for page in self._pages.values():
            self.stack.addWidget(page)

        for view in (self.dashboard_view, self.structure_view):
            view.navigate_requested.connect(self._open_page)
        self.dashboard_view.suggestion_triggered.connect(self._on_suggestion_triggered)
        self.dashboard_view.next_step_requested.connect(self._open_next_step)
        self.dashboard_view.request_submitted.connect(self._submit)
        self.dashboard_view.draft_changed.connect(self._vm.save_intent_draft)
        for view in (self.dashboard_view, self.projects_view):
            view.add_requested.connect(self._add_project)
        self.projects_view.project_opened.connect(self._open_project)
        self.catalog_view.request_prepared.connect(self._prepare_text)
        self.dashboard_view.pc_diagnostic_requested.connect(self._open_pc_diagnostic)
        # Les cartes Projet ouvrent des outils opérationnels. Dans Structure,
        # une action contextualisée prépare une demande modifiable de développement.
        self.dashboard_view.action_requested.connect(lambda aid, idea='': self._prepare_action(aid, idea, auto_launch=True))
        self.structure_view.action_requested.connect(lambda aid, idea='': self._prepare_action(aid, idea, auto_launch=False))
        self.missions_view.analysis_requested.connect(self._preparer_resultat_analyse)
        for view in (self.dashboard_view, self.structure_view):
            view.mission_requested.connect(self._open_mission)
        self.structure_view.reference_requested.connect(self._open_reference)
        self.structure_view.lecon_toggled.connect(self._toggle_lecon)
        for view in (self.dashboard_view, self.scoping_view):
            view.tools_requested.connect(lambda: self.navigate_to("catalog"))
            view.cleanup_requested.connect(self._open_cleanup)

        # Reprise après le retour du forfait : lue une fois par minute, hors de l'interface.
        self._resume_runner, self._read_runner, self._read_again = TaskRunner(self), TaskRunner(self), False
        self._read_stamp, self._read_at = None, time.monotonic()   # rien de lu encore
        self._closed = False
        self._resume_timer = QTimer(self)
        self._resume_timer.setInterval(60_000)
        self._resume_timer.timeout.connect(self._resume_due)
        self._start_resume_timer()
        # Projet et Structure suivent une mission en cours sans relire le dossier à chaque fois.
        self._watch_timer = QTimer(self)
        self._watch_timer.setInterval(3_000)
        self._watch_timer.timeout.connect(self._watch)
        if self._vm.coordination is not None:
            self._watch_timer.start()

        self.scoping_view.demande_changed.connect(self._follow_request)
        self.scoping_view.mission_started.connect(self._open_mission)
        self.scoping_view.reference_validated.connect(lambda: self.navigate_to("structure"))
        self.projects_view.projects_changed.connect(self.refresh_all)
        self.projects_view.open_quality_requested.connect(self._open_quality_for_project)
        self.quality_view.refresh_requested.connect(self._reread)

        content_col.addWidget(self.stack, 1)
        outer.addLayout(content_col, 1)

        status_bar = QStatusBar()
        self.setStatusBar(status_bar)
        status_bar.setSizeGripEnabled(False)
        status_bar.messageChanged.connect(lambda text: status_bar.setVisible(bool(text)))
        status_bar.hide()  # seulement quand il y a quelque chose à dire

        # L'interface devait répondre toutes les demi-secondes : un retard est un gel réel, ou une mise en veille du PC.
        self._beat, self._beat_timer = time.monotonic(), QTimer(self)
        self._beat_timer.setInterval(500)
        self._beat_timer.timeout.connect(self._listen)
        self._beat_timer.start()

        self.navigate_to("dashboard")
        self.refresh_all()
        explain(self)

    def _start_resume_timer(self) -> None:
        if self._vm.coordination is not None and not self._preview:
            self._resume_timer.start()

    def _listen(self) -> None:
        now = time.monotonic()
        late, self._beat = now - self._beat - 0.5, now
        if 0.3 < late < 60:
            telemetrie.note("interface_lente", page=self._page, retard_s=round(late, 2))

    def navigate_to(self, page_key: str) -> None:
        if page_key == "quality":
            self.quality_view.montrer_contexte("")
        widget = self._pages.get(page_key)
        if widget is None:
            return
        if self._page == "dashboard" and page_key != "dashboard":
            self.dashboard_view.keep_draft()
        if page_key == "quality" and self._page != "quality":
            self._quality_parent = self._page if self._page in ("dashboard", "structure", "projects", "settings") else "settings"
        self._page = page_key
        telemetrie.note("page", page=page_key)
        self.stack.setCurrentWidget(widget)
        self.sidebar.set_active_page(self._quality_parent if page_key == "quality" else page_key)
        if page_key in ("dashboard", "structure") and self._latest_summary is not None:
            self._update_workspace(reread=False)
        self.top_bar.setVisible(page_key in SUB_PAGES)
        if page_key in SUB_PAGES:
            parent_key = self._quality_parent if page_key == "quality" else PARENTS[page_key]
            parent = {"dashboard": "Projet", "structure": "Structure", "projects": "Changer de projet",
                      "settings": "Paramètres"}[parent_key]
            self.back_btn.setText(f"  {parent}  /  {SUB_PAGES[page_key]}")

    def _on_suggestion_triggered(self, target_view: str, action_id: str) -> None:
        self.navigate_to(target_view)

    def _open_next_step(self) -> None:
        self.navigate_to("structure")
        self.structure_view.voir_prochaine()

    def _open_page(self, page_key: str) -> None:
        if page_key == "scoping":  # « Ouvrir la proposition », même après « Nouvelle demande »
            self.scoping_view.rouvrir()
        self.navigate_to(page_key)

    def _lifecycle_allows_work(self) -> bool:
        project = self._vm.get_active_project()
        if project is not None and project.lifecycle_state != "active":
            self.statusBar().showMessage("Projet terminé : rouvrez-le dans Gérer pour une évolution.", 6000)
            self.navigate_to("projects")
            return False
        return True

    def _submit(self, text: str) -> None:
        if not self._lifecycle_allows_work():
            return
        self.navigate_to("scoping")
        if self.scoping_view.soumettre(text, self.dashboard_view.politique.choix()):
            self.dashboard_view.set_draft("")
            self.dashboard_view.politique.oublier()
            self.dashboard_view.politique.lire("")

    def _prepare_text(self, text: str) -> None:
        if not self._lifecycle_allows_work():
            return
        self.navigate_to("scoping")
        self.scoping_view.preparer_texte(text)

    def _prepare_action(self, action_id: str, idea: str = "", *, auto_launch: bool = False) -> None:
        from workspace import ACTIONS

        if action_id == "reprise":
            if not self._lifecycle_allows_work():
                return
            project = self._vm.get_active_project()
            root, data = self._workspace
            # A local recovery is useful only when it actually contains document clues.
            # Never send the Structure button back to the same empty view.
            if project and root == project.root_path and data and (data.get("structure") or {}).get("document_tree"):
                self.navigate_to("structure")
                self._reread()
                return
            # Otherwise prepare the editable proposal; no AI request is sent yet.
        if action_id == "reprise_detail":
            action_id = "reprise"
        if action_id == "tests" and not auto_launch:
            # Depuis Structure : action directe, sans mission ni appel IA. On garde l'étape
            # et on dit que la suite du projet ne qualifie pas l'étape à elle seule.
            project = self._vm.get_active_project()
            if project is None or not self._lifecycle_allows_work():
                return
            self._open_quality_for_project(project.project_id)
            etape = idea.strip() or "Étape sélectionnée dans Structure."
            self.quality_view.montrer_contexte(
                f"{etape}\nTests du projet : preuve du chantier non établie par ces seuls résultats.")
            return
        choix = self.dashboard_view.politique.choix()
        # Un outil rapide n'appelle jamais le parcours de cadrage à sa place.
        # L'alternative explicite ou une action Structure prépare une demande.
        if not (auto_launch and any(action.id == action_id for action in ACTIONS)):
            if not self._lifecycle_allows_work():
                return
            self.navigate_to("scoping")
            self.scoping_view.preparer(action_id, idea, auto_launch=False, politique=choix)
            return
        project = self._vm.get_active_project()
        service = self._vm.coordination
        if project is None or service is None:
            return
        if action_id == "tests":
            self._open_quality_for_project(project.project_id)
        elif action_id == "nettoyage":
            self._open_cleanup()
        elif action_id == "outils":
            self.navigate_to("catalog")
        else:
            cid = self._vm.coordination_project_id(project.project_id)
            root = str(project.root_path or project.location or "")
            InspectionDialog(service, cid, root, project.name, action_id, choix, self,
                             scope_valid=self._quick_scope(project),
                             **({"operation": True} if getattr(project, "kind", "unspecified") == "operation" else {})).exec()

    def _preparer_resultat_analyse(self, run_id: str) -> None:
        service, project = self._vm.coordination, self._vm.get_active_project()
        if service is None or project is None:
            return
        run = service.runs.run(run_id)
        if run is None or run["project_id"] != project.coordination_id or not service.analyse_seule(run):
            return
        resultats = service.resultats_analyse(run)
        if not resultats:
            return
        texte = "\n\n".join(f"{r['titre']}\n{r['texte']}" for r in resultats)
        if len(texte) > 6000:
            texte = texte[:6000] + "\n[Extrait incomplet : consulter le rapport entier avant validation.]"
        contexte = f"Mission {run_id}, version {run['head_sha']} (constats à vérifier) :\n{texte}"
        self._prepare_action("resultat_analyse", contexte, auto_launch=False)

    def _add_project(self, mode: str = "") -> None:
        dialog = AddProjectDialog(self._vm, mode, self)
        if not dialog.exec():
            return
        self._vm.set_active_project(self._vm.active_project_id)
        self.refresh_all()
        self.navigate_to("dashboard")
        if dialog.action:
            self._prepare_action(dialog.action, dialog.idea)

    def _open_project(self, project_id: str | None, *, stay: bool = False) -> None:
        self.dashboard_view.keep_draft()
        self._vm.set_active_project(str(project_id) if project_id else None)
        self.catalog_view.refresh()  # invalider immédiatement tout résultat du précédent projet
        self._sync_project_combo()
        self._montrer_puis_relire()
        if not stay:
            self.navigate_to("dashboard")

    def _open_reference(self) -> None:
        project = self._vm.get_active_project()
        path = self._vm.coordination.export_method(project.coordination_id, project.name)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _toggle_lecon(self, cle: str, retirer: bool) -> None:
        """« Ne plus transmettre » ou « Transmettre à nouveau » ; un enregistrement refusé est dit, rien n'est supposé fait."""
        service, project = self._vm.coordination, self._vm.get_active_project()
        if service is None or project is None or not project.coordination_id:
            return
        try:
            service.retirer_lecon(project.coordination_id, cle, retirer)
        except (OSError, ValueError) as exc:
            self.statusBar().showMessage(f"Choix non enregistré : {exc}")
            return
        self.statusBar().showMessage(self._lecon_dite(service.lecons(project.coordination_id), cle, retirer), 4000)
        self._update_workspace(reread=False)

    @staticmethod
    def _lecon_dite(lu: dict, cle: str, retirer: bool) -> str:
        """Confirmation tirée de ce que le service transmet vraiment (``transmis``), comme l'état affiché dans Structure."""
        if retirer:
            return "Ce constat ne sera plus transmis."
        if cle in lu.get("transmis", ()):
            return "Ce constat sera de nouveau transmis."
        etat = next((x["etat"] for x in lu.get("lecons", []) if x["cle"] == cle), None)
        pourquoi = ("les retraits n'ont pas pu être lus" if lu.get("erreur") else
                    "il est absent des dernières missions terminées" if etat == "ancien" else
                    "le bloc des constats répétés, de longueur limitée, est déjà plein" if etat == "actif" else
                    "il ne fait plus partie des constats répétés retenus")
        return f"Retrait annulé, mais ce constat n'est pas transmis pour l'instant : {pourquoi}."

    def _quick_scope(self, project):
        """Tool dialogs can process a project change during a modal consent."""
        def identity(record):
            return (record.project_id, record.root_path or record.location, record.kind, record.lifecycle_state) if record else None
        original = identity(project)
        return lambda: original is not None and identity(self._vm.get_active_project()) == original

    def _open_pc_diagnostic(self) -> None:
        """Diagnostic en lecture seule, rattaché à une opération réelle : ce n'est ni un outil général ni une mission."""
        project = self._vm.get_active_project()
        if project is None or getattr(project, "kind", "unspecified") != "operation":
            return
        from pc_diagnostic import project_scope

        PCDiagnosticDialog(project_scope(project.project_id, project.root_path), project.name, project.root_path, self,
                           scope_valid=self._quick_scope(project)).exec()
        self._reread(quiet=True)

    def _open_cleanup(self) -> None:
        if not self._lifecycle_allows_work():
            return
        project = self._vm.get_active_project()
        if project is not None and self._vm.coordination is not None:
            CleanupDialog(self._vm.coordination, project.root_path, self, scope_valid=self._quick_scope(project),
                          operation=project.kind == "operation").exec()
            self._reread(quiet=True)

    def _montrer_puis_relire(self) -> None:
        """Projet déjà lu : l'écran répond avec ce qui est connu, le dossier est relu ensuite (1,7 s sur FICSIT AI)."""
        lu, project = self._workspace[0], self._vm.get_active_project()
        self._update_home_and_quality(reread=False)
        if project is not None and project.root_path and project.root_path == lu:
            self._reread(quiet=True)

    def _update_workspace(self, *, reread: bool = True) -> None:
        """``reread=False`` : naviguer ou suivre une mission ne relit pas le dossier du projet."""
        service, project = self._vm.coordination, self._vm.get_active_project()
        data = None
        if service is not None and project is not None and project.root_path:
            root, known = self._workspace
            if root != project.root_path:   # premier affichage : les registres tout de suite, le dossier ensuite
                known, reread = service.UNREAD, False
                QTimer.singleShot(0, lambda: self._reread(quiet=True))
            data = service.workspace(project.coordination_id, project.root_path, None if reread else known)
            if getattr(project, "kind", "unspecified") == "operation":
                from pc_diagnostic import project_scope
                pc = (known or {}).get("pc_diagnostic", {})
                if pc.get("scope") == project_scope(project.project_id, project.root_path):
                    data["pc_diagnostic"] = pc
                    data["structure"]["pc_diagnostic"] = pc
                elif root == project.root_path and not self._read_runner.busy():
                    QTimer.singleShot(0, lambda: self._reread(quiet=True))
            self._workspace = (project.root_path, data)
        self.dashboard_view.update_workspace(data, service.titre if service else lambda run: run["title"],
                                             service.overview if service else None, service.synthese if service else None)
        self.dashboard_view.show_request(self.scoping_view.demande(), active_project_id=self._vm.active_project_id or "")
        self.structure_view.update_structure(project, data["structure"] if data else None)
        self._seen = self._signature()
        if reread:
            self._read_stamp, self._read_at = self._stamp(), time.monotonic()

    def _signature(self) -> object:
        service, project = self._vm.coordination, self._vm.get_active_project()
        if service is None or project is None or not project.coordination_id:
            return None
        return [service.distant(project.root_path)] + [(r["id"], r["state"], [s["state"] for s in service.runs.steps(r["id"])] if r["state"] in ACTIVE
                 else None) for r in service.runs.runs(project.coordination_id)]

    def _watch(self) -> None:
        if self._page not in ("dashboard", "structure") or self.isMinimized():
            return
        if self._signature() != self._seen:
            self._update_workspace(reread=False)
        # Version changée hors de l'application, ou lecture vieille de dix minutes : relire seul, sans bloquer.
        if self.isActiveWindow() and not self._read_runner.busy() and (self._stamp() != self._read_stamp or time.monotonic() - self._read_at > 600):
            self._reread(quiet=True)

    def _stamp(self) -> tuple:
        """Dates des repères Git du projet : quelques lectures de disque, aucune commande."""
        project = self._vm.get_active_project()
        folder, marks = Path(project.root_path) / ".git" if project and project.root_path else None, []
        for name in ("HEAD", "logs/HEAD", "config") if folder else ():
            try:
                marks.append((folder / name).stat().st_mtime_ns)
            except OSError:
                marks.append(0)
        return (str(folder), *marks)

    def _follow_request(self) -> None:
        """Projet montre la demande en cours ; à la fin, sa proposition apparaît sans rien actualiser."""
        request = self.scoping_view.demande()
        self.dashboard_view.show_request(request, active_project_id=self._vm.active_project_id or "")
        if request is not None and not request["error"]:
            return
        if request is not None and request["project_id"] != self._vm.active_project_id:
            self.statusBar().showMessage(f"{request['project']} : demande non aboutie. {request['error']}")
            self.scoping_view.recharger()  # l'écran Demande revient au projet actif
            self.dashboard_view.show_request(None)
        if self._latest_summary is not None:
            self._update_workspace(reread=False)

    def _resume_due(self) -> None:
        def done(found: object) -> None:
            resumed, control, problems = found
            if control:
                self.missions_view.controler(control.run_id, scheduled=control)
            if resumed:
                self.missions_view.recharger()
                self.statusBar().showMessage("Agent de nouveau disponible : mission reprise.")
            elif problems:
                self.statusBar().showMessage(problems[0])

        self._resume_runner.start(self._vm.coordination.each_minute, done,
                                  lambda message: self.statusBar().showMessage(message))

    def _open_mission(self, run_id: str) -> None:
        self.missions_view.ouvrir(run_id)
        self.navigate_to("missions")

    def _open_quality_for_project(self, project_id: str) -> None:
        self.quality_view.montrer_contexte("")
        self._vm.set_active_project(project_id)
        self.catalog_view.refresh()  # même changement de portée en passant par les vérifications
        self._sync_project_combo()
        self._montrer_puis_relire()
        self.navigate_to("quality")

    def _sync_project_combo(self) -> None:
        self._updating_combo = True
        try:
            self.project_combo.clear()
            projects = [r for r in self._vm.list_projects() if not r.archived]
            active_id = self._vm.active_project_id
            active_idx = -1
            for idx, rec in enumerate(projects):
                self.project_combo.addItem(rec.name + (" · Terminé" if rec.lifecycle_state == "completed" else ""), rec.project_id)
                if rec.project_id == active_id:
                    active_idx = idx
            if not projects:
                self.project_combo.addItem("Aucun projet", None)
                self.project_combo.setEnabled(False)
            else:
                self.project_combo.setEnabled(True)
                self.project_combo.setCurrentIndex(active_idx if active_idx >= 0 else 0)
        finally:
            self._updating_combo = False

    def _on_project_combo_changed(self, idx: int) -> None:
        if self._updating_combo or idx < 0:
            return
        self._open_project(self.project_combo.itemData(idx), stay=True)

    def _update_home_and_quality(self, *, reread: bool = True) -> None:
        self.scoping_view.recharger()
        self.missions_view.recharger()
        if self._latest_summary is not None:
            home = self._vm.build_home_summary(self._latest_summary)
            self.dashboard_view.update_home(home)
            self.settings_view.update_home(home)
            self._update_workspace(reread=reread)
        # Reconcile the banner after changing the active project, not only on
        # the next background progress signal: the request belongs to its own project.
        self.dashboard_view.show_request(self.scoping_view.demande(), active_project_id=self._vm.active_project_id or "")
        active_id = self._vm.active_project_id
        snap = None
        if self._latest_summary is not None and active_id:
            for item in self._latest_summary.snapshots:
                if item.project.project_id == active_id:
                    snap = item
                    break
        reports = self._vm.list_reports_for_project(active_id)
        self.quality_view.set_project_state(snap, reports)

    def _reread(self, _checked: bool = False, *, quiet: bool = False) -> None:
        """« Actualiser » : le dossier et Git sont lus en arrière-plan, l'écran reste utilisable."""
        if self._closed:   # demandée juste avant la fermeture : plus personne ne l'attendrait
            return
        service, project, stamp = self._vm.coordination, self._vm.get_active_project(), self._stamp()

        def work() -> tuple:
            data = None
            if service is not None and project is not None and project.root_path:
                data = service.workspace(project.coordination_id, project.root_path, None)
                if getattr(project, "kind", "unspecified") == "operation":
                    from pc_diagnostic import project_scope, summary
                    data["pc_diagnostic"] = summary(project_scope(project.project_id, project.root_path))
                    data["structure"]["pc_diagnostic"] = data["pc_diagnostic"]
            return self._vm.refresh_dashboard(), data

        def done(result: tuple) -> None:
            self.dashboard_view.refresh_btn.setEnabled(True)
            if self._read_again:   # un résultat est arrivé pendant la lecture
                self._read_again = False
                self._reread()
                return
            summary, data = result
            current = self._vm.get_active_project()
            fresh = data is not None and current is not None and current == project
            if fresh:
                self._workspace = (project.root_path, data)
                self._read_stamp, self._read_at = stamp, time.monotonic()
            self.refresh_all(summary, reread=not fresh)
            if fresh:   # le dossier est affiché : le réseau, plus lent, complète ensuite la ligne de la branche
                service.comparer_distant(project.root_path, force=not quiet)
            if not quiet:
                self.statusBar().showMessage("Projet relu.", 4000)

        def failed(message: str) -> None:
            self.dashboard_view.refresh_btn.setEnabled(True)
            self._read_stamp, self._read_at, self._read_again = stamp, time.monotonic(), False   # ne pas réessayer en boucle
            self.statusBar().showMessage(f"Lecture impossible : {message}")

        if self._read_runner.start(work, done, failed):
            self.dashboard_view.refresh_btn.setEnabled(False)
            if not quiet:
                self.statusBar().showMessage("Lecture du projet…")
        else:   # la lecture en cours concerne peut-être un autre projet : la suivante la remplacera
            self._read_again = True

    def refresh_all(self, summary: DashboardSummary | None = None, *, reread: bool = True) -> None:
        # Un résultat asynchrone peut dater d'avant l'ajout, la modification ou
        # la suppression d'un projet. L'inventaire actuel reste la référence.
        if summary is not None and {s.project.project_id: s.project for s in summary.snapshots} != {
                p.project_id: p for p in self._vm.list_projects()}:
            self._reread(quiet=True)
            return
        summary = summary or self._vm.refresh_dashboard()
        self._latest_summary = summary
        self._sync_project_combo()
        self.projects_view.set_snapshots(summary.snapshots)
        self.catalog_view.refresh()
        self._update_home_and_quality(reread=reread)
        if self._vm.last_store_warning:
            self.statusBar().showMessage(self._vm.last_store_warning)

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self.dashboard_view.keep_draft()
        # Les missions sont suspendues proprement ; elles pourront reprendre.
        self.statusBar().showMessage("Fermeture : suspension des activités en cours…")
        self.statusBar().repaint()
        self._resume_timer.stop()
        self._watch_timer.stop()
        self._beat_timer.stop()   # attendre une activité à la fermeture n'est pas une lenteur de l'écran
        began = time.monotonic()
        stopped = [self._read_runner.shutdown(), self._resume_runner.shutdown(), self.scoping_view.shutdown(), self.agents_view.shutdown(),
                   self.missions_view.shutdown(),
                   self.catalog_view.shutdown(), self.dashboard_view.shutdown()]
        if self._vm.coordination is not None:
            stopped.append(self._vm.coordination.shutdown())
        if time.monotonic() - began > 1:
            telemetrie.note("fermeture_longue", duree_s=round(time.monotonic() - began, 1))
        if not all(stopped):
            self._beat = time.monotonic()
            self._beat_timer.start()
            self._start_resume_timer()
            if self._vm.coordination is not None:
                self._watch_timer.start()
            event.ignore()
            self.statusBar().showMessage("Une activité se termine encore : réessayez dans un instant.")
            return
        self._closed = True
        self.quality_view.shutdown()
        super().closeEvent(event)
