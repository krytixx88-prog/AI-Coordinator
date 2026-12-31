"""Outils : ce qui sert au projet ouvert, justifié par le coordinateur et décidé par l'utilisateur.

Quatre faits restent distincts : l'intérêt pour ce projet, l'autorisation, l'installation et la
disponibilité réelle. La veille informe ; elle n'installe ni ne met à jour aucun outil.
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QPushButton, QScrollArea, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..theme import PALETTE
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.facts import aide_pedagogique, chiffres, vider
from ..widgets.pulse import beside
from ..workers import TaskRunner
from .scoping_view import sans_balises
from .workspace_dialogs import DATA, _label, _tree

DECISIONS = {"valide": "Autorisé", "rejete": "Refusé", "candidat": "À décider", "evalue": "À décider"}
CRITERIA = {"licence": "Licence", "maintenance": "Maintenance", "securite": "Sécurité", "cout": "Coût",
            "compatibilite": "Compatibilité"}
ORDER = ("prêt à servir", "pertinent", "à évaluer", "déjà exploité", "non nécessaire")


PERTINENCE = {"déjà exploité": "status_ok", "prêt à servir": "accent", "pertinent": "accent", "à évaluer": "status_wait"}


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
    essai = (tool["evaluation"] or {}).get("essai") or {}
    if essai.get("findings") is None:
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
    if not tool["evaluation"]:
        return "Conseil : évaluer son bénéfice réel avant de l'ajouter au projet."
    return "Évalué : à vous de l'autoriser ou non." if tool["decision_utilisateur"] != "valide" else "Autorisé et utilisable par les missions."


class CatalogView(QWidget):
    request_prepared = Signal(str)

    def __init__(self, viewmodel=None) -> None:
        super().__init__()
        self._vm, self._runner = viewmodel, TaskRunner(self)
        self._essayes: set = set()      # essais lancés seuls : une seule fois par outil et par ouverture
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
        intro = _label("Le coordinateur dit ce qui sert à ce projet et pourquoi ; vous décidez.")
        intro.setToolTip("Un outil autorisé et présent est lancé quand une mission modifie des fichiers qu'il sait contrôler.")
        layout.addWidget(intro)
        layout.addWidget(aide_pedagogique("Comprendre l’état d’un outil",
                                        "Un outil pertinent n’est pas nécessairement installé ou autorisé. Les essais servent à prouver son utilité sur une copie de votre projet.",
                                        ouverte=False))
        self.status = _label()
        layout.addLayout(beside(self.status, self._runner))
        self.tree = _tree(["Outil", "Pour ce projet", "Votre décision", "Sur ce PC", "Rôle"], [170, 120, 110, 110])
        self.tree.setMinimumHeight(136)               # plusieurs lignes, même dans la plus petite fenêtre
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tree.header().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.tree.currentItemChanged.connect(lambda *_: self._details())
        self.figures = QVBoxLayout()
        layout.addLayout(self.figures)
        layout.addWidget(self.tree, 3)
        self.unneeded = QPushButton()
        self.unneeded.setObjectName("LinkButton")
        self.unneeded.setCursor(Qt.CursorShape.PointingHandCursor)
        self.unneeded.setToolTip("Outils sans utilité pour ce projet aujourd'hui, et outils internes au métier du coordinateur.")
        self.unneeded.clicked.connect(self._basculer)
        self._all = False
        layout.addWidget(self.unneeded, 0, Qt.AlignmentFlag.AlignLeft)
        self.advice = _label("", "cardTitle")
        layout.addWidget(self.advice)
        self.details = _label("", "")
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.details.setAlignment(Qt.AlignmentFlag.AlignTop)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QScrollArea.Shape.NoFrame)
        zone.setWidget(self.details)
        zone.setMinimumHeight(96)
        layout.addWidget(zone, 2)

        self.comment = QLineEdit()
        self.comment.setPlaceholderText("Commentaire facultatif, transmis au coordinateur avec votre décision")
        layout.addWidget(self.comment)
        row = QHBoxLayout()
        self.buttons: dict[str, QPushButton] = {}
        for key, text, hint, action in (
                ("evaluer", "Évaluer pour ce projet", "Lit les faits publics de l'outil et, s'il est présent, l'essaie sur une "
                 "copie du projet. Gratuit, sans IA ; votre projet n'est pas modifié.", self._evaluer),
                ("installer", "Installer", "Installe la version officielle à part du projet, après votre confirmation.", self._installer),
                ("valide", "Autoriser", "Le coordinateur pourra utiliser cet outil dans vos missions. N'installe rien.",
                 lambda: self._decide("valide")),
                ("rejete", "Refuser", "L'outil ne sera ni proposé ni ajouté. Vous pourrez revenir sur ce choix.",
                 lambda: self._decide("rejete")),
                ("candidat", "Reconsidérer", "Lève votre refus : le coordinateur pourra de nouveau proposer cet outil.",
                 lambda: self._decide("candidat")),
                ("integrer", "Intégrer au projet", "Prépare une demande que vous relisez avant l'envoi. "
                 "La modification passe ensuite par une mission.", self._integrer)):
            button = QPushButton(text)
            button.setToolTip(hint)
            button.clicked.connect(lambda _checked=False, act=action: act())
            row.addWidget(button)
            self.buttons[key] = button
        row.addStretch()
        layout.addLayout(row)

        self.diagnostic = DisclosureRow("Diagnostic avancé")
        self.watch_btn = QPushButton("Relire les informations publiques")
        self.watch_btn.setObjectName("LinkButton")
        self.watch_btn.setToolTip("Déjà fait seul chaque semaine. Lit GitHub gratuitement, sans rien installer.")
        self.watch_btn.clicked.connect(self._veille)
        self.diagnostic.body_layout.addWidget(self.watch_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.raw = QPlainTextEdit()
        self.raw.setReadOnly(True)
        self.raw.setMaximumHeight(200)
        self.diagnostic.body_layout.addWidget(self.raw)
        layout.addWidget(self.diagnostic)

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self._presence.start()
        self.refresh()

    def hideEvent(self, event) -> None:  # type: ignore[override]
        super().hideEvent(event)
        self._presence.stop()

    def _guetter(self) -> None:
        """Un outil arrivé ou retiré depuis la lecture : la page se relit, sans qu'on le lui demande."""
        place = self._place()
        if place is None or self._runner.busy():
            return
        tools = [self.tree.topLevelItem(i).data(0, DATA) for i in range(self.tree.topLevelItemCount())]
        if any(t["installable"] and self._vm.coordination.tool_there(place[1], t["url"]) != t["present"] for t in tools):
            self.refresh()

    def shutdown(self) -> bool:
        return self._runner.shutdown()

    def _place(self) -> tuple[str, str] | None:
        project = self._vm.get_active_project() if self._vm and self._vm.coordination else None
        return (self._vm.coordination_project_id(project.project_id), project.root_path) if project else None

    def refresh(self) -> None:
        if not self.isVisible() or self._runner.busy():
            return
        place = self._place()
        if place is None:
            self.tree.clear()
            self._details()
            self.status.setText("Choisissez un projet pour voir les outils qui lui conviennent.")
            return
        self._lancer("" if self.tree.topLevelItemCount() else "Lecture des outils…", self._lire(place), self._montrer)

    def _lire(self, place, before=None):
        """Lecture hors de l'interface ; ``before`` est l'action à faire d'abord."""
        service = self._vm.coordination

        def work():
            note = before() if before else ""
            catalogue = service.catalogue()
            seen = max((row["date"] for row in service.watched(catalogue).values()), default=None)
            return service.tool_choices(*place), catalogue.derniere_collecte(), seen, note
        return work

    def _lancer(self, activity: str, work, done) -> None:
        def failed(message: str) -> None:
            self.status.setText(message)
            self._details()

        if self._runner.start(work, done, failed):
            if activity:
                self.status.setText(activity)
            for button in (*self.buttons.values(), self.watch_btn):
                button.setEnabled(False)

    def _montrer(self, result: object) -> None:
        from veille import resume

        tools, report, seen, note = result
        kept = (self._current() or {}).get("url")
        tools.sort(key=lambda t: (ORDER.index(t["pertinence"]), t["nom"].lower()))
        self.tree.blockSignals(True)
        self.tree.clear()
        for tool in tools:
            row = QTreeWidgetItem([
                tool["nom"], place(tool),
                DECISIONS[tool["decision_utilisateur"]] + (" · à revoir" if tool["change"] and tool["decision_utilisateur"] == "rejete" else ""),
                presence(tool), sans_balises(tool["usage"] or "")])
            row.setData(0, DATA, tool)
            row.setToolTip(1, sans_balises(tool["analyse"] or ""))
            row.setToolTip(4, sans_balises(tool["usage"] or ""))
            for column, tone in ((1, PERTINENCE.get(tool["pertinence"])), (3, "status_ok" if tool["present"] else "text_muted")):
                row.setForeground(column, QColor(PALETTE[tone or "text_muted"]))
            self.tree.addTopLevelItem(row)
            row.setHidden(not self._all and tool["pertinence"] == "non nécessaire")
            if tool["url"] == kept:
                self.tree.setCurrentItem(row)
        count = {state: sum(t["pertinence"] == state for t in tools) for state in ORDER}
        vider(self.figures)
        self.figures.addWidget(chiffres([(str(count.get("déjà exploité", 0)), "Déjà exploités", "status_ok"),
                                         (str(count.get("prêt à servir", 0)), "Prêts à servir", "accent"),
                                         (str(count.get("pertinent", 0)), "Pertinents", "accent"),
                                         (str(count.get("à évaluer", 0)), "À évaluer", "status_wait")]))
        self._unneeded()
        if self.tree.currentItem() is None and tools:
            self.tree.setCurrentItem(self.tree.topLevelItem(0))
        self.tree.blockSignals(False)
        when = datetime.fromisoformat(seen).astimezone().strftime("%d/%m/%Y") if seen else None
        self.status.setText(note or (f"Informations publiques lues le {when}, relues chaque semaine."
                                     if when else "Informations publiques pas encore lues."))
        self.raw.setPlainText(resume(report["resume"]) if report else "Aucune veille enregistrée.")
        self._details()
        QTimer.singleShot(0, self._essayer_seul)

    def _essayer_seul(self) -> None:
        """L'essai d'un outil présent et jamais essayé part de lui-même : gratuit, sans IA, sur une copie."""
        place = self._place()
        if place is None or not self.isVisible() or self._runner.busy():
            return
        tools = [self.tree.topLevelItem(i).data(0, DATA) for i in range(self.tree.topLevelItemCount())]
        tool = self._vm.coordination.a_essayer([t for t in tools if (place[0], t["url"]) not in self._essayes])
        if tool is None:
            return
        self._essayes.add((place[0], tool["url"]))

        def work() -> str:
            self._vm.coordination.evaluate_tool(*place, tool["url"])
            return f"{tool['nom']} est présent : il vient d'être essayé sur une copie du projet."
        self._agir(f"{tool['nom']} est présent : essai sur une copie du projet…", work)

    def _unneeded(self) -> None:
        count = sum(self.tree.topLevelItem(i).data(0, DATA)["pertinence"] == "non nécessaire" for i in range(self.tree.topLevelItemCount()))
        self.unneeded.setVisible(bool(count))
        self.unneeded.setText(f"{'Masquer' if self._all else 'Afficher'} les outils non nécessaires ({count})")

    def _basculer(self) -> None:
        self._all = not self._all
        for index in range(self.tree.topLevelItemCount()):
            row = self.tree.topLevelItem(index)
            row.setHidden(not self._all and row.data(0, DATA)["pertinence"] == "non nécessaire")
        self._unneeded()

    def _current(self) -> dict | None:
        row = self.tree.currentItem()
        return row.data(0, DATA) if row else None

    def _details(self) -> None:
        tool = self._current()
        self.watch_btn.setEnabled(True)
        decision = tool["decision_utilisateur"] if tool else ""
        study = tool["evaluation"] if tool else None
        shown = {"evaluer": bool(tool) and not tool.get("automatique"), "installer": bool(tool and tool["installable"] and not tool["present"]
                                                         and decision != "rejete" and tool["pertinence"] != "non nécessaire"),
                 "valide": decision in ("candidat", "evalue"), "rejete": bool(tool) and decision != "rejete",
                 "candidat": decision == "rejete",
                 "integrer": bool(study and decision != "rejete" and tool["pertinence"] in ("pertinent", "à évaluer"))}
        for key, button in self.buttons.items():
            button.setVisible(shown[key])
            button.setEnabled(True)
        self.comment.setVisible(bool(tool))
        if tool is None:
            self.details.setText("")
            self.advice.setText("")
            return
        self.advice.setText(f"{tool['nom']} · {sans_balises(conseil(tool))}")
        seen, lines = tool["veille"], [f"{place(tool)}. {sans_balises(tool['analyse'] or '')}", *([] if tool.get("automatique") else [f"Efficacité : {efficacite(tool)}."])]
        if study:
            lines += ["", f"Évaluation du {datetime.fromtimestamp(study['at']).strftime('%d/%m/%Y')}", sans_balises(study["texte"] or "")]
            lines += [f"{CRITERIA.get(key, key)} : {sans_balises(value['justification'] or '')}" for key, value in study["criteres"].items()]
        if tool["change"]:
            lines += ["", "Depuis votre décision : " + sans_balises(" ; ".join(tool["change"])) + "."]
        lines += ["", f"Votre décision : {DECISIONS[decision].lower()}" + (f" ({tool['raison']})" if decision in ("valide", "rejete") and tool["raison"] else ""),
                  f"Sur ce PC : {'présent' if tool['present'] else 'absent'}" + (f", version {tool['version_installee']}" if tool["version_installee"] else "")
                  + (f" · version publiée : {seen['version_observee']}" if seen.get("version_observee") else ""),
                  " · ".join(f"{name} : {value}" for name, value in (
                      ("Licence", tool["licence"] or seen.get("licence")), ("Coût", tool["couts"])) if value),
                  tool["url"]]
        self.details.setText("\n".join(lines).replace("\n\n\n", "\n\n"))

    def _agir(self, activity: str, before) -> None:
        place = self._place()
        if place is not None:
            self._lancer(activity, self._lire(place, before), self._montrer)

    def _evaluer(self) -> None:
        tool, place = self._current(), self._place()

        def work() -> str:
            self._vm.coordination.evaluate_tool(*place, tool["url"])
            return f"{tool['nom']} : évaluation terminée."
        self._agir(f"Évaluation de {tool['nom']} sur une copie du projet…", work)

    def _installer(self) -> None:
        tool, (project, root) = self._current(), self._place()
        kind, what = tool["installable"]
        how = (f"Le paquet officiel « {what} » sera téléchargé depuis PyPI, dans un dossier réservé à AI Coordinator. "
               "Votre projet n'est pas modifié." if kind == "pip" else
               f"L'installateur officiel s'ouvre dans une fenêtre visible : {what}")
        if QMessageBox.question(self, f"Installer {tool['nom']}", how + "\n\nIl sera ensuite essayé, sans IA, sur une copie du projet." + "\n\nInstaller cet outil ne l'autorise pas dans vos "
                                "missions : ce choix reste séparé.\n\nInstaller ?") != QMessageBox.StandardButton.Yes:
            return

        def work() -> str:
            got = self._vm.coordination.install_tool(root, tool["url"])
            if not got:
                return "Suivez l'installation dans sa fenêtre. Cette page se mettra à jour d'elle-même."
            self._vm.coordination.evaluate_tool(project, root, tool["url"])
            return f"{tool['nom']} {got} est installé, répond et vient d'être essayé sur une copie du projet."
        self._agir(f"Installation puis essai de {tool['nom']}…", work)

    def _decide(self, decision: str) -> None:
        tool, (project, root), words = self._current(), self._place(), self.comment.text().strip()
        self.comment.clear()

        def work() -> str:
            self._vm.coordination.decide_tool(project, tool["url"], decision, words, root)
            return ""
        self._agir("", work)

    def _integrer(self) -> None:
        self.request_prepared.emit(self._vm.coordination.integration_request(self._current()))

    def _veille(self) -> None:
        def work() -> str:
            missing = len(self._vm.coordination.watch_tools()["erreurs"])
            return "Informations publiques relues." + (f" {missing} source(s) sans réponse, laissée(s) inconnue(s)." if missing else "")
        self._agir("Lecture des informations publiques…", work)
