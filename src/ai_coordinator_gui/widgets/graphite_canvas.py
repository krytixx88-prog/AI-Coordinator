"""Fond graphite mat avec texture minérale micro-grain non répétitive."""
from __future__ import annotations

import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from ..theme import PALETTE


class GraphiteCanvas(QWidget):
    """Surface de fond procédurale : micro-grain organique, zéro tuile ni asset externe.

    Rétablie à l'identique du commit 1bde5aa : la base suit la couleur graphite
    courante de la palette, la texture et les voiles ne changent pas.
    """

    def __init__(self, parent: QWidget | None = None, *, seed: int = 307) -> None:
        super().__init__(parent)
        self._seed = seed
        self._cache: QPixmap | None = None
        self._cache_size: tuple[int, int] = (0, 0)
        self.setAutoFillBackground(False)

    def _build_texture(self, width: int, height: int) -> QPixmap:
        w = max(1, width)
        h = max(1, height)
        pix = QPixmap(w, h)
        base = QColor(PALETTE["bg_canvas"])
        pix.fill(base)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        # Halo minéral très diffus, non centré, presque imperceptible
        grad = QRadialGradient(QPointF(w * 0.62, h * 0.18), max(w, h) * 0.72)
        grad.setColorAt(0.0, QColor(107, 155, 242, 7))
        grad.setColorAt(0.55, QColor(236, 239, 243, 3))
        grad.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.fillRect(QRectF(0, 0, w, h), grad)
        # Micro-grain non répétitif couvrant toute la fenêtre (alpha 2 %–3 %)
        rng = random.Random(self._seed ^ (w * 31 + h))
        area = w * h
        specks = min(14000, max(1800, area // 95))
        light_pen = QColor(236, 239, 243, 6)
        dark_pen = QColor(0, 0, 0, 8)
        for idx in range(specks):
            x = rng.randrange(0, w)
            y = rng.randrange(0, h)
            painter.fillRect(x, y, 1, 1, light_pen if (idx & 1) == 0 else dark_pen)
        # Voile minéral organique très large (évite tout motif de répétition)
        veil_count = 14
        for idx in range(veil_count):
            cx = rng.random() * w
            cy = rng.random() * h
            radius = max(w, h) * rng.uniform(0.16, 0.36)
            vg = QRadialGradient(QPointF(cx, cy), radius)
            if idx % 2 == 0:
                vg.setColorAt(0.0, QColor(255, 255, 255, 4))
            else:
                vg.setColorAt(0.0, QColor(0, 0, 0, 5))
            vg.setColorAt(1.0, QColor(0, 0, 0, 0))
            painter.fillRect(QRectF(cx - radius, cy - radius, radius * 2, radius * 2), vg)
        painter.end()
        return pix

    def paintEvent(self, event) -> None:  # type: ignore[override]
        size = (self.width(), self.height())
        if self._cache is None or self._cache_size != size:
            self._cache = self._build_texture(*size)
            self._cache_size = size
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self._cache)
        painter.end()
