"""Outils : ce qui sert au projet ouvert, justifié par le coordinateur et décidé par l'utilisateur.

Quatre faits restent distincts : l'intérêt pour ce projet, l'autorisation, l'installation et la
disponibilité réelle. La veille informe ; elle n'installe ni ne met à jour aucun outil.
"""

from __future__ import annotations

import re
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFrame, QGridLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from ..theme import PALETTE
from ..widgets.action_card import ActionCard, CardGrid
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.facts import text, vider
from ..widgets.flow import FlowLayout
from ..widgets.pulse import beside
from ..workers import TaskRunner
from .scoping_view import sans_balises
from .workspace_dialogs import _label

DECISIONS = {"valide": "Autorisé", "rejete": "Refusé", "candidat": "À décider", "evalue": "À décider"}
CRITERIA = {"licence": "Licence", "maintenance": "Maintenance", "securite": "Sécurité", "cout": "Coût",
            "compatibilite": "Compatibilité"}
CATEGORIES = {"verification": "Contrôle du code", "qualite": "Qualité du code", "tests": "Tests", "securite": "Sécurité",
              "documentation": "Documentation", "unreal": "Unreal"}
ORDER = ("prêt à servir", "pertinent", "à évaluer", "déjà exploité", "non nécessaire")
# Le premier filtre répond à la question de la page ; un refus n'y revient que si un fait a changé depuis.
FILTRES = (
    ("ici", "Utiles à ce projet", lambda t: t["pertinence"] in ("prêt à servir", "pertinent", "déjà exploité")
     and (t["decision_utilisateur"] != "rejete" or bool(t["change"]))),
    ("evaluer", "À évaluer", lambda t: t["pertinence"] == "à évaluer" and t["decision_utilisateur"] != "rejete"),
    ("refuses", "Refusés", lambda t: t["decision_utilisateur"] == "rejete"),
    ("inutiles", "Sans utilité ici", lambda t: t["pertinence"] == "non nécessaire" and t["decision_utilisateur"] != "rejete"),
    ("tous", "Tous", lambda t: True))


def pilote(tool: dict) -> bool:
    """AI Coordinator sait-il lancer cet outil lui-même pendant une mission ?"""
    from toolbox import CHECKERS
    return tool["url"] in CHECKERS


def presence(tool: dict) -> str:
    """Où en est l'outil sur ce PC ; un service distant n'a rien à installer."""
    if tool["present"]:
        return "Présent"
    if tool["installable"]:
        return "Non installé"
    if tool["pertinence"] == "déjà exploité":
        return "Dans le projet"
    return "Rien à installer" if tool.get("automatique") else "Non vérifié"


def efficacite(tool: dict) -> str:
    """Ce qu'un essai réel a montré sur ce projet ; sans essai lisible, rien n'est démontré."""
    from toolbox import trial_established
    essai = (tool["evaluation"] or {}).get("essai") or {}
    if not trial_established(essai):
        return "non démontrée sur ce projet"
    return (f"essai réussi, {essai['findings']} point(s) signalé(s), à vérifier" if essai["findings"]
            else "essai réussi, aucun point signalé : bénéfice surtout préventif")


def place(tool: dict) -> str:
    """Un outil dont AI Coordinator fait déjà le métier ne se présente pas comme un outil du projet."""
    return "Interne" if tool.get("interne") and tool["pertinence"] == "non nécessaire" else tool["pertinence"].capitalize()


def conseil(tool: dict) -> str:
    """Recommandation tirée des états réels, sans appel à une IA."""
    if tool["decision_utilisateur"] == "rejete":
        return "Vous l'avez refusé : le coordinateur ne l'utilise pas."
    if tool["pertinence"] == "déjà exploité":
        return "Déjà utile à ce projet : rien à faire."
    if tool["pertinence"] == "prêt à servir":
        return ("Autorisé et installé : la prochaine mission qui modifie des fichiers concernés le lancera."
                + ("" if tool["evaluation"] else " Vous pouvez l'essayer avant, sur une copie."))
    if tool.get("automatique") and tool["pertinence"] == "pertinent":
        return "Complément facultatif : rien à faire si vous n'en voulez pas."
    if place(tool) == "Interne":
        return "Relève du coordinateur lui-même, pas de votre projet."
    if tool["pertinence"] == "non nécessaire":
        return "Inutile pour ce projet aujourd'hui."
    if not tool["present"] and tool["installable"]:
        return "Conseil : l'installer. Il sera aussitôt essayé sur une copie du projet."
    if tool["decision_utilisateur"] == "valide" and not pilote(tool):
        return "Autorisé, mais AI Coordinator ne sait pas encore le lancer pendant une mission."
    if not tool["evaluation"]:
        return "Conseil : évaluer son bénéfice réel avant de l'ajouter au projet."
    return "Évalué : à vous de l'autoriser ou non." if tool["decision_utilisateur"] != "valide" else "Autorisé et utilisable par les missions."


def categorie(tool: dict) -> str:
    """Catégorie enregistrée par le catalogue ou la recherche ; absente, elle n'est pas devinée."""
    raw = (tool.get("categorie") or "").strip()
    return CATEGORIES.get(raw.split(" ")[0].lower(), raw.capitalize()) if raw else ""


def version_neuve(tool: dict) -> str:
    """Version publiée plus récente que celle de ce PC, seulement quand les deux se lisent."""
    def lue(value) -> tuple[int, ...]:
        found = re.fullmatch(r"v?(\d+(?:\.\d+)+)", (value or "").strip())
        return tuple(int(n) for n in found.group(1).split(".")) if found else ()
    here, out = lue(tool["version_installee"]), lue((tool["veille"] or {}).get("version_observee"))
    return ".".join(map(str, out)) if here and out > here else ""


def a_signaler(tool: dict) -> tuple[str, str]:
    """(texte, teinte) d'une carte, seulement quand l'utilisateur a quelque chose à faire ou à savoir ; sinon rien."""
    decision, useful = tool["decision_utilisateur"], tool["pertinence"] in ("prêt à servir", "pertinent")
    if decision == "rejete":
        return ("Refusé, à revoir : un fait a changé", "status_wait") if tool["change"] else ("Refusé", "text_muted")
    if tool.get("nouveau"):
        return "Trouvé par la recherche, à évaluer", "accent"
    if tool.get("automatique"):
        return "", ""
    if useful and decision == "valide" and not tool["present"] and tool["installable"]:
        return "Autorisé, mais pas installé", "status_wait"
    if useful and decision != "valide" and tool["present"]:
        return "À autoriser pour servir en mission", "status_wait"
    if useful and decision != "valide" and tool["installable"]:
        return "À installer et à autoriser pour servir", "status_wait"
    return (f"Version {neuve} publiée", "accent") if (neuve := version_neuve(tool)) else ("", "")


def court(value: str, limite: int = 130) -> str:
    value = " ".join(value.split())
    return value if len(value) <= limite else value[:limite].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


class ToolCard(ActionCard):
    """Un outil en trois lignes : nom, utilité, pertinence ici. Un état n'apparaît que s'il appelle un geste."""

    def __init__(self, tool: dict) -> None:
        usage = sans_balises(tool["usage"] or "") or "Utilité non décrite par sa source."
        super().__init__("outils", tool["nom"].replace("/", "/\u200b").replace("_", "_\u200b"), court(usage))
        self.setAccessibleName(tool["nom"])
        self.url = tool["url"]
        self.mark.hide()
        self.setMinimumWidth(1)          # un nom long s'enroule au lieu d'élargir la grille
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)     # même hauteur sur une rangée
        self.context = _label(" · ".join(filter(None, (place(tool), categorie(tool)))))
        said, tone = a_signaler(tool)
        self.need = _label(said, "subtitle")
        if said:
            self.need.setStyleSheet(f"color: {PALETTE[tone]};")
        for label in (self.title, self.detail):
            label.setTextFormat(Qt.TextFormat.PlainText)
        for label in (self.context, self.need):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self.layout().addWidget(label)
        self.need.setVisible(bool(said))
        self.setToolTip(usage if len(usage) > 130 else "")
        self.setAccessibleDescription(". ".join(filter(None, (usage, self.context.text(), said))))

    def face(self) -> tuple:
        return self.url, self.title.text(), self.accessibleDescription()


class CatalogView(QWidget):
    request_prepared = Signal(str)

    def __init__(self, viewmodel=None, *, preview: bool = False) -> None:
        super().__init__()
        self._preview = preview
        self._vm, self._runner = viewmodel, TaskRunner(self)
        # Une lecture peut se terminer après un aller-retour entre deux projets.
        # La portée de l'affichage et la génération doivent toutes deux correspondre.
        self._scope = None
        self._generation = 0
        self._rendered_generation = None
        self._essayes: set = set()      # essais lancés seuls : une seule fois par outil et par dossier
        self._presence = QTimer(self)   # une installation se finit dans sa fenêtre : la page le voit d'elle-même
        self._presence.setInterval(3000)
        self._presence.timeout.connect(self._guetter)
        # À petite hauteur, les widgets conservent leurs tailles lisibles ; la page défile
        # au lieu de laisser la table, le conseil et les commandes se chevaucher.
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        page_zone = QScrollArea()
        page_zone.setWidgetResizable(True)
        page_zone.setFrameShape(QScrollArea.Shape.NoFrame)
        page_zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        canvas = QWidget()
        layout = QVBoxLayout(canvas)
        layout.setContentsMargins(16, 16, 24, 16)
        layout.setSpacing(12)
        page_zone.setWidget(canvas)
        outer.addWidget(page_zone)
        title = QLabel("Outils")
        title.setProperty("role", "pageTitle")
        layout.addWidget(title)
        self.intro = _label()
        layout.addWidget(self.intro)
        self.status = _label()
        layout.addLayout(beside(self.status, self._runner))
        self._tools: list[dict] = []
        self._choisi: str | None = None       # adresse de l'outil dont la fiche est ouverte
        self._filtre, self._place_liste = "ici", 0
        self.cards: dict[str, ToolCard] = {}
        self._page = page_zone
        self._construire_liste(layout)
        self._construire_fiche(layout)
        layout.addStretch()
        self._vider_portee()
        self._dire("Choisissez un projet pour voir les outils qui lui conviennent.")

    def _dire(self, message: str) -> None:
        """Le message d'activité ou de résultat ; sans rien à dire, il ne laisse pas de vide."""
        self.status.setText(message)
        self.status.setVisible(bool(message))

    def _construire_liste(self, layout: QVBoxLayout) -> None:
        self.liste = QWidget()
        column = QVBoxLayout(self.liste)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        row, self._group, self.filters = FlowLayout(), QButtonGroup(self), {}
        for key, caption, _ in FILTRES:
            button = QPushButton(caption)
            button.setObjectName("ChoiceButton")
            button.setCheckable(True)
            button.clicked.connect(lambda _checked=False, k=key: self._filtrer(k))
            self._group.addButton(button)
            row.addWidget(button)
            self.filters[key] = button
        self.categories = QComboBox()
        self.categories.setAccessibleName("Catégorie d'outils")
        self.categories.activated.connect(lambda _index: self._ranger())
        row.addWidget(self.categories)
        column.addLayout(row)
        self.cards_box = QVBoxLayout()
        column.addLayout(self.cards_box)
        self.empty = _label()
        column.addWidget(self.empty)

        self.search_btn = QPushButton("Rechercher de nouveaux outils")
        self.search_btn.setObjectName("SoftButton")
        self.search_btn.setToolTip("Recherche publique avec des mots généraux ; aucune IA ni installation automatique.")
        self.search_btn.clicked.connect(self._rechercher_outils)
        column.addWidget(self.search_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.diagnostic = DisclosureRow("Veille des outils")
        self.seen = _label()
        self.diagnostic.body_layout.addWidget(self.seen)
        self.watch_btn = QPushButton("Relire les informations publiques")
        self.watch_btn.setToolTip("Déjà fait seul chaque semaine. Lit GitHub gratuitement, sans rien installer.")
        self.watch_btn.clicked.connect(self._veille)
        self.watch_btn.setObjectName("LinkButton")
        self.watch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.diagnostic.body_layout.addWidget(self.watch_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.raw = QPlainTextEdit()
        self.raw.setReadOnly(True)
        self.raw.setMaximumHeight(200)
        self.raw.setAccessibleName("Dernier relevé de veille")
        self.diagnostic.body_layout.addWidget(self.raw)
        column.addWidget(self.diagnostic)
        layout.addWidget(self.liste)

    def _construire_fiche(self, layout: QVBoxLayout) -> None:
        """Autoriser, installer et intégrer sont trois gestes séparés : chacun a son cadre, son état et ses boutons."""
        self.fiche = QWidget()
        column = QVBoxLayout(self.fiche)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(12)
        self.back_btn = QPushButton("← Tous les outils")
        self.back_btn.setObjectName("LinkButton")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.clicked.connect(self._fermer)
        column.addWidget(self.back_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.name, self.usage, self.advice = _label("", "sectionTitle"), _label("", ""), _label("", "cardTitle")
        for widget in (self.name, self.usage, self.advice):
            column.addWidget(widget)
        self.buttons: dict[str, QPushButton] = {}
        self.states: dict[str, QLabel] = {}
        self.blocks: dict[str, QFrame] = {}
        blocks = (
            ("autorisation", "Autorisation dans les missions", (
                ("valide", "Autoriser pour ce projet", "Le coordinateur pourra utiliser cet outil dans les missions de ce projet seulement. "
                 "N’installe ni n’intègre rien.", lambda: self._decide("valide")),
                ("rejete", "Refuser pour ce projet", "Bloque l’utilisation dans ce projet, même si une autorisation globale existe.",
                 lambda: self._decide("rejete")),
                ("candidat", "Reconsidérer pour ce projet", "Suspend la décision pour ce projet, sans autorisation automatique ni "
                 "modification des choix globaux.", lambda: self._decide("candidat")))),
            ("installation", "Installation sur ce PC", (
                ("installer", "Installer", "Installe la version officielle à part du projet, après votre confirmation.", self._installer),)),
            ("essai", "Essai sur ce projet", (
                ("evaluer", "Évaluer pour ce projet", "Lit les faits publics de l'outil et, s'il est présent, l'essaie sur une "
                 "copie du projet. Gratuit, sans IA ; votre projet n'est pas modifié.", self._evaluer),)),
            ("integration", "Intégration dans le projet", (
                ("integrer", "Intégrer au projet", "Prépare une demande que vous relisez avant l'envoi. "
                 "La modification passe ensuite par une mission.", self._integrer),)))
        for key, title, actions in blocks:
            frame = QFrame()
            frame.setObjectName("MissionCard")
            inside = QVBoxLayout(frame)
            inside.setContentsMargins(16, 12, 16, 12)
            inside.setSpacing(8)
            inside.addWidget(_label(title, "cardTitle"))
            self.states[key] = _label()
            inside.addWidget(self.states[key])
            row = FlowLayout()
            for name, caption, hint, action in actions:
                button = QPushButton(caption)
                button.setToolTip(hint)
                button.clicked.connect(lambda _checked=False, act=action: act())
                row.addWidget(button)
                self.buttons[name] = button
            if key == "autorisation":
                self.comment = QLineEdit()
                self.comment.setPlaceholderText("Commentaire facultatif, transmis au coordinateur avec votre décision")
                inside.addWidget(self.comment)
            inside.addLayout(row)
            if key == "autorisation":
                self.global_choices = DisclosureRow("Décider pour tous les projets", show_top_hairline=False)
                self.global_state = _label()
                self.global_choices.body_layout.addWidget(self.global_state)
                global_row = FlowLayout()
                self.global_buttons: dict[str, QPushButton] = {}
                for decision, caption in (("valide", "Autoriser globalement"), ("rejete", "Refuser globalement"),
                                          ("candidat", "Reconsidérer globalement")):
                    button = QPushButton(caption)
                    button.setToolTip("S'applique à tous les projets, sauf restriction locale. Confirmation explicite requise.")
                    button.clicked.connect(lambda _checked=False, d=decision: self._decide(d, global_scope=True))
                    global_row.addWidget(button)
                    self.global_buttons[decision] = button
                self.global_choices.body_layout.addLayout(global_row)
                inside.addWidget(self.global_choices)
            self.blocks[key] = frame
            column.addWidget(frame)
        self.facts = QGridLayout()
        self.facts.setHorizontalSpacing(16)
        self.facts.setVerticalSpacing(8)
        self.facts.setColumnStretch(1, 1)
        self.faits: dict[str, str] = {}
        self.about = DisclosureRow("Coût, licence et source", show_top_hairline=False)
        self.about.body_layout.addLayout(self.facts)
        column.addWidget(self.about)
        layout.addWidget(self.fiche)

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self._presence.start()
        self.refresh()

    def hideEvent(self, event) -> None:  # type: ignore[override]
        super().hideEvent(event)
        self._presence.stop()

    def _synchroniser(self) -> bool:
        """Révoque immédiatement les lignes et actions d'un autre projet ou dossier."""
        service = self._vm.coordination if self._vm else None
        project = self._vm.get_active_project() if service is not None else None
        scope = (id(service), project.project_id, project.root_path) if project else None
        name = (getattr(project, "name", None) or project.project_id) if project else None
        intro = ((f"Projet : {name}. " if name else "") +
                 ("Aperçu : essais automatiques suspendus. Ouvrez une carte pour voir les actions." if self._preview else
                  "Ouvrez une carte pour voir les actions. Les missions choisissent les outils présents, adaptés et autorisés."))
        if self.intro.text() != intro:
            self.intro.setText(intro)
        if scope == self._scope:
            return False
        self._scope = scope
        self._generation += 1
        self._vider_portee()
        self._dire("Lecture des outils…" if scope else
                            "Choisissez un projet pour voir les outils qui lui conviennent.")
        return True

    def _vider_portee(self) -> None:
        self._rendered_generation = None
        self._tools, self._choisi, self._filtre = [], None, "ici"
        self.categories.clear()
        self.comment.clear()
        self.raw.clear()
        self.seen.clear()
        self._ranger()
        self._details()

    def _guetter(self) -> None:
        """Un outil arrivé ou retiré depuis la lecture : la page se relit, sans qu'on le lui demande."""
        changed = self._synchroniser()
        if self._scope is None or self._runner.busy():
            return
        if changed:
            self.refresh()
            return
        if self._rendered_generation != self._generation:
            return
        place = self._place()
        if place is None:
            return
        if any(t["installable"] and self._vm.coordination.tool_there(place[1], t["url"]) != t["present"] for t in self._tools):
            self.refresh()

    def shutdown(self) -> bool:
        self._presence.stop()
        return self._runner.shutdown()

    def _place(self) -> tuple[str, str] | None:
        project = self._vm.get_active_project() if self._vm and self._vm.coordination else None
        return (self._vm.coordination_project_id(project.project_id), project.root_path) if project else None

    def refresh(self) -> None:
        # Même caché, le catalogue doit oublier la portée précédente dès le changement.
        self._synchroniser()
        if not self.isVisible() or self._runner.busy() or self._scope is None:
            return
        place = self._place()
        if place is not None:
            self._lancer("Lecture des outils…", self._lire(place), self._montrer, self._generation)

    def _lire(self, place, before=None):
        """Lecture hors de l'interface ; ``before`` est l'action à faire d'abord."""
        service = self._vm.coordination
        names = {p.coordination_id: p.name for p in self._vm.list_projects() if p.coordination_id}

        def work():
            note = before() if before else ""
            catalogue = service.catalogue()
            seen = max((row["date"] for row in service.watched(catalogue).values()), default=None)
            return self._completer(service.tool_choices(*place), service, catalogue, place[0], names), catalogue.derniere_collecte(), seen, note
        return work

    @staticmethod
    def _completer(tools: list[dict], service, catalogue, project: str, names: dict[str, str]) -> list[dict]:
        """Ajoute ce que le catalogue sait déjà : la catégorie, et les projets qui ont décidé ou employé l'outil."""
        from catalogue import url_canonique

        kinds = {c["url"]: c.get("besoin") for c in (service.last_search(project) or {}).get("candidats", [])}
        kinds |= {row["url_canonique"]: row["categorie"] for row in catalogue.lister()}
        linked: dict[str, list[str]] = {}
        for ident, name in names.items():
            for row in catalogue.decisions(ident, linked_only=True):
                said = DECISIONS[row["decision_projet"]].lower() if row["decision_projet"] else "lié, sans choix propre"
                linked.setdefault(row["url_canonique"], []).append(f"{name} ({said})")
        for tool in tools:
            canonique = url_canonique(tool["url"])
            tool["categorie"] = kinds.get(tool["url"]) or kinds.get(canonique)
            tool["projets"] = linked.get(canonique, [])
        return tools

    def _lancer(self, activity: str, work, done, generation: int) -> bool:
        self._synchroniser()
        if generation != self._generation or self._scope is None:
            self.refresh()
            return False

        def current() -> bool:
            self._synchroniser()
            if generation == self._generation:
                return True
            # Le worker a éventuellement terminé un travail légitime sur A :
            # conserver son résultat dans le service, sans l'afficher dans B.
            self.refresh()
            return False

        def finished(result) -> None:
            if current():
                done(result)

        def failed(message: str) -> None:
            if current():
                # Une action a pu être enregistrée avant l'échec de sa relecture.
                # Ne réactive pas des choix tirés des anciennes données.
                self._vider_portee()
                self._dire(message)

        if not self._runner.start(work, finished, failed):
            return False
        if activity:
            self._dire(activity)
        self._details()
        return True

    def _montrer(self, result: object) -> None:
        from veille import resume

        tools, report, seen, note = result
        self._rendered_generation = self._generation
        first = not self._tools
        self._tools = sorted(tools, key=lambda t: (ORDER.index(t["pertinence"]), t["nom"].lower()))
        if self._choisi and self._current() is None:       # l'outil ouvert n'existe plus : retour à la liste
            self._choisi = None
            self.comment.clear()
        kinds, chosen = sorted({categorie(t) for t in tools} - {""}), self.categories.currentText()
        self.categories.clear()
        self.categories.addItems(["Toutes les catégories", *kinds])
        self.categories.setCurrentIndex(max(0, self.categories.findText(chosen)))
        if first and not any(FILTRES[0][2](t) for t in self._tools):
            self._filtre = "tous"
        self._ranger()
        when = datetime.fromisoformat(seen).astimezone().strftime("%d/%m/%Y") if seen else None
        self._dire(note)
        self.seen.setText(f"Informations publiques lues le {when}, relues seules chaque semaine." if when else
                          "Informations publiques pas encore lues ; elles le sont seules chaque semaine.")
        self.raw.setPlainText(resume(report["resume"]) if report else "Aucune veille enregistrée.")
        self._details()
        generation = self._generation
        QTimer.singleShot(0, lambda: self._essayer_seul(generation))

    def _essayer_seul(self, generation: int | None = None) -> None:
        """L'essai automatique se rattache à la portée effectivement relue."""
        if self._preview:
            return
        self._synchroniser()
        if (generation is not None and generation != self._generation
                or not self._action_disponible()):
            return
        place = self._place()
        if place is None:
            return
        service = self._vm.coordination
        tool = service.a_essayer([t for t in self._tools if (self._scope, t["url"]) not in self._essayes])
        if tool is None:
            return
        key = self._scope, tool["url"]

        def work() -> str:
            service.evaluate_tool(*place, tool["url"])
            return f"{tool['nom']} est présent : il vient d'être essayé sur une copie du projet."
        if self._agir(f"{tool['nom']} est présent : essai sur une copie du projet…", work, place, self._generation):
            self._essayes.add(key)

    def _filtrer(self, key: str) -> None:
        if self._synchroniser():
            self.refresh()
            return
        self._filtre = key
        self._ranger()

    def _ranger(self) -> None:
        """Les cartes du filtre choisi ; rien n'est redessiné si aucune n'a changé."""
        for key, _, wanted in FILTRES:
            self.filters[key].setVisible(key == self._filtre and bool(self._tools) or any(map(wanted, self._tools)))
            self.filters[key].setChecked(key == self._filtre)
        self.categories.setVisible(self.categories.count() > 2)
        kind = self.categories.currentText() if self.categories.currentIndex() > 0 else ""
        wanted = next(test for key, _, test in FILTRES if key == self._filtre)
        cards = [ToolCard(t) for t in self._tools if wanted(t) and (not kind or categorie(t) == kind)]
        self.empty.setVisible(bool(self._tools) and not cards)
        self.empty.setText("Aucun outil dans cette sélection.")
        if [c.face() for c in cards] == [c.face() for c in self.cards.values()]:
            for card in cards:
                card.deleteLater()
            return
        focused = next((url for url, card in self.cards.items() if card.hasFocus()), None)
        vider(self.cards_box)
        self.cards = {card.url: card for card in cards}
        for card in cards:
            card.clicked.connect(lambda _checked=False, url=card.url: self.ouvrir(url))
        if cards:
            self.cards_box.addWidget(CardGrid(cards, steps=((840, 3), (480, 2), (0, 1))))
        if focused in self.cards:
            self.cards[focused].setFocus()

    def _current(self) -> dict | None:
        return next((t for t in self._tools if t["url"] == self._choisi), None)

    def ouvrir(self, url: str) -> None:
        """Ouvre la fiche d'un outil du projet affiché."""
        if self._synchroniser():
            self.refresh()
            return
        if url != self._choisi:
            self.comment.clear()
            self.global_choices.set_expanded(False)
        if self._choisi is None:
            self._place_liste = self._page.verticalScrollBar().value()
        self._choisi = url
        self._details()
        self._page.verticalScrollBar().setValue(0)
        self.back_btn.setFocus()

    def _fermer(self) -> None:
        url, self._choisi = self._choisi, None
        self.comment.clear()
        self._details()
        if url in self.cards:
            self.cards[url].setFocus()
        place = self._place_liste
        QTimer.singleShot(0, self, lambda: self._page.verticalScrollBar().setValue(place))

    def _details(self) -> None:
        tool = self._current()
        ready = self._action_disponible()
        self.watch_btn.setEnabled(self._scope is not None and not self._runner.busy())
        self.search_btn.setEnabled(self._scope is not None and not self._runner.busy())
        decision = tool["decision_utilisateur"] if tool else ""
        study = tool["evaluation"] if tool else None
        local = tool.get("decision_projet") if tool else None
        glob = tool.get("decision_globale", "candidat") if tool else None
        shown = {"evaluer": bool(tool) and not tool.get("automatique") and decision != "rejete", "installer": bool(tool and tool["installable"] and not tool["present"]
                                                         and decision != "rejete" and tool["pertinence"] != "non nécessaire"),
                 "valide": bool(tool) and glob != "rejete" and decision in ("candidat", "evalue"),
                 "rejete": bool(tool) and local != "rejete" and glob != "rejete",
                 "candidat": bool(tool) and glob != "rejete" and (local in ("valide", "rejete") or decision == "valide"),
                 "integrer": bool(study and decision != "rejete" and tool["pertinence"] in ("pertinent", "à évaluer"))}
        for key, button in self.buttons.items():
            button.setVisible(shown[key])
            button.setEnabled(ready and shown[key])
        self.global_choices.setVisible(bool(tool))
        global_visible = {"valide": glob in ("candidat", "evalue"), "rejete": glob != "rejete", "candidat": glob in ("valide", "rejete")}
        for key, button in self.global_buttons.items():
            button.setVisible(bool(tool) and global_visible[key])
            button.setEnabled(ready and bool(tool) and global_visible[key])
        self.comment.setEnabled(ready)
        self.liste.setVisible(tool is None)
        self.fiche.setVisible(tool is not None)
        self._decrire(tool)

    def _decrire(self, tool: dict | None) -> None:
        """Remplit la fiche à partir des faits lus ; ce qui n'est pas connu est dit inconnu."""
        from toolbox import trial_established

        faits = self._faits(tool) if tool else {}
        if faits != self.faits or not tool:
            self.faits = faits
            vider(self.facts)
            for row, (name, said) in enumerate(faits.items()):
                self.facts.addWidget(_label(name), row, 0, Qt.AlignmentFlag.AlignTop)
                self.facts.addWidget(text(said), row, 1)
        if tool is None:
            for widget in (self.name, self.usage, self.advice, self.global_state, *self.states.values()):
                widget.clear()
            return
        study = tool["evaluation"]
        self.name.setText(" · ".join(filter(None, (tool["nom"], categorie(tool)))))
        self.usage.setText(sans_balises(tool["usage"] or ""))
        self.usage.setVisible(bool(tool["usage"]))
        self.advice.setText(sans_balises(conseil(tool)))
        self.states["autorisation"].setText(self._autorisation(tool))
        glob = tool.get("decision_globale") or "candidat"
        self.global_state.setText(f"Choix global (tous les projets) : {DECISIONS[glob].lower()}" + self._raison(tool.get("raison_globale"))
                                  + ". Un refus global l'emporte partout ; une autorisation globale laisse chaque projet refuser.")
        here = "Présent" + (f", version {tool['version_installee']}" if tool["version_installee"] else "")
        self.states["installation"].setText(
            here + "." if tool["present"] else "Non installé. L'installer ne l'autorise pas et ne modifie pas le projet." if tool["installable"] else
            "Service en ligne : rien à installer." if tool.get("automatique") else
            "AI Coordinator ne sait ni l'installer ni vérifier sa présence.")
        said = ""
        if study:
            said, trial = study["texte"] or "", study.get("essai")
            if trial and not trial_established(trial):
                said = ("Essai non concluant ou preuve antérieure non établie : réévaluer si nécessaire. " + (trial.get("raison") or ""))
            said = f"Évaluation du {datetime.fromtimestamp(study['at']).strftime('%d/%m/%Y')}\n{sans_balises(said)}"
        self.states["essai"].setText("\n".join(filter(None, (
            "" if tool.get("automatique") else f"Efficacité : {efficacite(tool)}.", said))))
        self.states["integration"].setText(
            "Le projet l'utilise déjà." if (tool["analyse"] or "").startswith("Le projet l’utilise déjà") else
            "Pas repéré dans les fichiers du projet. " + ("Facultatif : une demande relue par vous, puis une mission, l'y ajouterait."
                                                         if not self.buttons["integrer"].isHidden() else
                                                         "Ce n'est pas nécessaire pour qu'une mission l'emploie." if pilote(tool) else ""))
        # Un cadre sans geste possible n'apparaît que s'il apprend quelque chose : l'outil est déjà dans le projet.
        self.blocks["integration"].setVisible(place(tool) != "Interne" and (
            not self.buttons["integrer"].isHidden() or self.states["integration"].text().startswith("Le projet l'utilise déjà")))

    @staticmethod
    def _raison(reason: str | None) -> str:
        """Le commentaire de l'utilisateur, sans la mention automatique qui répète la décision."""
        return f" ({sans_balises(reason)})" if reason and not reason.endswith("par l'utilisateur") else ""

    def _autorisation(self, tool: dict) -> str:
        """La décision qui s'applique ici, d'où elle vient, et ce qu'elle permet vraiment."""
        decision, scope = tool["decision_utilisateur"], tool.get("portee_decision")
        if decision == "rejete":
            said = ("Refusé pour tous les projets : ce refus l'emporte sur le choix de chaque projet" if scope == "globale" else
                    "Refusé pour ce projet")
        elif decision == "valide":
            said = "Autorisé pour tous les projets, donc ici aussi" if scope == "globale" else "Autorisé pour ce projet"
        elif tool.get("decision_globale") == "valide":
            said = "Suspendu ici : autorisé pour tous les projets, mais à redécider pour celui-ci"
        else:
            said = "Aucune décision : les missions ne l'emploient pas"
        said += self._raison(tool.get("raison")) + ". "
        if decision != "rejete":
            said += ("Autorisé et présent, le coordinateur le lance seul quand une mission modifie des fichiers concernés." if pilote(tool) else
                     "AI Coordinator ne sait pas encore le lancer pendant une mission : l'autoriser permet seulement de l'ajouter au projet.")
        return said + " Votre choix vaut pour ce projet par défaut."

    @staticmethod
    def _faits(tool: dict) -> dict[str, str]:
        seen, study = tool["veille"] or {}, tool["evaluation"] or {}
        criteria = {key: sans_balises(value["justification"] or "") for key, value in (study.get("criteres") or {}).items()}
        windows = tool.get("compatible_windows")
        day = datetime.fromisoformat(seen["date"]).astimezone().strftime("%d/%m/%Y") if seen.get("date") else ""
        published = f"version publiée : {seen['version_observee']}" if seen.get("version_observee") else ""
        neuve = version_neuve(tool)
        marks = study.get("reperes") or {}
        rows = {
            "Preuve": marks.get("preuve", ""),
            "Risque": marks.get("risque", ""),
            "Pour ce projet": f"{place(tool)}. {sans_balises(tool['analyse'] or '')}".strip(),
            "Compatibilité": "Fonctionne sous Windows" if windows else "Ne fonctionne pas sous Windows" if windows is not None else
                             criteria.pop("compatibilite", "") or "Windows : à vérifier",
            "Coût": tool["couts"] or criteria.pop("cout", "") or "Non renseigné",
            "Licence": tool["licence"] or seen.get("licence") or criteria.pop("licence", "") or "Non renseignée",
            "Projets concernés": ", ".join(tool.get("projets") or ()) or "Aucun projet n'a encore décidé pour cet outil",
            "Dernière veille": " · ".join(filter(None, (day or "pas encore lue", published))).capitalize()
                               + (f". Plus récente que celle de ce PC ({tool['version_installee']}) ; rien n'est mis à jour seul." if neuve else ""),
            "Depuis votre décision": sans_balises(" ; ".join(tool["change"])),
            **{CRITERIA[key]: criteria[key] for key in ("maintenance", "securite") if criteria.get(key)},
            "Source": tool["url"]}
        return {name: said for name, said in rows.items() if said}

    def texte_fiche(self) -> str:
        """Tout ce que la fiche ouverte affirme, d'un seul tenant."""
        return "\n".join((self.name.text(), self.usage.text(), self.advice.text(), *(w.text() for w in self.states.values()),
                          self.global_state.text(), *(f"{k} : {v}" for k, v in self.faits.items())))

    def _action_disponible(self) -> bool:
        return (self.isVisible() and self._scope is not None
                and self._rendered_generation == self._generation and not self._runner.busy())

    def _selection(self):
        if self._synchroniser():
            self.refresh()
        if not self._action_disponible():
            return None
        tool = self._current()
        place = self._place()
        return (tool, place, self._generation, self._vm.coordination) if tool and place else None

    def _agir(self, activity: str, before, place, generation: int) -> bool:
        return self._lancer(activity, self._lire(place, before), self._montrer, generation)

    def _evaluer(self) -> None:
        selected = self._selection()
        if selected is None or not self.buttons["evaluer"].isEnabled():
            return
        tool, place, generation, service = selected

        def work() -> str:
            service.evaluate_tool(*place, tool["url"])
            return f"{tool['nom']} : évaluation terminée."
        self._agir(f"Évaluation de {tool['nom']} sur une copie du projet…", work, place, generation)

    def _installer(self) -> None:
        selected = self._selection()
        if selected is None or not self.buttons["installer"].isEnabled():
            return
        tool, (project, root), generation, service = selected
        kind, what = tool["installable"]
        how = (f"Le paquet officiel « {what} » sera téléchargé depuis PyPI, dans un dossier réservé à AI Coordinator. "
               "Votre projet n'est pas modifié." if kind == "pip" else
               f"L'installateur officiel s'ouvre dans une fenêtre visible : {what}")
        if QMessageBox.question(self, f"Installer {tool['nom']}", how + "\n\nIl sera ensuite essayé, sans IA, sur une copie du projet." + "\n\nInstaller cet outil ne l'autorise pas dans vos "
                                "missions : ce choix reste séparé.\n\nInstaller ?") != QMessageBox.StandardButton.Yes:
            return
        # Une boîte modale peut traiter des signaux Qt de changement de projet.
        self._synchroniser()
        if generation != self._generation or not self._action_disponible():
            self.refresh()
            return

        def work() -> str:
            got = service.install_tool(root, tool["url"], project_id=project)
            if not got:
                return "Suivez l'installation dans sa fenêtre. Cette page se mettra à jour d'elle-même."
            service.evaluate_tool(project, root, tool["url"])
            return f"{tool['nom']} {got} est installé, répond et vient d'être essayé sur une copie du projet."
        self._agir(f"Installation puis essai de {tool['nom']}…", work, (project, root), generation)

    def _decide(self, decision: str, *, global_scope: bool = False) -> None:
        selected = self._selection()
        buttons = self.global_buttons if global_scope else self.buttons
        if selected is None or decision not in ("valide", "rejete", "candidat") or not buttons[decision].isEnabled():
            return
        tool, (project, root), generation, service = selected
        words = self.comment.text().strip()
        if global_scope:
            effect = {"valide": "Autorise cet outil dans tous les projets, présents et futurs, sauf décisions locales restrictives. Rien n'est installé ou intégré.",
                      "rejete": "Bloque cet outil dans tous les projets, même ceux qui l'avaient autorisé.",
                      "candidat": "Retire la décision globale. Les choix locaux explicites restent applicables ; aucune nouvelle autorisation n'est donnée."}[decision]
            if QMessageBox.question(self, f"Décision globale : {tool['nom']}", effect + "\n\nConfirmer pour tous les projets ?") != QMessageBox.StandardButton.Yes:
                return
            self._synchroniser()
            if generation != self._generation or not self._action_disponible():
                self.refresh()
                return
        def work() -> str:
            service.decide_tool(project, tool["url"], decision, words, root, **({"global_scope": True} if global_scope else {}))
            return ""
        if self._agir("", work, (project, root), generation):
            self.comment.clear()

    def _integrer(self) -> None:
        selected = self._selection()
        if selected is not None and self.buttons["integrer"].isEnabled():
            tool, _place, _generation, service = selected
            self.request_prepared.emit(service.integration_request(tool))

    def _rechercher_outils(self) -> None:
        self._synchroniser()
        if self._scope is None or self._runner.busy() or not self.isVisible():
            return
        place = self._place()
        if place is None:
            return
        service, generation = self._vm.coordination, self._generation
        words = "\n".join(f"• {q}" for q in service.tool_searches(place[1]).values())
        choice = QMessageBox.question(self, "Rechercher sur GitHub",
                "Seuls ces mots généraux seront envoyés gratuitement à GitHub, sans IA :"
                f"\n\n{words}\n\nLancer la recherche ?")
        # La confirmation appartient au projet et au dossier qui ont fourni les mots.
        self._synchroniser()
        if generation != self._generation or not self._action_disponible():
            self.refresh()
            return
        if choice != QMessageBox.StandardButton.Yes:
            self._dire("Recherche non lancée.")
            return

        def work():
            report = service.search_tools(*place)
            return f"{len(report['candidats'])} outil(s) trouvé(s), sans IA." + (
                f" Résultat partiel : {len(report['erreurs'])} source(s) sans réponse." if report['erreurs'] else "")
        self._agir("Recherche publique en cours…", work, place, generation)

    def _veille(self) -> None:
        self._synchroniser()
        if self._scope is None or self._runner.busy() or not self.isVisible():
            return
        place = self._place()
        if place is None:
            return
        service = self._vm.coordination

        def work() -> str:
            missing = len(service.watch_tools()["erreurs"])
            return "Informations publiques relues." + (f" {missing} source(s) sans réponse, laissée(s) inconnue(s)." if missing else "")
        self._agir("Lecture des informations publiques…", work, place, self._generation)
