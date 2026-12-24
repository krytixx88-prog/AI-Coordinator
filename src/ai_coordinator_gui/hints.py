"""Infobulles des actions dont le nom ne dit pas l'effet ; une seule liste, une phrase chacune."""

from __future__ import annotations

from PySide6.QtWidgets import QPushButton, QWidget

HINTS = {
    "Reprendre l'existant": "Relève ce que vos documents prévoient et ce qui est fait. Rien n'est modifié ; vous validez ensuite.",
    "Envoyer": "Une IA étudie la demande et propose un plan. Rien n'est modifié avant votre confirmation.",
    "Outils du projet": "Outils utiles à ce projet, avec l'avis du coordinateur.",
    "Nettoyage local": "Repère les fichiers reconstructibles. Rien n'est supprimé sans votre accord.",
    "Retirer": "Retire le projet de la liste. Son dossier n'est pas touché.",
    "Simuler": "Montre ce qui serait vérifié, sans rien lancer.",
    "Vérifier maintenant": "Lance tout de suite les vérifications validées, sur ce PC et sans IA.",
    "Reprendre (forcé)": "Relance après un arrêt pour erreurs répétées. À utiliser une fois la cause corrigée.",
    "Nouvelle demande": "Repart d'une page vide. La proposition actuelle reste enregistrée.",
    "Avis d'une autre IA": "Demande une relecture critique du plan à une autre IA disponible. Utilise un peu de son quota.",
    "Confirmer et lancer": "Lance la mission sur une copie. Vos fichiers ne changent qu'avec « Intégrer au projet ».",
    "Approfondir l'analyse": "Relit davantage de fichiers avant de proposer. Plus long, utilise plus de quota.",
    "Valider les fondations seulement": "Enregistre l'objectif et la méthode, sans lancer de travaux.",
    "Remplacer la commande de tests": "Dépannage seulement : le coordinateur choisit déjà les tests du projet.",
    "Reprendre": "Continue là où la mission s'est arrêtée. Les étapes terminées ne sont pas refaites.",
    "Ne pas reprendre seule": "La mission attendra votre clic au lieu de repartir quand un quota revient.",
    "Reprendre automatiquement": "La mission repartira seule dès qu'une IA autorisée sera disponible.",
    "Intégrer au projet": "Ajoute le travail livré à votre projet, après contrôle qu'aucun de vos fichiers n'est écrasé.",
    "Ouvrir le rapport": "Ce qui a été fait, vérifié, et ce qui reste à savoir.",
    "Livrer malgré les réserves": "Accepte le résultat avec les problèmes signalés. Ils restent écrits dans le rapport.",
    "Suspendre": "Met en pause. Le travail fait est gardé et peut reprendre.",
    "Arrêter": "Met fin définitivement. Votre projet reste inchangé.",
    "Ouvrir les vérifications": "Tests lancés sans IA, à la demande ou à intervalles réguliers.",
}


def explain(root: QWidget) -> None:
    """Complète les boutons sans infobulle ; une explication propre à l'écran est conservée."""
    for button in root.findChildren(QPushButton):
        if not button.toolTip():
            button.setToolTip(HINTS.get(button.text().split(" :")[0].strip(), ""))
