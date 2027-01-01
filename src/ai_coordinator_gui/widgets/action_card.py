"""Carte cliquable compacte : pictogramme, titre, courte description."""
from __future__ import annotations
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget
from ..theme import PALETTE
from .icons import pixmap


class ActionCard(QPushButton):
    def __init__(self, icon: str, title: str, detail: str) -> None:
        super().__init__()
        self._icon, self._st = icon, "neutral"
        self.setObjectName("ActionCard")
        self.setAccessibleName(title)
        self.setAccessibleDescription(detail)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        column = QVBoxLayout(self)
        column.setContentsMargins(12, 12, 12, 12)
        column.setSpacing(4)
        self.mark = QLabel()
        self.mark.setPixmap(pixmap(icon, PALETTE["icon"], 20))
        self.title = QLabel(title)
        self.title.setProperty("role", "cardTitle")
        self.detail = QLabel(detail)
        self.detail.setProperty("role", "subtitle")
        column.addWidget(self.mark)
        column.addSpacing(4)
        for label in (self.title, self.detail):
            label.setWordWrap(True)
            column.addWidget(label)
        column.addStretch()
        for label in (self.mark, self.title, self.detail):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def set_status(self, state: str, detail: str) -> None:
        tone = state if state in ("ok", "warning", "alert") else "neutral"
        col = {"ok": PALETTE["status_ok"], "warning": PALETTE["status_wait"], "alert": PALETTE["status_alert"]}.get(tone, PALETTE["icon"])
        self.detail.setText(detail)
        self.setAccessibleDescription(detail)
        if tone != self._st:
            self._st = tone
            self.mark.setPixmap(pixmap(self._icon, col, 20))
            self.setProperty("state", tone)
            self.style().unpolish(self)
            self.style().polish(self)

    def sizeHint(self) -> QSize:
        return QSize(160, self.layout().sizeHint().height())

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.setMinimumHeight(self.layout().heightForWidth(self.width()))


class CardGrid(QWidget):
    def __init__(self, cards: list[ActionCard], *, steps: tuple[tuple[int, int], ...],
                 alternatives: dict[ActionCard, QPushButton] | None = None) -> None:
        super().__init__()
        self._cards, self._steps, self.columns = list(cards), steps, 0
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(8)
        self._tiles = {}
        for card, alternative in (alternatives or {}).items():
            # Deux boutons frères : ni clic droit obligatoire, ni bouton imbriqué dans un autre.
            tile = QWidget()
            stack = QVBoxLayout(tile)
            stack.setContentsMargins(0, 0, 0, 0)
            stack.setSpacing(2)
            stack.addWidget(card, 1)
            stack.addWidget(alternative, 0, Qt.AlignmentFlag.AlignLeft)
            self._tiles[card] = tile
        self._place(steps[-1][1])

    @property
    def first_card(self) -> ActionCard:
        return self._cards[0]

    def set_cards(self, cards: list[ActionCard]) -> None:
        if list(cards) == self._cards:
            return
        for card in self._cards:
            self._grid.removeWidget(self._tiles.get(card, card))
        self._cards = list(cards)
        cols = self.columns or self._steps[-1][1]
        for index, card in enumerate(self._cards):
            self._grid.addWidget(self._tiles.get(card, card), index // cols, index % cols)

    def _place(self, columns: int) -> None:
        if columns == self.columns:
            return
        for index in range(max(columns, self.columns)):
            self._grid.setColumnStretch(index, int(index < columns))
        self.columns = columns
        for index, card in enumerate(self._cards):
            self._grid.addWidget(self._tiles.get(card, card), index // columns, index % columns)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._place(next((n for width, n in self._steps if self.width() >= width), self._steps[-1][1]))
