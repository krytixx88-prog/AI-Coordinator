"""Vue Catalogue et veille (périmètre SubQ, lecture seule)."""

from __future__ import annotations

from ..models import ModuleDescriptor
from ..widgets.unavailable_panel import UnavailableModuleView


class CatalogView(UnavailableModuleView):
    def __init__(self, descriptor: ModuleDescriptor) -> None:
        super().__init__(
            descriptor,
            columns=("Référence", "Catégorie", "Titre", "Source", "Révision", "État"),
            workflow_steps=(
                ("1. Sources", "Catalogue géré dans le périmètre SubQ."),
                ("2. Indexation", "Lecture des fiches validées."),
                ("3. Veille", "Consultation sans donnée fictive."),
                ("4. Recherche", "Filtres locaux en lecture seule."),
            ),
            notice_extra=(
                "Respect du périmètre SubQ : aucune fiche ni veille n'est modifiée ni simulée."
            ),
        )
