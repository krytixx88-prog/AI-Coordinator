"""Registre explicite et honnête de disponibilité des modules AI Coordinator."""

from __future__ import annotations

import importlib.util

from ..models import ModuleAvailability, ModuleDescriptor


def _safe_find_spec(module_name: str) -> bool:
    try:
        return importlib.util.find_spec(module_name) is not None
    except (ModuleNotFoundError, ValueError):
        return False


class ModuleRegistry:
    """Détecte dynamiquement les modules réels sans jamais simuler de module absent."""

    def __init__(self, *, executor_available: bool | None = None,
                 scoping_available: bool = False, agents_available: bool = False,
                 catalog_available: bool = False) -> None:
        if executor_available is None:
            executor_available = _safe_find_spec("ai_coordinator.executor")
        self._executor_available = executor_available
        self._scoping_available = scoping_available
        self._agents_available = agents_available
        self._catalog_available = catalog_available

    @property
    def executor_available(self) -> bool:
        return self._executor_available

    @property
    def scoping_available(self) -> bool:
        return self._scoping_available

    def list_modules(self) -> tuple[ModuleDescriptor, ...]:
        exec_status = (
            ModuleAvailability.AVAILABLE
            if self._executor_available
            else ModuleAvailability.UNAVAILABLE
        )
        exec_reason = (
            "Le moteur local est détecté et réutilisé directement."
            if self._executor_available
            else (
                "Le moteur d'exécution local n'est pas détecté dans cet environnement. "
                "Ajoutez son dossier source à PYTHONPATH pour activer les vérifications."
            )
        )
        return (
            ModuleDescriptor(
                module_id="dashboard",
                title="Accueil",
                availability=ModuleAvailability.AVAILABLE,
                summary="Vue d'ensemble centrée sur le dernier projet sélectionné.",
                reason="Calculée exclusivement depuis vos configurations et rapports locaux.",
                expected_contract="ProjectHomeSummary",
                owner_scope="Interface locale V0.3",
            ),
            ModuleDescriptor(
                module_id="projects",
                title="Projets",
                availability=ModuleAvailability.AVAILABLE,
                summary="Enregistrement et contrôle des projets suivis localement.",
                reason=(
                    "Validation déléguée directement au moteur local."
                    if self._executor_available
                    else exec_reason
                ),
                expected_contract="ProjectStore + ExecutorAdapter",
                owner_scope="Interface locale + moteur existant",
            ),
            ModuleDescriptor(
                module_id="quality",
                title="Qualité et rapports",
                availability=exec_status,
                summary="Vérifications automatisées, reprise sécurisée et lecture des rapports.",
                reason=exec_reason,
                expected_contract="ai_coordinator.executor.LocalExecutor",
                owner_scope="Exécuteur local Windows (V2.5.2)",
            ),
            ModuleDescriptor(
                module_id="scoping",
                title="Cadrage et missions",
                availability=(ModuleAvailability.AVAILABLE if self._scoping_available
                              else ModuleAvailability.UNAVAILABLE),
                summary="Préparation, cadrage et validation des missions avant exécution.",
                reason=(
                    "Registre de cadrage raccordé : génération, décision et création de missions "
                    "explicites disponibles."
                    if self._scoping_available else
                    "Registre de cadrage non accessible dans cet environnement. "
                    "Aucune mission ni validation n'est simulée."
                ),
                expected_contract="coordinator.Store / framing.analyze",
                owner_scope="Dépôt principal AI-Coordinator",
            ),
            ModuleDescriptor(
                module_id="agents",
                title="Agents et quotas",
                availability=(ModuleAvailability.AVAILABLE if self._agents_available
                              else ModuleAvailability.UNAVAILABLE),
                summary="Disponibilité réelle des agents et suivi des quotas.",
                reason=(
                    "Connexions et quotas mesurés auprès des outils officiels installés."
                    if self._agents_available else
                    "Aucun connecteur d'agents ni de quotas n'est raccordé ici. "
                    "Aucun quota, solde ou statut n'est inventé."
                ),
                expected_contract="AgentQuotaService",
                owner_scope="Dépôt principal AI-Coordinator",
            ),
            ModuleDescriptor(
                module_id="catalog",
                title="Catalogue et veille",
                availability=(ModuleAvailability.AVAILABLE if self._catalog_available
                              else ModuleAvailability.UNAVAILABLE),
                summary="Catalogue de ressources et suivi de veille en lecture seule.",
                reason=(
                    "Catalogue local et veille GitHub à la demande."
                    if self._catalog_available else
                    "Périmètre confié à SubQ dans le dépôt principal. "
                    "Non modifié ni simulé dans cette interface autonome."
                ),
                expected_contract="CatalogWatchAdapter (lecture seule)",
                owner_scope="Périmètre SubQ",
            ),
        )

    def get(self, module_id: str) -> ModuleDescriptor:
        for desc in self.list_modules():
            if desc.module_id == module_id:
                return desc
        raise KeyError(f"Module inconnu : {module_id}")
