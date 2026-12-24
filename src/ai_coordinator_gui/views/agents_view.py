"""Vue Agents : disponibilité mesurée, autorisations et choix du coordinateur."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..theme import PALETTE
from ..viewmodels import CoordinatorViewModel
from ..workers import TaskRunner

STATES = {"ready": ("Disponible", "status_ok"), "quota": ("Quota épuisé", "status_wait"),
          "signed_out": ("À connecter", "status_wait"), "absent": ("Non installé", "text_muted"),
          "unavailable": ("Indisponible", "status_alert"), "unknown": ("État inconnu", "status_wait"),
          "not_connected": ("Non raccordé", "text_muted")}


class AgentsView(QWidget):
    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._runner = TaskRunner(self)
        self._agents: list[dict] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 24, 16)
        layout.setSpacing(14)
        head = QHBoxLayout()
        title = QLabel("Agents IA")
        title.setProperty("role", "pageTitle")
        head.addWidget(title, 1)
        self.refresh_btn = QPushButton("Mesurer à nouveau")
        self.refresh_btn.clicked.connect(lambda: self.recharger(refresh=True))
        self.forget_btn = QPushButton("Oublier les observations")
        self.forget_btn.setObjectName("LinkButton")
        self.forget_btn.setToolTip("Efface les réussites et échecs retenus : le choix des IA revient à ses règles de départ.")
        self.forget_btn.clicked.connect(self._oublier)
        head.addWidget(self.forget_btn)
        head.addWidget(self.refresh_btn)
        layout.addLayout(head)
        line = QHBoxLayout()
        line.addWidget(QLabel("Coordinateur principal"))
        self.coordinator = QComboBox()
        # Le thème fixe une largeur minimale qui l'emporte sur setMinimumWidth.
        self.coordinator.setStyleSheet("QComboBox { min-width: 360px; }")
        self.coordinator.activated.connect(self._coordinateur)
        line.addWidget(self.coordinator)
        line.addStretch()
        layout.addLayout(line)
        self.message = QLabel("")
        self.message.setProperty("role", "muted")
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setFrameShape(QFrame.Shape.NoFrame)
        layout.addWidget(self.zone, 1)
        if viewmodel.coordination is None:
            self.message.setText("Coordination non disponible dans cet environnement.")
            self.refresh_btn.setEnabled(False)
            self.forget_btn.hide()
            self.coordinator.setEnabled(False)

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self.recharger()

    def recharger(self, *, refresh: bool = False) -> None:
        service = self._vm.coordination
        if service is None or self._runner.busy():
            return
        self.message.setText("Vérification des connexions…")
        self.refresh_btn.setEnabled(False)
        self._runner.start(lambda: service.agents(refresh=refresh), self._afficher, self._echec)

    def _echec(self, message: str) -> None:
        self.message.setText(message)
        self.refresh_btn.setEnabled(True)

    def _afficher(self, agents: list[dict]) -> None:
        self._agents = agents
        self.refresh_btn.setEnabled(True)
        self.message.setText("Aucune clé API n'est transmise aux agents : seuls vos abonnements "
                             "et les modèles gratuits sont utilisés.")
        self.coordinator.clear()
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
        column.addStretch()
        self.zone.setWidget(body)

    def _ligne(self, agent: dict) -> QWidget:
        row = QFrame()
        row.setObjectName("Card")
        line = QHBoxLayout(row)
        line.setContentsMargins(12, 12, 12, 12)
        line.setSpacing(16)
        box = QCheckBox()
        box.setChecked(agent["enabled"])
        box.setEnabled(agent["id"] is not None)
        box.setToolTip("Autoriser cet agent")
        box.setAccessibleName(f"Autoriser {agent['label']}")
        box.toggled.connect(lambda on, i=agent["id"]: self._autoriser(i, on))
        line.addWidget(box, 0, Qt.AlignmentFlag.AlignTop)
        text = QVBoxLayout()
        name = QLabel(f"{agent['label']} · {agent['provider']}")
        name.setProperty("role", "sectionTitle")
        text.addWidget(name)
        for value in (agent["access"], agent["detail"], *agent.get("models", ()), agent["note"]):
            if value:
                label = QLabel(value)
                label.setTextFormat(Qt.TextFormat.PlainText)
                label.setWordWrap(True)
                label.setProperty("role", "muted")
                text.addWidget(label)
        line.addLayout(text, 1)
        side = QVBoxLayout()
        state, color = STATES[agent["state"]]
        status = QLabel(state)
        status.setStyleSheet(f"color: {PALETTE[color]}; font-weight: 600;")
        quota = QLabel(f"Quota : {agent['quota']}")
        quota.setProperty("role", "muted")
        side.addWidget(status, 0, Qt.AlignmentFlag.AlignRight)
        side.addWidget(quota, 0, Qt.AlignmentFlag.AlignRight)
        side.addStretch()
        line.addLayout(side)
        return row

    def _autoriser(self, agent_id: str, enabled: bool) -> None:
        self._vm.coordination.pool.set_enabled(agent_id, enabled)
        self.recharger()

    def _oublier(self) -> None:
        self._vm.coordination.pool.forget()
        self.recharger()

    def _coordinateur(self, index: int) -> None:
        self._vm.coordination.pool.set_coordinator(self.coordinator.itemData(index))
        self.recharger()

    def shutdown(self) -> bool:
        return self._runner.shutdown()
