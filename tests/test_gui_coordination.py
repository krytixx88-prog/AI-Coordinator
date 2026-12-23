"""Parcours complet dans la vraie interface Qt : demande, réponse, confirmation, livraison."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

RACINE = Path(__file__).resolve().parents[1]
for _chemin in (RACINE / "src", RACINE):
    if str(_chemin) not in sys.path:
        sys.path.insert(0, str(_chemin))

HAS_QT = importlib.util.find_spec("PySide6") is not None
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@unittest.skipUnless(HAS_QT, "PySide6 non installé")
class CoordinationGuiTests(unittest.TestCase):
    def setUp(self) -> None:
        from PySide6.QtWidgets import QApplication
        from agents import AgentError
        from ai_coordinator_gui.app import build_viewmodel
        from ai_coordinator_gui.main_window import MainWindow
        from coordinator import Store
        from test_orchestrator import Scripted, good, sh

        self.AgentError = AgentError
        self.app = QApplication.instance() or QApplication([])
        self.tmp = Path(tempfile.mkdtemp(prefix="aic_gui_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = self.tmp / "projet"
        self.root.mkdir()
        self.sh = sh
        sh(self.root, "init", "-b", "developpement")
        (self.root / "calc.py").write_text("def add(a, b):\n    return b + a\n", encoding="utf-8")
        sh(self.root, "add", "--", "calc.py")
        sh(self.root, "commit", "-m", "base")
        self.questions = ["Garder l'ancien nom ? Je recommande oui."]
        self.prompts: list[str] = []
        self.gate = threading.Event()
        self.gate.set()

        def frame(cwd, prompt):
            self.prompts.append(prompt)
            self.gate.wait(20)
            payload = {f: [] for f in Store.FRAMING_FIELDS + Store.OPTIONAL_FRAMING_FIELDS}
            return payload | {"objective": "Clarifier add", "proposal": ["Réécrire add"],
                              "acceptance": ["add fonctionne"], "lots": ["Réécrire add"],
                              "questions": self.questions}

        self.agent = Scripted("chef", build=good, frame=frame)
        with patch("agents.default_agents", return_value=[self.agent, Scripted("relecteur")]):
            self.vm = build_viewmodel(self.tmp / "donnees" / "projects.json")
        self.vm.add_project(name="Projet", root_path=str(self.root), git_branch="developpement")
        self.win = MainWindow(self.vm)
        self.win.show()
        self.view = self.win.scoping_view
        self.addCleanup(self._fermer)

    def _fermer(self) -> None:
        self.gate.set()
        self.win.close()
        self.win.deleteLater()
        self.app.processEvents()

    def attendre(self, condition, delai: float = 40.0) -> None:
        fin = time.monotonic() + delai
        while not condition():
            self.assertLess(time.monotonic(), fin, "délai dépassé")
            self.app.processEvents()
            time.sleep(0.01)

    def envoyer(self, texte: str) -> None:
        self.view.idee_edit.setPlainText(texte)
        self.view.envoyer_btn.click()
        self.attendre(lambda: not self.view._runner.busy())

    def test_un_echec_n_est_jamais_affiche_comme_une_reussite(self) -> None:
        from ai_coordinator_gui.views.missions_view import StepRow
        row = StepRow()
        self.addCleanup(row.deleteLater)
        step = {"state": "completed", "title": "Tests", "agent": "local", "attempts": 1}
        result = {"command": "x", "code": 1, "output": "", "status": "failed"}
        for detail, expected in (({"results": [result]}, "Échec constaté"),
                                 ({"verdict": "changes"}, "Corrections demandées"),
                                 ({"results": [{**result, "status": "passed"}]}, "Terminé")):
            row.update_step({**step, "detail": detail}, "AI Coordinator", 1)
            self.assertEqual(row.status.text(), expected)

    def test_parcours_complet(self) -> None:
        self.win.navigate_to("scoping", animate=False)
        self.envoyer("Rends add plus claire")
        self.assertEqual(self.view.erreur_label.text(), "")
        self.assertFalse(self.view.confirmer_btn.isEnabled())  # une question est ouverte
        self.questions = []
        self.envoyer("Oui, garde le nom")
        self.assertIn("Oui, garde le nom", self.prompts[-1])
        self.assertTrue(self.view.confirmer_btn.isEnabled())
        self.assertEqual(self.vm.coordination.runs.runs(), [])  # rien sans confirmation
        self.view.avis_btn.click()
        self.attendre(lambda: not self.view._runner.busy())
        self.assertEqual(len(self.vm.coordination.runs.opinions(self.view._dernier["id"])), 1)
        self.view.commandes_edit.setText("")
        self.view.confirmer_btn.click()
        self.assertIs(self.win.stack.currentWidget(), self.win.missions_view)
        run_id = self.win.missions_view._run_id
        self.attendre(lambda: not self.vm.coordination.executing(run_id))
        self.win.missions_view.recharger()
        run = self.vm.coordination.runs.run(run_id)
        self.assertEqual(run["state"], "delivered", run["message"])
        self.assertEqual(self.win.missions_view.metrics["progress"].text(), "100 %")
        self.assertEqual(self.win.missions_view.spent.text(), "0,00 €")
        self.assertIn("a + b", self.sh(self.root, "show", run["branch"] + ":calc.py"))
        self.win.navigate_to("agents", animate=False)
        self.attendre(lambda: not self.win.agents_view._runner.busy())
        self.assertGreater(self.win.agents_view.coordinator.count(), 2)

    def test_retours_dans_le_thread_de_l_interface(self) -> None:
        """Régression : les retours s'exécutaient dans le thread secondaire."""
        from ai_coordinator_gui.workers import TaskRunner

        runner, seen = TaskRunner(), {}
        for index in range(20):
            for fails in (False, True):
                def tache():
                    seen["tache"] = threading.get_ident()
                    if fails:
                        raise ValueError("non")
                    return index
                runner.start(tache, lambda r: seen.update(retour=threading.get_ident()),
                             lambda m: seen.update(retour=threading.get_ident()))
                self.attendre(lambda: not runner.busy())
                self.assertEqual(seen["retour"], threading.get_ident())
                self.assertNotEqual(seen["tache"], threading.get_ident())

    def test_echec_conserve_la_demande(self) -> None:
        self.agent.frame = lambda c, p: (_ for _ in ()).throw(self.AgentError("quota", "Quota épuisé"))
        with patch.object(self.vm.coordination.pool, "coordinator", return_value=self.agent):
            self.envoyer("Ma demande précieuse")
        self.assertIn("Quota épuisé", self.view.erreur_label.text())
        self.assertEqual(self.view.idee_edit.toPlainText(), "Ma demande précieuse")

    def test_fermeture_pendant_une_reflexion(self) -> None:
        self.gate.clear()
        self.view.idee_edit.setPlainText("Longue réflexion")
        self.view.envoyer_btn.click()
        self.attendre(lambda: bool(self.prompts))
        threading.Timer(0.5, self.gate.set).start()
        self.assertTrue(self.win.close())
        self.assertFalse(self.view._runner._thread.isRunning())

    def test_commandes_decoupees_sans_interpreteur(self) -> None:
        parse = self.vm.coordination.parse_commands
        self.assertEqual(parse(r'"C:\Mes outils\python.exe" -m pytest && npm test'),
                         [[r"C:\Mes outils\python.exe", "-m", "pytest"], ["npm", "test"]])
        self.assertEqual(parse(" "), [])


if __name__ == "__main__":
    unittest.main()
