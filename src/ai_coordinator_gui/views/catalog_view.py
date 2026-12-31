"""Outils : ce qui sert au projet ouvert, justifié par le coordinateur et décidé par l'utilisateur.

Quatre faits restent distincts : l'intérêt pour ce projet, l'autorisation, l'installation et la
disponibilité réelle. La veille informe ; elle n'installe ni ne met à jour aucun outil.
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QPushButton, QScrollArea, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..theme import PALETTE
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.facts import aide_pedagogique, chiffres, vider
from ..widgets.flow import FlowLayout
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
    if not tool["evaluation"]:
        return "Conseil : évaluer son bénéfice réel avant de l'ajouter au projet."
    return "Évalué : à vous de l'autoriser ou non." if tool["decision_utilisateur"] != "valide" else "Autorisé et utilisable par les missions."


class CatalogView(QWidget):
    request_prepared = Signal(str)
    pc_diagnostic_requested = Signal()

    def __init__(self, viewmodel=None) -> None:
        super().__init__()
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
        self.intro = _label("Les autorisations concernent ce projet par défaut. Les choix globaux sont distincts et confirmés.")
        self.intro.setToolTip("Une autorisation globale n'installe ni n'intègre l'outil au projet ; seules les missions concernées pourront l'utiliser.")
        layout.addWidget(self.intro)
        layout.addWidget(aide_pedagogique("Comprendre l’état d’un outil",
                                        "Un outil pertinent n’est pas nécessairement installé ou autorisé. Les essais servent à prouver son utilité sur une copie de votre projet.",
                                        ouverte=False))
        self.status = _label()
        layout.addLayout(beside(self.status, self._runner))
        self.tree = _tree(["Outil", "Pour ce projet", "Décision ici", "Sur ce PC", "Rôle"], [170, 120, 110, 110])
        self.tree.setMinimumHeight(136)               # plusieurs lignes, même dans la plus petite fenêtre
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tree.header().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.tree.currentItemChanged.connect(self._selection_change)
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
        row = FlowLayout()
        self.buttons: dict[str, QPushButton] = {}
        for key, text, hint, action in (
                ("evaluer", "Évaluer pour ce projet", "Lit les faits publics de l'outil et, s'il est présent, l'essaie sur une "
                 "copie du projet. Gratuit, sans IA ; votre projet n'est pas modifié.", self._evaluer),
                ("installer", "Installer", "Installe la version officielle à part du projet, après votre confirmation.", self._installer),
                ("valide", "Autoriser pour ce projet", "Le coordinateur pourra utiliser cet outil dans les missions de ce projet seulement. N’installe ni n’intègre rien.",
                 lambda: self._decide("valide")),
                ("rejete", "Refuser pour ce projet", "Bloque l’utilisation dans ce projet, même si une autorisation globale existe.",
                 lambda: self._decide("rejete")),
                ("candidat", "Reconsidérer ici", "Suspend la décision pour ce projet, sans autorisation automatique ni modification des choix globaux.",
                 lambda: self._decide("candidat")),
                ("integrer", "Intégrer au projet", "Prépare une demande que vous relisez avant l'envoi. "
                 "La modification passe ensuite par une mission.", self._integrer)):
            button = QPushButton(text)
            button.setToolTip(hint)
            button.clicked.connect(lambda _checked=False, act=action: act())
            row.addWidget(button)
            self.buttons[key] = button
        layout.addLayout(row)
        self.global_choices = DisclosureRow("Décisions globales · tous les projets")
        global_row = FlowLayout()
        self.global_buttons = {}
        for decision, caption in (("valide", "Autoriser globalement"), ("rejete", "Refuser globalement"),
                                  ("candidat", "Reconsidérer globalement")):
            button = QPushButton(caption)
            button.setToolTip("S'applique à tous les projets, sauf restriction locale. Confirmation explicite requise.")
            button.clicked.connect(lambda _checked=False, d=decision: self._decide(d, global_scope=True))
            global_row.addWidget(button)
            self.global_buttons[decision] = button
        self.global_choices.body_layout.addLayout(global_row)
        layout.addWidget(self.global_choices)

        self.pc_btn = QPushButton("Diagnostic PC (global)")
        self.pc_btn.setObjectName("SoftButton")
        self.pc_btn.setToolTip("Mesure ce PC en lecture seule, sans mission ni rattachement à un projet.")
        self.pc_btn.clicked.connect(self.pc_diagnostic_requested.emit)
        layout.addWidget(self.pc_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.search_btn = QPushButton("Rechercher de nouveaux outils")
        self.search_btn.setObjectName("SoftButton")
        self.search_btn.setToolTip("Recherche publique avec des mots généraux ; aucune IA ni installation automatique.")
        self.search_btn.clicked.connect(self._rechercher_outils)
        layout.addWidget(self.search_btn, 0, Qt.AlignmentFlag.AlignLeft)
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
        self.unneeded.hide()
        self.status.setText("Choisissez un projet pour voir les outils qui lui conviennent.")
        self._details()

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
                 "Les autorisations concernent ce projet par défaut. Les choix globaux sont distincts et confirmés.")
        if self.intro.text() != intro:
            self.intro.setText(intro)
        if scope == self._scope:
            return False
        self._scope = scope
        self._generation += 1
        self._vider_portee()
        self.status.setText("Lecture des outils…" if scope else
                            "Choisissez un projet pour voir les outils qui lui conviennent.")
        return True

    def _vider_portee(self) -> None:
        self._rendered_generation = None
        self.tree.blockSignals(True)
        self.tree.clear()
        self.tree.blockSignals(False)
        vider(self.figures)
        self.unneeded.hide()
        self.comment.clear()
        self.raw.clear()
        self._all = False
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
        tools = [self.tree.topLevelItem(i).data(0, DATA) for i in range(self.tree.topLevelItemCount())]
        if any(t["installable"] and self._vm.coordination.tool_there(place[1], t["url"]) != t["present"] for t in tools):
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

        def work():
            note = before() if before else ""
            catalogue = service.catalogue()
            seen = max((row["date"] for row in service.watched(catalogue).values()), default=None)
            return service.tool_choices(*place), catalogue.derniere_collecte(), seen, note
        return work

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
                self.status.setText(message)

        if not self._runner.start(work, finished, failed):
            return False
        if activity:
            self.status.setText(activity)
        self._details()
        return True

    def _montrer(self, result: object) -> None:
        from veille import resume

        tools, report, seen, note = result
        self._rendered_generation = self._generation
        kept = (self._current() or {}).get("url")
        tools.sort(key=lambda t: (ORDER.index(t["pertinence"]), t["nom"].lower()))
        self.tree.blockSignals(True)
        self.tree.clear()
        for tool in tools:
            row = QTreeWidgetItem([
                tool["nom"], place(tool),
                DECISIONS[tool["decision_utilisateur"]] + {"globale": " · global", "projet": " · ici"}.get(tool.get("portee_decision"), "") + (" · à revoir" if tool["change"] and tool["decision_utilisateur"] == "rejete" else ""),
                presence(tool), sans_balises(tool["usage"] or "")])
            row.setData(0, DATA, tool)
            row.setToolTip(1, sans_balises(tool["analyse"] or ""))
            row.setToolTip(4, sans_balises(tool["usage"] or ""))
            row.setToolTip(2, row.text(2))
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
        if kept != (self._current() or {}).get("url"):
            self.comment.clear()
        when = datetime.fromisoformat(seen).astimezone().strftime("%d/%m/%Y") if seen else None
        self.status.setText(note or (f"Informations publiques lues le {when}, relues chaque semaine."
                                     if when else "Informations publiques pas encore lues."))
        self.raw.setPlainText(resume(report["resume"]) if report else "Aucune veille enregistrée.")
        self._details()
        generation = self._generation
        QTimer.singleShot(0, lambda: self._essayer_seul(generation))

    def _essayer_seul(self, generation: int | None = None) -> None:
        """L'essai automatique se rattache à la portée effectivement relue."""
        self._synchroniser()
        if (generation is not None and generation != self._generation
                or not self._action_disponible()):
            return
        place = self._place()
        if place is None:
            return
        service = self._vm.coordination
        tools = [self.tree.topLevelItem(i).data(0, DATA) for i in range(self.tree.topLevelItemCount())]
        tool = service.a_essayer([t for t in tools if (self._scope, t["url"]) not in self._essayes])
        if tool is None:
            return
        key = self._scope, tool["url"]

        def work() -> str:
            service.evaluate_tool(*place, tool["url"])
            return f"{tool['nom']} est présent : il vient d'être essayé sur une copie du projet."
        if self._agir(f"{tool['nom']} est présent : essai sur une copie du projet…", work, place, self._generation):
            self._essayes.add(key)

    def _unneeded(self) -> None:
        count = sum(self.tree.topLevelItem(i).data(0, DATA)["pertinence"] == "non nécessaire" for i in range(self.tree.topLevelItemCount()))
        self.unneeded.setVisible(bool(count))
        self.unneeded.setText(f"{'Masquer' if self._all else 'Afficher'} les outils non nécessaires ({count})")

    def _basculer(self) -> None:
        if self._synchroniser():
            self.refresh()
            return
        self._all = not self._all
        for index in range(self.tree.topLevelItemCount()):
            row = self.tree.topLevelItem(index)
            row.setHidden(not self._all and row.data(0, DATA)["pertinence"] == "non nécessaire")
        self._unneeded()

    def _current(self) -> dict | None:
        row = self.tree.currentItem()
        return row.data(0, DATA) if row else None

    def _selection_change(self, current, previous) -> None:
        def url(item):
            return item.data(0, DATA)["url"] if item else None
        if url(current) != url(previous):
            self.comment.clear()
        self._details()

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
        self.comment.setVisible(bool(tool))
        self.comment.setEnabled(ready)
        if tool is None:
            self.details.setText("")
            self.advice.setText("")
            return
        self.advice.setText(f"{tool['nom']} · {sans_balises(conseil(tool))}")
        seen, lines = tool["veille"], [f"{place(tool)}. {sans_balises(tool['analyse'] or '')}", *([] if tool.get("automatique") else [f"Efficacité : {efficacite(tool)}."])]
        if study:
            from toolbox import trial_established
            trial = study.get("essai")
            explanation = study["texte"] or ""
            if trial and not trial_established(trial):
                explanation = ("Essai non concluant ou preuve antérieure non établie : réévaluer si nécessaire. "
                               + (trial.get("raison") or ""))
            lines += ["", f"Évaluation du {datetime.fromtimestamp(study['at']).strftime('%d/%m/%Y')}", sans_balises(explanation)]
            lines += [f"{CRITERIA.get(key, key)} : {sans_balises(value['justification'] or '')}" for key, value in study["criteres"].items()]
        if tool["change"]:
            lines += ["", "Depuis votre décision : " + sans_balises(" ; ".join(tool["change"])) + "."]
        scope = {"globale": "globale", "projet": "projet", "aucune": "aucune décision"}.get(tool.get("portee_decision"), "aucune décision")
        lines += ["", f"Décision effective ici : {DECISIONS[decision].lower()} ({scope})" + (f" ({tool['raison']})" if tool.get("raison") else ""),
                  f"Choix de ce projet : {DECISIONS[local].lower() if local else 'aucun choix spécifique'}" + (f" ({tool['raison_projet']})" if tool.get("raison_projet") else ""),
                  f"Choix global (tous les projets) : {DECISIONS[glob].lower()}" + (f" ({tool['raison_globale']})" if tool.get("raison_globale") else ""),
                  f"Sur ce PC : {'présent' if tool['present'] else 'absent'}" + (f", version {tool['version_installee']}" if tool["version_installee"] else "")
                  + (f" · version publiée : {seen['version_observee']}" if seen.get("version_observee") else ""),
                  " · ".join(f"{name} : {value}" for name, value in (
                      ("Licence", tool["licence"] or seen.get("licence")), ("Coût", tool["couts"])) if value),
                  tool["url"]]
        self.details.setText("\n".join(lines).replace("\n\n\n", "\n\n"))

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
        service = self._vm.coordination
        words = "\n".join(f"• {q}" for q in service.tool_searches(place[1]).values())
        if QMessageBox.question(self, "Rechercher sur GitHub",
                "Seuls ces mots généraux seront envoyés gratuitement à GitHub, sans IA :"
                f"\n\n{words}\n\nLancer la recherche ?") != QMessageBox.StandardButton.Yes:
            self.status.setText("Recherche non lancée.")
            return

        def work():
            report = service.search_tools(*place)
            return f"{len(report['candidats'])} outil(s) trouvé(s), sans IA." + (
                f" Résultat partiel : {len(report['erreurs'])} source(s) sans réponse." if report['erreurs'] else "")
        self._agir("Recherche publique en cours…", work, place, self._generation)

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
