"""Fenêtre de nettoyage local réversible, et éléments de tableau partagés."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QTabWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from ..theme import PALETTE
from ..widgets.pulse import beside
from ..workers import TaskRunner

DATA = Qt.ItemDataRole.UserRole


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

    def __init__(self, parent=None, *, scope_valid=None) -> None:
        super().__init__(parent)
        self._runner = TaskRunner(self)
        self.status = _label()
        self._scope_valid = scope_valid

    def _context_ok(self) -> bool:
        if self._scope_valid is None or self._scope_valid():
            return True
        self.status.setText("Le projet a changé. Aucune nouvelle action lancée. Fermez puis rouvrez l'outil pour le projet voulu.")
        return False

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


class PCDiagnosticDialog(_TaskDialog):
    """PC Optimizer, read-only and private. Never create a mission or send the report to an AI."""

    def __init__(self, scope: str, project_name: str = "", project_root: str = "", parent=None, *, scope_valid=None):
        super().__init__(parent, scope_valid=scope_valid)
        self._scope, self._report = scope, None
        self._folder = Path(project_root) if project_root and (Path(project_root) / "pcoptimizer").is_dir() else None
        self.setWindowTitle("Diagnostic PC · PC Optimizer")
        self.resize(820, 650)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.addWidget(_label("Diagnostic du PC", "pageTitle"))
        layout.addWidget(_label(("Résultat rattaché à : " + project_name if project_name else "Portée : globale, aucun projet associé") +
                                ". Les mesures concernent ce PC, pas seulement le dossier du projet."))
        layout.addWidget(_label("Lecture seule : aucun nettoyage, réglage, installation, envoi réseau ou appel IA. Les rapports restent privés sur ce PC."))
        line = QHBoxLayout()
        self.choose_btn = QPushButton("Choisir PC Optimizer")
        self.choose_btn.clicked.connect(self._choose)
        self.run_btn = QPushButton("Lancer un diagnostic")
        self.run_btn.setObjectName("PrimaryButton")
        self.run_btn.clicked.connect(self._launch)
        self.open_btn = QPushButton("Ouvrir le rapport local")
        self.open_btn.clicked.connect(self._open)
        line.addWidget(self.choose_btn)
        line.addWidget(self.run_btn)
        line.addWidget(self.open_btn)
        line.addStretch()
        layout.addLayout(line)
        self.source = _label(str(self._folder) if self._folder else "Outil non sélectionné. Choisissez son dossier local qualifié.")
        layout.addWidget(self.source)
        self.summary = _label("Aucune mesure disponible pour cette portée.", "sectionTitle")
        layout.addWidget(self.summary)
        self.tabs = QTabWidget()
        self.findings = QPlainTextEdit()
        self.findings.setReadOnly(True)
        self.domains = _tree(["Domaine", "État", "Limites"], [200, 125])
        self.blocked = QPlainTextEdit()
        self.blocked.setReadOnly(True)
        self.tabs.addTab(self.findings, "Constats et recommandations")
        self.tabs.addTab(self.domains, "Mesures par domaine")
        self.tabs.addTab(self.blocked, "Limites")
        layout.addWidget(self.tabs, 1)
        layout.addWidget(self.status)
        self.close_btn = QPushButton("Fermer")
        self.close_btn.clicked.connect(self.reject)
        layout.addWidget(self.close_btn, 0, Qt.AlignmentFlag.AlignRight)
        self._restore()

    def _restore(self):
        from pc_diagnostic import latest
        def shown(result):
            if result is not None:
                self._show_report(result, fresh=False)
            else:
                self.status.setText("Aucun diagnostic précédent pour cette portée.")
        self._run("Lecture du dernier rapport local…", lambda: latest(self._scope), shown)

    def _enable(self, enabled: bool) -> None:
        super()._enable(enabled)
        self.open_btn.setEnabled(enabled and self._report is not None)

    def _choose(self):
        from pc_diagnostic import qualified_package
        if not self._context_ok():
            return
        folder = QFileDialog.getExistingDirectory(self, "Dossier du PC Optimizer qualifié", str(self._folder or Path.home()))
        if not folder or not self._context_ok():
            return
        self._folder = None
        try:
            qualified_package(folder)
        except (OSError, ValueError):
            self.source.setText("Ce dossier n'est pas la version qualifiée. Aucun programme lancé.")
            return
        self._folder = Path(folder)
        self.source.setText(str(self._folder) + " · version qualifiée")

    def _launch(self):
        from pc_diagnostic import qualified_package, run_diagnostic
        if not self._context_ok():
            return
        if self._folder is None:
            self._choose()
        if self._folder is None or not self._context_ok():
            return
        folder, scope = self._folder, self._scope
        try:
            qualified_package(folder)
        except (OSError, ValueError):
            self.status.setText("Version de l'outil non qualifiée ou modifiée. Aucun diagnostic lancé.")
            return
        if QMessageBox.question(self, "Diagnostic du PC entier", "Lancer PC Optimizer en lecture seule sur ce PC ? "
                                "Les mesures locales peuvent contenir des informations sensibles ; elles ne seront ni envoyées ni intégrées à Git. "
                                "Aucun nettoyage ni changement système.",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        if not self._context_ok():
            return
        if self._folder != folder or self._scope != scope:
            self.status.setText("Dossier ou portée modifiée pendant la confirmation. Aucun diagnostic lancé.")
            return
        self._report = None
        self.summary.setText("Diagnostic en cours · aucun résultat frais pour le moment.")
        self.findings.clear()
        self.domains.clear()
        self.blocked.clear()
        self._run("Mesures locales en cours ; cela peut prendre plusieurs minutes.",
                  lambda: run_diagnostic(folder, scope), lambda report: self._show_report(report, fresh=True))

    def _show_report(self, report, *, fresh):
        from pc_diagnostic import STATUS, DOMAINS
        self._report = report
        state = "Diagnostic partiel" if report["partial"] else "Diagnostic terminé"
        self.summary.setText(f"{state} · {report['measured']}/{len(DOMAINS)} domaines mesurés · {len(report['findings'])} constats")
        self.status.setText(("Nouveau rapport" if fresh else "Dernier rapport local (pas une nouvelle mesure)") +
                            " · " + report["date"] + " · aucune modification effectuée")
        self.domains.clear()
        for domain in report["domains"]:
            self.domains.addTopLevelItem(QTreeWidgetItem([domain["title"], STATUS[domain["status"]], domain["reason"]]))
        findings = []
        for i, item in enumerate(report["findings"], 1):
            kind = "Fait mesuré" if item["nature"] == "fait_mesure" else "Hypothèse"
            notes = " · ".join(f"{k.capitalize()} : {v}" for k, v in item["notes"].items() if v)
            findings.append(f"{i}. {item['titre']} — {kind}\n{item['valeur']}\n{item['recommandation']}\n{notes}" +
                            (f"\nSource : {item['source']}" if item["source"] else "") +
                            (f"\nRaisonnement : {item['raisonnement']}" if item["raisonnement"] else ""))
        self.findings.setPlainText("\n\n".join(findings) or "Aucun constat sur les mesures disponibles. Cela ne prouve pas l'absence de problème.")
        self.blocked.setPlainText("\n\n".join(f"{b['domaine']} : {b['raison']}\n{b['solution']}" for b in report["blocked"]) or
                                  "Aucune analyse signalée comme bloquée dans ce rapport.")
        self.open_btn.setEnabled(True)

    def _open(self):
        if self._report:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._report["path"])))


class InspectionDialog(_TaskDialog):
    """Résultat d'un outil en lecture seule. Pas de cadrage ni de mission.
    L'inventaire est local ; l'analyse bornée suivante réutilise le banc d'audit."""
    def __init__(self, service, project_id, root, project_name, action_id, politique=None, parent=None, *,
                 scope_valid=None, operation=False):
        super().__init__(parent, scope_valid=scope_valid)
        from workspace import ACTIONS
        from ..workers import StoppableTaskController
        action = next(a for a in ACTIONS if a.id == action_id)
        self._service, self._project, self._root = service, project_id, root
        self._action, self._politique = action_id, politique
        self._operation = operation
        self._stop = StoppableTaskController()
        self.setWindowTitle(action.label)
        self.resize(820, 600)
        layout = QVBoxLayout(self)
        layout.addWidget(_label(action.label, "pageTitle"))
        layout.addWidget(_label(f"Projet · {project_name} · lecture seule", "subtitle"))
        descriptions = {
            "audit": "Acquis, périmètre couvert, risques et lacunes.",
            "code": "Fichiers prioritaires, défauts proposés et preuves.",
            "depot": "Branches et travaux non intégrés ; aucune fusion.",
            "optimiser": "Pistes d'amélioration, mesures et hypothèses non démontrées.",
            "documentation": "Documents, exactitude et écarts avec les sources.",
        }
        layout.addWidget(_label(descriptions[action_id], "subtitle"))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        box = QWidget()
        self.result = QVBoxLayout(box)
        self.result.setContentsMargins(0, 0, 0, 0)
        scroll.setWidget(box)
        layout.addWidget(scroll, 1)
        layout.addLayout(beside(self.status, self._runner), 0)
        row = QHBoxLayout()
        self.analyser = QPushButton("Analyser les sources (IA si nécessaire)")
        self.analyser.setToolTip("L'analyse réutilise les preuves disponibles et peut solliciter une IA autorisée selon la politique choisie.")
        self.analyser.setObjectName("PrimaryButton")
        self.analyser.setVisible(action_id != "depot")
        self.analyser.clicked.connect(lambda: self._lire(True))
        row.addWidget(self.analyser)
        self.arreter = QPushButton("Arrêter")
        self.arreter.clicked.connect(self._stop.request_stop)
        self.arreter.setEnabled(False)
        row.addWidget(self.arreter)
        row.addStretch()
        close = QPushButton("Fermer")
        close.clicked.connect(self.reject)
        row.addWidget(close)
        layout.addLayout(row)
        self._lire(False)

    def _enable(self, enabled):
        super()._enable(enabled)
        self.arreter.setEnabled(not enabled)

    def done(self, result):
        if self._runner.busy():
            self._stop.request_stop()
            self.status.setText("Arrêt demandé ; attente de la fin de la lecture.")
            return
        super().done(result)

    def _lire(self, analyse=False):
        if not self._context_ok():
            return
        event = self._stop.reset()
        self._run("Analyse des sources (lecture seule)…" if analyse else "Lecture locale des faits…",
                  lambda: self._service.lancer_action_directe(
                      self._project, self._root, self._action,
                      choix_gratuit=self._politique, analyse=analyse, cancel=event,
                      **({"operation": True} if self._operation else {})),
                  self._montre)

    def _montre(self, outcome):
        _, data = outcome
        from agents import redact_secrets
        from .scoping_view import sans_balises
        from ..widgets.facts import vider
        vider(self.result)
        def readable(value):
            return sans_balises(redact_secrets(str(value)))

        local = data.get("lecture_locale")
        if local:
            # Exposing an optional analysis for a dossier without a stable
            # revision would invite an action the service cannot execute.
            self.analyser.setVisible(self._action != "depot" and bool(local["revision"]))
            self.result.addWidget(_label("Constats en lecture seule", "sectionTitle"))
            for finding in local["sections"]:
                self.result.addWidget(_label(finding["titre"], "cardTitle"))
                self.result.addWidget(_label(readable(finding["texte"]), "subtitle"))
            self.result.addWidget(_label("Limites de la lecture", "cardTitle"))
            self.result.addWidget(_label(readable(local["limite"])))
            self.result.addWidget(_label("Prochaine action", "cardTitle"))
            self.result.addWidget(_label(readable(local["prochaine_action"]), "subtitle"))
            technical = {"Révision Git": local["revision"] or "non établie",
                         "Technologies détectées": local["technologies"] or ("non reconnues" if local["revision"] else "non lues"),
                         **data.get("faits", {})}
            toggle = QPushButton("Afficher les références et détails")
            detail_box = QWidget()
            detail_layout = QVBoxLayout(detail_box)
            detail_layout.setContentsMargins(0, 0, 0, 0)
            for key, value in technical.items():
                detail_layout.addWidget(_label(key, "cardTitle"))
                detail_layout.addWidget(_label(readable(value) or "Aucun élément relevé.", "subtitle"))
            detail_box.hide()

            def expand():
                detail_box.setVisible(detail_box.isHidden())
                toggle.setText("Afficher les références et détails" if detail_box.isHidden()
                               else "Masquer les références et détails")
            toggle.clicked.connect(expand)
            self.result.addWidget(toggle, 0, Qt.AlignmentFlag.AlignLeft)
            self.result.addWidget(detail_box)
        else:
            for key, value in data.get("faits", {}).items():
                self.result.addWidget(_label(key.removeprefix("faits mesurés : ").capitalize(), "cardTitle"))
                self.result.addWidget(_label(readable(value), "subtitle"))
        if detail := data.get("analyse"):
            self.result.addWidget(_label("Analyse des sources", "sectionTitle"))
            self.result.addWidget(_label(f"{detail['completed']} lots lus sur {detail['total']} · "
                                         f"{detail['deferred']} sources différées · {detail['excluded']} exclues", "subtitle"))
            self.result.addWidget(_label(f"IA : {data['agent']} · niveau {data['niveau']} · "
                                         f"{detail['calls']} appel(s) pour ce passage", "subtitle"))
            titres = {"findings": "Constats proposés", "risks": "Risques", "uncertainties": "Incertitudes"}
            for kind, title in titres.items():
                findings = [c for c in data.get("constats", []) if c["type"] == kind]
                self.result.addWidget(_label(title, "cardTitle"))
                if not findings:
                    self.result.addWidget(_label("Aucun signalé dans les lots analysés."))
                for c in findings:
                    self.result.addWidget(_label(sans_balises(redact_secrets(c["texte"])), "subtitle"))
                    self.result.addWidget(_label("Sources : " + " ; ".join(c["sources"])))
            self.analyser.setText("Continuer l'analyse (IA si nécessaire)" if detail["status"] != "complete"
                                  else "Actualiser l'analyse (IA si nécessaire)")
        self.result.addStretch()
        self.status.setText("Résultat de lecture disponible." if local and data.get("limite") == local["limite"]
                            else data.get("limite", "Résultat disponible."))


class CleanupDialog(_TaskDialog):
    """Rien n'est coché d'office ; rien n'est supprimé sans une seconde confirmation."""

    def __init__(self, service, root: str, parent=None, *, scope_valid=None, operation=False) -> None:
        super().__init__(parent, scope_valid=scope_valid)
        self._service, self._root, self._items = service, root, []
        self._operation = operation
        self.setWindowTitle("Nettoyage local")
        self.resize(980, 640)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(10)
        layout.addWidget(_label(f"Dossier du projet : {root}", "subtitle"))
        layout.addWidget(_label(
            "Cochez ce que vous voulez écarter du projet. Les éléments vont d'abord en quarantaine, "
            "d'où vous pouvez les restaurer. L'espace disque n'est libéré qu'à la suppression.", "subtitle"))
        if operation:
            layout.addWidget(_label("Sans dépôt Git, diagnostic limité sous Windows aux anciens caches Python reconnus "
                                    "dans le dossier sélectionné. Aucun fichier personnel ni doublon traité ; "
                                    "la suppression définitive de ces caches est interdite. "
                                    "Ne rien proposer ne signifie pas que le dossier est sain.", "subtitle"))
        self.unknown = QCheckBox("Afficher aussi les éléments à l'usage inconnu et les éléments protégés")
        if operation:
            self.unknown.setToolTip("Inventaire étendu seulement pour les dossiers suivis dans Git.")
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
        row.addLayout(beside(self.status, self._runner), 1)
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
        self.held.itemSelectionChanged.connect(self._sync_actions)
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
                  lambda: self._service.scan_local(self._root, **({"operation": True} if self._operation else {})), done)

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
            row.setToolTip(4, item["risk"])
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

    def _sync_actions(self) -> None:
        idle = not self._runner.busy()
        self.isolate_btn.setEnabled(idle and bool(self._chosen()))
        held = idle and bool(self.held.selectedItems())
        self.restore_btn.setEnabled(held)
        from cleanup import LOCAL_CACHE
        record = self.held.selectedItems()[0].data(0, DATA) if held else {}
        local_cache = record.get("mode") == LOCAL_CACHE
        self.delete_btn.setEnabled(held and not local_cache)
        self.delete_btn.setToolTip("Cache d’opération sans Git : restauration uniquement." if local_cache else "")

    def _enable(self, enabled: bool) -> None:
        super()._enable(enabled)
        if enabled:
            self._sync_actions()

    def _count(self) -> None:
        from workspace import size_text

        self._sync_actions()
        if self._runner.busy():
            return
        chosen = self._chosen()
        shown = self.found.topLevelItemCount()
        self.status.setText(
            f"{len(chosen)} sélectionné(s), {size_text(sum(i['size'] or 0 for i in chosen))}" if chosen
            else f"{shown} élément(s), rien de sélectionné" if shown else
            "Aucun élément proposé par cette lecture limitée ; ce n’est pas un bilan complet." if self._operation else
            "Rien à nettoyer sans risque.")

    def _isolate(self) -> None:
        from cleanup import CHECK

        if not self._context_ok():
            return
        chosen = self._chosen()
        if not chosen:
            return
        unknown = [i["name"] for i in chosen if i["category"] == CHECK]
        text = f"Déplacer {len(chosen)} élément(s) en quarantaine ?"
        if unknown:
            text += "\n\nLeur utilité est inconnue, le projet peut en dépendre :\n• " + "\n• ".join(unknown[:12])
        if QMessageBox.question(self, "Quarantaine", text,
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        if not self._context_ok():
            return
        if chosen != self._chosen():
            self.status.setText("Sélection modifiée pendant la confirmation. Aucun déplacement effectué.")
            return

        def done(result: object) -> None:
            moved, left = result
            note = f"{len(moved)} élément(s) en quarantaine."
            if left:
                note += " Laissé(s) en place : " + " ; ".join(f"{n} ({why})" for n, why in left[:4])
            self._show_held()
            self._scan(note)

        self._run("Nouvelle vérification puis déplacement…",
                  lambda: self._service.quarantine.isolate(self._root, chosen,
                      **({"operation": True} if self._operation else {})), done)

    def _show_held(self) -> None:
        from workspace import size_text

        self.held.clear()
        for record in self._service.quarantine.held(self._root):
            name = ("Branche " if record["kind"] == "branche" else "") + record["name"]
            row = QTreeWidgetItem([name, "—" if record["kind"] == "branche" else size_text(record["size"]),
                                   datetime.fromtimestamp(record["at"]).strftime("%d/%m/%Y %H:%M")])
            row.setData(0, DATA, record)
            self.held.addTopLevelItem(row)
        self._sync_actions()

    def _held_choice(self) -> dict | None:
        row = next(iter(self.held.selectedItems()), None)
        if row is None:
            self.status.setText("Sélectionnez d'abord un élément de la quarantaine.")
            return None
        return row.data(0, DATA)

    def _restore(self) -> None:
        if not self._context_ok():
            return
        record = self._held_choice()
        if record is not None:
            def done(_result: object) -> None:
                self._show_held()
                self._scan(f"« {record['name']} » est revenu à sa place.")

            self._run("Restauration…", lambda: self._service.quarantine.restore(record["id"]), done)

    def _delete(self) -> None:
        if not self._context_ok():
            return
        record = self._held_choice()
        from cleanup import LOCAL_CACHE
        if record is not None and record.get("mode") == LOCAL_CACHE:
            self.status.setText("Suppression définitive interdite pour ce cache. Vous pouvez le restaurer.")
            return
        if record is None or QMessageBox.warning(
                self, "Suppression définitive",
                f"Supprimer définitivement « {record['name']} » ? Il ne pourra plus être récupéré.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel) != QMessageBox.StandardButton.Yes:
            return
        if not self._context_ok():
            return
        if record != self._held_choice():
            self.status.setText("Sélection modifiée pendant la confirmation. Aucun élément supprimé.")
            return

        def done(_result: object) -> None:
            self._show_held()
            self.status.setText(f"« {record['name']} » a été supprimé.")

        self._run("Suppression…", lambda: self._service.quarantine.delete(record["id"]), done)
