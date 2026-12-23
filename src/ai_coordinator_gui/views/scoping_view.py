"""Vue Cadrage et missions (module non raccordé)."""

from __future__ import annotations

from ..models import ModuleDescriptor
from ..widgets.unavailable_panel import UnavailableModuleView


class ScopingView(UnavailableModuleView):
    def __init__(self, descriptor: ModuleDescriptor) -> None:
        super().__init__(
            descriptor,
            columns=("Mission", "Projet", "Cadrage", "Validation", "Responsable", "Statut"),
            workflow_steps=(
                ("1. Intention", "Formulation claire du besoin."),
                ("2. Cadrage", "Structuration des objectifs et contraintes."),
                ("3. Validation", "Décision humaine explicite."),
                ("4. Suivi", "Lien avec les rapports réels."),
            ),
            notice_extra=(
                "Aucune génération de mission ni approbation n'est simulée dans cette version."
            ),
        )
