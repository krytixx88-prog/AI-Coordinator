"""Liste des projets : changer de projet actif, corriger ou retirer une entrée."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QInputDialog,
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

from ..models import PROJECT_KINDS, PROJECT_LIFECYCLE, ProjectLiveSnapshot, normalize_project_kind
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
        self._all_snapshots: tuple[ProjectLiveSnapshot, ...] = ()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 24, 16)
        layout.setSpacing(18)

        header = QHBoxLayout()
        t_box = QVBoxLayout()
        t_box.setSpacing(4)
        title = QLabel("Gérer les projets")
        title.setProperty("role", "pageTitle")
        subtitle = QLabel("Ouvrir, terminer, archiver ou rouvrir un projet sans perdre son historique.")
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

        toolbar = QVBoxLayout()
        toolbar.setSpacing(8)
        self._toolbar_main, self._toolbar_secondary = QHBoxLayout(), QHBoxLayout()
        self._toolbar_main.setSpacing(8)
        self._toolbar_secondary.setSpacing(8)
        self._toolbar_mode = None
        toolbar.addLayout(self._toolbar_main)
        toolbar.addLayout(self._toolbar_secondary)
        self.open_btn = QPushButton("Ouvrir ce projet")
        self.open_btn.setObjectName("PrimaryButton")
        self.open_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.open_btn.clicked.connect(self._on_open)
        self.lifecycle_btn = QPushButton("Déclarer terminé")
        self.lifecycle_btn.clicked.connect(self._on_lifecycle)
        self.reopen_btn = QPushButton("Rouvrir pour évolution")
        self.reopen_btn.clicked.connect(self._on_reopen)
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
        self.filter = QComboBox()
        self.filter.addItem("Projets suivis", "current")
        self.filter.addItem("Archives", "archived")
        self.filter.addItem("Tous les projets", "all")
        self.filter.currentIndexChanged.connect(lambda *_: self.set_snapshots(self._all_snapshots))
        layout.addLayout(toolbar)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Projet", "Type / branche", "Rapports", "Cycle de vie"]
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

        self._all_snapshots = tuple(snapshots)
        showing = self.filter.currentData()
        self._snapshots = [s for s in snapshots if showing == "all" or s.project.archived == (showing == "archived")]
        # Qt can defer deletion of replaced cell widgets: hide them before rebuilding
        # the list, especially when switching the archives filter.
        self.table.blockSignals(True)
        for row in range(self.table.rowCount()):
            previous = self.table.cellWidget(row, 3)
            if previous is not None:
                previous.hide()
                self.table.removeCellWidget(row, 3)
        self.table.clearContents()
        self.table.setRowCount(len(self._snapshots))
        select_row = 0
        largeur_statut = 0
        for row_idx, snap in enumerate(self._snapshots):
            if snap.project.project_id == selected_id:
                select_row = row_idx
            state = snap.project.lifecycle_state
            self.table.setItem(row_idx, 0, QTableWidgetItem(snap.project.name))
            branche = (snap.project.git_branch or snap.git_branch
                       or snap.validation.branch or "—")
            kind = normalize_project_kind(snap.project.kind)
            result_type = PROJECT_KINDS[kind] if kind != "unspecified" else ""
            self.table.setItem(row_idx, 1, QTableWidgetItem(result_type or branche))
            rep_item = QTableWidgetItem("—" if snap.project.archived else str(snap.report_count))
            rep_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row_idx, 2, rep_item)
            badge = StatusBadge("unknown", custom_text=PROJECT_LIFECYCLE[state])
            self.table.setCellWidget(row_idx, 3, badge)
            largeur_statut = max(largeur_statut, badge.sizeHint().width() + 16)
            self.table.setRowHeight(row_idx, 42)

        # Contrôles programmés facultatifs : sans eux, ces colonnes ne diraient rien
        self.table.setColumnHidden(2, not any(s.report_count for s in self._snapshots))
        self.table.setColumnHidden(3, False)
        self.table.blockSignals(False)
        if largeur_statut:      # le libellé du badge n'est plus tronqué
            self.table.setColumnWidth(3, max(160, largeur_statut))
        if self._snapshots:
            self.table.selectRow(select_row)
        self._update_detail_panel()

    def _selected_snapshot(self) -> ProjectLiveSnapshot | None:
        selected = self.table.selectionModel().selectedRows()
        row = selected[0].row() if len(selected) == 1 else -1
        if 0 <= row < len(self._snapshots):
            return self._snapshots[row]
        return None

    def _update_button_states(self) -> None:
        snap = self._selected_snapshot()
        state = snap.project.lifecycle_state if snap else ""
        self.open_btn.setText("Rouvrir pour évolution" if state == "archived" else "Ouvrir ce projet")
        self.open_btn.setEnabled(bool(snap))
        self.edit_btn.setEnabled(state == "active")
        self.remove_btn.setEnabled(state == "active")
        self.inspect_btn.setEnabled(state == "active")
        for button in (self.edit_btn, self.remove_btn, self.inspect_btn):
            button.setVisible(state == "active")
        self.lifecycle_btn.setVisible(state in ("active", "completed"))
        self.lifecycle_btn.setText("Archiver le projet" if state == "completed" else "Déclarer terminé")
        self.reopen_btn.setVisible(state == "completed")
        self._arrange_toolbar()

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        if hasattr(self, "_toolbar_mode"):
            self._arrange_toolbar()

    def _arrange_toolbar(self) -> None:
        actions = (self.open_btn, self.lifecycle_btn, self.reopen_btn, self.edit_btn, self.remove_btn)
        filters = (self.filter, self.inspect_btn)
        widgets = (*actions, *filters)
        visible = tuple(w for w in widgets if not w.isHidden())
        required = sum(max(w.minimumWidth(), w.minimumSizeHint().width(), w.sizeHint().width())
                       for w in visible) + 8 * max(0, len(visible) - 1) + 40
        mode = (self.width() >= required, visible)
        if mode == self._toolbar_mode:
            return
        self._toolbar_mode = mode
        for line in (self._toolbar_main, self._toolbar_secondary):
            while line.count():
                line.takeAt(0)
        for w in actions:
            self._toolbar_main.addWidget(w)
        self._toolbar_main.addStretch()
        line = self._toolbar_main if mode[0] else self._toolbar_secondary
        for w in filters:
            line.addWidget(w)
        if not mode[0]:
            line.addStretch()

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
        if snap.project.lifecycle:
            details["Cycle de vie"] = "\n\n".join(
                f"{PROJECT_LIFECYCLE[event.state]} · {event.at[:10]} : {event.note}" +
                ("\n" + "\n".join(event.facts) if event.facts else "") for event in snap.project.lifecycle)
        if snap.project.archived:
            self.tech_panel.set_entries(details)
            return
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

    def _on_lifecycle(self) -> None:
        from ..workers import apart
        snap = self._selected_snapshot()
        if not snap:
            return
        project = snap.project
        if project.lifecycle_state == "active":
            try:
                facts = apart(lambda: self._vm.lifecycle_context(project.project_id))
            except (ValueError, RuntimeError) as exc:
                QMessageBox.warning(self, "Projet pas prêt à être clôturé", str(exc))
                return
            prompt = ("Déclarer le projet terminé pour sa version actuelle. Ce n'est pas une validation automatique. "
                      "Confirmez le résultat obtenu et précisez les réserves ou évolutions différées, s'il y en a.\n\n" + "\n".join(facts))
            note, ok = QInputDialog.getMultiLineText(self, "Déclarer le projet terminé", prompt)
            if not ok or not note.strip():
                return
            state = "completed"
        elif project.lifecycle_state == "completed":
            if QMessageBox.question(self, "Archiver le projet", "Masquer ce projet de la liste des travaux suivis ? "
                                    "Ses fichiers, preuves et historiques restent intacts et vous pourrez le rouvrir.",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                    QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                return
            state, note = "archived", "Archivé à la demande de l'utilisateur."
        else:
            return
        try:
            apart(lambda: self._vm.transition_lifecycle(project.project_id, state, note))
        except (ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Transition refusée", str(exc))
            return
        self.projects_changed.emit()

    def _on_reopen(self) -> None:
        snap = self._selected_snapshot()
        if not snap or snap.project.lifecycle_state == "active":
            return
        note, ok = QInputDialog.getMultiLineText(self, "Rouvrir pour évolution", "Votre nouveau besoin ou évolution (facultatif). Les acquis et décisions précédents sont conservés.")
        if not ok:
            return
        try:
            self._vm.transition_lifecycle(snap.project.project_id, "active", note.strip() or "Reprise pour évolution.")
        except (ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Réouverture refusée", str(exc))
            return
        self.filter.setCurrentIndex(self.filter.findData("current"))
        self.projects_changed.emit()
        self.project_opened.emit(snap.project.project_id)

    def _on_open(self) -> None:
        snap = self._selected_snapshot()
        if snap is not None:
            if snap.project.archived:
                self._on_reopen()
            else:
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
