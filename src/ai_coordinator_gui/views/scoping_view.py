"""Vue Cadrage : une conversation avec le coordinateur, puis une confirmation unique.

L'utilisateur décrit son besoin, lit la proposition, répond ou approfondit, puis
confirme. La mission démarre alors sans autre manipulation.
"""

from __future__ import annotations

import re

from method import plural
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..theme import PALETTE
from ..viewmodels import CoordinatorViewModel
from ..widgets.collapsible_panel import CollapsibleTechPanel
from ..workers import TaskRunner

DEEPEN = ("Approfondis ta réflexion : vérifie tes hypothèses dans le code, compare d'autres "
          "solutions et signale ce que tu avais sous-estimé.")
VERDICTS = {"favorable": "Favorable", "reserve": "Avec réserves", "defavorable": "Défavorable"}
DECISIONS = (("questions", "J'ai besoin de votre décision"),
             ("missing_sources", "Informations indispensables manquantes"))
# Tout le cadrage reste consultable : chaque champ appartient à une section dépliable.
SECTIONS = (
    ("Raisonnement et points de vigilance",
     (("proposal", "Ce que je propose"), ("critique", "Points de vigilance"), ("risks", "Risques"))),
    ("Travail prévu",
     (("lots", "Étapes détaillées"), ("dependencies", "Dépendances"), ("exclusions", "Exclusions"))),
    ("Critères de réussite",
     (("acceptance", "Comment nous saurons que c'est réussi"), ("requirements", "Exigences"))),
    ("Fondations du projet", (("method", "Changements du référentiel"),)),
    ("Outils", (("tools", "Outils"),)),
    ("Hypothèses et sources", (("assumptions", "Hypothèses et existant"), ("sources", "Sources lues"))),
)


TOOL_WORDS = {"utiliser": "lancé pendant la mission", "proposer": "à valider par vous",
              "écarter": "écarté"}


def _tool(line: str) -> str:
    name, decision, reason = (part.strip() for part in line.split("|", 2))
    return f"{name}, {TOOL_WORDS[decision]}. {reason}"


def _court(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"


def _debut(text: str) -> str:
    """Première phrase, telle que l'IA l'a écrite ; la suite est dans la section dépliable."""
    return _court(re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ý«])", text.strip(), maxsplit=1)[0], 220)


def synthese(payload: dict, titles: list[str]) -> list[tuple[str, str]]:
    """L'essentiel pour décider, extrait du cadrage enregistré. Aucune IA, rien d'inventé."""
    lines = []
    if payload.get("proposal"):
        lines.append(("Approche", _debut(payload["proposal"][0])))
    if titles:
        lines.append(("Travail", f"{plural(len(titles), 'étape')} : " + " ; ".join(
            _court(t.rstrip(" ."), 90) for t in titles[:4]) + (" ; …" if len(titles) > 4 else "")))
    else:
        lines.append(("Travail", "Aucune mission proposée"))
    if payload.get("critique"):
        others = len(payload["critique"]) - 1
        lines.append(("À surveiller", _debut(payload["critique"][0]) + (
            f" ({plural(others, 'autre point')} plus bas)" if others else "")))
    if payload.get("acceptance"):
        lines.append(("Contrôle", plural(len(payload["acceptance"]), "critère") + " de réussite à vérifier"))
    if payload.get("method"):
        lines.append(("Référentiel", plural(len(payload["method"]), "changement") + " à valider avec cette proposition"))
    waiting = sum(v.split("|", 2)[1].strip() == "proposer" for v in payload.get("tools") or [])
    if waiting:
        lines.append(("Outils", plural(waiting, "outil") + " à valider par vous"))
    return lines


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
    tools_requested = Signal()
    cleanup_requested = Signal()

    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._projet = None
        self._dernier: dict | None = None
        self._nouvelle = False
        self._debut = 0
        self._runner = TaskRunner(self)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 24, 16)
        layout.setSpacing(12)

        head = QHBoxLayout()
        self.projet_label = QLabel("")
        self.projet_label.setProperty("role", "pageTitle")
        head.addWidget(self.projet_label, 1)
        self.nouvelle_btn = QPushButton("Nouvelle demande")
        self.nouvelle_btn.setObjectName("GhostButton")
        self.nouvelle_btn.clicked.connect(self._nouvelle_demande)
        head.addWidget(self.nouvelle_btn)
        layout.addLayout(head)

        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setFrameShape(QFrame.Shape.NoFrame)
        self.zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.zone, 1)

        self.activite_label = QLabel("")
        self.activite_label.setProperty("role", "muted")
        layout.addWidget(self.activite_label)
        self.erreur_label = _text("", style=f"color: {PALETTE['status_alert']};")
        layout.addWidget(self.erreur_label)

        self.confirmation = QWidget()
        confirm = QVBoxLayout(self.confirmation)
        confirm.setContentsMargins(0, 0, 0, 0)
        confirm.setSpacing(8)
        tests = QHBoxLayout()
        tests.addWidget(QLabel("Tests à lancer"))
        self.commandes_edit = QLineEdit()
        self.commandes_edit.setPlaceholderText("Aucun : le résultat sera livré sans avoir été testé")
        self.commandes_edit.setToolTip(
            "Commande exécutée avec vos droits Windows sur une copie du projet. "
            "Séparez plusieurs commandes par &&. « auto » lance les tests que la mission aura créés.")
        tests.addWidget(self.commandes_edit, 1)
        confirm.addLayout(tests)
        actions = QHBoxLayout()
        self.confirmer_btn = QPushButton("Confirmer et lancer")
        self.confirmer_btn.setObjectName("PrimaryButton")
        self.confirmer_btn.clicked.connect(self._confirmer)
        self.approfondir_btn = QPushButton("Approfondir")
        self.approfondir_btn.clicked.connect(lambda: self._envoyer(DEEPEN))
        self.avis_btn = QPushButton("Avis d'une autre IA")
        self.avis_btn.clicked.connect(self._avis)
        for button in (self.confirmer_btn, self.approfondir_btn, self.avis_btn):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            actions.addWidget(button)
        actions.addStretch()
        confirm.addLayout(actions)
        layout.addWidget(self.confirmation)

        saisie = QHBoxLayout()
        saisie.setSpacing(8)
        self.idee_edit = QPlainTextEdit()
        self.idee_edit.setObjectName("IntentInput")
        self.idee_edit.setFixedHeight(76)
        self.idee_edit.setStyleSheet(
            f"QPlainTextEdit {{ background: {PALETTE['bg_input']}; border-radius: 6px; padding: 8px;"
            f" border: 1px solid {PALETTE['border_strong']}; }}"
            f"QPlainTextEdit:focus {{ border-color: {PALETTE['border_focus']}; }}")
        saisie.addWidget(self.idee_edit, 1)
        self.envoyer_btn = QPushButton("Envoyer")
        self.envoyer_btn.setObjectName("PrimaryButton")
        self.envoyer_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.envoyer_btn.clicked.connect(self._bouton_envoyer)
        saisie.addWidget(self.envoyer_btn, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(saisie)

        self._signaler()
        self.recharger()

    # ---------------------------------------------------------- affichage

    def _signaler(self, *, activite: str = "", erreur: str = "") -> None:
        for label, text in ((self.activite_label, activite), (self.erreur_label, erreur)):
            label.setText(text)
            label.setVisible(bool(text))


    def recharger(self) -> None:
        """Relit le projet actif ; ne change rien pendant une réflexion."""
        if self._runner.busy():
            return
        projet = self._vm.get_active_project()
        change = (projet.project_id if projet else None) != (
            self._projet.project_id if self._projet else None)
        self._projet = projet
        if change:
            self._nouvelle = False
            self._signaler()
            self.idee_edit.clear()
        self._afficher()
        if projet is not None and self._dernier is None and not self.idee_edit.toPlainText():
            self.idee_edit.setPlainText(self._vm.project_store.get_intent_draft(projet.project_id))

    def _conversation(self) -> list[dict]:
        """Cadrages reliés au plus récent, du premier au dernier."""
        rows = {f["id"]: f for f in self._vm.cadrages(self._projet.project_id)}
        chain, current = [], next(reversed(rows.values()), None)
        while current is not None:
            chain.insert(0, current)
            current = rows.get(current["parent_id"])
        return chain

    def _afficher(self) -> None:
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 14, 0)
        column.setSpacing(14)
        service = self._vm.coordination
        chain = [] if self._projet is None or self._nouvelle else self._conversation()
        self._dernier = chain[-1] if chain else None
        self.projet_label.setText(self._projet.name if self._projet else "Aucun projet actif")
        if not chain:
            column.addWidget(_text(
                "Dites simplement ce que vous voulez obtenir. Le coordinateur lit votre projet, "
                "réfléchit et vous propose une solution avant toute modification."
                if self._projet else "Ajoutez d'abord un projet depuis l'écran Projet.",
                role="subtitle"))
        for index, cadrage in enumerate(chain):
            message = cadrage["idea"] if index == 0 else chain[index - 1]["reason"]
            bulle = self._bulle(message)
            column.addWidget(bulle)
            if index < len(chain) - 1:
                old = CollapsibleTechPanel("Proposition précédente")
                old.set_entries({"Objectif": cadrage["payload"]["objective"]})
                column.addWidget(old)
            else:
                self._proposition(column, cadrage, service)
        column.addStretch()
        self.zone.setWidget(body)
        if len(chain) > 1:
            # Montrer le dernier échange, pas le début de la conversation.
            QTimer.singleShot(50, bulle, lambda: self.zone.verticalScrollBar().setValue(
                bulle.y() - 8))
        self._boutons()

    def _bulle(self, text: str) -> QWidget:
        frame = QFrame()
        frame.setObjectName("IntentCard")
        inner = QVBoxLayout(frame)
        inner.setContentsMargins(16, 10, 16, 12)
        inner.addWidget(_text("Vous", role="muted"))
        inner.addWidget(_text(text))
        return frame

    def _proposition(self, column: QVBoxLayout, cadrage: dict, service) -> None:
        payload = cadrage["payload"]
        author = service.runs.author(cadrage["id"]) if service else None
        name = service.agent_label(author["agent"]) if author else "Coordinateur"
        column.addWidget(_text(name, role="muted"))
        column.addWidget(_text(payload["objective"],
                               style=f"font-size: 15px; color: {PALETTE['text_primary']};"))
        for key, title in DECISIONS:
            if payload.get(key):
                column.addWidget(_text(title, role="sectionTitle", style=f"color: {PALETTE['status_wait']};"))
                column.addWidget(_text(self._liste(key, payload[key], service)))
        lots = payload.get("lots") or []
        column.addWidget(_text("L'essentiel", role="sectionTitle"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(1, 1)
        for row, (label, value) in enumerate(
                synthese(payload, [service.lot_title(v) for v in lots] if service else lots)):
            grid.addWidget(_text(label, role="muted"), row, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(_text(value), row, 1)
        column.addLayout(grid)
        from workspace import action_of

        action = action_of(cadrage["idea"])
        if action is not None and action.id == "nettoyage":
            self._lien(column, "Ouvrir le nettoyage local", self.cleanup_requested.emit)
        for opinion in service.runs.opinions(cadrage["id"]) if service else []:
            content = opinion["content"]
            column.addWidget(_text(
                f"Avis de {service.agent_label(opinion['agent'])} : {VERDICTS[content['verdict']]}",
                role="sectionTitle"))
            column.addWidget(_text(content["summary"]))
            if content["points"]:
                self._section(column, "Points relevés", [("", "\n".join(f"• {p}" for p in content["points"]))],
                              len(content["points"]))
        details = QVBoxLayout()
        details.setSpacing(0)
        for title, keys in SECTIONS:
            found = [(label, self._liste(key, payload[key], service)) for key, label in keys if payload.get(key)]
            if not found:
                continue
            row = self._section(details, title, found if len(keys) > 1 else [("", found[0][1])],
                                sum(len(payload.get(key) or []) for key, _ in keys))
            if title == "Outils":
                self._lien(row.body_layout, "Choisir les outils", self.tools_requested.emit)
        column.addLayout(details)

    def _liste(self, key: str, values: list[str], service) -> str:
        if key == "tools":
            values = [_tool(v) for v in values]
        elif key == "method" and service is not None:
            from method import describe

            values = describe(values, service.method(self._projet.coordination_id)["items"])
        return "\n".join(f"{i}. {v}" if key in ("lots", "questions") else f"• {v}"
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
        blocked = payload is not None and bool(
            payload["questions"] or payload["missing_sources"] or not payload["lots"]
            or not payload["acceptance"])
        self.confirmation.setVisible(ready and not busy and (open_draft or pending))
        self.confirmer_btn.setEnabled(not blocked)
        self.confirmer_btn.setToolTip(
            "Répondez d'abord aux points en attente." if blocked else
            "Crée une branche dédiée ; vos fichiers actuels ne changent pas.")
        self.approfondir_btn.setVisible(open_draft)
        self.avis_btn.setVisible(open_draft)
        if self.confirmation.isVisibleTo(self) and not self.commandes_edit.isModified():
            self.commandes_edit.setText(service.commands(
                self._projet.coordination_id, self._projet.root_path))
        self.nouvelle_btn.setVisible(self._dernier is not None and not busy)
        self.idee_edit.setEnabled(ready and not busy)
        self.envoyer_btn.setEnabled(ready)
        self.envoyer_btn.setText("Annuler" if busy else "Envoyer")
        self.idee_edit.setPlaceholderText(
            "Répondez, corrigez ou reformulez…" if open_draft else "Que voulez-vous faire ?")

    # ------------------------------------------------------------ actions

    def _nouvelle_demande(self) -> None:
        self._nouvelle = True
        self._signaler()
        self.idee_edit.clear()
        self._afficher()
        self.idee_edit.setFocus()

    def soumettre(self, text: str) -> bool:
        """Envoi depuis l'écran Projet : toujours une nouvelle demande. Faux si elle n'est pas partie."""
        if self._projet is None or self._vm.coordination is None:
            return False
        if self._runner.busy():
            self._signaler(activite="Une réflexion est en cours : attendez sa fin ou annulez-la.")
            return False
        self._nouvelle_demande()
        self.idee_edit.setPlainText(text)
        self._envoyer(text)
        return self._runner.busy()

    def preparer(self, action_id: str, idea: str = "") -> None:
        """Prépare la demande d'une action. Aucune IA n'est appelée avant « Envoyer »."""
        from workspace import ACTIONS, FOUNDATIONS, action_of, request

        if self._projet is None or self._vm.coordination is None:
            return
        if self._runner.busy():
            self._signaler(activite="Une réflexion est en cours : attendez sa fin ou annulez-la.")
            return
        action = next(a for a in (*ACTIONS, FOUNDATIONS) if a.id == action_id)
        written = self.idee_edit.toPlainText().strip()
        if written and action_of(written) is None and QMessageBox.question(
                self, action.label, "Remplacer le texte que vous étiez en train d'écrire ?"
        ) != QMessageBox.StandardButton.Yes:
            return
        self._nouvelle_demande()
        self.idee_edit.setPlainText(request(action) + idea)
        if action_id in ("tests", "outils") and not self._suivi_possible():
            return
        if action_id == "tests":
            self._mesurer()
        elif action_id == "outils":
            self._rechercher()
        else:
            self._pret()
        if action_id == "fondations":  # l'utilisateur complète la phrase
            self.idee_edit.moveCursor(QTextCursor.MoveOperation.End)

    def _suivi_possible(self) -> bool:
        """Sans Git, propose un historique privé ; le dossier du projet ne change pas."""
        service, root = self._vm.coordination, self._projet.root_path
        try:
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
        self._signaler(activite=(note + " " if note else "") + "Modifiez la demande si besoin, puis envoyez-la.")

    def _mesurer(self) -> None:
        service, root = self._vm.coordination, self._projet.root_path
        project = self._vm.coordination_project_id(self._projet.project_id)
        text, ok = QInputDialog.getText(
            self, "Lancer les tests d'abord ?", "Commande lancée avec vos droits Windows sur une copie "
            "du projet, sans IA. Annulez pour continuer sans mesure.", QLineEdit.EchoMode.Normal,
            service.commands(project, root))
        if not ok or not text.strip():
            self._pret("Tests non mesurés.")
            return

        def done(measure: object) -> None:
            results = measure["results"]
            passed = sum(r["status"] == "passed" for r in results)
            self._boutons()
            self._pret(f"Tests mesurés : {passed} commande(s) réussie(s) sur {len(results)}.")

        self._lancer("Tests en cours sur une copie", lambda: service.measure_tests(project, root, text),
                     done)

    def _rechercher(self) -> None:
        service, root = self._vm.coordination, self._projet.root_path
        project = self._vm.coordination_project_id(self._projet.project_id)
        words = "\n".join(f"• {q}" for q in service.tool_searches(root).values())
        if QMessageBox.question(
                self, "Rechercher sur GitHub", "Seuls ces mots généraux seront envoyés à GitHub, "
                f"gratuitement et sans IA :\n\n{words}\n\nLancer la recherche ?"
        ) != QMessageBox.StandardButton.Yes:
            self._pret("Recherche non lancée.")
            return

        def done(report: object) -> None:
            self._boutons()
            note = f"{len(report['candidats'])} outil(s) trouvé(s)."
            if report["erreurs"]:
                note += f" Résultat partiel : {report['erreurs'][0]}."
            self._pret(note)

        self._lancer("Recherche publique en cours", lambda: service.search_tools(project, root), done)

    def _bouton_envoyer(self) -> None:
        if self._runner.busy():
            self._vm.coordination.cancel_reflection()
            self._signaler(activite="Annulation…")
            return
        self._envoyer(self.idee_edit.toPlainText().strip())

    def _envoyer(self, message: str) -> None:
        if not message:
            self._signaler(erreur="Décrivez d'abord votre demande.")
            return
        if not self._suivi_possible():
            return
        previous = self._dernier
        follow_up = previous is not None and previous["decision"] in (None, "correction")
        project_id = self._projet.project_id
        if not follow_up:
            self._vm.save_intent_draft(project_id, message)
        self._lancer("Le coordinateur lit le projet et réfléchit",
                     lambda: self._vm.poursuivre_cadrage(
                         project_id, message, previous["id"] if follow_up else None),
                     self._reflexion_terminee)

    def _reflexion_terminee(self, _framing_id: object) -> None:
        self._nouvelle = False
        self.idee_edit.clear()
        self._vm.save_intent_draft(self._projet.project_id, "")
        self.commandes_edit.setModified(False)
        self._projet = self._vm.get_active_project()
        self._afficher()

    def _avis(self) -> None:
        framing, root = self._dernier, self._projet.root_path
        self._lancer("Une autre IA examine la proposition",
                     lambda: self._vm.coordination.second_opinion(framing, root),
                     lambda _agent: self._afficher())

    def _confirmer(self) -> None:
        try:
            run_id = self._vm.coordination.confirm(
                self._dernier["id"], self._projet.coordination_id, self._projet.root_path,
                self.commandes_edit.text())
        except (ValueError, RuntimeError) as exc:
            self._signaler(erreur=str(exc))
            self._afficher()
            return
        self._signaler()
        self.commandes_edit.setModified(False)
        self._afficher()
        self.mission_started.emit(run_id)

    def _lancer(self, activity: str, fn, on_done) -> None:
        self._signaler()
        self._activity, self._debut = activity, 0

        def finished(result: object) -> None:
            self._timer.stop()
            self._signaler()
            on_done(result)

        def failed(message: str) -> None:
            self._timer.stop()
            self._signaler(erreur=message)
            # Une demande de correction peut déjà être enregistrée : relire l'état réel.
            self._afficher()

        if self._runner.start(fn, finished, failed):
            self._tick()
            self._timer.start()
            self._boutons()

    def _tick(self) -> None:
        self._signaler(
            activite=f"{self._activity}… {self._debut // 60}:{self._debut % 60:02d}")
        self._debut += 1

    def shutdown(self) -> bool:
        if self._vm.coordination is not None:
            self._vm.coordination.cancel_reflection()
        self._timer.stop()
        return self._runner.shutdown()
