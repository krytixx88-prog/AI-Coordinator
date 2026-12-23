"""Consultation du catalogue et de la veille."""

import json
from veille import resume
import os
from pathlib import Path
from PySide6.QtCore import QThread, Slot
from ..workers import TaskWorker

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem,
    QAbstractItemView, QHeaderView, QPlainTextEdit,
)


class CatalogView(QWidget):
    def __init__(self, descriptor):
        super().__init__()
        self.catalogue = None
        self.tools = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)

        header = QHBoxLayout()
        title = QLabel(descriptor.title)
        title.setProperty("role", "pageTitle")
        header.addWidget(title)
        header.addStretch()

        refresh = QPushButton("Actualiser")
        refresh.setObjectName("GhostButton")
        refresh.clicked.connect(self.refresh)
        header.addWidget(refresh)
        self.collect_thread = None
        self.collect_worker = None
        self.collect_button = QPushButton("Lancer la veille")
        self.collect_button.clicked.connect(self.start_collection)
        header.addWidget(self.collect_button)
        layout.addLayout(header)

        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Outil", "Usage", "Statut", "Licence", "Version"]
        )
        self.table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self.table.itemSelectionChanged.connect(self.show_details)
        layout.addWidget(self.table, 2)

        label = QLabel("DETAILS ET EVALUATIONS")
        label.setProperty("role", "eyebrow")
        layout.addWidget(label)

        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        layout.addWidget(self.details, 1)

        label = QLabel("DERNIERE COLLECTE")
        label.setProperty("role", "eyebrow")
        layout.addWidget(label)

        self.watch = QPlainTextEdit()
        self.watch.setReadOnly(True)
        layout.addWidget(self.watch, 1)

        self.refresh()

    def refresh(self):
        self.catalogue = None
        self.tools = []
        self.table.setRowCount(0)
        self.details.clear()
        self.watch.clear()

        path = Path(os.environ.get(
            "AI_COORDINATOR_CATALOGUE",
            str(Path.home() / ".ai-coordinator" / "catalogue.db")
        ))

        if not path.is_file():
            self.status.setText("Catalogue non initialise.")
            return

        try:
            from ..services.catalog_reader import CatalogReader
            catalogue = CatalogReader(path)
            tools = catalogue.lister()
            report = catalogue.derniere_collecte()

            self.catalogue = catalogue
            self.tools = tools
            self.table.setRowCount(len(tools))

            for row, tool in enumerate(tools):
                for col, key in enumerate((
                    "nom", "usage", "statut",
                    "licence", "version_observee"
                )):
                    value = tool.get(key)
                    self.table.setItem(row, col, QTableWidgetItem(
                        str(value) if value is not None else "Non renseigne"
                    ))

            self.status.setText(f"{len(tools)} outils enregistres")
            self.watch.setPlainText(
                resume(report['resume'])
                if report else "Aucune collecte enregistree."
            )

        except Exception as exc:
            self.catalogue = None
            self.tools = []
            self.table.setRowCount(0)
            self.status.setText(
                f"Catalogue indisponible : {type(exc).__name__}"
            )

    def show_details(self):
        row = self.table.currentRow()
        if self.catalogue is None or not 0 <= row < len(self.tools):
            self.details.clear()
            return

        tool = self.tools[row]
        try:
            data = {
                "outil": tool,
                "evaluations": self.catalogue.evaluations(tool["id"]),
                "historique": self.catalogue.historique(tool["id"]),
            }
            self.details.setPlainText(
                self.format_details(data)
            )
        except Exception as exc:
            self.details.setPlainText(
                f"Lecture impossible : {type(exc).__name__}"
            )

    @staticmethod
    def format_details(data):
        tool = data["outil"]
        fields = (
            ("Nom", "nom"),
            ("Usage", "usage"),
            ("Source", "url_canonique"),
            ("Statut", "statut"),
            ("Licence", "licence"),
            ("Version observee", "version_observee"),
            ("Version installee", "version_installee"),
            ("Compatibilite Windows", "compatible_windows"),
            ("Couts", "couts"),
            ("Derniere verification", "date_verification"),
            ("Justification", "justification"),
        )
        lines = []
        for label, key in fields:
            value = tool.get(key)
            if value is None:
                value = "Non renseigne"
            lines.append(f"{label} : {value}")

        lines.extend(["", "EVALUATIONS"])
        for criterion, entry in data["evaluations"].items():
            lines.append(
                f"{criterion} : {entry.get('note')} - "
                f"{entry.get('justification') or ''}"
            )
        if not data["evaluations"]:
            lines.append("Aucune evaluation.")

        lines.extend(["", "HISTORIQUE"])
        for entry in data["historique"]:
            lines.append(json.dumps(entry, ensure_ascii=False))
        if not data["historique"]:
            lines.append("Aucun changement enregistre.")

        return "\n".join(lines)


    def collection_running(self):
        return self.collect_thread is not None

    @Slot()
    def start_collection(self):
        if self.collection_running():
            return

        path = Path(os.environ.get(
            "AI_COORDINATOR_CATALOGUE",
            str(Path.home() / ".ai-coordinator" / "catalogue.db")
        ))
        if not path.is_file():
            self.status.setText("Catalogue non initialise.")
            return

        def collect():
            from catalogue import Catalogue
            from veille import ClientGitHub, collecter
            catalogue = Catalogue(path)
            return collecter(
                catalogue,
                ClientGitHub(catalogue, max_requetes=30),
                decouverte=False,
                appliquer=False
            )

        self.collect_button.setEnabled(False)
        self.status.setText("Collecte en cours...")
        self.collect_thread = QThread(self)
        self.collect_worker = TaskWorker(collect)
        self.collect_worker.moveToThread(self.collect_thread)
        self.collect_thread.started.connect(self.collect_worker.run)
        self.collect_worker.finished.connect(self.collection_finished)
        self.collect_worker.failed.connect(self.collection_failed)
        self.collect_worker.finished.connect(self.collect_thread.quit)
        self.collect_worker.failed.connect(self.collect_thread.quit)
        self.collect_thread.finished.connect(self.collect_worker.deleteLater)
        self.collect_thread.finished.connect(self.collection_cleanup)
        self.collect_thread.start()

    @Slot(object)
    def collection_finished(self, report):
        self.refresh()
        self.status.setText(
            f"Collecte terminee : {len(report.get('erreurs', []))} erreur(s)."
        )

    @Slot(str)
    def collection_failed(self, error):
        self.status.setText("Echec de la collecte.")

    @Slot()
    def collection_cleanup(self):
        self.collect_thread.deleteLater()
        self.collect_thread = None
        self.collect_worker = None
        self.collect_button.setEnabled(True)