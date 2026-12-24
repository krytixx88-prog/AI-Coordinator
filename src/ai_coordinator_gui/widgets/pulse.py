"""Indicateur d'activité commun : il tourne pendant une exécution réelle, et seulement alors."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from ..theme import PALETTE
from .icons import pixmap

SIZE, FRAME_MS, TURN_MS = 18, 40, 1600   # 25 images par seconde, un tour en 1,6 s


class Pulse(QWidget):
    """Tourne si ``active`` ; sinon montre un point, ou le pictogramme donné. Masqué ou réduit, il ne coûte rien."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(SIZE, SIZE)
        self.color, self.still, self.active, self._angle = "accent", "", False, 0.0
        self._clock = QTimer(self)
        self._clock.setInterval(FRAME_MS)
        self._clock.timeout.connect(self._turn)

    def show_state(self, active: bool, color: str, still: str = "") -> None:
        if (active, color, still) != (self.active, self.color, self.still):
            self.active, self.color, self.still = active, color, still
            self._follow()
            self.update()

    def follow(self, runner) -> None:
        """Lié à une tâche de fond : visible et en mouvement tant qu'elle s'exécute vraiment."""
        self.show_state(runner.busy(), "accent")
        self.setVisible(runner.busy())
        runner.busy_changed.connect(lambda busy: (self.show_state(busy, "accent"), self.setVisible(busy)))

    def turning(self) -> bool:
        return self._clock.isActive()

    def _follow(self) -> None:
        if self.active and self.isVisible():
            if not self._clock.isActive():
                self._clock.start()
        else:
            self._clock.stop()

    def _turn(self) -> None:
        if not self.window().isMinimized():
            self._angle = (self._angle + 360 * FRAME_MS / TURN_MS) % 360
            self.update()

    def showEvent(self, event) -> None:  # type: ignore[override]
        super().showEvent(event)
        self._follow()

    def hideEvent(self, event) -> None:  # type: ignore[override]
        super().hideEvent(event)
        self._clock.stop()

    def paintEvent(self, _event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        if self.active or self.still:
            image = pixmap("activite" if self.active else self.still, PALETTE[self.color], SIZE)
            if self.active:
                painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                painter.translate(SIZE / 2, SIZE / 2)
                painter.rotate(self._angle)
                painter.translate(-SIZE / 2, -SIZE / 2)
            painter.drawPixmap(0, 0, image)
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QColor(0, 0, 0, 0))
        painter.setBrush(QColor(PALETTE[self.color]))
        painter.drawEllipse(5, 5, 8, 8)


def beside(message: QLabel, runner) -> QHBoxLayout:
    """Le message d'une tâche de fond, précédé de l'indicateur commun pendant qu'elle s'exécute."""
    line, pulse = QHBoxLayout(), Pulse()
    line.setSpacing(8)
    line.addWidget(pulse)
    line.addWidget(message, 1)
    pulse.follow(runner)
    return line
