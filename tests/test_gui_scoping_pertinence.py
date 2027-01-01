"""Régressions de la vue Demande/Cadrage : envoi à vide, annulation visible. Aucune IA n'est appelée."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

RACINE = Path(__file__).resolve().parents[1]
for _chemin in (RACINE / "src", RACINE):
    if str(_chemin) not in sys.path:
        sys.path.insert(0, str(_chemin))

from PySide6.QtWidgets import QApplication  # noqa: E402

from coordinator import Store  # noqa: E402
from enclosure import remove_tree  # noqa: E402
from ai_coordinator_gui.services.project_store import ProjectStore  # noqa: E402
from ai_coordinator_gui.viewmodels import CoordinatorViewModel  # noqa: E402
from ai_coordinator_gui.views.scoping_view import ScopingView  # noqa: E402


class ScopingPertinenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.app = QApplication.instance() or QApplication([])
        self.tmp = Path(tempfile.mkdtemp(prefix="ai_coord_scoping_pert_"))
        self.addCleanup(remove_tree, self.tmp)
        racine = self.tmp / "projet"
        racine.mkdir()
        vm = CoordinatorViewModel(project_store=ProjectStore(self.tmp / "projects.json"),
                                  coordinator_store=Store(self.tmp / "coordinator.db"))
        vm.add_project(name="Projet test", root_path=str(racine), git_remote="", git_branch="developpement")
        self.vue = ScopingView(vm)
        self.addCleanup(self.vue.deleteLater)

    def test_envoyer_a_vide_apres_nouvelle_demande_n_echoue_pas(self) -> None:
        self.vue._choix = {1: "Option restée d'une proposition précédente"}
        self.vue._nouvelle_demande()
        self.assertEqual(self.vue._choix, {})
        self.vue._choix = {1: "reste"}      # même un état résiduel ne doit pas lever d'exception
        self.vue._bouton_envoyer()
        self.assertEqual(self.vue.erreur_label.text(), "Décrivez d'abord votre demande.")

    def test_annulation_reste_affichee_malgre_le_chronometre(self) -> None:
        self.vue._annulee, self.vue._activity, self.vue._suivre, self.vue._suite = True, "Réflexion", False, "Ensuite"
        self.vue._tick()
        self.assertEqual(self.vue.activite_label.text(), "Annulation…")
        self.assertFalse(self.vue.annuler_btn.isEnabled())


if __name__ == "__main__":
    unittest.main()
