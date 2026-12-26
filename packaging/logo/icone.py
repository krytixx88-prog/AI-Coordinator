"""Fabrique toutes les déclinaisons du logo à partir de original.webp, avec Qt seul : aucune image n'est retouchée à la main.

- logo complet, avec le nom : images de l'installateur et grands formats, jamais une icône, que Windows réduit jusqu'à rendre le nom illisible ;
- symbole de l'original, sans texte : à partir de 64 pixels ;
- symbole redessiné plus épais (symbole.svg) : jusqu'à 48 pixels, sans rouage jusqu'à 24, où il ne serait qu'une tache.
"""
import re
import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtSvg import QSvgRenderer

here = Path(__file__).resolve().parent
assets = here.parents[1] / "src" / "ai_coordinator_gui" / "assets"
app = QGuiApplication(sys.argv)
original = QImage(str(here / "original.webp")).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
assert not original.isNull(), "original.webp illisible"
TILE = QRectF(108.5, 106, 1031, 1017)          # la tuile, dans l'original
VIEW = QRectF(175, 36, 910, 910)               # le symbole seul, centré


def blank(width, height=None):
    image = QImage(width, height or width, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    return image


def painter(image):
    p = QPainter(image)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    return p


def down(image, size):
    """Réduit par moitiés : une seule grande réduction perdrait des détails fins."""
    while image.width() >= 2 * size:
        image = image.scaled(image.width() // 2, image.height() // 2, Qt.AspectRatioMode.IgnoreAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
    return image.scaled(size, size, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)


def full():
    """La tuile de l'original, détourée."""
    image, side = blank(1024), QPainterPath()
    side.addRoundedRect(QRectF(1.5, 1.5, 1021, 1021), 250, 250)
    p = painter(image)
    p.setClipPath(side)
    p.drawImage(QRectF(0, 0, 1024, 1024), original, TILE)
    p.end()
    return image


def symbol():
    """Le symbole de l'original sur une tuile de même fond, sans le nom."""
    part = blank(1024)
    p = painter(part)
    p.drawImage(QRectF(0, 0, 1024, 1024), original, VIEW)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    fade, y = QLinearGradient(0, 0, 0, 1024), lambda v: (v - VIEW.y()) / VIEW.height()
    for place, alpha in ((y(150), 0), (y(215), 255), (y(764), 255), (y(800), 0)):
        fade.setColorAt(place, QColor(0, 0, 0, alpha))
    p.fillRect(QRectF(0, 0, 1024, 1024), fade)
    p.end()
    image, side = blank(1024), QPainterPath()
    side.addRoundedRect(QRectF(10, 10, 1004, 1004), 232, 232)
    ground = QLinearGradient(0, 0, 0, 1024)
    for place, colour in ((0, "#132336"), (.45, "#0A1420"), (1, "#050B13")):
        ground.setColorAt(place, QColor(colour))
    p = painter(image)
    p.fillPath(side, ground)
    p.setClipPath(side)
    p.drawImage(0, 0, part)
    p.setClipping(False)
    p.setPen(QPen(QColor("#77838F"), 14))
    p.drawPath(side)
    p.end()
    return image


def drawn(size):
    text = (here / "symbole.svg").read_text(encoding="utf-8")
    if size <= 24:
        text = re.sub(r"<!--rouage-->.*<!--fin-->", "", text)
    image, svg = blank(size), QSvgRenderer(QByteArray(text.encode()))
    p = painter(image)
    svg.render(p, QRectF(0, 0, size, size))
    p.end()
    return image


def png(image):
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QBuffer.OpenModeFlag.WriteOnly)
    image.convertToFormat(QImage.Format.Format_ARGB32).save(buffer, "PNG")
    return bytes(data)


def banner(width, height, share, picture):
    """Images de l'installateur : fond du logo, sans transparence, au format qu'Inno Setup accepte partout."""
    image, ground = QImage(width, height, QImage.Format.Format_RGB32), QLinearGradient(0, 0, 0, height)
    ground.setColorAt(0, QColor("#0D1A2A"))
    ground.setColorAt(1, QColor("#050B13"))
    p, side = painter(image), round(width * share)
    p.fillRect(image.rect(), ground)
    p.drawImage((width - side) // 2, (height - side) // 2, down(picture, side))
    p.end()
    return image


whole, alone = full(), symbol()
images = [(size, png(drawn(size) if size <= 48 else down(alone, size)))
          for size in (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)]
offset, entries = 6 + 16 * len(images), b""
for size, data in images:
    entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
    offset += len(data)
(assets / "logo.ico").write_bytes(struct.pack("<HHH", 0, 1, len(images)) + entries + b"".join(d for _, d in images))
declinaisons = here / "declinaisons"
declinaisons.mkdir(exist_ok=True)
for size, data in images:
    (declinaisons / f"symbole-{size}.png").write_bytes(data)
(declinaisons / "logo-complet-512.png").write_bytes(png(down(whole, 512)))
(declinaisons / "logo-complet-1024.png").write_bytes(png(whole))
(declinaisons / "logo-complet-256.png").write_bytes(png(down(whole, 256)))
for scale in (100, 150, 200):
    banner(164 * scale // 100, 314 * scale // 100, .92, whole).save(str(here / f"installateur-grand-{scale}.bmp"))
    banner(55 * scale // 100, 58 * scale // 100, 1, drawn(55 * scale // 100) if scale == 100 else alone).save(str(here / f"installateur-petit-{scale}.bmp"))
