"""Vue Agents : disponibilité mesurée, autorisations et choix du coordinateur."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .scoping_view import sans_balises
from ..theme import PALETTE
from ..viewmodels import CoordinatorViewModel
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.facts import aide_pedagogique, jauge, quotas
from ..widgets.pulse import beside
from ..workers import TaskRunner

STATES = {"ready": ("Disponible", "status_ok"), "quota": ("Quota épuisé", "status_wait"),
          "signed_out": ("À connecter", "status_wait"), "absent": ("Non installé", "text_muted"),
          "unavailable": ("Indisponible", "status_alert"), "unknown": ("État inconnu", "status_wait"),
          "not_connected": ("Non raccordé", "text_muted")}


def _texte(value: str, role: str = "") -> QLabel:
    label = QLabel(sans_balises(value))
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    if role:
        label.setProperty("role", role)
    return label


class AgentsView(QWidget):
    NOTE = ("Seuls vos abonnements, des modèles gratuits et votre PC sont utilisés. Les API payantes restent désactivées. "
            "États et quotas se relisent seuls.")

    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._runner = TaskRunner(self)
        self._agents: list[dict] | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 24, 16)
        layout.setSpacing(14)
        head = QHBoxLayout()
        title = QLabel("Agents IA")
        title.setProperty("role", "pageTitle")
        head.addWidget(title, 1)
        layout.addLayout(head)
        self.policy_grid = QGridLayout()
        self.policy_grid.setHorizontalSpacing(12)
        self.policy_grid.setVerticalSpacing(8)
        self.coordinator_label = QLabel("Coordinateur principal")
        self.coordinator = QComboBox()
        self.coordinator.setToolTip("L'IA qui réfléchit à vos demandes et répartit le travail. "
                                    "« Automatique » choisit la meilleure disponible.")
        # Le thème fixe une largeur minimale qui l'emporte sur setMinimumWidth.
        self.coordinator.setStyleSheet("QComboBox { min-width: 280px; }")
        self.coordinator.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.coordinator.setMinimumContentsLength(24)
        self.coordinator.activated.connect(self._coordinateur)
        self.seuil_label = QLabel("Arrêt des abonnements à")
        self.seuil = QComboBox()
        for libelle, valeur in (("Aucun seuil", None), ("50 % utilisés", 0.5), ("70 % utilisés", 0.7), ("90 % utilisés", 0.9)):
            self.seuil.addItem(libelle, valeur)
        self.seuil.setToolTip("Au-delà, plus aucun appel à cet abonnement : une autre IA autorisée prend le relais, sinon le "
                              "travail attend. Une consommation non communiquée n'est jamais devinée.")
        self.seuil.activated.connect(self._seuiller)
        self._policy_layout = None
        self._arrange_policy("compact")
        layout.addLayout(self.policy_grid)
        self.message = QLabel("")
        self.message.setProperty("role", "muted")
        self.message.setWordWrap(True)
        layout.addLayout(beside(self.message, self._runner))
        layout.addWidget(aide_pedagogique("Comprendre les quotas et le relais",
                                        "Si un abonnement atteint votre seuil, une autre IA adaptée et autorisée peut prendre le relais. Sans solution autorisée, le travail attend ; aucune consommation inconnue n'est inventée.",
                                        ouverte=False))
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setFrameShape(QFrame.Shape.NoFrame)
        layout.addWidget(self.zone, 1)
        self._open: set[str] = set()
        # Tout ceci se fait seul ; ces deux gestes ne servent qu'au dépannage
        self.diagnostic = DisclosureRow("Diagnostic avancé")
        self.refresh_btn, self.forget_btn = QPushButton("Relire tout de suite"), QPushButton("Oublier les observations")
        self.refresh_btn.setToolTip("États, quotas et modèles proposés sont déjà relus seuls. Aucun appel à une IA.")
        self.refresh_btn.clicked.connect(lambda: self.recharger(refresh=True))
        self.forget_btn.setToolTip("Efface les réussites et échecs retenus : le choix des IA revient à ses règles de départ.")
        self.forget_btn.clicked.connect(self._oublier)
        for button in (self.refresh_btn, self.forget_btn):
            button.setObjectName("LinkButton")
            self.diagnostic.body_layout.addWidget(button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.diagnostic)
        # Pendant l'affichage, un quota revenu ou une connexion faite apparaît sans rien demander
        self._timer = QTimer(self)
        self._timer.setInterval(60_000)
        self._timer.timeout.connect(self.recharger)
        if viewmodel.coordination is None:
            self.message.setText("Coordination non disponible dans cet environnement.")
            self.refresh_btn.setEnabled(False)
            self.diagnostic.hide()
            self.coordinator.setEnabled(False)

    def _arrange_policy(self, mode: str) -> None:
        if mode == self._policy_layout:
            return
        self._policy_layout = mode
        controls = (self.coordinator_label, self.coordinator, self.seuil_label, self.seuil)
        for widget in controls:
            self.policy_grid.removeWidget(widget)
        for column in range(4):
            self.policy_grid.setColumnStretch(column, 0)
        if mode == "compact":
            # Very narrow pane / larger Windows font: preserve the entire
            # text and give each selector the full available width.
            for row, widget in enumerate(controls):
                self.policy_grid.addWidget(widget, row, 0)
            self.policy_grid.setColumnStretch(0, 1)
        else:
            wide = mode == "wide"
            self.policy_grid.addWidget(self.coordinator_label, 0, 0)
            self.policy_grid.addWidget(self.coordinator, 0, 1)
            self.policy_grid.addWidget(self.seuil_label, 0 if wide else 1, 2 if wide else 0)
            self.policy_grid.addWidget(self.seuil, 0 if wide else 1, 3 if wide else 1)
            self.policy_grid.setColumnStretch(1, 1)
            if wide:
                self.policy_grid.setColumnStretch(3, 1)

    def _resize_policy(self, width: int) -> None:
        controls = (self.coordinator_label, self.coordinator, self.seuil_label, self.seuil)
        hints = [max(widget.minimumWidth(), widget.minimumSizeHint().width()) for widget in controls]
        margins = self.layout().contentsMargins()
        spacing = self.policy_grid.horizontalSpacing()
        # One spacing unit of breathing room before Qt can enforce an old
        # row's minimum width. Geometry follows the actual platform/font.
        outer = margins.left() + margins.right() + 8
        wide = max(860, sum(hints) + 3 * spacing + outer)
        paired = max(hints[0], hints[2]) + max(hints[1], hints[3]) + spacing + outer
        mode = "wide" if width >= wide else "paired" if width >= paired else "compact"
        self._arrange_policy(mode)
        # Equal stretch factors alone can allocate less than a Qt style's
        # minimumSizeHint to one selector even when their sum fits. Enforce
        # independent column widths, reset obsolete constraints on reflow.
        minima = (hints if mode == "wide" else
                  [max(hints[0], hints[2]), max(hints[1], hints[3])] if mode == "paired" else [max(hints)])
        for column, minimum in enumerate([*minima, *([0] * (4 - len(minima)))]):
            if self.policy_grid.columnMinimumWidth(column) != minimum:
                self.policy_grid.setColumnMinimumWidth(column, minimum)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "_policy_layout"):
            self._resize_policy(event.size().width())

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self._resize_policy(self.width())
        self.recharger()
        self._timer.start()

    def hideEvent(self, event) -> None:  # type: ignore[override]
        self._timer.stop()
        super().hideEvent(event)

    def recharger(self, *, refresh: bool = False) -> None:
        service = self._vm.coordination
        if service is None or self._runner.busy():
            return
        if not self._agents or refresh:
            self.message.setText("Vérification des connexions…")
        self.refresh_btn.setEnabled(False)
        self._runner.start(lambda: service.agents(refresh=refresh), self._afficher, self._echec)

    def _echec(self, message: str) -> None:
        self.message.setText(message)
        self.refresh_btn.setEnabled(True)

    def _afficher(self, agents: list[dict]) -> None:
        note = self.NOTE if any(a.get('id') for a in agents) else (
            "Aucune IA pilotable n'est détectée. Vérifiez vos ressources ou relisez les connexions depuis Diagnostic avancé. "
            + self.NOTE)
        if agents == self._agents:   # rien de nouveau : ne pas perturber la lecture
            self.refresh_btn.setEnabled(True)
            self.message.setText(note)
            return
        self._agents, place = agents, self.zone.verticalScrollBar().value()
        self.refresh_btn.setEnabled(True)
        self.message.setText(note)
        self.coordinator.clear()
        self.coordinator.setEnabled(any(a.get('id') for a in agents))
        self.seuil.setCurrentIndex(max(0, self.seuil.findData(self._vm.coordination.pool.settings().get("seuil"))))
        self.coordinator.addItem("Automatique : meilleur agent avancé disponible", None)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 8, 0)
        column.setSpacing(8)
        for agent in agents:
            if agent["id"]:
                self.coordinator.addItem(
                    agent["label"] + ("" if agent["advanced"] else " · réflexion plus limitée"), agent["id"])
                if agent["coordinator"]:
                    self.coordinator.setCurrentIndex(self.coordinator.count() - 1)
            column.addWidget(self._ligne(agent))
        for state, sheets in self._vm.coordination.other_resources().items():
            column.addWidget(self._autres(state, sheets))
        column.addStretch()
        self.zone.setWidget(body)
        QTimer.singleShot(0, body, lambda: self.zone.verticalScrollBar().setValue(place))

    def _pli(self, key: str, title: str, meta: str = "") -> DisclosureRow:
        """Section repliée qui reste ouverte quand la page s'actualise."""
        row = DisclosureRow(title, meta=meta, default_expanded=key in self._open, show_top_hairline=False)
        row.toggle_btn.clicked.connect(lambda: (self._open.add if row.is_expanded() else self._open.discard)(key))
        return row

    def _autres(self, state: str, sheets: list[dict]) -> DisclosureRow:
        """IA connues mais non pilotées : ce qu'elles sont, à quel prix, et pourquoi elles n'agissent pas."""
        row = self._pli(state, f"{state} ({len(sheets)})")
        for sheet in sheets:
            row.body_layout.addWidget(_texte(f"{sheet['name']} · {sheet['provider']}"
                                             + ("  ·  présent sur ce PC" if sheet["present"] else "")))
            line = _texte(f"{sheet['mode']}. {sheet['reason']}" + (f" Utile pour : {sheet['use']}." if sheet["use"] else ""), "muted")
            line.setToolTip(f"{sheet['facts']}\nLu le {sheet['checked']} : " + ", ".join(sheet["sources"]))
            row.body_layout.addWidget(line)
        return row

    def _ligne(self, agent: dict) -> QWidget:
        row = QFrame()
        row.setObjectName("Card")
        line = QHBoxLayout(row)
        line.setContentsMargins(12, 12, 12, 12)
        line.setSpacing(16)
        box = QCheckBox()
        box.setChecked(agent["enabled"])
        box.setEnabled(agent["id"] is not None)
        box.setToolTip("Coché : le coordinateur peut confier du travail à cette IA.")
        box.setAccessibleName(f"Autoriser {agent['label']}")
        box.toggled.connect(lambda on, i=agent["id"]: self._autoriser(i, on))
        line.addWidget(box, 0, Qt.AlignmentFlag.AlignTop)
        text = QVBoxLayout()
        name = QLabel(f"{agent['label']} · {agent['provider']}" + (f"  ·  {agent['mode']}" if agent["mode"] else ""))
        name.setProperty("role", "sectionTitle")
        text.addWidget(name)
        gauges = quotas(agent["quota"])
        for gauge in gauges:
            text.addWidget(jauge(*gauge))
        for value in (agent["detail"], agent.get("proof", "")):
            if value:
                text.addWidget(_texte(value, "muted"))
        more = self._pli(agent["label"], "Afficher plus de détails")
        for value in (agent["access"], *agent["models"], *agent["facts"], agent["note"]):
            if value:
                more.body_layout.addWidget(_texte(value, "muted"))
        text.addWidget(more)
        line.addLayout(text, 1)
        side = QVBoxLayout()
        state, color = STATES[agent["state"]]
        if agent["id"] and not agent["enabled"] and agent["state"] == "ready":
            state, color = "Non activé", "text_muted"      # disponible, mais le coordinateur ne l'emploie pas
        status = QLabel(state)
        status.setStyleSheet(f"color: {PALETTE[color]}; font-weight: 600;")
        quota = QLabel(f"Quota : {agent['quota']}")
        quota.setProperty("role", "muted")
        status.setMinimumWidth(112)       # même largeur partout : les jauges restent comparables d'une fiche à l'autre
        status.setAlignment(Qt.AlignmentFlag.AlignRight)
        side.addWidget(status, 0, Qt.AlignmentFlag.AlignRight)
        if not gauges:
            side.addWidget(quota, 0, Qt.AlignmentFlag.AlignRight)
        if agent["action"]:
            action = QPushButton(agent["action"]["text"])
            action.setToolTip(agent["action"]["hint"])
            action.setCursor(Qt.CursorShape.PointingHandCursor)
            action.clicked.connect(lambda _checked=False, a=agent: self._agir(a))
            side.addWidget(action, 0, Qt.AlignmentFlag.AlignRight)
        side.addStretch()
        line.addLayout(side)
        return row

    def _autoriser(self, agent_id: str, enabled: bool) -> None:
        self._vm.coordination.pool.set_enabled(agent_id, enabled)
        self.recharger()

    def _agir(self, agent: dict) -> None:
        action, service = agent["action"], self._vm.coordination
        if action["kind"] == "verifier":
            if self._runner.busy():
                return
            self.message.setText(f"{agent['label']} répond à une question de contrôle…")

            def done(result: object) -> None:
                self._agents = None
                self.recharger()
                self.message.setText(f"{agent['label']} : {sans_balises(str(result['text']))}")
            self._runner.start(lambda: service.verify_agent(agent["id"]), done, self._echec)
            return
        if QMessageBox.question(
                self, f"{action['text']} : {agent['label']}",
                f"{action['hint']}\n\nAucun paiement n'est demandé par AI Coordinator. "
                f"La page se met à jour seule ensuite.\n\nCommande officielle : {action['command']}\nSource : {action['source']}"
        ) == QMessageBox.StandardButton.Yes:
            try:
                service.open_official(action["command"])
            except (OSError, ValueError) as exc:
                self.message.setText(f"Ouverture impossible : {exc}")

    def _oublier(self) -> None:
        if QMessageBox.question(
                self, "Oublier les observations", "Effacer les réussites et les échecs retenus de vos missions ? Le coordinateur "
                "choisira de nouveau les IA sans cette expérience. Ce geste ne peut pas être annulé."
        ) != QMessageBox.StandardButton.Yes:
            return
        self._vm.coordination.pool.forget()
        self.recharger()

    def _seuiller(self, index: int) -> None:
        self._vm.coordination.pool.set_seuil(self.seuil.itemData(index))
        self.recharger()

    def _coordinateur(self, index: int) -> None:
        self._vm.coordination.pool.set_coordinator(self.coordinator.itemData(index))
        self.recharger()

    def shutdown(self) -> bool:
        return self._runner.shutdown()
