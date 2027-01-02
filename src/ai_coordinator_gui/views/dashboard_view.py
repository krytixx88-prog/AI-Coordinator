"""Projet : comprendre où en est le projet, puis agir."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QBoxLayout,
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

from .politique_ia import PolitiqueIA
from .scoping_view import sans_balises
from ..models import PROJECT_KINDS, PROJECT_PHASE_LABELS, ProjectHomeSummary, normalize_project_kind
from ..theme import PALETTE, presentation, sens_situation
from ..widgets.action_card import ActionCard, CardGrid
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.health_row import TITRE as ANALYSE, HealthRow, HealthTile
from pathlib import Path
from datetime import datetime
import re
from ..workers import TaskRunner
from ..widgets.facts import TEINTES, longueur, poser_etat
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
# Les domaines dont un constat existe déjà ; un outil rapide n'est pas une preuve de santé.
SANTE = {"tests": "Tests", "documentation": "Documentation", "audit": "Fondations", "depot": "Dépôt", "nettoyage": "Stockage"}
LOGICIEL = ("code", "tests", "depot")      # sans objet tant que le résultat attendu n'est pas un logiciel
NON_MESURE = "Couverture documentaire non mesurée"      # health.project_cursors : une absence de mesure, pas une alerte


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


def compact_objective(text: str, limit: int = 100) -> str:
    """Keep the meaningful text after a colon; full text stays in the tooltip/details."""
    text = " ".join(sans_balises(text).split())
    if len(text) <= limit:
        return text
    return (text[:limit].rsplit(" ", 1)[0] or text[:limit]).rstrip(" ,;.") + "…"


def documented_objective(text: str) -> str:
    """The first complete objective as written, without the following technical plan."""
    plain = " ".join(sans_balises(text).split())
    # The source extractor already bounds the text. Do not invent a new
    # objective or cut the first complete sentence at a generic title.
    return re.split(r"(?<=[.!?])\s+", plain, maxsplit=1)[0]


def pending_mission_context(run: dict, now: dict, title: str) -> tuple[str, str]:
    """Time and original evidence, not a claim that the old result is current."""
    date = ""
    stamp = run.get("created_at")
    if type(stamp) in (int, float):
        try:
            date = " · ouverte le " + datetime.fromtimestamp(stamp).strftime("%d/%m/%Y")
        except (OverflowError, OSError, ValueError):
            pass
    # Prefer the exact current reconciliation when the service has one.
    if now.get("title") in ("Résolue hors de l'application", "Travail déjà dans votre projet"):
        lines = now.get("lines") or []
        return "Mission : " + now["title"] + date, compact_objective(lines[0], 150) if lines else title
    review = run.get("review") or {}
    criteria = [c for c in review.get("criteria", []) if isinstance(c, dict) and c.get("status") in ("unmet", "unverified", "unknown")]
    facts = []
    if (run.get("message") or "").startswith("Vérifications non concluantes"):
        facts.append("Vérifications non concluantes")
    if criteria:
        facts.append(f"Contrôle d'origine : {len(criteria)} critère{'s' if len(criteria) > 1 else ''} sans validation")
    if facts:
        facts.append("Mission non livrée par l'application")
    chantier = re.search(r"\b(?:élément|chantier)\s+([A-Z]\d+(?:\.\d+)*)\b", title, re.I)
    subject = "Mission " + chantier[1] + " en attente de décision" if chantier else "Mission en attente de décision"
    return subject + date, " · ".join(facts) if facts else compact_objective(title, 120)


def manques_texte(tree: dict) -> str:
    """Pourquoi le pourcentage du projet n'est pas montré, dit de la même façon dans Structure et dans Projet ; vide s'il l'est.
    Une couverture non mesurée n'est jamais présentée comme complète."""
    from method import plural

    if tree.get("couverture") == "incomplete":
        n = tree.get("manquent") or 0
        a_classer = tree.get("a_classer") or 0
        motifs = []
        if n:
            motifs.append(f"{plural(n, 'énoncé')} documentaire{'s' * (n > 1)} non classé{'s' * (n > 1)} (pas des travaux à réaliser)")
        if a_classer:
            motifs.append(f"{plural(a_classer, 'énoncé')} conservé{'s' * (a_classer > 1)} mais encore à classer")
        return "Pourcentage suspendu : " + (" ; ".join(motifs) or "couverture de vos documents incomplète")
    if tree.get("couverture") == "indisponible":
        return "Pourcentage suspendu : couverture de vos documents non mesurée"
    return ""


def repere_texte(row: dict) -> str:
    """Un extrait documentaire, jamais une mission ou un état validé."""
    return f"{row.get('text', '')} ({row.get('source', '')}:{row.get('line', '')})"


def travail_texte(av: dict) -> str:
    """Résumé non redondant des feuilles sur le périmètre connu.
    Les réserves, déclarations et validations restent distinctes ; les inconnues ne deviennent pas du fait."""
    from method import plural
    av = av.get("presentation") or av
    etats = av.get("par_etat") or {}
    verifier, inconnues = av.get("a_tester", 0), av.get("inconnues", 0)
    bloques, suspendus = etats.get("bloqué", 0), etats.get("suspendu", 0)
    poursuivre = max(0, av.get("ouvertes", 0) - verifier - inconnues - bloques - suspendus)
    compte = [(poursuivre, f"{poursuivre} à poursuivre"),
              (verifier, f"{verifier} à tester ou intégrer"),
              (bloques, plural(bloques, "bloquée")),
              (suspendus, plural(suspendus, "suspendue")),
              (inconnues, f"{inconnues} à clarifier"),
              (av.get("prouvees", 0), plural(av.get("prouvees", 0), "vérifiée") + " par une mission"),
              (av.get("historiques", 0), plural(av.get("historiques", 0), "réalisée") + " selon vos documents"),
              (av.get("acceptees", 0), plural(av.get("acceptees", 0), "intégrée") + " avec réserves")]
    return " · ".join(t for n, t in compte if n) or "Aucune étape connue."


def cadre_mission(run: dict, now: dict) -> tuple[str, str, str]:
    """(titre du cadre, libellé, sens) de la mission montrée : une mission active est dite par
    CoordinationService.etat_situation, comme Structure et Missions ; « Mission en cours » seulement si le sens est actif."""
    from ..services.coordination import CoordinationService
    from .missions_view import ACTIVE, RUN_STATES

    if run["state"] not in ACTIVE:
        return "Dernière mission", RUN_STATES[run["state"]], sens_situation(now)
    state, sens = CoordinationService.etat_situation(now)
    return ("Mission en cours" if sens == "actif" else "Mission en attente"), state, sens


class Progress(QFrame):
    """Bloc commun des maquettes : pictogramme, titre, pourcentage, objet et barre ; encadré quand il porte un état."""

    def __init__(self, kind: str) -> None:
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        line = QHBoxLayout()
        line.setSpacing(8)
        self.kind, self.mark = kind, Pulse()
        self.mark.show_state(False, "icon", kind)
        self.title, self.value = label("", "sectionTitle"), label("", "subtitle", wrap=False)
        self.detail, self.bar = label("", "subtitle"), QProgressBar()
        self.bar.setTextVisible(False)
        self.open_btn = link()
        line.addWidget(self.mark)
        line.addWidget(self.title, 1)
        line.addWidget(self.value)
        text = QHBoxLayout()
        text.setSpacing(16)
        text.addWidget(self.detail, 1)
        text.addWidget(self.open_btn, 0, Qt.AlignmentFlag.AlignTop)
        column.addLayout(line)
        column.addLayout(text)
        column.addWidget(self.bar)

    def show_state(self, title: str, value: int | None, detail: str, action: str, live: bool = False, famille: str = "") -> None:
        poser_etat(self, famille)
        self.layout().setContentsMargins(*((12, 8, 12, 8) if famille else (0, 0, 0, 0)))
        self.mark.show_state(live, "accent" if live else "icon", self.kind)
        self.title.setText(title)
        self.value.setText("" if value is None else f"{value} %")
        self.detail.setText(detail)
        self.open_btn.setText(action)
        self.bar.setVisible(value is not None)
        self.bar.setValue(value or 0)


class DashboardView(QWidget):
    navigate_requested = Signal(str)
    next_step_requested = Signal()
    suggestion_triggered = Signal(str, str)
    request_submitted = Signal(str)
    draft_changed = Signal(str, str)
    action_requested = Signal(str, str)
    mission_requested = Signal(str)
    tools_requested = Signal()
    cleanup_requested = Signal()
    pc_diagnostic_requested = Signal()
    add_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._project_id: str | None = None
        self._description = ""
        self._next = lambda: None
        self._point_is_priority = False
        self._intent_available = False
        self._intent_open = False
        self._intent_user_choice = False
        self._has_direction = False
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
        col.setSpacing(12)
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
        self.quick_actions = QWidget()
        quick = QHBoxLayout(self.quick_actions)
        quick.setContentsMargins(0, 0, 0, 0)
        self.request_shortcut = link("Nouvelle demande")
        self.request_shortcut.setObjectName("SoftButton")
        self.request_shortcut.clicked.connect(lambda: self._show_intent(zone))
        self.actions_shortcut = link("Outils rapides ↓")
        self.actions_shortcut.setObjectName("GhostButton")
        self.actions_shortcut.clicked.connect(lambda: self._show_actions(zone))
        quick.addWidget(self.request_shortcut)
        quick.addWidget(self.actions_shortcut)
        quick.addStretch(1)
        head.addWidget(self.quick_actions)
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
        self.archives_btn = link("Gérer mes projets et archives")
        self.archives_btn.clicked.connect(lambda: self.navigate_requested.emit("projects"))
        col.addWidget(self.archives_btn, 0, Qt.AlignmentFlag.AlignLeft)

        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(12)
        col.addWidget(self.body)
        col.addStretch(1)

        # La demande envoyée reste visible ici tant qu'elle n'a pas abouti
        self.request_card = QFrame()
        inside = QHBoxLayout(self.request_card)
        inside.setContentsMargins(12, 12, 12, 12)
        inside.setSpacing(10)
        self.request_box = Progress("attente")
        inside.addWidget(self.request_box, 1)
        self.request_box.open_btn.clicked.connect(lambda: self.navigate_requested.emit("scoping"))
        self.request_card.hide()
        body.addWidget(self.request_card)

        # Le point qui demande de l'attention, avant tout le reste
        self.point = QFrame()
        point = QHBoxLayout(self.point)
        point.setContentsMargins(0, 0, 0, 0)
        point.setSpacing(16)
        self.next_label = label("", "cardTitle")
        self.next_btn = link()
        self.next_btn.clicked.connect(lambda: self._next())
        point_text = QVBoxLayout()
        point_text.setSpacing(3)
        point_text.addWidget(self.next_label)
        self.point_context = label("", "muted")
        self.point_context.hide()
        point_text.addWidget(self.point_context)
        point.addLayout(point_text, 1)
        point.addWidget(self.next_btn, 0, Qt.AlignmentFlag.AlignTop)
        body.addWidget(self.point)

        self.blockers_row = DisclosureRow("Blocages")
        body.addWidget(self.blockers_row)

        # Demande libre
        self.intent_card = QFrame()
        self.intent_card.setObjectName("Card")
        card = QVBoxLayout(self.intent_card)
        card.setContentsMargins(12, 12, 12, 12)
        card.setSpacing(8)
        enter_heading = QHBoxLayout()
        enter_heading.addWidget(label("Quel résultat souhaitez-vous obtenir ?", "sectionTitle"), 1)
        self.intent_fold_btn = link("Replier")
        self.intent_fold_btn.clicked.connect(self._fold_intent)
        enter_heading.addWidget(self.intent_fold_btn)
        card.addLayout(enter_heading)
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
        self.politique = PolitiqueIA()
        self.politique.setContentsMargins(4, 0, 0, 4)
        inside.addWidget(self.politique)
        send = QHBoxLayout()
        self.intent_note = label("Une proposition vous sera soumise avant toute modification.", "muted")
        self.intent_note.setContentsMargins(4, 0, 0, 0)
        send.addWidget(self.intent_note, 1)
        self.send_btn = QPushButton("Envoyer")
        self.send_btn.setObjectName("PrimaryButton")
        self.send_btn.setIcon(icon("haut", PALETTE["on_primary"], 14))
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
        self.intent_input.textChanged.connect(self._lire_politique)
        self.politique.choisie.connect(self._lire_politique)

        # Huit outils, sans couleur d'état : la santé se lit dans son propre cadre.
        from workspace import ACTIONS

        self.actions_box = QWidget()
        actions = QVBoxLayout(self.actions_box)
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(8)
        self.actions_heading = label("Outils rapides", "sectionTitle")
        self.tools_btn = link()
        self.tools_btn.clicked.connect(self.tools_requested)
        heading = QHBoxLayout()
        heading.addWidget(self.actions_heading, 1)
        heading.addWidget(self.tools_btn)
        actions.addLayout(heading)
        self.action_buttons: dict[str, ActionCard] = {}
        for action in ACTIONS:
            button = ActionCard("recherche" if action.id == "outils" else action.id, action.label, HINTS[action.id])
            button.setToolTip("Ouvre l'outil et son résultat, sans lancer de mission.")
            button.clicked.connect(lambda _checked=False, key=action.id: self._trigger_smart_action(key))
            self.action_buttons[action.id] = button
        steps = ((880, 4), (440, 2), (0, 1))
        self.actions_grid = CardGrid(list(self.action_buttons.values()), steps=steps)
        actions.addWidget(self.actions_grid)
        # Un projet non logiciel peut contenir du code : ces outils restent à un clic, sans passer devant les autres.
        self.software_row = DisclosureRow("Outils pour logiciel", show_top_hairline=False)
        self.software_grid = CardGrid([], steps=steps)
        self.software_row.body_layout.addWidget(self.software_grid)
        self.software_row.hide()
        actions.addWidget(self.software_row)
        body.addWidget(self.actions_box)

        self.mission_box, self.progress_box = Progress("missions"), Progress("structure")
        self._run_id = ""
        self.mission_box.open_btn.clicked.connect(lambda: self.mission_requested.emit(self._run_id))
        self.progress_box.open_btn.clicked.connect(lambda: self.navigate_requested.emit("structure"))
        body.addWidget(self.mission_box)
        body.addWidget(self.progress_box)
        # Repliées : l'essentiel est au-dessus, le contenu des phases est dans Structure
        self.about_row = DisclosureRow("Description du projet")
        self.base_row = DisclosureRow("Fondations du projet", show_top_hairline=False)
        self.health_row = HealthRow()
        self._health_runner = TaskRunner(self)
        self._health_stop = None
        self._health_scope = None
        self._health_generation = 0
        self._health_found = None
        self._health_for = None
        self._health_runner.busy_changed.connect(self._health_busy_changed)
        self.health_row.analyse_requested.connect(self._run_health_analysis)
        self.health_row.stop_requested.connect(self._stop_health_analysis)
        self.health_row.action_requested.connect(self._on_health_action)
        body.addWidget(self.about_row)
        body.addWidget(self.base_row)

        # Une seule synthèse de pilotage au-dessus de la demande, alimentée par les mêmes registres.
        self.pilotage_box = QFrame()
        self.pilotage_box.setObjectName("Card")
        self._pilotage = QVBoxLayout(self.pilotage_box)
        self._pilotage.setContentsMargins(12, 8, 12, 8)
        self._pilotage.setSpacing(5)
        pilot_title = QHBoxLayout()
        self.pilot_title = label("Prochaine action", "sectionTitle")
        pilot_title.addWidget(self.pilot_title, 1)
        self._pilotage.addLayout(pilot_title)
        self.mission_summary = label("", "subtitle")
        self.all_missions_btn = link("Toutes les missions")
        self.all_missions_btn.clicked.connect(lambda: self.navigate_requested.emit("missions"))
        summaries = QHBoxLayout()
        summaries.setSpacing(12)
        summaries.addWidget(self.mission_summary, 1)
        summaries.addWidget(self.all_missions_btn, 0, Qt.AlignmentFlag.AlignTop)
        self.mission_summary_row = QWidget()
        summaries.setContentsMargins(0, 0, 0, 0)
        self.mission_summary_row.setLayout(summaries)
        self.quality_summary = label("", "subtitle")
        self.quality_btn = link("Voir les vérifications")
        self.quality_btn.clicked.connect(lambda: self.navigate_requested.emit("quality"))
        self.quality_row = QWidget()
        quality = QHBoxLayout(self.quality_row)
        quality.setContentsMargins(0, 0, 0, 0)
        quality.setSpacing(12)
        quality.addWidget(self.quality_summary, 1)
        quality.addWidget(self.quality_btn, 0, Qt.AlignmentFlag.AlignTop)
        self.pilotage_details = QWidget()
        self._details_layout = QBoxLayout(QBoxLayout.Direction.TopToBottom, self.pilotage_details)
        self._details_layout.setContentsMargins(0, 0, 0, 0)
        self._details_layout.setSpacing(12)
        for widget in (self.progress_box, self.mission_box):
            body.removeWidget(widget)
            self._details_layout.addWidget(widget, 1)
        for widget in (self.blockers_row, self.point):
            body.removeWidget(widget)
        # A separate, primary objective remains readable even with a historic
        # decision in the mission registry. Its button only opens Structure.
        self.roadmap_line = QWidget()
        route = QHBoxLayout(self.roadmap_line)
        route.setContentsMargins(0, 0, 0, 0)
        route.setSpacing(8)
        self.roadmap_label = label("", "cardTitle")
        self.roadmap_source = label("", "muted")
        objective_text = QVBoxLayout()
        objective_text.setSpacing(3)
        objective_text.addWidget(self.roadmap_label)
        objective_text.addWidget(self.roadmap_source)
        self.roadmap_btn = link("Examiner la feuille de route")
        self.roadmap_btn.setObjectName("PrimaryButton")
        self.roadmap_btn.clicked.connect(self.next_step_requested.emit)
        route.addLayout(objective_text, 1)
        route.addWidget(self.roadmap_btn, 0, Qt.AlignmentFlag.AlignTop)
        self._pilotage.addWidget(self.roadmap_line)
        self.roadmap_line.hide()
        self.mission_heading = label("Suivi des missions", "eyebrow")
        self.mission_heading.hide()
        self._pilotage.addWidget(self.mission_heading)
        self._pilotage.addWidget(self.point)
        self._pilotage.addWidget(self.blockers_row)
        self.pilotage_more = DisclosureRow("Avancement et missions", show_top_hairline=False)
        self.pilotage_more.meta_label.setWordWrap(True)
        self.pilotage_more.body_layout.addWidget(self.pilotage_details)
        self.pilotage_more.body_layout.addWidget(self.mission_summary_row)
        self._pilotage.addWidget(self.pilotage_more)
        # La santé : un repère par domaine, puis les mesures et l'analyse qui les justifient.
        self.health_box = QFrame()
        self.health_box.setObjectName("Card")
        sante = QVBoxLayout(self.health_box)
        sante.setContentsMargins(12, 12, 12, 12)
        sante.setSpacing(8)
        self.health_title = label("Santé du projet", "sectionTitle")
        sante.addWidget(self.health_title)
        self.health_tiles = {key: HealthTile(name) for key, name in SANTE.items()}
        self.health_grid = CardGrid(list(self.health_tiles.values()), steps=((800, 5), (480, 3), (0, 2)))
        sante.addWidget(self.health_grid)
        sante.addWidget(self.quality_row)
        self.pc_summary_row = QWidget()
        pc_summary = QHBoxLayout(self.pc_summary_row)
        pc_summary.setContentsMargins(0, 0, 0, 0)
        self.pc_summary_text = label("", "subtitle")
        pc_summary.addWidget(self.pc_summary_text, 1)
        self.pc_summary_link = link("Voir le diagnostic")
        self.pc_summary_link.clicked.connect(self.pc_diagnostic_requested.emit)
        pc_summary.addWidget(self.pc_summary_link, 0, Qt.AlignmentFlag.AlignTop)
        self.pc_summary_row.hide()
        sante.addWidget(self.pc_summary_row)
        sante.addWidget(self.health_row)
        body.insertWidget(1, self.pilotage_box)
        body.addWidget(self.health_box)
        self._body, self._order = body, ()

    # Ce qui compte d'abord, selon la situation réelle ; les mêmes blocs, jamais de nouveaux.
    ORDERS = {
        "mission": ("request_card", "pilotage_box", "intent_card", "actions_box", "health_box", "about_row", "base_row"),
        "nouveau": ("request_card", "intent_card", "pilotage_box", "health_box", "actions_box", "base_row", "about_row"),
        "calme": ("request_card", "pilotage_box", "intent_card", "health_box", "actions_box", "about_row", "base_row"),
        "operation": ("request_card", "health_box", "intent_card", "actions_box", "pilotage_box", "about_row", "base_row")}

    def _arrange(self, situation: str) -> None:
        order = self.ORDERS[situation]
        if order != self._order:
            self._order = order
            for index, name in enumerate(order):
                widget = getattr(self, name)
                self._body.removeWidget(widget)
                self._body.insertWidget(index, widget)
        first = self.mission_box if situation == "mission" else self.progress_box
        if self._details_layout.itemAt(0).widget() is not first:
            self._details_layout.removeWidget(first)
            self._details_layout.insertWidget(0, first, 1)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_details_layout"):
            # Deux mesures côte à côte seulement quand chacune garde une largeur lisible.
            self._details_layout.setDirection(QBoxLayout.Direction.LeftToRight if event.size().width() >= 880
                                              else QBoxLayout.Direction.TopToBottom)

    # ---------------------------------------------------------------- demande

    def _sync_intent(self) -> None:
        # A known direction deserves the first viewport. The same editable
        # composer (and its policy) is one click away, never a new workflow.
        show = self._intent_available and (self._intent_open or not self._has_direction and not self._intent_user_choice)
        self.intent_card.setVisible(show)
        self.request_shortcut.setText("Reprendre le brouillon" if not show and self.intent_input.toPlainText().strip() else "Nouvelle demande")
        self.intent_fold_btn.setVisible(self._has_direction)

    def _fold_intent(self) -> None:
        self._intent_open = False
        self._intent_user_choice = True
        self.keep_draft()
        self._sync_intent()

    def _show_intent(self, zone: QScrollArea) -> None:
        if not self._intent_available:
            return
        self._intent_open = True
        self._intent_user_choice = True
        self._sync_intent()
        self._body.activate()
        self.intent_input.setFocus(Qt.FocusReason.ShortcutFocusReason)
        QTimer.singleShot(0, self.intent_card, lambda: zone.verticalScrollBar().setValue(
            self.intent_card.mapTo(zone.widget(), QPoint()).y() - 8))

    def _show_actions(self, zone: QScrollArea) -> None:
        first = self.actions_grid.first_card
        first.setFocus(Qt.FocusReason.ShortcutFocusReason)
        zone.verticalScrollBar().setValue(self.actions_heading.mapTo(zone.widget(), QPoint()).y() - 8)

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
        # Do not let a background roadmap refresh hide a draft being entered.
        if self.intent_input.toPlainText().strip():
            self._intent_open = True
        self._mesurer()
        self._draft_timer.start()

    def _mesurer(self) -> bool:
        """Dit la longueur et sa limite dès la saisie ; vrai si la demande peut partir."""
        from framing import MAX_IDEA

        text = self.intent_input.toPlainText()
        said, trop = longueur(text, MAX_IDEA)
        self.intent_note.setText(said if trop else f"Une proposition vous sera soumise avant toute modification.  ·  {said}")
        self.intent_note.setStyleSheet(f"color: {PALETTE['status_alert']};" if trop else "")
        self.send_btn.setEnabled(bool(text.strip()) and not trop)
        return self.send_btn.isEnabled()

    def keep_draft(self) -> None:
        """Le brouillon suit le projet : rien n'est perdu en changeant d'écran ou de projet."""
        self._draft_timer.stop()
        if self._project_id:
            self.draft_changed.emit(self._project_id, self.intent_input.toPlainText())

    def _submit(self) -> None:
        text = self.intent_input.toPlainText().strip()
        if self._mesurer():
            self.keep_draft()
            self.request_submitted.emit(text)

    def _lire_politique(self) -> None:
        self.politique.lire(self.intent_input.toPlainText())

    def set_draft(self, text: str) -> None:
        self.intent_input.blockSignals(True)
        self.intent_input.setPlainText(text)
        self.intent_input.blockSignals(False)
        self._mesurer()

    # -------------------------------------------------------------- affichage

    def update_home(self, home: ProjectHomeSummary) -> None:
        snap = home.snapshot
        present = snap is not None
        for widget in (self.body, self.caption, self.change_btn, self.add_btn, self.refresh_btn,
                       self.project_combo, self.place, self.quick_actions):
            widget.setVisible(present)
        self.empty_box.setVisible(not present)
        self.archives_btn.setVisible(not present)
        self.hero_title.setVisible(not present)
        if not present:
            if self._health_scope is not None:
                self._reset_health(None)
            self._project_id = None
            self._project_root = ''
            self._intent_available = False
            self._has_direction = False
            self.objective.show()
            self.objective.setText("Ajoutez un projet pour commencer. Rien n'est modifié dans vos dossiers.")
            return
        project = snap.project
        self._description = project.description
        self._project_kind = normalize_project_kind(getattr(project, "kind", "unspecified"))
        self._lifecycle_state = getattr(project, "lifecycle_state", "active")
        self.caption.setText(("PROJET TERMINÉ (DÉCLARÉ)" if self._lifecycle_state == "completed" else "PROJET ACTIF") + (" · " + PROJECT_KINDS[self._project_kind] if self._project_kind != "unspecified" else ""))
        branch = project.git_branch or snap.validation.branch
        self._project_root = str(project.root_path or project.location or "")
        # La clé contient l'identité ET le dossier ; même ID avec dossier corrigé = autre lecture.
        import os
        scope = (project.project_id, os.path.normcase(os.path.abspath(self._project_root))) if self._project_root else (project.project_id, "")
        if scope != self._health_scope:
            self._reset_health(scope)
        self.hero_subtitle.setText("  ·  ".join(filter(None, (branch, self._project_root))))
        self.hero_subtitle.setToolTip(self._project_root)
        self.project_combo.setToolTip("Changer de projet\nDossier : " + self._project_root)
        self.branch_mark.setVisible(bool(branch))
        if project.project_id != self._project_id:
            if self._draft_timer.isActive():
                self.keep_draft()
            self._project_id = project.project_id
            self._has_direction = False
            self._intent_open = bool((home.saved_intent_draft or "").strip())
            self._intent_user_choice = False
            self.politique.oublier()
            self.pilotage_more.set_expanded(False)
            self.set_draft(home.saved_intent_draft)
            self._lire_politique()
        self._intent_available = bool(home.scoping_available and self._lifecycle_state == "active")
        self._sync_intent()
        self.request_shortcut.setVisible(self._intent_available)
        self.blockers_row.setVisible(bool(home.blockers))
        blockers_key = (self._health_scope, tuple((b.title, b.detail, b.target_view) for b in home.blockers))
        if blockers_key != getattr(self, "_blockers_key", None):
            self._blockers_key = blockers_key
            self.blockers_row.set_title(f"Blocages ({len(home.blockers)})", meta="À examiner",
                                        meta_color=PALETTE["status_alert"])
            self.blockers_row.clear_body()
            for blocker in home.blockers:
                self.blockers_row.body_layout.addWidget(label(f"{blocker.title}. {blocker.detail}"))
                button = link("Examiner")
                button.clicked.connect(lambda _checked=False, view=blocker.target_view:
                                       self.suggestion_triggered.emit(view, ""))
                self.blockers_row.body_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
            self.blockers_row.set_expanded(bool(home.blockers))

    def update_workspace(self, data: dict | None, title=lambda run: run["title"], overview=None, verdict=None) -> None:
        """Avancement, mission et outils, lus dans les registres réels."""
        from .missions_view import ACTIVE

        for widget in (self.actions_box, self.health_box, self.actions_shortcut):
            widget.setVisible(data is not None)
        if data is None:
            self._point_is_priority = False
            self._has_direction = False
            self._sync_intent()
            self.objective.setText(self._description or "Objectif non défini.")
            self.objective.show()
            self.progress_box.show_state("Avancement du projet", None, "Référentiel non disponible.", "Voir la structure")
            self.progress_box.open_btn.show()
            self.progress_box.value.setText("Inconnu")
            self.progress_box.show()
            self.point.hide()
            self.point_context.hide()
            self.roadmap_line.hide()
            self.mission_heading.hide()
            self.pilot_title.setText("Situation du projet")
            self.pilotage_more.set_title("Avancement et missions", meta="Inconnu")
            self.mission_box.hide()
            self.mission_summary.setText("Missions : état non disponible.")
            self.quality_summary.setText("Vérifications : état non disponible.")
            self.quality_summary.setStyleSheet(f"color: {PALETTE['text_muted']};")
            self.all_missions_btn.setEnabled(False)
            self.all_missions_btn.hide()
            self._run_id = ""
            for row in (self.about_row, self.base_row):
                row.hide()
            return
        tree, runs = data["structure"], data["runs"]
        from workspace import documentary_roadmap
        documented, axes, _ = documentary_roadmap(tree.get("nodes"))
        non_software = getattr(self, "_project_kind", "unspecified") in PROJECT_PHASE_LABELS
        pc_info = data.get("pc_diagnostic") or {}
        pc_status = pc_info.get("text", "")
        is_operation = getattr(self, "_project_kind", "unspecified") == "operation"
        self.pc_summary_row.setVisible(is_operation)
        self.health_title.setText("Diagnostic et tri" if is_operation else "Santé du projet")
        self.pc_summary_link.setText("Voir le diagnostic" if pc_info.get("available") else "Ouvrir le diagnostic")
        self.pc_summary_link.setVisible(is_operation)
        self.quality_row.setVisible(not is_operation)
        self.pc_summary_text.setText(pc_status or "Diagnostic PC : aucune mesure encore connue.")
        self.objective.setText(sans_balises(tree["vision"] or "") or sans_balises(self._description or "")
                               or ("Objectif pas encore repris des documents du projet." if tree["found"] else
                                   "Objectif non défini : il s'établit avec les fondations du projet."))
        self.next_label.show()
        self.point_context.hide()
        self.roadmap_line.hide()
        self.mission_heading.hide()
        self.pilot_title.setText("Prochaine action")
        self.objective.show()
        av, base = tree["avancement"], data["base"]
        if data.get("partial"):
            self.about_row.hide()
            self.base_row.hide()
            self.health_row.hide()
            self._last_tree, self._last_base, self._last_tools_err = tree, None, ''
        else:
            self.base_row.show()
            self.health_row.setVisible(not non_software)
            self._fondations(tree, base)
            self._last_tree, self._last_base, self._last_tools_err = tree, base, data.get('tools_error') or ''
        self._apply_cursors()
        # Même mesure que Structure, y compris lorsque le périmètre est inconnu ou incomplet.
        visible = av.get("presentation") or av
        montre = visible.get("pct_affiche")
        manques = manques_texte(tree)
        self.progress_box.show()
        if visible.get("projet_pct") is not None:
            heading = "Avancement recensé du projet" if montre is not None else "Étapes répertoriées"
            detail = travail_texte(av)
            if visible.get("total") and not visible["prouvees"]:
                detail += "\nAucune étape prouvée par une mission."
            if manques:
                detail += "\nPérimètre incomplet : pas de pourcentage global."
            if montre is None and axes:
                heading = "Feuille de route"
                detail = f"{av['total']} étapes du référentiel · " + detail
                if preview := tree.get("roadmap_preview"):
                    detail += "\nPriorité documentée (à confirmer) : " + repere_texte(preview[0])
            self.progress_box.show_state(heading, montre, detail, "Voir la structure", famille="neutral")
            if montre is None:
                self.progress_box.value.setText(f"{len(axes)} axes documentés" if axes else f"{av['total']} étapes connues")
        else:
            preview = tree.get("roadmap_preview") or []
            detail = ("Priorité documentée à confirmer : " + repere_texte(preview[0]) if preview
                      else "Aucune feuille de route validée ou périmètre mesurable.")
            if documented:
                groups = [n for n in documented if n.get("document_group")]
                what = " · ".join(f"{n['label']} : {len(n['children'])}" for n in groups[:2])
                detail = (what + "\n" if what else "") + detail + "\nAucune étape confirmée pour l'instant."
            self.progress_box.show_state("Feuille de route" if documented else "Avancement du projet", None, detail, "Voir la structure", famille="neutral")
            self.progress_box.value.setText("Retrouvée" if documented else "À structurer" if preview else "À organiser" if non_software else "Inconnu")

        # Présence Git déjà mesurée dans Structure, pas de deuxième lecture ni d'indicateur inventé.
        presence = tree.get("mission_presence") or {}
        pending = [r for r in runs if r["state"] == "delivered" and presence.get(r["id"]) is False]
        unknown = [r for r in runs if r["state"] == "delivered" and presence.get(r["id"]) is None]
        situations = tree.get("mission_situations") or {}
        # Une mission enregistrée "running" peut ne plus émettre de signe d'activité.
        # Réutiliser la situation observée de Structure, jamais la seule valeur du registre.
        active = [r for r in runs if r["state"] in ACTIVE]
        observed = lambda r: situations.get(r["id"], (None, None))
        decision_ids = {r["id"] for r in active if observed(r)[0] == "Votre décision est attendue" or r["state"] == "attention"}
        blocked_ids = {r["id"] for r in active if r["id"] not in decision_ids and observed(r)[1] == "bloque"}
        live_ids = {r["id"] for r in active if r["id"] not in decision_ids | blocked_ids and observed(r)[1] == "actif"}
        live, decisions, blocked = len(live_ids), len(decision_ids), len(blocked_ids)
        waiting = len(active) - live - decisions - blocked
        parts = [text for count, text in (
            (live, f"{live} en cours"), (waiting, f"{waiting} en attente"),
            (decisions, f"{decisions} décision{'s' if decisions > 1 else ''} attendue{'s' if decisions > 1 else ''}"),
            (blocked, f"{blocked} bloquée{'s' if blocked > 1 else ''}"),
            (len(pending), f"{len(pending)} à intégrer"), (len(unknown), f"{len(unknown)} présence{'s' if len(unknown) > 1 else ''} à vérifier"))
            if count]
        self.mission_summary.setText("Missions : " + " · ".join(parts) if parts else
                                     "Aucune mission en attente d’action." if runs else "Aucune mission enregistrée pour ce projet.")
        # Une seule mission à suivre : sa fiche, juste au-dessus, le dit déjà.
        self.mission_summary.setVisible(len(active) + len(pending) + len(unknown) != 1)
        self.all_missions_btn.setEnabled(bool(runs))
        self.all_missions_btn.setVisible(bool(runs))
        self.mission_summary_row.setVisible(bool(runs))
        # Une décision, un blocage et une livraison non intégrée restent visibles malgré les activités parallèles.
        decision = next((r for r in active if r["id"] in decision_ids), None)
        obstacle = next((r for r in active if r["id"] in blocked_ids), None)
        running = next((r for r in active if r["id"] in live_ids), None)
        # Une présence inconnue est à vérifier, pas une intégration prête.
        # Le bouton prioritaire mène exactement à la livraison ; garder simultanément le progrès de l'activité réelle.
        run = decision or obstacle or running or (pending[0] if pending else None) or (unknown[0] if unknown else None) or next(iter(active), None)
        self.point.show()
        self._point_is_priority = bool(decision or tree["waiting"] or obstacle or pending or unknown)
        self.progress_box.open_btn.setVisible(not (tree.get("next") and run is None and not self._point_is_priority))
        self._arrange("mission" if run is not None or tree["waiting"] else "operation" if is_operation else
                      "nouveau" if tree["empty"] and not runs else "calme")
        if decision:
            self._point(f"Votre décision est attendue : {title(decision)}.", "Ouvrir la décision",
                        lambda ident=decision["id"]: self.mission_requested.emit(ident), "warning")
        elif tree["waiting"]:
            self._point("Une proposition attend votre réponse.", "Ouvrir la proposition",
                        lambda: self.navigate_requested.emit("scoping"), "warning")
        elif obstacle:
            self._point(f"Mission bloquée : {title(obstacle)}.", "Examiner le blocage",
                        lambda ident=obstacle["id"]: self.mission_requested.emit(ident), "danger")
        elif pending:
            self._point(f"Livraison à examiner pour intégration : {title(pending[0])}.", "Examiner la livraison",
                        lambda ident=pending[0]["id"]: self.mission_requested.emit(ident), "warning")
        elif unknown:
            self._point(f"Présence dans le projet à vérifier : {title(unknown[0])}.", "Ouvrir la mission",
                        lambda ident=unknown[0]["id"]: self.mission_requested.emit(ident), "warning")
        elif running:
            self._point("Mission en cours, aucune intervention actuellement demandée.", "", lambda: None)
        elif active:
            self._point("Mission en attente : consulter sa situation.", "Ouvrir la mission",
                        lambda ident=active[0]["id"]: self.mission_requested.emit(ident))
        elif tree["empty"] and data.get("partial"):
            self._point("Lecture du projet…", "", lambda: None)
        elif is_operation and not tree.get("next"):
            self._point("Diagnostic disponible : examiner les constats et choisir les prochaines actions utiles."
                        if pc_info.get("available") else "Commencer par un diagnostic en lecture seule, sans modifier le PC.",
                        "", lambda: None)
        elif documented and tree.get("roadmap_preview") and (not tree.get("next_id") or tree.get("next_state") == "À actualiser"):
            first = tree["roadmap_preview"][0]
            excerpt = sans_balises(first["text"])
            self._point(documented_objective(excerpt), "Examiner la feuille de route", self.next_step_requested.emit)
            self.point_context.setText(f"Objectif documenté · à confirmer · {first['source']}:{first['line']}")
            self.point_context.setToolTip(repere_texte(first))
            self.point_context.show()
            # Le repère prioritaire reste dans le bandeau, pas une seconde fois dans l'avancement.
            self.progress_box.detail.setText("\n".join(line for line in self.progress_box.detail.text().splitlines()
                                                        if not line.startswith("Priorité documentée")))
        elif tree["empty"] and non_software:
            self._point("Aucune étape du résultat n'est encore confirmée.", "Organiser les étapes",
                        lambda: self.action_requested.emit("fondations", ""))
        elif tree["empty"] and tree["found"]:
            self._point("Des fondations existent dans les fichiers du projet : il reste à les reprendre et à les confirmer.",
                        "Reprendre l'existant", lambda: self.action_requested.emit("reprise", ""))
        elif tree["empty"]:
            self._point("Le référentiel du projet reste à établir.", "Établir les fondations",
                        lambda: self.action_requested.emit("fondations", ""))
        elif tree["next"]:
            self._point(f"Prochaine étape : {tree['next']}", "Voir le chantier",
                        self.next_step_requested.emit)
        else:
            self._point("Aucune étape ouverte sur le périmètre répertorié." if av.get("total") and av.get("ouvertes") == 0 and tree.get("couverture") == "complete"
                        else "Prochaine étape à préciser dans le référentiel." if av.get("total")
                        else "Aucune étape n'est définie.", "Voir la structure",
                        lambda: self.navigate_requested.emit("structure"))

        if (run is not None or tree["waiting"]) and getattr(self, "_lifecycle_state", "active") == "active":
            preview = tree.get("roadmap_preview") or []
            if documented and preview and (not tree.get("next_id") or tree.get("next_state") == "À actualiser"):
                first = preview[0]
                self.roadmap_label.setText(documented_objective(first["text"]))
                self.roadmap_label.setToolTip(repere_texte(first))
                self.roadmap_source.setText(f"Objectif documenté · à confirmer · {first['source']}:{first['line']}")
                self.roadmap_btn.setText("Examiner la feuille de route")
                self.roadmap_line.show()
            elif tree.get("next"):
                self.roadmap_label.setText(documented_objective(tree["next"]))
                self.roadmap_label.setToolTip(sans_balises(tree["next"]))
                self.roadmap_source.setText("Étape du référentiel" + (" · " + tree["next_state"] if tree.get("next_state") else ""))
                self.roadmap_btn.setText("Voir le chantier")
                self.roadmap_line.show()
            if not self.roadmap_line.isHidden():
                self.mission_heading.setText(("Suivi des missions" + (" · " + " · ".join(parts) if parts else ""))
                                             if run is not None else "Proposition en attente")
                self.mission_heading.show()
                # The long project description remains in Description du projet.
                self.objective.setToolTip(self.objective.text())
                if not data.get("partial") and self.about_row.isVisible():
                    self.objective.hide()
                self.next_btn.setObjectName("SoftButton")
                self.next_btn.style().unpolish(self.next_btn)
                self.next_btn.style().polish(self.next_btn)
        if not data.get("partial"):
            self._has_direction = bool((tree.get("next") or documented and tree.get("roadmap_preview"))
                                       and getattr(self, "_lifecycle_state", "active") == "active" and not is_operation)
            if self._has_direction and self.about_row.isVisible():
                self.objective.hide()
                self.hero_subtitle.setText(base.get("branch") or "Dossier du projet")
                self.hero_subtitle.setToolTip(self._project_root)
            self._sync_intent()
        self.pilot_title.setText("Prochaine action" if not self.roadmap_line.isHidden() or self.next_btn.text() else "Situation actuelle")
        self.pilotage_more.set_title("Avancement et missions", meta=self.progress_box.value.text())

        if getattr(self, "_lifecycle_state", "active") == "completed" and not active:
            self._point("Projet déclaré terminé. Les acquis et réserves précédents restent consultables.",
                        "Archiver ou rouvrir", lambda: self.navigate_requested.emit("projects"))
        run = run or (pending[0] if pending else unknown[0] if unknown else runs[0] if runs else None)
        self.mission_box.setVisible(run is not None)
        if run is None:
            self._run_id = ""
        if run is not None:
            self._run_id = run["id"]
            view = overview(run["id"])
            now = view["now"]
            cadre, state, sens = cadre_mission(run, now)      # le même mot et le même sens que Structure et Missions
            fin = verdict(view["run"]) if verdict else None      # la même conclusion que dans Missions, jamais une autre couleur
            if fin:
                from .missions_view import livraison
                state = livraison(view["run"], fin)[1] or fin["titre"]
            if run in pending:
                cadre = "Livraison à intégrer"
            elif run in unknown:
                cadre = "Livraison à vérifier"
                state = "Présence dans le projet non établie"
            valeur = view["progress"] if run["state"] in ACTIVE else None
            # Le pourcentage dit ce qu'il mesure, comme dans Missions : jamais une réussite.
            from .missions_view import scope_text
            perimetre = ("\n" + scope_text(view) if "steps" in view else
                         f"\n{view.get('progress_scope') or 'étapes traitées sur prévues'}") if valeur is not None else ""
            etat_detail = "" if cadre == "Mission en cours" and state == "En cours" else f"  ·  {state}"
            priority_run = decision or (None if tree["waiting"] else obstacle or (pending[0] if pending else None)
                                                   or (unknown[0] if unknown else None))
            same_priority = priority_run is not None and priority_run["id"] == run["id"]
            if same_priority:
                # Le point indique l'intervention et son bouton, la fiche conserve l'objet et les preuves.
                if decision:
                    sentence, facts = pending_mission_context(run, now, title(run))
                    self.next_label.setText(sentence)
                    self.point_context.setText(facts)
                    self.next_btn.setText("Examiner la mission")
                else:
                    self.next_label.setText("Mission bloquée." if obstacle else
                                            "Livraison à examiner pour intégration." if pending else
                                            "Présence dans le projet à vérifier.")
                    self.point_context.setText(compact_objective(title(run), 90))
                self.point_context.setToolTip(sans_balises(title(run)))
                self.point_context.show()
                cadre, etat_detail = "Mission concernée", ""
            self.mission_box.show_state(
                cadre, valeur,
                f"{title(run)}{etat_detail}" + (f"\n{now['title']}" + (f" : {now['lines'][0]}" if now["live"] and now["lines"] else "")
                                if now["title"] and now["title"] != state and not same_priority else "") + perimetre,
                "" if same_priority else "Ouvrir la mission", now["live"],
                "neutral" if same_priority else
                (("danger" if fin["ton"] == "status_alert" else "neutral") if fin else presentation(sens)[2]))
            self.mission_box.open_btn.setVisible(not same_priority)

        from health import CRITICAL, FINE, PARTIAL, STALE
        quality = {} if data.get("partial") else base.get("qualite") or {}
        q_state = quality.get("etat")
        self.quality_summary.setText(("Contrôles directs du dossier : " if non_software else "Vérifications directes du projet : ") + ("lecture en cours…" if data.get("partial") else
                                     quality.get("texte") or "aucune mesure enregistrée."))
        tone = "status_ok" if q_state == FINE else "status_alert" if q_state == CRITICAL else "status_wait" if q_state in (STALE, PARTIAL) else "text_muted"
        self.quality_summary.setStyleSheet(f"color: {PALETTE[tone]};")

        # Le catalogue distingue outils réellement exploités, prêts à servir et candidats.
        used = sum(t.get("pertinence") == "déjà exploité" for t in data["tools"])
        ready = sum(t.get("pertinence") == "prêt à servir" for t in data["tools"])
        candidates = data["candidates"]
        tool_parts = [text for count, text in (
            (used, f"{used} déjà exploité{'s' if used > 1 else ''}"),
            (ready, f"{ready} prêt{'s' if ready > 1 else ''} à servir"),
            (candidates, f"{candidates} à examiner")) if count]
        self.tools_btn.setText("Lecture des outils…" if data.get("partial") else "Outils : lecture impossible" if data["tools_error"]
                               else "Outils du projet" + (" : " + " · ".join(tool_parts) if tool_parts else ""))
        self.tools_btn.setEnabled(not data.get("partial"))
        self.tools_btn.setToolTip(data["tools_error"] or "")

    TONES = {"manque": "status_wait", "ecart": "status_alert"}

    def _fondations(self, tree: dict, base: dict) -> None:
        """Description et fondations : des faits relevés, et seulement les manques utiles à ce projet."""
        from method import plural, short

        project = self._description
        if base["branch"]:   # la branche réelle, pas celle notée à l'ajout du projet
            self.hero_subtitle.setText(f"{base['branch']}  ·  {self._project_root}")
            self.branch_mark.show()
        full = sans_balises(tree["vision"] or project or "")
        self.objective.setText(short(full, 120) if full else self.objective.text())
        said, seen = [("Objectif", tree["vision_full"] or project), ("Dossier", self._project_root),
                      ("Branche", base.get("branch", "")), ("Nature", base["nature"]),
                      ("Présentation du README", base["readme"])], set()
        facts = [(name, text) for name, text in said if text and not (text in seen or seen.add(text))]
        self._remplir(self.about_row, [(name, "ok", text) for name, text in facts])
        self.about_row.setVisible(bool(facts))
        gaps = [sum(state == kind for _, state, _ in base["rows"]) for kind in ("manque", "ecart")]
        note = ", ".join(filter(None, (f"{plural(gaps[0], 'manque')}" if gaps[0] else "",
                                       f"{plural(gaps[1], 'rubrique')} à consolider" if gaps[1] else "")))
        non_software = getattr(self, "_project_kind", "unspecified") in PROJECT_PHASE_LABELS
        self.base_row.set_title("État technique du dossier" if non_software else "Fondations du projet",
                                meta="" if non_software else note,
                                meta_color=PALETTE["text_muted" if non_software else "status_alert" if gaps[1] else "status_wait" if gaps[0] else "text_muted"])
        # La branche est deja dans les fondations ; les versions y restent liees, sans lecture Git supplementaire.
        versions = [(nom, "info", valeur) for nom, valeur in base.get("versions", {}).items()
                    if nom not in ("Dépôt Git", "Branche active") and valeur]
        self._remplir(self.base_row, [*base["rows"], *versions])

    def _remplir(self, row: DisclosureRow, facts: list[tuple[str, str, str]]) -> None:
        if getattr(row, "facts", None) == facts:
            return
        row.facts = facts
        row.clear_body()
        for name, state, text in facts:
            line = QWidget()
            inside = QHBoxLayout(line)
            inside.setContentsMargins(0, 0, 0, 0)
            inside.setSpacing(12)
            title = label(name, "muted", wrap=False)
            title.setFixedWidth(150)
            said = label(("Manque : " if state == "manque" else "À voir : " if state == "ecart" else "") + sans_balises(text), "subtitle")
            if state in self.TONES:
                said.setStyleSheet(f"color: {PALETTE[self.TONES[state]]};")
            said.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            inside.addWidget(title, 0, Qt.AlignmentFlag.AlignTop)
            inside.addWidget(said, 1)
            row.body_layout.addWidget(line)

    def show_request(self, request: dict | None, *, active_project_id: str | None = None) -> None:
        """Suivi de la demande : sans barre ni pourcentage, car la durée restante est inconnue."""
        self.request_card.setVisible(request is not None)
        if request is None:
            return
        # La demande porte toujours son propre projet, même si le reste de
        # l'écran est en cours de rafraîchissement ou si son projet est actif.
        subject = f"{request['project']}  ·  {request['title'] or 'Votre demande'}"
        poser_etat(self.request_card, "danger" if request["error"] else "running")
        actif = self._project_id if active_project_id is None else active_project_id
        if request["project_id"] == actif and not request["error"] and not self._point_is_priority:
            # Ne pas suggérer une autre étape pendant le cadrage, mais préserver une intervention indépendante.
            self.next_label.hide()
            self.point_context.hide()
            self.next_btn.hide()
        if request["error"]:
            self.request_box.show_state("Demande non aboutie", None, f"{subject}. {request['error']}",
                                        "Ouvrir la demande")
            return
        self.request_box.show_state("Demande en cours", None, f"{subject}  ·  {request['activity']}…",
                                    "Suivre la demande", live=True)
        self.request_box.value.setText(f"{request['seconds'] // 60}:{request['seconds'] % 60:02d}")

    def _point(self, text: str, action: str, handler, famille: str = "") -> None:
        poser_etat(self.point, famille)
        self.point.layout().setContentsMargins(*((12, 8, 12, 8) if famille else (0, 0, 0, 0)))
        self.next_label.setText(text)
        self.next_btn.setText(action)
        if action and action not in ("Voir la structure",):
            style = "PrimaryButton"
        else:
            style = "LinkButton"
        if self.next_btn.objectName() != style:
            self.next_btn.setObjectName(style)
            self.next_btn.style().unpolish(self.next_btn)
            self.next_btn.style().polish(self.next_btn)
        self.next_btn.setVisible(bool(action))
        self._next = handler

    def _reset_health(self, scope) -> None:
        """Ne jamais faire suivre un rapport ni un contexte d'action à un autre projet."""
        self._health_generation += 1
        if self._health_stop is not None:
            self._health_stop.set()
            self._health_stop = None
        self._health_scope = scope
        self._health_found = self._health_for = None
        self._last_tree, self._last_base, self._last_tools_err = None, None, ""
        self.health_row.reset_report()
        self._health_busy_changed(self._health_runner.busy())
        self._apply_cursors()

    def _health_busy_changed(self, busy: bool) -> None:
        # Un ancien worker est en train de s'arrêter. Ne pas lancer un second ni laisser un clic sans effet.
        stopping = busy and self._health_stop is None
        self.health_row.go_btn.setEnabled(not stopping)
        if stopping:
            self.health_row.set_title(ANALYSE, meta="arrêt de l’analyse précédente…",
                                      meta_color=PALETTE["text_muted"])
        elif not busy and self._health_stop is None:
            self.health_row.set_running(False)

    def _run_health_analysis(self) -> None:
        import threading
        from health import report

        # Le dossier affiché appartient exclusivement au registre du projet actif.
        scope = self._health_scope
        path_text = getattr(self, "_project_root", "")
        if self._health_runner.busy():
            return
        if not scope or not path_text or not Path(path_text).is_dir():
            self.health_row.set_title(ANALYSE, meta="dossier du projet introuvable", meta_color=PALETTE["status_alert"])
            return
        generation = self._health_generation
        stop_ev = threading.Event()
        self._health_stop = stop_ev
        self.health_row.set_running(True)

        def work():
            return report(path_text, stop=stop_ev)

        def current() -> bool:
            return (self._health_scope == scope and self._health_generation == generation
                    and self._health_stop is stop_ev and not stop_ev.is_set())

        def failed(err: str) -> None:
            if not current():
                return
            self._health_stop = None
            self.health_row.set_running(False)
            self.health_row.set_title(ANALYSE, meta=f"erreur : {err}", meta_color=PALETTE["status_alert"])

        def done(found: object) -> None:
            if not current():
                return
            if (not isinstance(found, dict) or not found.get("projet")
                    or Path(found["projet"]).resolve() != Path(path_text).resolve()):
                failed("rapport du dossier non établi")
                return
            self._health_stop = None
            self._health_found, self._health_for = found, scope
            self._apply_cursors()

        if not self._health_runner.start(work, done, failed):
            self._stop_health_analysis()

    def _stop_health_analysis(self) -> None:
        if self._health_stop is not None:
            self._health_stop.set()
            self._health_stop = None
        self.health_row.set_running(False)
        self._health_busy_changed(self._health_runner.busy())

    def shutdown(self) -> bool:
        self._stop_health_analysis()
        return self._health_runner.shutdown()

    def _on_health_action(self, action: str) -> None:
        if action == "nettoyage local":
            self.cleanup_requested.emit()
        elif action == "structure":
            self.navigate_requested.emit("structure")
        else:
            self.action_requested.emit(action, "")

    def _trigger_smart_action(self, key: str) -> None:
        info = getattr(self, "_cursors", {}).get(key, {})
        if key == "nettoyage" and info.get("direct_cleanup"):
            self.cleanup_requested.emit()
            return
        self.action_requested.emit(key, info.get("context", ""))

    def _apply_cursors(self) -> None:
        from health import project_cursors, stale
        found = self._health_found if self._health_for == self._health_scope else None
        if found is not None:
            reason = stale(found, self._project_root) if found.get("signature") is not None else "version du dossier non établie"
            # Montrer les anciennes lectures comme périmées, mais ne pas les réutiliser pour les cartes.
            if not self._health_runner.busy():
                self.health_row.show_report(found, self._project_root, old=reason)
            if reason:
                found = None
        c = project_cursors(
            found,
            getattr(self, "_last_tree", None),
            getattr(self, "_last_base", None),
            getattr(self, "_last_tools_err", ""),
        )
        self._cursors = c
        non_software = getattr(self, "_project_kind", "unspecified") in PROJECT_PHASE_LABELS
        # Sur un résultat non logiciel, l'absence de tests ou de dépôt n'est pas un constat à afficher.
        is_operation = getattr(self, "_project_kind", "unspecified") == "operation"
        suivis = [key for key in self.health_tiles if not is_operation and (not non_software or key == "documentation")]
        self.health_grid.setVisible(bool(suivis))
        for key, tile in self.health_tiles.items():
            tile.setVisible(key in suivis)
            etat, detail = c[key]["state"], c[key]["detail"]
            if detail == NON_MESURE:
                etat = "neutral"
            # Sans constat, le moteur ne donne que la description du domaine : elle n'apprend rien sur son état.
            tile.show_state(etat, "" if etat == "neutral" and detail in HINTS.values() else detail)
        self.health_grid.set_cards([self.health_tiles[key] for key in suivis])
        annexes = LOGICIEL if non_software else ()
        self.software_grid.set_cards([b for k, b in self.action_buttons.items() if k in annexes])
        main_actions = [k for k in self.action_buttons if k not in annexes]
        if is_operation:
            main_actions.sort(key=lambda k: (k not in ("nettoyage", "optimiser"), k != "nettoyage"))
        self.actions_grid.set_cards([self.action_buttons[k] for k in main_actions])
        self.software_row.setVisible(non_software)
