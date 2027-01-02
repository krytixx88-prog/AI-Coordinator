"""Vue Qualité et rapports V0.3 : maître-détail ouvert, onglets soulignés, traces repliées."""

from __future__ import annotations

import json
import re
import shlex
import time
from typing import Any

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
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

from ..models import ProjectLiveSnapshot, ReportSummary
from ..theme import PALETTE
from ..viewmodels import CoordinatorViewModel
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.facts import aide_pedagogique, constat, text as fait
from ..widgets.status_badge import StatusBadge
from ..widgets.pulse import beside
from ..workers import TaskRunner
from .missions_view import duration_text, live_text
from .scoping_view import sans_balises


def _historical(status: str) -> str:
    """Un historique de l'ancien moteur n'est jamais rouge : il ne décrit pas l'état actuel."""
    from ..theme import resolve_status_style
    return "unknown" if resolve_status_style(status)[1] == resolve_status_style("failed")[1] else status


def _historical_label(status: str) -> str:
    from ..theme import resolve_status_style
    return resolve_status_style(status)[0]


def _test_runner(argv) -> str:
    """Recognise the actual executable/module, never an arbitrary argument."""
    if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
        return ""
    executable = argv[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    if executable in ("pytest", "pytest.exe", "py.test", "py.test.exe"):
        return "pytest"
    if not re.fullmatch(r"(?:python(?:\d+(?:\.\d+)?)?|py)(?:\.exe)?", executable):
        return ""
    index = 1
    while index < len(argv):
        flag = argv[index]
        if flag == "-m":
            module = argv[index + 1] if index + 1 < len(argv) else ""
            return module if module in ("pytest", "unittest") else ""
        if flag in ("-B", "-I", "-E", "-S", "-s", "-u", "-O", "-OO", "-q", "-v") or (
                executable in ("py", "py.exe") and re.fullmatch(r"-3(?:\.\d+)?", flag)):
            index += 1
        elif flag in ("-X", "-W"):
            index += 2
        elif flag.startswith(("-X", "-W")):
            index += 1
        else:
            return ""     # script, -c, stdin, or unknown interpreter option
    return ""


def _test_summary(result: dict) -> tuple[str, bool]:
    """(Measured count, contradiction). No inference from command names or stray log text."""
    from orchestrator import TOTAL, tally, verification_finished

    if result.get("tool") or not verification_finished(result) or type(result.get("code")) is not int:
        return "", False
    runner = _test_runner(result.get("argv"))
    output = str(result.get("output") or "")
    passed = result["status"] == "passed"
    if runner == "pytest":
        totals = TOTAL.findall(output)
        if not totals:
            return "", False
        amounts = re.findall(r"(\d+) (\w+)", totals[-1])
        failed = any(int(n) for n, word in amounts if word in ("failed", "error", "errors"))
        if failed == passed or (passed and result.get("failed")):
            return "", True
        said, _, _ = tally(result)
        return (f"Tests : {said}" if said else ""), False
    if runner != "unittest":
        return "", False
    summary = re.search(r"(?m)^Ran (\d+) tests? in [0-9.]+s\r?\n\s*(OK|FAILED)(?: \(([^)\r\n]+)\))?\s*\Z", output)
    if not summary:
        return "", False
    counts = re.findall(r"([^,=]+)=(\d+)", summary[3] or "")
    failed = any(int(n) for key, n in counts if key.strip() in ("failures", "errors", "unexpected successes"))
    if (summary[2] == "OK") != passed or (failed and passed) or (passed and result.get("failed")):
        return "", True
    count, details = int(summary[1]), summary[3]
    if not count:
        return "", False
    plural = "s" if count != 1 else ""
    if summary[2] == "OK" and not details:
        return f"{count} test{plural} réussi{plural}", False
    words = {"failures": "en échec", "errors": "en erreur", "skipped": "ignorés", "expected failures": "échecs attendus",
             "unexpected successes": "réussites inattendues"}
    facts = [f"{n} {words[key.strip()]}" for key, n in counts if key.strip() in words]
    return f"{count} test{plural} recensé{plural}" + (" · " + ", ".join(facts) if facts else ""), False


def _legacy_test_summary(result: dict) -> tuple[str, bool]:
    """Only for the detail view: an old row may have the summary but no argv/code."""
    from orchestrator import TOTAL, tally, verification_finished

    if result.get("argv") is not None or result.get("code") is not None or result.get("tool") or not verification_finished(result):
        return "", False
    try:
        words = [w.strip(chr(34)).strip(chr(39)) for w in shlex.split(result.get("command") or "", posix=False)]
    except ValueError:
        return "", False
    if _test_runner(words) != "pytest":
        return "", False
    totals = TOTAL.findall(str(result.get("output") or ""))
    if not totals:
        return "", False
    failed = any(int(n) for n, word in re.findall(r"(\d+) (\w+)", totals[-1]) if word in ("failed", "error", "errors"))
    passed = result["status"] == "passed"
    if failed == passed or (passed and result.get("failed")):
        return "", True
    said, _, _ = tally(result)
    return (f"R\u00e9sum\u00e9 enregistr\u00e9 (ancien format, code non renseign\u00e9) : {said}" if said else ""), False


def _measurement_summary(measure: dict | None) -> tuple[str, bool]:
    # Multiple commands may cover the same tests. Never add their counts, but
    # any contradictory result prevents a confident summary on this screen.
    from health import measurement_scope_complete

    if not measurement_scope_complete(measure):
        return "", False
    facts = [_test_summary(r) for r in measure["results"]]
    return (facts[0][0] if len(facts) == 1 else ""), any(conflict for _, conflict in facts)


class QualityView(QWidget):
    """Tests du projet, et rapports déjà écrits par l'ancien moteur."""

    refresh_requested = Signal()

    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._snapshot: ProjectLiveSnapshot | None = None
        self._reports: list[ReportSummary] = []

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
        # Contexte d'une étape venue de Structure : dit ce que l'écran mesure et ce qu'il ne prouve pas.
        self.contexte_etape = QLabel()
        self.contexte_etape.setWordWrap(True)
        self.contexte_etape.setProperty("role", "subtitle")
        self.contexte_etape.hide()
        layout.addWidget(self.contexte_etape)
        layout.addWidget(aide_pedagogique("Comprendre les vérifications",
                                        "Un test réussi prouve ce qu’il a contrôlé sur la version testée. Une vérification non exécutée ou une version ancienne ne démontre pas la conformité actuelle. "
                                        "Les suites externes non enregistrées ici ne sont pas comptées dans ce résultat.",
                                        ouverte=False))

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
        self.tests_result.setProperty("role", "subtitle")
        # Ce qui s'exécute maintenant, toujours séparé du dernier résultat connu
        self.tests_live = QLabel("")
        self.tests_live.setWordWrap(True)
        self._doing, self._since = "", {}
        # A manual measurement belongs to the project and directory it
        # started on, even if the user switches projects while it runs.
        self._test_owner = None
        self._test_requested = None
        self._test_feedback = None
        self._test_editor_scope = None
        self._test_editor_source = ""
        self._test_drafts = {}
        self._test_save_errors = {}
        self._clock = QTimer(self)
        self._clock.setInterval(1000)
        self._clock.timeout.connect(self._tick)
        buttons = QHBoxLayout()
        self.tests_save_btn = QPushButton("Valider ces tests")
        self.tests_save_btn.setToolTip("Les prochaines missions les lanceront. Rien ne s'exécute maintenant.")
        self.tests_save_btn.clicked.connect(self._save_tests)
        self.tests_run_btn = QPushButton("Lancer maintenant")
        self.tests_run_btn.setToolTip("Valide la commande et lance un essai ponctuel sur une copie, sans IA. Aucun refus d’outil n’est contourné et aucune autorisation d’outil n’est accordée aux missions.")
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
        self.tests_detected_label = QLabel("Commandes détectées (aperçu en lecture seule, non exécutées)")
        self.tests_detected_label.setWordWrap(True)
        self.tests_detected_label.setProperty("role", "subtitle")
        self.tests_detected = QPlainTextEdit()
        self.tests_detected.setReadOnly(True)
        self.tests_detected.setMaximumHeight(76)
        self.tests_detected.setAccessibleName("Commandes détectées en lecture seule")
        self.tests_diagnostic.body_layout.addWidget(self.tests_detected_label)
        self.tests_diagnostic.body_layout.addWidget(self.tests_detected)
        self.tests_detected_label.hide()
        self.tests_detected.hide()
        self.tests_diagnostic.body_layout.addWidget(self.tests_edit)
        self.tests_diagnostic.body_layout.addWidget(self.tests_save_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.tests_save_feedback = QLabel("")
        self.tests_save_feedback.setWordWrap(True)
        self.tests_save_feedback.setProperty("role", "subtitle")
        self.tests_save_feedback.hide()
        self.tests_diagnostic.body_layout.addWidget(self.tests_save_feedback)
        card.addWidget(self.tests_diagnostic)
        self.tests_edit.textChanged.connect(self._refresh_test_controls)
        layout.addWidget(self.tests_card)

        # Contrôles programmés, facultatifs : masqués tant qu'ils ne sont pas configurés
        self.optional = QLabel("Contrôles programmés : facultatifs et non configurés. Le coordinateur choisit les vérifications "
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

        # Ce moteur lançait ses commandes sans enceinte, dans le vrai dossier : l'historique se lit, rien ne se lance
        closed = QLabel("Historique de l'ancien moteur de vérification, en lecture seule. Pour vérifier le projet, utilisez "
                        "un contrôle ci-dessus : les tests tournent sur une copie.")
        closed.setProperty("role", "muted")
        closed.setWordWrap(True)
        layout.addWidget(closed)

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
        previous = self._test_scope()
        self._snapshot, self._branch = snapshot, ""
        if self._test_scope() != previous:
            self.tests_live.clear()
            self.tests_result.clear()
            self.tests_details.clear_body()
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
            return

        self._sous_titre()
        from ..theme import resolve_status_style
        legacy_label = resolve_status_style(snapshot.display_status)[0]
        self.status_badge.set_status(_historical(snapshot.display_status), custom_text=f"Ancien moteur : {legacy_label}")

        if snapshot.suspended:
            cause = (
                "Un précédent cycle a signalé un échec de nettoyage."
                if snapshot.cleanup_failed
                else "La précédente exécution a été interrompue sans confirmation du nettoyage."
            )
            self.suspend_label.setText(
                f"Pause de sécurité active : {cause} "
                "Ce moteur n'est plus lancé depuis l'application : rien ne reprendra seul."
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
            self.reports_table.setCellWidget(
                row_idx, 2, StatusBadge(_historical(rep.status), custom_text=_historical_label(rep.status)))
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


    def montrer_contexte(self, texte: str = "") -> None:
        self.contexte_etape.setText(texte)
        self.contexte_etape.setVisible(bool(texte))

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

    def _test_scope(self) -> tuple[str, str] | None:
        project = self._snapshot.project if self._snapshot else None
        return (project.project_id, str(project.root_path)) if project and project.root_path else None

    def _update_test_editor(self, text: str) -> None:
        scope = self._test_scope()
        current = self.tests_edit.toPlainText()
        if scope != self._test_editor_scope:
            if self._test_editor_scope is not None:
                if current != self._test_editor_source:
                    self._test_drafts[self._test_editor_scope] = current
                else:
                    self._test_drafts.pop(self._test_editor_scope, None)
            self._test_editor_scope = scope
            self.tests_edit.setPlainText(self._test_drafts.get(scope, text))
        elif current == self._test_editor_source and current != text:
            self.tests_edit.setPlainText(text)
        self._test_editor_source = text

    def _show_tests(self) -> None:
        from health import check_finding, FINE, CRITICAL, UNKNOWN, STALE

        service, project = self._vm.coordination, self._snapshot.project if self._snapshot else None
        shown = service is not None and project is not None and bool(project.root_path)
        self.tests_card.setVisible(shown)
        self._show_save_feedback()
        if not shown:
            self._update_test_editor("")
            self._refresh_test_controls()
            return
        checks = service.checks(project.coordination_id, project.root_path)
        automatic, self._branch = checks.get("automatic", checks["commands"] == "auto"), checks["branch"]
        known = bool(checks["commands"]) and not automatic
        self._update_test_editor(checks["commands"])
        self.tests_edit.setPlaceholderText("auto pour les missions, ou une commande de test ciblée")
        detected = checks.get("detected_commands", "") if automatic else ""
        self.tests_detected.setPlainText(detected)
        self.tests_detected_label.setVisible(bool(detected))
        self.tests_detected.setVisible(bool(detected))
        if automatic:
            state = ("Tests détectés. Le coordinateur sélectionnera les vérifications adaptées en mission."
                     if detected else "Détection indisponible : le périmètre des tests n’est pas établi."
                     if checks.get("detection_error") else
                     "Aucun test reconnu pour l’instant. Une mission pourra détecter les tests qu’elle aura créés.")
        elif known:
            state = ("Ces commandes sont lancées dans les missions. Un outil peut demander votre accord."
                     if checks["approved"] else
                     "Reconnus dans le projet. Le coordinateur les lancera dans les missions que vous confirmez.")
        else:
            state = "Aucune commande de tests renseignée. Choisissez un contrôle si nécessaire."
        self.tests_state.setText(state)
        measure = checks["measure"]
        finding = check_finding(checks)
        running_here = self._tests.busy() and self._test_owner == self._test_scope() and self._test_owner is not None
        if finding["etat"] == UNKNOWN:
            text = "Aucun résultat mesuré ici."
        else:
            if finding["etat"] in (FINE, CRITICAL):
                status = "réussi" if finding["etat"] == FINE else "échec constaté"
                prefix = "Résultat précédent" if running_here else "Résultat actuel"
                summary, conflict = _measurement_summary(measure)
                if conflict:
                    old = " (mesure précédente)" if running_here else ""
                    text = f"Résultat non établi{old} : statut et résumé des tests contradictoires."
                    text += f" Révision : {measure['commit'][:12]}."
                else:
                    text = f"{prefix} : {status} — " + (f"{summary} · " if summary else "") + f"{finding['texte']}."
            else:
                reason = str(finding["texte"]).split(" · ")[0]
                if reason.startswith("Dernière mesure sur un autre dossier"):
                    reason = "le dossier testé n’est pas celui du projet actif"
                elif reason.startswith("Dernière mesure avec un autre jeu"):
                    reason = "les commandes ont changé depuis la dernière mesure"
                elif reason.startswith("Dernière mesure sur"):
                    reason = "la dernière mesure ne correspond pas à l'état actuel"
                text = f"Non vérifié actuellement : {reason[:1].lower() + reason[1:]}."
                text += (" Vérification en cours." if running_here else
                         " Choisissez un contrôle ciblé." if automatic else " Lancez les vérifications.")
                if finding["etat"] == STALE:
                    text += " Ancien résultat dans les détails."
            if isinstance(measure, dict) and type(measure.get("at")) in (int, float):
                try:
                    text += " Mesuré le " + time.strftime("%d/%m/%Y à %H:%M", time.localtime(measure["at"])) + "."
                except (ValueError, OSError, OverflowError):
                    pass
            if checks.get("current"):
                text += " Sur la révision enregistrée, hors modifications locales non enregistrées."
            elif isinstance(measure, dict) and isinstance(measure.get("commit"), str) and measure["commit"]:
                text += f" Révision mesurée : {measure['commit'][:12]}."
            if running_here:
                text += " La vérification en cours est distincte."
        self.tests_result.setText(text)
        self._show_details(measure, service.tests_de_mission(project.coordination_id), checks["current"],
                           checks.get("commands_match"), finding["etat"] != STALE and checks.get("commands_match") is not None and checks.get("scope_match", True) is not None)
        self._refresh_test_controls()
        self._tick()

    def _show_details(self, measure: dict | None, mission: dict | None, current: bool,
                      commands_match: bool | None = None, applies: bool = True) -> None:
        """Same proof rule as Projet and Santé; distinguish a mission's branch."""
        from health import measurement_scope_complete
        from orchestrator import tally, verification_finished, _outcome

        self.tests_details.clear_body()
        ici = "Version actuelle du projet" if current else "Version précédente ou non établie du projet"
        if current and commands_match is False:
            ici += " · autre jeu de commandes"
        if not applies:
            ici = "Ancien résultat (ne correspond plus à l'état actuel)"
        for title, source in ((ici, measure), ("Dernière mission", mission)):
            if not isinstance(source, dict) or not isinstance(source.get("results"), list) or not source["results"]:
                continue
            rows = [r for r in source["results"] if isinstance(r, dict)]
            spent = sum(r.get("duration_s") or 0 for r in rows if type(r.get("duration_s")) in (int, float))
            revision = source.get("commit")
            where = f"version {revision[:8] if isinstance(revision, str) and revision else 'non établie'}" + (f", branche {source['branch']}" if source.get("branch") else "")
            self.tests_details.body_layout.addWidget(fait(f"{title} · {where} · {duration_text(spent)}", "cardTitle"))
            scope_complete = measurement_scope_complete(source)
            if not scope_complete:
                self.tests_details.body_layout.addWidget(constat("Résultats des commandes demandées incomplets ou non concordants", "status_wait"))
            for result in rows:
                _, left_out, why = tally(result)
                said, conflict = _test_summary(result)
                if not said and not conflict:
                    said, conflict = _legacy_test_summary(result)
                if conflict:
                    state, tone = "Vérification non établie : statut et résumé contradictoires", "status_wait"
                elif scope_complete and verification_finished(result):
                    old = source is measure and not applies
                    state, tone = (("Réussi", "status_ok") if result["status"] == "passed" else ("Échec", "status_alert")) if not old else (
                        ("Réussi" if result["status"] == "passed" else "Échec") + " (ancienne mesure)", "text_secondary")
                else:
                    state, tone = "Vérification non établie", "status_wait"
                    detail = _outcome(result) if result.get("status") is not None else "résultat absent"
                    if detail in ("réussi", "échec"):
                        detail = ("résultat ou périmètre non concordant" if not scope_complete else
                                  "accès nécessaire indisponible" if result.get("droits") else
                                  "résultat contradictoire ou non établi")
                    state += f" : {detail}"
                self.tests_details.body_layout.addWidget(constat(state + (f" : {said}" if said else f" : {result.get('tool') or 'commande sans détail'}"), tone))
                for name, values in (("Ignorés par le projet", why), ("Écartés par la commande", left_out)):
                    if values:
                        self.tests_details.body_layout.addWidget(fait(f"{name} : " + ", ".join(values), "subtitle"))
        self.tests_details.setVisible(self.tests_details.body_layout.count() > 0)

    def _stop_tests(self) -> None:
        if not self._tests.busy() or self._test_owner != self._test_scope():
            return
        self.tests_stop_btn.setEnabled(False)
        self._doing = "Arrêt des tests"
        self._tick()
        self._vm.coordination.cancel_reflection()

    def _save_tests(self) -> None:
        project = self._snapshot.project if self._snapshot else None
        if project is None or self._test_scope() is None or (self._tests.busy() and self._test_owner == self._test_scope()):
            return
        text = self.tests_edit.toPlainText()
        try:
            self._vm.coordination.save_checks(self._vm.coordination_project_id(project.project_id), text)
        except (ValueError, OSError) as exc:
            self._test_save_errors[self._test_scope()] = str(exc)
            self._show_save_feedback()
            return
        self._test_save_errors.pop(self._test_scope(), None)
        self._show_save_feedback()
        self._test_editor_source = text
        self._test_drafts.pop(self._test_scope(), None)
        self.refresh_requested.emit()

    def _show_save_feedback(self) -> None:
        text = self._test_save_errors.get(self._test_scope(), "")
        self.tests_save_feedback.setText(text)
        self.tests_save_feedback.setVisible(bool(text))

    def _run_tests(self) -> None:
        project = self._snapshot.project if self._snapshot else None
        owner = self._test_scope()
        if project is None or owner is None or self._tests.busy():
            return
        text = self.tests_edit.toPlainText().strip()
        if not text or text == "auto":
            self.tests_diagnostic.set_expanded(True)
            self._test_feedback = (owner, "Aucune vérification lancée. Choisissez une commande ciblée pour un essai ponctuel. "
                                   "Le mode automatique sélectionne les tests en mission.")
            self._tick()
            return
        key = self._vm.coordination_project_id(project.project_id)

        def done(error: str = "") -> None:
            spent = time.monotonic() - self._since.pop("tests", time.monotonic())
            self._test_owner, self._test_requested = None, None
            elapsed = live_text(spent) if spent >= 1 else "moins d’une seconde"
            self._test_feedback = (owner, f"Tests non mesurés : {error}" if error else f"Vérification terminée en {elapsed}.")
            if not error:
                self._test_drafts.pop(owner, None)
                if self._test_editor_scope == owner and self.tests_edit.toPlainText().strip() == text:
                    self._test_editor_source = self.tests_edit.toPlainText()
            # The worker just persisted the measure. Read its current revision
            # and scope immediately, even when the parent view refresh is a no-op.
            if self._test_scope() == owner:
                self._show_tests()
            else:
                self._refresh_test_controls()
            self.refresh_requested.emit()
            self._tick()

        def heard(doing: str | None) -> None:
            if self._test_owner == owner and doing and self._doing != "Arrêt des tests":
                self._doing = doing
        self._test_owner, self._test_requested = owner, text
        self._doing, self._since["tests"] = "Préparation", time.monotonic()
        if self._tests.start(lambda: self._vm.coordination.measure_tests(key, project.root_path, text, heard, explicit=True),
                             lambda _measure: done(), done):
            self._show_tests()
            self._clock.start()
        else:
            self._test_owner, self._test_requested = None, None
            self._since.pop("tests", None)

    def _tick(self) -> None:
        """Result and live activity remain scoped to the project that owns them."""
        scope = self._test_scope()
        if self._tests.busy() and self._test_owner is not None and "tests" in self._since:
            if scope == self._test_owner:
                text = f"En cours depuis {live_text(time.monotonic() - self._since['tests'])} · {self._doing}"
            else:
                text = "Une vérification d’un autre projet est en cours."
        elif self._test_feedback is not None and self._test_feedback[0] == scope:
            text = self._test_feedback[1]
        else:
            text = ""
        self.tests_live.setText(text)
        if not self._since:
            self._clock.stop()

    def _refresh_test_controls(self) -> None:
        busy = self._tests.busy()
        scope = self._test_scope()
        active_here = busy and self._test_owner == scope
        self.tests_edit.setEnabled(scope is not None and not active_here)
        self.tests_save_btn.setEnabled(scope is not None and not active_here)
        self.tests_run_btn.setEnabled(scope is not None and not busy)
        explicit = self.tests_edit.toPlainText().strip() not in ("", "auto")
        self.tests_run_btn.setText("Lancer maintenant" if explicit else "Choisir un contrôle")
        self.tests_run_btn.setToolTip(
            "Valide la commande et lance un essai ponctuel sur une copie, sans IA. Aucun refus d’outil n’est contourné et aucune autorisation d’outil n’est accordée aux missions."
            if explicit else "Ouvre le choix de contrôle et les commandes détectées, sans lancer de tests.")
        self.tests_stop_btn.setVisible(active_here)
        self.tests_stop_btn.setEnabled(active_here and self._doing != "Arrêt des tests")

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
        # Rapport de l'ancien moteur : jamais présenté comme un échec actuel
        status_color = PALETTE["text_primary"]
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
                note_lines.append(f"  · {sans_balises(str(err))}")
        if warnings:
            note_lines.append("Avertissements :")
            for warn in warnings:
                note_lines.append(f"  · {sans_balises(str(warn))}")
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

    def shutdown(self, timeout_ms: int = 3000) -> None:
        if self._tests.busy():
            self._vm.coordination.cancel_reflection()
            self._tests.shutdown()
