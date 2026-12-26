"""Navigation permanente : l'espace du projet, les moyens, la configuration."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from ..theme import PALETTE
from .icons import icon

LOGO = Path(__file__).resolve().parent.parent / "assets" / "logo.ico"
NAV_GROUPS: tuple[tuple[str, tuple[tuple[str, str], ...]], ...] = (
    ("ESPACE DE TRAVAIL", (("dashboard", "Projet"), ("structure", "Structure"), ("missions", "Missions"))),
    ("RESSOURCES", (("agents", "Agents IA"), ("catalog", "Outils"))),
    ("", (("settings", "Paramètres"),)),
)
# Écrans secondaires : l'entrée de navigation à laquelle ils appartiennent.
PARENTS = {"projects": "dashboard", "scoping": "dashboard", "quality": "settings"}


class Header(QFrame):
    """En-tête commun : la marque à gauche, la version à droite."""

    def __init__(self, version: str) -> None:
        super().__init__()
        self.setObjectName("Header")
        self.setFixedHeight(56)
        line = QHBoxLayout(self)
        line.setContentsMargins(16, 0, 24, 0)
        line.setSpacing(12)
        mark = QLabel()
        mark.setPixmap(QIcon(str(LOGO)).pixmap(QSize(24, 24)))      # la même image que la barre des tâches et le raccourci
        line.addWidget(mark)
        brand = QLabel("AI Coordinator")
        brand.setProperty("role", "brand")
        line.addWidget(brand, 1)
        number = QLabel(f"V{version}")
        number.setProperty("role", "subtitle")
        line.addWidget(number)


class Sidebar(QFrame):
    page_selected = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Sidebar")
        self.setFixedWidth(224)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(4)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}
        for index, (caption, group) in enumerate(NAV_GROUPS):
            if index:
                line = QFrame()
                line.setObjectName("HairlineH")
                root.addSpacing(12)
                root.addWidget(line)
                root.addSpacing(12)
            if caption:
                heading = QLabel(caption)
                heading.setProperty("role", "eyebrow")
                root.addWidget(heading)
                root.addSpacing(4)
            for key, label in group:
                button = QPushButton(f"  {label}")
                button.setObjectName("NavButton")
                button.setCheckable(True)
                button.setIconSize(QSize(18, 18))
                button.setFixedHeight(36)
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.clicked.connect(lambda _checked=False, k=key: self.page_selected.emit(k))
                self._group.addButton(button)
                self._buttons[key] = button
                root.addWidget(button)
        root.addStretch()

    def set_active_page(self, page_key: str) -> None:
        current = PARENTS.get(page_key, page_key)
        for key, button in self._buttons.items():
            button.setChecked(key == current)
            button.setIcon(icon("outils" if key == "catalog" else key,
                                PALETTE["nav_active" if key == current else "text_secondary"], 18))
