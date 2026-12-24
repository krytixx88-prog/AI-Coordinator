"""Point d'état discret : il respire seulement pendant un travail réellement en cours."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QVariantAnimation
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from ..theme import PALETTE


class Pulse(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(18, 18)
        self._color, self._level, self.active = QColor(PALETTE["accent"]), 1.0, False
        self._motion = QVariantAnimation(self)
        self._motion.setDuration(1600)
        self._motion.setLoopCount(-1)
        self._motion.setEasingCurve(QEasingCurve.Type.InOutSine)
        for at, value in ((0.0, 0.25), (0.5, 1.0), (1.0, 0.25)):
            self._motion.setKeyValueAt(at, value)
        self._motion.valueChanged.connect(self._beat)

    def show_state(self, active: bool, color: str) -> None:
        self._color, self.active = QColor(PALETTE[color]), active
        self._follow()

    def _follow(self) -> None:
        running = self._motion.state() == QVariantAnimation.State.Running
        if self.active and self.isVisible():
            if not running:
                self._motion.start()
        else:
            self._motion.stop()
            self._level = 1.0
        self.update()

    def _beat(self, value: float) -> None:
        self._level = value
        self.update()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self._follow()

    def hideEvent(self, event) -> None:  # type: ignore[override]
        super().hideEvent(event)
        self._follow()

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor(0, 0, 0, 0))
        halo = QColor(self._color)
        halo.setAlphaF(0.22 * self._level if self.active else 0.0)
        painter.setBrush(halo)
        painter.drawEllipse(1, 1, 16, 16)
        core = QColor(self._color)
        core.setAlphaF(0.45 + 0.55 * self._level)
        painter.setBrush(core)
        painter.drawEllipse(5, 5, 8, 8)
