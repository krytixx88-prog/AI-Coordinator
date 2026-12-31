"""Dialogues de gestion des projets : dossier sélectionné puis découverte en lecture seule."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox,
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

from ..models import PROJECT_KINDS, ProjectDiscovery, ProjectRecord, normalize_project_kind
from ..services.project_discovery import ProjectDiscoveryError
from ..theme import PALETTE
from ..viewmodels import CoordinatorViewModel


class ProjectDialog(QDialog):
    """Sélection d'un dossier projet, découverte affichée, puis enregistrement explicite."""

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
        self._discovery: ProjectDiscovery | None = None
        self.setWindowTitle("Modifier le projet" if existing else "Ajouter un projet")
        self.setMinimumWidth(620)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        heading = QLabel("Dossier du projet")
        heading.setProperty("role", "sectionTitle")
        layout.addWidget(heading)

        desc = QLabel(
            "Sélectionnez un dossier : son contenu est lu sans être modifié, "
            "sans lancer son code ni ses tests."
        )
        desc.setWordWrap(True)
        desc.setProperty("role", "subtitle")
        layout.addWidget(desc)

        form = QFormLayout()
        form.setSpacing(10)

        folder_row = QHBoxLayout()
        self.folder_edit = QLineEdit(existing.root_path if existing else "")
        self.folder_edit.setPlaceholderText(r"Ex. : C:\Users\moi\Documents\mon-projet")
        browse_btn = QPushButton("Parcourir…")
        browse_btn.clicked.connect(self._browse_folder)
        discover_btn = QPushButton("Découvrir")
        discover_btn.clicked.connect(self._run_discovery)
        folder_row.addWidget(self.folder_edit, 1)
        folder_row.addWidget(browse_btn)
        folder_row.addWidget(discover_btn)
        form.addRow("Dossier *", folder_row)

        self.name_edit = QLineEdit(existing.name if existing else "")
        self.name_edit.setPlaceholderText("Nom proposé, modifiable")
        form.addRow("Nom du projet *", self.name_edit)

        self.kind = QComboBox()
        for key, title in PROJECT_KINDS.items():
            self.kind.addItem(title, key)
        self.kind.setCurrentIndex(self.kind.findData(normalize_project_kind(existing.kind if existing else None)))
        form.addRow("Type de résultat", self.kind)

        self.tags_edit = QLineEdit(", ".join(existing.tags) if existing else "")
        self.tags_edit.setPlaceholderText("Ex. : python, tests, windows")
        form.addRow("Étiquettes", self.tags_edit)

        self.notes_edit = QPlainTextEdit(existing.description if existing else "")
        self.notes_edit.setPlaceholderText("Description déduite des sources, modifiable")
        self.notes_edit.setFixedHeight(78)
        form.addRow("Description", self.notes_edit)

        layout.addLayout(form)

        self.discovery_label = QLabel(
            "Choisissez un dossier puis cliquez sur « Découvrir » : rien n'est enregistré avant validation."
        )
        self.discovery_label.setWordWrap(True)
        self.discovery_label.setProperty("role", "muted")
        layout.addWidget(self.discovery_label)

        self.error_label = QLabel("")
        self.error_label.setStyleSheet(f"color: {PALETTE['status_alert']};")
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

    def _browse_folder(self) -> None:
        start = self.folder_edit.text().strip() or str(Path.home())
        selected = QFileDialog.getExistingDirectory(
            self, "Sélectionner le dossier du projet", start
        )
        if selected:
            self.folder_edit.setText(selected)
            self._run_discovery()

    def _run_discovery(self) -> None:
        dossier = self.folder_edit.text().strip()
        if not dossier:
            self.discovery_label.setText("Indiquez d'abord un dossier.")
            return
        try:
            found = self._vm.discover_project(dossier)
        except ProjectDiscoveryError as exc:
            self._discovery = None
            self.discovery_label.setText(str(exc))
            return
        self._discovery = found
        if not self.name_edit.text().strip() or \
                self.name_edit.text().strip() == Path(found.root_path).name:
            self.name_edit.setText(found.name)
        if not self.notes_edit.toPlainText().strip():
            self.notes_edit.setPlainText(found.description)
        if not self.tags_edit.text().strip():
            self.tags_edit.setText(", ".join(found.tags))
        lignes = [f"Dossier : {found.root_path}", f"Nom détecté : {found.name}"]
        if found.git_branch or found.git_commit:
            lignes.append(
                "Git : " + " · ".join(
                    x for x in (found.git_branch, (found.git_commit or "")[:8],
                                found.git_remote) if x
                )
            )
        else:
            lignes.append("Git : non détecté")
        lignes.append(f"Éléments inventoriés : {found.source_count}")
        lignes.append("Configuration de l'exécuteur : " +
                      (", ".join(found.config_candidates) if found.config_candidates
                       else "aucune, facultative"))
        if found.project_configs:
            lignes.append("Configurations du projet (non utilisées par l'exécuteur) : " +
                          ", ".join(found.project_configs))
        if found.tags:
            lignes.append("Étiquettes déduites : " + ", ".join(found.tags))
        lignes.extend(f"⚠ {avertissement}" for avertissement in found.warnings)
        self.discovery_label.setText("\n".join(lignes))

    def _on_save(self) -> None:
        a_un_emplacement = bool(self.folder_edit.text().strip()) or bool(
            self._existing and self._existing.config_path)
        if not self.name_edit.text().strip() or not a_un_emplacement:
            self.error_label.setText("Le nom du projet et le dossier sont obligatoires.")
            return
        self.error_label.setText("")
        self.accept()

    def get_values(self) -> dict[str, object]:
        tags = tuple(t.strip() for t in self.tags_edit.text().split(",") if t.strip())
        config_path = self._existing.config_path if self._existing else ""
        if not config_path and self._discovery and self._discovery.config_candidates:
            config_path = self._discovery.config_candidates[0]
        decouverte = self._discovery
        return {
            "name": self.name_edit.text().strip(),
            "kind": self.kind.currentData(),
            "root_path": self.folder_edit.text().strip(),
            "config_path": config_path,
            "tags": tags,
            "description": self.notes_edit.toPlainText().strip(),
            "git_branch": (decouverte.git_branch or "") if decouverte else "",
            "git_commit": (decouverte.git_commit or "") if decouverte else "",
            "git_remote": (decouverte.git_remote or "") if decouverte else "",
        }
