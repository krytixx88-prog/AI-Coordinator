"""Chiffres, jauges et constats partagés par les écrans : docs/design/reference/rc6."""

from __future__ import annotations

import re

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from ..theme import PALETTE, TYPE_SCALE
from .icons import icon, pixmap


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


def poser_etat(cadre: QFrame, famille: str = "") -> None:
    """Donne à un cadre l'aspect commun de son état (success, warning, danger, running, neutral), défini une seule fois dans le thème."""
    if cadre.property("etat") != famille:
        cadre.setProperty("etat", famille)
        cadre.style().unpolish(cadre)
        cadre.style().polish(cadre)


def pastille(etiquette: QLabel, famille: str) -> None:
    """L'état en un mot, avec les couleurs de sa famille : le même dessin sur tous les écrans."""
    etiquette.setStyleSheet(f"color: {PALETTE[famille + '_fg']}; background: {PALETTE[famille + '_bg']}; border: 1px solid {PALETTE[famille + '_bd']};"
                            f"border-radius: 8px; padding: 2px 8px; font-size: {TYPE_SCALE['meta']}px; font-weight: 600;")


def longueur(value: str, limite: int) -> tuple[str, bool]:
    """(« 1 240 / 8 000 caractères », vrai si la limite est dépassée) : dite pendant la saisie, jamais découverte à l'envoi."""
    size, nombre = len(value.strip()), lambda n: f"{n:,}".replace(",", " ")
    trop = size - limite
    return f"{nombre(size)} / {nombre(limite)} caractères" + (f" : retirez-en {nombre(trop)} pour envoyer" if trop > 0 else ""), trop > 0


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


TEINTES = {"status_ok": ("valide", "success"), "status_wait": ("attente", "warning"), "status_alert": ("echec", "danger"), "accent": ("note", "running"),
           "text_secondary": ("note", "neutral")}


class Synthese(QFrame):
    """Le premier regard, le même partout : la conclusion, le résultat, au plus trois points, puis ce que l'utilisateur doit faire.
    Le détail technique n'entre jamais ici : il reste dans les volets placés dessous."""

    LIMITE = 3

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Synthese")
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(14, 12, 14, 12)
        self.column.setSpacing(8)
        self._vu = None

    def montrer(self, vue: dict | None) -> None:
        if self.parentWidget() is not None or not vue:      # sans parent, l'afficher ouvrait une fenêtre vide avant la page
            self.setVisible(bool(vue))
        if vue == self._vu or not vue:
            return
        self._vu = vue
        vider(self.column)
        mark, famille = TEINTES[vue["ton"]]
        poser_etat(self, famille)
        head = QHBoxLayout()
        head.setSpacing(10)
        sign = QLabel()
        sign.setPixmap(pixmap(mark, PALETTE[vue["ton"]], 18))
        head.addWidget(sign, 0, Qt.AlignmentFlag.AlignVCenter)
        head.addWidget(text(vue["titre"], "sectionTitle", vue["ton"]), 1)
        self.column.addLayout(head)
        if vue.get("resultat"):
            self.column.addWidget(text(vue["resultat"]))
        points = vue.get("points") or []
        for said, tone in points[:self.LIMITE]:
            self.column.addWidget(constat(said, tone))
        if len(points) > self.LIMITE:
            self.column.addWidget(text(f"Et {len(points) - self.LIMITE} de plus, dans « {vue['volet']} ».", "subtitle"))
        if vue.get("suite"):
            self.column.addWidget(text(vue["suite"], "cardTitle"))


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


class AidePedagogique(QFrame):
    """Un seul encadré cyan, repliable au clavier et mémorisant le choix au besoin."""

    def __init__(self, titre: str, explication: str, *, memoire: dict | None = None,
                 ouverte: bool = True) -> None:
        super().__init__()
        self._titre, self._memoire = titre, memoire
        self.setObjectName("PedagogicHelp")
        self.setStyleSheet(
            f"QFrame#PedagogicHelp {{ background-color: {PALETTE['help_bg']}; "
            f"border: 1px solid {PALETTE['help_border']}; border-radius: 8px; }}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(4)
        self.toggle_btn = QPushButton()
        self.toggle_btn.setObjectName("HelpHeader")
        self.toggle_btn.setAccessibleName(titre)
        self.toggle_btn.setIconSize(QSize(14, 14))
        self.toggle_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_btn.setStyleSheet(
            f"QPushButton {{ color: {PALETTE['help_accent']}; font-size: {TYPE_SCALE['meta']}px; font-weight: 600; "
            "border: 1px solid transparent; background: transparent; padding: 0; text-align: left; }"
            f"QPushButton:focus {{ border: 1px solid {PALETTE['help_accent']}; }}")
        self.body = text(explication)
        self.body.setStyleSheet(f"color: {PALETTE['help_text']}; font-size: {TYPE_SCALE['secondary']}px; border: none; background: transparent;")
        lay.addWidget(self.toggle_btn)
        lay.addWidget(self.body)
        self.toggle_btn.clicked.connect(lambda: self.set_expanded(not self.is_expanded()))
        self.set_expanded(memoire.get(titre, ouverte) if memoire is not None else ouverte)

    def is_expanded(self) -> bool:
        return not self.body.isHidden()

    def set_expanded(self, expanded: bool) -> None:
        self.body.setVisible(expanded)
        self.toggle_btn.setText("i  " + self._titre)
        self.toggle_btn.setIcon(icon("bas" if expanded else "droite", PALETTE["help_accent"], 14))
        self.toggle_btn.setAccessibleDescription("Replier l’aide" if expanded else "Déplier l’aide")
        if self._memoire is not None:
            self._memoire[self._titre] = expanded


def aide_pedagogique(titre: str, explication: str, *, memoire: dict | None = None,
                      ouverte: bool = True) -> AidePedagogique:
    """Information pédagogique uniquement, sans masquer un risque ni une décision."""
    return AidePedagogique(titre, explication, memoire=memoire, ouverte=ouverte)
