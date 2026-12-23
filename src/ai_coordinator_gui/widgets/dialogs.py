"""Dialogues de gestion des projets avec accents français et validation réelle."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from ..models import ProjectRecord
from ..viewmodels import CoordinatorViewModel
from .status_badge import StatusBadge


class ProjectDialog(QDialog):
    """Formulaire d'ajout ou d'édition d'un projet lié à une configuration externe."""

    def __init__(
        self,
        viewmodel: CoordinatorViewModel,
        *,
        existing: ProjectRecord | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._vm = viewmodel
        self._existing = existing
        self.setWindowTitle("Modifier le projet" if existing else "Ajouter un projet")
        self.setMinimumWidth(560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        heading = QLabel("Référence vers une configuration locale externe")
        heading.setProperty("role", "sectionTitle")
        layout.addWidget(heading)

        desc = QLabel(
            "Le fichier de configuration doit résider hors du dépôt Git surveillé "
            "afin de garantir son isolation."
        )
        desc.setWordWrap(True)
        desc.setProperty("role", "subtitle")
        layout.addWidget(desc)

        form = QFormLayout()
        form.setSpacing(10)

        self.name_edit = QLineEdit(existing.name if existing else "")
        self.name_edit.setPlaceholderText("Ex. : AI Coordinator")
        form.addRow("Nom du projet *", self.name_edit)

        path_row = QHBoxLayout()
        self.config_edit = QLineEdit(existing.config_path if existing else "")
        self.config_edit.setPlaceholderText(r"C:\AI-Coordinator-Exec\executor.toml")
        browse_btn = QPushButton("Parcourir…")
        browse_btn.clicked.connect(self._browse_config)
        validate_btn = QPushButton("Vérifier")
        validate_btn.clicked.connect(self._run_validation)
        path_row.addWidget(self.config_edit, 1)
        path_row.addWidget(browse_btn)
        path_row.addWidget(validate_btn)
        form.addRow("Configuration *", path_row)

        self.owner_edit = QLineEdit(existing.owner if existing else "")
        self.owner_edit.setPlaceholderText("Ex. : Équipe locale")
        form.addRow("Responsable", self.owner_edit)

        self.tags_edit = QLineEdit(", ".join(existing.tags) if existing else "")
        self.tags_edit.setPlaceholderText("Ex. : windows, python, tests")
        form.addRow("Étiquettes", self.tags_edit)

        self.notes_edit = QPlainTextEdit(existing.description if existing else "")
        self.notes_edit.setPlaceholderText("Notes locales (optionnel)")
        self.notes_edit.setFixedHeight(78)
        form.addRow("Description", self.notes_edit)

        layout.addLayout(form)

        status_row = QHBoxLayout()
        self.validation_badge = StatusBadge("unknown", custom_text="Non vérifié")
        self.validation_detail = QLabel("Cliquez sur Vérifier pour contrôler la configuration.")
        self.validation_detail.setProperty("role", "muted")
        self.validation_detail.setWordWrap(True)
        status_row.addWidget(self.validation_badge)
        status_row.addWidget(self.validation_detail, 1)
        layout.addLayout(status_row)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet("color: #F97C7C; font-size: 12px;")
        self.error_label.setWordWrap(True)
        layout.addWidget(self.error_label)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel_btn = QPushButton("Annuler")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("Enregistrer")
        save_btn.setObjectName("PrimaryButton")
        save_btn.clicked.connect(self._on_save)
        buttons.addWidget(cancel_btn)
        buttons.addWidget(save_btn)
        layout.addLayout(buttons)

    def _browse_config(self) -> None:
        start_dir = str(Path.home())
        current = self.config_edit.text().strip()
        if current:
            parent = Path(current).parent
            if parent.is_dir():
                start_dir = str(parent)
        selected, _ = QFileDialog.getOpenFileName(
            self,
            "Sélectionner le fichier de configuration",
            start_dir,
            "Configuration TOML (*.toml);;Tous les fichiers (*)",
        )
        if selected:
            self.config_edit.setText(selected)
            self._run_validation()

    def _run_validation(self) -> None:
        raw_path = self.config_edit.text().strip()
        if not raw_path:
            self.validation_badge.set_status("config_error", custom_text="Chemin manquant")
            self.validation_detail.setText("Indiquez le chemin vers un fichier executor.toml.")
            return
        res = self._vm.validate_config_path(raw_path)
        if res.valid:
            self.validation_badge.set_status("passed", custom_text="Valide")
            self.validation_detail.setText(
                f"Branche {res.branch} · {len(res.command_ids)} contrôle(s) autorisé(s)"
            )
        else:
            self.validation_badge.set_status("config_error", custom_text="Invalide")
            self.validation_detail.setText(res.error or "Configuration refusée.")

    def _on_save(self) -> None:
        if not self.name_edit.text().strip() or not self.config_edit.text().strip():
            self.error_label.setText(
                "Le nom du projet et le chemin vers le fichier de configuration sont obligatoires."
            )
            return
        self.error_label.setText("")
        self.accept()

    def get_values(self) -> dict[str, object]:
        tags = tuple(t.strip() for t in self.tags_edit.text().split(",") if t.strip())
        return {
            "name": self.name_edit.text().strip(),
            "config_path": self.config_edit.text().strip(),
            "owner": self.owner_edit.text().strip(),
            "tags": tags,
            "description": self.notes_edit.toPlainText().strip(),
        }
