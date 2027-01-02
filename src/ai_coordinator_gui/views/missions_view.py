"""Vue Missions : suivi en direct, uniquement à partir des états enregistrés."""

from __future__ import annotations

from datetime import datetime

from method import plural
from agents import LEVELS as NIVEAUX_IA
from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..services.coordination import CoordinationService
from ..services.rapport_page import lisible
from ..theme import PALETTE, etat_etape, presentation, sens_situation
from ..viewmodels import CoordinatorViewModel
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.facts import TEINTES, Synthese, chiffres, constat, pastille, poser_etat, text as fait, vider
from ..widgets.icons import icon, pixmap
from ..widgets.pulse import Pulse, beside
from ..widgets.voice_summary import VoiceSummary, spoken_summary
from ..workers import TaskRunner, apart
from .dashboard_view import hairline, label, link
from .scoping_view import PHRASES, phrase, sans_balises

# Les états qui portent un sens viennent de la règle commune (theme.etat_etape) ; « À venir » et « Non nécessaire »
# gardent leurs marques de position dans le plan, sans couleur d'état.
STEP_STATES = {
    "completed": etat_etape("reussi", "Terminé"), "running": etat_etape("actif", "En cours"),
    "pending": ("avenir", "À venir", presentation("neutre")[0]),
    "skipped": ("ignore", "Non nécessaire", "text_muted")}
# « delivered » sans autre fait : un résultat pas encore dans le projet. etat_mission précise Intégrée ou Sans changement.
RUN_STATES = {"queued": "En attente", "running": "En cours", "suspended": "Suspendue",
              "attention": "Votre décision est attendue", "delivered": "En attente d’intégration",
              "cancelled": "Arrêtée"}
ACTIVE = ("queued", "running", "suspended", "attention")
# Un point de fiabilité : ce qu'il vaut, dit en mots, jamais en note. « À corriger » est rouge s'il bloque, jaune s'il attend votre accord.
LEVELS = {"critique": ("À corriger", presentation("bloque")[0]), "a_voir": ("À lire", presentation("vigilance")[0]),
          "confirme": ("Confirmé", presentation("reussi")[0])}


def framing_author_text(step, agent):
    final = (step.get('framing_authorship') or {}).get('final')
    recorded = final if final is not None else step
    model = recorded.get('model') or 'modèle non communiqué'
    if recorded.get('model_source') == 'historical_unique':
        model += ' (historique)'
    level = NIVEAUX_IA.get(recorded.get('level'), 'non renseigné')
    return f'{agent} · {model} · niveau {level}' if agent else ''


def framing_participants(step):
    return [f'{p.get("label", p["agent"])} · {p["model"] or "modèle non communiqué"} · '
            f'niveau {NIVEAUX_IA.get(p["level"], "non renseigné")} · {plural(p["calls"], "appel")} '
            f'({p["rejected"]} rejeté(s))' for p in (step.get('framing_authorship') or {}).get('participants', ())]


def etat_mission(run: dict, integree: bool) -> str:
    """L'état d'une mission dans les sélecteurs et l'historique : un résultat qui modifie des fichiers est
    « En attente d’intégration » tant que le projet ne le contient pas, même contrôlé avec succès.
    Deux références absentes n'établissent pas une absence de changement (même règle que method.outline)."""
    if run["state"] == "delivered":
        if run["base_sha"] and run["head_sha"] == run["base_sha"]:
            return "Analyse terminée" if CoordinationService.analyse_seule(run) else "Sans changement"
        return "Intégrée" if integree else RUN_STATES["delivered"]
    if run["state"] == "cancelled" and integree:
        return "Déjà dans le projet"
    return RUN_STATES[run["state"]]


def livraison(run: dict, vue: dict | None) -> tuple[str, str]:
    """(état en un mot, titre) d'un résultat livré et pas encore intégré, d'après la conclusion du service.

    « Prête à intégrer » suppose un contrôle enregistré et rien de bloquant ; sinon l'état dit ce qui reste à faire.
    Hors de ce cas, les deux textes sont vides et la conclusion du service est gardée telle quelle."""
    attente = RUN_STATES["delivered"]
    if not vue or run["state"] != "delivered" or not vue["titre"].startswith(attente):
        return "", ""
    suite = vue["titre"][len(attente):]
    if vue["ton"] == "status_alert":
        return "À corriger avant intégration", "À corriger avant intégration" + suite
    if not run["review"]:
        return attente, vue["titre"]
    return "Prête à intégrer", "Prête à intégrer" + suite


def etat_affiche(run: dict, now: dict, integree: bool) -> tuple[str, str]:
    """(libellé, sens) de la pastille et de l'entrée courante du sélecteur. Une mission active est dite sur sa
    situation réelle (CoordinationService.etat_situation), comme Structure et Projet ; une mission close garde sa conclusion."""
    if run["state"] in ACTIVE:
        return CoordinationService.etat_situation(now)
    return etat_mission(run, integree), sens_situation(now)
GROUPS = {"En cours": ("running",), "En attente": ("queued", "suspended", "attention"), "À intégrer": ("delivered",)}
PAGE = 30   # missions terminées affichées d'un coup


def count_text(steps: list[dict]) -> str:
    """Un seul périmètre : étapes traitées, dont celles devenues non nécessaires."""
    from orchestrator import FINISHED_STEPS

    done = sum(s["state"] in FINISHED_STEPS for s in steps)
    skipped = sum(s["state"] == "skipped" for s in steps)
    detail = f" (dont {skipped} non nécessaire{'s' if skipped > 1 else ''})" if skipped else ""
    return f"Étapes traitées sur prévues : {done} sur {len(steps)}{detail}"


def scope_text(overview: dict) -> str:
    """Même compte que le déroulement et le pourcentage, y compris les étapes non nécessaires."""
    return count_text(overview["steps"])


def duration_text(seconds: float) -> str:
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds} s"
    if seconds < 3600:
        return f"{seconds // 60} min"
    return f"{seconds // 3600} h {seconds % 3600 // 60:02d}"


def _quand(at: float) -> str:
    return datetime.fromtimestamp(at).strftime("le %d/%m à %H:%M")


def live_text(seconds: float) -> str:
    seconds = int(seconds)
    return duration_text(seconds) if seconds < 60 or seconds >= 3600 else f"{seconds // 60} min {seconds % 60:02d} s"


def left_text(overview: dict) -> str:
    """Fourchette arrondie et ce sur quoi elle repose ; « Inconnue » et sa raison quand elle serait peu sûre.
    Rien seulement hors d'une mission en cours, où aucune durée restante n'est calculée."""
    basis = overview.get("left_basis")
    if overview["left"] is None:
        if basis is None:
            return ""
        if basis["raison"] == "irreguliers":
            return "Inconnue : durées trop irrégulières"
        if basis["raison"] == "peu":
            return (f"Inconnue : {plural(basis['vues'], 'mesure comparable')}, "
                    f"il en faut {basis['minimum']}")
        return "Inconnue"
    low, high = (v / 60 for v in overview["left"])
    if high < 2:
        text = "Moins de 2 min"
    else:
        unit = 5 if high >= 20 else 1
        low, high = unit * int(low // unit), unit * -int(-high // unit)
        text = f"{low} à {high} min" if low else f"Moins de {high} min"
    if basis and basis["mesures"]:
        text += f", d’après {plural(basis['mesures'], 'étape comparable')}"
    return text


ENTIERS = ("Référentiel concerné",)     # ce que la mission change au référentiel reste à côté de la synthèse


class StepRow(QWidget):
    """Une étape cliquable : état, agent, durée réelle, détail replié."""

    def __init__(self) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 7, 0, 7)
        layout.setSpacing(4)
        line = QHBoxLayout()
        line.setSpacing(12)
        self.mark = Pulse()
        names = QVBoxLayout()
        names.setSpacing(1)
        self.title = QLabel()
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setWordWrap(True)
        self.title.setProperty("role", "cardTitle")
        self.agent = QLabel()
        self.agent.setProperty("role", "subtitle")
        names.addWidget(self.title)
        names.addWidget(self.agent)
        self.status = QLabel()
        self.toggle = QPushButton("Détails")
        self.toggle.setObjectName("LinkButton")
        self.toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle.clicked.connect(lambda: self.detail.setVisible(not self.detail.isVisible()))
        line.addWidget(self.mark, 0, Qt.AlignmentFlag.AlignVCenter)
        line.addLayout(names, 1)
        line.addWidget(self.toggle)
        line.addWidget(self.status)
        layout.addLayout(line)
        self.said = QLabel()      # un échec dit en clair, sans ouvrir les détails
        self.said.setTextFormat(Qt.TextFormat.PlainText)
        self.said.setWordWrap(True)
        self.said.setProperty("role", "subtitle")
        self.said.setContentsMargins(32, 0, 0, 0)
        self.said.hide()
        layout.addWidget(self.said)
        self.detail = QLabel()
        self.detail.setTextFormat(Qt.TextFormat.PlainText)
        self.detail.setWordWrap(True)
        self.detail.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.detail.setContentsMargins(32, 2, 0, 6)
        self.detail.hide()
        layout.addWidget(self.detail)

    def update_step(self, step: dict, agent: str, seconds: float, live: bool = False, mission: str = "",
                    explication: tuple[str, str, str] | None = None) -> None:
        detail = step["detail"] or {}
        mark, text, color = STEP_STATES[step["state"]]
        if step["state"] == "running" and not live:      # sans signe d'activité, jamais bleu (même règle que la situation)
            mark, text, color = etat_etape("neutre", text)
        # Une étape exécutée n'est pas forcément une étape réussie.
        if step["state"] == "completed":
            from orchestrator import Orchestrator, collected_only, verification_finished

            results = detail.get("results", [])
            failed = [r for r in results if r["status"] not in ("passed", "ready")]
            collecte = bool(results) and all(collected_only(r) and r["status"] in ("passed", "ready") for r in results)
            incomplete = Orchestrator._cut({"tests": {"results": results}}) or any(
                r["status"] == "passed" and not verification_finished(r) and not collected_only(r) for r in results)
            if collecte:
                mark, text, color = etat_etape("vigilance", "Collecte uniquement")
            elif incomplete:
                mark, text, color = etat_etape("bloque", "Vérification incomplète")
            elif not results and step.get("kind") == "tests":
                mark, text, color = etat_etape("bloque", "Vérification non établie")
            elif not results and step.get("kind") == "baseline":
                mark, text, color = etat_etape("vigilance", "Mesure initiale non établie")
            elif failed and all("nouveaux" in r and not r["nouveaux"] for r in failed):
                mark, text, color = etat_etape("vigilance", "Aucun nouvel échec")
            elif failed:
                mark, text, color = etat_etape("bloque", "Échec constaté")
            elif detail.get("verdict") == "changes":
                mark, text, color = etat_etape("vigilance", "Corrections demandées")
            elif step.get("kind") == "review" and detail.get("verdict") != "approved":
                mark, text, color = etat_etape("bloque", "Contrôle non établi")
        # Mission arrêtée : une étape commencée n'est pas « à venir ».
        started = step["state"] == "pending" and mission in ("suspended", "cancelled") and (seconds >= 1 or step.get("partial"))
        if started and step.get("kind") in ("baseline", "tests", "review"):      # à refaire aussi quand une correction a changé la version
            mark, text, color = etat_etape("vigilance", "À refaire" if mission == "suspended" else "Non terminée")
        elif started:
            mark, text, color = etat_etape("vigilance", "Interrompue")
        elif step["state"] == "pending" and mission == "cancelled":
            text = "Non commencée"
        if explication:
            mark, text, color = etat_etape("bloque" if explication[1] == presentation("bloque")[0] else "vigilance", explication[0])
        self.said.setText(explication[2] if explication else "")
        self.said.setVisible(bool(explication))
        self.mark.show_state(live and step["state"] == "running", color, mark)
        self.status.setText(text)
        # D66 : gris pour un état neutre ou sans suite, vert pour une réussite confirmée (« Terminé »).
        self.status.setStyleSheet(f"color: {PALETTE[color]};")
        self.title.setText(step["title"])
        who = agent if step["agent"] or step["state"] != "skipped" else ""
        framing = step.get("kind") == "framing"
        self.agent.setText(" · ".join(filter(None, (
            framing_author_text(step, who) if framing else who,
            step.get("model") if who and not framing else "", step.get("activity") if who and step["state"] == "running" else "",
            (live_text if step["state"] == "running" else duration_text)(seconds) if seconds >= 1 else "",
            f"{step['attempts']} passages" if step["attempts"] > 1 else "",
            "travail commencé conservé" if started and (step.get("partial") or {}).get("difference") else ""))))
        parts = [detail.get("text", "")]
        participants = framing_participants(step) if framing else []
        if participants:
            parts.append("Appels du cadrage (relais et rejets inclus) :\n" + "\n".join(participants))
        if detail.get("files"):
            parts.append("Fichiers : " + ", ".join(detail["files"]))
        parts += [f"{r['command']} (code {r['code']})\n{r['output'][-3000:]}"
                  for r in detail.get("results", [])]
        # Le choix de l'IA n'est qu'un détail avancé : le nom et l'activité sont déjà sur la ligne de l'étape.
        if step.get("reason"):
            parts.append(f"Détail avancé, choix de l'IA ({agent}) : {step['reason']}.")
        content = "\n\n".join(p for p in parts if p)
        if content != self.detail.text():
            self.detail.setText(content)
        self.toggle.setVisible(bool(content))
        if not content:
            self.detail.hide()


class MissionsView(QWidget):
    """Exécution et interventions : docs/UX_UI_V1.md."""
    analysis_requested = Signal(str)

    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._run_id: str | None = None
        self._rows: list[StepRow] = []
        self._framing_cache = (None, None)  # fixed when an approved framing becomes a mission

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.Shape.NoFrame)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(zone)
        page = QWidget()
        zone.setWidget(page)
        layout = QVBoxLayout(page)
        layout.setContentsMargins(16, 16, 24, 24)
        layout.setSpacing(12)
        self.heading = label("", "subtitle")
        layout.addWidget(self.heading)
        layout.addWidget(label("Missions", "pageTitle"))

        self.numbers = QWidget()
        numbers = QHBoxLayout(self.numbers)
        numbers.setContentsMargins(0, 0, 0, 0)
        numbers.setSpacing(8)
        self.counts: dict[str, QLabel] = {}
        for caption in GROUPS:
            card = QFrame()
            card.setObjectName("Card")
            column = QHBoxLayout(card)
            column.setContentsMargins(10, 5, 10, 5)
            column.setSpacing(4)
            column.addWidget(label(caption, "subtitle"))
            self.counts[caption] = label("0", "cardTitle")
            column.addWidget(self.counts[caption])
            numbers.addWidget(card, 1)
        layout.addWidget(self.numbers)
        self.choice = QComboBox()
        self.choice.currentIndexChanged.connect(self._choisir)
        # Le thème fixe une largeur minimale ; la liste complète suit la fenêtre.
        self.choice.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.choice.setAccessibleName("Mission affichée")
        layout.addWidget(self.choice)

        self.content = QFrame()
        self.content.setObjectName("MissionCard")
        body = QVBoxLayout(self.content)
        body.setContentsMargins(12, 12, 12, 12)
        body.setSpacing(8)
        top = QHBoxLayout()
        self.number, self.state = label("", "eyebrow"), QLabel()
        top.addWidget(self.number, 1)
        top.addWidget(self.state)
        body.addLayout(top)
        self.title = label("", "sectionTitle")
        body.addWidget(self.title)
        self.synthese = Synthese()      # mission finie : la conclusion d'abord ; en cours ou en attente, le bandeau ci-dessous tient ce rôle
        body.addWidget(self.synthese)
        self.voice_summary = VoiceSummary()
        body.addWidget(self.voice_summary)
        # La demande telle qu'elle a été écrite, avec les réponses et décisions
        self.request = DisclosureRow("Lire la demande complète", show_top_hairline=False)

        # Ce qui se passe vraiment maintenant, ou ce qui est attendu et pourquoi
        self.now = QFrame()
        line = QHBoxLayout(self.now)
        line.setContentsMargins(12, 10, 12, 10)
        line.setSpacing(10)
        self.pulse = Pulse()
        line.addWidget(self.pulse, 0, Qt.AlignmentFlag.AlignTop)
        said = QVBoxLayout()
        said.setSpacing(3)
        self.now_title, self.now_text = label("", "cardTitle"), label("", "subtitle")
        self.now_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        said.addWidget(self.now_title)
        said.addWidget(self.now_text)
        self.now_action = label("", "cardTitle")
        said.addWidget(self.now_action)
        self.now_more, self.now_whole = DisclosureRow("Message complet"), fait("", "subtitle")
        self.now_more.body_layout.addWidget(self.now_whole)
        self.now_more.hide()
        said.addWidget(self.now_more)
        self.choices = DisclosureRow("Motifs et conséquences des choix", show_top_hairline=False)      # mission arrêtée : les points, le conseil, puis ce que chaque bouton entraîne
        self.choices_layout = self.choices.body_layout
        self.choices_layout.setContentsMargins(0, 4, 0, 0)
        self.choices_layout.setSpacing(6)
        said.addWidget(self.choices)
        self._decision: tuple | None = None
        line.addLayout(said, 1)
        body.addWidget(self.now)
        self.metrics: dict[str, QLabel] = {}
        self.metrics["progress"], self.steps_count = label("", "cardTitle"), label("", "subtitle", wrap=False)
        self.progress_scope = label("", "subtitle")
        progress_line = QHBoxLayout()
        progress_line.addWidget(self.metrics["progress"])
        progress_line.addWidget(self.progress_scope, 1)
        body.addLayout(progress_line)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        body.addWidget(self.bar)
        metrics = QHBoxLayout()
        metrics.setSpacing(16)
        self.cells: dict[str, QWidget] = {}   # chacune n'apparaît que si elle apprend quelque chose
        for key, caption in (("elapsed", "Temps écoulé"), ("left", "Temps restant estimé"),
                             ("cost", "Coût constaté")):
            self.cells[key] = QWidget()
            column = QVBoxLayout(self.cells[key])
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(4)
            column.addWidget(label(caption, "subtitle"))
            self.metrics[key] = label("", "sectionTitle")
            column.addWidget(self.metrics[key])
            column.addStretch()
            metrics.addWidget(self.cells[key], 1)
        # L’intervention est désormais dans le bandeau, mais reste un indicateur de la fiche.
        self.cells["action"] = self.metrics["action"] = self.now_action
        self.metrics["left"].setToolTip(
            "Fourchette tirée des étapes déjà faites sur ce projet, avec leur nombre. « Inconnue » et sa raison tant qu'elle serait trop incertaine.")
        self.metrics["elapsed"].setToolTip("Temps de travail de la mission, sans le cadrage ni les pauses.")
        self.metrics["cost"].setToolTip("Dépense constatée en plus de vos abonnements.")
        self.progress = [self.metrics["progress"], self.progress_scope, self.bar]
        body.addLayout(metrics)
        self.notice = label()
        self.notice.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.addWidget(self.notice)
        # Le rapport confronté aux faits enregistrés, calculé ici, sans IA
        self.more = DisclosureRow("Demande, fiabilité et diagnostic", show_top_hairline=False)
        self.trust = DisclosureRow("Fiabilité du rapport", show_top_hairline=False)
        self.trust_text = label("", "subtitle")
        self.result = QWidget()
        self.result_layout = QVBoxLayout(self.result)
        self.result_layout.setContentsMargins(0, 0, 0, 0)
        self.result_layout.setSpacing(8)
        self._result = None
        body.addWidget(self.result)
        body.addWidget(self.trust_text)
        for row in (self.request, self.trust):
            self.more.body_layout.addWidget(row)
        body.addWidget(self.more)
        self.publication_text = label("", "subtitle")
        self.publication_choice = link("Autoriser la publication automatique")
        self.publication_choice.clicked.connect(self._publication_choice)
        self.publication_retry = link("Réessayer la publication")
        self.publication_retry.clicked.connect(self._publication_retry)
        body.addWidget(self.publication_text)
        publication_actions = QHBoxLayout()
        publication_actions.addWidget(self.publication_choice)
        publication_actions.addWidget(self.publication_retry)
        publication_actions.addStretch(1)
        body.addLayout(publication_actions)
        self._trust, self._trust_runner = None, TaskRunner(self)
        self._deep_control = None
        self._deep_runner, self.deep_text = TaskRunner(self), label("", "subtitle")
        body.addLayout(beside(self.deep_text, self._deep_runner))
        self.wait_text, self.wait_off = label("", "subtitle"), link("Annuler ce contrôle programmé")
        self.wait_off.clicked.connect(self._annuler_controle)
        body.addWidget(self.wait_text)
        body.addWidget(hairline())
        line = QHBoxLayout()
        line.addWidget(label("Déroulement de la mission", "sectionTitle"), 1)
        line.addWidget(self.steps_count)
        self.steps_link = link("Afficher les étapes")
        self.steps_link.clicked.connect(lambda: self._replier(not self.steps_box.isHidden()))
        line.addWidget(self.steps_link)
        body.addLayout(line)
        self.steps_box = QWidget()
        self.steps_layout = QVBoxLayout(self.steps_box)
        self.steps_layout.setContentsMargins(0, 0, 0, 0)
        self.steps_layout.setSpacing(0)
        body.addWidget(self.steps_box)

        # Sous la fiche comme dans la maquette, mais toujours visibles quand la liste défile
        # Le statut et le retrait d'un accord restent visibles près des actions,
        # même sur une petite fenêtre. Le détail daté reste dans la fiche.
        self.control_footer = QWidget()
        footer = QHBoxLayout(self.control_footer)
        footer.setContentsMargins(16, 0, 24, 0)
        footer.setSpacing(8)
        self.control_status = label("", "subtitle")
        footer.addWidget(self.control_status, 1)
        footer.addWidget(self.wait_off, 0, Qt.AlignmentFlag.AlignRight)
        self.control_footer.hide()
        outer.addWidget(self.control_footer)
        self.commands = QWidget()
        actions = QHBoxLayout(self.commands)
        actions.setContentsMargins(16, 8, 24, 16)
        actions.setSpacing(8)
        self.buttons: dict[str, QPushButton] = {}
        for key, text, name, mark, handler in (
                ("resume", "Reprendre", "PrimaryButton", "reprendre", self._reprendre),
                ("manual", "Ne pas reprendre seule", "", "", self._reprise_manuelle),
                ("integrate", "Intégrer au projet", "PrimaryButton", "depot", self._integrer),
                ("publish", "Option avancée : envoyer la branche / ouvrir une demande de fusion", "", "depot", self._publier),
                ("deepen", "Approfondir le contrôle", "", "audit", self._approfondir),
                ("report", "Ouvrir le rapport", "", "rapport", self._rapport),
                ("force", "Livrer malgré les réserves", "", "", self._forcer),
                ("suite", "Ne pas enchaîner la suite", "", "", self._arreter_suite),
                ("suspend", "Suspendre", "", "suspendre", self._suspendre),
                ("stop", "Arrêter", "", "arreter", self._arreter)):
            button = QPushButton(text)
            if name:
                button.setObjectName(name)
            if mark:
                button.setIcon(icon(mark, PALETTE["text_primary"]))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(handler)
            if key == "publish":
                self.more.body_layout.addWidget(button)
            else:
                actions.addWidget(button, 1)
            self.buttons[key] = button
        outer.addWidget(self.commands)
        layout.addWidget(self.content)

        # Les deux derniers faits ; la suite se déplie
        self.activity = QWidget()
        recent = QVBoxLayout(self.activity)
        recent.setContentsMargins(0, 4, 0, 0)
        recent.setSpacing(8)
        line = QHBoxLayout()
        line.addWidget(label("Activité récente", "sectionTitle"), 1)
        self.activity_btn = link()
        self.activity_btn.clicked.connect(self._deplier)
        line.addWidget(self.activity_btn)
        recent.addLayout(line)
        self.activity_card = QFrame()
        self.activity_card.setObjectName("OutlineCard")
        recent.addWidget(self.activity_card)
        QVBoxLayout(self.activity_card).setContentsMargins(12, 4, 12, 4)
        self._events, self._all_events = -1, False
        layout.addWidget(self.activity)
        # Les commandes techniques n'intéressent que le dépannage
        self.diagnostic = DisclosureRow("Diagnostic avancé", show_top_hairline=False)
        self.commands_text = label("", "subtitle")
        self.commands_text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.diagnostic.body_layout.addWidget(self.commands_text)
        self.buttons["commands"] = link("Remplacer la commande de tests")
        self.buttons["commands"].clicked.connect(self._modifier_tests)
        self.diagnostic.body_layout.addWidget(self.buttons["commands"], 0, Qt.AlignmentFlag.AlignLeft)
        self.more.body_layout.addWidget(self.diagnostic)
        self._shown = None
        self._visible_scope = None
        self.empty = label("Aucune mission pour ce projet. Décrivez votre demande dans Projet, "
                           "puis confirmez la proposition.", "subtitle")
        layout.addWidget(self.empty)
        # Ce qui est fini se replie : rapports et contrôles programmés y restent accessibles
        self.history = DisclosureRow("Missions terminées")
        layout.addWidget(self.history)
        self._closed: list[str] = []
        self._opened: str | None = None
        layout.addStretch(1)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self.recharger()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        if self._run_id in self._closed and self._run_id != self._opened:
            self._run_id = None   # intégrée depuis : repliée au retour sur la page
        self._opened = None
        self.recharger()
        self._timer.start()

    def hideEvent(self, event) -> None:  # type: ignore[override]
        self._timer.stop()
        self.voice_summary.stop()
        super().hideEvent(event)

    def ouvrir(self, run_id: str) -> None:
        self._run_id = self._opened = run_id
        self.recharger()

    def recharger(self) -> None:
        service, project = self._vm.coordination, self._vm.get_active_project()
        runs = (service.runs.runs(project.coordination_id)
                if service and project and project.coordination_id else [])
        self.choice.blockSignals(True)
        self.choice.clear()
        closed = service.closes(runs) if runs else []
        self._closed = [r["id"] for r in closed]
        current = sorted((r for r in runs if r["id"] not in self._closed), key=lambda r: r["state"] == "delivered")   # à suivre d'abord
        if not any(r["id"] == self._run_id for r in runs):
            self._run_id = min(current, key=lambda r: self._priorite(service, r))["id"] if current else None
        listed = current + [r for r in closed if r["id"] == self._run_id]
        for run in listed:
            self.choice.addItem(self._entree(run), run["id"])
        self.choice.setCurrentIndex(self.choice.findData(self._run_id))
        self.choice.blockSignals(False)
        self.choice.setVisible(len(listed) > 1)
        self._historique(closed)
        shown = self._run_id is not None
        scope = self._selection_scope()
        if scope != self._visible_scope:
            self.deep_text.setText("")
            self._visible_scope = scope
        if not shown:
            self.voice_summary.set_summary(None, '')
        self.heading.setText(project.name if project else "Aucun projet")
        for caption, states in GROUPS.items():
            self.counts[caption].setText(str(sum(r["state"] in states and r["id"] not in self._closed for r in runs)))
        self.numbers.setVisible(len(runs) > 1)   # une seule mission : sa fiche dit déjà tout
        self._numbers = {run["id"]: len(runs) - index for index, run in enumerate(runs)}
        self._events = -1
        self.content.setVisible(shown)
        self.activity.setVisible(shown)
        self.diagnostic.setVisible(shown)
        self._shown = None
        self._trust = None
        self.commands.setVisible(shown)
        self.control_footer.hide()
        if project is not None and getattr(project, "kind", "") == "operation":
            self.empty.setText("Aucune mission en cours pour cette opération. Utilisez les outils rapides depuis Projet, "
                               "ou formulez une demande si une mission est nécessaire.")
        else:
            self.empty.setText("Aucune mission en cours. Décrivez votre prochaine demande dans Projet." if runs else
                               "Aucune mission pour ce projet. Décrivez votre demande dans Projet, puis confirmez la proposition.")
        self.empty.setVisible(not shown)
        self._tick()

    @staticmethod
    def _priorite(service, run: dict) -> int:
        """Même ordre métier que Projet, sur les mêmes observations ; ordre stable à égalité."""
        if run["state"] in ACTIVE:
            text, sense = service._etat(run)
            if text == RUN_STATES["attention"] or run["state"] == "attention":
                return 0
            if sense == "bloque":
                return 1
            if sense == "actif":
                return 2
            return 5
        presence = service._dans_le_projet(run)
        return 3 if presence is False else 4 if presence is None else 6

    def _historique(self, closed: list[dict]) -> None:
        self.history.setVisible(bool(closed))
        self.history.clear_body()
        self.history.set_title("Missions terminées", meta=str(len(closed)))
        self._page_historique(closed)

    def _page_historique(self, closed: list[dict]) -> None:
        """Les plus récentes, puis la suite sur demande : aucune n'est cachée, le reste est compté."""
        service = self._vm.coordination
        for run in closed[:PAGE]:
            # L'intégration est un fait de l'historique (le même que closes) : jamais déduite du seul rangement ici.
            state = etat_mission(run, bool(service.engine.integrated(run["id"])))
            planned = service.planned_control(run["id"])
            line = QHBoxLayout()
            line.addWidget(label(f"{datetime.fromtimestamp(run['created_at']):%d/%m %H:%M} · {state} · {service.titre(run)}"
                                 + (f" · contrôle indépendant programmé {_quand(planned)}" if planned else ""), "subtitle"), 1)
            button = link("Ouvrir")
            button.clicked.connect(lambda _checked=False, i=run["id"]: self.ouvrir(i))
            line.addWidget(button)
            holder = QWidget()
            line.setContentsMargins(0, 0, 0, 0)
            holder.setLayout(line)
            self.history.body_layout.addWidget(holder)
        if closed[PAGE:]:
            suite = link(f"Afficher la suite ({len(closed) - PAGE})")

            def montrer() -> None:
                self.history.body_layout.removeWidget(suite)
                suite.deleteLater()
                self._page_historique(closed[PAGE:])
            suite.clicked.connect(montrer)
            self.history.body_layout.addWidget(suite)

    def _entree(self, run: dict, now: dict | None = None) -> str:
        """Une entrée du sélecteur ; l'entrée courante, avec sa situation, dit le même mot que la pastille."""
        when = datetime.fromtimestamp(run["created_at"]).strftime("%d/%m %H:%M")
        service = self._vm.coordination
        integree = run["state"] in ("delivered", "cancelled") and bool(service.engine.integrated(run["id"]))
        state = etat_mission(run, integree) if now is None else etat_affiche(run, now, integree)[0]
        if run["state"] == "delivered" and not integree:
            trust = (self._trust or (None, None))[1] if run["id"] == self._run_id else None
            state = livraison(run, service.synthese(run, trust or {}))[0] or state
        return f"{when} · {state} · {service.titre(run)}"

    def _choisir(self, index: int) -> None:
        self._run_id = self.choice.itemData(index)
        self._trust = None
        self._visible_scope = self._selection_scope()
        self.deep_text.setText("")
        self._tick()

    def _tick(self) -> None:
        if self._run_id is None:
            return
        service = self._vm.coordination
        view = service.overview(self._run_id)
        run, steps = view["run"], view["steps"]
        fid = run.get("framing_id")
        cache_key = (getattr(service.runs, "path", None), fid)
        if fid and self._framing_cache[0] != cache_key:
            evidence = service.runs.framing_authorship(fid)
            self._framing_cache = (cache_key, {**evidence, "participants": [
                {**p, "label": service.agent_label(p["agent"])} for p in evidence["participants"]]})
        if fid and self._framing_cache[1] is not None:
            evidence = self._framing_cache[1]
            final = evidence.get("final")
            steps = [{**s, "framing_authorship": evidence, **({"agent": final["agent"]} if final else {})}
                     if s["kind"] == "framing" else s for s in steps]
        state, current = run["state"], view["now"]
        if self._shown not in (None, (run["id"], state)):
            self.recharger()   # compteurs et liste suivent le même changement
            return
        if self._shown is None:
            self._shown = (run["id"], state)
            # Une fois livrée, le résultat passe avant son déroulement ; en cours, les étapes sont l'essentiel.
            self.steps_link.setVisible(state == "delivered")
            self._replier(state == "delivered")
            self.request.clear_body()
            for who, text in service.request_text(run["id"]):
                self.request.body_layout.addWidget(label(who, "muted"))
                said = label(text)
                said.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                self.request.body_layout.addWidget(said)
            self.commands_text.setText("Tests lancés par le coordinateur : " + (service.run_commands(run["id"]) or "aucun")
                                       + f"\nMission {run['id']}, branche {run['branch']}")
        self.title.setText(service.titre(run))
        self.choice.setItemText(self.choice.currentIndex(), self._entree(run, current))
        self.metrics["progress"].setText(f"{view['progress']} %")
        self.progress_scope.setText(scope_text(view))
        fini = state in ("delivered", "cancelled")      # « 100 % » dirait une exécution, pas une réussite
        for widget in self.progress:
            widget.setVisible(not fini)
        self._mesure("elapsed", "" if fini else duration_text(view["elapsed"]))
        self._mesure("left", left_text(view))
        self.bar.setValue(view["progress"])
        needs_user = state in ("attention", "suspended")
        planned = current["kind"] == "attente"
        # La même règle que Projet et Structure : une reprise automatique reste grise, « En cours » suppose une activité.
        text, sens = etat_affiche(run, current, fini and bool(service.engine.integrated(run["id"])))
        couleur, _, tone = presentation(sens)
        self.state.setText(text)
        pastille(self.state, tone)
        self.number.setText(f"MISSION {self._numbers.get(self._run_id, 0):03d}")
        self.steps_count.setText(count_text(steps) + (f"  ·  {duration_text(view['elapsed'])}" if state in ("delivered", "cancelled") else ""))
        self.now_action.setText("Intervention : " + current["action"] if current["action"] not in ("Aucune", "Votre décision") else "")
        self.now_action.setVisible(bool(self.now_action.text()))
        self.now.setVisible(current["kind"] != "fin")
        poser_etat(self.now, tone)
        self.now_title.setText(current["title"])
        self.now_title.setVisible(bool(current["title"] and current["title"] != text
                                       and not (current["kind"] == "decision" and current["title"] == "Votre décision est nécessaire")))
        self.now_text.setText("\n".join(line for line in current["lines"] if line))
        self.now_text.setVisible(bool(self.now_text.text()))
        whole = sans_balises(current.get("entier", ""))
        if whole != self.now_whole.text():
            self.now_whole.setText(whole)
        self.now_more.setVisible(bool(whole))
        # La situation porte la conclusion du rapprochement : quand elle change, la décision affichée est relue.
        self._choix(run if state == "attention" else None, tuple(current["lines"]))
        self.pulse.show_state(current["live"], couleur)
        events = service.runs.events(self._run_id)
        # L'intégration est un fait de l'historique : une fois faite, elle n'est plus proposée.
        joined, sent = service.engine.integrated(run["id"]), service.engine.sent(run["id"])
        text = "\n".join(filter(None, (joined and joined + " C'est l'état de ce PC." or (run["message"] if current["kind"] == "fin" and state == "cancelled" else ""),
                                       sent, service.dit_objectif(run))))
        self.notice.setText(text.strip())
        self.notice.setVisible(bool(text.strip()))
        while len(self._rows) < len(steps):
            row = StepRow()
            self.steps_layout.insertWidget(len(self._rows), row)
            self._rows.append(row)
        now = datetime.now().timestamp()
        for index, row in enumerate(self._rows):
            row.setVisible(index < len(steps))
            if index < len(steps):
                step = steps[index]
                spent = step["duration_s"] + (now - step["running_since"] if step["running_since"] else 0)
                row.update_step(step, service.agent_label(step["agent"]), spent, current["live"], state,
                                service.explication(run, steps, step))
        amount = f"{run['spent']:.2f} €".replace(".", ",") if run["spent"] else ""
        if run["spent_unknown"]:
            amount = f"Inconnu ({run['spent_unknown']})"
        self._mesure("cost", amount)
        if len(events) != self._events:
            self._events = len(events)
            self._activite(events)
        busy = view["executing"] or self._deep_runner.busy()
        delivered = state == "delivered" and run["head_sha"] != run["base_sha"]
        self._controle(run, steps)
        self._fiabilite(delivered)
        trust = (self._trust or (None, None))[1] or {}
        conclusion = self._synthese(run, trust)
        self.synthese.montrer(conclusion)
        if conclusion and conclusion.get("etat"):
            self.state.setText(conclusion["etat"])
        self.voice_summary.set_summary(run['id'], spoken_summary(self.state.text(), current, conclusion))
        if conclusion:
            pastille(self.state, TEINTES[conclusion["ton"]][1])
        waiting = trust.get("attente", "") if delivered and not self._deep_runner.busy() else ""
        from orchestrator import advanced_review_for
        auto_state = service.auto_control_state(run)
        auto_waiting = auto_state in ("pending", "planned")
        proved = advanced_review_for(run, steps)
        if proved:
            # The stored grant can remain pending while a paused mission is not yet delivered.
            # Do not change consent or pretend a second control is still needed for this revision.
            waiting = ("Contrôle obtenu sur cette version. L'accord reste valable pour une éventuelle nouvelle révision ou suite autorisée."
                       if auto_waiting else "")
        elif auto_waiting and not waiting and not self._deep_runner.busy():
            waiting = "Contrôle approfondi automatique autorisé, en attente."
        self.wait_text.setText(waiting)
        self.wait_text.setVisible(bool(waiting))
        self.wait_off.setText("Retirer l'accord restant" if proved and auto_waiting else
                              "Retirer l'accord de contrôle" if auto_waiting else "Annuler ce contrôle programmé")
        scheduled = bool(service.planned_control(run["id"])) if waiting or auto_state == "planned" else False
        withdraw = auto_waiting or bool(waiting and scheduled)
        self.wait_off.setVisible(withdraw)
        short = ("Contrôle approfondi : obtenu sur cette version · accord retiré" if proved and auto_state == "revoked" else
                 "Contrôle approfondi : obtenu sur cette version" if proved and (auto_waiting or state == "suspended") else
                 "Contrôle approfondi automatique : accord actif" if auto_waiting and self._deep_runner.busy() else
                 "Contrôle approfondi automatique : programmé" if auto_state == "planned" and scheduled else
                 "Contrôle approfondi automatique : en attente" if auto_waiting else
                 "Contrôle approfondi programmé" if withdraw else
                 "Accord de contrôle approfondi retiré" if auto_state == "revoked" else "")
        self.control_status.setText(short)
        self.control_footer.setVisible(bool(short))
        # Une mission que sa précédente retient démarre seule : « Reprendre » ne lui est pas proposé.
        shown = {"manual": bool(planned), "resume": needs_user or state == "queued" and current["kind"] != "file", "commands": needs_user,
                 "force": state == "attention",
                 "suite": service.suite_en_attente(run),
                 "suspend": state == "running", "stop": state not in ("delivered", "cancelled"),
                 "report": bool(run["report"]),
                 "deepen": bool(delivered and trust and trust.get("a_approfondir", not trust["independant"])),      # option avancée, sobre si rien ne l'exige
                 "publish": bool(delivered and not sent
                                 and service.a_un_distant(run["root"])),
                 "integrate": delivered and not joined}
        for key, button in self.buttons.items():
            button.setVisible(shown[key])
            button.setEnabled(key in ("suspend", "stop", "suite", "report") or not busy)
        from orchestrator import STABLE
        possible = bool(run["base_branch"] and not STABLE.fullmatch(run["base_branch"])
                        and service.a_un_distant(run["root"]))
        enabled = service.auto_publication_enabled(run["id"])
        publication = service.publication_status(run) if joined else None
        self.publication_choice.setVisible(possible or enabled)
        self.publication_choice.setEnabled(not busy)
        self.publication_choice.setText("Révoquer la publication automatique" if enabled else "Autoriser la publication automatique")
        self.publication_text.setVisible(possible or enabled or bool(publication))
        self.publication_text.setText(publication["message"] if publication else
                                      "Publication automatique après intégration : autorisée pour ce projet et cette branche."
                                      if enabled else "Publication automatique après intégration : désactivée.")
        publication_tone = ("status_wait" if publication and publication["status"] in ("failed", "blocked")
                            else "status_ok" if publication else "text_secondary")
        self.publication_text.setStyleSheet(f"color: {PALETTE[publication_tone]};")
        self.publication_retry.setVisible(bool(joined and enabled and publication
                                              and publication["status"] in ("failed", "blocked")))
        self.publication_retry.setEnabled(not busy)
        # Approfondir : toujours possible, mis en avant seulement si le résultat n'est pas déjà vert (intégré et accepté, ou contrôlé).
        besoin = not conclusion or conclusion["ton"] != "status_ok" or bool(trust.get("bloque"))
        self.buttons["deepen"].setText("Approfondir le contrôle" if besoin else "Contrôle avancé")
        self.buttons["deepen"].setToolTip("" if besoin else "Option avancée, non nécessaire ici : faire relire ce résultat par une autre IA.")
        if trust.get("bloque"):
            self.buttons["integrate"].setEnabled(False)
            self.buttons["publish"].setEnabled(False)

    def _synthese(self, run: dict, trust: dict) -> dict | None:
        """Le service dit les faits ; ici, seuls les balises et la longueur sont adaptés à un coup d'œil."""
        vue = self._vm.coordination.synthese(run, trust)
        if vue:
            etat, titre = livraison(run, vue)
            vue.update(etat=etat, titre=titre or vue["titre"])
            vue["resultat"] = sans_balises(vue["resultat"])
            vue["points"] = [(phrase(said), tone) for said, tone in vue["points"]]
        return vue

    def _choix(self, run: dict | None, situation: tuple = ()) -> None:
        """La décision expliquée ; le bouton conseillé est le seul mis en avant."""
        key = run and (run["id"], run["head_sha"], run["corrections"], situation)
        self.choices.setVisible(bool(run))
        if key == self._decision:
            return
        self._decision = key
        self.choices.set_expanded(False)
        vider(self.choices_layout)
        found = self._vm.coordination.decision(run) if run else None
        for name in ("resume", "force"):
            button, strong = self.buttons[name], "PrimaryButton" if (found["conseil"] if found else "resume") == name else ""
            if button.objectName() != strong:
                button.setObjectName(strong)
                button.style().unpolish(button)
                button.style().polish(button)
        if not found:
            return
        for point in found["points"][:3]:
            self.choices_layout.addWidget(constat(phrase(point), "status_wait"))
        if len(found["points"]) > 3:
            self.choices_layout.addWidget(label(f"Et {len(found['points']) - 3} autres, plus bas dans « Résultat du contrôle ».", "muted"))
        names = {"wait": "Laisser en attente", **{k: text for k, text, *_ in found["choix"]}}
        self.choices.set_title(f"Conseillé : {names[found['conseil']]} · Motifs et conséquences")
        self.choices_layout.addWidget(label(f"Conseillé : {names[found['conseil']]}. {found['raison']}", "cardTitle"))
        for name, text, quotas, qualite, suite in found["choix"]:
            self.choices_layout.addWidget(label(text, "cardTitle" if name == found["conseil"] else ""))
            self.choices_layout.addWidget(label(f"Consommation : {quotas}\nRésultat : {qualite}\nEnsuite : {suite}", "subtitle"))
            self.buttons[name].setToolTip(f"{quotas} {suite}")

    def _replier(self, cacher: bool) -> None:
        self.steps_box.setVisible(not cacher)
        self.steps_link.setText("Afficher les étapes" if cacher else "Masquer les étapes")

    def _controle(self, run: dict, steps: list[dict]) -> None:
        """Résultat du contrôle et rapport lisible sur place ; le fichier technique reste accessible."""
        self.result.setVisible(bool(run["review"]))
        # Tout ce qui change un constat : sans cela, le volet gardait le premier contrôle pendant que la mission corrigeait.
        key = (run["id"], run["state"], run["head_sha"], run["corrections"], len(run["controls"] or []), str(run["accepted"]), str((run["review"] or {}).get("commit")),
               str((run["tests"] or {}).get("commit")), tuple(s["state"] for s in steps), bool(run["review"]) and self._vm.coordination.engine.integrated(run["id"]))
        if not run["review"] or key == self._result:
            return
        self._result, service = key, self._vm.coordination
        found, bilan = service.controle(run) | service.restitution(run), service.bilan(run, steps)
        combien = lambda *titres: sum(len(g["lignes"]) for g in bilan["groupes"] if g["titre"] in titres)
        ouverts, remarques = combien("À régler", "En cours de correction", "Resté ouvert"), combien("Remarques")      # les mêmes comptes que la phrase
        vider(self.result_layout)
        analyse = service.analyse_seule(run)
        analyses = service.resultats_analyse(run) if analyse else []
        if analyse:
            self.result_layout.addWidget(fait("Résultat de l’analyse", "sectionTitle"))
            for a in analyses:
                self.result_layout.addWidget(fait(a["titre"], "cardTitle"))
                self.result_layout.addWidget(fait(sans_balises(service.extrait_analyse(a["texte"]))))
                complet = DisclosureRow("Texte complet de l'analyse")
                complet.body_layout.addWidget(fait(sans_balises(a["texte"])))
                self.result_layout.addWidget(complet)
            if analyses:
                actualiser = QPushButton("Préparer la mise à jour de Structure")
                actualiser.setObjectName("SoftButton")
                actualiser.clicked.connect(lambda _checked=False, ident=run["id"]: self.analysis_requested.emit(ident))
                self.result_layout.addWidget(actualiser, 0, Qt.AlignmentFlag.AlignLeft)
            self.result_layout.addWidget(fait(
                f"Vérifications techniques avant l'analyse : {found['verifications']}/{found['lancees']} réussies."
                if found["lancees"] else "Aucune vérification technique enregistrée avant l'analyse.", "subtitle"))
            if not (run.get("review") or {}).get("agent"):
                self.result_layout.addWidget(fait("Les vérifications techniques ne valident pas les conclusions de l'analyse.", "subtitle"))
        else:
            self.result_layout.addWidget(chiffres([
            (("≥ " if found.get("tests_minimum") else "") + f"{found['tests']:,}".replace(",", "\u202f"), "Tests réussis", "status_ok") if found["tests"] else
            (f"{found['verifications']}/{found['lancees']}", "Vérifications réussies", "status_ok" if found["verifications"] == found["lancees"] else "status_alert")
            if found["lancees"] else ("Aucun", "Test lancé", "status_wait"),
            # Zéro n'est vert que vérifications complètes, contrôle à jour et rien de bloquant ; sinon il reste neutre.
            (str(ouverts), "Blocage" if ouverts < 2 else "Blocages", "status_alert" if bilan["ton"] == "status_alert" else
             "status_ok" if bilan.get("zero_vert") and not ouverts else "text_primary"),
            (str(remarques), "Remarque" if remarques < 2 else "Remarques", "text_primary")]))
        # La synthèse dit déjà ce qui compte ; ici, chaque anomalie en entier, avec la commande qui la prouve.
        resume = [sans_balises(p) for p in PHRASES.split(found["resume"]) if p]
        if bilan["groupes"]:
            self.result_layout.addWidget(fait("Anomalies et remarques", "sectionTitle"))
            self.result_layout.addWidget(constat(bilan["phrase"], bilan["ton"]))
            self.result_layout.addWidget(fait(bilan["action"], "cardTitle"))
        for groupe in bilan["groupes"]:
            volet = DisclosureRow(groupe["titre"], meta=str(len(groupe["lignes"])), meta_color=PALETTE[groupe["ton"]])
            volet.body_layout.addWidget(fait(groupe["sens"], "subtitle"))
            natures = {ligne.get("nature", "") for ligne in groupe["lignes"]}
            details, nature = DisclosureRow("Détails techniques", show_top_hairline=False), "Points mineurs" if natures == {"Points mineurs"} else ""      # seul, ce titre ne dit rien
            for ligne in groupe["lignes"]:
                if ligne.get("nature", nature) != nature:
                    nature = ligne["nature"]
                    volet.body_layout.addWidget(fait(nature, "cardTitle"))
                volet.body_layout.addWidget(constat(sans_balises(ligne["dit"]), groupe["ton"]))
                if ligne["preuve"].strip(" :"):
                    details.body_layout.addWidget(fait(sans_balises(ligne["preuve"]).strip(" :"), "subtitle"))
            if details.body_layout.count():
                volet.body_layout.addWidget(details)
            volet.set_expanded(groupe["ouvert"])      # rien de grave ne reste replié
            self.result_layout.addWidget(volet)
        fichiers = list(dict.fromkeys(f for s in steps for f in (s["detail"] or {}).get("files", [])))
        agents = [f"{s['title']} : " + (framing_author_text(s, service.agent_label(s['agent'])) if s["kind"] == "framing" else
                  service.agent_label(s['agent']) + (f" · {s['model']}" if s.get("model") else ""))
                  for s in steps if s["agent"]]
        agents += ["Appels du cadrage : " + line for s in steps if s["kind"] == "framing" for line in framing_participants(s)]
        preuves = DisclosureRow("Preuves et détails techniques", meta=", ".join(filter(None, (
            f"{len(found['remplis'])} critères remplis" if len(found["remplis"]) > 1 else "", plural(len(fichiers), "fichier") if fichiers else ""))))
        for title, lines in (("Avis complet du contrôle", resume), ("Historique des contrôles", bilan["controles"]), ("Vérifications lancées", [f"{service.engine.shown_command(run, r)} : {service.engine._verdict(run, r)}" for r in (run["tests"] or {}).get("results", [])]),
                             ("Référentiel concerné", found["referentiel"]), ("Critères remplis", [c["criterion"] for c in found["remplis"]]), ("Fichiers modifiés", fichiers),
                             ("Agents et modèles utilisés", agents), ("Temps et jetons par étape", service.couts(run, steps)),
                             ("Consommation des missions acceptées", service.consommation(run["project_id"])),
                             ("Traçabilité technique", [service.message(run), f"Mission {run['id']}", f"Branche {run['branch']}", f"Version livrée {run['head_sha']}", f"Version de départ {run['base_sha']}"])):
            if lines:
                row = DisclosureRow(title, meta=str(len(lines)) if title != "Traçabilité technique" else "")
                for value in lines:
                    row.body_layout.addWidget(fait(value, "subtitle"))
                (self.result_layout if title in ENTIERS else preuves.body_layout).addWidget(row)
        self.result_layout.addWidget(preuves)

    def _fiabilite(self, delivered: bool) -> None:
        run_id, service = self._run_id, self._vm.coordination
        lu = delivered and self._trust is not None and bool(self._trust[1])
        self.trust.setVisible(lu)
        self.trust_text.setVisible(bool(lu and self._trust[1]["bloque"]))      # sans contradiction, son résumé attend dans le volet
        self.deep_text.setVisible(delivered and bool(self.deep_text.text()))
        if not delivered or self._trust is not None or self._trust_runner.busy():
            return
        self._trust = (run_id, None)      # une lecture par affichage, hors du fil de l'écran

        def montrer(found: dict | None) -> None:
            if self._run_id != run_id or not found:
                self._trust = None if self._run_id != run_id else self._trust
                return
            self._trust = (run_id, found)
            self.trust_text.setText(sans_balises(found["resume"]))
            self.trust_text.setStyleSheet(f"color: {PALETTE['danger_fg']};" if found["bloque"] else "")
            self.trust.clear_body()
            if not found["bloque"]:
                self.trust.body_layout.addWidget(label(sans_balises(found["resume"]), "subtitle"))
            order = list(LEVELS)
            for point in sorted(found["points"], key=lambda p: order.index(p["niveau"])):
                word, tone = LEVELS[point["niveau"]]
                if point["niveau"] == "critique" and point.get("accord"):
                    tone = "status_wait"      # à corriger, mais levable par votre accord : ne bloque pas
                claim = label(f"{word} · {sans_balises(point['constat'])}")
                claim.setStyleSheet(f"color: {PALETTE[tone]};")
                proof = label(sans_balises(point["preuve"]), "muted")
                for text in (claim, proof):
                    text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    self.trust.body_layout.addWidget(text)
            self._tick()

        self._trust_runner.start(lambda: service.fiabilite(run_id), montrer,
                                 lambda _message: self.trust_text.setText("Fiabilité du rapport non vérifiée : lecture impossible."))

    def _mesure(self, key: str, text: str) -> None:
        self.metrics[key].setText(text)
        self.cells[key].setVisible(bool(text))

    def _deplier(self) -> None:
        self._all_events, self._events = not self._all_events, -1
        self._tick()

    def _activite(self, events: list[dict]) -> None:
        self.activity.setVisible(bool(events))
        fini = self._shown is not None and self._shown[1] in ("delivered", "cancelled")      # la synthèse a déjà dit la fin
        self.activity_btn.setVisible(fini or len(events) > 2)
        self.activity_card.setVisible(self._all_events or not fini)
        self.activity_btn.setText("Réduire" if self._all_events else f"Tout afficher ({len(events)})")
        rows = self.activity_card.layout()
        while rows.count():
            old = rows.takeAt(0).widget()
            old.hide()
            old.deleteLater()
        for index, event in enumerate(reversed(events if self._all_events else events[-2:])):
            if index:
                rows.addWidget(hairline())
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 8, 0, 8)
            line.setSpacing(12)
            mark = QLabel()
            mark.setPixmap(pixmap("note", PALETTE["icon"], 16))
            text = label(event["message"])
            text.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            line.addWidget(mark, 0, Qt.AlignmentFlag.AlignTop)
            line.addWidget(text, 1)
            line.addWidget(label(datetime.fromtimestamp(event["at"]).strftime("%d/%m %H:%M"), "muted", wrap=False),
                           0, Qt.AlignmentFlag.AlignTop)
            rows.addWidget(row)

    # ------------------------------------------------------------ actions

    def _demander(self, title: str, text: str, detail: str = "") -> bool:
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        if detail:
            box = QMessageBox(QMessageBox.Icon.Question, title, text, yes | no, self)
            box.setDefaultButton(no)
            box.setDetailedText(detail)
            return box.exec() == yes
        return QMessageBox.question(self, title, text, yes | no, no) == yes   # Entrée ne donne jamais un accord

    def _can_change_mission(self, run_id=None) -> bool:
        try:
            self._vm.require_run_lifecycle(run_id or self._run_id)
        except (ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Projet clôturé", str(exc))
            return False
        return True

    def _selection_scope(self, run_id=None, *, revision=False):
        """The active project and the selected mission; an agreement also pins its revision."""
        run_id = self._run_id if run_id is None else run_id
        project = self._vm.get_active_project()
        if not run_id or run_id != self._run_id or project is None:
            return None
        scope = (project.project_id, project.coordination_id, project.root_path, run_id)
        if revision:
            try:
                run = self._vm.coordination.runs.run(run_id)
            except ValueError:
                return None
            if run["project_id"] != project.coordination_id:
                return None
            scope += (run["head_sha"], run["state"], project.lifecycle_state)
        return scope

    def _still_current(self, context, *, notify=False) -> bool:
        if context is not None and context == self._selection_scope(revision=True):
            return True
        if notify:
            status_bar = getattr(self.window(), "statusBar", None)
            if status_bar is not None:
                status_bar().showMessage("Mission ou version changée : aucun accord n'a été appliqué.", 6000)
        return False

    def _finish_deep(self, scope, text="") -> None:
        """An authorised background action may finish elsewhere; never show it on a different fiche."""
        if scope is not None and scope == self._selection_scope():
            self._trust = None
            self.recharger()
            if scope == self._selection_scope():
                self.deep_text.setText(text)
        self._tick()  # the selected mission's own status and enablement

    def _agir(self, action) -> bool:
        if not self._can_change_mission():
            return False
        try:
            action()
        except (ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Action impossible", str(exc))
            return False
        finally:
            self.recharger()
        return True

    def _reprendre(self) -> None:
        service, run_id = self._vm.coordination, self._run_id
        context = self._selection_scope(revision=True)
        if not context:
            return
        run = service.runs.run(run_id)
        if service._reserve_controlee(run, service.runs.steps(run_id)):
            if not self._demander("Reprendre avec une réserve non levée",
                    "Reprendre ne garantit pas de corriger cette remarque ; le résultat pourrait être livré avec la réserve. "
                    "Pour la traiter, préparez une correction ciblée dans Projet avant intégration. Reprendre malgré la réserve ?"):
                return
        if run["state"] == "attention" and not self._demander(
                "Reprendre la mission", service.cout_reprise(run_id) + " La mission s'arrêtera ensuite d'elle-même, réussie ou non. Continuer ?"):
            return
        if self._still_current(context, notify=True):
            self._agir(lambda: service.start(run_id))

    def _reprise_manuelle(self) -> None:
        self._agir(lambda: self._vm.coordination.set_auto_resume(self._run_id, False))

    def _modifier_tests(self) -> None:
        service, run_id = self._vm.coordination, self._run_id
        context = self._selection_scope(revision=True)
        if not context:
            return
        text, ok = QInputDialog.getText(
            self, "Remplacer la commande de tests", "Commande exécutée sur une copie du projet "
            "(vide : aucun test). La mission reprendra ensuite.", QLineEdit.EchoMode.Normal,
            service.run_commands(run_id))
        if ok and self._still_current(context, notify=True):
            self._agir(lambda: service.change_commands(run_id, text))

    def _arreter_suite(self) -> None:
        self._agir(lambda: self._vm.coordination.arreter_suite(self._run_id))

    def _suspendre(self) -> None:
        self._vm.coordination.suspend(self._run_id)

    def _arreter(self) -> None:
        service, run_id = self._vm.coordination, self._run_id
        context = self._selection_scope(revision=True)
        if context and self._demander("Arrêter la mission", "Arrêter définitivement cette mission ? "
                                      "Votre projet reste inchangé.") and self._still_current(context, notify=True):
            self._agir(lambda: service.stop(run_id))

    def _forcer(self) -> None:
        service, run_id = self._vm.coordination, self._run_id
        context = self._selection_scope(revision=True)
        if not context:
            return
        found = service.decision(service.runs.run(run_id))
        suite = next(c[4] for c in found["choix"] if c[0] == "force")
        if self._demander("Livrer malgré les réserves", self._enoncer(found["reserves"]) + suite + " Livrer ?", self._en_entier(found["reserves"])) and self._still_current(context, notify=True):
            self._agir(lambda: service.engine.deliver_anyway(run_id, found["reserves"]))

    def _enoncer(self, reserves: list[str]) -> str:
        """Chaque réserve acceptée, par son effet ; son texte exact est dans les détails de la même fenêtre."""
        service = self._vm.coordination
        simples = service.reserves_simples(service.runs.run(self._run_id), reserves)
        return "Vous acceptez, pour cette version seulement :\n\n" + "\n".join("• " + phrase(r) for r in simples) + "\n\n" if reserves else ""

    @staticmethod
    def _en_entier(reserves: list[str]) -> str:
        return "\n\n".join(reserves)

    def _accord(self, title: str, question: str) -> bool:
        """Acceptance is specific to the displayed mission, revision and reserves."""
        service, run_id = self._vm.coordination, self._run_id
        context = self._selection_scope(revision=True)
        if not context:
            return False
        reserves = service.engine.awaited(run_id)
        if not self._demander(title, self._enoncer(reserves) + question, self._en_entier(reserves)):
            return False
        if not self._still_current(context, notify=True) or not self._can_change_mission(run_id):
            return False
        if not reserves:
            return True
        done = self._agir(lambda: service.engine.accept_reserves(run_id, reserves))
        self._trust = None
        return done and self._still_current(context, notify=True)

    def _publication_choice(self) -> None:
        if not self._can_change_mission():
            return
        service, run_id = self._vm.coordination, self._run_id
        context = self._selection_scope(revision=True)
        if not context:
            return
        scope = context[:4]
        if service.auto_publication_enabled(run_id):
            self._agir(lambda: service.choose_auto_publication(run_id))
            return

        def confirmer(offer):
            if not self._still_current(context) or not self._can_change_mission(run_id):
                self._tick()
                return
            if self._demander("Autoriser la publication automatique",
                              f"Après une intégration que vous avez validée, envoyer automatiquement la révision "
                              f"intégrée à ce dépôt : {offer['url']}, branche {offer['branch']} ? "
                              "Les personnes ayant accès au dépôt la verront. Cet accord reste valable "
                              "uniquement pour ce projet et cette destination, et peut être révoqué ici. "
                              "Aucune branche stable ni demande de fusion n'est publiée automatiquement."):
                if self._still_current(context, notify=True):
                    self._agir(lambda: service.choose_auto_publication(run_id, offer))
            self._tick()  # a refusal also restores the choice immediately

        self._deep_runner.start(lambda: service.publication_offer(run_id), confirmer,
                                lambda message: self._finish_deep(scope, message))
        self._tick()

    def _publication_retry(self) -> None:
        if not self._can_change_mission():
            return
        service, run_id = self._vm.coordination, self._run_id
        scope = self._selection_scope()
        if not scope or not service.engine.integrated(run_id):
            return
        self.deep_text.setText("Publication de la révision intégrée…")
        self._deep_runner.start(lambda: service.publish_after_integration(run_id),
                                lambda result: self._publication_finished(scope, result),
                                lambda message: self._finish_deep(scope, message))
        self._tick()

    def _publication_finished(self, scope, result) -> None:
        # The service records the result against the exact integrated revision.
        # Re-read that proof rather than echoing a success for an older revision.
        message = ""
        if scope is not None and scope == self._selection_scope() and result and result["status"] != "disabled":
            service = self._vm.coordination
            if service.publication_status(service.runs.run(scope[3])) == result:
                message = result["message"]
        self._finish_deep(scope, message)

    def _integrer(self) -> None:
        if not self._can_change_mission():
            return
        from orchestrator import STABLE, Control

        service, run_id = self._vm.coordination, self._run_id
        engine, run = service.engine, service.runs.run(run_id)
        context = self._selection_scope(revision=True)
        scope = self._selection_scope()
        if context is None:
            return
        evolved = apart(lambda: engine.evolved(run_id))
        if not self._still_current(context, notify=True):
            return
        if evolved:
            if not self._accord("Réunir puis intégrer", "Votre projet a changé depuis cette mission. Réunir les deux sur une copie, relancer "
                                "les tests, puis intégrer seulement si tout passe ? Aucune IA n'est appelée."):
                return
            control = self._deep_control = Control()

            self.deep_text.setText("Réunion avec vos changements récents, puis tests sur une copie.")
            self._deep_runner.start(lambda: (engine.reconcile(run_id, control), service.integrate_and_publish(run_id)),
                                    lambda result: self._publication_finished(scope, result[1]),
                                    lambda message: self._finish_deep(scope, message))
            self._tick()
            return
        stable = " C'est sa branche stable, celle qui sert de référence." if STABLE.fullmatch(run["base_branch"]) else ""
        if self._accord("Intégrer au projet", f"Ajouter ce résultat à la branche "
                        f"{run['base_branch']} de votre projet ?{stable}{self._vm.coordination.mise_en_garde(run)}"):
            service = self._vm.coordination
            if service.auto_publication_enabled(run_id):
                self.deep_text.setText("Intégration, puis publication de la révision contrôlée.")
                self._deep_runner.start(lambda: service.integrate_and_publish(run_id),
                                        lambda result: self._publication_finished(scope, result),
                                        lambda message: self._finish_deep(scope, message))
                self._tick()
            else:
                self._agir(lambda: apart(lambda: service.integrate_and_publish(run_id)))

    def _publier(self) -> None:
        """Lit d'abord ce qui partirait en plus de la mission, puis demande l'accord en le disant."""
        if not self._can_change_mission():
            return
        engine, run_id = self._vm.coordination.engine, self._run_id
        context = self._selection_scope(revision=True)
        if not context:
            return
        self.deep_text.setText("Comparaison avec le dép\u00f4t distant.")
        self._deep_runner.start(lambda: engine.carried(run_id), lambda also: self._envoyer(run_id, also, context),
                                lambda message: self._finish_deep(context[:4], message))
        self._tick()

    def _envoyer(self, run_id: str, also: dict, context=None) -> None:
        context = context or self._selection_scope(run_id, revision=True)
        if not self._still_current(context) or not self._can_change_mission(run_id):
            self._tick()
            return
        scope = context[:4]
        engine = self._vm.coordination.engine
        run = self._vm.coordination.runs.run(run_id)
        self.deep_text.setText("")
        plus = engine.carried_text(also, run["base_branch"])
        if run_id != self._run_id or not self._accord("Envoyer au dépôt distant", f"Envoyer la branche de cette mission sur le dépôt distant et, sur GitHub, ouvrir une demande "
                              f"de fusion vers {run['base_branch']} ? Les personnes qui ont accès au dépôt la verront. Vos branches ne changent pas."
                              + (f"\n\nAttention : {plus}" if plus else "") + self._vm.coordination.mise_en_garde(run)):
            return

        self.deep_text.setText("Envoi au dép\u00f4t distant.")
        self._deep_runner.start(lambda: engine.publish(run_id, also),
                                lambda message: self._finish_deep(scope, str(message)),
                                lambda message: self._finish_deep(scope, message))
        self._tick()

    def shutdown(self) -> bool:
        """Fermeture : la relecture facultative est abandonnée, le contrôle précédent reste valable."""
        if self._deep_control is not None:
            self._deep_control.stop()
        return self._deep_runner.shutdown() and self._trust_runner.shutdown()

    def _approfondir(self) -> None:
        if not self._can_change_mission():
            return
        service, run_id = self._vm.coordination, self._run_id
        context = self._selection_scope(revision=True)
        if not context:
            return
        self.deep_text.setText("Recherche d'une autre IA disponible.")
        self._deep_runner.start(lambda: service.controle_possible(run_id),
                                lambda found: self._proposer_controle(run_id, *found, context=context),
                                lambda message: self._finish_deep(context[:4], message))
        self._tick()

    def _annuler_controle(self) -> None:
        service, run_id = self._vm.coordination, self._run_id
        context = self._selection_scope(revision=True)
        if context and self._demander("Retirer l'accord de contrôle", "Aucun nouveau contrôle ne partira sur cet accord. "
                                       "Un contrôle déjà lancé peut terminer. Retirer cet accord ?") and self._still_current(context, notify=True):
            self._agir(lambda: service.plan_control(run_id, None))

    def _proposer_controle(self, run_id: str, ready: list, why: str, offer: tuple | None, *, context=None) -> None:
        context = context or self._selection_scope(run_id, revision=True)
        if not self._still_current(context) or not self._can_change_mission(run_id):
            self._tick()
            return
        self.deep_text.setText("")
        if not ready:
            service, planned = self._vm.coordination, self._vm.coordination.planned_control(run_id)
            if planned:
                QMessageBox.information(self, "Contrôle déjà programmé", f"Aucune autre IA n'est libre maintenant. Le contrôle reste programmé {_quand(planned)}.")
            elif offer and self._demander(
                    "Prévoir le contrôle", f"{offer[0]} redevient disponible {_quand(offer[1])}. Lui faire relire ce résultat à ce moment-là, "
                    "tout seul, si AI Coordinator est ouvert ? Une autre IA autorisée et assez compétente le fera si elle se libère avant. Cela utilise un appel de son forfait, sans dépense en plus."):
                if self._still_current(context, notify=True) and self._can_change_mission(run_id):
                    service.plan_control(run_id, offer[1] + 60, expected_head=context[4])
            elif not offer:
                QMessageBox.information(self, "Approfondir le contrôle", why)
            self.recharger()
            return
        if not self._demander("Approfondir le contrôle", f"Faire relire ce résultat par une autre IA que celle qui l'a réalisé "
                              f"({', '.join(a.label for a in ready)}) ? Cela utilise un appel de son forfait, sans dépense en plus. "
                              "Votre projet n'est pas modifié."):
            self._tick()
            return
        if self._still_current(context, notify=True):
            self.controler(run_id, expected_head=context[4])

    def controler(self, run_id: str, *, scheduled=None, expected_head=None) -> None:
        """Relecture par une autre IA, déjà autorisée par l'utilisateur, maintenant ou au retour d'un forfait."""
        from orchestrator import Control

        if self._deep_runner.busy():
            return
        service = self._vm.coordination
        if scheduled is not None:
            try:
                self._vm.require_run_lifecycle(run_id)
            except (ValueError, RuntimeError):
                service.cancel_scheduled_control(scheduled)
                return
        elif not self._can_change_mission(run_id):
            return

        scope = self._selection_scope(run_id)
        # A previously approved scheduled control can run in the background.
        # Its execution must not switch the user's current mission or annotate it.
        if scope is not None:
            self.deep_text.setText("Une autre IA relit le résultat livré.")
        control = self._deep_control = Control()
        self._deep_runner.start(lambda: service.run_control(run_id, control, scheduled=scheduled, expected_head=expected_head),
                                lambda accepted: self._finish_deep(scope, "Relu par une autre IA : résultat approuvé." if accepted
                                         else "Un défaut a été trouvé : le détail est dans le résultat du contr\u00f4le."),
                                lambda message: self._finish_deep(scope, message))
        self._tick()

    def _rapport(self) -> None:
        run = self._vm.coordination.runs.run(self._run_id)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(lisible(run["report"]))))


def concise_mission_summary(run: dict, overview: dict | None = None) -> dict:
    """D66 human-readable summary: at most 2 headline sentences and up to 3 most severe points first."""
    title = sans_balises(str(run.get("title") or "Mission")).strip()
    state = run.get("state", "")
    raw_msg = sans_balises(str(run.get("message") or "")).strip()
    lines = [ln.strip() for ln in raw_msg.splitlines() if ln.strip()]
    headline = " ".join(lines[:2]) if lines else RUN_STATES.get(state, state)
    anomalies = [ln for ln in lines[1:] if any(k in ln.lower() for k in ("échec", "echec", "refus", "réserve", "reserve", "blocage", "erreur"))]
    details = "\n".join(lines[1:]) if len(lines) > 1 else ""
    return {
        "title": title,
        "headline": headline,
        "anomalies": anomalies[:3],
        "has_technical_details": bool(details),
        "technical_details": details,
    }
