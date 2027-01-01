"""Paramètres : configuration de l'application et du projet actif."""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFrame, QHBoxLayout, QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget

from .. import __version__
from ..models import ProjectHomeSummary
from ..viewmodels import CoordinatorViewModel
from ..widgets.disclosure_row import DisclosureRow
from ..widgets.facts import aide_pedagogique
from ..theme import PALETTE
from .dashboard_view import label


class SettingsView(QWidget):
    navigate_requested = Signal(str)

    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm, self._home = viewmodel, None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 24, 16)
        outer.setSpacing(16)
        outer.addWidget(label("Paramètres", "pageTitle"))
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.Shape.NoFrame)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 8, 0)
        column.setSpacing(8)
        self.buttons: dict[str, QPushButton] = {}
        column.addWidget(label("Gestion", "sectionTitle"))
        self._row(column, "projects", "Projets enregistrés", "Renommer, corriger un dossier ou retirer un projet "
                  "de la liste.", "Gérer les projets")
        folder = viewmodel.coordination.data_dir if viewmodel.coordination else None
        if folder is not None:
            self._row(column, "data", "Données de l'application", str(folder), "Ouvrir le dossier",
                      lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
        column.addWidget(label("Sécurité et automatisation", "sectionTitle"))
        self._row(column, "quality", "Vérifications automatiques", "Tests du projet, lancés aussi par les missions, "
                  "et contrôles programmés facultatifs.", "Ouvrir les vérifications")
        if folder is not None:
            self.enclosure = DisclosureRow("Protection MXC", show_top_hairline=False)
            self.enclosure.meta_label.setWordWrap(True)
            self.enclosure_state = label("", "muted")
            self.enclosure.body_layout.addWidget(self.enclosure_state)
            self.enclosure_btn = QPushButton()
            self.enclosure_btn.setObjectName("LinkButton")
            self.enclosure_btn.clicked.connect(self._choisir_enceinte)
            self.enclosure.body_layout.addWidget(self.enclosure_btn, 0, Qt.AlignmentFlag.AlignLeft)
            column.addWidget(self.enclosure)
            self._enceinte()
        column.addWidget(aide_pedagogique("À quoi sert la protection",
                                         "L’enceinte limite les accès des agents et commandes. Activer MXC demande votre accord : ses conditions sont consultables dans la rubrique.",
                                         ouverte=False))
        column.addWidget(label("Maintenance avancée", "sectionTitle"))
        if folder is not None:
            self.diagnostic = DisclosureRow("Diagnostic avancé", show_top_hairline=False)
            self.diagnostic.body_layout.addWidget(label(
                "AI Coordinator note sur ce PC ses missions, attentes, erreurs et lenteurs, sans le texte de vos demandes ni votre code. "
                "Un rapport est créé seul quand une mission s'arrête anormalement. Rien n'est envoyé.", "muted"))
            self.reports_btn = QPushButton("Ouvrir les rapports de diagnostic")
            self.reports_btn.setObjectName("LinkButton")
            self.reports_btn.setToolTip("Dossier local, à transmettre vous-même à l'IA qui développe AI Coordinator si besoin.")
            self.reports_btn.clicked.connect(lambda: self._rapports(folder))
            self.diagnostic.body_layout.addWidget(self.reports_btn, 0, Qt.AlignmentFlag.AlignLeft)
            column.addWidget(self.diagnostic)
        self.technical = DisclosureRow("Détails techniques du projet actif", show_top_hairline=False)
        column.addWidget(self.technical)
        column.addWidget(label(f"AI Coordinator {__version__}", "muted"))
        column.addStretch()
        zone.setWidget(body)
        outer.addWidget(zone, 1)

    def _enceinte(self) -> None:
        """État réel : ce qui protège cette ouverture, puis ce qui changera à la prochaine."""
        state = self._vm.coordination.enclosure_choice()
        chosen, running = state["chosen"], state["running"]
        text = ("Activée. Des informations techniques sont envoyées à Microsoft à chaque lancement d'une IA ou d'une commande." if running else
                "Désactivée. Rien n'est envoyé à Microsoft. Les tests de vos projets restent isolés par Windows.")
        if chosen != running:
            text += " Elle sera " + ("activée" if chosen else "désactivée") + " à la prochaine ouverture d'AI Coordinator."
        if state["problem"]:
            text += f" Activation impossible : {state['problem']}."
        self.enclosure_state.setText(text)
        meta = "Activée" if running else "Désactivée"
        if chosen != running:
            meta += " · " + ("activation" if chosen else "désactivation") + " à la réouverture"
        if state["problem"]:
            reason = str(state["problem"])
            meta += " · " + (reason if len(reason) <= 68 else "activation impossible (détail)")
        self.enclosure.set_title("Protection MXC", meta=meta, meta_color=PALETTE["status_alert" if state["problem"] else
                                                                                 "status_wait" if chosen != running else
                                                                                 "status_ok" if running else "text_muted"])
        self.enclosure.meta_label.setToolTip(text)
        self.enclosure_btn.setText("Désactiver" if chosen else "Lire les conditions et activer")
        self.enclosure_btn.setEnabled(chosen or not state["problem"])

    def _choisir_enceinte(self) -> None:
        service = self._vm.coordination
        state = service.enclosure_choice()
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        try:
            if state["chosen"]:
                service.choose_enclosure(False)
            elif QMessageBox.question(self, "Activer la protection MXC ?", state["notice"] + "\n\nActiver ?", yes | no, no) == yes:
                service.choose_enclosure(True)     # Entrée ne donne jamais un accord
        except OSError as exc:
            QMessageBox.warning(self, "Choix non enregistré", str(exc))
        self._enceinte()

    @staticmethod
    def _rapports(folder) -> None:
        place = folder / "telemetrie" / "rapports"
        place.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(place)))

    def _row(self, column: QVBoxLayout, key: str, title: str, detail: str, action: str, handler=None) -> None:
        card = QFrame()
        card.setObjectName("Card")
        line = QHBoxLayout(card)
        line.setContentsMargins(16, 12, 16, 12)
        line.setSpacing(16)
        text = QVBoxLayout()
        text.setSpacing(4)
        text.addWidget(label(title, "sectionTitle"))
        text.addWidget(label(detail, "muted"))
        line.addLayout(text, 1)
        button = QPushButton(action)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(handler or (lambda: self.navigate_requested.emit(key)))
        line.addWidget(button)
        column.addWidget(card)
        self.buttons[key] = button

    def update_home(self, home: ProjectHomeSummary) -> None:
        self._home = home
        self.technical.setVisible(home.snapshot is not None)
        if self.isVisible():
            self._technique()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        if hasattr(self, "enclosure"):
            self._enceinte()
        self._technique()

    def _technique(self) -> None:
        """Lu à l'affichage : branche et version sont celles du dépôt maintenant."""
        if self._home is None:
            return
        service, project = self._vm.coordination, self._home.snapshot.project if self._home.snapshot else None
        facts = service.technical_facts(project.coordination_id, project.root_path) if service and project and project.root_path else {}
        self.technical.set_entries({**self._home.technical_details, **facts})
