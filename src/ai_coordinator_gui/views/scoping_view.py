"""Vue Cadrage et missions V0.3, raccordée aux moteurs existants.

Le brouillon du projet actif est relu, les sources réelles sont lues par
``framing_sources``, le cadrage est produit par ``framing.analyze`` avec le
fournisseur IA existant, dans un fil d'exécution séparé. Une mission n'est
créée qu'après une approbation explicite du joueur.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..viewmodels import CoordinatorViewModel
from ..widgets.collapsible_panel import CollapsibleTechPanel
from ..workers import TaskWorker

DECISIONS = {"approved": "Approuvé", "rejected": "Rejeté", "correction": "Correction demandée"}


class ScopingView(QWidget):
    """Parcours Cadrage : intention → sources → cadrage → décision → missions."""

    def __init__(self, viewmodel: CoordinatorViewModel) -> None:
        super().__init__()
        self._vm = viewmodel
        self._projet = None
        self._cadrages: list[dict] = []
        self._sources: dict | None = None
        self._manquantes: list = []
        self._thread: QThread | None = None
        self._worker: TaskWorker | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(14)

        entete = QHBoxLayout()
        titre = QLabel("Cadrage et missions")
        titre.setProperty("role", "pageTitle")
        sous_titre = QLabel(
            "Lisez les sources du projet, générez un cadrage, décidez, puis créez "
            "les missions explicitement."
        )
        sous_titre.setProperty("role", "subtitle")
        sous_titre.setWordWrap(True)
        col = QVBoxLayout()
        col.setSpacing(4)
        col.addWidget(titre)
        col.addWidget(sous_titre)
        entete.addLayout(col)
        entete.addStretch()
        layout.addLayout(entete)

        self.projet_label = QLabel("Aucun projet actif.")
        self.projet_label.setProperty("role", "sectionTitle")
        self.projet_label.setWordWrap(True)
        layout.addWidget(self.projet_label)

        self.idee_edit = QPlainTextEdit()
        self.idee_edit.setPlaceholderText(
            "Décrivez l'intention : elle est enregistrée comme brouillon du projet."
        )
        self.idee_edit.setFixedHeight(82)
        layout.addWidget(self.idee_edit)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.brouillon_btn = QPushButton("Enregistrer le brouillon")
        self.brouillon_btn.clicked.connect(self._enregistrer_brouillon)
        self.sources_btn = QPushButton("Lire les sources")
        self.sources_btn.clicked.connect(self._lire_sources)
        self.generer_btn = QPushButton("Générer le cadrage")
        self.generer_btn.setObjectName("PrimaryButton")
        self.generer_btn.clicked.connect(self._generer)
        for bouton in (self.brouillon_btn, self.sources_btn, self.generer_btn):
            bouton.setCursor(Qt.CursorShape.PointingHandCursor)
            actions.addWidget(bouton)
        actions.addStretch()
        layout.addLayout(actions)

        self.activite_label = QLabel("")
        self.activite_label.setProperty("role", "muted")
        self.activite_label.setWordWrap(True)
        layout.addWidget(self.activite_label)

        self.erreur_label = QLabel("")
        self.erreur_label.setStyleSheet("color: #F97C7C; font-size: 12px;")
        self.erreur_label.setWordWrap(True)
        layout.addWidget(self.erreur_label)

        self.historique_combo = QComboBox()
        self.historique_combo.currentIndexChanged.connect(self._afficher_selection)
        layout.addWidget(self.historique_combo)

        self.decisions_btn = QHBoxLayout()
        self.decisions_btn.setSpacing(8)
        self.raison_edit = QLineEdit()
        self.raison_edit.setPlaceholderText("Raison de la décision (obligatoire)")
        self.approuver_btn = QPushButton("Approuver")
        self.approuver_btn.clicked.connect(lambda: self._decider("approved"))
        self.rejeter_btn = QPushButton("Rejeter")
        self.rejeter_btn.setObjectName("DangerButton")
        self.rejeter_btn.clicked.connect(lambda: self._decider("rejected"))
        self.correction_btn = QPushButton("Demander une correction")
        self.correction_btn.clicked.connect(lambda: self._decider("correction"))
        self.missions_btn = QPushButton("Créer les missions")
        self.missions_btn.clicked.connect(self._creer_missions)
        for bouton in (self.approuver_btn, self.rejeter_btn,
                       self.correction_btn, self.missions_btn):
            bouton.setCursor(Qt.CursorShape.PointingHandCursor)
        self.decisions_btn.addWidget(self.raison_edit, 1)
        self.decisions_btn.addWidget(self.approuver_btn)
        self.decisions_btn.addWidget(self.rejeter_btn)
        self.decisions_btn.addWidget(self.correction_btn)
        self.decisions_btn.addWidget(self.missions_btn)
        layout.addLayout(self.decisions_btn)

        self.missions_label = QLabel("")
        self.missions_label.setProperty("role", "muted")
        self.missions_label.setWordWrap(True)
        layout.addWidget(self.missions_label)

        zone = QScrollArea()
        zone.setWidgetResizable(True)
        contenu = QWidget()
        self._contenu_layout = QVBoxLayout(contenu)
        self._contenu_layout.setSpacing(10)
        self._sections: dict[str, QLabel] = {}
        for cle, titre_section in (
            ("objective", "Objectif"),
            ("requirements", "Exigences"),
            ("risks", "Risques"),
            ("questions", "Questions ouvertes"),
            ("sources", "Sources citées"),
            ("acceptance", "Critères de validation"),
        ):
            label_titre = QLabel(titre_section)
            label_titre.setProperty("role", "sectionTitle")
            self._contenu_layout.addWidget(label_titre)
            label = QLabel("")
            label.setWordWrap(True)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self._sections[cle] = label
            self._contenu_layout.addWidget(label)
        self.details_panel = CollapsibleTechPanel("Détails du cadrage")
        self._contenu_layout.addWidget(self.details_panel)
        self._contenu_layout.addStretch()
        zone.setWidget(contenu)
        layout.addWidget(zone, 1)

        self._charger_projet()

    # ------------------------------------------------------------- affichage

    def _charger_projet(self) -> None:
        self._projet = self._vm.get_active_project()
        if self._projet is None:
            self.projet_label.setText("Aucun projet actif : en ajoutez un dans Projets.")
            self._actifs(False)
            return
        dossier = self._projet.root_path or self._projet.location or "dossier inconnu"
        self.projet_label.setText(f"Projet actif : {self._projet.name} · {dossier}")
        self.idee_edit.setPlainText(
            self._vm.project_store.get_intent_draft(self._projet.project_id))
        self._recharger_historique()

    def _actifs(self, actif: bool) -> None:
        for bouton in (self.brouillon_btn, self.sources_btn, self.generer_btn):
            bouton.setEnabled(actif)
        if actif:
            self._maj_boutons()
        else:
            for bouton in (self.approuver_btn, self.rejeter_btn,
                           self.correction_btn, self.missions_btn):
                bouton.setEnabled(False)

    def _maj_boutons(self) -> None:
        cadrage = self._selection()
        libre = cadrage is not None and not cadrage.get("decision")
        for bouton in (self.approuver_btn, self.rejeter_btn, self.correction_btn):
            bouton.setEnabled(libre)
        self.missions_btn.setEnabled(
            cadrage is not None and cadrage.get("decision") == "approved")

    def _selection(self) -> dict | None:
        index = self.historique_combo.currentIndex()
        if 0 <= index < len(self._cadrages):
            return self._cadrages[index]
        return None

    def _recharger_historique(self) -> None:
        if self._projet is None:
            return
        self._cadrages = list(self._vm.cadrages(self._projet.project_id))
        self.historique_combo.blockSignals(True)
        self.historique_combo.clear()
        for cadrage in self._cadrages:
            decision = DECISIONS.get(cadrage.get("decision") or "", "brouillon")
            self.historique_combo.addItem(
                f"{cadrage['id'][:8]} · {decision} · {cadrage.get('created_at', '')}")
        self.historique_combo.blockSignals(False)
        if self._cadrages:
            self.historique_combo.setCurrentIndex(len(self._cadrages) - 1)
        self._afficher_selection()

    def _afficher_selection(self) -> None:
        self._maj_boutons()
        cadrage = self._selection()
        if cadrage is None:
            for label in self._sections.values():
                label.setText("")
            self.details_panel.set_entries({})
            return
        payload = cadrage.get("payload") or {}
        for cle, label in self._sections.items():
            valeur = payload.get(cle)
            if isinstance(valeur, str):
                texte = valeur
            else:
                texte = "\n".join(f"• {v}" for v in valeur or []) or "Aucun."
            label.setText(texte)
        details = {nom: "\n".join(f"• {v}" for v in payload.get(cle) or []) or "Aucun."
                   for nom, cle in (("Hypothèses", "assumptions"),
                                    ("Exclusions", "exclusions"),
                                    ("Dépendances", "dependencies"),
                                    ("Lots proposés", "lots"),
                                    ("Sources manquantes", "missing_sources"))}
        if cadrage.get("decision"):
            details["Décision"] = (
                f"{DECISIONS.get(cadrage['decision'], cadrage['decision'])}"
                f" par {cadrage.get('actor', '?')} : {cadrage.get('reason', '')}")
        self.details_panel.set_entries(details)

    # --------------------------------------------------------------- actions

    def _enregistrer_brouillon(self) -> None:
        if self._projet is None:
            return
        self._vm.save_intent_draft(self._projet.project_id,
                                   self.idee_edit.toPlainText())
        self.activite_label.setText("Brouillon enregistré localement.")

    def _run_task(self, fn, on_done) -> None:
        if self._thread is not None and self._thread.isRunning():
            self._erreur("Un calcul est déjà en cours.")
            return
        self.erreur_label.setText("")
        self._actifs(False)
        self.activite_label.setText("Calcul en cours…")
        self._thread = QThread(self)
        self._worker = TaskWorker(fn)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(on_done)
        self._worker.failed.connect(self._erreur)
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        # Vider les références avant la destruction de l'objet C++.
        self._thread.finished.connect(self._thread_termine)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.start()

    def _thread_termine(self) -> None:
        self._thread = None
        self._worker = None

    def _erreur(self, message: str) -> None:
        self.erreur_label.setText(message)
        self.activite_label.setText("")
        self._actifs(self._projet is not None)

    def _lire_sources(self) -> None:
        if self._projet is None:
            return
        project_id = self._projet.project_id

        def tache():
            return self._vm.sources_cadrage(project_id)

        def termine(resultat):
            self._sources, self._manquantes = resultat
            self.activite_label.setText(
                f"{len(self._sources)} source(s) lue(s), "
                f"{len(self._manquantes)} manquante(s).")
            self._actifs(True)

        self._run_task(tache, termine)

    def _generer(self) -> None:
        if self._projet is None:
            return
        idee = self.idee_edit.toPlainText().strip()
        if not idee:
            self._erreur("Décrivez d'abord l'intention du cadrage.")
            return
        project_id = self._projet.project_id
        self._vm.save_intent_draft(project_id, idee)
        cadrage = self._selection()
        parent = (cadrage["id"] if cadrage is not None
                  and cadrage.get("decision") == "correction" else None)

        def tache():
            sources, manquantes = self._vm.sources_cadrage(project_id)
            identifiant = self._vm.generer_cadrage(
                project_id, idee, sources, manquantes, parent_id=parent)
            return identifiant, sources, manquantes

        def termine(resultat):
            identifiant, sources, manquantes = resultat
            self._sources, self._manquantes = sources, manquantes
            self.activite_label.setText(
                f"Cadrage {identifiant[:8]} généré · {len(sources)} source(s), "
                f"{len(manquantes)} manquante(s). Aucune mission créée.")
            self._actifs(True)
            self._recharger_historique()

        self._run_task(tache, termine)

    def _decider(self, decision: str) -> None:
        cadrage = self._selection()
        if cadrage is None:
            return
        raison = self.raison_edit.text().strip()
        try:
            self._vm.decider_cadrage(cadrage["id"], decision, raison=raison)
        except (ValueError, RuntimeError) as exc:
            self._erreur(str(exc))
            return
        self.erreur_label.setText("")
        self.raison_edit.clear()
        self.activite_label.setText(f"Décision enregistrée : {DECISIONS[decision]}.")
        self._recharger_historique()

    def _creer_missions(self) -> None:
        cadrage = self._selection()
        if cadrage is None:
            return
        try:
            missions = self._vm.creer_missions_cadrage(cadrage["id"])
        except (ValueError, RuntimeError) as exc:
            self._erreur(str(exc))
            return
        self.erreur_label.setText("")
        self.missions_label.setText(
            f"{len(missions)} mission(s) en attente créée(s) depuis le cadrage approuvé : "
            + ", ".join(m[:8] for m in missions))
        self._recharger_historique()
