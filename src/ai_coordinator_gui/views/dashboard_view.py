"""Projet : comprendre où en est le projet, puis agir."""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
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
from ..widgets.action_card import ActionCard, CardGrid
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.icons import icon, pixmap
from ..widgets.pulse import Pulse

HINTS = {
    "audit": "Architecture et cohérence",
    "code": "Qualité et sécurité",
    "tests": "Couverture et fiabilité",
    "depot": "Branches et intégration",
    "optimiser": "Performances et structure",
    "documentation": "Conformité et actualité",
    "nettoyage": "Doublons et résidus",
    "outils": "Solutions pertinentes",
}


def label(text: str = "", role: str = "", *, wrap: bool = True) -> QLabel:
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(wrap)
    if role:
        widget.setProperty("role", role)
    return widget


def link(text: str = "") -> QPushButton:
    button = QPushButton(text)
    button.setObjectName("LinkButton")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


def hairline() -> QFrame:
    line = QFrame()
    line.setObjectName("HairlineH")
    return line


class Progress(QWidget):
    """Bloc commun des maquettes : pictogramme, titre, pourcentage, objet et barre."""

    def __init__(self, kind: str) -> None:
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        line = QHBoxLayout()
        line.setSpacing(8)
        mark = QLabel()
        mark.setPixmap(pixmap(kind, PALETTE["icon"], 18))
        self.title, self.value = label("", "sectionTitle"), label("", "subtitle", wrap=False)
        self.detail, self.bar = label("", "subtitle"), QProgressBar()
        self.bar.setTextVisible(False)
        self.open_btn = link()
        line.addWidget(mark)
        line.addWidget(self.title, 1)
        line.addWidget(self.value)
        text = QHBoxLayout()
        text.setSpacing(16)
        text.addWidget(self.detail, 1)
        text.addWidget(self.open_btn, 0, Qt.AlignmentFlag.AlignTop)
        column.addLayout(line)
        column.addLayout(text)
        column.addWidget(self.bar)

    def show_state(self, title: str, value: int | None, detail: str, action: str) -> None:
        self.title.setText(title)
        self.value.setText("" if value is None else f"{value} %")
        self.detail.setText(detail)
        self.open_btn.setText(action)
        self.bar.setVisible(value is not None)
        self.bar.setValue(value or 0)


class DashboardView(QWidget):
    navigate_requested = Signal(str)
    suggestion_triggered = Signal(str, str)
    request_submitted = Signal(str)
    draft_changed = Signal(str, str)
    action_requested = Signal(str)
    mission_requested = Signal(str)
    tools_requested = Signal()
    cleanup_requested = Signal()
    add_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._project_id: str | None = None
        self._description = ""
        self._next = lambda: None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.Shape.NoFrame)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(zone)
        canvas = QWidget()
        frame = QHBoxLayout(canvas)
        frame.setContentsMargins(16, 16, 24, 24)
        column = QWidget()
        column.setMaximumWidth(1120)
        col = QVBoxLayout(column)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(16)
        frame.addWidget(column, 100)
        frame.addStretch(1)
        zone.setWidget(canvas)

        # Projet actif : le nom est la liste qui permet d'en changer
        head = QVBoxLayout()
        head.setSpacing(4)
        line = QHBoxLayout()
        line.setSpacing(16)
        self.caption = label("PROJET ACTIF", "eyebrow", wrap=False)
        line.addWidget(self.caption, 1)
        self.add_btn, self.change_btn, self.refresh_btn = link("Ajouter"), link("Gérer"), link("Actualiser")
        self.add_btn.setToolTip("Importer un projet existant ou en créer un")
        self.change_btn.setToolTip("Renommer, corriger ou retirer un projet")
        self.refresh_btn.setToolTip("Relire l'état du projet")
        self.add_btn.clicked.connect(lambda: self.add_requested.emit(""))
        self.change_btn.clicked.connect(lambda: self.navigate_requested.emit("projects"))
        for button in (self.add_btn, self.change_btn, self.refresh_btn):
            line.addWidget(button)
        head.addLayout(line)
        self.project_combo = QComboBox()
        self.project_combo.setObjectName("ProjectCombo")
        self.project_combo.setAccessibleName("Projet actif")
        self.project_combo.setToolTip("Changer de projet")
        self.project_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        head.addWidget(self.project_combo)
        self.hero_title = label("Bienvenue", "hero")
        head.addWidget(self.hero_title)
        self.objective = label("", "subtitle")
        head.addWidget(self.objective)
        self.place = QWidget()
        where = QHBoxLayout(self.place)
        where.setContentsMargins(0, 0, 0, 0)
        where.setSpacing(4)
        self.branch_mark = QLabel()
        self.branch_mark.setPixmap(pixmap("depot", PALETTE["text_muted"], 14))
        self.hero_subtitle = label("", "muted")
        self.hero_subtitle.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        where.addWidget(self.branch_mark)
        where.addWidget(self.hero_subtitle, 1)
        head.addWidget(self.place)
        col.addLayout(head)

        # Projet absent : deux façons d'en ajouter un
        self.empty_cards = {"importer": ActionCard("importer", "Importer un projet existant",
                                                   "Reprendre un projet déjà commencé."),
                            "creer": ActionCard("creer", "Créer un nouveau projet",
                                                "Partir d'une idée ou d'un dossier vide.")}
        for key, card in self.empty_cards.items():
            card.clicked.connect(lambda _checked=False, k=key: self.add_requested.emit(k))
        self.empty_box = CardGrid(list(self.empty_cards.values()), steps=((560, 2), (0, 1)))
        col.addWidget(self.empty_box)

        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(16)
        col.addWidget(self.body)
        col.addStretch(1)

        # La demande envoyée reste visible ici tant qu'elle n'a pas abouti
        self.request_card = QFrame()
        self.request_card.setObjectName("MissionCard")
        inside = QHBoxLayout(self.request_card)
        inside.setContentsMargins(12, 12, 12, 12)
        inside.setSpacing(10)
        self.request_pulse, self.request_box = Pulse(), Progress("missions")
        inside.addWidget(self.request_pulse, 0, Qt.AlignmentFlag.AlignTop)
        inside.addWidget(self.request_box, 1)
        self.request_box.open_btn.clicked.connect(lambda: self.navigate_requested.emit("scoping"))
        self.request_card.hide()
        body.addWidget(self.request_card)

        # Le point qui demande de l'attention, avant tout le reste
        point = QHBoxLayout()
        point.setSpacing(16)
        self.next_label = label("", "subtitle")
        self.next_btn = link()
        self.next_btn.clicked.connect(lambda: self._next())
        point.addWidget(self.next_label, 1)
        point.addWidget(self.next_btn, 0, Qt.AlignmentFlag.AlignTop)
        body.addLayout(point)

        self.blockers_row = DisclosureRow("Blocages")
        body.addWidget(self.blockers_row)

        # Demande libre
        self.intent_card = QFrame()
        self.intent_card.setObjectName("Card")
        card = QVBoxLayout(self.intent_card)
        card.setContentsMargins(16, 16, 16, 16)
        card.setSpacing(8)
        card.addWidget(label("Que souhaitez-vous réaliser ?", "sectionTitle"))
        self.intent_frame = QFrame()
        self.intent_frame.setObjectName("InputFrame")
        inside = QVBoxLayout(self.intent_frame)
        inside.setContentsMargins(8, 8, 12, 12)
        inside.setSpacing(0)
        self.intent_input = QPlainTextEdit()
        self.intent_input.setObjectName("IntentInput")
        self.intent_input.setAccessibleName("Votre demande")
        self.intent_input.setPlaceholderText("Décrivez librement votre objectif…")
        self.intent_input.setFixedHeight(48)
        self.intent_input.setTabChangesFocus(True)
        self.intent_input.installEventFilter(self)
        inside.addWidget(self.intent_input)
        send = QHBoxLayout()
        self.intent_note = label("Une proposition vous sera soumise avant toute modification.", "muted")
        self.intent_note.setContentsMargins(4, 0, 0, 0)
        send.addWidget(self.intent_note, 1)
        self.send_btn = QPushButton("Envoyer")
        self.send_btn.setObjectName("PrimaryButton")
        self.send_btn.setIcon(icon("haut", "#F0F8FF", 14))
        self.send_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_btn.clicked.connect(self._submit)
        send.addWidget(self.send_btn)
        inside.addLayout(send)
        card.addWidget(self.intent_frame)
        body.addWidget(self.intent_card)
        self._draft_timer = QTimer(self)
        self._draft_timer.setSingleShot(True)
        self._draft_timer.setInterval(600)
        self._draft_timer.timeout.connect(self.keep_draft)
        self.intent_input.textChanged.connect(self._typed)

        # Huit demandes préparées, jamais envoyées d'office
        from workspace import ACTIONS

        self.actions_box = QWidget()
        actions = QVBoxLayout(self.actions_box)
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(8)
        actions.addWidget(label("Actions intelligentes", "sectionTitle"))
        self.action_buttons: dict[str, ActionCard] = {}
        for action in ACTIONS:
            button = ActionCard("recherche" if action.id == "outils" else action.id, action.label, HINTS[action.id])
            button.setToolTip("Prépare une demande que vous pouvez modifier avant de l'envoyer.")
            button.clicked.connect(lambda _checked=False, key=action.id: self.action_requested.emit(key))
            self.action_buttons[action.id] = button
        self.actions_grid = CardGrid(list(self.action_buttons.values()), steps=((880, 4), (440, 2), (0, 1)))
        actions.addWidget(self.actions_grid)
        body.addWidget(self.actions_box)

        body.addWidget(hairline())
        self.mission_box, self.progress_box = Progress("missions"), Progress("structure")
        self._run_id = ""
        self.mission_box.open_btn.clicked.connect(lambda: self.mission_requested.emit(self._run_id))
        self.progress_box.open_btn.clicked.connect(lambda: self.navigate_requested.emit("structure"))
        body.addWidget(self.mission_box)
        body.addWidget(self.progress_box)

        self.related = QWidget()
        related = QHBoxLayout(self.related)
        related.setContentsMargins(0, 0, 0, 0)
        related.setSpacing(24)
        self.tools_btn, self.cleanup_btn = link(), link()
        self.tools_btn.clicked.connect(self.tools_requested)
        self.cleanup_btn.clicked.connect(self.cleanup_requested)
        related.addWidget(self.tools_btn)
        related.addWidget(self.cleanup_btn)
        related.addStretch()
        body.addWidget(self.related)

    # ---------------------------------------------------------------- demande

    def eventFilter(self, watched, event) -> bool:  # type: ignore[override]
        if watched is self.intent_input and event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            self.intent_frame.setProperty("active", event.type() == QEvent.Type.FocusIn)
            self.intent_frame.style().polish(self.intent_frame)
        if (watched is self.intent_input and event.type() == QEvent.Type.KeyPress
                and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self._submit()
            return True
        return super().eventFilter(watched, event)

    def _typed(self) -> None:
        self.send_btn.setEnabled(bool(self.intent_input.toPlainText().strip()))
        self._draft_timer.start()

    def keep_draft(self) -> None:
        """Le brouillon suit le projet : rien n'est perdu en changeant d'écran ou de projet."""
        self._draft_timer.stop()
        if self._project_id:
            self.draft_changed.emit(self._project_id, self.intent_input.toPlainText())

    def _submit(self) -> None:
        text = self.intent_input.toPlainText().strip()
        if text:
            self.keep_draft()
            self.request_submitted.emit(text)

    def set_draft(self, text: str) -> None:
        self.intent_input.blockSignals(True)
        self.intent_input.setPlainText(text)
        self.intent_input.blockSignals(False)
        self.send_btn.setEnabled(bool(text.strip()))

    # -------------------------------------------------------------- affichage

    def update_home(self, home: ProjectHomeSummary) -> None:
        snap = home.snapshot
        present = snap is not None
        for widget in (self.body, self.caption, self.change_btn, self.add_btn, self.refresh_btn,
                       self.project_combo, self.place):
            widget.setVisible(present)
        self.empty_box.setVisible(not present)
        self.hero_title.setVisible(not present)
        if not present:
            self._project_id = None
            self.objective.setText("Ajoutez un projet pour commencer. Rien n'est modifié dans vos dossiers.")
            return
        project = snap.project
        self._description = project.description
        branch = project.git_branch or snap.validation.branch
        self.hero_subtitle.setText("  ·  ".join(filter(None, (
            branch, project.root_path or project.location))))
        self.branch_mark.setVisible(bool(branch))
        if project.project_id != self._project_id:
            if self._draft_timer.isActive():
                self.keep_draft()
            self._project_id = project.project_id
            self.set_draft(home.saved_intent_draft)
        self.intent_card.setVisible(home.scoping_available)
        self.blockers_row.setVisible(bool(home.blockers))
        self.blockers_row.set_title(f"Blocages ({len(home.blockers)})", meta="À examiner",
                                    meta_color=PALETTE["status_alert"])
        self.blockers_row.clear_body()
        for blocker in home.blockers:
            self.blockers_row.body_layout.addWidget(label(f"{blocker.title}. {blocker.detail}"))
            button = link("Examiner")
            action = "force_resume_prompt" if blocker.requires_explicit_confirmation else ""
            button.clicked.connect(lambda _checked=False, view=blocker.target_view, key=action:
                                   self.suggestion_triggered.emit(view, key))
            self.blockers_row.body_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
        self.blockers_row.set_expanded(bool(home.blockers))

    def update_workspace(self, data: dict | None, title=lambda text: text, overview=None) -> None:
        """Avancement, mission et outils, lus dans les registres réels."""
        from method import plural

        from .missions_view import ACTIVE, KINDS, RUN_STATES

        for widget in (self.actions_box, self.related):
            widget.setVisible(data is not None)
        if data is None:
            self.objective.setText(self._description or "Objectif non défini.")
            for widget in (self.next_label, self.next_btn, self.mission_box, self.progress_box):
                widget.hide()
            return
        tree, runs = data["structure"], data["runs"]
        self.objective.setText(tree["vision"] or self._description
                               or ("Objectif pas encore repris des documents du projet." if tree["found"] else
                                   "Objectif non défini : il s'établit avec les fondations du projet."))
        self.next_label.show()
        self.progress_box.show()
        done, total = tree["done"], tree["total"]
        self.progress_box.show_state(
            "Avancement prouvé", round(100 * done / total) if total else None,
            f"{plural(done, 'étape prouvée')} sur {total}, d'après les missions contrôlées"
            + (f" ; {tree['past']} déjà réalisées avant l'import" if tree["past"] else "") if total else
            f"{plural(tree['past'], 'étape')} de la feuille de route déjà réalisées avant l'import" if tree["past"] else
            "Inconnu : fondations détectées, pas encore validées" if tree["found"] else
            "Inconnu : aucune feuille de route validée", "Voir la structure")

        waiting = next((r for r in runs if r["state"] in ("attention", "suspended")), None)
        if waiting is not None:
            self._point(f"{RUN_STATES[waiting['state']]} : {title(waiting['title'])}", "Ouvrir la mission",
                        lambda: self.mission_requested.emit(waiting["id"]))
        elif tree["waiting"]:
            self._point("Une proposition attend votre réponse.", "Ouvrir la proposition",
                        lambda: self.navigate_requested.emit("scoping"))
        elif tree["empty"] and tree["found"]:
            self._point("Des fondations existent dans les fichiers du projet : il reste à les reprendre et à les confirmer.",
                        "Reprendre l'existant", lambda: self.action_requested.emit("reprise"))
        elif tree["empty"]:
            self._point("Le référentiel du projet reste à établir.", "Établir les fondations",
                        lambda: self.action_requested.emit("fondations"))
        elif tree["next"]:
            self._point(f"Prochaine étape : {tree['next']}", "Voir la structure",
                        lambda: self.navigate_requested.emit("structure"))
        else:
            self._point("Toutes les étapes validées sont prouvées." if tree["total"]
                        else "Aucune étape n'est définie.", "Voir la structure",
                        lambda: self.navigate_requested.emit("structure"))

        run = next((r for r in runs if r["state"] in ACTIVE), runs[0] if runs else None)
        self.mission_box.setVisible(run is not None)
        if run is not None:
            self._run_id = run["id"]
            view = overview(run["id"])
            now = view["now"]
            state = KINDS.get(now["kind"], (RUN_STATES[run["state"]],))[0]
            self.mission_box.show_state(
                "Mission en cours" if run["state"] in ACTIVE else "Dernière mission", view["progress"],
                f"{title(run['title'])}  ·  {state}" + (f"\n{now['title']}" + (f" : {now['lines'][0]}" if now["live"] and now["lines"] else "")
                                                       if now["title"] else ""), "Ouvrir la mission")

        used = sum(t["utilisable"] for t in data["tools"])
        self.tools_btn.setText("Outils : lecture impossible" if data["tools_error"] else
                               f"Outils du projet : {data['candidates']} à décider" if data["candidates"] else
                               f"Outils du projet : {plural(used, 'actif')}")
        if data["tools_error"]:
            self.tools_btn.setToolTip(data["tools_error"])
        held = len(data["held"])
        self.cleanup_btn.setText(f"Nettoyage local : {held} en quarantaine" if held else "Nettoyage local")

    def show_request(self, request: dict | None) -> None:
        """Suivi de la demande : barre sans pourcentage, car la durée restante est inconnue."""
        self.request_card.setVisible(request is not None)
        self.request_pulse.show_state(request is not None and not request["error"],
                                      "status_alert" if request and request["error"] else "accent")
        if request is None:
            return
        subject = request["title"] or "Votre demande"
        if request["project_id"] != self._project_id:
            subject = f"{request['project']}  ·  {subject}"
        elif not request["error"]:  # ne pas proposer une autre étape pendant que celle-ci se prépare
            self.next_label.hide()
            self.next_btn.hide()
        if request["error"]:
            self.request_box.show_state("Demande non aboutie", None, f"{subject}. {request['error']}",
                                        "Ouvrir la demande")
            return
        self.request_box.show_state("Demande en cours", None, f"{subject}  ·  {request['activity']}…",
                                    "Suivre la demande")
        self.request_box.value.setText(f"{request['seconds'] // 60}:{request['seconds'] % 60:02d}")
        self.request_box.bar.setRange(0, 0)
        self.request_box.bar.show()

    def _point(self, text: str, action: str, handler) -> None:
        self.next_label.setText(text)
        self.next_btn.setText(action)
        self.next_btn.show()
        self._next = handler
