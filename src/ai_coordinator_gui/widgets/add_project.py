"""Ajouter un projet : importer un dossier existant, ou partir d'une idée."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..models import PROJECT_KINDS
from ..services.project_discovery import ProjectDiscoveryError
from ..services.project_store import ProjectStoreError
from ..theme import PALETTE
from ..viewmodels import CoordinatorViewModel
from ..workers import apart
from .dialogs import choose_project_scope
from .icons import pixmap

TITLES = {"": "Ajouter un projet", "importer": "Importer un projet existant", "creer": "Créer un nouveau projet"}


def _label(text: str = "", role: str = "") -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    if role:
        label.setProperty("role", role)
    return label


def synthesis(found) -> list[tuple[str, str]]:
    """Découverte technique, en mots simples. Ce n'est pas une analyse par une IA."""
    from method import PHASES, plural
    from orchestrator import detect_commands
    from workspace import traces

    technologies = [t for t in found.tags if t not in ("git", "configuration", "tests", "documentation")]
    git = (f"Suivi par Git, branche {found.git_branch}" if found.git_branch and found.git_branch != "HEAD" else
           "Suivi par Git") if found.git_commit else "Sans Git : facultatif"
    documents = found.description or "Aucune description trouvée"
    seen = traces(found.root_path)
    present = [label for key, label in PHASES if seen.get(key)]
    absent = [label for key, label in PHASES if not seen.get(key)]
    # La commande complète se lit et se modifie dans la proposition ; ici, seulement l'outil reconnu.
    tools = sorted({a for argv in detect_commands(found.root_path) for a in argv
                    if a in ("pytest", "unittest", "test", "cargo", "go")} - {"test"})
    foundations = ("Détectées : " + ", ".join(present) if present else "Aucune détectée") + (
        "\nRien trouvé : " + ", ".join(absent) if present and absent else "")
    return [("Technologies", ", ".join(technologies) or "Aucune reconnue"),
            ("Documents", documents + (" (dossier docs présent)" if "documentation" in found.tags else "")),
            ("Fondations, d'après les noms de fichiers", foundations),
            ("État", git + (", " + plural(found.source_count, "fichier suivi") if found.source_count else "")
             + (", tests présents" if "tests" in found.tags else ", aucun dossier de tests")
             + (f", outils détectés : {', '.join(tools)} (tests non exécutés)" if tools else "")),
            ("Limites", "\n".join([*(w[:1].upper() + w[1:] for w in found.warnings),
                                   "Lecture technique seulement : le contenu n'a pas été analysé par une IA."]))]


class Choice(QFrame):
    """Carte cliquable en entier ; son bouton reste accessible au clavier."""

    chosen = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("MissionCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if self.rect().contains(event.position().toPoint()):
            self.chosen.emit()


class AddProjectDialog(QDialog):
    """``action`` et ``idea`` disent quelle demande préparer ensuite ; rien n'est envoyé ici."""

    def __init__(self, viewmodel: CoordinatorViewModel, mode: str = "", parent=None) -> None:
        super().__init__(parent)
        self._vm, self._found = viewmodel, None
        self.action, self.idea = "", ""
        self._depuis_choix = not mode      # ouvert directement sur l'import ou la création : aucune étape précédente
        self.resize(720, 584)
        self.setMinimumSize(560, 560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        self.heading = _label("", "pageTitle")
        layout.addWidget(self.heading)
        self.pages = QStackedWidget()
        layout.addWidget(self.pages, 1)
        self._indexes = {"": self.pages.addWidget(self._choice_page()),
                         "importer": self.pages.addWidget(self._import_page()),
                         "creer": self.pages.addWidget(self._create_page())}
        self.error = _label()
        self.error.setStyleSheet(f"color: {PALETTE['status_alert']};")
        self.error.hide()
        layout.addWidget(self.error)
        foot = QHBoxLayout()
        self.back_btn = QPushButton("Retour")
        self.back_btn.clicked.connect(lambda: self.show_page(""))
        cancel = QPushButton("Annuler")
        cancel.clicked.connect(self.reject)
        self.save_btn = QPushButton("Ajouter sans analyser")
        self.save_btn.clicked.connect(lambda: self._import(""))
        self.analyse_btn = QPushButton("Analyser et ajouter")
        self.analyse_btn.setToolTip("Ajoute le projet et affiche sa structure documentaire, sans appel IA.")
        self.analyse_btn.clicked.connect(lambda: self._import("reprise"))
        self.create_btn = QPushButton("Créer et préparer les fondations")
        self.create_btn.clicked.connect(self._create)
        foot.addWidget(self.back_btn)
        foot.addStretch()
        for button in (cancel, self.save_btn, self.analyse_btn, self.create_btn):
            foot.addWidget(button)
        for button in (self.analyse_btn, self.create_btn):
            button.setObjectName("PrimaryButton")
        self.save_btn.setObjectName("GhostButton")
        for button in (self.back_btn, cancel, self.save_btn, self.analyse_btn, self.create_btn):
            button.setAutoDefault(False)
        layout.addLayout(foot)
        self.create_kind.currentIndexChanged.connect(self._creation_kind_changed)
        self.show_page(mode)

    def _creation_kind_changed(self, *_args) -> None:
        simple = self.create_kind.currentData() in ("artifact", "operation")
        self.create_btn.setText("Créer le projet" if simple else "Créer et préparer les fondations")

    def show_page(self, mode: str) -> None:
        self.mode = mode
        self.pages.setCurrentIndex(self._indexes[mode])
        self.heading.setText(TITLES[mode])
        self.setWindowTitle(TITLES[mode])
        self._say("")
        self.back_btn.setVisible(bool(mode) and self._depuis_choix)
        self.create_btn.setVisible(mode == "creer")
        for button in (self.save_btn, self.analyse_btn):
            button.setVisible(mode == "importer")
            button.setEnabled(self._found is not None)

    def _say(self, text: str) -> None:
        self.error.setText(text)
        self.error.setVisible(bool(text))

    # ------------------------------------------------------------------ pages

    def _choice_page(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(16)
        column.addWidget(_label("Choisissez votre point de départ.", "subtitle"))
        self.cards: dict[str, QPushButton] = {}
        for key, detail, text, action in (
                ("importer", "Reprendre un projet déjà commencé.",
                 "Lecture gratuite du dossier. Rien n'est modifié.", "Sélectionner un dossier"),
                ("creer", "Partir d'une idée ou d'un dossier vide.",
                 "Définir l'objectif et les fondations avant toute création.",
                 "Créer mon projet")):
            card = Choice()
            inside = QVBoxLayout(card)
            inside.setContentsMargins(16, 16, 16, 16)
            inside.setSpacing(12)
            line = QHBoxLayout()
            line.setSpacing(12)
            mark = QLabel()
            mark.setPixmap(pixmap(key, PALETTE["accent"], 28))
            names = QVBoxLayout()
            names.setSpacing(4)
            names.addWidget(_label(TITLES[key], "sectionTitle"))
            names.addWidget(_label(detail, "subtitle"))
            line.addWidget(mark)
            line.addLayout(names, 1)
            more = QLabel()
            more.setPixmap(pixmap("droite", PALETTE["text_primary"], 18))
            line.addWidget(more)
            inside.addLayout(line)
            rule = QFrame()
            rule.setObjectName("HairlineH")
            inside.addWidget(rule)
            inside.addWidget(_label(text))
            button = QPushButton(action)
            button.setObjectName("SoftButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setAutoDefault(False)
            inside.addWidget(button)
            card.chosen.connect(button.click)
            column.addWidget(card)
            self.cards[key] = button
        self.cards["importer"].clicked.connect(self._pick)
        self.cards["creer"].clicked.connect(lambda: self.show_page("creer"))
        column.addStretch()
        return page

    def _pick(self) -> None:
        """Le dossier d'abord ; sans choix, on reste sur les deux cartes."""
        folder = QFileDialog.getExistingDirectory(self, "Dossier du projet", str(Path.home()))
        if folder:
            self.import_folder.setText(str(Path(folder)))
            self.show_page("importer")
            self.discover()

    def _folder_row(self, column: QVBoxLayout, caption: str, handler) -> QLineEdit:
        column.addWidget(_label(caption, "sectionTitle"))
        row = QHBoxLayout()
        field = QLineEdit()
        field.setAccessibleName(caption)
        browse = QPushButton("Parcourir…")
        browse.setAutoDefault(False)

        def choose() -> None:
            folder = QFileDialog.getExistingDirectory(self, caption, field.text().strip() or str(Path.home()))
            if folder:
                field.setText(str(Path(folder)))
                handler()

        browse.clicked.connect(choose)
        row.addWidget(field, 1)
        row.addWidget(browse)
        column.addLayout(row)
        return field

    @staticmethod
    def _kind_field(column: QVBoxLayout) -> QComboBox:
        column.addWidget(_label("Type de résultat", "sectionTitle"))
        field = QComboBox()
        for key, title in PROJECT_KINDS.items():
            field.addItem(title, key)
        field.setAccessibleName("Type de résultat")
        column.addWidget(field)
        return field

    def _import_page(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        self.import_folder = self._folder_row(column, "Dossier du projet", self.discover)
        self.import_folder.editingFinished.connect(self.discover)
        column.addSpacing(8)
        column.addWidget(_label("Nom", "sectionTitle"))
        self.import_name = QLineEdit()
        self.import_name.setAccessibleName("Nom")
        self.import_name.setPlaceholderText("Proposé d'après le dossier, modifiable")
        column.addWidget(self.import_name)
        self.import_kind = self._kind_field(column)
        column.addSpacing(8)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.Shape.NoFrame)
        self.summary = QWidget()
        lines = QVBoxLayout(self.summary)
        lines.setContentsMargins(0, 0, 8, 0)
        lines.setSpacing(4)
        self.facts: list[QLabel] = []
        for caption in ("Technologies", "Documents", "Fondations, d'après les noms de fichiers", "État", "Limites"):
            lines.addWidget(_label(caption, "muted"))
            self.facts.append(_label())
            lines.addWidget(self.facts[-1])
            lines.addSpacing(8)
        lines.addStretch()
        self.summary.hide()
        zone.setWidget(self.summary)
        column.addWidget(zone, 1)
        return page

    def _create_page(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(8)
        column.addWidget(_label("Votre idée", "sectionTitle"))
        self.idea_edit = QPlainTextEdit()
        self.idea_edit.setAccessibleName("Votre idée")
        self.idea_edit.setPlaceholderText("Ce que le projet doit permettre, pour qui et pourquoi.")
        self.idea_edit.setTabChangesFocus(True)
        column.addWidget(self.idea_edit, 1)
        self.create_kind = self._kind_field(column)
        column.addSpacing(8)
        self.create_folder = self._folder_row(column, "Dossier vide, existant ou à créer", self._suggest_name)
        self.create_folder.editingFinished.connect(self._suggest_name)
        column.addSpacing(8)
        column.addWidget(_label("Nom", "sectionTitle"))
        self.create_name = QLineEdit()
        self.create_name.setAccessibleName("Nom")
        column.addWidget(self.create_name)
        column.addWidget(_label("Aucun modèle imposé. Git et GitHub restent facultatifs.", "muted"))
        return page

    # ---------------------------------------------------------------- actions

    def _suggest_name(self) -> None:
        if not self.create_name.text().strip():
            self.create_name.setText(Path(self.create_folder.text().strip()).name)

    def discover(self) -> None:
        folder = self.import_folder.text().strip()
        if self._found is not None and folder and Path(folder) == Path(self._found.root_path):
            return
        proposed = self._found.name if self._found else ""
        self._found = None
        self.summary.hide()
        for button in (self.save_btn, self.analyse_btn):
            button.setEnabled(False)
        if not folder:
            self._say("Indiquez un dossier de projet.")
            return
        chosen = choose_project_scope(self, folder)
        if chosen is None:
            self._say("Choisissez le périmètre avant d'ajouter le projet.")
            return
        folder = chosen

        def read() -> tuple:
            found = self._vm.discover_project(folder)
            return found, synthesis(found)

        try:
            self._found, lines = apart(read)   # plusieurs lectures Git : des secondes sur un grand projet
        except ProjectDiscoveryError as exc:
            self._say(str(exc))
        else:
            self._say("")
            self.import_folder.setText(self._found.root_path)
            if self.import_name.text().strip() in ("", proposed):
                self.import_name.setText(self._found.name)
            for fact, (_caption, text) in zip(self.facts, lines):
                fact.setText(text)
        self.summary.setVisible(self._found is not None)
        for button in (self.save_btn, self.analyse_btn):
            button.setEnabled(self._found is not None)

    def _known(self, folder: Path) -> bool:
        return any(p.root_path and Path(p.root_path) == folder for p in self._vm.list_projects())

    def _add(self, folder: Path, name: str, found=None, *, kind="unspecified", idea="") -> bool:
        if self._known(folder):
            self._say("Ce dossier est déjà dans vos projets.")
            return False
        try:
            self._vm.add_project(
                name=name, root_path=str(folder), description=found.description if found else idea, kind=kind,
                config_path=(found.config_candidates or ("",))[0] if found else "",
                tags=found.tags if found else (), git_branch=(found.git_branch or "") if found else "",
                git_commit=(found.git_commit or "") if found else "",
                git_remote=(found.git_remote or "") if found else "")
        except ProjectStoreError as exc:
            self._say(str(exc))
            return False
        return True

    def _import(self, action: str) -> None:
        self.discover()
        if self._found is None:
            return
        name = self.import_name.text().strip() or self._found.name
        if self._add(Path(self._found.root_path), name, self._found, kind=self.import_kind.currentData()):
            self.action = action
            self.accept()

    def _create(self) -> None:
        idea, text = self.idea_edit.toPlainText().strip(), self.create_folder.text().strip()
        if not idea or not text:
            self._say("Décrivez votre idée et indiquez un dossier.")
            return
        folder = Path(text).expanduser()
        if not folder.is_absolute():
            self._say("Indiquez le chemin complet du dossier.")
            return
        try:
            if folder.is_file() or folder.is_dir() and any(folder.iterdir()):
                self._say("Ce dossier n'est pas vide. Choisissez-en un autre, ou importez-le comme projet existant.")
                return
            if self._known(folder.resolve()):
                self._say("Ce dossier est déjà dans vos projets.")
                return
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self._say(f"Dossier inutilisable : {exc}")
            return
        kind = self.create_kind.currentData()
        if self._add(folder.resolve(), self.create_name.text().strip() or folder.name, kind=kind, idea=idea):
            self.action, self.idea = ("" if kind in ("artifact", "operation") else "fondations"), idea
            self.accept()
