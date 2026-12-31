"""Rubrique « Santé du projet » de la page Projet : lignes repliées, mêmes teintes que les fondations.

Prête, mais raccordée à aucun écran avant la qualification de la V1. Elle montre un rapport de ``health.py``
et renvoie vers les espaces existants ; elle ne mesure rien et n'agit sur aucun fichier.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from ..theme import PALETTE
from .disclosure_row import DisclosureRow
from .facts import text

TONES = {"ok": "text_muted", "info": "text_muted", "manque": "status_wait", "ecart": "status_alert"}
LINKS = {"nettoyage local": "Ouvrir le nettoyage local", "nettoyage": "Préparer un nettoyage", "documentation": "Vérifier la documentation", "depot": "Consolider le dépôt", "structure": "Voir la structure",
         "tests": "Vérifier les tests"}


def _link(label: str) -> QPushButton:
    button = QPushButton(label)
    button.setObjectName("SourceLink")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button


class HealthRow(DisclosureRow):
    analyse_requested = Signal()
    stop_requested = Signal()
    action_requested = Signal(str)      # « nettoyage local » ouvre la fenêtre existante ; « structure », la page ;
    # les autres préparent une demande (workspace.ACTIONS)

    def __init__(self) -> None:
        super().__init__("Santé du projet", meta="pas encore analysée", show_top_hairline=False)
        self._shown = None
        self.go_btn = _link("Analyser")
        self.go_btn.setToolTip("Lecture seule : rien n'est modifié, aucune IA n'est appelée.")
        self.go_btn.clicked.connect(self._go)
        self._running = False
        self.body_layout.addWidget(self.go_btn, 0, Qt.AlignmentFlag.AlignLeft)

    def _go(self) -> None:
        (self.stop_requested if self._running else self.analyse_requested).emit()

    def set_running(self, running: bool) -> None:
        """Pendant l'analyse, le rapport précédent reste lisible ; aucun pourcentage, la durée est inconnue."""
        self._running = running
        self.go_btn.setText("Arrêter l'analyse" if running else "Actualiser" if self._shown else "Analyser")
        if running:
            self.set_title("Santé du projet", meta="analyse en cours…", meta_color=PALETTE["text_muted"])
        elif self._shown:
            self.set_title("Santé du projet", meta=self._shown[0], meta_color=PALETTE[TONES[self._shown[1]]])
        else:
            self.set_title("Santé du projet", meta="pas encore analysée")

    def reset_report(self) -> None:
        """Changer de projet retire les faits et les actions, jamais le bouton de lecture."""
        self.body_layout.removeWidget(self.go_btn)
        self.clear_body()
        self.body_layout.addWidget(self.go_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self._shown = self._drawn = None
        self.set_running(False)
        self.set_title("Santé du projet", meta="pas encore analysée", meta_color=PALETTE["text_muted"])

    def show_report(self, found: dict, root: str | None = None, known: dict | None = None, old: str = "") -> None:
        """``known`` : constats déjà établis par Structure et les tests ; ``old`` : relecture complète faite hors de l'écran."""
        from health import ADVICE, CRITICAL, STALE, carried, stale, summary

        old = old or (stale(found, root) if root else "")
        shown = summary(found, root, known, old)
        # Un ancien constat reste consultable mais n'arme plus une action du projet actuel.
        current = () if old else found["constats"]
        actions = {r["sujet"]: r["action"] for r in (*carried(known, found), *current)
                   if r["etat"] in (ADVICE, CRITICAL, STALE)}
        if (shown, actions) == getattr(self, "_drawn", None):
            return self.set_running(False)
        self._drawn, self._shown = (shown, actions), shown
        self.body_layout.removeWidget(self.go_btn)
        self.clear_body()
        for name, state, said in shown[2]:
            line = QWidget()
            inside = QHBoxLayout(line)
            inside.setContentsMargins(0, 0, 0, 0)
            inside.setSpacing(12)
            title = text(name, "muted")
            title.setFixedWidth(150)
            inside.addWidget(title, 0, Qt.AlignmentFlag.AlignTop)
            inside.addWidget(text(said, "subtitle", TONES[state] if state == "ecart" else ""), 1)
            action = actions.get(name)
            if action in LINKS:
                button = _link(LINKS[action])
                button.clicked.connect(lambda _checked=False, key=action: self.action_requested.emit(key))
                inside.addWidget(button, 0, Qt.AlignmentFlag.AlignTop)
            self.body_layout.addWidget(line)
        self.body_layout.addWidget(self.go_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.set_running(False)
