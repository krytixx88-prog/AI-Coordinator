"""Indicateur de statut sobre V0.3 : point coloré discret + libellé clair (sans pill lourde)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from ..theme import TYPE_SCALE, resolve_status_style


class StatusBadge(QWidget):
    """Indicateur compact : variante 'dot' (par défaut V0.3) ou 'tag' sobre."""

    def __init__(
        self,
        status: str = "unknown",
        *,
        custom_text: str | None = None,
        variant: str = "dot",
    ) -> None:
        super().__init__()
        self._variant = variant
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self._dot = QLabel("●")
        self._label = QLabel("")
        layout.addWidget(self._dot)
        layout.addWidget(self._label)
        self.set_status(status, custom_text=custom_text)

    def text(self) -> str:
        return self._label.text()

    def set_status(self, status: str, *, custom_text: str | None = None) -> None:
        label, fg, bg, bd = resolve_status_style(status)
        text = custom_text if custom_text is not None else label
        self._label.setText(text)
        if self._variant == "tag":
            self._dot.setVisible(False)
            self._label.setStyleSheet(
                f"color: {fg}; background-color: {bg}; border: 1px solid {bd}; "
                f"border-radius: 5px; padding: 2px 8px; font-size: 11px; font-weight: 600;"
            )
        else:
            self._dot.setVisible(True)
            self._dot.setStyleSheet(f"color: {fg}; font-size: 8px; background: transparent;")
            self._label.setStyleSheet(
                f"color: {fg}; font-size: {TYPE_SCALE['meta']}px; font-weight: 500; background: transparent;"
            )
