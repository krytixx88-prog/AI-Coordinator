"""Panneau technique repliable discret V0.3 (délègue à DisclosureRow, zéro boîte)."""

from __future__ import annotations

from .disclosure_row import DisclosureRow


class CollapsibleTechPanel(DisclosureRow):
    """Conserve l'API CollapsibleTechPanel V0.1/V0.2 avec le rendu filet unique V0.3."""

    def __init__(self, title: str = "Détails techniques", *, default_expanded: bool = False) -> None:
        super().__init__(
            title,
            meta="",
            default_expanded=default_expanded,
            show_top_hairline=True,
        )
