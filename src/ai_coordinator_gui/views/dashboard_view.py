"""Accueil V0.3 : centré sur le projet actif, texture graphite, 1 seul encadrement."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..models import ProjectHomeSummary
from ..theme import PALETTE
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.status_badge import StatusBadge

_PRIORITY_COLORS = {
    "high": PALETTE["status_alert"],
    "medium": PALETTE["status_wait"],
    "info": PALETTE["text_muted"],
}


class DashboardView(QWidget):
    """Accueil épuré V0.3 : divulgation progressive, honnêteté métier et zéro accumulation."""

    navigate_requested = Signal(str)
    suggestion_triggered = Signal(str, str)
    save_intent_requested = Signal(str)
    clear_intent_requested = Signal()
    action_requested = Signal(str)
    mission_requested = Signal(str)
    tools_requested = Signal()
    cleanup_requested = Signal()
    reference_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._home: ProjectHomeSummary | None = None
        self._last_project_id: str | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        outer.addWidget(self._scroll)

        canvas = QWidget()
        canvas_layout = QHBoxLayout(canvas)
        canvas_layout.setContentsMargins(32, 32, 32, 36)
        canvas_layout.setSpacing(0)
        canvas_layout.addStretch(1)

        self._column = QWidget()
        self._column.setMaximumWidth(860)
        self._column.setMinimumWidth(520)
        col = QVBoxLayout(self._column)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(24)

        canvas_layout.addWidget(self._column, 10)
        canvas_layout.addStretch(1)
        self._scroll.setWidget(canvas)

        # ---- Bloc En-tête (Hero projet actif ou état vide) ----
        header_box = QVBoxLayout()
        header_box.setSpacing(6)

        self.eyebrow = QLabel("PROJET ACTIF")
        self.eyebrow.setProperty("role", "eyebrow")
        header_box.addWidget(self.eyebrow)

        title_row = QHBoxLayout()
        title_row.setSpacing(14)
        self.hero_title = QLabel("Aucun projet analysé")
        self.hero_title.setProperty("role", "hero")
        title_row.addWidget(self.hero_title)

        self.hero_status = StatusBadge("unknown", custom_text="En attente")
        title_row.addWidget(self.hero_status)
        title_row.addStretch()
        header_box.addLayout(title_row)

        self.hero_subtitle = QLabel("")
        self.hero_subtitle.setProperty("role", "subtitle")
        self.hero_subtitle.setWordWrap(True)
        header_box.addWidget(self.hero_subtitle)

        # Action unique de l'état vide
        self.empty_actions = QWidget()
        ea_layout = QHBoxLayout(self.empty_actions)
        ea_layout.setContentsMargins(0, 10, 0, 0)
        ea_layout.setSpacing(14)
        self.add_project_btn = QPushButton("Ajouter un projet")
        self.add_project_btn.setObjectName("PrimaryButton")
        self.add_project_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_project_btn.clicked.connect(lambda: self.navigate_requested.emit("projects"))
        self.learn_more_btn = QPushButton("En savoir plus")
        self.learn_more_btn.setObjectName("GhostButton")
        self.learn_more_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.learn_more_btn.clicked.connect(self._on_learn_more)
        ea_layout.addWidget(self.add_project_btn)
        ea_layout.addWidget(self.learn_more_btn)
        ea_layout.addStretch()
        header_box.addWidget(self.empty_actions)

        col.addLayout(header_box)

        # ---- UNIQUE surface encadrée de l'accueil : zone d'intention ----
        self.intent_card = QFrame()
        self.intent_card.setObjectName("IntentCard")
        ic_layout = QVBoxLayout(self.intent_card)
        ic_layout.setContentsMargins(16, 14, 16, 12)
        ic_layout.setSpacing(10)

        self.intent_input = QPlainTextEdit()
        self.intent_input.setObjectName("IntentInput")
        self.intent_input.setPlaceholderText(
            "Décrire une intention ou un objectif pour ce projet…"
        )
        self.intent_input.setMinimumHeight(76)
        self.intent_input.setMaximumHeight(112)
        ic_layout.addWidget(self.intent_input)

        intent_sep = QFrame()
        intent_sep.setObjectName("HairlineH")
        ic_layout.addWidget(intent_sep)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        self.intent_note = QLabel(
            "Brouillon local · le cadrage intelligent n'est pas encore raccordé."
        )
        self.intent_note.setProperty("role", "muted")
        btn_row.addWidget(self.intent_note, 1)

        self.copy_btn = QPushButton("Copier")
        self.copy_btn.setObjectName("GhostButton")
        self.copy_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_btn.clicked.connect(self._on_copy_intent)

        self.clear_btn = QPushButton("Effacer")
        self.clear_btn.setObjectName("GhostButton")
        self.clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_btn.clicked.connect(self._on_clear_intent)

        self.save_intent_btn = QPushButton("Enregistrer")
        self.save_intent_btn.setObjectName("PrimaryButton")
        self.save_intent_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_intent_btn.clicked.connect(self._on_save_intent)

        btn_row.addWidget(self.copy_btn)
        btn_row.addWidget(self.clear_btn)
        btn_row.addWidget(self.save_intent_btn)
        ic_layout.addLayout(btn_row)

        intent_wrap = QVBoxLayout()
        intent_wrap.setSpacing(6)
        intent_wrap.addWidget(self.intent_card)

        self.intent_feedback = QLabel("")
        self.intent_feedback.setProperty("role", "muted")
        self.intent_feedback.setWordWrap(True)
        self.intent_feedback.setVisible(False)
        intent_wrap.addWidget(self.intent_feedback)

        # Liens textuels de suggestions contextualisées (zéro badge/carte)
        self.suggestions_row = QHBoxLayout()
        self.suggestions_row.setContentsMargins(2, 4, 2, 0)
        self.suggestions_row.setSpacing(20)
        intent_wrap.addLayout(self.suggestions_row)

        col.addLayout(intent_wrap)

        # ---- Huit actions : des demandes préparées, jamais lancées d'office ----
        from workspace import ACTIONS

        self.actions_box = QWidget()
        actions_col = QVBoxLayout(self.actions_box)
        actions_col.setContentsMargins(0, 0, 0, 0)
        actions_col.setSpacing(6)
        eyebrow = QLabel("DEMANDES PRÊTES À L'EMPLOI")
        eyebrow.setProperty("role", "eyebrow")
        actions_col.addWidget(eyebrow)
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(2)
        self.action_buttons: dict[str, QPushButton] = {}
        for index, action in enumerate(ACTIONS):
            button = QPushButton(action.label)
            button.setObjectName("LinkButton")
            button.setToolTip("Prépare une demande que vous pouvez modifier avant de l'envoyer.")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _checked=False, key=action.id: self.action_requested.emit(key))
            grid.addWidget(button, index // 4, index % 4, Qt.AlignmentFlag.AlignLeft)
            self.action_buttons[action.id] = button
        actions_col.addLayout(grid)
        col.addWidget(self.actions_box)

        # ---- Distinction explicite Préparation technique / Avancement métier ----
        readiness_wrap = QVBoxLayout()
        readiness_wrap.setSpacing(12)

        r_line = QFrame()
        r_line.setObjectName("HairlineH")
        readiness_wrap.addWidget(r_line)

        r_cols = QHBoxLayout()
        r_cols.setSpacing(40)

        # Colonne gauche : Préparation technique (réelle)
        tech_col = QVBoxLayout()
        tech_col.setSpacing(6)
        tech_eye = QLabel("PRÉPARATION TECHNIQUE")
        tech_eye.setProperty("role", "eyebrow")
        tech_col.addWidget(tech_eye)

        self.tech_value = QLabel("En attente d'analyse (—)")
        self.tech_value.setProperty("role", "readinessValue")
        tech_col.addWidget(self.tech_value)

        self.tech_bar = QProgressBar()
        self.tech_bar.setRange(0, 100)
        self.tech_bar.setValue(0)
        self.tech_bar.setTextVisible(False)
        self.tech_bar.setFixedHeight(3)
        tech_col.addWidget(self.tech_bar)

        self.tech_detail = QLabel("Configuration · Dépôt · Vérification · Nettoyage")
        self.tech_detail.setProperty("role", "muted")
        self.tech_detail.setWordWrap(True)
        tech_col.addWidget(self.tech_detail)
        r_cols.addLayout(tech_col, 1)

        # Colonne droite : Avancement métier
        biz_col = QVBoxLayout()
        biz_col.setSpacing(6)
        biz_eye = QLabel("AVANCEMENT MÉTIER")
        biz_eye.setProperty("role", "eyebrow")
        biz_col.addWidget(biz_eye)

        self.biz_value = QLabel("Non raccordé (—)")
        self.biz_value.setProperty("role", "readinessValue")
        self.biz_value.setStyleSheet(f"color: {PALETTE['text_muted']}; font-size: 15px; font-weight: 600;")
        biz_col.addWidget(self.biz_value)

        self.biz_dashed = QFrame()
        self.biz_dashed.setFixedHeight(3)
        self.biz_dashed.setStyleSheet(
            f"background: transparent; border: none; border-top: 1px dashed {PALETTE['hairline_input']};"
        )
        biz_col.addWidget(self.biz_dashed)

        self.biz_detail = QLabel("Aucun connecteur de suivi métier n'est encore relié.")
        self.biz_detail.setProperty("role", "muted")
        self.biz_detail.setWordWrap(True)
        biz_col.addWidget(self.biz_detail)
        r_cols.addLayout(biz_col, 1)

        readiness_wrap.addLayout(r_cols)
        col.addLayout(readiness_wrap)

        # ---- Divulgation progressive : 4 lignes repliables à filet unique ----
        disclosures = QVBoxLayout()
        disclosures.setSpacing(0)

        self.method_row = DisclosureRow("Méthode du projet")
        self.missions_row = DisclosureRow("Missions et résultats")
        self.tools_row = DisclosureRow("Outils")
        self.cleanup_row = DisclosureRow("Nettoyage local")
        self.priorities_row = DisclosureRow("Priorités", meta="0", default_expanded=False)
        self.blockers_row = DisclosureRow("Blocages", meta="Analyse requise", default_expanded=False)
        self.agents_row = DisclosureRow("Agents et quotas", meta="Non raccordé", default_expanded=False)
        self.tech_row = DisclosureRow("Détails techniques", meta="", default_expanded=False)

        for row in (self.method_row, self.missions_row, self.tools_row, self.cleanup_row):
            disclosures.addWidget(row)
        disclosures.addWidget(self.priorities_row)
        disclosures.addWidget(self.blockers_row)
        disclosures.addWidget(self.agents_row)
        disclosures.addWidget(self.tech_row)

        bottom_line = QFrame()
        bottom_line.setObjectName("HairlineH")
        disclosures.addWidget(bottom_line)

        col.addLayout(disclosures)
        col.addStretch(1)

    def _clear_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()  # la suppression réelle attend la boucle d'événements
                widget.deleteLater()

    def _on_learn_more(self) -> None:
        self.tech_row.set_expanded(True, animate=True)

    def update_home(self, home: ProjectHomeSummary) -> None:
        self._home = home
        snap = home.snapshot
        current_id = snap.project.project_id if snap else None

        if snap is None:
            self.eyebrow.setText("AUCUN PROJET ACTIF")
            self.hero_title.setText("Aucun projet analysé")
            self.hero_status.setVisible(False)
            self.hero_subtitle.setText(
                "Ajoutez un projet local pour vérifier sa configuration, lire ses rapports réels "
                "et préparer vos intentions sans simulation."
            )
            self.empty_actions.setVisible(True)
            self.intent_card.setVisible(False)
            self.intent_feedback.setVisible(False)
        else:
            self.eyebrow.setText("PROJET ACTIF")
            self.hero_title.setText(snap.project.name)
            self.hero_status.setVisible(True)
            self.hero_status.set_status(snap.display_status)

            meta_bits = []
            dossier = snap.project.root_path or snap.project.location
            if dossier:
                meta_bits.append(dossier)
            branche = snap.project.git_branch or snap.validation.branch
            if branche:
                meta_bits.append(f"branche {branche}")
            if snap.last_tested_commit:
                meta_bits.append(f"commit {snap.last_tested_commit[:8]}")
            elif snap.git_commit:
                meta_bits.append(f"HEAD {snap.git_commit[:8]}")
            self.hero_subtitle.setText("  ·  ".join(meta_bits))
            self.empty_actions.setVisible(False)
            self.intent_card.setVisible(True)

        # Zone d'intention (brouillon local préservé par projet)
        if current_id != self._last_project_id:
            self.intent_input.blockSignals(True)
            self.intent_input.setPlainText(home.saved_intent_draft)
            self.intent_input.blockSignals(False)
            self.intent_feedback.setVisible(False)
            self._last_project_id = current_id

        if home.scoping_available:
            self.intent_note.setText("Votre demande sera étudiée dans Cadrage, avant toute modification.")
        else:
            self.intent_note.setText(
                "Brouillon local · le cadrage intelligent n'est pas encore raccordé."
            )

        # Suggestions contextualisées (liens sobres uniquement, max 3)
        self._clear_layout(self.suggestions_row)
        if snap is not None and home.suggestions:
            for sug in home.suggestions[:3]:
                btn = self._build_suggestion_button(sug.title, sug.reason, sug.target_view, sug.action_id, sug.tone)
                self.suggestions_row.addWidget(btn)
            self.suggestions_row.addStretch()

        # Préparation technique (distinguée de l'avancement métier)
        tr = home.technical_readiness
        self.tech_value.setText(tr.label)
        if tr.percent is None:
            self.tech_value.setStyleSheet(
                f"color: {PALETTE['text_muted']}; font-size: 15px; font-weight: 600;"
            )
            self.tech_bar.setVisible(False)
        else:
            self.tech_value.setStyleSheet(
                f"color: {PALETTE['text_primary']}; font-size: 15px; font-weight: 600;"
            )
            self.tech_bar.setVisible(True)
            self.tech_bar.setValue(int(tr.percent))

        if tr.steps:
            step_parts = [f"{'✓' if ok else '○'} {label}" for label, ok in tr.steps]
            texte = "   ".join(step_parts)
            if tr.executor_steps:
                texte += "   ·   exécuteur requis : " + ", ".join(
                    label for label, _ in tr.executor_steps)
            self.tech_detail.setText(texte)
        else:
            self.tech_detail.setText("Configuration · Dépôt · Vérification · Nettoyage")

        # Avancement métier (complété par update_workspace d'après la feuille de route)
        bp = home.business_progress
        self.biz_value.setText(f"{bp.label} (—)" if bp.percent is None else f"{bp.percent} %")
        self.biz_detail.setText(bp.detail)

        # Section repliable : Priorités
        p_count = len(home.priorities)
        has_urgent = any(item.level == "high" for item in home.priorities)
        self.priorities_row.set_title(
            f"Priorités ({p_count})" if snap is not None else "Priorités",
            meta="Action requise" if has_urgent else (f"{p_count} élément(s)" if snap else "En attente"),
            meta_color=PALETTE["status_alert"] if has_urgent else PALETTE["text_muted"],
        )
        self.priorities_row.clear_body()
        if not home.priorities:
            msg = QLabel("Aucune priorité calculée tant qu'aucun projet n'est analysé.")
            msg.setProperty("role", "muted")
            msg.setWordWrap(True)
            self.priorities_row.body_layout.addWidget(msg)
        else:
            for item in home.priorities:
                self.priorities_row.body_layout.addWidget(
                    self._build_info_row(
                        item.title,
                        item.detail,
                        dot_color=_PRIORITY_COLORS.get(item.level, PALETTE["text_muted"]),
                        action_label="Ouvrir →" if item.target_view else "",
                        target_view=item.target_view,
                        action_id=item.action_id,
                    )
                )

        # Section repliable : Blocages (honnêteté absolue sur l'absence d'analyse)
        b_count = len(home.blockers)
        if not home.blockers_analyzed:
            b_title = "Blocages"
            b_meta = "Analyse requise"
            b_color = PALETTE["status_wait"] if snap is not None else PALETTE["text_muted"]
        elif b_count > 0:
            b_title = f"Blocages ({b_count})"
            b_meta = "Suspension ou blocage actif"
            b_color = PALETTE["status_alert"]
        else:
            b_title = "Blocages (0)"
            b_meta = "Vérifié"
            b_color = PALETTE["status_ok"]
        self.blockers_row.set_title(b_title, meta=b_meta, meta_color=b_color)
        self.blockers_row.clear_body()
        if not home.blockers:
            lbl = QLabel(home.blockers_empty_message)
            lbl.setProperty("role", "muted" if not home.blockers_analyzed else "meta")
            lbl.setWordWrap(True)
            self.blockers_row.body_layout.addWidget(lbl)
        else:
            for blk in home.blockers:
                self.blockers_row.body_layout.addWidget(
                    self._build_info_row(
                        blk.title,
                        blk.detail,
                        dot_color=PALETTE["status_alert"],
                        action_label="Examiner →",
                        target_view=blk.target_view,
                        action_id="force_resume_prompt" if blk.requires_explicit_confirmation else "",
                    )
                )

        # Auto-ouverture uniquement en cas de suspension ou alerte réelle
        suspended = bool(snap is not None and snap.suspended)
        self.priorities_row.set_expanded(suspended)
        self.blockers_row.set_expanded(suspended or b_count > 0)

        # Section repliable : Agents et quotas
        self.agents_row.set_title(
            "Agents et quotas",
            meta=home.agents_headline,
            meta_color=PALETTE["text_muted"],
        )
        self.agents_row.clear_body()
        ag_lbl = QLabel(home.agents_detail)
        ag_lbl.setProperty("role", "muted")
        ag_lbl.setWordWrap(True)
        self.agents_row.body_layout.addWidget(ag_lbl)

        # Section repliable : Détails techniques
        self.tech_row.set_title("Détails techniques", meta="")
        self.tech_row.set_entries(home.technical_details)

    def update_workspace(self, data: dict | None, title=lambda text: text) -> None:
        """Missions, outils et quarantaine du projet, lus dans les registres réels."""
        from .missions_view import RUN_STATES

        for widget in (self.actions_box, self.method_row, self.missions_row, self.tools_row, self.cleanup_row):
            widget.setVisible(data is not None)
        if data is None:
            return
        # L'avancement suit la feuille de route validée : seule une mission contrôlée la fait progresser.
        steps = [i for i in data["method"]["items"] if i["phase"] == "route" and i["state"] != "retiré"]
        if steps:
            done = sum(i["state"] == "terminé" for i in steps)
            self.biz_value.setText(f"{done} / {len(steps)} étapes prouvées")
            waiting = next((i["text"] for i in steps if i["state"] != "terminé"), "")
            self.biz_detail.setText(f"Prochaine étape : {waiting}" if waiting else "Feuille de route terminée.")

        phases = data["method"]["phases"]
        ready = sum(state == "établie" for _, state, _ in phases)
        self.method_row.set_title("Méthode du projet", meta=f"{ready} phase(s) établie(s) sur {len(phases)}",
                                  meta_color=PALETTE["status_ok"] if ready == len(phases)
                                  else PALETTE["text_muted"])
        self.method_row.clear_body()
        self._note(self.method_row, "\n".join(
            f"{'✓' if state == 'établie' else '○'}  {label} : {state}{', ' + proof if proof else ''}"
            for label, state, proof in phases))
        if data["method"]["items"]:
            self._link(self.method_row, "Ouvrir le référentiel", lambda: self.reference_requested.emit())
        else:
            self._link(self.method_row, "Établir les fondations du projet",
                       lambda: self.action_requested.emit("fondations"))

        runs = data["runs"]
        waiting = sum(r["state"] in ("attention", "suspended") for r in runs)
        self.missions_row.set_title(
            f"Missions et résultats ({len(runs)})",
            meta=f"{waiting} à voir" if waiting else "À jour" if runs else "Aucune",
            meta_color=PALETTE["status_wait"] if waiting else PALETTE["text_muted"])
        self.missions_row.clear_body()
        for run in runs[:5]:
            when = datetime.fromtimestamp(run["created_at"]).strftime("%d/%m %H:%M")
            self._link(self.missions_row, f"{when} · {RUN_STATES[run['state']]} · {title(run['title'])}",
                       lambda _checked=False, key=run["id"]: self.mission_requested.emit(key))
        if not runs:
            self._note(self.missions_row, "Vos demandes confirmées et leurs résultats apparaîtront ici.")

        tools = data["tools"]
        used = [t["nom"] for t in tools if t["utilisable"]]
        self.tools_row.set_title(
            f"Outils ({len(tools)})",
            meta="Catalogue illisible" if data["tools_error"] else
            f"{data['candidates']} trouvé(s), à décider" if data["candidates"] else f"{len(used)} actif(s)",
            meta_color=PALETTE["status_wait"] if data["candidates"] or data["tools_error"]
            else PALETTE["text_muted"])
        self.tools_row.clear_body()
        self._note(self.tools_row, data["tools_error"] or (
            "Lancés pendant les missions : " + (", ".join(used) or "aucun") + "."))
        self._link(self.tools_row, "Choisir les outils", lambda: self.tools_requested.emit())

        held = data["held"]
        self.cleanup_row.set_title("Nettoyage local",
                                   meta=f"{len(held)} en quarantaine" if held else "Quarantaine vide")
        self.cleanup_row.clear_body()
        self._note(self.cleanup_row, "Caches, fichiers locaux et branches déjà intégrées. "
                   "Chaque élément se choisit un par un et peut être restauré.")
        self._link(self.cleanup_row, "Ouvrir le nettoyage", lambda: self.cleanup_requested.emit())

    @staticmethod
    def _note(row: DisclosureRow, text: str) -> None:
        label = QLabel(text)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setProperty("role", "muted")
        label.setWordWrap(True)
        row.body_layout.addWidget(label)

    @staticmethod
    def _link(row: DisclosureRow, text: str, handler) -> None:
        button = QPushButton(text)
        button.setObjectName("LinkButton")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(handler)
        row.body_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)

    def _build_suggestion_button(
        self,
        title: str,
        reason: str,
        target_view: str,
        action_id: str,
        tone: str,
    ) -> QPushButton:
        btn = QPushButton(f"→  {title}")
        btn.setObjectName("LinkButton")
        btn.setToolTip(reason)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        if tone == "danger":
            btn.setStyleSheet(
                f"QPushButton#LinkButton {{ color: {PALETTE['status_alert']}; }}"
                f"QPushButton#LinkButton:hover {{ color: {PALETTE['text_primary']}; }}"
            )
        elif tone == "primary":
            btn.setStyleSheet(
                f"QPushButton#LinkButton {{ color: {PALETTE['accent']}; }}"
                f"QPushButton#LinkButton:hover {{ color: {PALETTE['accent_hover']}; }}"
            )
        btn.clicked.connect(
            lambda _checked=False, tv=target_view, aid=action_id: self.suggestion_triggered.emit(
                tv, aid
            )
        )
        return btn

    def _build_info_row(
        self,
        title: str,
        detail: str,
        *,
        dot_color: str,
        action_label: str = "",
        target_view: str = "",
        action_id: str = "",
    ) -> QWidget:
        row = QWidget()
        rl = QHBoxLayout(row)
        rl.setContentsMargins(0, 4, 0, 4)
        rl.setSpacing(10)

        dot = QLabel("●")
        dot.setFixedWidth(10)
        dot.setStyleSheet(f"color: {dot_color}; font-size: 7px;")
        rl.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet(
            f"font-size: 13px; font-weight: 500; color: {PALETTE['text_primary']};"
        )
        d_lbl = QLabel(detail)
        d_lbl.setProperty("role", "muted")
        d_lbl.setWordWrap(True)
        text_col.addWidget(t_lbl)
        text_col.addWidget(d_lbl)
        rl.addLayout(text_col, 1)

        if action_label and target_view:
            abtn = QPushButton(action_label)
            abtn.setObjectName("GhostButton")
            abtn.setCursor(Qt.CursorShape.PointingHandCursor)
            abtn.clicked.connect(
                lambda _checked=False, tv=target_view, aid=action_id: self.suggestion_triggered.emit(
                    tv, aid
                )
            )
            rl.addWidget(abtn, 0, Qt.AlignmentFlag.AlignTop)
        return row

    def set_intent_feedback(self, message: str) -> None:
        self.intent_feedback.setText(message)
        self.intent_feedback.setVisible(bool(message))

    def _on_save_intent(self) -> None:
        self.save_intent_requested.emit(self.intent_input.toPlainText())

    def _on_clear_intent(self) -> None:
        self.intent_input.clear()
        self.clear_intent_requested.emit()

    def _on_copy_intent(self) -> None:
        text = self.intent_input.toPlainText().strip()
        if not text:
            self.set_intent_feedback("Rien à copier pour l'instant.")
            return
        from PySide6.QtGui import QGuiApplication

        clipboard = QGuiApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)
        self.set_intent_feedback("Intention copiée dans le presse-papiers.")
