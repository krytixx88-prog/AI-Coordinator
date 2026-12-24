"""Vue Qualité et rapports V0.3 : maître-détail ouvert, onglets soulignés, traces repliées."""

from __future__ import annotations

import json
import time
from typing import Any

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..models import ExecutorActionResult, ProjectLiveSnapshot, ReportSummary
from ..theme import PALETTE
from ..viewmodels import CoordinatorViewModel
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.facts import constat, text as fait
from ..widgets.status_badge import StatusBadge
from ..widgets.pulse import Pulse, beside
from ..workers import StoppableTaskController, TaskRunner, TaskWorker
from .missions_view import duration_text, live_text


class QualityView(QWidget):
    """Pilote réellement l'exécuteur local en arrière-plan et lit ses rapports."""

    refresh_requested = Signal()

    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._snapshot: ProjectLiveSnapshot | None = None
        self._reports: list[ReportSummary] = []
        self._thread: QThread | None = None
        self._worker: TaskWorker | None = None
        self._stop_ctrl = StoppableTaskController()

        # La page défile : dans une petite fenêtre, ou détails ouverts, aucun texte n'est écrasé
        zone, page, whole = QScrollArea(), QWidget(), QVBoxLayout(self)
        whole.setContentsMargins(0, 0, 0, 0)
        whole.addWidget(zone)
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.Shape.NoFrame)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        zone.setWidget(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 24, 16)
        layout.setSpacing(18)

        # En-tête ouvert
        header = QHBoxLayout()
        t_box = QVBoxLayout()
        t_box.setSpacing(4)
        title = QLabel("Vérifications automatiques")
        title.setProperty("role", "pageTitle")
        self.subtitle = QLabel("Vérifications automatisées et historique réel du projet actif.")
        self.subtitle.setProperty("role", "subtitle")
        t_box.addWidget(title)
        t_box.addWidget(self.subtitle)
        header.addLayout(t_box)
        header.addStretch()
        self.status_badge = StatusBadge("unknown")
        header.addWidget(self.status_badge)
        layout.addLayout(header)

        # Bandeau de suspension (visible uniquement sur pause réelle)
        self.suspend_banner = QFrame()
        self.suspend_banner.setObjectName("AlertBanner")
        sb_layout = QHBoxLayout(self.suspend_banner)
        sb_layout.setContentsMargins(16, 10, 16, 10)
        self.suspend_label = QLabel("")
        self.suspend_label.setWordWrap(True)
        self.suspend_label.setStyleSheet(f"color: {PALETTE['status_alert']}; font-size: 12px;")
        sb_layout.addWidget(self.suspend_label, 1)
        self.suspend_banner.setVisible(False)
        layout.addWidget(self.suspend_banner)

        # Tests du projet : ceux que lancent aussi les missions
        self._tests = TaskRunner(self)
        self.tests_card = QFrame()
        self.tests_card.setObjectName("Card")
        card = QVBoxLayout(self.tests_card)
        card.setContentsMargins(16, 12, 16, 12)
        card.setSpacing(8)
        name = QLabel("Tests du projet")
        name.setProperty("role", "sectionTitle")
        self.tests_state = QLabel("")
        self.tests_state.setWordWrap(True)
        self.tests_edit = QPlainTextEdit()             # la commande entière se lit, elle n'est jamais coupée
        self.tests_edit.setMaximumHeight(76)
        self.tests_edit.setTabChangesFocus(True)
        self.tests_edit.setAccessibleName("Commandes de tests")
        self.tests_result = QLabel("")
        self.tests_result.setWordWrap(True)
        self.tests_result.setProperty("role", "muted")
        # Ce qui s'exécute maintenant, toujours séparé du dernier résultat connu
        self.tests_live = QLabel("")
        self.tests_live.setWordWrap(True)
        self._doing, self._since = "", {}
        self._clock = QTimer(self)
        self._clock.setInterval(1000)
        self._clock.timeout.connect(self._tick)
        buttons = QHBoxLayout()
        self.tests_save_btn = QPushButton("Valider ces tests")
        self.tests_save_btn.setToolTip("Les prochaines missions les lanceront. Rien ne s'exécute maintenant.")
        self.tests_save_btn.clicked.connect(self._save_tests)
        self.tests_run_btn = QPushButton("Lancer maintenant")
        self.tests_run_btn.setToolTip("Valide puis lance ces tests sur une copie temporaire du projet, sans IA.")
        self.tests_run_btn.clicked.connect(self._run_tests)
        buttons.addWidget(self.tests_run_btn)
        self.tests_stop_btn = QPushButton("Arrêter")
        self.tests_stop_btn.setToolTip("Interrompt les tests et supprime leur copie temporaire. Votre projet n'est pas touché.")
        self.tests_stop_btn.clicked.connect(self._stop_tests)
        self.tests_stop_btn.hide()
        buttons.addWidget(self.tests_stop_btn)
        buttons.addStretch()
        for widget in (name, self.tests_state, self.tests_result):
            card.addWidget(widget)
        card.addLayout(beside(self.tests_live, self._tests))
        card.addLayout(buttons)
        self.tests_details = DisclosureRow("Détail du résultat", show_top_hairline=False)
        card.addWidget(self.tests_details)
        # Le coordinateur choisit et adapte les tests ; cette commande ne sert qu'au dépannage
        self.tests_diagnostic = DisclosureRow("Diagnostic avancé", show_top_hairline=False)
        self.tests_diagnostic.body_layout.addWidget(self.tests_edit)
        self.tests_diagnostic.body_layout.addWidget(self.tests_save_btn, 0, Qt.AlignmentFlag.AlignLeft)
        card.addWidget(self.tests_diagnostic)
        layout.addWidget(self.tests_card)

        # Contrôles programmés, facultatifs : masqués tant qu'ils ne sont pas configurés
        self.optional = QLabel("Contrôles programmés : facultatifs et non configurés. Les tests ci-dessus suffisent "
                               "aux missions.")
        self.optional.setProperty("role", "muted")
        self.optional.setWordWrap(True)
        layout.addWidget(self.optional)
        self.scheduled = QWidget()
        outer, layout = layout, QVBoxLayout(self.scheduled)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)
        outer.addWidget(self.scheduled, 1)
        self.filler = QWidget()
        outer.addWidget(self.filler, 1)

        # Barre d'actions épurée sur filet horizontal
        ac_layout = QHBoxLayout()
        ac_layout.setContentsMargins(0, 0, 0, 4)
        ac_layout.setSpacing(8)

        self.dry_run_btn = QPushButton("Simuler")
        self.dry_run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.dry_run_btn.clicked.connect(lambda: self.trigger_action("dry_run"))

        self.run_btn = QPushButton("Vérifier maintenant")
        self.run_btn.setObjectName("PrimaryButton")
        self.run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.run_btn.clicked.connect(lambda: self.trigger_action("run_once"))

        self.force_btn = QPushButton("Reprendre (forcé)")
        self.force_btn.setObjectName("DangerButton")
        self.force_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.force_btn.clicked.connect(self.prompt_force_resume)

        self.stop_btn = QPushButton("Arrêter")
        self.stop_btn.setToolTip("Interrompt la vérification en cours.")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._on_stop_requested)

        self.action_feedback = QLabel("Prêt.")
        self.action_feedback.setProperty("role", "muted")
        self.action_feedback.setWordWrap(True)

        ac_layout.addWidget(self.dry_run_btn)
        ac_layout.addWidget(self.run_btn)
        ac_layout.addWidget(self.force_btn)
        ac_layout.addWidget(self.stop_btn)
        ac_layout.addSpacing(12)
        self.action_pulse = Pulse()
        self.action_pulse.hide()
        ac_layout.addWidget(self.action_pulse)
        ac_layout.addWidget(self.action_feedback, 1)
        layout.addLayout(ac_layout)

        action_rule = QFrame()
        action_rule.setObjectName("HairlineH")
        layout.addWidget(action_rule)

        # Maître-détail ouvert (filet vertical unique au milieu)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        left_pane = QWidget()
        l_layout = QVBoxLayout(left_pane)
        l_layout.setContentsMargins(0, 0, 20, 0)
        l_layout.setSpacing(10)
        l_title = QLabel("Historique des rapports")
        l_title.setProperty("role", "eyebrow")
        l_layout.addWidget(l_title)

        self.reports_table = QTableWidget(0, 4)
        self.reports_table.setHorizontalHeaderLabels(["Date", "Révision", "Statut", "Durée"])
        self.reports_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.reports_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.reports_table.verticalHeader().setVisible(False)
        hv = self.reports_table.horizontalHeader()
        hv.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        hv.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hv.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hv.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hv.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.reports_table.itemSelectionChanged.connect(self._on_report_selected)
        l_layout.addWidget(self.reports_table, 1)
        splitter.addWidget(left_pane)

        right_pane = QWidget()
        r_layout = QVBoxLayout(right_pane)
        r_layout.setContentsMargins(24, 0, 0, 0)
        r_layout.setSpacing(0)

        right_tabs = QTabWidget()

        # Onglet Résumé typographique aéré + traces repliées
        summary_scroll = QScrollArea()
        summary_scroll.setWidgetResizable(True)
        summary_scroll.setFrameShape(QFrame.Shape.NoFrame)
        summary_inner = QWidget()
        st_layout = QVBoxLayout(summary_inner)
        st_layout.setContentsMargins(0, 18, 4, 16)
        st_layout.setSpacing(16)

        self.summary_placeholder = QLabel("Sélectionnez un rapport pour lire son résumé.")
        self.summary_placeholder.setProperty("role", "muted")
        self.summary_placeholder.setWordWrap(True)
        st_layout.addWidget(self.summary_placeholder)

        self.summary_grid_container = QWidget()
        self.summary_grid_layout = QVBoxLayout(self.summary_grid_container)
        self.summary_grid_layout.setContentsMargins(0, 0, 0, 0)
        self.summary_grid_layout.setSpacing(0)
        st_layout.addWidget(self.summary_grid_container)

        self.summary_notes = QLabel("")
        self.summary_notes.setWordWrap(True)
        self.summary_notes.setStyleSheet(f"color: {PALETTE['text_secondary']}; font-size: 12px;")
        self.summary_notes.setVisible(False)
        st_layout.addWidget(self.summary_notes)

        self.traces_disclosure = DisclosureRow(
            "Journaux et traces techniques",
            meta="",
            default_expanded=False,
        )
        self.traces_viewer = QPlainTextEdit()
        self.traces_viewer.setObjectName("CodeViewer")
        self.traces_viewer.setReadOnly(True)
        self.traces_viewer.setMinimumHeight(140)
        self.traces_disclosure.body_layout.addWidget(self.traces_viewer)
        st_layout.addWidget(self.traces_disclosure)
        st_layout.addStretch(1)

        summary_scroll.setWidget(summary_inner)
        right_tabs.addTab(summary_scroll, "Résumé")

        # Onglet Détails techniques
        cmds_tab = QWidget()
        ct_layout = QVBoxLayout(cmds_tab)
        ct_layout.setContentsMargins(0, 14, 0, 0)
        self.commands_viewer = QPlainTextEdit()
        self.commands_viewer.setObjectName("CodeViewer")
        self.commands_viewer.setReadOnly(True)
        ct_layout.addWidget(self.commands_viewer)
        right_tabs.addTab(cmds_tab, "Détails techniques")

        # Onglet JSON brut
        raw_tab = QWidget()
        rt_layout = QVBoxLayout(raw_tab)
        rt_layout.setContentsMargins(0, 14, 0, 0)
        self.raw_viewer = QPlainTextEdit()
        self.raw_viewer.setObjectName("CodeViewer")
        self.raw_viewer.setReadOnly(True)
        rt_layout.addWidget(self.raw_viewer)
        right_tabs.addTab(raw_tab, "JSON brut")

        r_layout.addWidget(right_tabs, 1)
        splitter.addWidget(right_pane)
        splitter.setMinimumHeight(320)
        splitter.setStretchFactor(0, 4)
        splitter.setStretchFactor(1, 6)
        layout.addWidget(splitter, 1)

        self._update_controls()

    def _clear_summary_grid(self) -> None:
        while self.summary_grid_layout.count():
            item = self.summary_grid_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()

    def _populate_summary_grid(self, entries: list[tuple[str, str, str | None]]) -> None:
        self._clear_summary_grid()
        for label, value, color in entries:
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 9, 0, 9)
            rl.setSpacing(16)
            k_lbl = QLabel(label)
            k_lbl.setProperty("role", "muted")
            k_lbl.setMinimumWidth(180)
            v_lbl = QLabel(value)
            v_lbl.setWordWrap(True)
            v_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            v_lbl.setStyleSheet(
                f"font-size: 13px; font-weight: 500; color: {color or PALETTE['text_primary']};"
            )
            rl.addWidget(k_lbl)
            rl.addWidget(v_lbl, 1)
            self.summary_grid_layout.addWidget(row)

            line = QFrame()
            line.setObjectName("HairlineH")
            self.summary_grid_layout.addWidget(line)

    def set_project_state(
        self,
        snapshot: ProjectLiveSnapshot | None,
        reports: tuple[ReportSummary, ...],
    ) -> None:
        self._snapshot, self._branch = snapshot, ""
        self._reports = list(reports)
        if self.isVisible():
            self._show_tests()
        # Un historique existant reste lisible, même si la configuration a disparu.
        scheduled = snapshot is None or snapshot.display_status != "discovery_only" or bool(self._reports)
        self.scheduled.setVisible(scheduled)
        self.optional.setVisible(not scheduled)
        self.filler.setVisible(not scheduled)
        self.status_badge.setVisible(scheduled)

        if snapshot is None:
            self.subtitle.setText("Aucun projet actif. Ajoutez un projet depuis l'écran Projet.")
            self.status_badge.set_status("unknown", custom_text="Aucun projet")
            self.suspend_banner.setVisible(False)
            self.reports_table.setRowCount(0)
            self._clear_summary_grid()
            self.summary_placeholder.setText("Aucun projet sélectionné.")
            self.summary_placeholder.setVisible(True)
            self.summary_notes.setVisible(False)
            self.traces_viewer.setPlainText("")
            self.commands_viewer.setPlainText("")
            self.raw_viewer.setPlainText("")
            self._update_controls()
            return

        self._sous_titre()
        self.status_badge.set_status(snapshot.display_status)

        if snapshot.suspended:
            cause = (
                "Un précédent cycle a signalé un échec de nettoyage."
                if snapshot.cleanup_failed
                else "La précédente exécution a été interrompue sans confirmation du nettoyage."
            )
            self.suspend_label.setText(
                f"Pause de sécurité active : {cause} "
                "Vérifiez qu'aucun processus ne reste actif avant de reprendre explicitement."
            )
            self.suspend_banner.setVisible(True)
        else:
            self.suspend_banner.setVisible(False)

        self.reports_table.setRowCount(len(self._reports))
        for row_idx, rep in enumerate(self._reports):
            ts = (rep.finished_at or rep.started_at or rep.filename).replace("T", " ")[:19]
            self.reports_table.setItem(row_idx, 0, QTableWidgetItem(ts))
            sha_item = QTableWidgetItem(rep.tested_commit[:8] if rep.tested_commit else "—")
            sha_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.reports_table.setItem(row_idx, 1, sha_item)
            self.reports_table.setCellWidget(row_idx, 2, StatusBadge(rep.status))
            dur_item = QTableWidgetItem(f"{rep.duration_s:.2f} s")
            dur_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.reports_table.setItem(row_idx, 3, dur_item)
            self.reports_table.setRowHeight(row_idx, 40)

        if self._reports:
            self.reports_table.selectRow(0)
        else:
            self._clear_summary_grid()
            self.summary_placeholder.setText("Aucun rapport disponible pour ce projet.")
            self.summary_placeholder.setVisible(True)
            self.summary_notes.setVisible(False)
            self.traces_viewer.setPlainText("")
            self.commands_viewer.setPlainText("")
            self.raw_viewer.setPlainText("")

        self._update_controls()

    def _sous_titre(self) -> None:
        snapshot = self._snapshot
        branch = snapshot.validation.branch or self._branch or snapshot.project.git_branch
        self.subtitle.setText(snapshot.project.name + (f"  ·  Branche {branch}" if branch else ""))

    def showEvent(self, event) -> None:  # type: ignore[override]
        """Git et les commandes sont lus à l'affichage : un écran caché ne ralentit pas les autres."""
        super().showEvent(event)
        self._show_tests()
        if self._snapshot is not None:
            self._sous_titre()

    # ------------------------------------------------------ tests du projet

    def _show_tests(self) -> None:
        service, project = self._vm.coordination, self._snapshot.project if self._snapshot else None
        shown = service is not None and project is not None and bool(project.root_path)
        self.tests_card.setVisible(shown)
        if not shown:
            return
        checks = service.checks(project.coordination_id, project.root_path)
        known, self._branch = checks["commands"] != "auto", checks["branch"]
        shown = checks["commands"] if known else ""
        if self.tests_edit.toPlainText() != shown:
            self.tests_edit.setPlainText(shown)
        self.tests_edit.setPlaceholderText("Commande de tests, par exemple : python -m pytest -q")
        self.tests_state.setText(
            "Le coordinateur les lance et les analyse dans chaque mission, avant la livraison." if checks["approved"] and known else
            "Reconnus dans le projet. Le coordinateur les lancera dans les missions que vous confirmez." if known else
            "Aucun test reconnu. Une mission lancera ceux qu'elle aura créés.")
        measure = checks["measure"]
        if measure is None:
            text = "Aucun résultat mesuré ici."
        else:
            failed = sum(r["status"] != "passed" for r in measure["results"])
            text = (f"{'Résultat précédent' if self._tests.busy() else 'Dernier résultat'} : {'réussi' if not failed else 'des tests échouent'}, le "
                    + time.strftime("%d/%m/%Y à %H:%M", time.localtime(measure["at"]))
                    + (", sur la version actuelle du projet." if checks["current"] else ", sur une version plus ancienne du projet." + ("" if self._tests.busy() else " Relancez-les pour la version actuelle.")))
        self.tests_result.setText(text)
        self._show_details(measure, service.tests_de_mission(project.coordination_id), checks["current"])

    def _show_details(self, measure: dict | None, mission: dict | None, current: bool) -> None:
        """Ce qui a été lancé, écarté et pourquoi : version active et branche de mission ne sont jamais confondues."""
        from orchestrator import tally

        self.tests_details.clear_body()
        ici = "Version actuelle du projet" if current else "Version précédente du projet"
        for title, source in ((ici, measure), ("Dernière mission", mission)):
            if not source or not source["results"]:
                continue
            spent = sum(r.get("duration_s") or 0 for r in source["results"])
            where = f"version {source['commit'][:8]}" + (f", branche {source['branch']}" if source.get("branch") else "")
            self.tests_details.body_layout.addWidget(fait(f"{title} · {where} · {duration_text(spent)}", "cardTitle"))
            for result in source["results"]:
                said, left_out, why = tally(result)
                state, tone = ("Réussi", "status_ok") if result["status"] == "passed" else ("Échec", "status_alert")
                self.tests_details.body_layout.addWidget(constat(state + (f" : {said}" if said else f" : {result.get('tool') or 'commande sans détail'}"), tone))
                for name, values in (("Ignorés par le projet", why), ("Écartés par la commande", left_out)):
                    if values:
                        self.tests_details.body_layout.addWidget(fait(f"{name} : " + ", ".join(values), "subtitle"))
        self.tests_details.setVisible(self.tests_details.body_layout.count() > 0)

    def _stop_tests(self) -> None:
        self.tests_stop_btn.setEnabled(False)
        self._doing = "Arrêt des tests"
        self._tick()
        self._vm.coordination.cancel_reflection()

    def _save_tests(self) -> None:
        project = self._snapshot.project
        try:
            self._vm.coordination.save_checks(self._vm.coordination_project_id(project.project_id),
                                              self.tests_edit.toPlainText())
        except (ValueError, OSError) as exc:
            self.tests_live.setText(str(exc))
            return
        self.refresh_requested.emit()

    def _run_tests(self) -> None:
        project, text = self._snapshot.project, self.tests_edit.toPlainText().strip()
        if not text:
            self.tests_live.setText("Aucun test reconnu dans ce projet : rien à lancer.")
            return
        key = self._vm.coordination_project_id(project.project_id)

        def done(error: str = "") -> None:
            spent = time.monotonic() - self._since.pop("tests", time.monotonic())
            self._tests_enabled(True)
            self.refresh_requested.emit()
            self.tests_live.setText(f"Tests non mesurés : {error}" if error else f"Vérification terminée en {live_text(spent)}.")

        def heard(doing: str | None) -> None:         # depuis la tâche de fond : un simple texte, lu par l'horloge
            self._doing = doing or self._doing
        if self._tests.start(lambda: self._vm.coordination.measure_tests(key, project.root_path, text, heard),
                             lambda _measure: done(), done):
            self._doing, self._since["tests"] = "Préparation", time.monotonic()
            self._tests_enabled(False)
            self._show_tests()
            self._tick()
            self._clock.start()

    def _tick(self) -> None:
        """Étape réellement en cours et temps écoulé ; rien n'est estimé."""
        now = time.monotonic()
        if "tests" in self._since:
            self.tests_live.setText(f"En cours depuis {live_text(now - self._since['tests'])} · {self._doing}")
        if "cycle" in self._since and self._is_busy() and self.stop_btn.isEnabled():
            self.action_feedback.setText(f"Vérification en cours depuis {live_text(now - self._since['cycle'])}")
        if not self._since:
            self._clock.stop()

    def _tests_enabled(self, enabled: bool) -> None:
        for widget in (self.tests_edit, self.tests_save_btn, self.tests_run_btn):
            widget.setEnabled(enabled)
        self.tests_stop_btn.setVisible(not enabled)
        self.tests_stop_btn.setEnabled(not enabled)

    def _is_busy(self) -> bool:
        return self._thread is not None and self._thread.isRunning()

    def _update_controls(self) -> None:
        busy = self._is_busy()
        ready = (
            self._snapshot is not None
            and self._snapshot.validation.valid
            and self._vm.module_registry.executor_available
        )
        locked = bool(self._snapshot is not None and self._snapshot.locked)
        self.dry_run_btn.setEnabled(ready and not busy)
        self.run_btn.setEnabled(ready and not busy and not locked)
        self.force_btn.setEnabled(ready and not busy)
        self.stop_btn.setEnabled(busy)
        self.action_pulse.show_state(busy, "accent")
        self.action_pulse.setVisible(busy)

    def _on_report_selected(self) -> None:
        row = self.reports_table.currentRow()
        if not (0 <= row < len(self._reports)):
            return
        rep = self._reports[row]
        try:
            data = self._vm.read_report_detail(rep.path)
        except Exception as exc:
            self._clear_summary_grid()
            self.summary_placeholder.setText(f"Impossible de lire le rapport : {exc}")
            self.summary_placeholder.setVisible(True)
            self.summary_notes.setVisible(False)
            self.traces_viewer.setPlainText("")
            self.commands_viewer.setPlainText("")
            self.raw_viewer.setPlainText("")
            return

        self.summary_placeholder.setVisible(False)
        status_val = str(data.get("status", "—"))
        status_color = (
            PALETTE["status_ok"]
            if status_val in {"passed", "dry_run_clean", "skipped_up_to_date"}
            else (
                PALETTE["status_alert"]
                if status_val in {"failed", "error", "cleanup_failed", "cleanup_suspended"}
                else PALETTE["text_primary"]
            )
        )
        clean_ok = bool(data.get("cleanup_ok", True))
        conf_ok = bool(data.get("confinement_ok", True))
        concurrent = bool(data.get("concurrent_change_detected", False))
        entries: list[tuple[str, str, str | None]] = [
            ("Statut", status_val, status_color),
            ("Mode", str(data.get("mode", "—")), None),
            ("Durée", f"{data.get('duration_s', 0)} s", None),
            ("Branche active", str(data.get("active_branch", "—")), None),
            (
                "Modification concurrente",
                "Oui" if concurrent else "Non",
                PALETTE["status_wait"] if concurrent else PALETTE["text_secondary"],
            ),
            (
                "Confinement validé",
                "Oui" if conf_ok else "Non",
                PALETTE["status_ok"] if conf_ok else PALETTE["status_alert"],
            ),
            (
                "Nettoyage confirmé",
                "Oui" if clean_ok else "Non",
                PALETTE["status_ok"] if clean_ok else PALETTE["status_alert"],
            ),
        ]
        self._populate_summary_grid(entries)

        note_lines: list[str] = []
        errors = data.get("errors") or []
        warnings = data.get("warnings") or []
        if errors:
            note_lines.append("Points d'erreur :")
            for err in errors:
                note_lines.append(f"  · {err}")
        if warnings:
            note_lines.append("Avertissements :")
            for warn in warnings:
                note_lines.append(f"  · {warn}")
        if note_lines:
            self.summary_notes.setText("\n".join(note_lines))
            self.summary_notes.setVisible(True)
        else:
            self.summary_notes.setVisible(False)

        formatted_cmds = self._format_commands(data, rep.path)
        self.traces_viewer.setPlainText(formatted_cmds)
        cmd_count = len(data.get("commands") or [])
        self.traces_disclosure.set_title(
            "Journaux et traces techniques",
            meta=f"{cmd_count} commande(s)",
        )
        self.commands_viewer.setPlainText(formatted_cmds)
        self.raw_viewer.setPlainText(json.dumps(data, indent=2, ensure_ascii=False))

    def _format_summary(self, data: dict[str, Any]) -> str:
        lines = [
            f"Statut : {data.get('status', '—')}",
            f"Mode : {data.get('mode', '—')}",
            f"Durée : {data.get('duration_s', 0)} s",
            f"Branche active : {data.get('active_branch', '—')}",
            f"Modification concurrente : {'Oui' if data.get('concurrent_change_detected') else 'Non'}",
            f"Confinement validé : {'Oui' if data.get('confinement_ok', True) else 'Non'}",
            f"Nettoyage confirmé : {'Oui' if data.get('cleanup_ok', True) else 'Non'}",
        ]
        errors = data.get("errors") or []
        warnings = data.get("warnings") or []
        if errors:
            lines.append("\nPoints d'erreur :")
            for err in errors:
                lines.append(f"  - {err}")
        if warnings:
            lines.append("\nAvertissements :")
            for warn in warnings:
                lines.append(f"  - {warn}")
        return "\n".join(lines)

    def _format_commands(self, data: dict[str, Any], path: str) -> str:
        blocks = [
            f"Fichier : {path}",
            f"Run ID : {data.get('run_id', '—')}",
            f"Commit avant : {data.get('commit_before') or data.get('previous_commit') or '—'}",
            f"Commit après : {data.get('commit_after') or data.get('tested_commit') or '—'}",
        ]
        cmds = data.get("commands") or []
        if not cmds:
            blocks.append("\nAucune commande exécutée dans ce cycle.")
            return "\n".join(blocks)
        for cmd in cmds:
            argv = " ".join(str(a) for a in cmd.get("argv", []))
            parts = [
                f"\n[{cmd.get('id', '?')}] statut={cmd.get('status', '?')} "
                f"code={cmd.get('returncode', '?')} durée={cmd.get('duration_s', 0)}s "
                f"nettoyage={'oui' if cmd.get('cleanup_ok', True) else 'non'}",
                f"  argv : {argv}",
            ]
            if cmd.get("confinement_error"):
                parts.append(f"  confinement : {cmd['confinement_error']}")
            for cw in cmd.get("cleanup_warnings") or []:
                parts.append(f"  avertissement nettoyage : {cw}")
            stdout = str(cmd.get("stdout_tail") or "").strip()
            stderr = str(cmd.get("stderr_tail") or "").strip()
            if stdout:
                parts.append("  --- stdout ---\n" + stdout)
            if stderr:
                parts.append("  --- stderr ---\n" + stderr)
            blocks.append("\n".join(parts))
        return "\n".join(blocks)

    def prompt_force_resume(self) -> None:
        if self._snapshot is None:
            return
        reply = QMessageBox.warning(
            self,
            "Confirmer la reprise forcée",
            (
                "Cette action relance une vérification en levant la pause de sécurité.\n\n"
                "Assurez-vous qu'aucun processus enfant ou flux ne reste actif "
                "avant de poursuivre."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.trigger_action("force_resume")

    def trigger_action(self, action: str) -> None:
        if self._snapshot is None or self._is_busy():
            return
        project_id = self._snapshot.project.project_id
        stop_event = self._stop_ctrl.reset()
        self._since["cycle"] = time.monotonic()
        self.action_feedback.setText("Vérification en cours")
        self._clock.start()

        self._thread = QThread(self)
        self._worker = TaskWorker(
            lambda: self._vm.run_executor_action(
                project_id,
                action=action,
                stop_event=stop_event,
            )
        )
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_action_finished)
        self._worker.failed.connect(self._on_action_failed)
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.finished.connect(self._cleanup_thread)
        self._thread.start()
        self._update_controls()

    def _on_stop_requested(self) -> None:
        self._stop_ctrl.request_stop()
        self.action_feedback.setText("Arrêt propre demandé…")
        self.stop_btn.setEnabled(False)

    def _on_action_finished(self, result: object) -> None:
        if isinstance(result, ExecutorActionResult):
            self.action_feedback.setText(result.message)
        else:
            self.action_feedback.setText("Cycle terminé.")
        self.refresh_requested.emit()

    def _on_action_failed(self, error_text: str) -> None:
        self.action_feedback.setText(f"Erreur : {error_text}")
        self.refresh_requested.emit()

    def _cleanup_thread(self) -> None:
        self._since.pop("cycle", None)
        if self._worker is not None:
            self._worker.deleteLater()
            self._worker = None
        if self._thread is not None:
            self._thread.deleteLater()
            self._thread = None
        self._update_controls()

    def shutdown(self, timeout_ms: int = 3000) -> None:
        if self._tests.busy():
            self._vm.coordination.cancel_reflection()
            self._tests.shutdown()
        if self._thread is not None and self._thread.isRunning():
            self._stop_ctrl.request_stop()
            self._thread.quit()
            self._thread.wait(timeout_ms)
