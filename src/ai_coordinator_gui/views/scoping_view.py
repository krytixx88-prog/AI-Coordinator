"""Vue Cadrage : une conversation avec le coordinateur, puis une confirmation unique.

L'utilisateur décrit son besoin, lit la proposition, répond ou approfondit, puis
confirme. La mission démarre alors sans autre manipulation.
"""

from __future__ import annotations

import re

from method import cible, plural
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .politique_ia import PolitiqueIA
from ..services.objectifs import suites
from ..theme import PALETTE
from ..widgets.disclosure_row import DisclosureRow
from ..viewmodels import CoordinatorViewModel
from ..widgets.collapsible_panel import CollapsibleTechPanel
from ..widgets.flow import FlowLayout
from ..widgets.facts import aide_pedagogique, Synthese, constat, fiche, longueur, pastille, poser_etat, text as fait
from ..widgets.icons import icon
from ..widgets.pulse import beside
from ..workers import TaskRunner

DEEPEN = ("Approfondis ta réflexion : vérifie tes hypothèses dans le code, compare d'autres "
          "solutions et signale ce que tu avais sous-estimé.")
RETRY_FRAMING = ("Relis les sources de ma demande et corrige la proposition. "
                 "Donne les critères et les étapes nécessaires, sans lancer de mission.")
# Exact labels emitted by reflection and the local catalogue/quick-action readers.
_LOCAL_FACTS = {"inventaire local en lecture seule", "documents inchangés, non relus",
                "taille conseillée", "dépôt distant", "IA gratuites autorisées", "IA avancées"}
_LOCAL_FACTS.update("faits mesurés : " + name for name in (
    "technologies", "fichiers prioritaires", "tests", "changements récents", "branches",
    "documents", "éléments locaux", "éléments trouvés par leur nom", "recherche publique"))
_LOT_REASONS = {"budget de nouveaux lots atteint, à reprendre", "réponse inutilisable",
                "réponse rejetée par le fournisseur ou son adaptateur", "limite de découpage atteinte",
                "contexte insuffisant pour le lot minimal", "champs de réponse incomplets ou invalides",
                "références absentes ou hors du lot", "notes d’analyse non substantielles"}


def cadrage_gaps(payload: dict) -> tuple[list[str], list[str], bool]:
    """Recognise only existing extractor markers; mixed gaps still need real input."""
    from framing import comparison_revision_questions
    # Older saved reports still carry the validator's blocking question.
    # Classify its exact diagnostic without changing the saved payload or
    # renumbering real choices in the view.
    internal, external = list(comparison_revision_questions(payload).values()), []
    for value in payload.get("missing_sources", []):
        if re.fullmatch(r"Comparaison C\d+ à réviser par le coordinateur : voies, décision ou preuve non établies\.", value):
            if value not in internal:
                internal.append(value)
            continue
        match = re.fullmatch(r"(.+) : lot (\S+) non analysé \((.+)\)", value)
        legacy = re.fullmatch(r"(.+): non analysé \(limite locale de \d+ lots\)", value)
        ref = match[1] if match else legacy[1] if legacy else ""
        local = (ref in _LOCAL_FACTS or bool(re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?:.+", ref))
                 or bool(re.fullmatch(r"catalogue:sha256:[0-9a-f]{64}", ref)))
        if local and (legacy or match and match[3].replace(chr(39), "’") in _LOT_REASONS):
            internal.append(value)
        else:
            external.append(value)
    partial = (bool(internal) or any(v.startswith("Consolidation locale déterministe après découpage en ")
               for v in payload.get("assumptions", [])) and not (payload.get("lots") or payload.get("method")))
    incomplete = not external and (partial or not payload.get("acceptance") and bool(payload.get("lots") or payload.get("method")))
    return internal, external, incomplete



def _user_questions(payload):
    from framing import comparison_revision_questions
    blocked = comparison_revision_questions(payload)
    return [n for n in range(1, len(payload.get("questions", [])) + 1) if n not in blocked]


def _user_waiting(payload, answers):
    from decisions import state
    waiting, revise = state(payload, answers)
    return [n for n in waiting if n in _user_questions(payload)], revise


VERDICTS = {"favorable": "Favorable", "reserve": "Avec réserves", "defavorable": "Défavorable"}
# Toujours visibles, jamais dans les détails.
VISIBLE = ("objective", "questions", "choices", "missing_sources", "exclusions", "risks", "assumptions")
# Tout le cadrage reste consultable : chaque champ appartient à une section dépliable.
SECTIONS = (
    ("Raisonnement et points de vigilance",
     (("proposal", "Ce que je propose"), ("critique", "Points de vigilance"), ("risks", "Risques"))),
    ("Travail prévu",
     (("lots", "Étapes détaillées"), ("etapes", "Organisation"), ("dependencies", "Dépendances"), ("exclusions", "Exclusions"))),
    ("Critères de réussite",
     (("acceptance", "Comment nous saurons que c'est réussi"), ("requirements", "Exigences"))),
    ("Outils", (("tools", "Outils"),)),
    ("Hypothèses et sources", (("assumptions", "Hypothèses et existant"), ("sources", "Sources lues"))),
)


TOOL_WORDS = {"utiliser": "lancé pendant la mission", "proposer": "à valider par vous",
              "écarter": "écarté"}


EFFORT = {"simple": "simple", "standard": "courante", "complex": "délicate"}


def _mention(d: dict) -> str:
    """Ce qu'une lecture a décidé pour une partie, ou la totalité, d'un énoncé gardé mot pour mot."""
    return ("\nEn attente, hors du périmètre actuel : " + d["attente"] if d.get("attente") else "") + (
        "\nNe s'applique plus : " + d["sauf"] if d.get("sauf") else "")


def _etape(line: str) -> str:
    """« 1 | standard | a.py | - » en mots : difficulté, fichiers, ordre."""
    parts = [p.strip() for p in line.split("|")]
    if len(parts) < 4 or parts[1].lower() not in EFFORT:
        return f"Étape {parts[0]} : à préciser avant de commencer"
    after = "" if parts[3] in ("", "-") else f", après {parts[3]}"
    return f"Étape {parts[0]}, {EFFORT[parts[1].lower()]}{after} : {parts[2] if parts[2] not in ('', '-') else 'aucun fichier modifié'}"


def _tool(line: str) -> str:
    name, decision, reason = (part.strip() for part in line.split("|", 2))
    return f"{name}, {TOOL_WORDS[decision]}. {reason}"


def structured_reasoning(values: list[str]) -> tuple[list[str], dict[str, list[str]], list[str]]:
    """Readable dossiers in the existing disclosure, with every field retained."""
    dossiers, comparisons, other = [], {}, []
    meanings = {"conserver": "Conserver l'existant", "simplifier": "Simplifier", "autre": "Autre mécanisme"}
    states = {"retenue": "Proposée, non adoptée", "écartée": "Écartée", "à tester": "À tester"}
    for value in values:
        parts = [part.strip() for part in value.split("|", 7)]
        if len(parts) == 8 and parts[0] == "Contestation" and all(parts[1:]):
            _, target, source, reason, fact, alternative, cost, rollback = parts
            dossiers.append("\n".join((f"Décision {target} à réexaminer (en vigueur)",
                                        reason, fact, alternative, cost, rollback, f"Source citée : {source}")))
        elif (len(parts) == 8 and parts[0] == "Voie" and parts[2] in meanings
              and parts[4] in states and all(parts[1:])):
            _, subject, kind, label, state, reason, source, details = parts
            comparisons.setdefault(subject, []).append("\n".join((
                f"{label} : {states[state]} ({meanings[kind]})",
                f"Raison : {reason}", f"Fondement : {source}", f"Coût, risque et retour : {details}")))
        else:
            other.append(value)
    return dossiers, comparisons, other


def _etats(counts: dict[str, int]) -> str:
    """« 3 nouveaux · 1 modifié »"""
    many = {"Nouveau": "nouveaux", "Modifié": "modifiés", "Retiré": "retirés", "Précisé": "précisés"}
    return " · ".join(f"{n} {many.get(state, state.lower()) if n > 1 else state.lower()}" for state, n in counts.items())


CONSTATS = ("EXISTING", "MISSING", "PARTIAL", "OBSOLETE", "CONTRADICTORY", "Sans objet", "Relevé des documents", "Contradiction dans",
            "Déjà tranché", "Évolution normale", "EXISTANT", "MANQUANT", "PARTIEL")
ETAPES = ("Votre demande", "Réflexion", "Votre accord", "Mission")      # le même repère pendant tout le parcours


def paris(assumptions: list[str]) -> list[str]:
    """Ce qui a été supposé ou choisi pour vous : faux, il changerait le résultat. Les constats lus dans le projet restent dans les détails."""
    return [a for a in assumptions if not a.startswith(CONSTATS)]


NON_VERIFIE = re.compile(r"^(?:UNVERIFIED|NON VÉRIFIÉ)\s*(?:\((mission|user)\))?\s*:\s*", re.I)


def hypotheses(assumptions: list[str]) -> dict[str, list[str]]:
    """Qui peut trancher chaque point : la mission seule, l'utilisateur, personne de prévu, ou un choix déjà fait et modifiable."""
    found: dict[str, list[str]] = {"user": [], "mission": [], "": [], "choix": []}
    for value in paris(assumptions):
        mark = NON_VERIFIE.match(value)
        found[(mark[1] or "").lower() if mark else "choix"].append(value[mark.end():] if mark else value)
    return found


def en_mots(value: str) -> str:
    """Un constat du cadrage, avec son étiquette technique dite en français."""
    mark = NON_VERIFIE.match(value)
    if mark:
        return {"mission": "À vérifier pendant la mission : ", "user": "À vérifier par vous : "}.get((mark[1] or "").lower(), "Non vérifié : ") + value[mark.end():]
    for word, said in (("EXISTING", "Existe déjà"), ("MISSING", "Absent"), ("PARTIAL", "Partiel"), ("OBSOLETE", "Dépassé"), ("CONTRADICTORY", "Contradictoire")):
        if value.startswith(word):
            return said + value[len(word):]
    return value


PHRASES = re.compile(r"(?<=[^\W\d][.!?])\s+(?=[A-ZÉÈÊÀÂÎÔÇ«`(])|(?<=[)»`][.!?])\s+(?=[A-ZÉÈÊÀÂÎÔÇ«`(])")


def sans_balises(text: str) -> str:
    """Le texte d'une IA sans ses marques de mise en forme, qui s'afficheraient telles quelles.

    Les opérateurs entourés d'espaces (« 2 ** 3 ») restent intacts ; les balises Markdown
    courantes (titres, listes, liens, blocs de code, gras, italique, barré) sont retirées.
    """
    text = re.sub(r"(?m)^[ \t]*```[^\n]*\n?", "", text)              # blocs de code : garder le contenu
    text = re.sub(r"!?\[([^\]]+)\]\([^)]+\)", r"\1", text)           # [libellé](adresse) : garder le libellé
    text = re.sub(r"(?m)^[ \t]{0,3}#{1,6}[ \t]+", "", text)          # titres
    text = re.sub(r"(?m)^([ \t]*)[-*+][ \t]+", r"\1• ", text)        # listes à puces
    text = re.sub(r"(?m)^[ \t]*>[ \t]?", "", text)                   # citations
    text = re.sub(r"~~(?=\S)([^\n]+?)(?<=\S)~~", r"\1", text)        # barré
    text = re.sub(r"\*\*(?=\S)(.+?)(?<=\S)\*\*", r"\1", text)        # gras
    text = re.sub(r"(?<!\w)__(?=\S)([^\n]+?)(?<=\S)__(?!\w)", r"\1", text)
    text = re.sub(r"(?<![\w*])\*(?![\s*])([^\n]+?)(?<![\s*])\*(?![\w*])", r"\1", text)      # italique
    text = re.sub(r"(?<!\w)_(?![\s_])([^\n]+?)(?<![\s_])_(?!\w)", r"\1", text)
    return text.replace("`", "")


def phrase(text: str, limit: int = 220) -> str:
    """Phrases entières, sans rien reformuler ; « … » dit que la suite est dans les détails.

    Une nuance suit souvent dans la deuxième phrase : seul un texte vraiment long est raccourci."""
    text = " ".join(sans_balises(text).split())
    text = en_mots(text)
    if len(text) <= limit:
        return text
    said = ""
    for part in PHRASES.split(text):
        if said and len(said) + len(part) >= limit:
            return said.rstrip(" .") + "…"
        said = f"{said} {part}".strip()
    return said


def _court(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


def titre(idea: str, limit: int = 90) -> str:
    """Titre de la demande : l'action choisie, sinon ses premiers mots."""
    from workspace import action_of

    action = action_of(idea)
    first = re.split(r"(?<=[.!?])\s", idea.strip().splitlines()[0], maxsplit=1)[0]
    return action.label if action else _court(first.rstrip(" ."), limit)


def travail(payload: dict, titles: list[str]) -> list[str]:
    """Le travail proposé en peu de lignes, extrait du cadrage enregistré. Aucune IA, rien d'inventé."""
    lines = [_court(t.rstrip(" ."), 110) for t in titles[:4]]
    if len(titles) > 4:
        lines.append(f"et {plural(len(titles) - 4, 'autre étape')} dans les détails")
    method = payload.get("method") or []
    if titles and method:
        lines.append(f"Une fois le travail intégré, mettre à jour le référentiel du projet : {plural(len(method), 'changement')}, listés sous « Fondations proposées »")
    elif method:
        past = sum(cible(line.split("|")[2])["etat"] == "acquis" for line in method)
        lines.append(f"Enregistrer {plural(len(method), 'élément')} de fondations, sans mission ni modification du projet"
                     + (f", dont {past} déjà réalisé{'s' * (past > 1)} selon vos documents" if past else ""))
    lines += [note for note in payload.get("assumptions") or [] if note.startswith("Relevé des documents : ")]
    waiting = sum(v.split("|", 2)[1].strip() == "proposer" for v in payload.get("tools") or [])
    if waiting:
        lines.append(plural(waiting, "outil") + " à valider par vous, dans les détails")
    return lines or ["Aucune modification proposée"]


def _text(value: str, *, style: str = "", role: str = "") -> QLabel:
    label = QLabel(value)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if style:
        label.setStyleSheet(style)
    if role:
        label.setProperty("role", role)
    return label


class ScopingView(QWidget):
    """Demande libre → réflexion → échanges → confirmation → mission."""

    mission_started = Signal(str)
    demande_changed = Signal()  # commencée, chaque seconde, puis terminée
    reference_validated = Signal()
    tools_requested = Signal()
    cleanup_requested = Signal()

    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._projet = None
        self._dernier: dict | None = None
        self._nouvelle = False
        self._debut = 0
        self._sujet = self._activity = self._echec = self._envoye = self._suite = ""
        self._annulee = False
        self._aides: dict[str, bool] = {}
        self._choix: dict[int, str] = {}
        self._boutons_choix: dict[int, dict[str, QPushButton]] = {}
        self._notes: dict[int, QLabel] = {}
        self._cadres: dict[int, QFrame] = {}
        self._statut = self._details = None
        self._bloque = self._seul = False
        self._gratuit_parent = ""
        self._annonce_pour: tuple | None = None     # (souhait lu, niveau, projet) de la dernière annonce
        self._runner = TaskRunner(self)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 24, 16)
        layout.setSpacing(8)

        head = QHBoxLayout()
        self.projet_label = QLabel("")
        self.projet_label.setProperty("role", "pageTitle")
        self.projet_label.setWordWrap(True)
        head.addWidget(self.projet_label, 1)
        self.nouvelle_btn = QPushButton("Nouvelle demande")
        self.nouvelle_btn.setObjectName("GhostButton")
        self.nouvelle_btn.clicked.connect(self._nouvelle_demande)
        head.addWidget(self.nouvelle_btn)
        layout.addLayout(head)

        # Où l'on en est, puis ce qui se passe : à la même place pendant la saisie, la réflexion et la réponse.
        self.parcours = QWidget()
        steps = QHBoxLayout(self.parcours)
        steps.setContentsMargins(0, 0, 0, 0)
        steps.setSpacing(8)
        self._reperes = []
        for number, name in enumerate(ETAPES, 1):
            if number > 1:
                steps.addWidget(_text("›", role="muted"))
            repere = QLabel(f"{number}. {name}")
            self._reperes.append(repere)
            steps.addWidget(repere)
        steps.addStretch()
        layout.addWidget(self.parcours)

        self.bandeau = QFrame()
        bande = QHBoxLayout(self.bandeau)
        bande.setContentsMargins(14, 10, 14, 10)
        bande.setSpacing(12)
        dit = QVBoxLayout()
        dit.setSpacing(4)
        self.activite_label = _text("", role="cardTitle")
        dit.addLayout(beside(self.activite_label, self._runner))
        self.detail_label = _text("")
        self.suite_label = _text("", role="subtitle")
        self.erreur_label = _text("", style=f"color: {PALETTE['status_alert']}; font-weight: 600;")
        for line in (self.detail_label, self.suite_label, self.erreur_label):
            line.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)     # seule, une ligne se tassait au centre
            dit.addWidget(line)
        bande.addLayout(dit, 1)
        self.annuler_btn = QPushButton("Annuler")
        self.annuler_btn.setObjectName("GhostButton")
        self.annuler_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.annuler_btn.clicked.connect(self._bouton_envoyer)
        bande.addWidget(self.annuler_btn, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.bandeau)

        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setMinimumHeight(110)
        self.zone.setAccessibleName("Proposition et décisions du coordinateur")
        self.zone.setFrameShape(QFrame.Shape.NoFrame)
        self.zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.zone, 1)

        # Réponse libre, toujours accessible
        self.saisie = QFrame()
        self.saisie.setObjectName("InputFrame")
        inner = QVBoxLayout(self.saisie)
        inner.setContentsMargins(12, 8, 8, 8)
        inner.setSpacing(4)
        self.saisie_titre = _text("Votre demande", role="cardTitle")
        saisie_head = QHBoxLayout()
        saisie_head.addWidget(self.saisie_titre, 1)
        self.decision_btn = QPushButton("Voir les décisions")
        self.decision_btn.setObjectName("LinkButton")
        self.decision_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.decision_btn.clicked.connect(self._aller_decision)
        self.decision_btn.hide()
        saisie_head.addWidget(self.decision_btn)
        inner.addLayout(saisie_head)
        self.question_courante = _text("", role="cardTitle")
        self.question_courante.setWordWrap(True)
        self.question_courante.hide()
        inner.addWidget(self.question_courante)
        # Ce qui sera fait d'une IA gratuite demandée : placé juste au-dessus de la ligne « Envoyer ».
        self.annonce_label = _text("", role="muted")
        self.annonce_label.setVisible(False)
        self.idee_edit = QPlainTextEdit()
        self.idee_edit.setObjectName("IntentInput")
        self.idee_edit.setAccessibleName("Votre réponse")
        self.idee_edit.setTabChangesFocus(True)
        self.idee_edit.setFixedHeight(56)
        self.idee_edit.textChanged.connect(self._etat)
        inner.addWidget(self.idee_edit)
        self.envoyer_btn = QPushButton("Envoyer")
        self.envoyer_btn.setObjectName("PrimaryButton")
        self.envoyer_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.envoyer_btn.clicked.connect(self._bouton_envoyer)
        pied = QHBoxLayout()
        self.longueur_label = _text("", role="muted")
        pied.addWidget(self.longueur_label, 1)
        pied.addWidget(self.envoyer_btn)
        self.politique = PolitiqueIA()
        self.politique.choisie.connect(self._annoncer)
        inner.addWidget(self.politique)
        inner.addWidget(self.annonce_label)
        inner.addLayout(pied)
        layout.addWidget(self.saisie)

        # Confirmation distincte, tout en bas
        self.confirmation = QWidget()
        confirm = QVBoxLayout(self.confirmation)
        confirm.setContentsMargins(0, 0, 0, 0)
        confirm.setSpacing(4)
        rule = QFrame()
        rule.setObjectName("HairlineH")
        confirm.addWidget(rule)
        self.prevision = _text("", role="muted")
        self.tests_prets, self._tests_dits = _text(""), False
        self.conditions = QScrollArea()
        self.conditions.setAccessibleName("Conditions de lancement : coût et vérifications")
        self.conditions.setWidgetResizable(True)
        self.conditions.setFrameShape(QFrame.Shape.NoFrame)
        self.conditions.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.conditions.setMaximumHeight(76)
        self.conditions.setMinimumHeight(32)
        conditions = QWidget()
        infos = QVBoxLayout(conditions)
        infos.setContentsMargins(0, 0, 8, 0)
        infos.setSpacing(4)
        infos.addWidget(self.prevision)
        infos.addWidget(self.tests_prets)
        infos.addStretch()
        self.conditions.setWidget(conditions)
        confirm.addWidget(self.conditions)
        self.enchainer = QCheckBox()
        self.enchainer.setAccessibleName("Enchaîner les missions suivantes annoncées")
        confirm.addWidget(self.enchainer)
        self.suites_label = _text("", role="muted")
        confirm.addWidget(self.suites_label)
        self.controle_auto = QCheckBox("Contrôle approfondi automatique si nécessaire (sans frais)")
        self.controle_auto.setToolTip("Pour cette mission et seulement les suivantes annoncées si vous cochez aussi l'enchaînement. "
                                    "Une IA déjà autorisée fera une relecture indépendante de niveau avancé, sans frais, "
                                    "au retour du forfait si nécessaire. Rien n'est ajouté au projet sans vous.")
        self.controle_auto.setChecked(False)
        self.controle_auto.hide()
        confirm.addWidget(self.controle_auto)
        actions = QHBoxLayout()
        self.avis_btn = QPushButton("Avis d'une autre IA")
        self.avis_btn.clicked.connect(self._avis)
        self.confirmer_btn = QPushButton("Confirmer et lancer")
        self.confirmer_btn.setObjectName("PrimaryButton")
        self.confirmer_btn.setIcon(icon("droite", PALETTE["on_primary"], 14))
        self.confirmer_btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.confirmer_btn.clicked.connect(self._confirmer)
        actions.addWidget(self.avis_btn)
        actions.addStretch()
        actions.addWidget(self.confirmer_btn)
        confirm.addLayout(actions)
        layout.addWidget(self.confirmation)

        # Rangé dans les détails de la proposition affichée
        self.technique = QWidget(self)
        technique = QVBoxLayout(self.technique)
        technique.setContentsMargins(0, 8, 0, 0)
        technique.setSpacing(8)
        tests = QHBoxLayout()
        tests.addWidget(QLabel("Tests à lancer"))
        self.commandes_edit = QLineEdit()
        self._suggestion: tuple[str, str, bool] | None = None    # (projet, texte prérempli, personnelle ?)
        self.commandes_edit.setAccessibleName("Tests à lancer")
        self.commandes_edit.setPlaceholderText("Aucun : le résultat sera livré sans avoir été testé")
        self.commandes_edit.setToolTip(
            "Commande exécutée avec vos droits Windows sur une copie du projet. "
            "Séparez plusieurs commandes par &&. « auto » lance les tests que la mission aura créés.")
        self.commandes_edit.textChanged.connect(self._etat)
        tests.addWidget(self.commandes_edit, 1)
        self.tests_diagnostic = DisclosureRow("Diagnostic avancé", show_top_hairline=False)
        self.tests_diagnostic.body_layout.addLayout(tests)
        more = QHBoxLayout()
        self.approfondir_btn = QPushButton("Approfondir l'analyse")
        self.approfondir_btn.clicked.connect(lambda: self._envoyer(self._avec_choix(DEEPEN)))
        self.valider_btn = QPushButton("Valider les fondations seulement")
        self.valider_btn.setToolTip("Enregistre le référentiel sans lancer la mission. Vous pourrez la lancer ensuite.")
        self.valider_btn.clicked.connect(self._valider)
        more.addWidget(self.approfondir_btn)
        more.addWidget(self.valider_btn)
        more.addStretch()
        technique.addLayout(more)
        technique.addWidget(self.tests_diagnostic)
        for button in (self.avis_btn, self.confirmer_btn, self.approfondir_btn, self.valider_btn):
            button.setCursor(Qt.CursorShape.PointingHandCursor)

        self._signaler()
        self.recharger()

    # ---------------------------------------------------------- affichage

    def _signaler(self, *, activite: str = "", detail: str = "", suite: str = "", erreur: str = "") -> None:
        """Le bandeau commun : ce qui se passe, ce qui est fait à l'instant, puis la suite quand elle est connue."""
        for label, text in ((self.activite_label, activite), (self.detail_label, detail), (self.suite_label, suite), (self.erreur_label, erreur)):
            label.setText(text)
            label.setVisible(bool(text))
        busy = self._runner.busy()
        poser_etat(self.bandeau, "danger" if erreur else "running" if busy else "neutral")
        self.annuler_btn.setVisible(busy)
        self.annuler_btn.setEnabled(not self._annulee)      # l'annulation demandée ne se redemande pas
        self.bandeau.setVisible(bool(activite or erreur))

    def _situer(self) -> None:
        """Le repère du parcours : l'étape en cours porte la couleur de son état, comme sur les autres écrans."""
        if self._envoye:
            now, famille = 1, "running"
        elif self._dernier is None:
            now, famille = 0, "running"
        elif self._dernier["decision"] == "approved" and not self._seul:
            now, famille = 3, "success"
        elif (self._dernier["decision"] is None and not _user_questions(self._dernier["payload"])
              and cadrage_gaps(self._dernier["payload"])[2]):
            now, famille = 1, "warning"
        else:
            now, famille = 2, "success" if self._dernier["decision"] == "approved" or not self._bloque and not self._seul else "warning"
        self.parcours.setVisible(self._projet is not None)
        for index, repere in enumerate(self._reperes):
            repere.setAccessibleName(repere.text() + (", étape en cours" if index == now else ", fait" if index < now else ""))
            if index == now:
                pastille(repere, famille)
            else:
                repere.setStyleSheet(f"color: {PALETTE['text_secondary' if index < now else 'text_muted']}; font-size: 12px;")

    def demande(self) -> dict | None:
        """La demande en cours, ou celle qui vient d'échouer : de quoi la suivre depuis un autre écran."""
        if self._projet is None or not (self._runner.busy() or self._echec):
            return None
        return {"project_id": self._projet.project_id, "project": self._projet.name, "title": self._sujet,
                "activity": self._activity, "seconds": max(0, self._debut - 1), "error": self._echec}

    def recharger(self) -> None:
        """Relit le projet actif ; ne change rien pendant une réflexion."""
        if self._runner.busy():
            self._situer_projet()
            return
        projet = self._vm.get_active_project()
        change = (projet.project_id if projet else None) != (
            self._projet.project_id if self._projet else None)
        self._projet = projet
        if change:
            self._nouvelle = False
            self._echec = ""
            self._signaler()
            self.politique.oublier()      # un choix ne vaut que pour le projet où il a été fait
            self.idee_edit.clear()
        self._afficher()
        if projet is not None and self._dernier is None and not self.idee_edit.toPlainText():
            self.idee_edit.setPlainText(self._vm.project_store.get_intent_draft(projet.project_id))

    def _situer_projet(self) -> None:
        actif = self._vm.get_active_project()
        if self._projet is None:
            texte = "Aucun projet actif"
        elif actif is None or self._projet.project_id != actif.project_id:
            texte = f"Demande de {self._projet.name} · Projet actif : {actif.name if actif else 'aucun'}"
        else:
            texte = f"Projet actif · {self._projet.name}"
        self.projet_label.setText(texte)

    def _conversation(self) -> list[dict]:
        """Cadrages reliés au plus récent, du premier au dernier."""
        rows = {f["id"]: f for f in self._vm.cadrages(self._projet.project_id)}
        chain, current = [], next(reversed(rows.values()), None)
        if current is not None and current["decision"] == "rejected":
            # A rejected independent audit cannot hide an earlier undecided structure.
            current = next((f for f in reversed(rows.values()) if f["decision"] is None), current)
        while current is not None:
            chain.insert(0, current)
            current = rows.get(current["parent_id"])
        return chain

    def _afficher(self) -> None:
        self.technique.setParent(self)  # l'ancien contenu est détruit, pas ces champs
        self.technique.hide()
        self._boutons_choix, self._notes, self._cadres, self._choix = {}, {}, {}, {}
        self._statut = self._details = None
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 14, 0)
        column.setSpacing(14)
        service = self._vm.coordination
        chain = [] if self._projet is None or self._nouvelle else self._conversation()
        if not self._envoye:
            self._dernier = chain[-1] if chain else None
        elif self._dernier is None or self._dernier["decision"] == "approved":
            chain = []          # une nouvelle demande : l'ancienne conversation n'en fait pas partie
        from reflection import contrainte_cadrage
        from agents import voeu_gratuit

        self._gratuit_parent = ""
        if self._reponse() and chain:
            self._gratuit_parent = contrainte_cadrage(self._dernier, {f["id"]: f for f in chain})
            if self._dernier.get("correction_stricte") or voeu_gratuit(self._dernier.get("reason")) == "exigence":
                self._gratuit_parent = "exigence"
        self._situer_projet()
        if not chain and not self._envoye:
            accueil = Synthese()
            accueil.montrer({"ton": "accent", "volet": "", "titre": "Que voulez-vous obtenir ?",
                             "resultat": "Dites-le simplement. Le coordinateur lit votre projet, réfléchit et vous propose une solution avant toute modification.",
                             "suite": "À vous : décrivez votre besoin ci-dessous, puis envoyez."} if self._projet else
                            {"ton": "status_wait", "volet": "", "titre": "Aucun projet actif", "suite": "À vous : ajoutez d'abord un projet depuis l'écran Projet."})
            column.addWidget(accueil)
        for index, cadrage in enumerate(chain):
            message = cadrage["idea"] if index == 0 else chain[index - 1]["reason"]
            if index or len(chain) > 1 or self._envoye:  # seule, la demande est déjà le titre ; son texte est dans les détails
                bulle = self._bulle(message)
                column.addWidget(bulle)
            if index < len(chain) - 1 or self._envoye:
                old = CollapsibleTechPanel("Proposition précédente")
                old.set_entries({"Objectif": sans_balises(cadrage["payload"]["objective"])})
                column.addWidget(old)
            else:
                self._proposition(column, cadrage, service)
        if self._envoye:
            bulle = self._bulle(self._envoye)
            column.addWidget(bulle)
        column.addStretch()
        self.zone.setWidget(body)
        if len(chain) > 1 or chain and self._envoye:
            # Montrer le dernier échange, pas le début de la conversation.
            QTimer.singleShot(50, bulle, lambda: self.zone.verticalScrollBar().setValue(
                bulle.y() - 8))
        self._boutons()

    def _bulle(self, text: str) -> QWidget:
        frame = QFrame()
        frame.setObjectName("IntentCard")
        inner = QVBoxLayout(frame)
        inner.setContentsMargins(16, 10, 16, 12)
        inner.addWidget(_text("Vous", role="cardTitle"))
        inner.addWidget(_text(text))
        return frame

    def _proposition(self, column: QVBoxLayout, cadrage: dict, service) -> None:
        payload = cadrage["payload"]
        author = service.runs.author(cadrage["id"]) if service else None
        head = QHBoxLayout()
        head.addWidget(_text("Coordinateur" + (f"  ·  {service.agent_label(author['agent'])}" if author else ""),
                             role="muted"), 1)
        self._statut = _text("", role="muted")
        self._statut.setWordWrap(False)
        head.addWidget(self._statut)
        column.addLayout(head)
        rule = QFrame()
        rule.setObjectName("HairlineH")
        column.addWidget(rule)
        lots = payload.get("lots") or []
        internes, externes, reprendre = cadrage_gaps(payload)
        comparaison_incomplete = any(v.startswith("Comparaison C") for v in internes)
        seul = re.sub(r"^\s*(?:étape\s+)?\d+\s*[.):]\s*", "", service.lot_title(lots[0]), flags=re.I) if service and len(lots) == 1 else ""
        column.addWidget(_text(sans_balises(seul) or titre(cadrage["idea"], 85 if comparaison_incomplete and cadrage["decision"] is None else 200), style=f"font-size: 16px; font-weight: 600;"
                                                                                       f" color: {PALETTE['text_primary']};"))
        if seul:
            column.addWidget(_text("Votre demande : " + titre(cadrage["idea"], 120), role="subtitle"))
        # Le même premier regard que pour une mission finie : la conclusion, le résultat attendu, puis ce que l'utilisateur doit faire.
        ouvertes, manque = len(_user_questions(payload)), bool(internes or payload["missing_sources"] or not payload["acceptance"])
        fondations = not ouvertes and not manque and not lots and bool(payload.get("method"))      # même règle que le bouton
        prete = not ouvertes and not manque and lots
        doutes = hypotheses(payload.get("assumptions") or []) if lots else {"user": []}
        a_voir = len(doutes["user"])
        if cadrage["decision"] is None:
            synthese = Synthese()
            synthese.montrer({"ton": "status_ok" if prete else "status_wait" if fondations or ouvertes or manque else "accent", "volet": "", "points": [],
                              "titre": "Prête à confirmer" if prete else "Fondations à valider" if fondations else "Votre réponse est attendue" if ouvertes else "Analyse à reprendre" if reprendre else "Sources à vérifier" if externes else "Proposition incomplète" if manque else "Réponse à lire",
                              "resultat": ("La comparaison proposée n'est pas établie ; le coordinateur doit corriger son analyse." if comparaison_incomplete else
                                           "Les sources locales n'ont pas toutes été analysées ; la proposition n'est pas prête." if internes else
                                           "Le coordinateur n'a pas établi une proposition complète." if reprendre else sans_balises(payload["objective"])),
                              "suite": ("À vous : confirmez, ou répondez. Aucune décision supplémentaire." if not a_voir else
                                        f"À vous : lisez {plural(a_voir, 'point')} que vous seul pouvez vérifier, puis confirmez ou répondez.") if prete else
                              f"À vous : {'répondez à la question' if ouvertes == 1 else f'répondez aux {ouvertes} questions'} ci-dessous." if ouvertes else
                              "Relancez l'analyse selon la politique IA choisie. Aucune mission ne peut partir sur cette proposition." if reprendre else
                              "Vérifiez les sources indiquées ou précisez où les trouver." if externes else
                              "Le coordinateur doit établir les critères de réussite avant confirmation." if manque else
                              "À vous : validez les fondations, ou répondez. Aucun fichier du projet ne sera modifié." if fondations else "Aucune modification n'est prévue."})
            column.addWidget(synthese)
        else:
            column.addWidget(_text(sans_balises(payload["objective"])))
        # Demande d'origine consultable en un clic sans alourdir l'écran (contrat UX/UI)
        orig_row = DisclosureRow("Demande d'origine", meta="cliquer pour relire", meta_color=PALETTE["text_muted"])
        orig_row.body_layout.addWidget(_text(cadrage["idea"]))
        column.addWidget(orig_row)
        if internes:
            lots_manquants = {m.group(1) for value in internes if (m := re.search(r" : lot (\S+) non analysé", value))}
            cadre_pb, dedans_pb = self._cadre("warning")
            comparaisons = [v for v in internes if v.startswith("Comparaison C")]
            references = len(internes) - len(comparaisons)
            dedans_pb.addWidget(_text("Analyse insuffisante" if comparaisons else "Analyse locale insuffisante", role="sectionTitle"))
            dedans_pb.addWidget(_text((f"{plural(len(lots_manquants), 'lot')} non analysé{'s' if len(lots_manquants) > 1 else ''}, " if lots_manquants else "") +
                                      (f"{plural(references, 'référence')} concernée{'s' if references > 1 else ''}. " if references else "") +
                                      (f"{plural(len(comparaisons), 'comparaison')} à revoir par le coordinateur. " if comparaisons else "") +
                                      "Il ne s'agit pas de renseignements à inventer."))
            details = DisclosureRow("Sources et motifs techniques", meta=str(len(internes)))
            details.body_layout.addWidget(_text("\n".join(internes)))
            dedans_pb.addWidget(details)
            column.addWidget(cadre_pb)
        for problem, values in (("Sources ou informations à vérifier", externes),
                                ("Critères de réussite non établis", [] if payload["acceptance"] else
                                 ["Le coordinateur doit les définir et vous les proposer. Rien ne peut être confirmé sans critères."])):
            if values:
                cadre_pb, dedans_pb = self._cadre("warning")
                dedans_pb.addWidget(_text(problem, role="sectionTitle", style=f"color: {PALETTE['status_wait']};"))
                dedans_pb.addWidget(_text("\n".join(f"•  {v}" for v in values)))
                column.addWidget(cadre_pb)
        self._decisions(column, cadrage, service)
        if a_voir:
            cadre, dedans = self._cadre("warning")
            dedans.addWidget(_text("À vérifier par vous", role="sectionTitle"))
            dedans.addWidget(_text("L'application ne peut pas le savoir seule. Répondez si c'est faux.", role="subtitle"))
            for value in doutes["user"]:
                dedans.addWidget(constat(phrase(value), "status_wait"))
            column.addWidget(cadre)
        prevu, dedans = self._cadre()
        dedans.addWidget(_text("Travail proposé", role="sectionTitle"))
        titles = [re.sub(r"^\s*(?:étape\s+)?\d+\s*[.):]\s*", "", service.lot_title(v) if service else v, flags=re.I) for v in lots]
        dedans.addWidget(_text("\n".join(f"{n}.  {sans_balises(v)}" if n <= min(4, len(titles)) else f"•  {sans_balises(v)}"
                                         for n, v in enumerate(travail(payload, titles), 1))))
        column.addWidget(prevu)
        if lots:
            column.addWidget(aide_pedagogique("Exécution isolée", "Les modifications sont réalisées sur une branche dédiée.", memoire=self._aides))
        risks = payload.get("risks") or []
        if risks and lots:
            cadre_rk, dedans_rk = self._cadre("warning")
            dedans_rk.addWidget(_text("Points de vigilance", role="sectionTitle"))
            for value in risks[:3]:
                dedans_rk.addWidget(constat(phrase(value), "status_wait"))
            column.addWidget(cadre_rk)
        dossiers, comparisons, other_critique = structured_reasoning(payload.get("critique") or [])
        if dossiers or comparisons:
            meta = " · ".join(filter(None, (plural(len(dossiers), "décision") + " à réexaminer" if dossiers else "",
                                             plural(len(comparisons), "comparaison") if comparisons else "")))
            row = DisclosureRow("Décisions et alternatives examinées", meta=meta, meta_color=PALETTE["text_muted"])
            for dossier in dossiers:
                row.body_layout.addWidget(_text(sans_balises(dossier)))
            for subject, ways in comparisons.items():
                row.body_layout.addWidget(_text("Comparaison : " + sans_balises(subject), role="sectionTitle"))
                for way in ways:
                    row.body_layout.addWidget(_text(sans_balises(way)))
            column.addWidget(row)
        # Regroupement aéré des sections secondaires (contrat UX1/UX5 : densité maîtrisée)
        grouped_notes = [
            (name, values, note, tone)
            for name, values, note, tone in (
                ("Autres risques", risks[3:], "à lire avant de confirmer", "status_wait"),
                ("Vérifiable pendant la mission", doutes.get("mission"), "sans intervention de votre part", ""),
                ("Non vérifié", doutes.get(""), "à corriger si c'est faux", "status_wait"),
                ("Choisi pour vous", doutes.get("choix"), "modifiable dans votre réponse", ""),
                ("Hors du périmètre", payload.get("exclusions") or [], "", ""),
                ("Vérifications prévues", payload["acceptance"], "", ""),
            )
            if values and lots
        ]
        if grouped_notes:
            total_items = sum(len(v) for _, v, _, _ in grouped_notes)
            has_warn = any(t == "status_wait" for _, _, _, t in grouped_notes)
            group_row = DisclosureRow(
                "Périmètre, hypothèses et vérifications",
                meta=f"{total_items} élément(s)",
                meta_color=PALETTE["status_wait" if has_warn else "text_muted"],
            )
            for name, values, note, tone in grouped_notes:
                sub_title = f"{name} ({note})" if note else name
                group_row.body_layout.addWidget(
                    _text(sub_title, role="sectionTitle", style=f"color: {PALETTE[tone or 'text_secondary']};")
                )
                group_row.body_layout.addWidget(_text("\n".join(f"•  {sans_balises(en_mots(v))}" for v in values)))
            column.addWidget(group_row)
        if payload.get("method") and service and self._projet.coordination_id:
            self._fondations(column, cadrage, service)
        from workspace import action_of

        action = action_of(cadrage["idea"])
        if action is not None and action.id == "nettoyage":
            self._lien(column, "Ouvrir le nettoyage local", self.cleanup_requested.emit)
        for opinion in service.runs.opinions(cadrage["id"]) if service else []:
            content = opinion["content"]
            column.addWidget(_text(
                f"Avis de {service.agent_label(opinion['agent'])} : {VERDICTS[content['verdict']]}",
                role="sectionTitle"))
            column.addWidget(_text(sans_balises(content["summary"])))
            if content["points"]:
                self._section(column, "Points relevés", [("", "\n".join(f"• {sans_balises(p)}" for p in content["points"]))],
                              len(content["points"]))
        self._details = CollapsibleTechPanel("Afficher plus de détails")
        details = self._details.body_layout
        details.setSpacing(0)
        self._section(details, "Demande d'origine", [("", cadrage["idea"])], 1)
        detail_payload = {**payload, "critique": other_critique}
        for title, keys in SECTIONS:
            found = [(label, self._liste(key, detail_payload[key], service)) for key, label in keys if detail_payload.get(key)]
            if not found:
                continue
            row = self._section(details, title, found if len(keys) > 1 else [("", found[0][1])],
                                sum(len(detail_payload.get(key) or []) for key, _ in keys if key != "etapes"))
            if title == "Outils":
                self._lien(row.body_layout, "Choisir les outils", self.tools_requested.emit)
        details.addWidget(self.technique)
        column.addWidget(self._details)

    @staticmethod
    def _cadre(etat: str = "") -> tuple[QFrame, QVBoxLayout]:
        """Un encadrement léger : teinté s'il attend quelque chose, simple filet sinon."""
        frame = QFrame()
        frame.setObjectName("OutlineCard" if not etat else "")
        if etat:
            poser_etat(frame, etat)
        inner = QVBoxLayout(frame)
        inner.setContentsMargins(16, 16, 16, 16)
        inner.setSpacing(12)
        return frame, inner

    def _fondations(self, column: QVBoxLayout, cadrage: dict, service) -> None:
        """Une section par catégorie ; chaque élément dit s'il est nouveau et montre sa source sur place."""
        from method import LABELS

        found = service.fondations_proposees(self._projet.coordination_id, cadrage)
        comptes: dict[str, int] = {}
        for entry in (e for entries in found["groupes"].values() for e in entries):
            comptes[entry["etat"]] = comptes.get(entry["etat"], 0) + 1
        column.addWidget(_text("Fondations proposées", role="sectionTitle"))
        column.addWidget(_text(_etats(comptes) + f" · {found['conserves']} conservés sans changement", role="subtitle"))
        if found["contradictions"]:
            row = DisclosureRow("Contradictions dans vos documents", meta=f"{len(found['contradictions'])} à connaître", meta_color=PALETTE["status_wait"])
            row.toggle_btn.setToolTip("Répondez dans votre message si le conseil ne vous convient pas.")
            for said in found["contradictions"]:
                row.body_layout.addWidget(constat(said, "status_wait"))
            column.addWidget(row)
        if found["reglees"]:
            row = DisclosureRow("Évolutions et décisions déjà prises", meta=f"{len(found['reglees'])}, rien à décider")
            for said in found["reglees"]:
                row.body_layout.addWidget(fait(said, "subtitle"))
            column.addWidget(row)
        if found["a_lire"]:
            column.addWidget(constat("Certains énoncés de vos documents n'ont pas pu être classés : ils sont gardés sous « À classer ».", "status_wait"))
        for phase, entries in found["groupes"].items():
            states: dict[str, int] = {}
            for entry in entries:
                states[entry["etat"]] = states.get(entry["etat"], 0) + 1
            row = DisclosureRow(LABELS[phase], meta=_etats(states))
            row.toggle_btn.clicked.connect(lambda _checked=False, r=row, es=entries: self._remplir(r, es))
            column.addWidget(row)

    @staticmethod
    def _remplir(row: DisclosureRow, entries: list[dict]) -> None:
        if row.body_layout.count():      # construit à la première ouverture seulement
            return
        for entry in entries:
            exact = "\n".join(f"« {d['texte']} »{_mention(d)}\n{d['source']}, ligne {d['ligne']}" for d in entry["enonces"][:30])
            if len(entry["enonces"]) > 30:
                exact += f"\net {len(entry['enonces']) - 30} autres énoncés"
            row.body_layout.addWidget(fiche(
                entry["texte"], tag=entry["etat"], tone={"Nouveau": "accent", "Modifié": "status_wait", "Retiré": "status_alert", "Précisé": "status_ok"}.get(entry["etat"], "text_muted"),
                source=", ".join(entry["sources"]) if not exact else "", detail=(lambda t="\n\n".join(
                    filter(None, (f"Avant : {entry['avant']}" if entry["avant"] else "", exact))): t) if exact or entry["avant"] else None))

    def _decisions(self, column: QVBoxLayout, cadrage: dict, service) -> None:
        """Questions et choix contextuels. Aucun n'est présélectionné, et choisir ne lance rien."""
        from decisions import RECOMMEND, options

        payload = cadrage["payload"]
        self._choix = service.choices(cadrage["id"]) if service else {}
        questions = payload["questions"]
        visible = _user_questions(payload)
        if not visible:
            return
        column.addWidget(_text("Décision nécessaire" if len(visible) == 1 else "Décisions nécessaires",
                               role="sectionTitle"))
        page = column
        for n, entry in options(payload).items():
            if n not in visible:
                continue
            question = questions[n - 1]
            self._cadres[n], column = self._cadre("warning")
            page.addWidget(self._cadres[n])
            column.addWidget(_text(sans_balises(f"{visible.index(n) + 1}. {question}" if len(visible) > 1 else question), role="cardTitle"))
            advice = next((o for o in entry["options"] if o[0] == RECOMMEND), None)
            if advice:
                column.addWidget(_text(sans_balises(f"Recommandation du coordinateur : {advice[1]}. {advice[2]}"), role="subtitle"))
            row, self._boutons_choix[n] = FlowLayout(), {}
            for kind, label, reason in entry["options"]:
                button = QPushButton(label.replace("&", "&&"))
                button.setObjectName("ChoiceButton")
                button.setCheckable(True)
                if kind == RECOMMEND:
                    button.setIcon(icon("coche", PALETTE["nav_active"], 14))
                button.setToolTip(sans_balises(reason))
                button.setAccessibleName(f"{label}, réponse à : {question}")
                button.clicked.connect(lambda checked, q=n, text=label: self._choisir(q, text if checked else None))
                self._boutons_choix[n][label] = button
            explain = QPushButton("M'expliquer")
            explain.setObjectName("ChoiceButton")
            text = _text(sans_balises(entry["explanation"]), role="subtitle")
            text.hide()
            explain.clicked.connect(lambda _checked=False, q=n, box=text: self._expliquer(q, box))
            for button in (*self._boutons_choix[n].values(), explain):
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                row.addWidget(button)
            box = QWidget()
            box.setLayout(row)
            policy = box.sizePolicy()
            policy.setHeightForWidth(True)
            box.setSizePolicy(policy)
            column.addWidget(box)
            column.addWidget(text)
            self._notes[n] = _text("", role="muted")
            column.addWidget(self._notes[n])

    def _aller_decision(self) -> None:
        """Retrouver immédiatement la première décision non prise, sans envoyer ni changer un choix."""
        if not self._cadres or not self._dernier:
            return
        waiting, _revise = _user_waiting(self._dernier["payload"], self._choix)
        cadre = self._cadres.get(next(iter(waiting), None)) or next(iter(self._cadres.values()))
        body = self.zone.widget()
        if body is not None:
            self.zone.verticalScrollBar().setValue(cadre.mapTo(body, cadre.rect().topLeft()).y())

    def _choisir(self, number: int, label: str | None) -> None:
        try:
            self._vm.coordination.choose(self._dernier, number, label)
        except (ValueError, OSError) as exc:
            self._signaler(erreur=str(exc))
        self._choix = self._vm.coordination.choices(self._dernier["id"])
        self._etat()

    def _expliquer(self, number: int, box: QLabel) -> None:
        """Explication déjà fournie par l'analyse ; sinon, prépare la question sans l'envoyer."""
        if box.text():
            box.setVisible(box.isHidden())
            return
        start = f"Explique-moi la question {number} plus simplement, sans rien décider à ma place."
        if start not in self.idee_edit.toPlainText():
            self.idee_edit.appendPlainText(start)
        self.idee_edit.setFocus()

    def _avec_choix(self, message: str) -> str:
        """Réponse envoyée au cadrage : les choix faits, puis le texte libre."""
        from decisions import as_text

        current = self._dernier is not None and self._dernier["decision"] in (None, "correction")
        chosen = as_text(self._dernier["payload"], self._choix) if current else ""
        return "\n\n".join(filter(None, (f"Mes décisions :\n{chosen}" if chosen else "", message)))

    def _etat(self) -> None:
        """Ce que les choix et le texte en cours permettent. Appelé à chaque frappe : aucune lecture du projet."""
        from decisions import OTHER, options

        self._mesurer_texte()
        self._annoncer()
        if self._dernier is None or self._statut is None:
            if not self._runner.busy():
                self.envoyer_btn.setText("Envoyer")
                self.envoyer_btn.setToolTip("")
            self.decision_btn.hide()
            self.question_courante.hide()
            self._poids(True)
            self._situer()
            return
        payload, decision = self._dernier["payload"], self._dernier["decision"]
        waiting, revise = _user_waiting(payload, self._choix)
        writing = bool(self.idee_edit.toPlainText().strip())
        editable = decision in (None, "correction") and not self._runner.busy()
        entries = {n: entry for n, entry in options(payload).items() if n in _user_questions(payload)}
        question = payload["questions"][waiting[0] - 1] if waiting and editable else ""
        self.question_courante.setText(question)
        self.question_courante.setVisible(bool(question))
        self.decision_btn.setVisible(bool(self._cadres) and editable)
        self.decision_btn.setText(f"{plural(len(waiting), 'décision')} à prendre" if waiting else "Relire les décisions")
        for n, buttons in self._boutons_choix.items():
            for label, button in buttons.items():
                button.setChecked(self._choix.get(n) == label)
                button.setEnabled(editable)
            kind = next((k for k, label, _ in entries[n]["options"] if label == self._choix.get(n)), None)
            self._notes[n].setText(
                "" if decision == "approved" and kind is None else
                "Répondez dans le champ ci-dessous." if not buttons else
                "" if kind is None else f"Votre choix : {self._choix[n]}." + (
                    " Il modifie la proposition : envoyez-le pour la mettre à jour."
                    if kind == OTHER and decision != "approved" else ""))
            self._notes[n].setVisible(bool(self._notes[n].text()))
            poser_etat(self._cadres[n], "warning" if kind is None and decision != "approved" else "success")
        internes, externes, reprendre = cadrage_gaps(payload)
        retry = bool(reprendre and decision is None and not waiting and not writing)
        if not self._runner.busy():
            self.envoyer_btn.setText("Relancer l'analyse" if retry else "Envoyer")
            self.envoyer_btn.setToolTip("Relit les sources selon la politique IA choisie ; aucune mission lancée." if retry else "")
        missing = bool(internes or payload["missing_sources"] or not payload["acceptance"]
                       or not (payload["lots"] or payload.get("method")))
        self._bloque = decision != "approved" and bool(waiting or revise or missing or writing)
        if decision == "approved":
            text, tone = "Confirmé", "status_ok"
        elif waiting:
            text, tone = ("Décision requise" if len(entries) == 1 else
                          f"{plural(len(waiting), 'décision')} sur {len(entries)} à prendre"), "status_wait"
        elif missing:
            text, tone = ("Analyse incomplète" if reprendre else "Sources à vérifier" if externes else
                          "À compléter" if payload["lots"] or payload.get("method") else "Rien à lancer"), "status_wait"
        elif revise or writing or decision == "correction":
            text, tone = "Réponse à envoyer", "status_wait"
        elif payload.get("method") and not payload["lots"]:
            text, tone = "À valider", "status_wait"
        else:
            text, tone = "Prêt à confirmer", "status_ok"
        self._statut.setText(text)
        badge = "success" if tone == "status_ok" else "warning"
        pastille(self._statut, badge)
        # Un seul bouton plein à la fois : confirmer quand tout est prêt, répondre sinon.
        self._poids(self._bloque or self.confirmation.isHidden() or self._runner.busy())
        self._situer()
        self.confirmer_btn.setEnabled(not self._bloque)
        self.valider_btn.setEnabled(not self._bloque)
        self.controle_auto.setVisible(bool(payload["lots"] and not self._bloque and not self.confirmation.isHidden()))
        self.confirmer_btn.setToolTip(
            "Prenez d'abord les décisions en attente." if waiting else
            "Envoyez d'abord votre réponse : la proposition doit en tenir compte." if revise or writing else
            "Analyse incomplète : relancez-la avant confirmation." if reprendre else
            "La proposition est incomplète." if missing else
            "Enregistre le référentiel ; aucune mission, aucun fichier du projet modifié." if self._seul else
            "Crée une branche dédiée ; vos fichiers actuels ne changent pas.")
        tests = bool(self.commandes_edit.text().strip())
        self._dire_tests()
        self._details.set_title("Afficher plus de détails",
                                meta="" if tests or self._seul or decision is not None else "Aucun test ne sera lancé",
                                meta_color=PALETTE["status_wait"])

    def _annoncer(self) -> None:
        """Dit avant l'envoi ce qui sera fait d'une IA gratuite demandée. À chaque frappe, seule la lecture des mots
        tourne ; l'état des IA n'est relu que si le souhait lu, le niveau qu'il demande ou le projet change."""
        from reflection import niveau_voeu

        texte = self.idee_edit.toPlainText()
        service = self._vm.coordination
        projet = self._projet.coordination_id if self._projet is not None else None
        contexte = (self._projet.project_id if self._projet else None,
                    self._dernier["id"] if self._reponse() else None)
        voeu = self.politique.lire(texte, self._gratuit_parent)
        if not texte.strip() and self._reponse() and self._dernier["decision"] is None and cadrage_gaps(self._dernier["payload"])[2]:
            waiting, _ = _user_waiting(self._dernier["payload"], self._choix)
            if not waiting:
                self._annonce_pour = None
                dit = "La relance conserve le niveau requis par la demande précédente et la politique IA choisie."
                self.annonce_label.setText(dit)
                self.annonce_label.setVisible(True)
                return
        cle = (voeu, niveau_voeu(voeu, texte), contexte)
        if cle == self._annonce_pour:
            return
        self._annonce_pour = cle
        dit = service.annonce(projet or "", texte, voeu=voeu) if voeu and voeu != "ambigu" and service is not None else ""
        self.annonce_label.setText(dit)
        self.annonce_label.setVisible(bool(dit))

    def _reponse(self) -> bool:
        """Vrai si l'envoi répond à une proposition ouverte ; faux si c'est une première demande."""
        return self._dernier is not None and self._dernier["decision"] in (None, "correction")

    def _mesurer_texte(self) -> bool:
        """La limite d'une première demande se lit pendant la saisie ; vrai si l'envoi est possible."""
        from framing import MAX_IDEA

        said, trop = longueur(self.idee_edit.toPlainText(), MAX_IDEA)
        trop = trop and not self._reponse()
        self.longueur_label.setText("" if self._reponse() else said)
        self.longueur_label.setStyleSheet(f"color: {PALETTE['status_alert']};" if trop else "")
        self.envoyer_btn.setEnabled(self._projet is not None and self._vm.coordination is not None and not trop)
        return not trop

    def _poids(self, fort: bool) -> None:
        name = "PrimaryButton" if fort else "GhostButton"
        if self.envoyer_btn.objectName() != name:
            self.envoyer_btn.setObjectName(name)
            self.envoyer_btn.style().unpolish(self.envoyer_btn)
            self.envoyer_btn.style().polish(self.envoyer_btn)
        self.idee_edit.setFixedHeight(32 if not fort else 56 if self._reponse() else 96)

    def _dire_tests(self) -> None:
        """Les tests ont été essayés pendant la réflexion : le dire avant la confirmation, jamais après."""
        pret = self._vm.coordination.tests_prets(self._projet.coordination_id, self._projet.root_path,
                                                 self.commandes_edit.text()) if self._tests_dits and self._projet else None
        texte = "" if pret is None else (
            f"Tests vérifiés avant le lancement : {plural(pret['collected'], 'test prêt')}." if pret["ready"] and pret["collected"] else
            "Commande de tests trouvée. La mission la vérifiera avant toute modification." if pret["ready"] else
            f"Les tests du projet ne démarrent pas sur ce PC : {pret['reason']} Vous pouvez lancer quand même, mais ils ne prouveront "
            "pas le résultat. La commande se corrige dans « Afficher plus de détails », puis « Diagnostic avancé ».")
        self.tests_prets.setText(texte)
        self.tests_prets.setStyleSheet(f"color: {PALETTE['status_ok' if pret and pret['ready'] else 'status_wait']};")
        self.tests_prets.setVisible(bool(texte))
        self.conditions.setVisible(bool(self.prevision.text() or texte))
        self.conditions.setToolTip("Défiler pour lire toutes les conditions de lancement." if texte else "")

    def _liste(self, key: str, values: list[str], service) -> str:
        if key == "tools":
            values = [_tool(v) for v in values]
        elif key == "etapes":
            values = [_etape(v) for v in values]
        elif key == "assumptions":
            values = [en_mots(v) for v in values]
        elif key == "critique":
            dossiers, alternatives, other = structured_reasoning(values)
            values = [*other, *dossiers, *(subject + "\n" + "\n".join(ways)
                                           for subject, ways in alternatives.items())]
        elif key == "method" and service is not None:
            from method import describe

            values = describe(values, service.method(self._projet.coordination_id)["items"])
        return "\n".join(f"{i}. {sans_balises(v)}" if key == "lots" else f"• {sans_balises(v)}"
                         for i, v in enumerate(values, 1))

    @staticmethod
    def _section(column: QVBoxLayout, title: str, parts: list[tuple[str, str]], count: int) -> CollapsibleTechPanel:
        row = CollapsibleTechPanel(title)
        row.set_title(title, meta=plural(count, "élément"))
        for label, text in parts:
            if label:
                row.body_layout.addWidget(_text(label, role="muted"))
            row.body_layout.addWidget(_text(text))
        column.addWidget(row)
        return row

    @staticmethod
    def _lien(column: QVBoxLayout, text: str, handler) -> None:
        button = QPushButton(text)
        button.setObjectName("LinkButton")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(lambda _checked=False: handler())
        column.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)

    def _boutons(self) -> None:
        service = self._vm.coordination
        busy = self._runner.busy()
        ready = self._projet is not None and service is not None
        payload = self._dernier["payload"] if self._dernier else None
        open_draft = payload is not None and self._dernier["decision"] is None
        run = service.runs.run_for_framing(self._dernier["id"]) if service and self._dernier else None
        # Une confirmation déjà donnée dont la mission n'a pas pu être créée reste proposée.
        pending = payload is not None and self._dernier["decision"] == "approved" and run is None
        # Un référentiel seul se valide : il n'y a alors aucune mission à lancer.
        self._seul = payload is not None and not payload["lots"] and bool(payload.get("method"))
        self.confirmation.setVisible(ready and not busy and (open_draft or pending and bool(payload["lots"])))
        has_active = bool(
            ready and service.runs.runs(project_id=self._projet.coordination_id, states=("running", "queued"))
        )
        self.confirmer_btn.setText(
            "Valider les fondations" if self._seul
            else ("Confirmer et mettre en file" if has_active else "Confirmer et lancer")
        )
        comparaison_incomplete = bool(open_draft and any(v.startswith("Comparaison C") for v in cadrage_gaps(payload)[0]))
        # Do not advertise estimated mission consumption for a proposal the
        # coordinator still has to repair; preserve space for its real cause.
        said = service.prevision(payload) if ready and payload is not None and not self.confirmation.isHidden() and not comparaison_incomplete else ""
        self.prevision.setText(said)
        self.prevision.setVisible(bool(said))
        self._tests_dits = bool(said)
        reste = suites(payload) if payload is not None and not self._seul else []
        if self.enchainer.property("cadrage") != (self._dernier or {}).get("id"):
            self.enchainer.setProperty("cadrage", (self._dernier or {}).get("id"))
            self.enchainer.setChecked(False)      # un accord se donne pour cette proposition, jamais pour la suivante
        self.enchainer.setVisible(bool(reste))
        if self.controle_auto.property("cadrage") != (self._dernier or {}).get("id"):
            self.controle_auto.setProperty("cadrage", (self._dernier or {}).get("id"))
            self.controle_auto.setChecked(False)
        self.controle_auto.setVisible(bool(payload and payload["lots"] and not self._bloque and not self.confirmation.isHidden()))
        self.enchainer.setText("Enchaîner aussi la mission suivante annoncée" if len(reste) == 1 else
                               f"Enchaîner aussi les {len(reste)} missions suivantes annoncées")
        self.suites_label.setText("Ensuite : " + " · ".join(f"{n}. {s}" for n, s in enumerate(reste, 2)))
        self.suites_label.setVisible(bool(reste))
        self.enchainer.setToolTip("\n".join([*(f"{n}. {s}" for n, s in enumerate(reste, 2)),
                                             "Cadrées et lancées seules, l'une après l'autre. Une question, une dépense ou une "
                                             "réserve non levée arrête l'enchaînement. Rien n'est ajouté au projet sans vous."]))
        self.valider_btn.setVisible(open_draft and not self._seul and bool(payload.get("method")))
        self.approfondir_btn.setVisible(open_draft)
        self.avis_btn.setVisible(open_draft)
        self.technique.setVisible(not self.confirmation.isHidden())
        if not self.confirmation.isHidden() and not self.commandes_edit.isModified():
            texte, personnelle = service.suggestion(self._projet.coordination_id, self._projet.root_path)
            self._suggestion = (self._projet.coordination_id, texte, personnelle)
            self.commandes_edit.setPlaceholderText(
                "Commande personnelle illisible. Indiquez une commande ou « auto »."
                if personnelle and not texte and service.commande_illisible(self._projet.coordination_id)
                else "Aucun : le résultat sera livré sans avoir été testé")
            self.commandes_edit.setText(texte)
            self.commandes_edit.setCursorPosition(0)
        self.nouvelle_btn.setVisible(self._dernier is not None and not busy)
        self.idee_edit.setEnabled(ready and not busy)
        self.saisie.setVisible(not busy)
        reprendre = bool(open_draft and not _user_questions(payload) and cadrage_gaps(payload)[2])
        self.saisie_titre.setText("Précision facultative" if reprendre else "Votre réponse" if self._reponse() else "Votre demande")
        self.idee_edit.setAccessibleName(self.saisie_titre.text())
        self.idee_edit.setPlaceholderText(
            "Vous pouvez relancer l'analyse sans écrire, ou apporter une précision." if reprendre else
            "Répondez librement, apportez une précision ou une alternative…" if open_draft else
            "Que voulez-vous faire ?")
        self._etat()

    # ------------------------------------------------------------ actions

    def _nouvelle_demande(self) -> None:
        self._nouvelle = True
        self._echec = ""
        self._signaler()
        self.demande_changed.emit()
        self.politique.oublier()
        self.idee_edit.clear()
        self._afficher()
        self.idee_edit.setFocus()

    def rouvrir(self) -> None:
        """Revient à la proposition en attente ; une demande commencée est gardée en brouillon."""
        if not self._nouvelle or self._projet is None or self._runner.busy() or self._echec:
            return  # en cours ou échouée : la demande et son message restent affichés
        text = self.idee_edit.toPlainText().strip()
        if text:
            self._vm.save_intent_draft(self._projet.project_id, text)
        self._nouvelle = False
        self._signaler()
        self.idee_edit.clear()
        self._afficher()

    def soumettre(self, text: str, politique: str | None = None) -> bool:
        """Envoi depuis l'écran Projet : toujours une nouvelle demande. Faux si elle n'est pas partie."""
        if self._projet is None or self._vm.coordination is None:
            return False
        if self._runner.busy():
            self._signaler(activite="Une réflexion est en cours : attendez sa fin ou annulez-la.")
            return False
        self._nouvelle_demande()
        if politique is not None:
            self.politique.choisir(politique)
        self.idee_edit.setPlainText(text)
        self._envoyer(text)
        return self._runner.busy()

    def preparer_texte(self, text: str) -> None:
        """Demande rédigée par une autre page, à relire. Aucune IA n'est appelée avant « Envoyer »."""
        if self._projet is None or self._runner.busy():
            self._signaler(activite="Une réflexion est en cours : attendez sa fin ou annulez-la.")
            return
        if self.idee_edit.toPlainText().strip() and QMessageBox.question(
                self, "Nouvelle demande", "Remplacer le texte que vous étiez en train d'écrire ?") != QMessageBox.StandardButton.Yes:
            return
        self._nouvelle_demande()
        self.idee_edit.setPlainText(text)
        self._pret()

    def preparer(self, action_id: str, idea: str = "", *, auto_launch: bool = False, politique: str | None = None) -> None:
        """Prépare la demande d'une action ; si auto_launch=True, lance directement jusqu'à la mission."""
        from workspace import PREPARED, action_of, request

        if self._projet is None or self._vm.coordination is None:
            return
        if self._runner.busy():
            self._signaler(activite="Une réflexion est en cours : attendez sa fin ou annulez-la.")
            return
        action = next(a for a in PREPARED if a.id == action_id)
        written = self.idee_edit.toPlainText().strip()
        if written and action_of(written) is None and QMessageBox.question(
                self, action.label, "Remplacer le texte que vous étiez en train d'écrire ?"
        ) != QMessageBox.StandardButton.Yes:
            return
        self._nouvelle_demande()
        if politique is not None and hasattr(self, "politique"):
            self.politique.choisir(politique)
        full_text = request(action) + idea
        self.idee_edit.setPlainText(full_text)
        if action_id in ("tests", "outils") and not self._suivi_possible():
            return
        self._auto_confirm_action = action_id if auto_launch and action_id not in ("fondations", "reprise") else ""
        if action_id == "tests":
            self._mesurer(auto_send=auto_launch)
        elif action_id == "outils":
            self._rechercher(auto_send=auto_launch)
        elif auto_launch and action_id not in ("fondations", "reprise"):
            self._envoyer(full_text)
        else:
            self._pret()
        if action_id == "fondations":  # l'utilisateur complète la phrase
            self.idee_edit.moveCursor(QTextCursor.MoveOperation.End)

    def _suivi_possible(self) -> bool:
        """Sans Git, propose un historique privé ; le dossier du projet ne change pas."""
        service, root = self._vm.coordination, self._projet.root_path
        try:
            self._vm.require_active_lifecycle(self._projet.project_id)
            if service.versioned(root):
                return True
            if QMessageBox.question(
                    self, "Projet sans Git", "Ce dossier n'utilise pas Git. AI Coordinator peut garder un "
                    "historique privé sur cet ordinateur, hors de votre dossier et sans compte GitHub. Il "
                    "permet de travailler sur une copie et de revenir en arrière.\n\nL'activer pour ce projet ?"
            ) != QMessageBox.StandardButton.Yes:
                self._signaler(erreur="Un historique est nécessaire pour protéger votre dossier.")
                return False
            service.enable_history(root)
        except (OSError, ValueError) as exc:
            self._signaler(erreur=str(exc))
            return False
        return True

    def _pret(self, note: str = "") -> None:
        self._signaler(activite=note or "Demande préparée, pas encore envoyée.", suite="À vous : modifiez-la si besoin, puis envoyez-la.")

    def _mesurer(self, *, auto_send: bool = False) -> None:
        service, root = self._vm.coordination, self._projet.root_path
        project = self._vm.coordination_project_id(self._projet.project_id)
        text = service.commands(project, root)
        if text == "auto":
            if auto_send:
                self._envoyer(self.idee_edit.toPlainText().strip())
            else:
                self._pret("Aucun test reconnu : la demande portera sur les tests à créer.")
            return

        def done(measure: object) -> None:
            results = measure["results"]
            passed = sum(r["status"] == "passed" for r in results)
            self._boutons()
            if auto_send:
                self._envoyer(self.idee_edit.toPlainText().strip())
            else:
                self._pret(f"Tests mesurés : {passed} commande(s) réussie(s) sur {len(results)}.")

        self._lancer("Tests en cours sur une copie", lambda: service.measure_tests(project, root, text),
                     done, suite="Ensuite : la demande, avec ces résultats, à relire avant l'envoi. Aucune IA n'est appelée.")

    def _rechercher(self, *, auto_send: bool = False) -> None:
        from method import plural, short

        service, root = self._vm.coordination, self._projet.root_path
        project = self._vm.coordination_project_id(self._projet.project_id)
        words = "\n".join(f"• {q}" for q in service.tool_searches(root).values())
        if QMessageBox.question(
                self, "Rechercher sur GitHub", "Seuls ces mots généraux seront envoyés à GitHub, "
                f"gratuitement et sans IA :\n\n{words}\n\nLancer la recherche ?"
        ) != QMessageBox.StandardButton.Yes:
            self._auto_confirm_action = ""
            self._pret("Recherche non lancée.")
            return

        def done(report: object) -> None:
            self._boutons()
            found, partial = report["candidats"], f"\nRésultat partiel : {report['erreurs'][0]}." if report["erreurs"] else ""
            if auto_send:
                self._envoyer(self.idee_edit.toPlainText().strip())
                return
            if not found:
                self._signaler(activite="Aucun nouvel outil trouvé. Aucune IA n'a été appelée." + partial)
                return
            lines = "\n".join(f"• {c['nom']} : {short(c.get('usage') or 'usage non décrit', 110)}" for c in found)
            self._signaler(activite=f"{plural(len(found), 'outil trouvé')} sur GitHub, sans IA :\n{lines}{partial}\n\n"
                           "Chacun peut être évalué gratuitement dans Outils. Pour une recommandation argumentée d'une IA, envoyez la demande ci-dessous."
                           )

        self._lancer("Recherche publique en cours", lambda: service.search_tools(project, root), done,
                     suite="Ensuite : les outils trouvés, à évaluer. Aucune IA n'est appelée.")

    def _bouton_envoyer(self) -> None:
        if self._runner.busy():
            self._annulee = True
            self._vm.coordination.cancel_reflection()
            self._signaler(activite="Annulation…")
            return
        text = self.idee_edit.toPlainText().strip()
        if not text and self._reponse() and self._dernier["decision"] is None and cadrage_gaps(self._dernier["payload"])[2]:
            waiting, _ = _user_waiting(self._dernier["payload"], self._choix)
            if not waiting:
                self._envoyer(self._avec_choix(RETRY_FRAMING))
                return
        if not text and self._choix and self._reponse():
            waiting, revise = _user_waiting(self._dernier["payload"], self._choix)
            if self._dernier["decision"] is None and not revise:  # rien à recalculer : une analyse serait inutile
                self._signaler(activite="Il reste une décision à prendre." if waiting else
                               "Vos choix suivent la recommandation : vous pouvez confirmer sans nouvelle analyse.")
                return
        self._envoyer(self._avec_choix(text))

    def _envoyer(self, message: str) -> None:
        if not message:
            self._signaler(erreur="Décrivez d'abord votre demande.")
            return
        if not self._mesurer_texte():
            self._signaler(erreur="Votre demande est trop longue : " + self.longueur_label.text() + ". Rien n'a été envoyé.")
            return
        if not self._suivi_possible():
            return
        previous = self._dernier
        follow_up = previous is not None and previous["decision"] in (None, "correction")
        project_id = self._projet.project_id
        if not follow_up:
            self._vm.save_intent_draft(project_id, message)
        options = {}
        if self.politique.choix() is not None:
            options["choix_gratuit"] = self.politique.choix()
        self._envoye = message
        self._lancer("Le coordinateur lit le projet et réfléchit",
                     lambda: self._vm.poursuivre_cadrage(
                         project_id, message, previous["id"] if follow_up else None, **options),
                     self._reflexion_terminee, suivre=True,
                     suite="Ensuite : une proposition à relire ici. Rien ne sera modifié avant votre accord.")
        if self._runner.busy():
            self._afficher()
        else:
            self._envoye = ""

    def _reflexion_terminee(self, _framing_id: object) -> None:
        auto_act = getattr(self, "_auto_confirm_action", "")
        self._auto_confirm_action = ""
        self._nouvelle = False
        self.politique.oublier()
        self.idee_edit.clear()
        self._vm.save_intent_draft(self._projet.project_id, "")
        self.commandes_edit.setModified(False)
        # Le résultat appartient au projet qui a envoyé la demande. Recharger
        # normalement le nouveau projet (et son brouillon), sans lui transférer
        # une éventuelle autorisation de lancement automatique.
        active = self._vm.get_active_project()
        if active is None or self._projet.project_id != active.project_id:
            self.recharger()
            return
        self._projet = active
        self._afficher()
        payload = (self._dernier or {}).get("payload") or {}
        ready = (
            bool(auto_act)
            and not self._annulee
            and (self._dernier or {}).get("decision") is None
            and not payload.get("questions")
            and not payload.get("missing_sources")
            and bool(payload.get("acceptance"))
            and (bool(payload.get("lots")) or self._seul)
        )
        if ready:
            self._confirmer()

    def _avis(self) -> None:
        framing, root = self._dernier, self._projet.root_path
        self._lancer("Une autre IA examine la proposition",
                     lambda: self._vm.coordination.second_opinion(framing, root),
                     lambda _agent: self._afficher(), suivre=True,
                     suite="Ensuite : son avis s'ajoute sous la proposition. À vous de décider.")

    def _prerempli(self) -> tuple[str, bool] | None:
        """Une saisie manuelle reste personnelle même si elle reproduit la suggestion."""
        if self.commandes_edit.isModified():
            return self.commandes_edit.text(), True
        if self._suggestion is None or self._projet is None or self._suggestion[0] != self._projet.coordination_id:
            return None
        return self._suggestion[1], self._suggestion[2]

    def _valider(self) -> None:
        try:
            self._vm.require_active_lifecycle(self._projet.project_id)
            self._vm.coordination.validate(self._dernier["id"], self._projet.coordination_id,
                                           self.commandes_edit.text(), self._prerempli())
        except (ValueError, OSError) as exc:
            self._signaler(erreur=str(exc))
            return
        self._signaler()
        self.commandes_edit.setModified(False)
        self._afficher()
        self.reference_validated.emit()

    def _confirmer(self) -> None:
        if self._seul:
            self._valider()
            return
        try:
            self._vm.require_active_lifecycle(self._projet.project_id)
            run_id = self._vm.coordination.confirm(
                self._dernier["id"], self._projet.coordination_id, self._projet.root_path,
                self.commandes_edit.text(), self._prerempli(),
                enchainer=self.enchainer.isChecked() and not self.enchainer.isHidden(),
                **({"controle_auto": True} if self.controle_auto.isChecked() and not self.controle_auto.isHidden()
                   and not self.confirmation.isHidden() and self.controle_auto.property("cadrage") == self._dernier["id"] else {}))
        except (ValueError, RuntimeError) as exc:
            self._signaler(erreur=str(exc))
            self._afficher()
            return
        self._signaler()
        self.commandes_edit.setModified(False)
        self._afficher()
        self.mission_started.emit(run_id)

    def _lancer(self, activity: str, fn, on_done, *, suite: str = "", suivre: bool = False) -> None:
        self._signaler()
        self._suite, self._suivre = suite, suivre
        self._activity, self._debut, self._echec, self._annulee = activity, 0, "", False
        suite = self._dernier is not None and self._dernier["decision"] in (None, "correction")
        texte = self._dernier["idea"] if suite else self.idee_edit.toPlainText()
        self._sujet = titre(texte) if texte.strip() else ""

        def finished(result: object) -> None:
            self._timer.stop()
            self._envoye = ""
            self._signaler()
            on_done(result)
            self.demande_changed.emit()

        def failed(message: str) -> None:
            self._timer.stop()
            self._envoye = ""
            self._signaler(erreur=message)
            self._echec = "" if self._annulee else message
            self._auto_confirm_action = ""
            # Une demande de correction peut déjà être enregistrée : relire l'état réel.
            # En cas d'annulation, aucun bandeau d'échec ne déclenchera le retour
            # au projet actif depuis Projet : effectuer ce retour explicitement.
            if self._annulee and self._projet.project_id != self._vm.active_project_id:
                self.recharger()
            else:
                self._afficher()
            self.demande_changed.emit()

        if self._runner.start(fn, finished, failed):
            self._tick()
            self._timer.start()
            self._boutons()

    def _tick(self) -> None:
        fait_ = self._vm.coordination.activite_reflexion if self._suivre else ""
        if self._annulee:      # le chronomètre ne doit pas effacer la confirmation de l'annulation
            self._signaler(activite="Annulation…")
        else:
            self._signaler(activite=f"{self._activity}… {self._debut // 60}:{self._debut % 60:02d}",
                           detail=f"En ce moment : {fait_[:1].lower() + fait_[1:]}." if fait_ else "", suite=self._suite)
        self._debut += 1
        self.demande_changed.emit()

    def shutdown(self) -> bool:
        if self._vm.coordination is not None:
            self._vm.coordination.cancel_reflection()
        self._timer.stop()
        return self._runner.shutdown()


