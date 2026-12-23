"""Carte de synthese KPI (valeurs reelles uniquement)."""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from ..theme import PALETTE


class MetricCard(QFrame):
    """Affiche un indicateur chiffre reel et son contexte."""

    def __init__(self, title: str, value: str = "0", caption: str = "", *, accent: str | None = None) -> None:
        super().__init__()
        self.setObjectName("Card")
        self.setMinimumWidth(168)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

        self.title_label = QLabel(title)
        self.title_label.setProperty("role", "metricLabel")
        layout.addWidget(self.title_label)

        self.value_label = QLabel(value)
        self.value_label.setProperty("role", "metricValue")
        if accent:
            self.value_label.setStyleSheet(f"color: {accent}; font-size: 26px; font-weight: 600;")
        layout.addWidget(self.value_label)

        self.caption_label = QLabel(caption)
        self.caption_label.setProperty("role", "muted")
        self.caption_label.setWordWrap(True)
        layout.addWidget(self.caption_label)

    def set_metric(self, value: str, caption: str = "", *, accent: str | None = None) -> None:
        self.value_label.setText(value)
        self.caption_label.setText(caption)
        color = accent or PALETTE["text_primary"]
        self.value_label.setStyleSheet(f"color: {color}; font-size: 26px; font-weight: 600;")
