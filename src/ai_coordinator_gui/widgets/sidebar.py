"""Barre latérale discrète V0.3 (200 px, libellés homogènes sur chaque écran)."""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from ..theme import PALETTE
from .icons import draw_nav_icon

NAV_ITEMS: tuple[tuple[str, str, bool], ...] = (
    ("dashboard", "Accueil", True),
    ("projects", "Projets", True),
    ("quality", "Qualité et rapports", True),
    ("scoping", "Cadrage", False),
    ("missions", "Missions", False),
    ("agents", "Agents", False),
    ("catalog", "Catalogue", False),
)


class Sidebar(QFrame):
    """Navigation latérale sobre constante et indicateur moteur discret."""

    page_selected = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Sidebar")
        self.setFixedWidth(200)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 20, 0, 16)
        root.setSpacing(2)

        brand_row = QHBoxLayout()
        brand_row.setContentsMargins(16, 0, 14, 0)
        brand_row.setSpacing(9)

        mark = QLabel("●")
        mark.setStyleSheet(f"color: {PALETTE['accent']}; font-size: 9px;")
        brand = QLabel("AI Coordinator")
        brand.setStyleSheet(
            f"font-size: 13px; font-weight: 600; color: {PALETTE['text_primary']}; letter-spacing: -0.1px;"
        )
        brand_row.addWidget(mark)
        brand_row.addWidget(brand)
        brand_row.addStretch()
        root.addLayout(brand_row)
        root.addSpacing(24)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}

        inserted_sep = False
        for key, label, is_core in NAV_ITEMS:
            if not is_core and not inserted_sep:
                root.addSpacing(12)
                sep = QFrame()
                sep.setObjectName("HairlineH")
                sep_wrap = QHBoxLayout()
                sep_wrap.setContentsMargins(16, 4, 16, 10)
                sep_wrap.addWidget(sep)
                root.addLayout(sep_wrap)

                group_other = QLabel("Coordination")
                group_other.setStyleSheet(
                    f"padding-left: 16px; padding-bottom: 4px; font-size: 11px; "
                    f"font-weight: 600; color: {PALETTE['text_muted']}; letter-spacing: 0.4px;"
                )
                root.addWidget(group_other)
                inserted_sep = True

            btn = QPushButton(f"  {label}")
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setIcon(draw_nav_icon(key, PALETTE["text_secondary"], size=15))
            btn.setIconSize(QSize(15, 15))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked=False, k=key: self.page_selected.emit(k))
            self._group.addButton(btn)
            self._buttons[key] = btn
            root.addWidget(btn)

        root.addStretch()

        self.engine_dot = QLabel("●")
        self.engine_dot.setStyleSheet(f"color: {PALETTE['text_muted']}; font-size: 8px;")
        self.engine_label = QLabel("Moteur local en attente")
        self.engine_label.setStyleSheet(f"font-size: 11px; color: {PALETTE['text_muted']};")

        footer = QHBoxLayout()
        footer.setContentsMargins(16, 8, 12, 0)
        footer.setSpacing(8)
        footer.addWidget(self.engine_dot)
        footer.addWidget(self.engine_label)
        footer.addStretch()
        root.addLayout(footer)

    def set_active_page(self, page_key: str) -> None:
        for key, btn in self._buttons.items():
            active = key == page_key
            if active:
                btn.setChecked(True)
            color = PALETTE["accent"] if active else PALETTE["text_secondary"]
            btn.setIcon(draw_nav_icon(key, color, size=15))

    def set_executor_status(self, available: bool) -> None:
        if available:
            self.engine_dot.setStyleSheet(f"color: {PALETTE['status_ok']}; font-size: 8px;")
            self.engine_label.setText("Moteur local prêt")
            self.engine_label.setStyleSheet(f"font-size: 11px; color: {PALETTE['text_secondary']};")
        else:
            self.engine_dot.setStyleSheet(f"color: {PALETTE['status_wait']}; font-size: 8px;")
            self.engine_label.setText("Moteur local en attente")
            self.engine_label.setStyleSheet(f"font-size: 11px; color: {PALETTE['text_muted']};")
