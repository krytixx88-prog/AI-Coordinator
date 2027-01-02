"""Politique des IA d'une demande : trois choix explicites, visibles avant tout envoi."""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QVBoxLayout, QWidget

# (voeu enregistré, libellé, conséquence affichée)
POLITIQUES = (
    ("", "Automatique", "L'IA compétente la plus économique ; vos abonnements peuvent servir. Un supplément n’est pas présumé nul."),
    ("preference", "Privilégier les IA gratuites",
     "Une IA gratuite d'abord ; si aucune ne convient, un abonnement peut servir, et c'est dit. Un supplément n’est pas présumé nul."),
    ("exigence", "IA gratuites exclusivement",
     "Aucune IA payante ni d'abonnement, à aucun moment. Sans IA gratuite capable, la mission attend."),
)
_CLICS = {"": "pas_consigne", "preference": "preference", "exigence": "exigence"}


class PolitiqueIA(QWidget):
    """``choix()`` vaut None tant que l'utilisateur n'a rien choisi : le texte et la demande précédente décident."""

    choisie = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._choisi = False
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(2)
        line = QHBoxLayout()
        name = QLabel("Politique des IA")
        name.setObjectName("muted")
        line.addWidget(name)
        self.liste = QComboBox()
        self.liste.setAccessibleName("Politique des IA")
        for voeu, libelle, consequence in POLITIQUES:
            self.liste.addItem(libelle, voeu)
        self.liste.activated.connect(self._activee)
        line.addWidget(self.liste)
        line.addStretch(1)
        column.addLayout(line)
        self.consequence = QLabel()
        self.consequence.setObjectName("muted")
        self.consequence.setWordWrap(True)
        column.addWidget(self.consequence)
        self.lire("")

    def choix(self) -> str | None:
        return _CLICS[self.liste.currentData()] if self._choisi else None

    def choisir(self, choix: str) -> None:
        """Comme un clic de l'utilisateur ; ``choix`` est une valeur rendue par ``choix()``."""
        self.liste.setCurrentIndex(next(i for i, (voeu, *_) in enumerate(POLITIQUES) if _CLICS[voeu] == choix))
        self._activee()

    def oublier(self) -> None:
        self._choisi = False
        self.liste.setCurrentIndex(0)

    def _activee(self, *_args) -> None:
        self._choisi = True
        self.choisie.emit()

    def lire(self, texte: str, precedent: str = "") -> str:
        """Voeu appliqué à ce texte ; la liste et la conséquence affichée le suivent. Aucune IA, aucune mesure."""
        from agents import appliquer_voeu

        voeu = appliquer_voeu(precedent, texte, self.choix())
        if not self._choisi:
            self.liste.setCurrentIndex(max(0, self.liste.findData(precedent)))
        rang = self.liste.findData("exigence" if voeu == "ambigu" else voeu)
        _, libelle, consequence = POLITIQUES[max(0, rang)]
        if voeu == "ambigu":
            consequence = "Votre texte parle de gratuité sans le dire clairement : choisissez ici avant d'envoyer."
        elif voeu != self.liste.currentData():
            consequence = f"Votre texte demande « {libelle} », qui s'applique. {consequence}"
        self.consequence.setText(consequence)
        return voeu
