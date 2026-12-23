"""Icônes filaires monochromes dessinées en QPainter (15 px, trait 1.3 px, netteté HiDPI)."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap


def draw_nav_icon(kind: str, color: str = "#8F98A6", size: int = 15) -> QIcon:
    """Génère une icône vectorielle homogène 15 px avec trait fin 1.3 px (ratio HiDPI 2x)."""
    scale = 2.0
    dim = int(round(size * scale))
    pixmap = QPixmap(dim, dim)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(
        QColor(color),
        1.3 * scale,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    painter.setPen(pen)

    if kind == "dashboard":
        painter.drawRoundedRect(QRectF(4.5, 4.5, 8.5, 8.5), 1.8, 1.8)
        painter.drawRoundedRect(QRectF(17.0, 4.5, 8.5, 8.5), 1.8, 1.8)
        painter.drawRoundedRect(QRectF(4.5, 17.0, 8.5, 8.5), 1.8, 1.8)
        painter.drawRoundedRect(QRectF(17.0, 17.0, 8.5, 8.5), 1.8, 1.8)
    elif kind == "projects":
        painter.drawRoundedRect(QRectF(4.0, 8.5, 22.0, 15.5), 2.5, 2.5)
        painter.drawLine(QPointF(4.0, 13.0), QPointF(26.0, 13.0))
        painter.drawLine(QPointF(8.5, 8.5), QPointF(10.5, 5.5))
        painter.drawLine(QPointF(10.5, 5.5), QPointF(15.5, 5.5))
    elif kind == "quality":
        painter.drawRoundedRect(QRectF(4.5, 4.5, 21.0, 21.0), 3.2, 3.2)
        painter.drawLine(QPointF(9.5, 15.2), QPointF(13.2, 19.0))
        painter.drawLine(QPointF(13.2, 19.0), QPointF(20.5, 10.8))
    elif kind == "scoping":
        painter.drawEllipse(QRectF(6.5, 6.5, 17.0, 17.0))
        painter.drawLine(QPointF(15.0, 3.0), QPointF(15.0, 8.2))
        painter.drawLine(QPointF(15.0, 21.8), QPointF(15.0, 27.0))
    elif kind == "missions":
        painter.drawLine(QPointF(9.0, 5.5), QPointF(23.0, 15.0))
        painter.drawLine(QPointF(23.0, 15.0), QPointF(9.0, 24.5))
        painter.drawLine(QPointF(9.0, 24.5), QPointF(9.0, 5.5))
    elif kind == "agents":
        painter.drawEllipse(QRectF(9.5, 4.5, 11.0, 11.0))
        painter.drawArc(QRectF(5.5, 17.0, 19.0, 15.0), 0 * 16, 180 * 16)
    elif kind == "catalog":
        painter.drawLine(QPointF(5.5, 7.5), QPointF(24.5, 7.5))
        painter.drawLine(QPointF(5.5, 15.0), QPointF(24.5, 15.0))
        painter.drawLine(QPointF(5.5, 22.5), QPointF(18.0, 22.5))

    painter.end()
    pixmap.setDevicePixelRatio(scale)
    return QIcon(pixmap)
