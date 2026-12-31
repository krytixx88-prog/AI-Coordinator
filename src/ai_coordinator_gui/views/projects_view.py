"""Liste des projets : changer de projet actif, corriger ou retirer une entrée."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..models import PROJECT_KINDS, ProjectLiveSnapshot, normalize_project_kind
from ..services.project_store import ProjectStoreError
from ..viewmodels import CoordinatorViewModel
from ..widgets.collapsible_panel import CollapsibleTechPanel
from ..widgets.dialogs import ProjectDialog
from ..widgets.status_badge import StatusBadge


class ProjectsView(QWidget):
    """Gestion sobre des projets suivis avec validation directe par le moteur local."""

    projects_changed = Signal()
    project_opened = Signal(str)
    add_requested = Signal(str)
    open_quality_requested = Signal(str)

    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._snapshots: list[ProjectLiveSnapshot] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 24, 16)
        layout.setSpacing(18)

        header = QHBoxLayout()
        t_box = QVBoxLayout()
        t_box.setSpacing(4)
        title = QLabel("Changer de projet")
        title.setProperty("role", "pageTitle")
        subtitle = QLabel("Le projet choisi devient actif dans Projet, Structure et Missions.")
        subtitle.setProperty("role", "subtitle")
        t_box.addWidget(title)
        t_box.addWidget(subtitle)
        header.addLayout(t_box)
        header.addStretch()

        self.add_btn = QPushButton("Ajouter un projet")
        self.add_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_btn.clicked.connect(lambda: self.add_requested.emit(""))
        header.addWidget(self.add_btn)
        layout.addLayout(header)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.open_btn = QPushButton("Ouvrir ce projet")
        self.open_btn.setObjectName("PrimaryButton")
        self.open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_btn.clicked.connect(self._on_open)
        toolbar.addWidget(self.open_btn)
        self.edit_btn = QPushButton("Modifier")
        self.edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.edit_btn.clicked.connect(self._on_edit)
        self.remove_btn = QPushButton("Retirer")
        self.remove_btn.setObjectName("DangerButton")
        self.remove_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.remove_btn.clicked.connect(self._on_remove)
        self.inspect_btn = QPushButton("Vérifications automatiques")
        self.inspect_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.inspect_btn.clicked.connect(self._on_open_quality)
        toolbar.addWidget(self.edit_btn)
        toolbar.addWidget(self.remove_btn)
        toolbar.addStretch()
        toolbar.addWidget(self.inspect_btn)
        layout.addLayout(toolbar)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Projet", "Type / branche", "Rapports", "État"]
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        hv = self.table.horizontalHeader()
        hv.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        hv.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hv.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hv.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hv.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)   # largeur calculée sur les libellés réels
        self.table.itemSelectionChanged.connect(self._update_detail_panel)
        self.table.itemDoubleClicked.connect(lambda _item: self._on_open())
        layout.addWidget(self.table, 1)

        self.tech_panel = CollapsibleTechPanel("Détails techniques du projet sélectionné")
        layout.addWidget(self.tech_panel)
        self._update_button_states()

    def set_snapshots(self, snapshots: tuple[ProjectLiveSnapshot, ...]) -> None:
        selected_id = None
        current = self._selected_snapshot()
        if current is not None:
            selected_id = current.project.project_id

        self._snapshots = list(snapshots)
        self.table.setRowCount(len(self._snapshots))
        select_row = 0
        largeur_statut = 0
        for row_idx, snap in enumerate(self._snapshots):
            if snap.project.project_id == selected_id:
                select_row = row_idx
            self.table.setItem(row_idx, 0, QTableWidgetItem(snap.project.name))
            branche = (snap.project.git_branch or snap.git_branch
                       or snap.validation.branch or "—")
            kind = normalize_project_kind(snap.project.kind)
            result_type = PROJECT_KINDS[kind] if kind != "unspecified" else ""
            self.table.setItem(row_idx, 1, QTableWidgetItem(result_type or branche))
            rep_item = QTableWidgetItem(str(snap.report_count))
            rep_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row_idx, 2, rep_item)
            badge = StatusBadge(snap.display_status)
            self.table.setCellWidget(row_idx, 3, badge)
            largeur_statut = max(largeur_statut, badge.sizeHint().width() + 16)
            self.table.setRowHeight(row_idx, 42)

        # Contrôles programmés facultatifs : sans eux, ces colonnes ne diraient rien
        self.table.setColumnHidden(2, not any(s.report_count for s in self._snapshots))
        self.table.setColumnHidden(3, not any(s.project.config_path for s in self._snapshots))
        if largeur_statut:      # le libellé du badge n'est plus tronqué
            self.table.setColumnWidth(3, max(160, largeur_statut))
        if self._snapshots:
            self.table.selectRow(select_row)
        self._update_detail_panel()

    def _selected_snapshot(self) -> ProjectLiveSnapshot | None:
        row = self.table.currentRow()
        if 0 <= row < len(self._snapshots):
            return self._snapshots[row]
        return None

    def _update_button_states(self) -> None:
        has_sel = self._selected_snapshot() is not None
        self.open_btn.setEnabled(has_sel)
        self.edit_btn.setEnabled(has_sel)
        self.remove_btn.setEnabled(has_sel)
        self.inspect_btn.setEnabled(has_sel)

    def _update_detail_panel(self) -> None:
        self._update_button_states()
        snap = self._selected_snapshot()
        if snap is None:
            self.tech_panel.set_entries({"Sélection": "Aucun projet sélectionné."})
            return
        details: dict[str, str] = {
            "Identifiant": snap.project.project_id,
            "Type de résultat": PROJECT_KINDS[normalize_project_kind(snap.project.kind)],
            "Dossier du projet": snap.project.root_path or snap.project.location or "Non renseigné",
        }
        if snap.project.git_branch:
            details["Branche Git détectée"] = snap.project.git_branch
        if snap.project.git_commit:
            details["Commit Git détecté"] = snap.project.git_commit[:12]
        if snap.project.git_remote:
            details["Dépôt distant"] = snap.project.git_remote
        if snap.project.config_path:
            details["Fichier de configuration"] = snap.project.config_path
            if snap.validation.est_config_projet:
                details["Nature du TOML"] = "Configuration du projet, non utilisée par l'exécuteur"
        details["Exécuteur"] = "Disponible" if snap.executor_available else "Non configuré"
        if snap.validation.valid:
            dirty = (
                f"Non ({len(snap.git_dirty_entries)} modification(s))"
                if snap.git_dirty_entries
                else "Oui"
            )
            details.update(
                {
                    "Dépôt surveillé": snap.validation.repo_path or "—",
                    "Configuration isolée": "Oui" if snap.validation.isolated_from_repo else "Non",
                    "Contrôles autorisés": ", ".join(snap.validation.command_ids) or "Aucun",
                    "Empreinte": snap.validation.commands_fingerprint or "—",
                    "Commit HEAD": snap.git_commit or "—",
                    "Dépôt propre": dirty,
                }
            )
            if snap.git_error:
                details["Erreur Git"] = snap.git_error
        else:
            details["Erreur de configuration"] = snap.validation.error or "Invalide"
        self.tech_panel.set_entries(details)

    def _on_open(self) -> None:
        snap = self._selected_snapshot()
        if snap is not None:
            self.project_opened.emit(snap.project.project_id)

    def _on_edit(self) -> None:
        snap = self._selected_snapshot()
        if snap is None:
            return
        dlg = ProjectDialog(self._vm, existing=snap.project, parent=self)
        if dlg.exec():
            vals = dlg.get_values()
            try:
                self._vm.update_project(
                    snap.project.project_id,
                    name=str(vals["name"]),
                    kind=vals.get("kind"),
                    root_path=str(vals["root_path"]),
                    config_path=str(vals["config_path"]),
                    tags=tuple(vals["tags"]),  # type: ignore[arg-type]
                    description=str(vals["description"]),
                    git_branch=str(vals.get("git_branch") or ""),
                    git_commit=str(vals.get("git_commit") or ""),
                    git_remote=str(vals.get("git_remote") or ""),
                )
            except ProjectStoreError as exc:
                QMessageBox.warning(self, "Modification refusée", str(exc))
                return
            self.projects_changed.emit()

    def _on_remove(self) -> None:
        snap = self._selected_snapshot()
        if snap is None:
            return
        reply = QMessageBox.question(
            self,
            "Retirer le projet",
            (
                f"Retirer « {snap.project.name} » de la liste locale ?\n\n"
                "Aucun fichier du dépôt ni aucun rapport existant ne sera supprimé."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                self._vm.remove_project(snap.project.project_id)
            except ProjectStoreError as exc:
                QMessageBox.warning(self, "Erreur", str(exc))
                return
            self.projects_changed.emit()

    def _on_open_quality(self) -> None:
        snap = self._selected_snapshot()
        if snap is not None:
            self.open_quality_requested.emit(snap.project.project_id)
