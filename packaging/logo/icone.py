"""Fabrique logo.ico à partir de logo.svg, avec Qt seul."""
import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QRectF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

assets = Path(__file__).resolve().parents[2] / "src" / "ai_coordinator_gui" / "assets"
app = QGuiApplication(sys.argv)
logo, images = QSvgRenderer(str(assets / "logo.svg")), []
for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
    # Marge du dessin rognée aux petites tailles, pour rester lisible.
    logo.setViewBox(QRectF(8, 8, 240, 240) if size <= 48 else QRectF(0, 0, 256, 256))
    image = QImage(size, size, QImage.Format.Format_ARGB32)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    logo.render(painter)
    painter.end()
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    image.save(buffer, "PNG")
    images.append((size, bytes(data)))
offset, entries = 6 + 16 * len(images), b""
for size, data in images:
    entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
    offset += len(data)
(assets / "logo.ico").write_bytes(struct.pack("<HHH", 0, 1, len(images)) + entries + b"".join(d for _, d in images))
