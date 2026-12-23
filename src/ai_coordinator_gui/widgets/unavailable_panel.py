"""Vue ouverte et honnête pour les modules non encore raccordés (V0.3, zéro empilement)."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from ..models import ModuleDescriptor
from ..theme import PALETTE
from .disclosure_row import DisclosureRow
from .status_badge import StatusBadge


class UnavailableModuleView(QWidget):
    """Présentation éditoriale sobre sans aucune donnée fictive ni boîte superflue."""

    def __init__(
        self,
        descriptor: ModuleDescriptor,
        *,
        columns: tuple[str, ...],
        workflow_steps: tuple[tuple[str, str], ...],
        notice_extra: str = "",
    ) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(20)

        # En-tête ouvert
        header = QHBoxLayout()
        t_box = QVBoxLayout()
        t_box.setSpacing(4)
        title = QLabel(descriptor.title)
        title.setProperty("role", "pageTitle")
        subtitle = QLabel(descriptor.summary)
        subtitle.setProperty("role", "subtitle")
        t_box.addWidget(title)
        t_box.addWidget(subtitle)
        header.addLayout(t_box)
        header.addStretch()
        header.addWidget(StatusBadge(descriptor.availability))
        layout.addLayout(header)

        # Bandeau de statut à filet gauche uniquement
        notice = QFrame()
        notice.setObjectName("NoticeStrip")
        nl = QVBoxLayout(notice)
        nl.setContentsMargins(16, 12, 16, 12)
        nl.setSpacing(4)
        n_title = QLabel("Non raccordé dans cette version")
        n_title.setStyleSheet(
            f"font-size: 13px; font-weight: 600; color: {PALETTE['text_primary']};"
        )
        n_reason = QLabel(descriptor.reason)
        n_reason.setWordWrap(True)
        n_reason.setStyleSheet(f"color: {PALETTE['text_secondary']}; font-size: 12px;")
        nl.addWidget(n_title)
        nl.addWidget(n_reason)
        if notice_extra:
            ex = QLabel(notice_extra)
            ex.setWordWrap(True)
            ex.setProperty("role", "muted")
            nl.addWidget(ex)
        layout.addWidget(notice)

        # Étapes prévues séparées par espace + filet horizontal (zéro cartes)
        steps_wrap = QVBoxLayout()
        steps_wrap.setSpacing(10)
        s_title = QLabel("PARCOURS PRÉVU APRÈS RACCORDEMENT")
        s_title.setProperty("role", "eyebrow")
        steps_wrap.addWidget(s_title)

        top_line = QFrame()
        top_line.setObjectName("HairlineH")
        steps_wrap.addWidget(top_line)

        row = QHBoxLayout()
        row.setSpacing(24)
        for st_title, st_desc in workflow_steps:
            col = QVBoxLayout()
            col.setSpacing(3)
            tl = QLabel(st_title)
            tl.setStyleSheet(
                f"font-size: 12px; font-weight: 600; color: {PALETTE['text_primary']};"
            )
            dl = QLabel(st_desc)
            dl.setWordWrap(True)
            dl.setProperty("role", "muted")
            col.addWidget(tl)
            col.addWidget(dl)
            row.addLayout(col, 1)
        steps_wrap.addLayout(row)
        layout.addLayout(steps_wrap)

        # Tableau vide plat (filets horizontaux uniquement)
        table_wrap = QVBoxLayout()
        table_wrap.setSpacing(8)
        t_title = QLabel("DONNÉES EN DIRECT")
        t_title.setProperty("role", "eyebrow")
        table_wrap.addWidget(t_title)

        table = QTableWidget(0, len(columns))
        table.setHorizontalHeaderLabels(list(columns))
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.verticalHeader().setVisible(False)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        table.setMinimumHeight(140)
        table_wrap.addWidget(table, 1)

        empty_lbl = QLabel("Aucune donnée affichée tant que la source réelle n'est pas connectée.")
        empty_lbl.setProperty("role", "muted")
        table_wrap.addWidget(empty_lbl)
        layout.addLayout(table_wrap, 1)

        # Détails techniques repliés
        tech = DisclosureRow("Détails techniques du raccordement", default_expanded=False)
        tech.set_entries(
            {
                "Contrat attendu": descriptor.expected_contract,
                "Périmètre responsable": descriptor.owner_scope,
                "Statut actuel": "Non raccordé (aucune simulation)",
            }
        )
        layout.addWidget(tech)
