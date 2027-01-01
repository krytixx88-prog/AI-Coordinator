"""Santé de la page Projet : un repère par domaine, puis l'analyse détaillée du dossier, repliée.

Ces éléments montrent des constats déjà établis et renvoient vers les espaces existants ; ils ne mesurent rien
et n'agissent sur aucun fichier.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..theme import PALETTE
from .disclosure_row import DisclosureRow
from .facts import text
from .icons import pixmap

TONES = {"ok": "text_muted", "info": "text_muted", "manque": "status_wait", "ecart": "status_alert"}
LINKS = {"nettoyage local": "Ouvrir le nettoyage local", "nettoyage": "Préparer un nettoyage", "documentation": "Vérifier la documentation", "depot": "Consolider le dépôt", "structure": "Voir la structure",
         "tests": "Vérifier les tests"}
TITRE = "Analyse du dossier"
# Vert seulement sur un contrôle prouvé ; sans contrôle, gris : jamais une réussite ni une alerte supposée.
REPERES = {"ok": ("Vérifié", "status_ok", "valide"), "warning": ("Attention", "status_wait", "attente"),
           "alert": ("Défaut", "status_alert", "echec"), "neutral": ("Non vérifié", "text_muted", "note")}


class HealthTile(QFrame):
    """Un domaine, son état en un mot et le constat qui le justifie ; jamais un bouton d'action."""

    def __init__(self, name: str) -> None:
        super().__init__()
        self.setObjectName("Fact")
        self.name, self.state = name, ""
        column = QVBoxLayout(self)
        column.setContentsMargins(12, 10, 12, 10)
        column.setSpacing(4)
        column.addWidget(text(name, "cardTitle"))
        line = QHBoxLayout()
        line.setSpacing(6)
        self.mark, self.word, self.detail = QLabel(), text(""), text("", "muted")
        line.addWidget(self.mark)
        line.addWidget(self.word, 1)
        column.addLayout(line)
        column.addWidget(self.detail)
        column.addStretch()
        self.show_state("neutral", "")

    def show_state(self, state: str, detail: str) -> None:
        state = state if state in REPERES else "neutral"
        word, tone, icon = REPERES[state]
        if state != self.state:
            self.state = state
            self.mark.setPixmap(pixmap(icon, PALETTE[tone], 14))
            self.word.setText(word)
            self.word.setStyleSheet(f"color: {PALETTE[tone]}; font-weight: 600;")
        self.detail.setText(detail if len(detail) <= 70 else detail[:70].rsplit(" ", 1)[0] + "…")      # en entier dans l'infobulle et l'analyse
        self.detail.setVisible(bool(detail))
        self.setToolTip(detail)
        self.setAccessibleName(f"{self.name} : {word}" + (f". {detail}" if detail else ""))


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
        super().__init__(TITRE, meta="pas encore analysée", show_top_hairline=False)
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
            self.set_title(TITRE, meta="analyse en cours…", meta_color=PALETTE["text_muted"])
        elif self._shown:
            self.set_title(TITRE, meta=self._shown[0], meta_color=PALETTE[TONES[self._shown[1]]])
        else:
            self.set_title(TITRE, meta="pas encore analysée")

    def reset_report(self) -> None:
        """Changer de projet retire les faits et les actions, jamais le bouton de lecture."""
        self.body_layout.removeWidget(self.go_btn)
        self.clear_body()
        self.body_layout.addWidget(self.go_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self._shown = self._drawn = None
        self.set_running(False)
        self.set_title(TITRE, meta="pas encore analysée", meta_color=PALETTE["text_muted"])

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
