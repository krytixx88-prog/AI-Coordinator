"""Paramètres : les seuls réglages du logiciel. Ce qui concerne le projet actif se lit dans Projet, et les tests des missions sont automatiques."""

from __future__ import annotations

from ai_coordinator_paths import resource_root
from PySide6.QtCore import QPoint, QTimer, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFrame, QLineEdit, QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget

from .. import __version__
from ..models import ProjectHomeSummary
from ..viewmodels import CoordinatorViewModel
from ..widgets.disclosure_row import DisclosureRow
from ..theme import PALETTE
from .dashboard_view import label


from ..services.maturity import _MATURITY_SOURCE, read_maturity_summary as _read_maturity_summary


def read_maturity_summary():
    return _read_maturity_summary(resource_root())


class SettingsView(QWidget):
    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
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
        folder = viewmodel.coordination.data_dir if viewmodel.coordination else None

        if folder is not None:
            protection = self._section(column, "Protection du PC")
            self.enclosure = DisclosureRow("Protection MXC", show_top_hairline=False)
            self.enclosure.meta_label.setWordWrap(True)
            self.enclosure_state = label("", "muted")
            self.enclosure.body_layout.addWidget(self.enclosure_state)
            self.enclosure.body_layout.addWidget(label(
                "Cette enceinte limite les accès des IA et des commandes. L'activer demande votre accord, conditions affichées.", "muted"))
            self.enclosure_btn = QPushButton()
            self.enclosure_btn.setObjectName("LinkButton")
            self.enclosure_btn.clicked.connect(self._choisir_enceinte)
            self.enclosure.body_layout.addWidget(self.enclosure_btn, 0, Qt.AlignmentFlag.AlignLeft)
            protection.addWidget(self.enclosure)
            self._enceinte()
            maintenance = self._section(column, "Sauvegarde et maintenance")
            self.backup = DisclosureRow("Sauvegarde automatique", meta="Chaque jour modifié", show_top_hairline=False)
            self.backup.body_layout.addWidget(label(
                "Vos projets, demandes, missions et réglages sont enregistrés sur ce PC. Chaque jour où ils changent, les demandes, "
                "les missions et le catalogue d'outils sont aussi copiés automatiquement. Si l'un d'eux devient illisible, "
                "AI Coordinator propose à l'ouverture de reprendre la dernière copie valide.", "muted"))
            maintenance.addWidget(self.backup)
            self.data_folder = DisclosureRow("Dossier de l'application", show_top_hairline=False)
            self.data_folder.body_layout.addWidget(label(
                "Fichiers internes d'AI Coordinator, à ouvrir seulement pour un dépannage : les modifier ou les supprimer peut faire "
                "perdre votre historique.", "muted"))
            self.data_path = QLineEdit(str(folder))      # un chemin long ne s'enroule pas : il se parcourt et se copie
            self.data_path.setReadOnly(True)
            self.data_path.setCursorPosition(0)
            self.data_path.setAccessibleName("Emplacement du dossier de l'application")
            self.data_folder.body_layout.addWidget(self.data_path)
            self.data_btn = QPushButton("Ouvrir le dossier")
            self.data_btn.setObjectName("LinkButton")
            self.data_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
            self.data_folder.body_layout.addWidget(self.data_btn, 0, Qt.AlignmentFlag.AlignLeft)
            maintenance.addWidget(self.data_folder)
            self.diagnostic = DisclosureRow("Rapports de diagnostic", show_top_hairline=False)
            self.diagnostic.body_layout.addWidget(label(
                "AI Coordinator note sur ce PC ses missions, attentes, erreurs et lenteurs, sans le texte de vos demandes ni votre code. "
                "Un rapport est créé seul quand une mission s'arrête anormalement. Rien n'est envoyé.", "muted"))
            self.reports_btn = QPushButton("Ouvrir les rapports de diagnostic")
            self.reports_btn.setObjectName("LinkButton")
            self.reports_btn.setToolTip("Dossier local, à transmettre vous-même à l'IA qui développe AI Coordinator si besoin.")
            self.reports_btn.clicked.connect(lambda: self._rapports(folder))
            self.diagnostic.body_layout.addWidget(self.reports_btn, 0, Qt.AlignmentFlag.AlignLeft)
            maintenance.addWidget(self.diagnostic)
            self.experience = DisclosureRow("Expérience des IA", show_top_hairline=False)
            self.experience.body_layout.addWidget(label(
                "AI Coordinator retient les réussites et les échecs de chaque IA pour mieux choisir la suivante. Les effacer ramène ce choix à "
                "ses règles de départ : utile seulement si ces résultats ne veulent plus rien dire. Vos projets, demandes, missions et "
                "rapports ne sont pas touchés.", "muted"))
            self.forget_btn = QPushButton("Effacer l'expérience des IA…")
            self.forget_btn.setObjectName("LinkButton")
            self.forget_btn.clicked.connect(self._oublier_experience)
            self.experience.body_layout.addWidget(self.forget_btn, 0, Qt.AlignmentFlag.AlignLeft)
            maintenance.addWidget(self.experience)
        # App-owned evidence: deliberately independent of the selected project
        # and of the presence of a coordination service.
        self.maturity = DisclosureRow("Maturité d'AI Coordinator", meta="Version actuelle non établie",
                                      show_top_hairline=False)
        self.maturity.meta_label.setWordWrap(True)
        self._maturity_zone = zone
        self.maturity.toggle_btn.clicked.connect(self._open_maturity)
        column.addWidget(self.maturity)
        column.addWidget(label(f"AI Coordinator {__version__}", "muted"))
        column.addStretch()
        zone.setWidget(body)
        outer.addWidget(zone, 1)

    def _open_maturity(self) -> None:
        self._refresh_maturity()
        if self.maturity.is_expanded():
            QTimer.singleShot(0, self._focus_maturity)

    def _focus_maturity(self) -> None:
        if self.maturity.is_expanded() and self.isVisible():
            zone = self._maturity_zone
            zone.verticalScrollBar().setValue(self.maturity.mapTo(zone.widget(), QPoint()).y())

    def _refresh_maturity(self) -> None:
        if not self.maturity.is_expanded():
            return
        body = self.maturity.body_layout
        self.maturity.clear_body()
        body.addWidget(label(f"Version exécutée : {__version__}. Révision du code exécuté non attestée.", "subtitle"))
        body.addWidget(label(
            "Maturité actuelle non établie : cette rubrique présente des preuves documentaires historiques, "
            "pas un contrôle de cette installation, ni un score. Les SHA cités, dont des candidats de mission, "
            "ne prouvent pas la révision exécutée. Les critères absents de cette synthèse ne sont pas évalués ici.", "muted"))
        history = read_maturity_summary()
        if history is None:
            body.addWidget(label("Synthèse datée de validation indisponible ou illisible. Aucun acquis déduit.", "subtitle"))
            return
        stamp, rows = history
        for subject, proof, limit, line in rows:
            body.addWidget(label(subject, "cardTitle"))
            body.addWidget(label(f"État actuel : non établi · relevé du {stamp} · {_MATURITY_SOURCE}:{line}", "muted"))
            # Afficher la limite avant le résultat : même une fenêtre courte ne montre pas le positif seul.
            body.addWidget(label("Limite : " + limit + "\nRelevé : " + proof, "subtitle"))

    def _enceinte(self) -> None:
        """État réel : ce qui protège cette ouverture, puis ce qui changera à la prochaine."""
        state = self._vm.coordination.enclosure_choice()
        chosen, running = state["chosen"], state["running"]
        text = ("Activée. Des informations techniques sont envoyées à Microsoft à chaque lancement d'une IA ou d'une commande." if running else
                "Désactivée. Rien n'est envoyé à Microsoft. Les tests de vos projets restent isolés par Windows.")
        if chosen != running and not (chosen and state["problem"]):
            text += " Elle sera " + ("activée" if chosen else "désactivée") + " à la prochaine ouverture d'AI Coordinator."
        if state["problem"]:
            text += f" Activation impossible : {state['problem']}."
        self.enclosure_state.setText(text)
        meta = "Activée" if running else "Désactivée"
        if chosen != running and not (chosen and state["problem"]):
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

    def _oublier_experience(self) -> None:
        """Seul geste qui efface des observations : jamais proposé ailleurs, jamais sans un oui explicite."""
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
        if QMessageBox.question(
                self, "Effacer l'expérience des IA", "Effacer les réussites et les échecs retenus de vos missions ? Le coordinateur "
                "choisira de nouveau les IA sans cette expérience. Ce geste ne peut pas être annulé.", yes | no, no) != yes:
            return
        try:
            self._vm.coordination.pool.forget()
        except OSError as exc:
            QMessageBox.warning(self, "Expérience non effacée", str(exc))

    @staticmethod
    def _rapports(folder) -> None:
        place = folder / "telemetrie" / "rapports"
        place.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(place)))

    @staticmethod
    def _section(column: QVBoxLayout, title: str) -> QVBoxLayout:
        """Un titre et son cadre ; les réglages s'y ajoutent, leurs explications restent repliées."""
        if column.count():
            column.addSpacing(8)
        column.addWidget(label(title, "sectionTitle"))
        card = QFrame()
        card.setObjectName("MissionCard")
        inside = QVBoxLayout(card)
        inside.setContentsMargins(8, 4, 16, 4)
        inside.setSpacing(0)
        column.addWidget(card)
        return inside

    def update_home(self, home: ProjectHomeSummary) -> None:
        """Appelé par la fenêtre à chaque changement de projet : Paramètres n'en dépend pas."""

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        if hasattr(self, "enclosure"):
            self._enceinte()
        if self.maturity.is_expanded():
            self._refresh_maturity()
