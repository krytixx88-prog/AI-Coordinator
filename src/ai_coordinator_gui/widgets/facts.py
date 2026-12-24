"""Chiffres, jauges et constats partagés par les écrans : docs/design/reference/rc6."""

from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from ..theme import PALETTE
from .icons import pixmap


def text(value: str, role: str = "", tone: str = "") -> QLabel:
    label = QLabel(value)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if role:
        label.setProperty("role", role)
    if tone:
        label.setStyleSheet(f"color: {PALETTE[tone]};")
    return label


def vider(layout) -> None:
    while layout.count():
        item = layout.takeAt(0)
        if item.widget() is not None:
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout() is not None:
            vider(item.layout())


def chiffres(values: list[tuple[str, str, str]]) -> QWidget:
    """Quelques nombres vérifiables côte à côte : (valeur, légende, teinte)."""
    box = QWidget()
    line = QHBoxLayout(box)
    line.setContentsMargins(0, 4, 0, 4)
    line.setSpacing(16)
    for value, caption, tone in values:
        column = QVBoxLayout()
        column.setSpacing(0)
        column.addWidget(text(value, "figure", tone))
        column.addWidget(text(caption, "subtitle"))
        line.addLayout(column, 1)
    return box


def constat(value: str, tone: str = "status_ok") -> QWidget:
    """Un fait en clair, précédé de son signe : la couleur n'est jamais seule à le dire."""
    box = QWidget()
    line = QHBoxLayout(box)
    line.setContentsMargins(0, 0, 0, 0)
    line.setSpacing(10)
    mark = QLabel()
    mark.setPixmap(pixmap({"status_ok": "valide", "status_alert": "echec"}.get(tone, "note"), PALETTE[tone], 16))
    line.addWidget(mark, 0, Qt.AlignmentFlag.AlignTop)
    line.addWidget(text(value), 1)
    return box


NOMS = {"5 h": "Quota 5 h", "semaine": "Quota hebdomadaire", "mois": "Quota mensuel"}


def quotas(value: str) -> list[tuple[str, float, str]]:
    """[(période, part utilisée, renouvellement)] lus dans le quota communiqué ; rien n'est supposé quand il manque."""
    found = re.findall(r"(?:([^·:]+?) : )?(\d+(?:[.,]\d+)?) ?% utilisé(?: \((renouvellement le [^)]+)\))?", value or "")
    return [(NOMS.get(name.strip(), f"Quota {name.strip()}" if name.strip() else "Quota communiqué"), float(part.replace(",", ".")), when)
            for name, part, when in found]


def jauge(name: str, used: float, when: str = "") -> QWidget:
    box = QWidget()
    column = QVBoxLayout(box)
    column.setContentsMargins(0, 2, 0, 2)
    column.setSpacing(4)
    line = QHBoxLayout()
    line.addWidget(text(name, "subtitle"), 1)
    said = text(f"{used:.0f} % utilisé" + (f"  ·  {when}" if when else ""), "subtitle")
    said.setWordWrap(False)
    line.addWidget(said)
    column.addLayout(line)
    bar = QProgressBar()
    bar.setTextVisible(False)
    bar.setRange(0, 100)
    bar.setValue(round(min(used, 100)))
    bar.setAccessibleName(f"{name} : {used:.0f} % utilisé")
    if used >= 80:
        bar.setStyleSheet(f"QProgressBar::chunk {{ background-color: {PALETTE['status_wait']}; border-radius: 3px; }}")
    column.addWidget(bar)
    return box


def fiche(value: str, *, tag: str = "", tone: str = "accent", source: str = "", detail=None) -> QFrame:
    """Un élément du référentiel : son texte, son état, et sa source que l'on ouvre sur place."""
    card = QFrame()
    card.setObjectName("Fact")
    column = QVBoxLayout(card)
    column.setContentsMargins(12, 8, 12, 8)
    column.setSpacing(4)
    line = QHBoxLayout()
    line.addWidget(text(value), 1)
    if tag:
        said = text(tag, "subtitle", tone)
        said.setWordWrap(False)
        line.addWidget(said, 0, Qt.AlignmentFlag.AlignTop)
    column.addLayout(line)
    if source or detail:
        link = QPushButton("Consulter la source")
        link.setObjectName("SourceLink")
        link.setToolTip(source)
        link.setCursor(Qt.CursorShape.PointingHandCursor)
        body = text("", "subtitle")
        body.hide()

        def ouvrir() -> None:
            if not body.text():
                body.setText("\n".join(filter(None, (source, detail() if detail else ""))))
            body.setVisible(body.isHidden())
            link.setText("Masquer la source" if not body.isHidden() else "Consulter la source")
        link.clicked.connect(ouvrir)
        column.addWidget(link, 0, Qt.AlignmentFlag.AlignLeft)
        column.addWidget(body)
    return card
