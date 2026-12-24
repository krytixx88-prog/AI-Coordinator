"""Pictogrammes linéaires des maquettes validées (docs/design/reference), en SVG sur une grille de 24.

Tracés issus de Lucide, https://lucide.dev, ou dessinés dans le même style.
Lucide : ISC License. Copyright (c) for portions of Lucide are held by Cole Bemis 2013-2022 as part of
Feather (MIT). All other copyright (c) for Lucide are held by Lucide Contributors 2022.
Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is
hereby granted, provided that the above copyright notice and this permission notice appear in all copies.
THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS SOFTWARE.
"""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer


def _p(*paths: str) -> str:
    return "".join(f'<path d="{d}"/>' for d in paths)


def _c(x: float, y: float, r: float) -> str:
    return f'<circle cx="{x}" cy="{y}" r="{r}"/>'


def _r(x: float, y: float, w: float, h: float, rx: float = 1) -> str:
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/>'


FOLDER = ("M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.7-.9L9.6 3.9A2 2 0 0 0 7.9 3H4"
          "a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z")
SHAPES: dict[str, str] = {
    "marque": _c(12, 5, 2.5) + _c(5, 19, 2.5) + _c(19, 19, 2.5)
    + _p("M12 7.5V12M5 16.5V14a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v2.5"),
    "dashboard": _r(3, 3, 7, 9) + _r(14, 3, 7, 5) + _r(14, 12, 7, 9) + _r(3, 16, 7, 5),
    "structure": _p("M20 10a1 1 0 0 0 1-1V6a1 1 0 0 0-1-1h-2.5a1 1 0 0 1-.8-.4l-.9-1.2A1 1 0 0 0 15 3h-2"
                    "a1 1 0 0 0-1 1v5a1 1 0 0 0 1 1Z",
                    "M20 21a1 1 0 0 0 1-1v-3a1 1 0 0 0-1-1h-2.9a1 1 0 0 1-.88-.55l-.42-.85a1 1 0 0 0-.92-.6H13"
                    "a1 1 0 0 0-1 1v5a1 1 0 0 0 1 1Z", "M3 5a2 2 0 0 0 2 2h3", "M3 3v13a2 2 0 0 0 2 2h3"),
    "missions": _r(3, 3, 18, 18, 2) + _p("M17 12h-2l-2 5-2-10-2 5H7"),
    "agents": _r(4, 8, 16, 12, 3) + _p("M12 8V4H8M2 14h2M20 14h2M15 13v2M9 13v2"),
    "outils": _p("M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91"
                 "a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"),
    "settings": _p("M10.5 2.9a3 3 0 0 1 3 0l5.2 3a3 3 0 0 1 1.5 2.6v7a3 3 0 0 1-1.5 2.6l-5.2 3a3 3 0 0 1-3 0"
                   "l-5.2-3a3 3 0 0 1-1.5-2.6v-7a3 3 0 0 1 1.5-2.6Z") + _c(12, 12, 3),
    "audit": _p("M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2",
                "m16 16-1.9-1.9") + _c(12, 12, 3),
    "code": _p("M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 "
               "6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z", "m9 12 2 2 4-4"),
    "tests": _p("M10 2v7.5L4.2 19.6A1.6 1.6 0 0 0 5.6 22h12.8a1.6 1.6 0 0 0 1.4-2.4L14 9.5V2M8.5 2h7M7 16h10"),
    "depot": _p("M6 3v12M18 9a9 9 0 0 1-9 9") + _c(18, 6, 3) + _c(6, 18, 3),
    "optimiser": _p("m12 14 4-4M3.34 19a10 10 0 1 1 17.32 0"),
    "documentation": _p("M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z", "M14 2v4a2 2 0 0 0 2 2h4",
                        "m9 15 2 2 4-4"),
    "nettoyage": _p("m14.6 17.9-10.7-2.9", "M18.4 2.6a2.1 2.1 0 1 1 3 3L17 10l1 1a1 1 0 0 1 0 1.4l-.9.9"
                    "a1 1 0 0 1-1.4 0l-6-6a1 1 0 0 1 0-1.4l.9-.9a1 1 0 0 1 1.4 0l1 1z",
                    "M9 8c-1.8 2.7-4 3.5-6.5 4a.5.5 0 0 0-.3.8l7.3 8.9a1 1 0 0 0 1.2.2C12.9 20.4 16 17.6 16 15"),
    "recherche": _c(12, 12, 10) + _p("M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20M2 12h20"),
    "importer": _p("M10.7 20H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.7.9l.8 1.2a2 2 0 0 0 1.7.9H20"
                   "a2 2 0 0 1 2 2v4.1", "m21 21-1.9-1.9") + _c(17, 17, 3),
    "creer": _p(FOLDER, "M12 10v6M9 13h6"),
    "dossier": _p(FOLDER, "M2 10h20"),
    "valide": _c(12, 12, 9) + _p("m8.5 12 2.5 2.5 4.5-4.5"),
    "attente": _c(12, 12, 9) + _p("M12 8v4.5M12 16h.01"),
    "echec": _c(12, 12, 9) + _p("m9 9 6 6M15 9l-6 6"),
    "encours": _p("M12 3v4M12 17v4M3 12h4M17 12h4M5.6 5.6l2.9 2.9M15.5 15.5l2.9 2.9M5.6 18.4l2.9-2.9M15.5 8.5l2.9-2.9"),
    "activite": _p("M21 12a9 9 0 1 1-6.2-8.56"),
    "avenir": '<circle cx="12" cy="12" r="8" fill="COULEUR"/>',
    "ignore": _c(12, 12, 9) + _p("M8 12h8"),
    "relais": _p("M8 3 4 7l4 4M4 7h16M16 21l4-4-4-4M20 17H4"),
    "note": _c(12, 12, 2),
    "suspendre": _c(12, 12, 9) + _p("M10 9v6M14 9v6"),
    "arreter": _r(5, 5, 14, 14, 2),
    "reprendre": _p("M7 4.5v15l12-7.5Z"),
    "rapport": _p("M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z", "M8 12h8M8 16h8"),
    "coche": _p("m5 12.5 4.5 4.5L19 7.5"),
    "droite": _p("m9 6 6 6-6 6"),
    "bas": _p("m6 9 6 6 6-6"),
    "haut": _p("M12 19V5M6 11l6-6 6 6"),
    "retour": _p("M19 12H5M11 6l-6 6 6 6"),
    "enfant": _p("M5 5v5a4 4 0 0 0 4 4h10M15 10l4 4-4 4"),
}


@lru_cache(maxsize=256)
def pixmap(kind: str, color: str, size: int = 16) -> QPixmap:
    ratio = 3
    image = QPixmap(size * ratio, size * ratio)
    image.fill(Qt.GlobalColor.transparent)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">'
           f'{SHAPES[kind].replace("COULEUR", color)}</svg>')
    painter = QPainter(image)
    QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(0, 0, size * ratio, size * ratio))
    painter.end()
    image.setDevicePixelRatio(ratio)
    return image


def icon(kind: str, color: str, size: int = 16) -> QIcon:
    return QIcon(pixmap(kind, color, size))
