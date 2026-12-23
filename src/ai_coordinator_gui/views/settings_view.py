"""Paramètres : configuration de l'application et du projet actif."""

from __future__ import annotations

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFrame, QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget

from .. import __version__
from ..models import ProjectHomeSummary
from ..viewmodels import CoordinatorViewModel
from ..widgets.disclosure_row import DisclosureRow
from .dashboard_view import label


class SettingsView(QWidget):
    navigate_requested = Signal(str)

    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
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
        self._row(column, "projects", "Projets enregistrés", "Renommer, corriger un dossier ou retirer un projet "
                  "de la liste.", "Gérer les projets")
        self._row(column, "quality", "Vérifications automatiques", "Facultatif : contrôles programmés d'un dépôt "
                  "et leurs rapports. Les missions lancent leurs propres tests.", "Ouvrir les vérifications")
        folder = viewmodel.coordination.data_dir if viewmodel.coordination else None
        if folder is not None:
            self._row(column, "data", "Données de l'application", str(folder), "Ouvrir le dossier",
                      lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))))
        self.technical = DisclosureRow("Détails techniques du projet actif", show_top_hairline=False)
        column.addWidget(self.technical)
        column.addWidget(label(f"AI Coordinator {__version__}", "muted"))
        column.addStretch()
        zone.setWidget(body)
        outer.addWidget(zone, 1)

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
        self.technical.setVisible(home.snapshot is not None)
        self.technical.set_entries(home.technical_details)
