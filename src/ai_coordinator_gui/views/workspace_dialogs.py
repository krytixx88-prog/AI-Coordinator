"""Deux fenêtres de l'espace projet : nettoyage local réversible et choix des outils."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from ..theme import PALETTE
from ..workers import TaskRunner

DATA = Qt.ItemDataRole.UserRole
TOOL_STATES = {"valide": "Validé", "rejete": "Refusé", "candidat": "À décider", "evalue": "À décider"}
CRITERIA = {"licence": "Licence", "maintenance": "Maintenance", "securite": "Sécurité", "cout": "Coût",
            "compatibilite": "Compatibilité"}


def _label(text: str = "", role: str = "muted") -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setProperty("role", role)
    return label


def _tree(headers: list[str], widths: list[int]) -> QTreeWidget:
    tree = QTreeWidget()
    tree.setHeaderLabels(headers)
    tree.setRootIsDecorated(False)
    tree.setAlternatingRowColors(False)
    tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    tree.header().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    tree.header().setStretchLastSection(True)
    for column, width in enumerate(widths):
        tree.setColumnWidth(column, width)
    tree.setStyleSheet(
        f"QTreeWidget {{ background: {PALETTE['bg_input']}; border: 1px solid {PALETTE['border_strong']};"
        f" color: {PALETTE['text_primary']}; }}"
        f"QTreeWidget::item {{ padding: 5px 2px; }}"
        f"QHeaderView::section {{ background: {PALETTE['bg_elevated']}; color: {PALETTE['text_secondary']};"
        " border: none; padding: 6px; }")
    return tree


class _TaskDialog(QDialog):
    """Fenêtre dont les lectures longues ne bloquent pas l'interface."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._runner = TaskRunner(self)
        self.status = _label()

    def _run(self, activity: str, work, done) -> None:
        def failed(message: str) -> None:
            self._enable(True)
            self.status.setText(message)

        def finished(result: object) -> None:
            self._enable(True)
            done(result)

        if self._runner.start(work, finished, failed):
            self.status.setText(activity)
            self._enable(False)

    def _enable(self, enabled: bool) -> None:
        for button in self.findChildren(QPushButton):
            button.setEnabled(enabled)

    def done(self, result: int) -> None:  # type: ignore[override]
        if self._runner.busy():
            self.status.setText("Une opération se termine : patientez un instant.")
            return
        super().done(result)


class CleanupDialog(_TaskDialog):
    """Rien n'est coché d'office ; rien n'est supprimé sans une seconde confirmation."""

    def __init__(self, service, root: str, parent=None) -> None:
        super().__init__(parent)
        self._service, self._root, self._items = service, root, []
        self.setWindowTitle("Nettoyage local")
        self.resize(980, 640)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(10)
        layout.addWidget(_label(
            "Cochez ce que vous voulez écarter du projet. Les éléments vont d'abord en quarantaine, "
            "d'où vous pouvez les restaurer. L'espace disque n'est libéré qu'à la suppression.", "subtitle"))
        self.unknown = QCheckBox("Afficher aussi les éléments à l'usage inconnu et les éléments protégés")
        self.unknown.toggled.connect(self._show)
        layout.addWidget(self.unknown)
        self.found = _tree(["Élément", "Taille", "Modifié", "Nature", "Risque"], [330, 80, 90, 290])
        self.found.itemChanged.connect(lambda *_: self._count())
        layout.addWidget(self.found, 3)
        row = QHBoxLayout()
        self.isolate_btn = QPushButton("Mettre en quarantaine")
        self.isolate_btn.setObjectName("PrimaryButton")
        self.isolate_btn.clicked.connect(self._isolate)
        row.addWidget(self.isolate_btn)
        row.addWidget(self.status, 1)
        layout.addLayout(row)
        layout.addWidget(_label("En quarantaine", "sectionTitle"))
        self.held = _tree(["Élément", "Taille", "Depuis"], [520, 90])
        layout.addWidget(self.held, 2)
        row = QHBoxLayout()
        self.restore_btn = QPushButton("Restaurer")
        self.restore_btn.clicked.connect(self._restore)
        self.delete_btn = QPushButton("Supprimer définitivement")
        self.delete_btn.setObjectName("DangerButton")
        self.delete_btn.clicked.connect(self._delete)
        close = QPushButton("Fermer")
        close.clicked.connect(self.reject)
        for button in (self.restore_btn, self.delete_btn):
            row.addWidget(button)
        row.addStretch()
        row.addWidget(close)
        layout.addLayout(row)
        self._show_held()
        self._scan()

    def _scan(self, note: str = "") -> None:
        def done(items: object) -> None:
            self._items = items
            self._show()
            if note:
                self.status.setText(note)

        self._run("Lecture du dossier, sans rien modifier…",
                  lambda: self._service.scan_local(self._root), done)

    def _show(self, *_args) -> None:
        from cleanup import PROTECTED, REBUILD
        from workspace import size_text

        self.found.blockSignals(True)
        self.found.clear()
        for item in self._items:
            if item["category"] != REBUILD and not self.unknown.isChecked():
                continue
            when = datetime.fromtimestamp(item["mtime"]).strftime("%d/%m/%Y") if item["mtime"] else "—"
            name = ("Branche " if item["kind"] == "branche" else "") + item["name"]
            size = "—" if item["kind"] == "branche" else size_text(item["size"])
            row = QTreeWidgetItem([name, size, when, item["use"], item["risk"]])
            row.setData(0, DATA, item)
            row.setToolTip(0, name)
            row.setToolTip(3, item["use"])
            if item["category"] == PROTECTED:
                row.setFlags(Qt.ItemFlag.NoItemFlags)
            else:
                row.setFlags(row.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                row.setCheckState(0, Qt.CheckState.Unchecked)
            self.found.addTopLevelItem(row)
        self.found.blockSignals(False)
        self._count()

    def _chosen(self) -> list[dict]:
        rows = [self.found.topLevelItem(i) for i in range(self.found.topLevelItemCount())]
        return [r.data(0, DATA) for r in rows if r.data(0, Qt.ItemDataRole.CheckStateRole) is not None
                and r.checkState(0) == Qt.CheckState.Checked]

    def _count(self) -> None:
        from workspace import size_text

        chosen = self._chosen()
        self.isolate_btn.setEnabled(bool(chosen))
        shown = self.found.topLevelItemCount()
        self.status.setText(
            f"{len(chosen)} sélectionné(s), {size_text(sum(i['size'] or 0 for i in chosen))}" if chosen
            else f"{shown} élément(s), rien de sélectionné" if shown else "Rien à nettoyer sans risque.")

    def _isolate(self) -> None:
        from cleanup import CHECK

        chosen = self._chosen()
        unknown = [i["name"] for i in chosen if i["category"] == CHECK]
        text = f"Déplacer {len(chosen)} élément(s) en quarantaine ?"
        if unknown:
            text += "\n\nLeur utilité est inconnue, le projet peut en dépendre :\n• " + "\n• ".join(unknown[:12])
        if QMessageBox.question(self, "Quarantaine", text) != QMessageBox.StandardButton.Yes:
            return

        def done(result: object) -> None:
            moved, left = result
            note = f"{len(moved)} élément(s) en quarantaine."
            if left:
                note += " Laissé(s) en place : " + " ; ".join(f"{n} ({why})" for n, why in left[:4])
            self._show_held()
            self._scan(note)

        self._run("Nouvelle vérification puis déplacement…",
                  lambda: self._service.quarantine.isolate(self._root, chosen), done)

    def _show_held(self) -> None:
        from workspace import size_text

        self.held.clear()
        for record in self._service.quarantine.held(self._root):
            name = ("Branche " if record["kind"] == "branche" else "") + record["name"]
            row = QTreeWidgetItem([name, "—" if record["kind"] == "branche" else size_text(record["size"]),
                                   datetime.fromtimestamp(record["at"]).strftime("%d/%m/%Y %H:%M")])
            row.setData(0, DATA, record)
            self.held.addTopLevelItem(row)

    def _held_choice(self) -> dict | None:
        row = self.held.currentItem()
        if row is None:
            self.status.setText("Sélectionnez d'abord un élément de la quarantaine.")
            return None
        return row.data(0, DATA)

    def _restore(self) -> None:
        record = self._held_choice()
        if record is not None:
            def done(_result: object) -> None:
                self._show_held()
                self._scan(f"« {record['name']} » est revenu à sa place.")

            self._run("Restauration…", lambda: self._service.quarantine.restore(record["id"]), done)

    def _delete(self) -> None:
        record = self._held_choice()
        if record is None or QMessageBox.warning(
                self, "Suppression définitive",
                f"Supprimer définitivement « {record['name']} » ? Il ne pourra plus être récupéré.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Yes:
            return

        def done(_result: object) -> None:
            self._show_held()
            self.status.setText(f"« {record['name']} » a été supprimé.")

        self._run("Suppression…", lambda: self._service.quarantine.delete(record["id"]), done)


class ToolsDialog(QDialog):
    """Décisions sur les outils : elles s'imposent ensuite au coordinateur et aux missions."""

    def __init__(self, service, project_id: str, root: str, parent=None) -> None:
        super().__init__(parent)
        self._service, self._project, self._root = service, project_id, root
        self.setWindowTitle("Outils du projet")
        self.resize(900, 600)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(10)
        layout.addWidget(_label(
            "Un outil validé et présent sur ce poste est lancé pendant les missions. Un outil refusé "
            "n'est plus jamais proposé ni ajouté. Valider n'installe rien.", "subtitle"))
        self.tree = _tree(["Outil", "Décision", "Sur ce poste", "Usage"], [220, 100, 110])
        self.tree.currentItemChanged.connect(lambda *_: self._details())
        layout.addWidget(self.tree, 2)
        self.details = _label("", "")
        self.details.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.details.setMinimumHeight(150)
        self.details.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(self.details, 1)
        row = QHBoxLayout()
        self.buttons: dict[str, QPushButton] = {}
        for key, text in (("candidat", "Ajouter au catalogue"), ("valide", "Valider"), ("rejete", "Refuser")):
            button = QPushButton(text)
            button.clicked.connect(lambda _checked=False, k=key: self._decide(k))
            row.addWidget(button)
            self.buttons[key] = button
        row.addStretch()
        close = QPushButton("Fermer")
        close.clicked.connect(self.reject)
        row.addWidget(close)
        layout.addLayout(row)
        self.refresh()

    def refresh(self) -> None:
        self.tree.clear()
        report = self._service.last_search(self._project) or {"candidats": []}
        for found in report["candidats"]:
            self._add([found["nom"], "Trouvé", "Non", found["usage"]], {**found, "nouveau": True})
        for tool in self._service.tools(self._project, self._root):
            self._add([tool["nom"], TOOL_STATES[tool["decision_utilisateur"]],
                       "Oui" if tool["present"] else "Non", tool["usage"] or ""], tool)
        self.tree.setCurrentItem(self.tree.topLevelItem(0))
        self._details()

    def _add(self, texts: list[str], data: dict) -> None:
        row = QTreeWidgetItem(texts)
        row.setData(0, DATA, data)
        row.setToolTip(3, texts[3])
        self.tree.addTopLevelItem(row)

    def _current(self) -> dict | None:
        row = self.tree.currentItem()
        return row.data(0, DATA) if row else None

    def _details(self) -> None:
        tool = self._current()
        for key, button in self.buttons.items():
            button.setEnabled(tool is not None)
            button.setVisible(key != "candidat" or bool(tool and tool.get("nouveau")))
        if tool is None:
            self.details.setText("Aucun outil connu pour ce projet.")
            return
        lines = [tool["url"]]
        if tool.get("nouveau"):
            for key, value in (tool.get("evaluation") or {}).items():
                note = "note inconnue" if value["note"] is None else f"{value['note']}/5"
                lines.append(f"{CRITERIA.get(key, key)} : {value['justification']} ({note})")
        else:
            windows = {True: "oui", False: "non", 1: "oui", 0: "non"}.get(tool["compatible_windows"], "inconnu")
            lines += [f"Licence : {tool['licence'] or 'inconnue'}", f"Coût : {tool['couts'] or 'inconnu'}",
                      f"Compatible Windows : {windows}", f"Raison : {tool['raison'] or '—'}"]
        self.details.setText("\n".join(lines))

    def _decide(self, decision: str) -> None:
        tool = self._current()
        reason = "Ajouté depuis la recherche"
        if decision != "candidat":
            reason, ok = QInputDialog.getText(
                self, "Valider l'outil" if decision == "valide" else "Refuser l'outil",
                f"Pourquoi ? Votre raison sera donnée au coordinateur ({tool['nom']}).")
            if not ok:
                return
            reason = reason.strip() or "Décision de l'utilisateur, sans précision"
        try:
            self._service.decide_tool(self._project, tool["url"], decision, reason)
        except ValueError as exc:
            QMessageBox.warning(self, "Décision impossible", str(exc))
        self.refresh()
