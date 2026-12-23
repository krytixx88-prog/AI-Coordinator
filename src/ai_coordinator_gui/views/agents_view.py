"""Vue Agents et quotas (module non raccordé)."""

from __future__ import annotations

from ..models import ModuleDescriptor
from ..widgets.unavailable_panel import UnavailableModuleView


class AgentsView(UnavailableModuleView):
    def __init__(self, descriptor: ModuleDescriptor) -> None:
        super().__init__(
            descriptor,
            columns=("Agent", "Fournisseur", "Disponibilité", "Quota utilisé", "Limite", "Mise à jour"),
            workflow_steps=(
                ("1. Registre", "Déclaration des agents configurés."),
                ("2. Mesure", "Lecture des quotas réels."),
                ("3. Alertes", "Seuils choisis par l'utilisateur."),
                ("4. Suivi", "Vision sobre et exacte."),
            ),
            notice_extra="Aucun quota, pourcentage ou statut d'agent n'est simulé.",
        )
