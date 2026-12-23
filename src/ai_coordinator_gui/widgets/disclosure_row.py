"""Ligne de divulgation progressive V0.3 : filet 1 px unique, zéro encadrement de carte."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..motion import fade_in
from ..theme import PALETTE


class DisclosureRow(QWidget):
    """Section repliable minimaliste alignée sur la grille spatiale 8 px."""

    def __init__(
        self,
        title: str,
        *,
        meta: str = "",
        meta_color: str | None = None,
        default_expanded: bool = False,
        show_top_hairline: bool = True,
    ) -> None:
        super().__init__()
        self._title = title
        self._expanded = bool(default_expanded)
        self._anim = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        if show_top_hairline:
            line = QFrame()
            line.setObjectName("HairlineH")
            root.addWidget(line)

        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(12)

        self.toggle_btn = QPushButton(self._header_text())
        self.toggle_btn.setObjectName("DisclosureHeader")
        self.toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_btn.clicked.connect(self.toggle)
        head.addWidget(self.toggle_btn)

        head.addStretch()

        self.meta_label = QLabel(meta)
        self.meta_label.setProperty("role", "meta")
        self.meta_label.setStyleSheet(
            f"color: {meta_color or PALETTE['text_muted']}; font-size: 12px;"
        )
        head.addWidget(self.meta_label)

        root.addLayout(head)

        self.body_widget = QWidget()
        self.body_layout = QVBoxLayout(self.body_widget)
        self.body_layout.setContentsMargins(18, 0, 0, 14)
        self.body_layout.setSpacing(8)
        self.body_widget.setVisible(self._expanded)
        root.addWidget(self.body_widget)

    def _header_text(self) -> str:
        arrow = "▾" if self._expanded else "▸"
        return f"{arrow}  {self._title}"

    def set_title(self, title: str, *, meta: str | None = None, meta_color: str | None = None) -> None:
        self._title = title
        self.toggle_btn.setText(self._header_text())
        if meta is not None:
            self.meta_label.setText(meta)
        if meta_color is not None:
            self.meta_label.setStyleSheet(f"color: {meta_color}; font-size: 12px;")

    def is_expanded(self) -> bool:
        return self._expanded

    def set_expanded(self, expanded: bool, *, animate: bool = False) -> None:
        self._expanded = bool(expanded)
        self.toggle_btn.setText(self._header_text())
        self.body_widget.setVisible(self._expanded)
        if self._expanded and animate:
            self._anim = fade_in(self.body_widget, duration_ms=150)

    def clear_body(self) -> None:
        while self.body_layout.count():
            item = self.body_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()  # la suppression réelle attend la boucle d'événements
                widget.deleteLater()
            elif item.layout() is not None:
                sub = item.layout()
                while sub.count():
                    si = sub.takeAt(0)
                    if si.widget() is not None:
                        si.widget().hide()
                        si.widget().deleteLater()

    def set_entries(self, details: dict[str, str]) -> None:
        self.clear_body()
        for key, value in details.items():
            row = QWidget()
            rl = QHBoxLayout(row)
            rl.setContentsMargins(0, 1, 0, 1)
            rl.setSpacing(16)
            k_lbl = QLabel(key)
            k_lbl.setProperty("role", "muted")
            k_lbl.setMinimumWidth(196)
            v_lbl = QLabel(value)
            v_lbl.setProperty("role", "mono")
            v_lbl.setWordWrap(True)
            v_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            rl.addWidget(k_lbl)
            rl.addWidget(v_lbl, 1)
            self.body_layout.addWidget(row)

    def toggle(self) -> None:
        self.set_expanded(not self._expanded, animate=True)
