"""Fenêtre principale V0.3 : fond graphite texturé, barre latérale constante, vue aérée."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .models import DashboardSummary
from .motion import fade_in
from .viewmodels import CoordinatorViewModel
from .views.agents_view import AgentsView
from .views.catalog_view import CatalogView
from .views.dashboard_view import DashboardView
from .views.missions_view import MissionsView
from .views.projects_view import ProjectsView
from .views.quality_view import QualityView
from .views.scoping_view import ScopingView
from .views.workspace_dialogs import CleanupDialog, ToolsDialog
from .widgets.graphite_canvas import GraphiteCanvas
from .widgets.sidebar import Sidebar
from .workers import TaskRunner

PAGE_TITLES: dict[str, str] = {
    "dashboard": "Accueil",
    "projects": "Projets",
    "quality": "Qualité et rapports",
    "scoping": "Cadrage",
    "missions": "Missions",
    "agents": "Agents",
    "catalog": "Catalogue",
}


class MainWindow(QMainWindow):
    """Fenêtre principale V0.3 sobre, fluide et strictement découplée du métier."""

    def __init__(self, viewmodel: CoordinatorViewModel, *, font_family: str = "Manrope") -> None:
        super().__init__()
        self._vm = viewmodel
        self._font_family = font_family
        self._latest_summary: DashboardSummary | None = None
        self._view_anim = None
        self._updating_combo = False

        self.setWindowTitle("AI Coordinator")
        self.resize(1240, 800)
        self.setMinimumSize(960, 640)

        # Surface centrale à texture graphite minérale non répétitive
        central = GraphiteCanvas()
        self.setCentralWidget(central)
        outer = QHBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.sidebar = Sidebar()
        self.sidebar.page_selected.connect(self.navigate_to)
        outer.addWidget(self.sidebar)

        content_col = QVBoxLayout()
        content_col.setContentsMargins(0, 0, 0, 0)
        content_col.setSpacing(0)

        # Barre supérieure discrète
        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_bar.setFixedHeight(50)
        tb = QHBoxLayout(top_bar)
        tb.setContentsMargins(32, 0, 28, 0)
        tb.setSpacing(12)

        self.top_title = QLabel("Accueil")
        self.top_title.setStyleSheet("font-size: 13px; font-weight: 500; color: #8F98A6;")
        tb.addWidget(self.top_title)
        tb.addStretch()

        self.project_combo = QComboBox()
        self.project_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.project_combo.currentIndexChanged.connect(self._on_project_combo_changed)
        tb.addWidget(self.project_combo)

        self.refresh_btn = QPushButton("Actualiser")
        self.refresh_btn.setObjectName("GhostButton")
        self.refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_btn.clicked.connect(self.refresh_all)
        tb.addWidget(self.refresh_btn)

        content_col.addWidget(top_bar)

        self.stack = QStackedWidget()
        self.dashboard_view = DashboardView()
        self.projects_view = ProjectsView(self._vm)
        self.quality_view = QualityView(self._vm)
        self.scoping_view = ScopingView(self._vm)
        self.agents_view = AgentsView(self._vm)
        self.missions_view = MissionsView(self._vm)
        self.catalog_view = CatalogView(self._vm.get_module("catalog"))

        self._pages: dict[str, QWidget] = {
            "dashboard": self.dashboard_view,
            "projects": self.projects_view,
            "quality": self.quality_view,
            "scoping": self.scoping_view,
            "missions": self.missions_view,
            "agents": self.agents_view,
            "catalog": self.catalog_view,
        }
        for page in self._pages.values():
            self.stack.addWidget(page)

        self.dashboard_view.navigate_requested.connect(self.navigate_to)
        self.dashboard_view.suggestion_triggered.connect(self._on_suggestion_triggered)
        self.dashboard_view.save_intent_requested.connect(self._on_save_intent)
        self.dashboard_view.clear_intent_requested.connect(self._on_clear_intent)

        self.dashboard_view.action_requested.connect(self._prepare_action)
        self.dashboard_view.mission_requested.connect(self._open_mission)
        self.dashboard_view.reference_requested.connect(self._open_reference)
        for view in (self.dashboard_view, self.scoping_view):
            view.tools_requested.connect(self._open_tools)
            view.cleanup_requested.connect(self._open_cleanup)

        # Reprise après le retour du forfait : lue une fois par minute, hors de l'interface.
        self._resume_runner = TaskRunner(self)
        self._resume_timer = QTimer(self)
        self._resume_timer.setInterval(60_000)
        self._resume_timer.timeout.connect(self._resume_due)
        if self._vm.coordination is not None:
            self._resume_timer.start()

        self.scoping_view.mission_started.connect(self._open_mission)
        self.projects_view.projects_changed.connect(self.refresh_all)
        self.projects_view.open_quality_requested.connect(self._open_quality_for_project)
        self.quality_view.refresh_requested.connect(self.refresh_all)

        content_col.addWidget(self.stack, 1)
        outer.addLayout(content_col, 1)

        status_bar = QStatusBar()
        self.setStatusBar(status_bar)
        status_bar.showMessage(f"AI Coordinator {__version__} · Police active : {self._font_family}")

        self.navigate_to("dashboard", animate=False)
        self.refresh_all()

    def navigate_to(self, page_key: str, *, animate: bool = True) -> None:
        widget = self._pages.get(page_key)
        if widget is None:
            return
        self.stack.setCurrentWidget(widget)
        self.sidebar.set_active_page(page_key)
        if page_key == "dashboard" and self._latest_summary is not None:
            self._update_workspace()
        self.top_title.setText(PAGE_TITLES.get(page_key, page_key))
        if animate:
            self._view_anim = fade_in(widget, duration_ms=160)

    def _on_suggestion_triggered(self, target_view: str, action_id: str) -> None:
        self.navigate_to(target_view)
        if action_id == "force_resume_prompt":
            self.quality_view.prompt_force_resume()
        elif action_id in {"dry_run", "run_once"}:
            self.quality_view.trigger_action(action_id)

    def _on_save_intent(self, text: str) -> None:
        res = self._vm.save_intent_draft(self._vm.active_project_id, text)
        self.dashboard_view.set_intent_feedback(res.message)
        if text.strip() and self._vm.coordination is not None:
            self.scoping_view.recharger()
            self.navigate_to("scoping")

    def _prepare_action(self, action_id: str) -> None:
        self.navigate_to("scoping")
        self.scoping_view.preparer(action_id)

    def _open_reference(self) -> None:
        project = self._vm.get_active_project()
        path = self._vm.coordination.export_method(project.coordination_id, project.name)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _open_tools(self) -> None:
        project = self._vm.get_active_project()
        if project is None or self._vm.coordination is None:
            return
        try:
            dialog = ToolsDialog(self._vm.coordination, self._vm.coordination_project_id(project.project_id),
                                 project.root_path, self)
        except Exception as exc:  # catalogue illisible : dit, sans fermer l'application
            self.statusBar().showMessage(f"Catalogue indisponible : {exc}")
            return
        dialog.exec()
        self.catalog_view.refresh()
        self._update_workspace()

    def _open_cleanup(self) -> None:
        project = self._vm.get_active_project()
        if project is not None and self._vm.coordination is not None:
            CleanupDialog(self._vm.coordination, project.root_path, self).exec()
            self._update_workspace()

    def _update_workspace(self) -> None:
        service, project = self._vm.coordination, self._vm.get_active_project()
        data = (service.workspace(project.coordination_id, project.root_path)
                if service is not None and project is not None and project.root_path else None)
        self.dashboard_view.update_workspace(data, service.lot_title if service else str)

    def _resume_due(self) -> None:
        def done(resumed: object) -> None:
            if resumed:
                self.missions_view.recharger()
                self.statusBar().showMessage("Forfait de nouveau disponible : mission reprise.")

        self._resume_runner.start(self._vm.coordination.resume_due, done,
                                  lambda message: self.statusBar().showMessage(message))

    def _open_mission(self, run_id: str) -> None:
        self.missions_view.ouvrir(run_id)
        self.navigate_to("missions")

    def _on_clear_intent(self) -> None:
        res = self._vm.clear_intent_draft(self._vm.active_project_id)
        self.dashboard_view.set_intent_feedback(res.message)

    def _open_quality_for_project(self, project_id: str) -> None:
        self._vm.set_active_project(project_id)
        self._sync_project_combo()
        self._update_home_and_quality()
        self.navigate_to("quality")

    def _sync_project_combo(self) -> None:
        self._updating_combo = True
        try:
            self.project_combo.clear()
            projects = self._vm.list_projects()
            active_id = self._vm.active_project_id
            active_idx = -1
            for idx, rec in enumerate(projects):
                self.project_combo.addItem(rec.name, rec.project_id)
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
        project_id = self.project_combo.itemData(idx)
        self._vm.set_active_project(str(project_id) if project_id else None)
        self._update_home_and_quality()

    def _update_home_and_quality(self) -> None:
        self.scoping_view.recharger()
        self.missions_view.recharger()
        if self._latest_summary is not None:
            home = self._vm.build_home_summary(self._latest_summary)
            self.dashboard_view.update_home(home)
            self._update_workspace()
        active_id = self._vm.active_project_id
        snap = None
        if self._latest_summary is not None and active_id:
            for item in self._latest_summary.snapshots:
                if item.project.project_id == active_id:
                    snap = item
                    break
        reports = self._vm.list_reports_for_project(active_id)
        self.quality_view.set_project_state(snap, reports)

    def refresh_all(self) -> None:
        summary = self._vm.refresh_dashboard()
        self._latest_summary = summary
        self.sidebar.set_executor_status(self._vm.module_registry.executor_available)
        self._sync_project_combo()
        self.projects_view.set_snapshots(summary.snapshots)
        self._update_home_and_quality()
        if self._vm.last_store_warning:
            self.statusBar().showMessage(self._vm.last_store_warning)

    def closeEvent(self, event) -> None:  # type: ignore[override]
        if self.catalog_view.collection_running():
            event.ignore()
            self.statusBar().showMessage(
                "Collecte en cours : attendez sa fin avant de fermer."
            )
            return
        # Les missions sont suspendues proprement ; elles pourront reprendre.
        self.statusBar().showMessage("Fermeture : suspension des activités en cours…")
        self.statusBar().repaint()
        self._resume_timer.stop()
        stopped = [self._resume_runner.shutdown(), self.scoping_view.shutdown(), self.agents_view.shutdown()]
        if self._vm.coordination is not None:
            stopped.append(self._vm.coordination.shutdown())
        if not all(stopped):
            event.ignore()
            self.statusBar().showMessage("Une activité se termine encore : réessayez dans un instant.")
            return
        self.quality_view.shutdown()
        super().closeEvent(event)
