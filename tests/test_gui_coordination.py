"""Parcours complet dans la vraie interface Qt : demande, réponse, confirmation, livraison."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path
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
        from enclosure import remove_tree
        from test_orchestrator import Scripted, good, sh

        self.AgentError = AgentError
        self.app = QApplication.instance() or QApplication([])
        self.tmp = Path(tempfile.mkdtemp(prefix="aic_gui_")).resolve()  # TEMP peut être un nom court Windows
        self.addCleanup(remove_tree, self.tmp)      # Git protège ses fichiers : une suppression simple les laissait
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

        os.environ["AI_COORDINATOR_OUTILS"] = str(self.tmp / "outils")   # jamais les outils installés sur ce PC
        self.addCleanup(os.environ.pop, "AI_COORDINATOR_OUTILS", None)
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
                                 ({"results": [{**result, "status": "passed", "code": 0}]}, "Terminé")):
            row.update_step({**step, "detail": detail}, "AI Coordinator", 1)
            self.assertEqual(row.status.text(), expected)

    def test_step_row_requires_consistent_verification_before_green(self) -> None:
        from ai_coordinator_gui.views.missions_view import StepRow
        from ai_coordinator_gui.theme import PALETTE
        row = StepRow()
        self.addCleanup(row.deleteLater)
        step = {"state": "completed", "title": "Tests", "agent": "local", "attempts": 1, "kind": "tests"}
        valid = {"command": "x", "code": 0, "output": "", "status": "passed"}
        for result, title, color in (
                (valid, "Terminé", "status_ok"),
                (valid | {"code": 1}, "Vérification incomplète", "status_alert"),
                (valid | {"incomplet": {"manquants": 1}}, "Vérification incomplète", "status_alert"),
                (valid | {"command": "pytest --collect-only", "status": "ready"}, "Collecte uniquement", "status_wait"),
        ):
            row.update_step(step | {"detail": {"results": [result]}}, "AI Coordinator", 1)
            self.assertEqual((row.status.text(), row.status.styleSheet()), (title, f"color: {PALETTE[color]};"))

    def test_completed_verification_or_review_without_evidence_is_not_green(self) -> None:
        from ai_coordinator_gui.views.missions_view import StepRow
        from ai_coordinator_gui.theme import PALETTE
        row = StepRow()
        self.addCleanup(row.deleteLater)
        base = {"state": "completed", "title": "Étape", "agent": "local", "attempts": 1}
        for change, title, color in (
                ({"kind": "tests", "detail": {"results": []}}, "Vérification non établie", "status_alert"),
                ({"kind": "baseline", "detail": None}, "Mesure initiale non établie", "status_wait"),
                ({"kind": "review", "detail": None}, "Contrôle non établi", "status_alert"),
                ({"kind": "review", "detail": {"verdict": "approved"}}, "Terminé", "status_ok"),
                ({"kind": "tests", "state": "skipped", "detail": {"results": []}}, "Non nécessaire", "text_muted"),
        ):
            row.update_step(base | change, "AI Coordinator", 1)
            self.assertEqual((row.status.text(), row.status.styleSheet()), (title, f"color: {PALETTE[color]};"))

    def test_d66_une_etape_terminee_est_verte_et_sans_sens_reste_grise(self) -> None:
        from ai_coordinator_gui.theme import PALETTE
        from ai_coordinator_gui.views.missions_view import StepRow
        row = StepRow()
        self.addCleanup(row.deleteLater)
        base = {"title": "Tests", "agent": "local", "attempts": 1, "detail": None}
        for state, shown, teinte in (("completed", "Terminé", "status_ok"), ("pending", "À venir", "text_secondary"),
                                     ("skipped", "Non nécessaire", "text_muted"), ("running", "En cours", "text_secondary")):
            row.update_step({**base, "state": state}, "AI Coordinator", 1, live=False)
            self.assertEqual((row.status.text(), row.status.styleSheet()), (shown, f"color: {PALETTE[teinte]};"), state)

    def test_une_etape_interrompue_n_est_pas_a_venir(self) -> None:
        from ai_coordinator_gui.views.missions_view import StepRow
        row = StepRow()
        self.addCleanup(row.deleteLater)
        step = {"state": "pending", "title": "Lot", "agent": "codex", "attempts": 1, "detail": None, "kind": "development", "partial": {"difference": "x"}}
        for more, seconds, mission, expected in (({}, 870, "cancelled", "Interrompue"), ({}, 870, "suspended", "Interrompue"),
                                                 ({"kind": "tests", "partial": None}, 9, "suspended", "À refaire"),
                                                 ({"kind": "review", "partial": None}, 9, "cancelled", "Non terminée"),
                                                 ({"partial": None, "agent": ""}, 0, "cancelled", "Non commencée"),
                                                 ({"partial": None, "agent": ""}, 0, "suspended", "À venir"), ({}, 870, "running", "À venir")):
            row.update_step({**step, **more}, "Codex", seconds, False, mission)
            self.assertEqual(row.status.text(), expected, (more, mission))
            self.assertEqual("travail commencé conservé" in row.agent.text(), expected == "Interrompue")

    def test_un_echec_est_explique_sans_ouvrir_les_details(self) -> None:
        service = self.vm.coordination
        echec = {"command": "x", "code": 1, "output": "", "status": "failed"}
        tests = lambda *r: {"kind": "tests", "state": "completed", "detail": {"results": list(r)}}
        run = lambda etat: {"id": "m", "state": etat, "baseline": [], "tests": {}}
        fix = {"kind": "correction", "state": "running", "detail": None}
        dit = lambda etat, step, *autres: service.explication(run(etat), [step, *autres], step)
        self.assertIsNone(dit("running", tests({**echec, "status": "passed", "code": 0})))
        self.assertEqual(dit("running", tests({**echec, "status": "passed"}))[:2],
                         ("Vérification incomplète", "status_alert"))
        nouveau = dit("running", tests({**echec, "nouveaux": ["a"]}), fix)
        self.assertEqual(nouveau[:2], ("Nouvel échec", "status_alert"))
        self.assertIn("en cours", nouveau[2])
        ancien = dit("delivered", tests({**echec, "nouveaux": [], "deja_avant": ["a"]}))
        self.assertEqual(ancien[:2], ("Rien de nouveau", "status_wait"))
        self.assertIn("Aucune action requise", ancien[2])
        doute = dit("delivered", tests(echec))
        self.assertIn("Origine non établie", doute[2])       # ni nouveau ni ancien sans preuve
        self.assertNotIn("Aucune action", doute[2])
        self.assertIn("Votre décision", dit("attention", tests(echec))[2])
        self.assertIn("n'en est pas la cause", dit("running", {**tests(echec), "kind": "baseline"})[2])

    def test_baseline_without_execution_proof_is_not_described_as_preexisting_failure(self) -> None:
        service = self.vm.coordination
        run = {"id": "m", "state": "running", "baseline": [], "tests": {}}
        base = {"command": "x", "code": 1, "output": "", "status": "failed"}
        for r in (base | {"status": "passed"}, base | {"enceinte": True},
                  base | {"status": "timeout"}, base | {"droits": True}):
            step = {"kind": "baseline", "state": "completed", "detail": {"results": [r]}}
            result = service.explication(run, [step], step)
            self.assertIsNotNone(result)
            self.assertEqual(result[:2], ("Mesure initiale non établie", "status_alert"))
            self.assertIn("comparaison", result[2])
            self.assertNotIn("Déjà présent avant", result[2])
        step = {"kind": "baseline", "state": "completed", "detail": {"results": [base]}}
        self.assertEqual(service.explication(run, [step], step)[:2], ("Déjà présent avant", "status_wait"))

    def test_l_etape_suivante_est_annoncee_selon_le_plan(self) -> None:
        suite = self.vm.coordination._suite
        etape = lambda kind, state="pending", title="T": {"kind": kind, "state": state, "title": title}
        self.assertEqual(suite([etape("development", "running"), etape("tests", title="Vérifications")], [etape("development")]), "→ Ensuite : Vérifications.")
        self.assertIn("selon le résultat des tests", suite([etape("review")], [etape("tests")]))
        self.assertIn("selon le résultat du contrôle", suite([etape("delivery")], [etape("review")]))
        self.assertIn("nouvelles vérifications", suite([etape("delivery")], [etape("correction")]))
        self.assertEqual(suite([], [etape("delivery")]), "")

    def test_un_seul_bouton_plein_et_les_etapes_numerotees_une_fois(self) -> None:
        self.questions = []
        self.envoyer("Rends add plus claire")
        self.view._dernier["payload"]["lots"][:] = ["1. Réécrire add. Avec soin", "2. Vérifier"]
        noms = lambda: (self.view.envoyer_btn.objectName(), self.view.confirmer_btn.isEnabled())
        self.assertEqual(noms(), ("GhostButton", True))
        self.view.idee_edit.setPlainText("une précision")
        self.assertEqual(noms(), ("PrimaryButton", False))
        self.view.idee_edit.clear()
        from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget
        page = QWidget()
        self.addCleanup(page.deleteLater)
        self.view._proposition(QVBoxLayout(page), self.view._dernier, self.vm.coordination)
        textes = [w.text() for w in page.findChildren(QLabel)]
        self.assertTrue(any(t.startswith("1.  Réécrire add\n2.  Vérifier") for t in textes), textes)
        self.assertTrue(any(t.endswith("Aucune décision supplémentaire.") for t in textes))
        self.view._afficher()

    def test_d66_les_textes_ia_s_affichent_sans_marques_markdown(self) -> None:
        from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget
        self.questions = []
        self.envoyer("Rends add plus claire")
        payload = self.view._dernier["payload"]
        payload["objective"] = "## Objectif\n**Clarifier** `add`"
        payload["proposal"] = ["- Réécrire **add**", "1. Vérifier [la doc](https://exemple.test)"]
        page = QWidget()
        self.addCleanup(page.deleteLater)
        self.view._proposition(QVBoxLayout(page), self.view._dernier, self.vm.coordination)
        textes = [w.text() for w in page.findChildren(QLabel)]
        self.assertTrue(any("Objectif\nClarifier add" in t for t in textes), textes)
        self.assertTrue(any("• Réécrire add" in t for t in textes), textes)
        self.assertTrue(any("Vérifier la doc" in t for t in textes), textes)
        for t in textes:
            self.assertNotIn("**", t)
            self.assertNotIn("`", t)
            self.assertNotIn("](https://", t)

    def test_la_page_garde_les_memes_reperes_de_la_saisie_a_la_reponse(self) -> None:
        view, etat = self.view, lambda: next((r.text() for r in self.view._reperes if "border" in r.styleSheet()), "")
        self.assertEqual((etat(), view.saisie_titre.text()), ("1. Votre demande", "Votre demande"))
        self.gate.clear()
        view.idee_edit.setPlainText("Rends add plus claire")
        view.envoyer_btn.click()
        self.attendre(lambda: "première réponse attendue" in view.detail_label.text())
        self.assertEqual((etat(), view.bandeau.property("etat")), ("2. Réflexion", "running"))
        self.assertIn("Ensuite : une proposition à relire", view.suite_label.text())
        shown = [w.text() for w in view.zone.widget().findChildren(type(view.detail_label))]
        self.assertIn("Rends add plus claire", shown)           # ce qui a été demandé reste lisible pendant la réflexion
        self.assertTrue(view.saisie.isHidden() and not view.annuler_btn.isHidden())
        self.gate.set()
        self.attendre(lambda: not view._runner.busy())
        self.assertEqual((etat(), view.saisie_titre.text()), ("3. Votre accord", "Votre réponse"))
        self.assertTrue(view.bandeau.isHidden() and not view.saisie.isHidden())
        self.assertEqual(view._cadres[1].property("etat"), "warning")
        from ai_coordinator_gui.widgets.facts import Synthese
        seule = Synthese()
        self.addCleanup(seule.deleteLater)
        seule.montrer({"ton": "accent", "volet": "", "titre": "x"})
        self.assertFalse(seule.isVisible())                       # jamais affichée vide avant d'être dans la page

    def test_une_demande_trop_longue_est_dite_avant_l_envoi(self) -> None:
        from framing import MAX_IDEA
        view, home = self.view, self.win.dashboard_view
        view.idee_edit.setPlainText("é" * MAX_IDEA)
        self.assertEqual((view.longueur_label.text(), view.envoyer_btn.isEnabled()), ("8 000 / 8 000 caractères", True))
        view.idee_edit.setPlainText("é" * (MAX_IDEA + 12))
        self.assertIn("retirez-en 12", view.longueur_label.text())
        self.assertFalse(view.envoyer_btn.isEnabled())
        view._envoyer(view.idee_edit.toPlainText())
        self.assertIn("trop longue", view.erreur_label.text())
        self.assertEqual((self.prompts, len(view.idee_edit.toPlainText())), ([], MAX_IDEA + 12))      # rien envoyé, rien perdu
        sent = []
        home.request_submitted.connect(sent.append)
        home.intent_input.setPlainText("é" * (MAX_IDEA + 1))
        home._submit()
        self.assertIn("retirez-en 1", home.intent_note.text())
        self.assertEqual((sent, home.send_btn.isEnabled()), ([], False))

    def test_ce_que_la_mission_verifie_seule_n_est_pas_demande(self) -> None:
        from ai_coordinator_gui.views.scoping_view import hypotheses
        found = hypotheses(["EXISTING : add existe", "UNVERIFIED (mission) : Python 3.12", "UNVERIFIED (user) : la carte est branchée",
                            "UNVERIFIED : le reste", "Choix : 60 s"])
        self.assertEqual(found, {"user": ["la carte est branchée"], "mission": ["Python 3.12"], "": ["le reste"], "choix": ["Choix : 60 s"]})
        self.questions = []
        self.envoyer("Rends add plus claire")
        self.view._dernier["payload"]["assumptions"] = ["UNVERIFIED (mission) : Python 3.12", "UNVERIFIED (user) : la carte est branchée"]
        from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget
        page = QWidget()
        self.addCleanup(page.deleteLater)
        self.view._proposition(QVBoxLayout(page), self.view._dernier, self.vm.coordination)
        textes = [w.text() for w in page.findChildren(QLabel)]
        self.assertTrue({"À vérifier par vous", "la carte est branchée"} <= set(textes), textes)
        self.assertTrue(any("1 point que vous seul pouvez vérifier" in t for t in textes), textes)
        self.assertFalse(any("UNVERIFIED" in t for t in textes), textes)
        self.view._afficher()

    def test_les_tests_sont_essayes_avant_la_confirmation(self) -> None:
        service = self.vm.coordination
        essais = {"ready": True, "collected": 3, "reason": ""}
        bonne = [["bon-python.exe", "-m", "pytest", "-q"]]

        def prepare(root, commands, stop):
            from reflection import head
            return {"commit": head(root), "commands": bonne if essais["ready"] else commands, **essais}
        service.engine.prepare = prepare
        service._remember(self.vm.coordination_project_id(self.vm.get_active_project().project_id), [["python", "-m", "pytest", "-q"]])
        self.questions = []
        self.envoyer("Corrige l'addition de calc.py")
        self.assertEqual(self.view.commandes_edit.text(), "bon-python.exe -m pytest -q")      # corrigée sans rien demander
        self.assertIn("3 tests prêts", self.view.tests_prets.text())
        self.assertFalse(self.view.tests_prets.isHidden())
        self.view.commandes_edit.setText("autre commande")
        self.assertTrue(self.view.tests_prets.isHidden())      # rien n'est affirmé d'une commande non essayée
        essais.update(ready=False, collected=0, reason="No module named pytest")
        self.view.commandes_edit.setModified(False)
        projet = self.vm.get_active_project()
        service.preparer_tests(self.vm.coordination_project_id(projet.project_id), projet.root_path)
        self.view._afficher()
        self.assertIn("ne démarrent pas", self.view.tests_prets.text())
        self.assertIn("No module named pytest", self.view.tests_prets.text())
        cree = []
        create, service.start = service.engine.create, lambda *a, **k: None
        service.engine.create = lambda *a: cree.append(a[3]) or create(*a)
        service.confirm(self.view._dernier["id"], self.vm.coordination_project_id(projet.project_id), projet.root_path,
                        self.view.commandes_edit.text())
        self.assertTrue(cree[0]["sans_preuve"])

    def test_le_message_d_arret_est_court_et_son_detail_reste_accessible(self) -> None:
        from ai_coordinator_gui.views.scoping_view import sans_balises
        from orchestrator import NOTHING_DONE
        abrege = self.vm.coordination.abrege
        brut = f"Aucun travail accepté : Claude (opus) : {NOTHING_DONE} Elle explique : « **Ce qui est signalé :** la commande `pytest` échoue »"
        self.assertEqual(abrege({"message": brut, "head_sha": "b", "base_sha": "a"}),
                         ("L'IA a répondu sans rien modifier. Le travail déjà terminé est conservé.", brut))
        self.assertNotIn("conservé", abrege({"message": brut, "head_sha": "a", "base_sha": "a"})[0])      # rien à conserver : rien d'affirmé
        self.assertEqual(abrege({"message": "Connexion perdue.", "head_sha": "a", "base_sha": "a"}), ("Connexion perdue.", ""))
        # D63 : la cause et le remède sont dits d'emblée, pas « un obstacle » ; le remède nommé existe à l'écran
        muet = "Les tests de ce projet ne fonctionnaient déjà pas avant la mission : « No module named pytest ». " + "x" * 200
        dit, entier = abrege({"message": muet, "head_sha": "a", "base_sha": "a"})
        self.assertIn("Remplacer la commande de tests", dit)
        self.assertEqual(entier, muet)
        from ai_coordinator_gui.views.missions_view import MissionsView
        missions = MissionsView(self.vm)
        self.addCleanup(missions.deleteLater)
        self.assertIn(missions.buttons["commands"].text(), dit)
        self.assertEqual(sans_balises("**Ce qui est signalé :** `x` vaut 2**3**2 et 2 ** 3"), "Ce qui est signalé : x vaut 232 et 2 ** 3")

    def test_l_accord_montre_l_effet_et_garde_le_texte_exact(self) -> None:
        from PySide6.QtWidgets import QMessageBox
        run = {"review": {"issues": [{"file": "calc.py", "description": "Détail.", "consequence": "Le total est faux."}]}}
        self.assertEqual(self.vm.coordination.reserves_simples(run, ["calc.py : Détail.", "Critère non atteint : Rapide", "Autre"]),
                         ["Le total est faux.", "Demande non remplie : Rapide", "Autre"])
        boxes: list = []

        def lire(box):
            boxes.append((box.detailedText(), box.defaultButton() is box.button(QMessageBox.StandardButton.No)))
            return QMessageBox.StandardButton.No
        with patch.object(QMessageBox, "exec", lire):
            self.assertFalse(self.win.missions_view._demander("a", "b", "calc.py : Détail."))
        self.assertEqual(boxes, [("calc.py : Détail.", True)])      # Entrée ne donne toujours jamais un accord

    def test_l_arret_est_explique_et_l_accord_demande_une_seule_fois(self) -> None:
        self.questions = []
        self.win.navigate_to("scoping")
        self.envoyer("Rends add plus claire")
        self.assertIn("2 à 6 appels à une IA, corrections comprises. Jetons : inconnus", self.view.prevision.text())
        self.assertFalse(self.view.prevision.isHidden())
        self.view.commandes_edit.setText("")
        self.view.confirmer_btn.click()
        missions, service = self.win.missions_view, self.vm.coordination
        run_id = missions._run_id
        self.attendre(lambda: not service.executing(run_id))
        run = service.runs.run(run_id)
        self.assertEqual(run["state"], "delivered", run["message"])
        self.assertTrue(missions.choices.isHidden())
        point = {"severity": "blocking", "fix": True, "nature": "resultat_faux", "usage": True, "reproduction": "1 et 2 donnent 4",
                 "consequence": "Le total affiché est faux.", "file": "calc.py", "description": "Détail technique.", "evidence": "add()"}
        service.runs.update_run(run_id, state="attention", finished_at=None, corrections=2,
                                review=run["review"] | {"verdict": "changes", "issues": [point]})
        missions.recharger()
        self.assertFalse(missions.choices.isHidden())
        said = " ".join(missions.choices_layout.itemAt(n).widget().text() for n in range(missions.choices_layout.count())
                        if hasattr(missions.choices_layout.itemAt(n).widget(), "text"))
        self.assertIn("Conseillé : ", said)
        self.assertIn("Au plus 1 correction", said)
        self.assertEqual(sum(missions.buttons[k].objectName() == "PrimaryButton" for k in ("resume", "force")), 1)
        asked: list[str] = []
        with patch.object(missions, "_demander", side_effect=lambda _title, text, detail="": asked.append(text + "|" + detail)):      # refusé : rien ne part
            missions.buttons["resume"].click()
            missions.buttons["force"].click()
        self.assertEqual(service.runs.run(run_id)["state"], "attention")
        self.assertIn("Au plus 1 correction", asked[0])
        self.assertIn("• Le total affiché est faux.", asked[1].split("|")[0])      # l'effet sous les yeux, le texte exact dans les détails
        self.assertEqual(asked[1].split("|")[1], "calc.py : Détail technique.")
        with patch.object(missions, "_demander", return_value=True), patch.object(service.engine, "deliver_anyway") as livrer:
            missions.buttons["force"].click()
        livrer.assert_called_once_with(run_id, ["calc.py : Détail technique."])      # exactement ce qui a été montré
        service.runs.update_run(run_id, state="delivered", accepted=None)      # livrée par une version qui ne notait pas l'accord
        missions._trust = None
        missions.recharger()
        self.attendre(lambda: missions._trust is not None and missions.buttons["integrate"].isEnabled())
        asked.clear()
        with patch.object(missions, "_demander", side_effect=lambda _title, text, detail="": asked.append(text + detail) and False):      # refusé
            missions.buttons["integrate"].click()
        self.assertEqual((service._acceptees(service.runs.run(run_id)), service.engine.integrated(run_id)), ([], ""))      # ni accord noté, ni intégration
        asked.clear()
        with patch.object(missions, "_demander", side_effect=lambda _title, text, detail="": asked.append(text + detail) or True), patch(
                "ai_coordinator_gui.views.missions_view.QMessageBox.information") as redite:
            missions.buttons["integrate"].click()
        self.assertEqual(len(asked), 1)      # une seule fenêtre : les réserves et l'intégration
        self.assertTrue("Détail technique." in asked[0] and "Ajouter ce résultat" in asked[0], asked)
        redite.assert_not_called()
        self.assertIn("a + b", (self.root / "calc.py").read_text(encoding="utf-8"))

    def test_parcours_complet(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        self.win.navigate_to("scoping")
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
        shown = {k: not c.isHidden() for k, c in self.win.missions_view.cells.items()}
        self.assertEqual(shown, {"elapsed": False, "left": False, "cost": False, "action": False})
        self.assertIn("  ·  ", self.win.missions_view.steps_count.text())      # la durée suit le déroulement, sous la synthèse
        self.assertTrue(self.win.missions_view.numbers.isHidden())
        with self.vm.coordination.runs.transaction() as db:
            db.execute("UPDATE runs SET spent=1.5 WHERE id=?", (run_id,))
        self.win.missions_view.recharger()
        self.assertFalse(self.win.missions_view.cells["cost"].isHidden())
        self.assertEqual(self.win.missions_view.metrics["cost"].text(), "1,50 €")
        self.assertIn("a + b", self.sh(self.root, "show", run["branch"] + ":calc.py"))
        missions = self.win.missions_view
        self.assertFalse(missions.buttons["integrate"].isHidden())
        # Sans dépôt distant, rien à envoyer ; avec un, l'envoi demande l'accord et ne touche que la branche de la mission.
        self.assertTrue(missions.buttons["publish"].isHidden())
        distant = self.tmp / "distant.git"
        self.sh(self.tmp, "init", "-q", "--bare", str(distant))
        self.sh(self.root, "remote", "add", "origin", str(distant))
        service = self.vm.coordination
        service._avec_distant.clear()
        missions.recharger()
        self.assertFalse(missions.buttons["publish"].isHidden())
        with patch.object(missions, "_demander", return_value=True):
            missions.buttons["publish"].click()
            self.attendre(lambda: not missions._deep_runner.busy() and missions.deep_text.text() != "Comparaison avec le dépôt distant.")
        self.assertIn("Envoyé sur le dépôt distant", missions.deep_text.text())
        # This command reads the bare repository created by this test under Git's explicit policy.
        refs = self.sh(distant, "-c", "safe.bareRepository=all", "for-each-ref", "--format=%(refname)")
        self.assertEqual(refs.strip(), "refs/heads/" + service.runs.runs()[0]["branch"])
        self.assertTrue(missions.buttons["publish"].isHidden())
        # L'accueil dit où en est la branche face au distant, après l'affichage du dossier.
        self.win._reread()
        self.attendre(lambda: not self.win._read_runner.busy() and bool(service.distant(str(self.root))))
        self.win.navigate_to("dashboard")
        self.win._watch()      # la réponse arrive seule sur l'accueil
        ligne = next(r for r in self.win._workspace[1]["base"]["rows"] if r[0] == "Branche")
        self.assertIn("branche jamais envoyée", ligne[2])
        box = "ai_coordinator_gui.views.missions_view.QMessageBox."
        with patch(box + "question", return_value=QMessageBox.StandardButton.Yes), patch(box + "information"):
            missions.buttons["integrate"].click()
        self.assertTrue(missions.buttons["integrate"].isHidden())  # déjà fait : plus proposé
        self.assertIn("Intégré dans", missions.notice.text())
        self.assertIn("reste à fusionner séparément", service.synthese(service.runs.run(run_id))["suite"])      # dit une fois, dans la synthèse
        self.assertNotIn("reste à fusionner", missions.notice.text())
        self.assertNotIn("Cliquez sur", service.message(service.runs.run(run_id)))      # déjà fait : l'y inviter serait faux
        # Le parcours Scripted a réellement produit un contrôle avancé indépendant :
        # il n'y a pas d'accord à programmer pour une preuve déjà acquise.
        from agents import ADVANCED, STANDARD
        from PySide6.QtWidgets import QLabel
        delivered = service.runs.run(run_id)
        self.assertTrue(service.advanced_review(run_id, run=delivered))
        planned_at = time.time() + 3600
        with self.assertRaisesRegex(ValueError, "Ce résultat ne peut plus"):
            service.plan_control(run_id, planned_at, expected_head=delivered["head_sha"])
        self.assertIsNone(service.planned_control(run_id))

        # Représentons ensuite un résultat historique relu au niveau courant (et non avancé).
        # Les preuves de l'auteur, de l'indépendance et de la révision restent cohérentes ;
        # seules les deux traces du niveau de contrôle changent dans ce profil de test.
        review = delivered["review"]
        review_step, = [step for step in service.runs.steps(run_id) if step["kind"] == "review"]
        self.assertEqual(review_step["level"], ADVANCED)
        self.assertTrue(review["independent"])
        self.assertEqual(review["commit"], delivered["head_sha"])
        service.runs.update_step(review_step["id"], level=STANDARD)
        service.runs.update_run(run_id, review=review | {"effective_level": STANDARD})
        historic = service.runs.run(run_id)
        self.assertFalse(service.advanced_review(run_id, run=historic))
        self.assertEqual(service.mise_en_garde(historic), "")  # le contrôle indépendant courant reste valable
        # La minuterie de 60 s lancerait ce contrôle dès maintenant, puisqu'une IA est libre : sur un PC lent,
        # elle passait pendant ce parcours. Le départ anticipé a ses propres tests (test_control_schedule.py).
        self.win._resume_timer.stop()
        service.plan_control(run_id, planned_at, expected_head=historic["head_sha"])
        # Intégrée, elle se replie, garde son contrôle programmé et ne bloque aucune nouvelle demande.
        self.win.navigate_to("dashboard")
        self.win.navigate_to("missions")
        self.assertTrue(missions.content.isHidden())
        self.assertFalse(missions.history.isHidden())
        self.assertEqual(service.planned_control(run_id), planned_at)
        self.assertTrue(any("contrôle indépendant programmé" in label.text()
                            for label in missions.history.findChildren(QLabel)))
        key = self.vm.coordination_project_id(self.vm.active_project_id)
        self.agent.frame = lambda c, p, base=self.agent.frame: base(c, p) | {"questions": []}
        self.agent.build = lambda c, p: (c / "calc.py").write_text((c / "calc.py").read_text(encoding="utf-8") + "# suite\n", encoding="utf-8") and "fait"
        framing = service.reflect(key, str(self.root), "Une autre demande")
        suivante = service.confirm(framing, key, str(self.root), "auto")
        self.attendre(lambda: not service.executing(suivante))
        self.assertEqual(service.runs.run(suivante)["state"], "delivered", service.runs.run(suivante)["message"])
        missions.recharger()
        self.assertEqual(missions._closed.count(run_id), 1)
        self.assertEqual(service.planned_control(run_id), planned_at)
        missions.ouvrir(run_id)      # le rapport reste accessible
        self.assertFalse(missions.content.isHidden())
        self.assertFalse(missions.buttons["report"].isHidden())
        self.win.navigate_to("agents")
        self.attendre(lambda: not self.win.agents_view._runner.busy())
        self.assertGreater(self.win.agents_view.coordinator.count(), 2)

    def test_cadrage_court_par_defaut_et_complet_a_la_demande(self) -> None:
        from PySide6.QtWidgets import QLabel

        from ai_coordinator_gui.views.scoping_view import SECTIONS, VISIBLE, travail
        from ai_coordinator_gui.widgets.collapsible_panel import CollapsibleTechPanel
        from coordinator import Store

        self.win.navigate_to("scoping")
        self.envoyer("Rends add plus claire")
        body = self.view.zone.widget()
        rows = body.findChildren(CollapsibleTechPanel)
        self.assertTrue(rows and not any(r.is_expanded() for r in rows))
        visible = "\n".join(l.text() for l in body.findChildren(QLabel) if l.isVisibleTo(body))
        everything = "\n".join(l.text() for l in body.findChildren(QLabel))
        payload = self.view._dernier["payload"]
        for question in payload["questions"]:  # une décision n'est jamais repliée
            self.assertIn(question, visible)
        for key in ("proposal", "critique", "acceptance", "requirements", "lots", "sources", "assumptions"):
            for value in payload[key]:
                self.assertIn(value, everything)
        # Aucun champ du cadrage ne peut disparaître de l'écran.
        shown = set(VISIBLE) | {"method"} | {k for _, keys in SECTIONS for k, _ in keys}
        self.assertLessEqual(set(Store.FRAMING_FIELDS) | set(Store.OPTIONAL_FRAMING_FIELDS), shown)
        self.assertEqual(self.view._liste("etapes", ["1 | standard | a.py | -", "2 | complex | b.py | 1", "3 | à préciser | - | -"], None),
                         "• Étape 1, courante : a.py\n• Étape 2, délicate, après 1 : b.py\n• Étape 3 : à préciser avant de commencer")
        self.assertIn("Rends add plus claire", visible)
        self.assertEqual(len(travail(payload, [f"Étape {n}" for n in range(9)])), 5)
        self.assertIn("5 autres étapes", travail(payload, [f"Étape {n}" for n in range(9)])[-1])

    def test_les_fondations_sont_rangees_par_categorie_avec_leur_source(self) -> None:
        from PySide6.QtWidgets import QLabel, QPushButton

        from ai_coordinator_gui.widgets.disclosure_row import DisclosureRow

        original = self.agent.frame
        self.agent.frame = lambda cwd, prompt: original(cwd, prompt) | {
            "method": ["exigences | ajouter | - | Montants en centimes [README.md:3]", "vision | ajouter | - | Une calculatrice claire"],
            "assumptions": ["Contradiction dans vos documents : README.md dit 2, NOTES.md dit 3."]}
        self.win.navigate_to("scoping")
        self.envoyer("Rends add plus claire")
        body = self.view.zone.widget()
        rows = {r._title: r for r in body.findChildren(DisclosureRow)}
        self.assertEqual([t for t in rows if t in ("Vision", "Cahier des charges")], ["Vision", "Cahier des charges"])
        self.assertIn("1 à connaître", rows["Contradictions dans vos documents"].meta_label.text())
        row = rows["Cahier des charges"]
        self.assertEqual((row.meta_label.text(), row.body_layout.count()), ("1 nouveau", 0))
        row.toggle_btn.click()
        said = lambda: "\n".join(l.text() for l in row.body_widget.findChildren(QLabel))
        self.assertIn("Montants en centimes", said())
        self.assertNotIn("README.md:3", said())
        row.body_widget.findChild(QPushButton).click()
        self.assertIn("README.md:3", said())

    def test_le_quota_affiche_vient_du_fournisseur_ou_n_a_pas_de_jauge(self) -> None:
        from ai_coordinator_gui.widgets.facts import quotas

        self.assertEqual(quotas("5 h : 11 % utilisé (renouvellement le 24/12/2026 à 17:40) · semaine : 53 % utilisé"),
                         [("Quota 5 h", 11.0, "renouvellement le 24/12/2026 à 17:40"), ("Quota hebdomadaire", 53.0, "")])
        self.assertEqual(quotas("Communiqué après le premier appel") + quotas(""), [])

    def test_le_cout_de_chaque_etape_est_dit_sans_rien_inventer(self) -> None:
        service = self.vm.coordination
        steps = [{"id": n, "kind": kind, "duration_s": s} for n, (kind, s) in enumerate((("framing", 40.0), ("planning", 0.0), ("tests", 8.0), ("review", 9.0)))]
        call = {"step_id": 3, "tokens_in": 10, "tokens_out": 1024}
        with patch.object(service.runs, "calls", return_value=[call]), patch.object(service.runs, "framing_calls", return_value=[]):
            self.assertEqual(service.couts({"id": "x", "framing_id": "f"}, steps), [
                "Proposition : 40 s, jetons non mesurés", "Vérifications : 8 s, sans IA", "Contrôle : 9 s, 1 appel, 1\u202f024 jetons produits"])

    def test_la_duree_restante_dit_son_effectif_ou_pourquoi_elle_est_inconnue(self) -> None:
        from ai_coordinator_gui.views.missions_view import left_text, scope_text

        basis = lambda raison=None, mesures=7, vues=None: {"mesures": mesures, "raison": raison, "vues": vues, "minimum": 5}
        self.assertEqual(left_text({"left": None, "left_basis": None}), "")      # hors d'une mission en cours
        self.assertEqual(left_text({"left": None, "left_basis": basis("peu", 4, 4)}), "Inconnue : 4 mesures comparables, il en faut 5")
        self.assertEqual(left_text({"left": None, "left_basis": basis("peu", 0, 0)}), "Inconnue : 0 mesure comparable, il en faut 5")
        self.assertEqual(left_text({"left": None, "left_basis": basis("irreguliers", 5, 5)}), "Inconnue : durées trop irrégulières")
        self.assertEqual(left_text({"left": (600.0, 1500.0), "left_basis": basis()}), "10 à 25 min, d’après 7 étapes comparables")
        self.assertEqual(left_text({"left": (30.0, 60.0), "left_basis": basis(mesures=5)}), "Moins de 2 min, d’après 5 étapes comparables")
        steps = [{"state": "completed"}, {"state": "skipped"}, {"state": "pending"}, {"state": "running"}]
        self.assertEqual(scope_text({"progress_scope": "étapes terminées sur prévues", "steps": steps}), "Étapes traitées sur prévues : 2 sur 4 (dont 1 non nécessaire)")

    def test_la_consommation_ne_compte_que_les_missions_acceptees(self) -> None:
        import sqlite3

        from method import ACCEPTE

        service, seen = self.vm.coordination, []
        issues = {"a": "prouvé", "b": "à vérifier", "c": ACCEPTE}
        cumul = {"missions": 2, "absentes": 0, "euros": 0.25, "euros_inconnus": ["Muette"], "etapes": [
            {"etape": "tests", "missions": 2, "duree_s": 8.0, "appels": 0, "jetons_lus": 0, "jetons_produits": 0},
            {"etape": "planning", "missions": 2, "duree_s": 0.0, "appels": 0, "jetons_lus": 0, "jetons_produits": 0},
            {"etape": "development", "missions": 2, "duree_s": 30.0, "appels": 2, "jetons_lus": None, "jetons_produits": 1024,
             "euros": 0.25, "euros_inconnu": True},
            {"etape": "review", "missions": 2, "duree_s": 9.0, "appels": 1, "jetons_lus": 10, "jetons_produits": 5,
             "euros": 0.1, "euros_inconnu": False}]}
        with patch.object(service.runs, "runs", return_value=[{"id": k, "state": "delivered"} for k in issues]), \
                patch.object(service, "_issue", side_effect=lambda run: issues[run["id"]]), \
                patch("telemetrie.accepted_costs", side_effect=lambda _path, ids: seen.append(ids) or cumul):
            self.assertEqual(service.consommation("p"), [
                "2 missions acceptées, IA gratuites comprises", "Vérifications : 8 s, sans IA",
                "Réalisation : 30 s, 2 appels, jetons lus : non communiqués, jetons produits : 1\u202f024, euros : non communiqués (0,25 € connus)",
                "Contrôle : 9 s, 1 appel, jetons lus : 10, jetons produits : 5, euros : 0,10 €",
                "Euros constatés au total : inconnus ; montants connus : 0,25 € ; non communiqués pour Muette"])
        self.assertEqual(seen, [["a", "c"]])      # livrée mais seulement « à vérifier » : jamais comptée
        # Toute la dépense inconnue : jamais « 0,00 € ».
        muette = {"missions": 1, "absentes": 0, "euros": 0.0, "euros_inconnus": ["Muette"], "etapes": [
            {"etape": "development", "missions": 1, "duree_s": 30.0, "appels": 1, "jetons_lus": None, "jetons_produits": None,
             "euros": 0.0, "euros_inconnu": True}]}
        with patch.object(service.runs, "runs", return_value=[{"id": "a", "state": "delivered"}]), \
                patch.object(service, "_issue", return_value="prouvé"), \
                patch("telemetrie.accepted_costs", return_value=muette):
            lignes = service.consommation("p")
        self.assertEqual(lignes[-2:], ["Réalisation : 30 s, 1 appel, jetons lus : non communiqués, jetons produits : non communiqués, euros : non communiqués",
                                       "Euros constatés au total : inconnus ; non communiqués pour Muette"])
        self.assertFalse(any("0,00 €" in ligne for ligne in lignes))
        # Tout connu, IA gratuite comprise : un vrai total.
        connu = {"missions": 1, "absentes": 0, "euros": 0.0, "euros_inconnus": [], "etapes": [
            {"etape": "development", "missions": 1, "duree_s": 30.0, "appels": 1, "jetons_lus": 300, "jetons_produits": 40,
             "euros": 0.0, "euros_inconnu": False}]}
        with patch.object(service.runs, "runs", return_value=[{"id": "a", "state": "delivered"}]), \
                patch.object(service, "_issue", return_value="prouvé"), \
                patch("telemetrie.accepted_costs", return_value=connu):
            self.assertEqual(service.consommation("p")[-1], "Euros constatés au total : 0,00 €")
        # Total enregistré, répartition par étape absente (mission ancienne) : le total reste connu, la répartition est dite.
        ancienne = {"missions": 1, "absentes": 0, "euros": 0.4, "euros_inconnus": [], "etapes": [
            {"etape": "development", "missions": 1, "duree_s": 30.0, "appels": 1, "jetons_lus": 300, "jetons_produits": 40,
             "euros": 0.0, "euros_inconnu": True}]}
        with patch.object(service.runs, "runs", return_value=[{"id": "a", "state": "delivered"}]), \
                patch.object(service, "_issue", return_value="prouvé"), \
                patch("telemetrie.accepted_costs", return_value=ancienne):
            lignes = service.consommation("p")
        self.assertEqual(lignes[-2:], ["Réalisation : 30 s, 1 appel, jetons lus : 300, jetons produits : 40, euros : non communiqués",
                                       "Euros constatés au total : 0,40 € ; répartition par étape incomplète"])
        with patch.object(service.runs, "runs", return_value=[]):
            self.assertEqual(service.consommation("p"), ["Aucune mission acceptée"])
        with patch("telemetrie.accepted_costs", side_effect=sqlite3.OperationalError("verrou")), \
                patch.object(service.runs, "runs", return_value=[{"id": "a", "state": "delivered"}]), \
                patch.object(service, "_issue", return_value="prouvé"):
            self.assertTrue(service.consommation("p")[0].startswith("Consommation illisible"))

    def test_les_rejets_sont_visibles_meme_sans_mission_acceptee(self) -> None:
        from framing import archive_rejected
        service = self.vm.coordination
        archive_rejected(Path(service.store.path).parent, "p", "oversized", "private",
                         metadata_only=True, measure={"duration_s": 12, "cost": 0.0,
                             "usage": {"input_tokens": 100, "output_tokens": 20}})
        with patch.object(service.runs, "runs", return_value=[]):
            lines = service.consommation("p")
        self.assertEqual(lines[0], "Aucune mission acceptée")
        self.assertIn("1 appel(s)", lines[1])
        self.assertIn("jetons lus : 100", lines[1])
        self.assertIn("non additionnable", lines[1])

    def test_le_controle_affiche_les_faits_de_la_mission(self) -> None:
        run = {"tests": {"results": [{"status": "passed", "output": "1692 passed, 10 skipped in 3s"}, {"status": "failed", "output": "14 passed in 1s"}]},
               "review": {"summary": "Bien.", "agent": "claude", "independent": False,
                          "issues": [{"severity": "blocking", "description": "A"}, {"severity": "minor", "description": "B"}],
                          "criteria": [{"criterion": "C", "status": "met"}, {"criterion": "D", "status": "unverified"}]}}
        found = self.vm.coordination.controle(run)
        self.assertEqual((found["tests"], found["verifications"], found["lancees"], found["bloquants"], found["independant"]), (1692, 1, 2, 1, False))
        self.assertEqual([c["criterion"] for c in found["ouverts"]], ["D"])
        self.assertEqual(self.vm.coordination.controle({"tests": None, "review": None})["tests"], None)

    def test_la_mission_livree_montre_d_abord_ce_qui_reste_ouvert(self) -> None:
        """rc16 : rien de grave n'est replié, et l'accord demandé dit quand le contrôle n'est pas indépendant."""
        from PySide6.QtWidgets import QApplication, QLabel

        service, missions, self.questions = self.vm.coordination, self.win.missions_view, []
        key = self.vm.coordination_project_id(self.vm.active_project_id)
        run_id = service.confirm(service.reflect(key, str(self.root), "Rends add plus claire"), key, str(self.root), "")
        self.attendre(lambda: not service.executing(run_id))
        run = service.runs.run(run_id)
        run["review"] = {**(run["review"] or {}), "independent": False, "summary": "Le travail atteint l'objectif. Aucun essai réel.",
                         "issues": [{"severity": "minor", "file": "a.py", "description": "Le délai est long. Il reste acceptable."}],
                         "criteria": [{"criterion": "Prix juste", "status": "unverified", "evidence": ""}]}
        run["tests"] = {"results": [{"command": "pytest -q", "status": "failed", "output": "", "code": 1, "duration_s": 1.0, "nouveaux": ["t.py::a"]}]}
        self.win.show()
        self.win.navigate_to("missions")
        missions._result = None
        missions._controle(run, service.runs.steps(run_id))
        missions.synthese.montrer(missions._synthese(run, {}))
        QApplication.sendPostedEvents()
        lu = lambda w: "\n".join(l.text() for l in w.findChildren(QLabel) if l.isVisibleTo(w))
        said, premier = lu(missions.result), lu(missions.synthese)
        for words in ("Anomalies et remarques", "1 point à régler. 1 remarque, 1 point à vérifier à l'usage.", "Votre intervention est nécessaire",
                      "Tests du projet : nouveau, apparu pendant la mission."):
            self.assertIn(words, said)      # un échec nouveau ouvre son volet de lui-même
        self.assertNotIn("t.py::a", said)                           # la commande et sa preuve restent repliées
        tout = [l.text() for l in missions.result.findChildren(QLabel)]
        self.assertTrue(all(any(w in t for t in tout) for w in ("échec : t.py::a", "Prix juste", "Il reste acceptable.")), tout)      # rien n'est perdu
        for words in ("un problème reste à régler", "Aucun essai réel.", "Tests du projet : nouveau", "À vérifier à l'usage : Prix juste",
                      "contrôle non indépendant", "À vous : lisez"):
            self.assertIn(words, premier)
        self.assertNotIn("pytest", premier)
        self.assertIn("n'est pas indépendant", service.mise_en_garde(run))
        self.assertEqual(service.mise_en_garde({**run, "review": {"independent": True}}), "")
        accueil = self.win.dashboard_view
        self.win.navigate_to("dashboard")
        self.win._update_workspace()
        dit = " ".join(l.text() for l in accueil.mission_box.findChildren(QLabel))
        self.assertIn(service.titre(service.runs.run(run_id)), dit)      # le même titre court partout
        self.win.navigate_to("missions")
        self.assertTrue(missions.steps_box.isHidden() and not missions.steps_link.isHidden())
        missions.steps_link.click()
        self.assertFalse(missions.steps_box.isHidden())

    def test_un_resultat_fusionne_ailleurs_n_est_plus_propose(self) -> None:
        service = self.vm.coordination
        key = self.vm.coordination_project_id(self.vm.active_project_id)
        self.questions = []
        run_id = service.confirm(service.reflect(key, str(self.root), "Rends add plus claire"), key, str(self.root), "")
        self.attendre(lambda: not service.executing(run_id))
        service.fiabilite(run_id)
        self.assertEqual(service.engine.integrated(run_id), "")                 # rien d'établi : l'intégration reste proposée
        self.sh(self.root, "merge", "-q", "--ff-only", service.runs.run(run_id)["branch"])
        for _ in range(2):
            service.fiabilite(run_id)
        run = service.runs.run(run_id)
        self.assertIn("contenait déjà", service.engine.integrated(run_id))
        self.assertEqual(sum("contenait déjà" in e["message"] for e in service.runs.events(run_id)), 1)      # noté une fois
        self.assertIn("Intégrée à votre projet", service.synthese(run)["titre"])
        self.assertIn(run_id, [r["id"] for r in service.closes([run])])

    def test_une_mission_en_pause_dont_le_travail_est_dans_le_projet_se_clot(self) -> None:
        """Vu le 27/12 : reprise et corrigée par une autre mission, elle restait « Suspendue » après la fusion."""
        service, missions = self.vm.coordination, self.win.missions_view
        key = self.vm.coordination_project_id(self.vm.active_project_id)
        self.questions = []
        run_id = service.confirm(service.reflect(key, str(self.root), "Rends add plus claire"), key, str(self.root), "")
        self.attendre(lambda: not service.executing(run_id))
        service.runs.update_run(run_id, state="suspended", finished_at=None, auto_resume=0, message="À votre demande. Le travail terminé est conservé.")
        etat = lambda: service.runs.run(run_id)["state"]
        service.resume_due()
        self.assertEqual(etat(), "suspended")                 # pas dans le projet : elle attend toujours
        self.sh(self.root, "merge", "-q", "--ff-only", service.runs.run(run_id)["branch"])
        fait = next(s for s in service.runs.steps(run_id) if s["kind"] == "development")
        service.runs.update_step(fait["id"], state="pending")
        service.resume_due()
        self.assertEqual(etat(), "suspended")                 # un lot reste à faire : une fusion partielle ne la clôt pas
        service.runs.update_step(fait["id"], state="completed")
        # Mission 014, attendu 1 : la reprise automatique, réglage par défaut, ne retient plus un travail déjà présent.
        service.runs.update_run(run_id, auto_resume=1, resume_at=time.time() + 3600)
        avant = self.sh(self.root, "rev-parse", "HEAD")
        for _ in range(2):
            service.resume_due()
        run = service.runs.run(run_id)
        self.assertEqual(run["state"], "cancelled")
        self.assertEqual(sum("contenait déjà" in e["message"] for e in service.runs.events(run_id)), 1)
        self.assertEqual(self.sh(self.root, "rev-parse", "HEAD"), avant)      # le projet n'est que lu
        self.assertEqual(service.synthese(run)["titre"], "Travail déjà dans votre projet")
        self.assertIn(run_id, [r["id"] for r in service.closes([run])])
        self.win.navigate_to("missions")
        missions.ouvrir(run_id)
        self.assertEqual(missions.counts["En attente"].text(), "0")
        self.assertTrue(missions.buttons["resume"].isHidden() and missions.buttons["stop"].isHidden())
        self.assertNotIn("Le projet est inchangé", missions.notice.text())

    def test_l_accord_sur_les_missions_suivantes_est_explicite_et_se_retire(self) -> None:
        """G1-CHAIN-01 : la case n'apparaît que si une suite est annoncée, n'est jamais cochée d'avance et se retire ensuite."""
        service, missions = self.vm.coordination, self.win.missions_view
        self.questions = []
        cadre = self.agent.frame
        self.agent.frame = lambda cwd, prompt: cadre(cwd, prompt) | {"method": ["route | ajouter | - | Reste à faire : Documenter add"]}
        self.envoyer("Rends add plus claire")
        self.assertFalse(self.view.enchainer.isHidden())
        self.assertFalse(self.view.enchainer.isChecked())
        self.assertEqual(self.view.suites_label.text(), "Ensuite : 2. Documenter add")      # l'accord porte sur ce qui est lu
        self.view.enchainer.setChecked(True)
        self.view.confirmer_btn.click()
        run_id = service.runs.runs()[0]["id"]
        self.attendre(lambda: not service.executing(run_id))
        self.win.navigate_to("missions")
        missions.ouvrir(run_id)
        self.assertFalse(missions.buttons["suite"].isHidden())
        self.assertIn("sans nouvelle confirmation : Documenter add", missions.notice.text())
        missions.buttons["suite"].click()
        self.assertTrue(missions.buttons["suite"].isHidden())
        self.assertIn("arrêté l'enchaînement", missions.notice.text())
        self.assertIsNone(service.enchainer())

    def test_sans_suite_annoncee_aucun_accord_n_est_demande(self) -> None:
        self.questions = []
        self.envoyer("Rends add plus claire")
        self.assertTrue(self.view.enchainer.isHidden())
        self.view.confirmer_btn.click()
        service = self.vm.coordination
        run = service.runs.runs()[0]
        self.assertNotIn("objectif", run["tools"])
        self.attendre(lambda: not service.executing(run["id"]))

    def test_mission_014_la_file_part_seule_quand_la_precedente_est_dans_le_projet(self) -> None:
        """Vu le 28/12 : la précédente, fusionnée hors de l'application avec la reprise automatique active, retenait la file
        sous « Intervention requise : À démarrer » et un bouton « Reprendre »."""
        service, missions = self.vm.coordination, self.win.missions_view
        key = self.vm.coordination_project_id(self.vm.active_project_id)
        self.questions = []
        first = service.confirm(service.reflect(key, str(self.root), "Rends add plus claire"), key, str(self.root), "")
        self.attendre(lambda: not service.executing(first))
        second = service.confirm(service.reflect(key, str(self.root), "Rends add plus lisible"), key, str(self.root), "")
        self.attendre(lambda: not service.executing(second))
        service.runs.update_run(first, state="suspended", finished_at=None, auto_resume=1, resume_at=time.time() + 3600,
                                message="Forfait épuisé.")
        service.runs.update_run(second, state="queued", finished_at=None, tools={"apres": first}, message="")
        now = service.overview(second)["now"]
        self.assertEqual((now["kind"], now["action"]), ("file", "Aucune"))
        self.assertEqual(now["title"], f"Démarre seule après « {service.titre(service.runs.run(first))} »")
        self.assertIn("Forfait épuisé.", now["lines"][0])                        # la cause du blocage de la précédente
        self.assertTrue(now["lines"][1].startswith("Elle attend : Reprise automatique le "))
        self.win.navigate_to("missions")
        missions.ouvrir(second)
        self.assertTrue(missions.buttons["resume"].isHidden())                  # elle démarre seule : rien à reprendre
        self.assertEqual(missions.state.text(), "En attente")
        with patch.object(service, "start") as start:
            self.assertEqual(service.resume_due(), [])                          # travail absent : rien n'est clos ni démarré
            self.assertEqual(service.runs.run(first)["state"], "suspended")
            self.sh(self.root, "merge", "-q", "--ff-only", service.runs.run(first)["branch"])
            self.assertEqual(service.resume_due(), [second])                    # sans aucun clic
        start.assert_called_once_with(second, alone=True)
        prior = service.runs.run(first)
        self.assertEqual(prior["state"], "cancelled")
        self.assertIn("déjà dans votre projet", prior["message"])

    def test_les_anomalies_disent_ce_qui_est_corrige_ouvert_ou_facultatif(self) -> None:
        """QF9 : une phrase, l'intervention attendue, puis des groupes ; un constat corrigé change de groupe sans disparaître."""
        service = self.vm.coordination
        grave = {"severity": "blocking", "nature": "resultat_faux", "file": "a.py", "description": "Le total ignore la dernière ligne du fichier importé."}
        mineur = {"severity": "minor", "nature": "demande_non_tenue", "file": "a.py", "description": "La durée totale manque dans le résumé.", "consequence": "Aucune : simple confort."}
        run = {"id": "m", "state": "running", "head_sha": "v1", "accepted": None, "controls": [], "corrections": 0, "baseline": [], "tests": {"commit": "v1", "results": []},
               "review": {"commit": "v1", "agent": "claude", "verdict": "changes", "summary": "", "issues": [grave, mineur, {**mineur, "description": "La durée totale manque toujours dans le résumé affiché."}],
                          "criteria": [{"criterion": "Import complet", "status": "unmet", "evidence": ""}, {"criterion": "Essai réel", "status": "unverified", "evidence": ""}]}}
        steps = [{"kind": "correction", "state": "running", "detail": None}]
        envoi = {"defauts": [{"correction": 1, "constats": ["a.py : " + grave["description"], "Critère non atteint : Import complet", "python -m pytest échoue. Nouveaux échecs : t."]}]}
        def lire(run, steps, joined=""):
            with patch.object(service.engine, "integrated", return_value=joined), patch.object(service, "restitution", return_value={"imprevus": []}):
                vue = service.bilan(run, steps)
            return vue, {g["titre"]: len(g["lignes"]) for g in vue["groupes"]}
        vue, groupes = lire(run, steps)
        self.assertEqual(groupes, {"En cours de correction": 2, "À vérifier": 1, "Remarques": 1})      # le constat redit n'est compté qu'une fois
        self.assertIn("Aucune intervention nécessaire", vue["action"])
        corrige = {**run, "head_sha": "v2", "corrections": 1}
        vue, groupes = lire(corrige, [{**steps[0], "state": "completed", "detail": envoi}])
        self.assertEqual((groupes.get("À régler"), groupes["Corrigé, à confirmer par le prochain contrôle"]), (None, 3))      # pas encore relu : rien n'est dit corrigé
        relu = {**corrige, "state": "delivered", "tests": {"commit": "v2", "results": [{"command": "python -m pytest", "status": "passed", "output": "", "code": 0}]},
                "review": {**run["review"], "commit": "v2", "verdict": "approved", "issues": [mineur],
                           "criteria": [{"criterion": "Import complet", "status": "met", "evidence": "x"}, {"criterion": "Essai réel", "status": "unverified", "evidence": ""}]}}
        fini = [{**steps[0], "state": "completed", "detail": envoi}]
        vue, groupes = lire(relu, fini)
        self.assertEqual(groupes, {"À vérifier": 1, "Remarques": 1, "Corrigé pendant la mission": 3})
        self.assertTrue(vue["phrase"].startswith("Aucun blocage. 3 corrections faites automatiquement"), vue["phrase"])
        self.assertIn("nouvelle demande", vue["action"])
        self.assertIn("décision d'intégration reste attendue", vue["action"])
        sans_ecart = {**relu, "review": {**relu["review"], "issues": []}}
        action = lire(sans_ecart, fini)[0]["action"]
        self.assertIn("Aucune correction bloquante", action)
        self.assertIn("décision d'intégration reste attendue", action)
        self.assertIn("vérifier à l'usage", action)
        self.assertNotIn("Aucune intervention nécessaire", action)
        self.assertFalse(any(g["ouvert"] for g in vue["groupes"]))
        self.assertEqual(vue["groupes"][1]["lignes"][0]["dit"], mineur["description"])                  # « Aucune : … » n'apprend rien
        retenu = {**relu, "review": {**relu["review"], "issues": [grave], "criteria": []}}
        vue, groupes = lire(retenu, fini)
        self.assertEqual((groupes["À régler"], vue["ton"], vue["groupes"][0]["ouvert"]), (1, "status_alert", True))
        self.assertNotIn(grave["description"], [l["dit"] for g in vue["groupes"][1:] for l in g["lignes"]])      # encore signalé : jamais dit corrigé
        accepte = {**retenu, "accepted": {"commit": "v2", "reserves": ["a.py : " + grave["description"]]}}
        vue, groupes = lire(accepte, fini)
        self.assertEqual((groupes.get("À régler"), groupes["Réserves que vous avez acceptées"], vue["ton"]), (None, 1, "status_wait"))
        self.assertIn("en haut de l'écran", lire({**retenu, "state": "attention"}, fini)[0]["action"])
        self.assertIn("déjà dans votre projet", lire(retenu, fini, "Intégré.")[0]["action"])

    def test_la_synthese_suit_le_meme_principe_dans_chaque_etat(self) -> None:
        """QF9 : une conclusion, au plus trois points, une action ; jamais une commande, et « livrée » n'est pas « intégrée »."""
        service, engine = self.vm.coordination, self.vm.coordination.engine
        key = self.vm.coordination_project_id(self.vm.active_project_id)
        frame = self.agent.frame
        self.agent.frame = lambda c, p: frame(c, p) | {"questions": []}
        run_id = service.confirm(service.reflect(key, str(self.root), "Rends add plus claire"), key, str(self.root), "")
        self.attendre(lambda: not service.executing(run_id))
        base = service.runs.run(run_id)
        controle = {"agent": "claude", "independent": True, "summary": "Fait. Bien. Long.", "issues": [], "criteria": []}
        ancien = {"command": r"C:\\x\\python.exe -m pytest -q", "status": "failed", "output": "", "code": 1, "duration_s": 1.0, "deja_avant": ["t.py::a"]}
        dire = lambda trust=None, **k: service.synthese({**base, "review": controle, "tests": {"results": []}, "accepted": None, **k}, trust)
        # D66 : pas encore dans le projet, même contrôlé : « En attente d'intégration », en jaune, la décision vous revient.
        self.assertEqual((dire()["titre"], dire()["ton"], dire()["resultat"]), ("En attente d’intégration, contrôlée", "status_wait", "Fait. Bien."))
        self.assertIn("n'a pas changé", dire()["suite"])
        self.assertNotIn("0 blocage.", [p for p, _ in dire()["points"]])      # aucune vérification réelle : jamais le zéro vert
        deja = dire(tests={"results": [ancien, ancien]})
        # Des échecs antérieurs à la mission ne rendent jamais la synthèse rouge : jaune, l'intégration seule vous attend.
        self.assertEqual((deja["titre"], deja["ton"], sum("déjà avant" in p for p, _ in deja["points"])),
                         ("En attente d’intégration, contrôlée", "status_wait", 1))      # dit une fois, pas par commande
        self.assertEqual(dire(tests={"results": [{**ancien, "deja_avant": [], "nouveaux": ["t.py::b"]}]})["ton"], "status_alert")
        self.assertEqual(dire(tests={"results": [{**ancien, "deja_avant": []}]})["ton"], "status_alert")      # origine inconnue : jamais rassurant
        self.assertEqual(dire(review={**controle, "independent": False})["ton"], "status_wait")
        self.assertIn("bloquée", dire({"bloque": True})["suite"])
        self.assertIn("Aucun contrôle", dire(review=None)["points"][0][0])
        self.assertEqual(dire(state="cancelled")["titre"], "Mission arrêtée")
        self.assertEqual(dire(head_sha=base["base_sha"])["titre"], "Terminée, sans changement")
        self.assertIsNone(dire(state="running"))
        self.assertFalse([p for vue in (deja, dire()) for p, _ in vue["points"] if ".exe" in p or "pytest" in p])
        with patch.object(engine, "integrated", return_value="Intégré dans main."):
            self.assertEqual((dire()["titre"], dire()["suite"]), ("Intégrée à votre projet", "Aucune action requise."))
            reserve = dire(accepted={"commit": base["head_sha"], "reserves": ["x"]})
            # Intégrée et acceptée : verte, sans point orange, même avec une réserve historique.
            self.assertEqual((reserve["titre"], reserve["ton"]), ("Intégrée à votre projet, réserve acceptée", "status_ok"))
            self.assertFalse([said for said, tone in reserve["points"] if "acceptées" in said and tone in ("status_alert", "status_wait")])
            # Un vrai blocage non accepté reste visible : jamais de vert par indulgence.
            grave = {"severity": "blocking", "nature": "resultat_faux", "file": "a.py", "description": "Le total est faux."}
            reel = dire(review={**controle, "issues": [grave]}, accepted={"commit": base["head_sha"], "reserves": ["x"]})
            self.assertEqual((reel["ton"], reel["titre"]), ("status_wait", "Intégrée à votre projet, avec des réserves"))
        # Non intégrée : l'accord est donné mais l'intégration attend encore : orange.
        self.assertEqual(dire(accepted={"commit": base["head_sha"], "reserves": ["x"]})["ton"], "status_wait")

    def test_bilan_vert_sans_faux_blocage_pour_une_mission_integree_et_acceptee(self) -> None:
        """Intégrée + réserve acceptée : ton vert, aucun groupe « À régler », aucun blocage compté ; non intégrée : orange."""
        service = self.vm.coordination
        grave = {"severity": "blocking", "nature": "resultat_faux", "file": "a.py", "description": "Le total ignore la dernière ligne."}
        run = {"id": "m", "state": "delivered", "head_sha": "v2", "base_sha": "v0", "accepted": {"commit": "v2", "reserves": ["a.py : " + grave["description"]]},
               "controls": [], "corrections": 0, "baseline": [], "plan": [],
               "tests": {"commit": "v2", "results": [{"command": "python -m pytest", "status": "passed", "output": "", "code": 0}]},
               "review": {"commit": "v2", "agent": "claude", "independent": True, "verdict": "approved", "summary": "", "issues": [grave], "criteria": []}}
        def lire(joined: str):
            with patch.object(service.engine, "integrated", return_value=joined), patch.object(service, "restitution", return_value={"imprevus": []}):
                vue = service.bilan(run, [])
            return vue, {g["titre"]: g for g in vue["groupes"]}
        vue, groupes = lire("Intégré.")
        self.assertNotIn("À régler", groupes)
        self.assertTrue(vue["phrase"].startswith("Aucun blocage."), vue["phrase"])
        self.assertEqual((vue["ton"], groupes["Réserves que vous avez acceptées"]["ton"]), ("status_ok", "text_secondary"))
        vue, groupes = lire("")
        self.assertEqual((vue["ton"], groupes["Réserves que vous avez acceptées"]["ton"]), ("status_wait", "status_wait"))

    def test_les_tests_lances_a_la_main_s_arretent_et_leur_detail_nomme_la_version(self) -> None:
        import sys
        import time
        import uuid

        from PySide6.QtWidgets import QLabel

        page, engine = self.win.quality_view, self.vm.coordination.engine
        # Avec MXC, les copies de travail sont dans un dossier commun à tous les essais lancés en même temps.
        engine.work = work = engine.work / f"essai-{uuid.uuid4().hex[:8]}"
        self.addCleanup(lambda: work.is_dir() and work.rmdir())
        self.win.show()
        self.win.navigate_to("quality")
        self.attendre(lambda: page._snapshot is not None)
        page.tests_edit.setPlainText(f'"{sys.executable}" -c "import time; time.sleep(60)"')
        start = time.monotonic()
        page.tests_run_btn.click()
        self.assertTrue(page.tests_stop_btn.isVisible())
        self.attendre(lambda: list(work.glob("mesure-*/*")))
        page.tests_stop_btn.click()
        self.attendre(lambda: not page._tests.busy())
        self.assertLess(time.monotonic() - start, 30)
        self.assertFalse(page.tests_stop_btn.isVisible())
        self.assertEqual(list(work.glob("mesure-*")), [])
        page._show_details({"commit": "abcdef1234", "results": [{"status": "passed", "duration_s": 3.0, "command": "pytest --deselect a::b",
                            "output": "SKIPPED [2] t.py:1: sans compilateur\n5 passed, 2 skipped, 1 deselected in 3.0s"}]}, None, True)
        said = "\n".join(l.text() for l in page.tests_details.body_widget.findChildren(QLabel) if not l.isHidden())
        for words in ("Version actuelle du projet · version abcdef12", "5 réussis", "Ignorés par le projet : sans compilateur (2)", "Écartés par la commande : a::b"):
            self.assertIn(words, said)

    CHOIX = ["Q1 | recommander | Garder le nom | moins de changements", "Q1 | alternative | Renommer | code à reprendre",
             "Q1 | expliquer | - | Le nom sert ailleurs dans le code."]

    def _avec_choix(self, **more) -> None:
        original = self.agent.frame
        self.agent.frame = lambda cwd, prompt: original(cwd, prompt) | {"choices": self.CHOIX} | more

    def _bouton(self, text: str, rank: int = 0):
        from PySide6.QtWidgets import QPushButton

        return [b for b in self.view.zone.widget().findChildren(QPushButton) if b.text() == text][rank]

    def test_comparaison_s3_lisible_et_consultable_sans_analyse_supplementaire(self) -> None:
        from PySide6.QtWidgets import QLabel
        from ai_coordinator_gui.widgets.disclosure_row import DisclosureRow

        self.questions = []
        original = self.agent.frame
        self.agent.frame = lambda c, p: original(c, p) | {"critique": [
            "Voie | stockage | conserver | Fichier actuel | retenue | simplicité | hypothèse | coût nul",
            "Voie | stockage | simplifier | Retirer le cache | écartée | perte de performance | hypothèse | à mesurer",
            "Voie | stockage | autre | Base locale | à tester | reprise possible | hypothèse | retour au fichier",
        ]}
        self.win.navigate_to("scoping")
        self.envoyer("Évaluer le stockage")
        rows = [r for r in self.view.zone.widget().findChildren(DisclosureRow)
                if r._title == "Décisions et alternatives examinées"]
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertFalse(row.is_expanded())
        row.toggle()
        said = "\n".join(l.text() for l in row.body_widget.findChildren(QLabel))
        for words in ("stockage", "Fichier actuel", "Proposée, non adoptée", "Retirer le cache",
                      "Écartée", "perte de performance", "Base locale", "À tester",
                      "Hypothèse non mesurée", "retour au fichier"):
            self.assertIn(words, said)
        self.assertNotIn("Voie |", said)
        self.assertEqual(len(self.prompts), 1)
        self.assertTrue(self.view.confirmer_btn.isEnabled())

    def test_choix_s3_contradictoires_restent_en_reponse_libre(self) -> None:
        self._avec_choix(choices=self.CHOIX + [
            "Q1 | recommander | Troisième choix | autre décision"])
        self.win.navigate_to("scoping")
        self.envoyer("Rends add plus claire")
        self.assertFalse(self.view._boutons_choix[1])
        self.assertIn("champ ci-dessous", self.view._notes[1].text())
        self.assertFalse(self.view.confirmer_btn.isEnabled())
        self.assertEqual(self.vm.coordination.runs.runs(), [])
        self.assertEqual(len(self.prompts), 1)

    def test_choix_contextuel_puis_confirmation_sans_nouvelle_analyse(self) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest

        self._avec_choix()
        self.win.navigate_to("scoping")
        self.envoyer("Rends add plus claire")
        view = self.view
        self.assertEqual(view._statut.text(), "Décision requise")
        keep = self._bouton("Garder le nom")
        self.assertFalse(keep.isChecked() or view.confirmer_btn.isEnabled())
        explain = self._bouton("M'expliquer")
        explain.click()
        shown = [l.text() for l in view.zone.widget().findChildren(type(view._statut)) if l.isVisibleTo(view)]
        self.assertIn("Le nom sert ailleurs dans le code.", shown)
        self.assertEqual((view._choix, view.idee_edit.toPlainText()), ({}, ""))
        keep.setFocus()
        QTest.keyClick(keep, Qt.Key.Key_Space)  # au clavier
        self.assertTrue(keep.isChecked() and view.confirmer_btn.isEnabled())
        self.assertEqual(self.vm.coordination.runs.runs(), [])
        view._afficher()  # le choix est relu, pas gardé en mémoire
        self.assertTrue(self._bouton("Garder le nom").isChecked())
        view.idee_edit.setPlainText("une précision")
        self.assertFalse(view.confirmer_btn.isEnabled())  # un texte non envoyé ne se perd pas
        view.idee_edit.clear()
        view.envoyer_btn.click()
        self.assertEqual(len(self.prompts), 1)  # aucune analyse inutile
        view.commandes_edit.setText("")
        view.confirmer_btn.click()
        run_id = self.win.missions_view._run_id
        # Mission entière : 30 à 38 s sur Windows Server, trop près de l'attente habituelle de 40 s.
        self.attendre(lambda: not self.vm.coordination.executing(run_id), 120)
        framing = view._conversation()[-1]
        self.assertIn("Réponse : Garder le nom.", framing["reason"])
        self.assertIn("Garder le nom", " ".join(self.vm.coordination.engine._framing(framing["id"])["payload"]["decisions"]))
        self.win.navigate_to("scoping")
        self.assertFalse(self._bouton("Renommer").isEnabled())

    def test_une_alternative_demande_une_revision(self) -> None:
        self.questions = ["Quel nom ?", "Quelle langue ?"]
        self._avec_choix()
        self.win.navigate_to("scoping")
        self.envoyer("Rends add plus claire")
        first = self.view._dernier["id"]
        self.view.nouvelle_btn.click()
        self.view.idee_edit.setPlainText("une autre idée")
        self.win.dashboard_view.navigate_requested.emit("scoping")
        self.assertEqual((self.view._dernier["id"], self.view.idee_edit.toPlainText()), (first, ""))
        self.assertEqual(self.vm.project_store.get_intent_draft(self.vm.active_project_id), "une autre idée")
        self.assertIn("2 décisions", self.view._statut.text())
        self._bouton("Renommer").click()
        self.assertIn("1 décision", self.view._statut.text())
        self.assertIn("envoyez-le", self.view._notes[1].text())
        self.assertIn("champ ci-dessous", self.view._notes[2].text())  # question sans choix : réponse libre
        self._bouton("M'expliquer", 1).click()
        self.assertIn("question 2", self.view.idee_edit.toPlainText())
        self.questions = []
        self.envoyer("En français")
        self.assertIn("Réponse : Renommer.", self.prompts[-1])
        self.assertIn("En français", self.prompts[-1])
        self.assertEqual((self.view._choix, self.view._statut.text()), ({}, "Prêt à confirmer"))
        with self.assertRaises(ValueError):  # l'ancienne proposition ne se confirme plus
            self.vm.coordination.confirm(first, self.view._projet.coordination_id, str(self.root), "")
        with self.assertRaises(ValueError):
            self.vm.coordination.choose(self.view._dernier | {"decision": "approved"}, 1, None)
        self.assertEqual(self.vm.coordination.runs.runs(), [])

    def test_avis_indisponible_ne_bloque_rien(self) -> None:
        self.questions = []
        self.win.navigate_to("scoping")
        self.envoyer("Rends add plus claire")
        with patch.object(self.vm.coordination.pool, "choose", return_value=None):
            self.view.avis_btn.click()
            self.attendre(lambda: not self.view._runner.busy())
        self.assertIn("Aucune autre IA", self.view.erreur_label.text())
        self.assertTrue(self.view.confirmer_btn.isEnabled())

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
        attempts = 0

        def quota(cwd, prompt):
            nonlocal attempts
            attempts += 1
            raise self.AgentError("quota", "Quota épuisé")

        from agents import ADVANCED, Choice

        self.agent.frame = quota
        # Ce que le cadrage appelle vraiment (reflection.cadreur → pool.lead) : le relais retombe sur le même agent.
        choix = Choice(self.agent, ADVANCED, "coordinateur de la mission")
        with patch.object(self.vm.coordination.pool, "lead", return_value=choix):
            self.envoyer("Ma demande précieuse")
        self.assertEqual(attempts, 1)
        self.assertIn("Quota épuisé", self.view.erreur_label.text())
        self.assertEqual(self.view.idee_edit.toPlainText(), "Ma demande précieuse")

    def test_une_gratuite_ambigue_demande_un_choix_avant_tout_envoi(self) -> None:
        view, demande = self.view, "Il faut que ce soit gratuit. Corrige add."
        self.envoyer(demande)
        self.assertEqual(self.prompts, [])                       # aucune IA appelée
        self.assertEqual(view.idee_edit.toPlainText(), demande)  # rien perdu
        self.assertIn("Aucune IA n’a été appelée", view.erreur_label.text())
        self.assertIn("choisissez ici", view.politique.consequence.text())
        view.politique.choisir("pas_consigne")                   # le choix explicite répond à la question
        self.assertEqual(view.politique.lire(demande), "")

    def test_la_page_projet_montre_et_applique_la_politique_avant_tout_appel(self) -> None:
        home = self.win.dashboard_view
        self.agent.subscription = True
        self.assertEqual([home.politique.liste.itemText(i) for i in range(3)],
                         ["Automatique", "Privilégier les IA gratuites", "IA gratuites exclusivement"])
        home.intent_input.setPlainText("N'utilise que des IA gratuites.")      # le texte durcit, et c'est montré
        self.assertIn("IA gratuites exclusivement", home.politique.consequence.text())
        home.intent_input.setPlainText("Corrige add.")
        self.assertIn("plus économique", home.politique.consequence.text())
        home.politique.choisir("exigence")
        home.send_btn.click()
        self.attendre(lambda: not self.view._runner.busy())
        self.assertEqual(self.prompts, [])                       # aucune IA d'abonnement appelée
        self.assertEqual(self.view.politique.choix(), "exigence")   # le choix suit la demande, rien à redire
        self.view.envoyer_btn.click()
        self.attendre(lambda: not self.view._runner.busy())
        self.assertEqual(self.prompts, [])

    def test_le_choix_de_politique_ne_suit_pas_un_autre_projet(self) -> None:
        home = self.win.dashboard_view
        home.politique.choisir("exigence")
        self.view.politique.choisir("exigence")
        dossier = self.tmp / "autre"
        dossier.mkdir()
        self.view.recharger()
        self.view.politique.choisir("exigence")
        autre = self.vm.add_project(name="Autre", root_path=str(dossier))
        self.vm.set_active_project(autre.project_id)
        self.win.refresh_all(reread=False)
        self.view.recharger()
        self.assertEqual((home.politique.choix(), self.view.politique.choix()), (None, None))

    def test_aucun_texte_n_assouplit_la_politique_choisie(self) -> None:
        view = self.view
        view.politique.choisir("exigence")
        for texte in ("Tu peux utiliser les IA payantes.", "Gratuité : pas une consigne pour les IA de ce travail."):
            self.assertEqual(view.politique.lire(texte), "exigence", texte)
        view.politique.choisir("pas_consigne")
        self.assertEqual(view.politique.lire("Utilise uniquement des IA gratuites."), "exigence")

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

    def test_une_action_prepare_la_demande_sans_appeler_d_ia(self) -> None:
        home = self.win.dashboard_view
        self.assertEqual(len(home.action_buttons), 8)
        # Un outil de Projet ne prépare pas de mission ; une demande contextualisée (Structure) reste modifiable.
        self.assertEqual([b.actions() for b in home.action_buttons.values()], [[]] * 8)
        self.win.structure_view.action_requested.emit("code", "")
        self.assertIs(self.win.stack.currentWidget(), self.view)
        self.assertTrue(self.view.idee_edit.toPlainText().startswith("Contrôler le code : "))
        self.assertEqual(self.prompts, [])
        self.questions = []
        self.view.envoyer_btn.click()
        self.attendre(lambda: not self.view._runner.busy())
        self.assertEqual(self.view.erreur_label.text(), "")
        self.assertIn("faits mesurés : changements récents", self.prompts[0])

    def test_un_dossier_sans_git_demande_l_accord_puis_reste_intact(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        dossier = self.tmp / "nouveau"
        dossier.mkdir()
        self.vm.add_project(name="Nouveau", root_path=str(dossier))
        self.win.refresh_all()
        self.win.navigate_to("dashboard")
        home = self.win.dashboard_view
        self.attendre(lambda: home.next_btn.text() == "Établir les fondations")
        with patch.object(self.vm.coordination, "lancer_action_directe", return_value=("cadrage", "factice")) as direct:
            home.next_btn.click()
            self.attendre(lambda: not hasattr(self.win, "_direct_runner") or not self.win._direct_runner.busy())
            direct.assert_not_called()
        self.assertIs(self.win.stack.currentWidget(), self.view)
        self.assertFalse(self.view.idee_edit.isReadOnly())
        self.assertEqual(self.prompts, [])
        self.assertEqual(self.vm.coordination.runs.runs(), [])
        self.assertTrue(self.view.idee_edit.toPlainText().endswith("mon idée est : "))
        question = "ai_coordinator_gui.views.scoping_view.QMessageBox.question"
        with patch(question, return_value=QMessageBox.StandardButton.No) as demande:
            self.view.envoyer_btn.click()
        self.assertEqual((demande.call_count, self.prompts), (1, []))
        self.assertFalse(self.vm.coordination.versioned(str(dossier)))
        self.questions = []
        with patch(question, return_value=QMessageBox.StandardButton.Yes):
            self.view.envoyer_btn.click()
        self.attendre(lambda: not self.view._runner.busy())
        self.assertEqual(self.view.erreur_label.text(), "")
        self.assertIn("Référentiel vide", self.prompts[0])
        self.assertEqual(list(dossier.iterdir()), [])

    def test_reprendre_depuis_projet_prepare_la_demande_sans_lancer(self) -> None:
        (self.root / "README.md").write_text("# Calcul", encoding="utf-8")
        self.sh(self.root, "add", "--", "README.md")
        self.sh(self.root, "commit", "-m", "doc")
        self.win.refresh_all()
        self.win.navigate_to("dashboard")
        home, service = self.win.dashboard_view, self.vm.coordination
        self.attendre(lambda: home.next_btn.text() == "Reprendre l'existant")
        with patch.object(service, "lancer_action_directe", return_value=("cadrage", "factice")) as direct:
            home.next_btn.click()
            self.attendre(lambda: not hasattr(self.win, "_direct_runner") or not self.win._direct_runner.busy())
            direct.assert_not_called()
        self.assertIs(self.win.stack.currentWidget(), self.view)
        self.assertTrue(self.view.idee_edit.toPlainText().startswith("Reprendre l'existant : "))
        self.assertFalse(self.view.idee_edit.isReadOnly())
        self.assertEqual(self.prompts, [])
        self.assertEqual(service.runs.runs(), [])

    def test_actualiser_lit_le_projet_sans_bloquer_l_ecran(self) -> None:
        import threading

        service, button, home = self.vm.coordination, self.win.dashboard_view.refresh_btn, threading.get_ident()
        self.attendre(lambda: self.win._workspace[1] is not None and not self.win._workspace[1]["partial"])
        self.attendre(button.isEnabled)
        release, seen, original = threading.Event(), [], service.tools

        def slow(*args, **kwargs):
            seen.append(threading.get_ident())
            release.wait(20)
            return original(*args, **kwargs)

        with patch.object(service, "tools", side_effect=slow):
            button.click()
            self.attendre(lambda: bool(seen))
            self.assertFalse(button.isEnabled())
            self.win.navigate_to("missions")   # l'écran répond pendant la lecture
            self.win.navigate_to("dashboard")
            release.set()
            self.attendre(button.isEnabled)
        self.assertEqual(len(seen), 1)
        self.assertNotEqual(seen[0], home)

    def test_reprendre_un_projet_existant_sans_mission(self) -> None:
        (self.root / "README.md").write_text("# Calcul", encoding="utf-8")
        self.sh(self.root, "add", "--", "README.md")
        self.sh(self.root, "commit", "-m", "doc")
        self.win.refresh_all()
        structure = self.win.structure_view
        state = lambda key: next(n["state"] for n in structure._nodes if n["id"] == key)
        self.assertEqual((state("vision"), state("route")), ("Détecté", "Non détecté"))
        self.assertIn("Reprendre l'existant", structure.notice_btn.text())
        self.questions = []
        foundations = ["vision | ajouter | - | Calculer [README.md]", "route | ajouter | acquis | add [calc.py]"]
        original = self.agent.frame
        self.agent.frame = lambda cwd, prompt: original(cwd, prompt) | {"lots": [], "method": foundations}
        structure.notice_btn.click()
        self.assertTrue(self.view.idee_edit.toPlainText().startswith("Reprendre l'existant"))
        self.assertEqual(self.prompts, [])  # METHODE : rien n'est envoyé avant confirmation
        self.view.envoyer_btn.click()
        self.attendre(lambda: not self.view._runner.busy())
        self.assertIn("éléments trouvés par leur nom", self.prompts[0])
        self.win._update_workspace()
        self.assertEqual((state("vision"), state("route")), ("À confirmer", "À confirmer"))
        self.assertEqual(self.view.confirmer_btn.text(), "Valider les fondations")
        from PySide6.QtWidgets import QLabel

        from ai_coordinator_gui.widgets.facts import Synthese
        said = " ".join(l.text() for l in self.view.findChildren(Synthese)[-1].findChildren(QLabel))
        self.assertIn("Fondations à valider", said)      # la synthèse demande ce que le bouton propose
        self.assertIn("À vous : validez les fondations", said)
        self.assertTrue(self.view.confirmer_btn.isEnabled())
        self.view.confirmer_btn.click()
        self.assertIs(self.win.stack.currentWidget(), structure)
        self.assertEqual((state("vision"), structure._nodes[4]["children"][0]["state"]), ("Renseignée", "Déjà réalisé"))
        self.assertEqual(self.vm.coordination.runs.runs(), [])
        self.win.navigate_to("scoping")
        self.assertFalse(self.view.confirmation.isVisible())

    def test_valider_les_fondations_puis_lancer_la_mission(self) -> None:
        self.questions = []
        original = self.agent.frame
        self.agent.frame = lambda cwd, prompt: original(cwd, prompt) | {"method": ["vision | ajouter | - | But"]}
        self.envoyer("Clarifie add")
        self.view.valider_btn.click()
        self.assertEqual(self.vm.coordination.runs.runs(), [])
        self.win.navigate_to("scoping")
        self.assertFalse(self.view.valider_btn.isVisible())
        self.assertTrue(self.view.confirmer_btn.isEnabled())

    def test_les_tests_existants_sont_proposes_puis_confirmes(self) -> None:
        quality = self.win.quality_view
        with patch.object(quality, "_show_tests", side_effect=AssertionError("écran caché")):
            self.win.refresh_all()
        self.win.navigate_to("quality")
        self.assertIn("Aucun test reconnu", quality.tests_state.text())
        self.assertTrue(quality.scheduled.isHidden())
        (self.root / "test_calc.py").write_text("import pytest\n", encoding="utf-8")
        self.sh(self.root, "add", "--", "test_calc.py")
        self.sh(self.root, "commit", "-m", "tests")
        self.win.refresh_all()
        self.assertIn("Reconnus dans le projet", quality.tests_state.text())
        self.assertIn("pytest", quality.tests_edit.toPlainText())
        quality.tests_save_btn.click()
        self.assertIn("Le coordinateur les lance", quality.tests_state.text())
        quality.tests_edit.setPlainText(f'"{sys.executable}" -c "print(1)"')
        quality.tests_run_btn.click()
        self.attendre(lambda: not quality._tests.busy() and not self.win._read_runner.busy())
        self.assertIn("réussi", quality.tests_result.text())
        self.assertIn("Vérification terminée en", quality.tests_live.text())
        quality.tests_edit.setPlainText(f'"{sys.executable}" -c "import time; time.sleep(4)"')
        quality.tests_run_btn.click()                 # pendant : étape réelle et durée, l'ancien résultat reste à part
        self.attendre(lambda: "Lance" in quality.tests_live.text())
        self.win.refresh_all()
        self.assertIn("En cours depuis", quality.tests_live.text())
        self.assertIn("Résultat précédent : réussi", quality.tests_result.text())
        self.attendre(lambda: not quality._tests.busy() and not self.win._read_runner.busy())
        self.assertIn("Résultat actuel", quality.tests_result.text())

    def test_une_lecture_ne_recree_pas_les_fichiers_des_bases(self) -> None:
        service = self.vm.coordination
        travail = Path(str(service.runs.path) + "-wal")
        service.runs.runs()
        self.assertFalse(travail.exists())      # sans connexion gardée, chaque lecture les supprime
        liberer = service.garder_bases()
        service.runs.runs()
        self.assertTrue(travail.exists())
        service.store.add_project("Autre", "autre")     # aucune transaction ouverte : écrire reste possible
        liberer()
        service.runs.runs()
        self.assertFalse(travail.exists())

    def test_l_historique_s_affiche_par_pages_sans_en_cacher(self) -> None:
        from PySide6.QtWidgets import QPushButton

        projet, runs = self.vm.get_active_project(), self.vm.coordination.runs
        with runs.transaction() as db:
            for n in range(70):
                db.execute("INSERT INTO runs(id,project_id,framing_id,title,root,state,message,base_branch,base_sha,head_sha,branch,commands,created_at)"
                           " VALUES(?,?,?,?,'r','cancelled','','b','1','1','c','[]',?)", (f"m{n}", projet.coordination_id or "p", f"f{n}", f"Mission {n}", n))
        view = self.win.missions_view
        view._historique(runs.runs())
        boutons = lambda debut: [b for b in view.history.findChildren(QPushButton) if b.text().startswith(debut)]
        self.assertEqual(view.history.meta_label.text(), "70")
        for vus, suite in ((30, "Afficher la suite (40)"), (60, "Afficher la suite (10)"), (70, None)):
            self.assertEqual(len(boutons("Ouvrir")), vus)
            reste = [b for b in boutons("Afficher la suite") if view.history.body_layout.indexOf(b) >= 0]
            self.assertEqual([b.text() for b in reste], [suite] if suite else [])
            if reste:
                reste[0].click()

    @unittest.skipUnless(os.name == "nt", "Windows")
    def test_codex_sans_mxc_est_dit_indisponible_avec_la_marche_a_suivre(self) -> None:
        import mxc
        from agents import CodexAgent
        from PySide6.QtWidgets import QLabel

        codex, service, vue = CodexAgent("codex.exe"), self.vm.coordination, self.win.agents_view
        epuise = {"ordinaryUsageAllowed": False, "rateLimits": {"primary": {"usedPercent": 100, "windowDurationMins": 300, "resetsAt": time.time() + 600}}}
        service.pool.agents["codex"] = codex
        service.pool.set_enabled("codex", True)
        with patch.object(mxc, "enabled", return_value=False), patch("agents.run_process", return_value=(0, "Logged in using ChatGPT", "")), \
                patch.object(codex, "rate_limits", return_value=epuise):
            vue._afficher(service.agents(refresh=True))
            textes = "\n".join(l.text() for l in vue.zone.widget().findChildren(QLabel))
            self.assertFalse(service.pool.select(exclude=("chef", "relecteur")))
        for attendu in ("Indisponible", "Codex attend la protection MXC", "Paramètres", "rouvrir AI Coordinator"):
            self.assertIn(attendu, textes)
        self.assertNotIn("Disponible le", textes)

    def test_rouvrir_le_projet_actif_ne_fige_pas_l_ecran(self) -> None:
        import threading

        self.attendre(lambda: not (self.win._workspace[1] or {"partial": True}).get("partial") and not self.win._read_runner.busy())
        service, lus = self.vm.coordination, []
        lire = service.workspace

        def suivi(project_id, root, known=None):
            if known is None:
                lus.append(threading.current_thread() is threading.main_thread())
            return lire(project_id, root, known)

        actif = self.vm.active_project_id
        with patch.object(service, "workspace", side_effect=suivi):
            for action in (self.win._open_project, self.win._open_quality_for_project):
                lus.clear()
                action(actif)
                self.attendre(lambda: lus and not self.win._read_runner.busy())
                self.assertEqual(lus, [False])      # relu une fois, jamais sur le fil de l'écran

    def test_la_protection_mxc_attend_un_accord_eclaire_et_la_prochaine_ouverture(self) -> None:
        import mxc
        from PySide6.QtWidgets import QMessageBox

        service, view = self.vm.coordination, self.win.settings_view
        # Restoring the entire environment drops empty Git variables on Windows.
        key = "AI_COORDINATOR_ENCEINTE"
        if key in os.environ:
            self.addCleanup(os.environ.__setitem__, key, os.environ.pop(key))
        with patch.object(mxc, "engine", return_value=Path("x")), patch.object(mxc, "_choice", {"on": False}):
            self.win.navigate_to("settings")
            self.assertIn("Désactivée. Rien n'est envoyé à Microsoft", view.enclosure_state.text())
            for answer, chosen in ((QMessageBox.StandardButton.No, False), (QMessageBox.StandardButton.Yes, True)):
                with patch.object(QMessageBox, "question", return_value=answer) as asked:
                    view.enclosure_btn.click()
                self.assertIn("envoyé à Microsoft", asked.call_args.args[2])
                self.assertEqual(asked.call_args.args[4], QMessageBox.StandardButton.No)
                self.assertEqual(service.enclosure_choice()["chosen"], chosen)
            self.assertFalse(mxc.enabled())                       # rien ne change sous une mission en cours
            self.assertIn("activée à la prochaine ouverture", view.enclosure_state.text())
            mxc.follow(service._read("enceinte.json"))
            self.assertEqual(mxc.enabled(), os.name == "nt")
            view.enclosure_btn.click()
            self.assertFalse(service.enclosure_choice()["chosen"])
        with patch.object(mxc, "engine", side_effect=mxc.Refused("MXC absent")):
            view._enceinte()
            self.assertFalse(view.enclosure_btn.isEnabled())
            self.assertIn("MXC absent", view.enclosure_state.text())

    def test_les_details_techniques_disent_l_etat_reel_du_depot(self) -> None:
        from PySide6.QtWidgets import QLabel

        self.sh(self.root, "checkout", "-q", "-b", "autre")
        self.win.refresh_all()
        self.win.navigate_to("settings")
        commit = self.sh(self.root, "rev-parse", "HEAD").strip()
        # Paramètres ne décrit plus le projet actif ; les faits fournis à l'interface restent contrôlés à la source.
        affiche = "\n".join(l.text() for l in self.win.settings_view.findChildren(QLabel))
        self.assertNotIn(commit[:12], affiche)
        self.assertNotIn("Branche active", affiche)
        projet = self.vm.get_active_project()
        faits = {**self.vm.build_home_summary(self.win._latest_summary).technical_details,
                 **self.vm.coordination.technical_facts(projet.coordination_id, projet.root_path)}
        lire = lambda: "\n".join(f"{nom} {valeur}" for nom, valeur in faits.items())
        self.assertIn("autre", lire())
        self.assertIn(commit[:12], lire())
        self.assertIn("facultatifs", lire())
        self.assertNotIn("—", lire())                 # aucun champ vide qui fasse croire à un défaut
        self.win.navigate_to("quality")
        self.assertIn("Branche autre", self.win.quality_view.subtitle.text())

    def test_verifier_les_acquis_depuis_structure_ouvre_les_mesures_avec_le_contexte(self) -> None:
        self.win.navigate_to("structure")
        self.win.structure_view.action_requested.emit("tests", "Élément concerné : G1 décomposition (À vérifier). ")
        self.assertIs(self.win.stack.currentWidget(), self.win.quality_view)
        texte = self.win.quality_view.contexte_etape.text()
        self.assertFalse(self.win.quality_view.contexte_etape.isHidden())
        self.assertIn("G1 décomposition", texte)
        self.assertIn("preuve du chantier non établie", texte)
        self.assertEqual(self.prompts, [])             # ni mission ni appel IA
        self.assertEqual(self.vm.coordination.runs.runs(), [])
        self.win.navigate_to("dashboard")
        self.win.navigate_to("quality")
        self.assertTrue(self.win.quality_view.contexte_etape.isHidden())

    def test_outil_tests_ouvre_la_verification_et_mesure_sans_cadrage(self) -> None:
        service = self.vm.coordination
        command = f'"{sys.executable}" -c "print(42)"'
        cid = self.vm.coordination_project_id(self.vm.active_project_id)
        service.save_checks(cid, command)
        argv = service.parse_commands(command)[0]
        commit = self.sh(self.root, "rev-parse", "HEAD").strip()
        measure = {"commit": commit, "at": time.time(), "results": [
            {"argv": argv, "command": command, "status": "passed", "duration_s": 0.1, "output": "42"}]}
        with patch.object(service.engine, "measure", return_value=measure) as measured, \
                patch.object(service, "reflect", side_effect=AssertionError("cadrage artificiel")):
            self.win.dashboard_view.action_buttons["tests"].click()
            quality = self.win.quality_view
            self.assertIs(self.win.stack.currentWidget(), quality)
            self.attendre(lambda: service.parse_commands(quality.tests_edit.toPlainText()) == [argv])
            quality._run_tests()
            self.attendre(lambda: not quality._tests.busy())
            measured.assert_called_once()
        self.assertEqual(self.prompts, [])
        self.assertEqual(service.last_measure(cid, str(self.root)), measure)
        self.assertEqual(service.runs.runs(cid), [])

    def test_inspection_rapide_arret_attend_le_worker(self) -> None:
        from ai_coordinator_gui.views.workspace_dialogs import InspectionDialog
        service = self.vm.coordination
        cid = self.vm.coordination_project_id(self.vm.active_project_id)
        entered = threading.Event()
        stopped = threading.Event()

        def work(*args, **kwargs):
            if kwargs["analyse"]:
                entered.set()
                kwargs["cancel"].wait(10)
                if kwargs["cancel"].is_set():
                    stopped.set()
            return ("outil", {"faits": {"faits mesurés : test": "local"}, "limite": "Lecture seule"})

        with patch.object(service, "lancer_action_directe", side_effect=work):
            dialog = InspectionDialog(service, cid, str(self.root), "Projet", "code", parent=self.win)
            self.addCleanup(dialog.deleteLater)
            self.attendre(lambda: not dialog._runner.busy())
            dialog.analyser.click()
            self.attendre(entered.is_set)
            dialog.reject()
            self.attendre(lambda: not dialog._runner.busy())
            self.assertTrue(stopped.is_set())
            dialog.reject()

    def test_recherche_refusee_n_envoie_rien(self) -> None:
        from PySide6.QtWidgets import QMessageBox
        self.win.dashboard_view.action_buttons["outils"].click()
        page = self.win.catalog_view
        self.assertIs(self.win.stack.currentWidget(), page)
        self.attendre(lambda: not page._runner.busy())
        with patch("ai_coordinator_gui.views.catalog_view.QMessageBox.question",
                   return_value=QMessageBox.StandardButton.No) as question, \
                patch("veille.ClientGitHub.requete", side_effect=AssertionError("réseau")):
            page.search_btn.click()
        question.assert_called_once()
        self.assertIn("non lancée", page.status.text())
        self.assertEqual(self.prompts, [])
        self.assertEqual(self.vm.coordination.runs.runs(), [])

    def test_nettoyage_en_quarantaine_puis_restauration(self) -> None:
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QMessageBox
        from ai_coordinator_gui.views.workspace_dialogs import CleanupDialog

        cache = self.root / "__pycache__"
        cache.mkdir()
        (cache / "a.pyc").write_bytes(b"x")
        dialog = CleanupDialog(self.vm.coordination, str(self.root))
        self.addCleanup(dialog.deleteLater)
        self.attendre(lambda: not dialog._runner.busy())
        self.assertEqual(dialog.found.topLevelItemCount(), 1)
        self.assertFalse(dialog.isolate_btn.isEnabled())
        dialog.found.topLevelItem(0).setCheckState(0, Qt.CheckState.Checked)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            dialog.isolate_btn.click()
        self.attendre(lambda: not dialog._runner.busy())
        self.assertFalse(cache.exists())
        dialog.held.setCurrentItem(dialog.held.topLevelItem(0))
        dialog.restore_btn.click()
        self.attendre(lambda: not dialog._runner.busy())
        self.assertEqual((cache / "a.pyc").read_bytes(), b"x")

    def test_les_outils_sont_justifies_par_le_coordinateur_et_decides_par_l_utilisateur(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        page, service = self.win.catalog_view, self.vm.coordination
        project = self.vm.coordination_project_id(self.vm.active_project_id)
        attendre = lambda: self.attendre(lambda: not page._runner.busy())
        self.win.show()
        self.win.navigate_to("catalog")
        attendre()
        choisir = lambda nom: page.ouvrir(next(t["url"] for t in page._tools if t["nom"] == nom))
        choisir("compileall")
        self.assertIn("Prêt à servir. ", page.texte_fiche())          # présent et autorisé, aucune mission ne l'a lancé
        self.assertIn("la prochaine mission", page.advice.text())
        self.assertIn("Efficacité : non démontrée", page.texte_fiche())
        inutile = page._current() | {"nom": "Inutile", "url": "https://example.invalid/x", "pertinence": "non nécessaire"}
        from ai_coordinator_gui.views.catalog_view import conseil, place
        self.assertEqual((place(inutile), place(inutile | {"interne": True})), ("Non nécessaire", "Interne"))
        self.assertIn("coordinateur lui-même", conseil(inutile | {"interne": True}))
        page._montrer(([page._current(), inutile], None, None, ""))
        self.assertNotIn(inutile["url"], page.cards)  # rangé à part, jamais perdu
        page.filters["inutiles"].click()
        self.assertEqual(list(page.cards), [inutile["url"]])
        page.refresh()
        attendre()
        choisir("compileall")
        page.buttons["rejete"].click()                # sans justification à fournir
        attendre()
        lire = lambda: next(t for t in service.tools(project, str(self.root)) if t["nom"] == "compileall")
        self.assertEqual((lire()["decision_utilisateur"], lire()["utilisable"]), ("rejete", False))
        self.assertTrue(page.buttons["candidat"].isVisible())
        page.buttons["candidat"].click()              # un refus se reconsidère
        attendre()
        self.assertEqual(lire()["decision_utilisateur"], "candidat")
        page.buttons["evaluer"].click()               # essai réel sur une copie
        attendre()
        self.assertIn("Démontré par un essai sur une copie", page.texte_fiche())
        self.assertNotIn("Efficacité : non démontrée", page.texte_fiche())
        choisir("Ruff")
        self.assertFalse(page._current()["present"])
        with patch("ai_coordinator_gui.views.catalog_view.QMessageBox.question",
                   return_value=QMessageBox.StandardButton.No) as asked:
            page.buttons["installer"].click()
        self.assertIn("ne l'autorise pas", asked.call_args.args[2])
        self.assertIn("essayé, sans IA, sur une copie", asked.call_args.args[2])
        with patch("ai_coordinator_gui.views.catalog_view.QMessageBox.question", return_value=QMessageBox.StandardButton.Yes), \
                patch.object(service, "install_tool", return_value="9.9") as install, patch.object(service, "evaluate_tool") as essai:
            page.buttons["installer"].click()         # installer enchaîne sur l'essai, sans autre geste
            attendre()
        self.assertEqual((install.call_count, essai.call_count), (1, 1))
        self.assertIn("vient d'être essayé", page.status.text())
        self.assertEqual(self.prompts, [])

    def test_un_outil_installe_ailleurs_apparait_et_s_essaie_seul(self) -> None:
        """QF9 : Gitleaks installé dans sa propre fenêtre restait « Non installé », et rien ne l'essayait."""
        import toolbox
        from ai_coordinator_gui.views.catalog_view import presence
        page, service = self.win.catalog_view, self.vm.coordination
        libre = lambda: self.attendre(lambda: not page._runner.busy())
        ligne = lambda: presence(next(t for t in page._tools if t["nom"] == "Gitleaks"))
        vrai, la = toolbox.command, []
        service.catalogue().importer_documentes()
        avec = lambda url, root: ["gitleaks.exe", "dir", "."] if la and url == toolbox.GITLEAKS else None if url == toolbox.GITLEAKS else vrai(url, root)
        with patch.object(toolbox, "command", avec), patch.object(service, "evaluate_tool") as essai:
            self.win.show()
            self.win.navigate_to("catalog")
            libre()
            self.assertEqual(ligne(), "Non installé")
            page._guetter()
            self.assertFalse(page._runner.busy())         # rien n'a changé : aucune relecture
            la.append(1)
            page._guetter()                                # ce que la minuterie fait toutes les trois secondes
            self.attendre(lambda: essai.call_count and not page._runner.busy())
            self.assertEqual(ligne(), "Présent")
            self.assertEqual(essai.call_args.args[2], toolbox.GITLEAKS)
            self.assertIn("vient d'être essayé", page.status.text())
            page.refresh()
            libre()
            self.assertEqual(essai.call_count, 1)          # une seule fois, même si l'essai n'a rien donné
        page.ouvrir(next(t["url"] for t in page._tools if t["nom"] == "GitHub Actions"))
        self.assertTrue(page.buttons["evaluer"].isHidden())      # déjà conclu, rien à demander
        self.assertIn("sans mission ni IA", page.texte_fiche())
        self.assertNotIn("demande une mission", page.texte_fiche())
        self.assertEqual(self.prompts, [])

    def test_les_huit_actions_restent_modifiables_et_n_appellent_personne(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        scoping = "ai_coordinator_gui.views.scoping_view."
        for action in self.win.dashboard_view.action_buttons:
            if action == "tests":      # action directe : mesures de l'écran Vérifications, testée à part
                continue
            self.win.navigate_to("structure")
            with patch(scoping + "QMessageBox.question", return_value=QMessageBox.StandardButton.No):
                self.win.structure_view.action_requested.emit(action, "")
            self.attendre(lambda: not self.view._runner.busy())
            self.assertIs(self.win.stack.currentWidget(), self.view, action)
            self.assertTrue(self.view.idee_edit.toPlainText().strip(), action)
            self.assertFalse(self.view.idee_edit.isReadOnly(), action)
        self.assertEqual(self.prompts, [])

    def test_les_huit_competences_ouvrent_des_outils_sans_mission(self) -> None:
        from workspace import ACTIONS

        service, home = self.vm.coordination, self.win.dashboard_view
        self.assertEqual(set(home.action_buttons), {action.id for action in ACTIONS})
        for action in ACTIONS:
            self.win.navigate_to("dashboard")
            with patch.object(service, "reflect", side_effect=AssertionError("cadrage artificiel")), \
                    patch.object(service, "confirm", side_effect=AssertionError("mission artificielle")), \
                    patch("ai_coordinator_gui.main_window.InspectionDialog") as inspection, \
                    patch.object(self.win, "_open_cleanup") as cleanup, \
                    patch("veille.ClientGitHub.requete", side_effect=AssertionError("réseau")):
                home.action_buttons[action.id].click()
                if action.id == "tests":
                    self.assertIs(self.win.stack.currentWidget(), self.win.quality_view)
                    inspection.assert_not_called()
                elif action.id == "outils":
                    self.assertIs(self.win.stack.currentWidget(), self.win.catalog_view)
                    inspection.assert_not_called()
                elif action.id == "nettoyage":
                    cleanup.assert_called_once()
                    inspection.assert_not_called()
                else:
                    inspection.assert_called_once()
                    self.assertEqual(inspection.call_args.args[4], action.id)
                    inspection.return_value.exec.assert_called_once()
        self.assertEqual(self.prompts, [])
        self.assertEqual(service.runs.runs(), [])

    def test_outil_code_analyse_source_et_reutilise_preuve_sans_mission_ni_cadrage(self):
        service = self.vm.coordination
        cid = self.vm.coordination_project_id(self.vm.active_project_id)
        self.agent.frame = lambda c, p: {"findings": [{"text": "Constat proposé", "sources": ["S1"]}],
                                         "risks": [], "uncertainties": []}
        with patch.object(service, "confirm", side_effect=AssertionError("mission artificielle")), \
                patch.object(service, "reflect", side_effect=AssertionError("cadrage artificiel")):
            typ, result = service.lancer_action_directe(cid, str(self.root), "code", analyse=True)
            self.assertEqual(typ, "outil")
            self.assertEqual(result["status"], "complete")
            self.assertEqual(result["analyse"]["calls"], 1)
            self.assertEqual(result["constats"][0]["texte"], "Constat proposé")
            self.assertIn("calc.py", result["constats"][0]["sources"][0])
            typ, suite = service.lancer_action_directe(cid, str(self.root), "code", analyse=True)
            self.assertEqual(suite["analyse"]["calls"], 0)
            self.assertEqual(suite["constats"], result["constats"])
        self.assertEqual(service.store.framings(cid), [])
        self.assertEqual(service.runs.runs(cid), [])
        from agents import AgentStatus
        for agent in service.pool.agents.values():
            agent.state = AgentStatus("unavailable", "Hors ligne")
        service.pool._cache.clear()
        _, ancien = service.lancer_action_directe(cid, str(self.root), "code", analyse=True)
        self.assertEqual(ancien["analyse"]["calls"], 0)
        self.assertEqual(ancien["constats"], result["constats"])
        (self.root / "calc.py").write_text("def add(a,b): return a+b+1", encoding="utf-8")
        self.sh(self.root, "add", "calc.py")
        self.sh(self.root, "commit", "-m", "revision")
        _, result = service.lancer_action_directe(cid, str(self.root), "code", analyse=True)
        self.assertIn("en attente", result["limite"])
        self.assertIn("faits", result)
        self.assertNotIn("constats", result)

    def test_envoyer_depuis_projet_ouvre_une_nouvelle_demande(self) -> None:
        page = self.win.dashboard_view
        self.assertFalse(page.send_btn.isEnabled())
        page.intent_input.setPlainText("Ajoute la soustraction")
        page.send_btn.click()
        self.assertIs(self.win.stack.currentWidget(), self.view)
        self.attendre(lambda: not self.view._runner.busy())
        self.assertIn("Ajoute la soustraction", self.prompts[0])
        self.assertEqual(page.intent_input.toPlainText(), "")
        self.win.navigate_to("dashboard")
        self.assertIn("proposition attend", page.next_label.text())

    def test_la_demande_en_cours_reste_suivie_depuis_projet(self) -> None:
        home, box = self.win.dashboard_view, self.win.dashboard_view.request_box
        self.assertTrue(home.request_card.isHidden())
        self.gate.clear()
        home.intent_input.setPlainText("Rends add plus claire")
        home.send_btn.click()
        self.win.navigate_to("structure")
        self.win.navigate_to("dashboard")
        self.assertTrue(home.request_card.isVisible())
        self.assertEqual(box.title.text(), "Demande en cours")
        self.assertIn("Rends add plus claire", box.detail.text())
        self.assertNotIn("%", box.value.text())
        self.assertTrue(home.next_btn.isHidden())  # aucune étape concurrente proposée
        self.attendre(lambda: box.value.text() == "0:01")  # le temps avance sans changer d'écran
        box.open_btn.click()
        self.assertIs(self.win.stack.currentWidget(), self.view)
        self.assertTrue(self.view._runner.busy())
        self.win.navigate_to("dashboard")
        self.gate.set()
        self.attendre(lambda: not self.view._runner.busy())
        self.assertTrue(home.request_card.isHidden())
        self.assertEqual(home.next_label.text(), "Une proposition attend votre réponse.")
        home.next_btn.click()
        self.assertEqual(self.view._dernier["idea"], "Rends add plus claire")

    def test_un_echec_se_voit_depuis_projet_et_garde_la_demande(self) -> None:
        home, box = self.win.dashboard_view, self.win.dashboard_view.request_box
        with patch.object(self.vm, "poursuivre_cadrage", side_effect=RuntimeError("Agent absent")):
            home.intent_input.setPlainText("Rends add plus claire")
            home.send_btn.click()
            self.win.navigate_to("dashboard")
            self.attendre(lambda: not self.view._runner.busy())
        self.assertEqual(box.title.text(), "Demande non aboutie")
        self.assertIn("Agent absent", box.detail.text())
        self.assertTrue(box.bar.isHidden())
        box.open_btn.click()
        self.assertEqual(self.view.erreur_label.text(), "Agent absent")
        self.assertEqual(self.view.idee_edit.toPlainText(), "Rends add plus claire")
        self.view.nouvelle_btn.click() if self.view.nouvelle_btn.isVisible() else self.view._nouvelle_demande()
        self.assertTrue(home.request_card.isHidden())

    def test_une_demande_annulee_ou_d_un_autre_projet(self) -> None:
        box = self.win.dashboard_view.request_box
        first = self.vm.active_project_id
        other = self.tmp / "autre"
        other.mkdir()
        self.gate.clear()
        self.view.soumettre("Rends add plus claire")
        self.vm.add_project(name="Autre", root_path=str(other))
        second = next(p.project_id for p in self.vm.list_projects() if p.project_id != first)
        self.win.refresh_all()
        self.win._open_project(second)
        self.assertIn("Projet", box.detail.text())  # le projet concerné est nommé
        with patch.object(self.vm.coordination, "cancel_reflection"):
            self.view.envoyer_btn.click()
        self.gate.set()
        self.attendre(lambda: not self.view._runner.busy())
        self.assertTrue(self.win.dashboard_view.request_card.isHidden())
        self.assertEqual(self.view._projet.project_id, second)  # pas de demande sur le mauvais projet

    def test_une_lecture_ancienne_ne_remplace_pas_le_projet_actif(self) -> None:
        # Le worker de lecture peut rapporter un inventaire antérieur à l'ajout
        # d'un projet, même après un affichage plus récent.
        first = self.vm.active_project_id
        stale = self.vm.refresh_dashboard()
        other = self.tmp / "autre"
        other.mkdir()
        self.gate.clear()
        self.view.soumettre("Rends add plus claire")
        second = self.vm.add_project(name="Autre", root_path=str(other)).project_id
        self.win.refresh_all()
        self.win._open_project(second)
        self.assertNotEqual(first, second)
        with patch.object(self.win, "_reread") as reread:
            self.win.refresh_all(stale)
            self.assertEqual(self.vm.active_project_id, second)
            self.assertEqual(self.win.dashboard_view._project_id, second)
            self.assertEqual(self.win.project_combo.currentData(), second)
            self.assertIn("Projet", self.win.dashboard_view.request_box.detail.text())
            reread.assert_called_once_with(quiet=True)
        # Le registre de sélection est aussi protégé contre une lecture partielle
        # directement au niveau du ViewModel.
        self.vm.build_home_summary(stale)
        self.assertEqual(self.vm.active_project_id, second)
        self.gate.set()
        self.attendre(lambda: not self.view._runner.busy())
        self.assertEqual(self.view._projet.project_id, second)

    def test_annulation_apres_changement_revient_au_brouillon_du_projet_actif(self) -> None:
        first = self.vm.active_project_id
        folder = self.tmp / "autre"
        folder.mkdir()
        entered = threading.Event()
        self.gate.clear()

        def cancelled(*args, **kwargs):
            entered.set()
            self.gate.wait(20)
            raise RuntimeError("Réflexion annulée")

        with patch.object(self.vm, "poursuivre_cadrage", side_effect=cancelled):
            self.view.soumettre("Demande du premier projet")
            self.attendre(entered.is_set)
            second = self.vm.add_project(name="Autre", root_path=str(folder)).project_id
            self.vm.save_intent_draft(second, "Brouillon du second projet")
            self.win.refresh_all()
            self.win._open_project(second)
            self.view.annuler_btn.click()
            self.gate.set()
            self.attendre(lambda: not self.view._runner.busy())
        self.assertEqual(self.vm.active_project_id, second)
        self.assertEqual(self.view._projet.project_id, second)
        self.assertEqual(self.view.idee_edit.toPlainText(), "Brouillon du second projet")
        self.assertEqual(self.vm.project_store.get_intent_draft(first), "Demande du premier projet")
        self.assertTrue(self.win.dashboard_view.request_card.isHidden())

    def test_reflexion_terminee_apres_changement_preserve_le_brouillon_actif(self) -> None:
        first = self.vm.active_project_id
        folder = self.tmp / "autre"
        folder.mkdir()
        self.gate.clear()
        self.view.soumettre("Demande du premier projet")
        self.attendre(lambda: bool(self.prompts))
        second = self.vm.add_project(name="Autre", root_path=str(folder)).project_id
        self.vm.save_intent_draft(second, "Brouillon du second projet")
        self.win.refresh_all()
        self.win._open_project(second)
        self.gate.set()
        self.attendre(lambda: not self.view._runner.busy())
        self.assertEqual(self.view._projet.project_id, second)
        self.assertEqual(self.view.idee_edit.toPlainText(), "Brouillon du second projet")
        self.assertEqual(self.vm.project_store.get_intent_draft(second), "Brouillon du second projet")
        self.assertEqual(self.vm.project_store.get_intent_draft(first), "")
        self.assertTrue(self.vm.cadrages(first))
        self.assertFalse(self.vm.cadrages(second))

    def test_annulation_tardive_ne_confirme_pas_une_action_automatique(self) -> None:
        self.questions = []
        self.gate.clear()
        self.view.preparer("code", auto_launch=True)
        self.attendre(lambda: bool(self.prompts))
        # Le fournisseur peut rendre un résultat juste après l'annulation.
        with patch.object(self.vm.coordination, "cancel_reflection"), \
                patch.object(self.view, "_confirmer") as confirm:
            self.view.annuler_btn.click()
            self.gate.set()
            self.attendre(lambda: not self.view._runner.busy())
            confirm.assert_not_called()
        self.assertIsNone(self.view._dernier["decision"])
        self.assertEqual(self.vm.coordination.runs.runs(), [])

    def test_action_automatique_ne_peut_pas_confirmer_un_autre_projet(self) -> None:
        first = self.vm.active_project_id
        folder = self.tmp / "autre"
        folder.mkdir()
        self.sh(folder, "init", "-b", "developpement")
        (folder / "calc.py").write_text("def add(a,b): return a+b\n", encoding="utf-8")
        self.sh(folder, "add", "--", "calc.py")
        self.sh(folder, "commit", "-m", "base")
        second = self.vm.add_project(name="Autre", root_path=str(folder)).project_id
        self.questions = []
        other_framing = self.vm.poursuivre_cadrage(second, "Demande indépendante")
        self.vm.set_active_project(first)
        self.win.refresh_all()
        before = len(self.prompts)
        self.gate.clear()
        self.view.preparer("code", auto_launch=True)
        self.attendre(lambda: len(self.prompts) > before)
        self.win._open_project(second)
        with patch.object(self.view, "_confirmer") as confirm:
            self.gate.set()
            self.attendre(lambda: not self.view._runner.busy())
            confirm.assert_not_called()
        self.assertEqual(self.view._projet.project_id, second)
        self.assertEqual(self.view._dernier["id"], other_framing)
        self.assertIsNone(self.view._dernier["decision"])
        self.assertEqual(self.vm.coordination.runs.runs(), [])

    def test_projet_actif_et_brouillon_communs_aux_ecrans(self) -> None:
        first = self.vm.active_project_id
        other = self.tmp / "autre"
        other.mkdir()
        self.vm.add_project(name="Autre", root_path=str(other))
        self.vm.set_active_project(first)
        self.win.refresh_all()
        page = self.win.dashboard_view
        page.intent_input.setPlainText("À finir")
        self.win.project_combo.setCurrentIndex(self.win.project_combo.findText("Autre"))
        self.assertEqual((page.project_combo.currentText(), page.intent_input.toPlainText()), ("Autre", ""))
        for key, title in (("structure", self.win.structure_view.title), ("missions", self.win.missions_view.heading)):
            self.win.navigate_to(key)
            self.assertIn("Autre", title.text())
        self.win.projects_view.project_opened.emit(first)
        self.assertEqual((page.project_combo.currentText(), page.intent_input.toPlainText()), ("Projet", "À finir"))
        self.assertEqual(self.win.project_combo.currentText(), "Projet")

    def test_aucun_programme_n_ouvre_de_console(self) -> None:
        """Régression : dans l'application installée, Git affichait une fenêtre noire à chaque lecture."""
        import ast

        for source in (*RACINE.glob("*.py"), *(RACINE / "src").rglob("*.py"), *(RACINE / "executor" / "src").rglob("*.py")):
            if source.name.startswith("test_"):
                continue
            for node in ast.walk(ast.parse(source.read_text(encoding="utf-8-sig"))):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                        and node.func.attr in ("run", "Popen", "check_output", "call")
                        and getattr(node.func.value, "id", "") == "subprocess"):
                    names = {k.arg for k in node.keywords}  # start_new_session : branche hors Windows
                    self.assertTrue({"creationflags", "start_new_session", None} & names, f"{source.name}:{node.lineno}")

    def test_naviguer_ne_relit_pas_le_dossier(self) -> None:
        with patch.object(self.vm.coordination, "tools", side_effect=AssertionError("relu")):
            for key in ("structure", "missions", "dashboard"):
                self.win.navigate_to(key)
        with patch.object(self.vm.coordination, "tools", return_value=[]) as read:
            self.win.dashboard_view.refresh_btn.click()
            self.attendre(self.win.dashboard_view.refresh_btn.isEnabled)
        self.assertTrue(read.called)

    def test_l_indicateur_ne_tourne_que_pendant_une_execution_reelle(self) -> None:
        import threading

        from ai_coordinator_gui.widgets.pulse import Pulse
        from ai_coordinator_gui.workers import TaskRunner

        self.win.show()
        self.win.navigate_to("missions")
        missions = self.win.missions_view
        for area in (missions.content, missions.now):
            area.show()
        step = {"detail": None, "state": "running", "title": "Étape", "agent": "claude", "model": "", "attempts": 1}
        missions.content.show()
        from ai_coordinator_gui.views.missions_view import StepRow
        row = StepRow()
        missions.steps_layout.addWidget(row)
        row.show()
        for state, live, turning in (("running", True, True), ("running", False, False), ("running", True, True),
                                     ("pending", True, False), ("completed", True, False), ("skipped", True, False)):
            row.update_step(step | {"state": state}, "Claude", 3, live)
            self.assertEqual(row.mark.turning(), turning, (state, live))
        # D66 : le bleu ne dit qu'une activité observée ; sans signe, l'étape garde son texte, en gris.
        from ai_coordinator_gui.theme import PALETTE
        for live, teinte in ((True, "accent"), (False, "text_secondary")):
            row.update_step(step, "Claude", 3, live)
            self.assertEqual((row.status.text(), row.status.styleSheet()), ("En cours", f"color: {PALETTE[teinte]};"), live)
        row.update_step(step, "Claude", 3, True)
        self.win.navigate_to("settings")
        self.assertFalse(row.mark.turning())   # écran quitté : aucun travail de dessin
        release, runner, pulse = threading.Event(), TaskRunner(self.win), Pulse()
        pulse.follow(runner)
        self.assertTrue(pulse.isHidden())
        runner.start(lambda: release.wait(20), lambda _r: None, lambda _e: None)
        self.assertTrue(pulse.turning())
        release.set()
        self.attendre(lambda: not runner.busy())
        self.assertFalse(pulse.turning())
        self.assertTrue(pulse.isHidden())

    def test_structure_suit_les_decisions_et_les_preuves(self) -> None:
        view = self.win.structure_view
        self.win.navigate_to("structure")
        self.assertEqual(view.tree.topLevelItemCount(), 7)
        self.assertEqual(view.figure.text(), "Inconnu")
        self.assertFalse(view.notice.isHidden())
        service, key = self.vm.coordination, self.vm.coordination_project_id(self.vm.active_project_id)
        base = self.agent.frame
        self.agent.frame = lambda c, p: base(c, p) | {"questions": [], "method": [
            "vision | ajouter | - | Calculer juste", "route | ajouter | ici | Lecture : add lisible",
            "route | ajouter | - | Suite : soustraction"]}
        framing = service.reflect(key, str(self.root), "Établis le projet")
        self.win._update_workspace()
        self.assertEqual(view.figure.text(), "Inconnu")  # proposé n'est pas validé
        run_id = service.confirm(framing, key, str(self.root), "auto")
        self.attendre(lambda: not service.executing(run_id))
        self.assertEqual(service.runs.run(run_id)["state"], "delivered")
        self.win._watch()
        self.assertIn("sur 2", view.steps.text())
        view._toggle_all()
        names = [i.text(0) for i in view._items()]
        self.assertTrue(any(n.startswith("Lecture") for n in names) and "Suite" in names, names)
        step = next(i for i in view._items() if i.text(0).startswith("Lecture"))
        self.assertEqual(view._node(step)["runs"], [run_id])
        view.mission_requested.emit(run_id)
        self.assertIs(self.win.stack.currentWidget(), self.win.missions_view)
        self.assertGreater(self.win.missions_view._events, 0)

    def test_structure_separe_couverture_et_preuves_sur_le_meme_element(self) -> None:
        from PySide6.QtWidgets import QLabel
        from agents import keep
        from ai_coordinator_gui.widgets.disclosure_row import DisclosureRow
        from test_telemetrie import commit, passing

        service, key = self.vm.coordination, self.vm.coordination_project_id(self.vm.active_project_id)
        view = self.win.structure_view
        texte = "add fonctionne"
        head = commit(self.root, "EXIGENCES.md", f"- {texte}\n")

        def afficher(ident):
            data = service.structure(key, root=str(self.root))
            view.update_structure(self.vm.get_active_project(), data)
            view.tree.setCurrentItem(next(i for i in view._items() if view._node(i)["id"] == ident))
            suivi = next(r for r in view.detail.widget().findChildren(DisclosureRow) if r._title == "Exigences et preuves")
            suivi.set_expanded(True)
            return "\n".join(w.text() for w in suivi.body_widget.findChildren(QLabel))

        avant = list(self.agent.calls)
        self.assertIn("rattachement manquant", afficher("exigences"))
        self.assertIn("Couverture documentaire incomplète", view.analysis.text())
        payload = {field: [] for field in service.store.FRAMING_FIELDS}
        payload.update(objective="Calcul", acceptance=[texte], lots=["Somme"], method=["route | ajouter | ici | Somme"])
        framing = service.store.add_framing(key, "Calcul", payload)
        e, = service._enonces(str(self.root))
        keep(service._registre_path(key, framing), {e["cle"]: e | {"etat": "reprise", "cible": "M1"}})
        service.store.decide_framing(framing, "approved", "Moi", "ok")
        self.assertIn("preuve insuffisante", afficher("M1"))
        self.assertIn("Couverture documentaire complète", view.analysis.text())
        self.assertIn("Exigences suivies (registre) · 1 inconnue", view.analysis.text())

        mission = service.engine.create(framing, self.root)
        service.runs.update_run(mission, state="suspended", message="Quota épuisé.")
        self.assertIn("Motif de l’attente · Quota épuisé.", afficher("M1"))
        for step in service.runs.steps(mission):
            if step["kind"] in ("development", "correction"):
                service.runs.update_step(step["id"], state="completed" if step["kind"] == "development" else "skipped")
        review = {"commit": head, "verdict": "approved", "issues": [],
                  "criteria": [{"criterion": texte, "status": "met", "evidence": "test_calc.py"}]}
        service.runs.update_run(mission, state="delivered", review=review,
                                tests={"commit": head, "results": [passing("test_calc.py")]})
        detail = afficher("M1")
        for attendu in ("Cible · add fonctionne", "EXIGENCES.md:1", "écart corrigé", head[:12], mission[:8], "test_calc.py"):
            self.assertIn(attendu, detail)
        self.assertNotIn("Écart restant", detail)
        self.assertIn("Exigences suivies (registre) · 1 conforme", view.analysis.text())
        # L'arbre métier ne change pas. Le détail sélectionné doit perdre son ancien succès.
        service.runs.update_run(mission, review=review | {"commit": "ancienne"})
        detail = afficher("M1")
        self.assertIn("périmée", detail)
        self.assertIn("À satisfaire · add fonctionne", detail)
        self.assertNotIn("écart corrigé", detail)
        with patch.object(service, "_registres", side_effect=PermissionError("occupé")):
            data = service.structure(key, root=str(self.root))
            view.update_structure(self.vm.get_active_project(), data)
            self.assertIn("Suivi incomplet", view.analysis.text())
            self.assertIn("Couverture documentaire inconnue", view.analysis.text())
            self.assertTrue(view.bar.isHidden())
            self.assertIsNone(data["suivi_exigences"])
        self.assertIn("périmée", afficher("M1"))
        self.assertEqual(self.agent.calls, avant)

    def test_structure_signale_la_source_illisible_meme_sans_enonce(self) -> None:
        from PySide6.QtWidgets import QLabel
        from test_telemetrie import commit

        service, key = self.vm.coordination, self.vm.coordination_project_id(self.vm.active_project_id)
        commit(self.root, "EXIGENCES.md", "")
        data = service.structure(key, root=str(self.root))
        view = self.win.structure_view
        view.update_structure(self.vm.get_active_project(), data)
        self.assertEqual(data["couverture"], "incomplete")
        self.assertIn("Lecture des sources incomplète", view.analysis.text())
        self.assertNotIn("0 section", view.analysis.text())
        self.assertIn("EXIGENCES.md", "\n".join(w.text() for w in view.ecarts.body_widget.findChildren(QLabel)))

    def test_structure_propose_des_cartes_contextuelles_sans_ia(self) -> None:
        from ai_coordinator_gui.widgets.action_card import ActionCard

        service = self.vm.coordination
        key = self.vm.coordination_project_id(self.vm.active_project_id)
        base = self.agent.frame
        self.agent.frame = lambda c, p: base(c, p) | {"questions": [], "method": [
            "vision | ajouter | - | But",
            "route | ajouter | - | Étape ouverte Priorité 2",
            "route | ajouter | - | Étape prioritaire Priorité 1, Dépend de M2"]}
        framing = service.reflect(key, str(self.root), "Établis le projet")
        service.validate(framing, key, "auto")
        self.win._update_workspace()
        view = self.win.structure_view
        self.win.navigate_to("structure")
        view._toggle_all()
        # Un prérequis inachevé passe avant ce qui l'attend, même déclaré prioritaire.
        self.assertIn("Prochaine étape : Étape ouverte", view.next_label.text())
        view.next_btn.click()
        self.assertEqual(view._node(view.tree.currentItem())["id"], "M2")
        item = next(i for i in view._items() if view._node(i)["id"] == "M3")
        view.tree.setCurrentItem(item)
        lignes = dict(view._node(item)["lines"])
        self.assertEqual(lignes["Priorité"], "1")
        self.assertTrue(lignes["Dépend de"].startswith("M2 · "))
        cartes = view.detail.widget().findChildren(ActionCard)
        self.assertTrue(cartes)
        self.assertIn("Poursuivre ce chantier", cartes[0].title.text())
        avant = len(self.prompts)
        cartes[0].click()
        texte = self.view.idee_edit.toPlainText()
        self.assertTrue(texte.startswith("Poursuivre ce chantier"))
        self.assertIn("Élément M3 : Étape prioritaire", texte)
        self.assertIn("Prérequis : M2", texte)
        self.assertEqual(len(self.prompts), avant)  # prépare seulement : aucun appel IA

    def test_structure_filtre_les_travaux_connus_sans_perdre_leur_parent_et_prepare_une_idee(self):
        from workspace import RESUME, request
        from PySide6.QtWidgets import QPushButton

        service = self.vm.coordination
        key = self.vm.coordination_project_id(self.vm.active_project_id)
        payload = {field: [] for field in service.store.FRAMING_FIELDS}
        payload.update(objective="Reprise structurée", acceptance=["Chaque état est relié à sa source."], method=[
            "vision | ajouter | - | But",
            "route | ajouter | @parent | Chantier",
            "route | ajouter | @done ; dans @parent ; acquis | Fait [calc.py]",
            "route | ajouter | @open ; dans @parent ; à réaliser | À faire",
            "route | ajouter | @check ; dans @parent ; à tester | À tester",
            "route | ajouter | @blocked ; dans @parent ; bloqué | Bloqué",
            "route | ajouter | @unknown ; dans @parent ; non précisé | Inconnu",
            "route | ajouter | @later ; dans @parent ; à réaliser ; plus tard | Ensuite",
            "route | ajouter | @sim ; dans @parent ; acquis ; preuve simulé | Simulation à vérifier"])
        framing = service.store.add_framing(key, request(RESUME), payload)
        service.store.decide_framing(framing, "approved", "Moi", "ok")
        view = self.win.structure_view
        self.win._update_workspace()
        self.win.navigate_to("structure")
        def visibles(code):
            view.work_filter.setCurrentIndex(view.work_filter.findData(code))
            return {view._node(i)["id"] for i in view._items() if not i.isHidden()}
        self.assertTrue({"developpement", "M2", "M4", "M5", "M6", "M7", "M9"} <= visibles("remaining"))
        self.assertFalse({"M3", "M8"} & visibles("remaining"))
        self.assertTrue({"developpement", "M2", "M5", "M9"} <= visibles("check"))
        self.assertNotIn("M4", visibles("check"))
        self.assertTrue({"M2", "M6"} <= visibles("blocked"))
        self.assertTrue({"M2", "M3"} <= visibles("done"))
        self.assertNotIn("M9", visibles("done"))
        self.assertTrue({"M2", "M7"} <= visibles("unknown"))
        self.assertTrue({"M2", "M8"} <= visibles("later"))
        self.assertTrue({"vision", "M3", "M8"} <= visibles("all"))
        item = next(i for i in view._items() if view._node(i)["id"] == "M4")
        view.tree.setCurrentItem(item)
        before = len(self.prompts)
        before_framings = len(service.store.framings(key))
        button = next(b for b in view.detail.widget().findChildren(QPushButton) if b.text() == "Ajouter une idée ici")
        with patch("ai_coordinator_gui.views.structure_view.QInputDialog.getMultiLineText",
                   return_value=("Améliorer la lisibilité de l'étape.", True)):
            button.click()
        texte = self.view.idee_edit.toPlainText()
        self.assertTrue(texte.startswith("Étudier une idée"))
        self.assertIn("Élément du référentiel M4", texte)
        self.assertIn("Améliorer la lisibilité de l'étape.", texte)
        self.assertEqual(len(self.prompts), before)
        self.assertEqual(len(service.store.framings(key)), before_framings)
        self.assertEqual(service.runs.runs(key), [])
        self.win.navigate_to("structure")
        with patch("ai_coordinator_gui.views.structure_view.QInputDialog.getMultiLineText", return_value=("", False)):
            view.add_idea_btn.click()
        self.assertIs(self.win.stack.currentWidget(), view)

    def test_analyse_sans_diff_rend_les_constats_visibles_et_rattaches_au_projet(self):
        import json
        from PySide6.QtWidgets import QLabel, QPushButton
        service = self.vm.coordination
        project = self.vm.get_active_project()
        key = self.vm.coordination_project_id(project.project_id)
        payload = {field: [] for field in service.store.FRAMING_FIELDS}
        payload.update(objective="Retrouver le plan", acceptance=["Les lacunes sont identifiées."], lots=["Analyse"])
        fid = service.store.add_framing(key, "Retrouver le plan", payload)
        service.store.decide_framing(fid, "approved", "Moi", "ok")
        head = self.sh(self.root, "rev-parse", "HEAD").strip()
        ident = "analyse-resultat"
        service.runs.create({
            "id": ident, "project_id": key, "framing_id": fid, "title": "Bilan",
            "root": str(self.root), "state": "delivered", "message": "Analyse terminée. Aucun fichier modifié.",
            "base_branch": "developpement", "base_sha": head, "head_sha": head, "branch": "aic/analyse",
            "commands": "[]", "created_at": 1000.0, "finished_at": 1001.0,
            "plan": json.dumps([{"lot": 0, "title":"Bilan", "changes_files":False}]),
            "review": json.dumps({"commit":head, "verdict":"approved", "issues":[], "criteria":[], "agent":"", "independent":False})},
            [{"position":0, "kind":"analysis", "title":"Bilan", "state":"completed", "agent":"chef",
              "detail":json.dumps({"text":"## Lacunes et réserves\n- Huit domaines restent sans règles.\n## Conclusion\nLe document historique est absent."})}])
        run = service.runs.run(ident)
        self.assertIn("Analyse terminée", service.synthese(run)["titre"])
        self.assertIn("pas fait l'objet", service.synthese(run)["points"][0][0])
        self.assertFalse(service.zero_blocage(run | {"tests": {"commit": head, "results": []}}, 0))
        data = service.structure(key, root=str(self.root))
        self.assertEqual(data["analyses_recentes"][0]["id"], ident)
        self.assertIn("Huit domaines", data["analyses_recentes"][0]["texte"])
        self.win._update_workspace()
        self.win._open_mission(ident)
        mission = self.win.missions_view
        labels = "\n".join(l.text() for l in mission.result.findChildren(QLabel) if not l.isHidden())
        self.assertIn("Huit domaines restent sans règles", labels)
        self.assertIn("ne valident pas les conclusions", labels)
        avant = len(self.prompts)
        bouton = next(b for b in mission.result.findChildren(QPushButton) if b.text() == "Préparer la mise à jour de Structure")
        bouton.click()
        self.assertIn("Huit domaines", self.view.idee_edit.toPlainText())
        self.assertEqual(len(self.prompts), avant)

    def test_idee_contextuelle_approuvee_reste_un_travail_futur_sans_mission(self):
        from workspace import IDEA, request
        service = self.vm.coordination
        key = self.vm.coordination_project_id(self.vm.active_project_id)
        payload = {field: [] for field in service.store.FRAMING_FIELDS}
        payload.update(objective="Fondations", acceptance=["Le but est établi."],
                       method=["vision | ajouter | - | But", "route | ajouter | - | Chantier"])
        parent = service.store.add_framing(key, "Fondations", payload)
        service.store.decide_framing(parent, "approved", "Moi", "ok")
        base = self.agent.frame
        self.agent.frame = lambda c, p: base(c, p) | {
            "questions": [], "method": ["route | ajouter | ici ; dans M2 | Amélioration",
                                         "route | terminer | M2 | Travail réalisé"],
        }
        demande = request(IDEA) + "Élément du référentiel M2 : Chantier. Idée : améliorer le résultat."
        ident = service.reflect(key, str(self.root), demande)
        cadrage = next(f for f in service.store.framings(key) if f["id"] == ident)
        self.assertEqual(cadrage["payload"]["lots"], [])
        self.assertTrue(any("Travail futur proposé" in p for p in cadrage["payload"]["proposal"]))
        self.assertFalse(any("terminer" in p for p in cadrage["payload"]["method"]))
        self.assertEqual(len(service.method(key)["items"]), 2)
        service.validate(ident, key, "")
        items = service.method(key)["items"]
        self.assertEqual(items[-1]["parent"], "M2")
        self.assertEqual(items[-1]["state"], "ouvert")
        self.assertEqual(items[1]["state"], "ouvert")
        self.assertEqual(service.runs.runs(key), [])

    def _missions_terminees(self, key: str, debut: int, n: int, said: str) -> None:
        """Missions terminées simulées dans missions.db, chacune avec une correction qui dit ``said``."""
        import json

        for k in range(debut, debut + n):
            run_id = f"{k:08d}-lecon"
            self.vm.coordination.runs.create({
                "id": run_id, "project_id": key, "framing_id": f"cadrage-{run_id}", "title": f"Mission {k}",
                "root": str(self.root), "state": "delivered", "message": "Livré", "base_branch": "developpement",
                "base_sha": "a", "head_sha": "a", "branch": "aic/x", "commands": "[]", "created_at": 1000.0 + k,
                "finished_at": 1_766_000_000.0 + k * 86_400,
                "review": json.dumps({"verdict": "approved", "commit": "a", "issues": [], "criteria": []})},
                [{"position": 0, "kind": "correction", "title": "Correction", "state": "completed",
                  "detail": json.dumps({"defauts": [{"correction": 1, "constats": [said]}]})}])

    def _detail_mission(self, data: dict, ident: str) -> str:
        from PySide6.QtWidgets import QLabel

        view = self.win.structure_view
        view.update_structure(self.vm.get_active_project(), data)
        view.tree.setCurrentItem(next(i for i in view._items() if view._node(i)["id"] == ident))
        self.attendre(lambda: view._ecarts_mission._lecture is None)
        return "\n".join(w.text() for w in view.detail.widget().findChildren(QLabel) if not w.isHidden())

    def test_structure_lit_les_preuves_et_le_journal_de_la_mission_choisie_sans_ia(self) -> None:
        import telemetrie
        from test_telemetrie import checked, rounds

        service, key = self.vm.coordination, self.vm.coordination_project_id(self.vm.active_project_id)
        self._missions_terminees(key, 1, 2, "Ancien constat")
        ident = "00000001-lecon"
        a, b = "calc.py::test_add", "calc.py::test_total"
        avant, apres = [checked(a), checked(b, True)], [checked(a, True), checked(b)]
        run, corrections = rounds(avant, apres, avant)
        service.runs.update_step(service.runs.steps(ident)[0]["id"], **corrections[0])
        service.runs.update_run(ident, state="suspended", message="Quota épuisé.", finished_at=None,
                                head_sha=run["head_sha"], tests=run["tests"], review=None)

        with patch.object(service.engine, "_ask", side_effect=AssertionError("appel IA")) as ia:
            data = service.structure(key)
            texte = self._detail_mission(data, ident)
            for attendu in ("Objectif", "Mission 1", "État prouvé", "version 3", "Motif de l’attente", "Quota épuisé.",
                            "Corrections contradictoires", "1 et 2 · calc.py", "Écarts restants", a + " · revenu", b + " · corrigé"):
                self.assertIn(attendu, texte)
            self.assertNotIn(b, texte.split("Écarts restants")[-1])
            self.assertNotIn("Arrêt des corrections", texte)
            # Aucun changement d'état ni d'arbre, seul le journal vient d'être complété.
            arret = "Arrêt des corrections : un même point revient après sa correction."
            service.runs.event(ident, arret)
            service.runs.event(ident, arret)
            self.assertEqual(self._detail_mission(data, ident).count(arret), 1)
            hits = telemetrie._gaps.cache_info().hits
            self.assertEqual(len(service.ecarts_mission(ident)["ecarts"]), 2)
            self.assertGreater(telemetrie._gaps.cache_info().hits, hits)
            self.assertNotIn(arret, self._detail_mission(data, "00000002-lecon"))
            ia.assert_not_called()

    def test_les_echecs_deja_connus_sont_comptes_sans_noyer_les_ecarts_a_traiter(self) -> None:
        service, key = self.vm.coordination, self.vm.coordination_project_id(self.vm.active_project_id)
        self._missions_terminees(key, 1, 1, "sans fichier cité")
        ident = "00000001-lecon"
        service.runs.update_step(service.runs.steps(ident)[0]["id"], detail={"defauts": []})
        connus = [f"tests/test_a.py::test_{n}" for n in range(9)]
        resultat = {"command": "python -m pytest -q", "argv": ["python", "-m", "pytest", "-q"], "status": "failed", "output": "",
                    "failed": [*connus, "test_b.py::casse"], "nouveaux": ["test_b.py::casse"], "deja_avant": connus,
                    "instables": [], "droits": True, "nature": "code"}
        service.runs.update_run(ident, tests={"commit": "a", "results": [resultat]})
        restants = self._detail_mission(service.structure(key), ident).split("Écarts restants")[-1]
        self.assertIn("9 tests bloqués par l’environnement d’essai", restants)
        self.assertIn("tests/test_a.py", restants)
        self.assertNotIn("test_a.py::", restants)
        self.assertIn("test_b.py::casse · ouvert", restants)      # un nouvel échec reste toujours nommé

    def test_une_etape_inachevee_reste_dans_les_ecarts_de_structure(self) -> None:
        from PySide6.QtWidgets import QLabel
        from ai_coordinator_gui.views.structure_view import EcartsMission

        etape = {"id": "étape:0", "genre": "étape", "valeur": "Export CSV", "etat": "ouvert", "cause": "inachevé", "preuve": None,
                 "raison_registre": "", "echecs": [], "raison": "Étape de réalisation inachevée."}
        lu = {"arret": "", "ecarts": [], "reussies": 0, "version": "a", "illisibles": 0, "contradictions": [], "stagnation_controle": "",
              "rapprochement": {"presence": True, "maniere": "ascendance", "leves": [], "restants": [etape]},
              "rapprochement_dit": "travail présent dans le projet ; reste : Export CSV"}
        vue = EcartsMission(lambda _: lu, "m")
        vue._montrer(lu)
        restants = "\n".join(w.text() for w in vue.findChildren(QLabel)).split("Écarts restants")[-1]
        self.assertIn("Export CSV · ouvert", restants)
        self.assertIn("Étape de réalisation inachevée.", restants)
        self.assertNotIn("Aucun écart", restants)

    def test_structure_distingue_absence_de_preuve_registre_vide_et_lecture_impossible(self) -> None:
        service, key = self.vm.coordination, self.vm.coordination_project_id(self.vm.active_project_id)
        self._missions_terminees(key, 1, 1, "calc.py : résultat incomplet")
        ident = "00000001-lecon"
        data = service.structure(key)
        texte = self._detail_mission(data, ident)
        self.assertIn("Aucune vérification sur la version courante.", texte)
        self.assertIn("résultat incomplet · inconnu", texte)
        self.assertNotIn("Aucun écart", texte)
        step_id = service.runs.steps(ident)[0]["id"]
        service.runs.update_step(step_id, detail={"defauts": []})
        texte = self._detail_mission(data, ident)
        self.assertIn("Aucun écart restant enregistré.", texte)
        self.assertIn("Aucune preuve d’exécution", texte)  # un avis approuvé ne prouve aucune exécution
        with patch.object(service.runs, "events", side_effect=OSError("fichier occupé")):
            texte = self._detail_mission(data, ident)
            self.assertIn("illisibles", texte)
            self.assertNotIn("Aucun écart", texte)
        service.runs.update_step(step_id, detail={"defauts": [None]})
        texte = self._detail_mission(data, ident)
        self.assertIn("1 enregistrement illisible", texte)
        self.assertNotIn("Aucun écart", texte)
        service.runs.update_step(step_id, detail={"defauts": []})
        service.runs.update_run(ident, tests={"commit": "a", "results": [{"command": "pytest", "status": "passed"}]})
        texte = self._detail_mission(data, ident)
        self.assertIn("1 commande réussie · version a", texte)
        self.assertIn("Aucun écart restant enregistré.", texte)

    def test_les_constats_repetes_sont_vus_et_retirables_dans_structure(self) -> None:
        from PySide6.QtWidgets import QLabel, QPushButton

        service, key = self.vm.coordination, self.vm.coordination_project_id(self.vm.active_project_id)
        view = self.win.structure_view
        textes = lambda: [w.text() for w in view.lecons.body_widget.findChildren(QLabel) if not w.isHidden()]
        boutons = lambda: [b for b in view.lecons.body_widget.findChildren(QPushButton) if not b.isHidden()]
        view._montrer_lecons({"lecons": [], "missions": 0, "illisibles": 0, "erreur": ""})
        self.assertEqual(textes(), ["Aucun constat répété pour l'instant."])
        dit = "python -m pytest échoue. Nouveaux échecs : tests/test_calc.py::test_add."
        self._missions_terminees(key, 1, 1, dit)
        self._missions_terminees("autre-projet", 5, 3, dit)        # un autre projet ne compte jamais
        self.assertEqual(service._bloc_lecons(service.lecons(key)), "")     # une seule mission : une observation
        view._montrer_lecons(service.lecons(key))
        self.assertEqual(textes(), ["Aucun constat répété pour l'instant."])
        self._missions_terminees(key, 2, 1, dit)
        lu = service.lecons(key)
        test = next(x for x in lu["lecons"] if x["cle"] == "test:tests/test_calc.py::test_add")
        self.assertEqual((test["etat"], test["missions"], test["provenance"], test["eprouvees"]),
                         ("actif", 2, ["00000002", "00000001"], 2))
        self.assertIn("tests/test_calc.py::test_add", service._bloc_lecons(lu))
        avant = (service.runs.runs(key), [service.runs.steps(r["id"]) for r in service.runs.runs(key)])
        view._montrer_lecons(lu)
        self.assertIn("Transmis au cadrage et aux missions · missions 00000002, 00000001 · dernière le",
                      " ".join(textes()))
        self.assertEqual({b.text() for b in boutons()}, {"Ne plus transmettre"})
        with patch.object(self.win, "_update_workspace") as relu:
            next(b for b in boutons() if any("test_add" in w.text() for w in b.parentWidget().findChildren(QLabel))).click()
            relu.assert_called_once()
        lu = service.lecons(key)
        self.assertEqual(next(x for x in lu["lecons"] if x["cle"] == test["cle"])["etat"], "retiré")
        self.assertNotIn("test_add", service._bloc_lecons(lu))
        self.assertTrue((service.data_dir / "telemetrie" / "lecons_retirees.json").is_file())
        self.assertEqual(avant, (service.runs.runs(key), [service.runs.steps(r["id"]) for r in service.runs.runs(key)]))
        view._montrer_lecons(lu)
        self.assertIn("Transmettre à nouveau", {b.text() for b in boutons()})
        with patch.object(self.win, "_update_workspace"):
            next(b for b in boutons() if b.text() == "Transmettre à nouveau").click()
        self.assertIn("test_add", service._bloc_lecons(service.lecons(key)))

    def test_un_enseignement_ancien_reste_retirable_depuis_structure(self) -> None:
        from PySide6.QtWidgets import QLabel, QPushButton

        service, key = self.vm.coordination, self.vm.coordination_project_id(self.vm.active_project_id)
        self._missions_terminees(key, 1, 2, "ancien.py : défaut")
        self._missions_terminees(key, 3, 10, "sans fichier cité")
        view, cle = self.win.structure_view, "fichier:ancien.py"
        etat = lambda: next(x["etat"] for x in service.lecons(key)["lecons"] if x["cle"] == cle)
        bouton = lambda: next(b for b in reversed(view.lecons.body_widget.findChildren(QPushButton)) if not b.isHidden() and any(
            "ancien.py" in w.text() for w in b.parentWidget().findChildren(QLabel)))
        self.assertEqual(etat(), "ancien")
        view._montrer_lecons(service.lecons(key))
        self.assertEqual(bouton().text(), "Ne plus transmettre")
        with patch.object(self.win, "_update_workspace"):
            bouton().click()
            self.assertEqual(etat(), "retiré")
            self._missions_terminees(key, 20, 1, "ancien.py : défaut")      # il revient : le choix de l'utilisateur tient
            self.assertNotIn(cle, service.lecons(key)["transmis"])
            view._montrer_lecons(service.lecons(key))
            self.assertEqual(bouton().text(), "Transmettre à nouveau")

    def test_structure_n_annonce_transmis_que_ce_que_le_bloc_borne_contient(self) -> None:
        from PySide6.QtWidgets import QLabel, QPushButton

        view = self.win.structure_view
        lecon = lambda cle: {"cle": cle, "etat": "actif", "texte": f"Le test {cle} a échoué.",
                             "provenance": ["aaaaaaaa", "bbbbbbbb"], "derniere_le": "2026-12-01"}
        view._montrer_lecons({"lecons": [lecon("test:a"), lecon("test:b")], "missions": 2, "illisibles": 0,
                              "erreur": "", "transmis": ["test:a"]})
        textes = " ".join(w.text() for w in view.lecons.body_widget.findChildren(QLabel) if not w.isHidden())
        self.assertEqual(textes.count("Transmis au cadrage et aux missions"), 1)
        self.assertIn("Non transmis : le bloc des constats répétés, de longueur limitée, est déjà plein", textes)
        boutons = [b.text() for b in view.lecons.body_widget.findChildren(QPushButton) if not b.isHidden()]
        self.assertEqual(boutons, ["Ne plus transmettre", "Ne plus transmettre"])   # retirer l'un fait place à l'autre

    def test_la_confirmation_du_retablissement_dit_ce_qui_est_vraiment_transmis(self) -> None:
        service, key = self.vm.coordination, self.vm.coordination_project_id(self.vm.active_project_id)
        self._missions_terminees(key, 1, 2, "ancien.py : défaut")
        self._missions_terminees(key, 3, 10, "recent.py : défaut")      # ancien.py n'est plus dans les 10 dernières
        message = lambda: self.win.statusBar().currentMessage()
        with patch.object(self.win, "_update_workspace"):
            for cle in ("fichier:ancien.py", "fichier:recent.py"):
                self.win._toggle_lecon(cle, True)
                self.assertEqual(message(), "Ce constat ne sera plus transmis.")
            self.win._toggle_lecon("fichier:ancien.py", False)
            self.assertNotIn("fichier:ancien.py", service.lecons(key)["transmis"])
            self.assertNotEqual(message(), "Ce constat sera de nouveau transmis.")
            self.assertIn("n'est pas transmis pour l'instant : il est absent des dernières missions terminées", message())
            self.win._toggle_lecon("fichier:recent.py", False)
            self.assertIn("fichier:recent.py", service.lecons(key)["transmis"])
            self.assertEqual(message(), "Ce constat sera de nouveau transmis.")

    def test_des_retraits_illisibles_ne_sont_jamais_pris_pour_aucun_retrait(self) -> None:
        service, key = self.vm.coordination, self.vm.coordination_project_id(self.vm.active_project_id)
        self._missions_terminees(key, 1, 2, "a.py : défaut")
        self.assertIn("a.py", service._bloc_lecons(service.lecons(key)))
        fichier = service.data_dir / "telemetrie" / "lecons_retirees.json"
        fichier.parent.mkdir(parents=True, exist_ok=True)
        fichier.write_text("{abîmé", encoding="utf-8")
        lu = service.lecons(key)
        self.assertIn("illisible", lu["erreur"])
        self.assertEqual(service._bloc_lecons(lu), "")
        self.assertNotIn("actif", {x["etat"] for x in lu["lecons"]})
        with self.assertRaises(ValueError):
            service.retirer_lecon(key, "fichier:a.py")
        self.assertEqual(fichier.read_text(encoding="utf-8"), "{abîmé")

    def test_page_projet_adapte_son_ordre_et_montre_des_fondations_reelles(self) -> None:
        home = self.win.dashboard_view
        self.win.navigate_to("dashboard")
        self.attendre(lambda: bool(getattr(home.base_row, "facts", None)))   # lues après l'ouverture, sans bloquer
        rows = {name: (state, text) for name, state, text in home.base_row.facts}
        self.assertEqual(rows["Dossier local"][0], "ok")
        self.assertIn(str(self.root.name), rows["Dossier local"][1])
        self.assertFalse(home.about_row.body_widget.isVisible() or home.base_row.body_widget.isVisible())
        calme = list(home._order)
        home._arrange("mission")
        self.assertNotEqual(list(home._order), calme)
        self.assertEqual(sorted(home._order), sorted(calme))   # mêmes composants, autre ordre

    def test_fiabilite_du_rapport_bloque_une_branche_modifiee(self) -> None:
        import subprocess

        service, key = self.vm.coordination, self.vm.coordination_project_id(self.vm.active_project_id)
        base = self.agent.frame
        self.agent.frame = lambda c, p: base(c, p) | {"questions": []}
        framing = service.reflect(key, str(self.root), "Clarifie add encore")
        run_id = service.confirm(framing, key, str(self.root), "auto")
        self.attendre(lambda: not service.executing(run_id))
        view = self.win.missions_view
        view.ouvrir(run_id)
        self.win.navigate_to("missions")
        self.attendre(lambda: bool(view._trust and view._trust[1]))
        self.assertIn("Aucune contradiction critique", view.trust_text.text())
        self.assertTrue(view.buttons["integrate"].isEnabled())
        self.assertEqual(view.buttons["deepen"].isHidden(), view._trust[1]["independant"])   # inutile si déjà indépendant
        run = service.runs.run(run_id)
        git = lambda *a: subprocess.run(["git", "-C", str(self.root), "-c", "user.name=T", "-c", "user.email=t@example.invalid", *a],
                                        check=True, capture_output=True, text=True).stdout.strip()
        git("update-ref", "refs/heads/" + run["branch"], git("commit-tree", run["head_sha"] + "^{tree}", "-p", run["head_sha"], "-m", "x"))
        view.recharger()
        self.attendre(lambda: bool(view._trust and view._trust[1] and view._trust[1]["bloque"]))
        self.assertFalse(view.buttons["integrate"].isEnabled())
        self.assertIn("non fiable", view.trust_text.text())

    def test_premier_affichage_sans_lire_le_dossier_sur_le_fil_de_l_ecran(self) -> None:
        service, lectures = self.vm.coordination, []
        reel = service._listing

        def lire(root):
            lectures.append(threading.get_ident())
            return reel(root)

        with patch.object(service, "_listing", side_effect=lire):
            self.assertTrue(service.workspace(self.vm.active_project_id, str(self.root), service.UNREAD)["partial"])
            self.assertEqual(lectures, [])
            self.win._workspace = (None, None)
            self.win._update_workspace()
            self.assertEqual(lectures, [])
            self.attendre(lambda: bool(lectures) and not self.win._workspace[1]["partial"])
        self.assertNotIn(threading.get_ident(), lectures)

    def test_une_lecture_longue_ne_se_relance_pas_sans_fin(self) -> None:
        """Grand projet : la surveillance passe plusieurs fois pendant une lecture ; une seule suffit."""
        service, win, lectures = self.vm.coordination, self.win, []
        self.attendre(lambda: not win._read_runner.busy() and not win._workspace[1]["partial"])
        reel = service.workspace

        def lente(*args):
            if args[2] is None:
                lectures.append(1)
                time.sleep(0.4)
            return reel(*args)

        with patch.object(service, "workspace", side_effect=lente), patch.object(win, "isActiveWindow", return_value=True):
            win._read_stamp = None   # le projet vient de changer
            fin = time.monotonic() + 3
            while time.monotonic() < fin:
                win._watch()
                self.app.processEvents()
                time.sleep(0.02)
            self.attendre(win.dashboard_view.refresh_btn.isEnabled)
        self.assertEqual(len(lectures), 1)

    def test_couverture_suit_les_documents_quand_le_projet_change(self) -> None:
        service, items = self.vm.coordination, [{"id": "M1", "text": "But [VISION.md:1]", "state": "ouvert", "history": [{"framing": "f"}]}]
        for contenu, total in (("# Vision\n\n## But\n\nAider.\n", 1), ("# Vision\n\n## But\n\nAider.\n\n## Public\n\nTous.\n", 2)):
            (self.root / "VISION.md").write_text(contenu, encoding="utf-8")
            self.sh(self.root, "add", "--", "VISION.md")
            self.sh(self.root, "commit", "-m", "vision")
            mesure = service._couverture(None, items, str(self.root), True)
            self.assertGreaterEqual(mesure["vision"]["non_lus"], total)
            apres = mesure["vision"]["total"]
        self.assertGreater(apres, 1)

    def test_fermer_quand_une_tache_vient_de_finir(self) -> None:
        """Fin émise mais pas encore reçue par l'écran : la fermeture attendait 20 s, puis était refusée."""
        runner = self.win.missions_view._deep_runner
        runner.start(lambda: None, lambda _: None, lambda _: None)
        time.sleep(0.5)   # la boucle d'événements n'a rien traité
        debut = time.monotonic()
        self.assertTrue(runner.shutdown(3000))
        self.assertLess(time.monotonic() - debut, 2)

    def test_outils_trouves_montres_avant_toute_ia(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        view, service = self.win.scoping_view, self.vm.coordination
        report = {"date": "", "requetes": [], "erreurs": [], "candidats": [{"nom": "x/outil", "url": "u", "usage": "Vérifie le code"}]}
        avant = list(self.agent.calls)
        with patch.object(service, "search_tools", return_value=report), patch.object(
                QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            view.preparer("outils")
            self.attendre(lambda: not view._runner.busy())
        self.assertIn("• x/outil : Vérifie le code", view.activite_label.text())
        self.assertEqual(self.agent.calls, avant)

    def test_consolider_ne_porte_que_sur_les_ecarts(self) -> None:
        from workspace import facts

        view = self.win.scoping_view
        view.preparer("consolider", "• Moteur : « a.md » cité mais absent du dépôt")
        text = view.idee_edit.toPlainText()
        self.assertIn("traite seulement les écarts", text)
        self.assertTrue(text.endswith("absent du dépôt"))
        self.assertEqual(list(facts(text, self.root)), ["faits mesurés : technologies"])   # aucun audit joint

    def test_entree_ne_vaut_jamais_accord(self) -> None:
        from PySide6.QtWidgets import QMessageBox

        box = "ai_coordinator_gui.views.missions_view.QMessageBox.question"
        with patch(box, return_value=QMessageBox.StandardButton.No) as asked:
            self.assertFalse(self.win.missions_view._demander("a", "b"))
        self.assertEqual(asked.call_args.args[-1], QMessageBox.StandardButton.No)

    def test_fermer_pendant_un_second_controle(self) -> None:
        from orchestrator import Control

        view, arrete = self.win.missions_view, threading.Event()
        view._deep_control = Control()
        with patch.object(view._deep_control, "stop", side_effect=arrete.set):
            view._deep_runner.start(lambda: arrete.wait(20), lambda _: None, lambda _: None)
            debut = time.monotonic()
            self.assertTrue(view.shutdown())
        self.assertLess(time.monotonic() - debut, 5)

    def test_une_fenetre_fermee_ne_lance_plus_de_lecture(self) -> None:
        self.win.close()
        with patch.object(self.win._read_runner, "start") as lecture:
            self.win._reread(quiet=True)
        lecture.assert_not_called()

    def test_lire_un_projet_ne_fige_pas_la_fenetre(self) -> None:
        from PySide6.QtCore import QTimer

        from ai_coordinator_gui.services.project_discovery import ProjectDiscoveryError
        from ai_coordinator_gui.widgets.add_project import AddProjectDialog

        lire, battements, horloge = self.vm.discover_project, [], QTimer()
        horloge.timeout.connect(lambda: battements.append(time.monotonic()))

        def lent(folder):
            time.sleep(0.6)
            return lire(folder)

        dialog = AddProjectDialog(self.vm, "importer", self.win)
        dialog.import_folder.setText(str(self.root))
        horloge.start(20)
        with patch.object(self.vm, "discover_project", side_effect=lent):
            dialog.discover()
        horloge.stop()
        self.assertTrue(dialog.save_btn.isEnabled())
        self.assertGreater(len(battements), 10)   # 0 quand la lecture tient le fil de l'ecran
        dialog.import_folder.setText(str(self.tmp / "absent"))
        with patch.object(self.vm, "discover_project", side_effect=ProjectDiscoveryError("dossier absent")):
            dialog.discover()
        self.assertEqual((dialog.error.text(), dialog.save_btn.isEnabled()), ("dossier absent", False))

    def test_cadrage_operation_contextualise_sans_tests_logiciels_preliminaires(self) -> None:
        folder = self.tmp / "operation"
        folder.mkdir()
        record = self.vm.add_project(name="Opération", root_path=str(folder), kind="operation")
        service = self.vm.coordination
        # Le parcours de cadrage permet cet historique privé après accord, sans .git dans le dossier utilisateur.
        service.enable_history(str(folder))
        with patch.object(service, "preparer_tests") as tests:
            self.vm.poursuivre_cadrage(record.project_id, "Organiser un diagnostic de stockage en lecture seule")
        tests.assert_not_called()
        self.assertTrue(self.prompts)
        self.assertIn("Opération réelle", self.prompts[-1])
        self.assertIn("ne jamais considérer une preuve documentaire", self.prompts[-1])
        self.assertFalse((folder / ".git").exists())

    def test_projet_termine_archive_puis_rouvert_sans_perdre_reference(self) -> None:
        from PySide6.QtWidgets import QInputDialog, QMessageBox
        from ai_coordinator_gui.services.project_store import ProjectStoreError
        project = self.vm.get_active_project()
        cid = self.vm.coordination_project_id(project.project_id)
        service = self.vm.coordination
        with patch.object(service.runs, "runs", return_value=[{"state": "running"}]):
            with self.assertRaises(ProjectStoreError):
                self.vm.transition_lifecycle(project.project_id, "completed", "Trop tôt")
        projects = self.win.projects_view
        self.win.navigate_to("projects")
        with patch.object(QInputDialog, "getMultiLineText", return_value=("Version livrée, évolution future possible", True)):
            projects._on_lifecycle()
        self.assertEqual(self.vm.get_active_project().lifecycle_state, "completed")
        self.assertEqual(self.vm.get_active_project().coordination_id, cid)
        self.assertTrue(self.win.dashboard_view.intent_card.isHidden())
        with self.assertRaises(ProjectStoreError):
            self.vm.poursuivre_cadrage(project.project_id, "Nouvelle demande")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            projects._on_lifecycle()
        self.assertIsNone(self.vm.get_active_project())
        self.assertEqual(projects.table.rowCount(), 0)
        self.assertTrue(self.vm.list_projects()[0].archived)
        projects.filter.setCurrentIndex(projects.filter.findData("archived"))
        self.assertEqual(projects.table.rowCount(), 1)
        self.assertIn("Rouvrir", projects.open_btn.text())
        with patch.object(QInputDialog, "getMultiLineText", return_value=("Ajouter un nouvel export", True)):
            projects._on_open()
        reopened = self.vm.get_active_project()
        self.assertEqual(reopened.project_id, project.project_id)
        self.assertEqual(reopened.coordination_id, cid)
        self.assertEqual([e.state for e in reopened.lifecycle], ["completed", "archived", "active"])
        self.assertEqual(reopened.lifecycle[-1].note, "Ajouter un nouvel export")
        self.assertEqual(self.prompts, [])

    def test_diagnostic_pc_respecte_la_portee_et_ne_cree_pas_de_mission(self) -> None:
        from pc_diagnostic import project_scope

        software = self.vm.get_active_project()
        folder = self.tmp / "operation-pc"
        folder.mkdir()
        pc = self.vm.add_project(name="Opération PC", root_path=str(folder), kind="operation")
        scope = project_scope(pc.project_id, pc.root_path)
        with patch("pc_diagnostic.summary", side_effect=lambda key: {"scope": key, "text": "Rapport local fictif " + key}), \
             patch("ai_coordinator_gui.main_window.PCDiagnosticDialog") as dialog:
            self.win.refresh_all()
            self.win._reread(quiet=True)
            home = self.win.dashboard_view
            self.attendre(lambda: scope in home.pc_summary_text.text())
            self.assertFalse(home.pc_summary_row.isHidden())
            home.pc_summary_link.click()
            self.assertEqual(dialog.call_args.args[:3], (scope, pc.name, pc.root_path))
            self.win._open_project(software.project_id)
            self.assertTrue(home.pc_summary_row.isHidden())
            # Le diagnostic appartient à l'opération : aucun bouton général dans Outils ni dans Structure.
            for view in (self.win.catalog_view, self.win.structure_view):
                self.assertFalse(hasattr(view, "pc_diagnostic_requested"))
            dialog.reset_mock()
            self.win._open_pc_diagnostic()
            dialog.assert_not_called()
            self.attendre(lambda: not self.win._read_runner.busy())
        self.assertEqual(self.vm.coordination.runs.runs(pc.coordination_id), [])
        self.assertEqual(self.prompts, [])

    def test_creer_operation_sans_mission_ni_git(self) -> None:
        from ai_coordinator_gui.widgets.add_project import AddProjectDialog

        dialog = AddProjectDialog(self.vm, "creer", self.win)
        dialog.create_kind.setCurrentIndex(dialog.create_kind.findData("operation"))
        dialog.idea_edit.setPlainText("Mesurer le stockage sans modifier le PC")
        folder = self.tmp / "operation"
        dialog.create_folder.setText(str(folder))
        self.assertEqual(dialog.create_btn.text(), "Créer le projet")
        dialog.create_btn.click()
        record = self.vm.get_active_project()
        self.assertEqual((dialog.action, record.kind, record.description),
                         ("", "operation", "Mesurer le stockage sans modifier le PC"))
        self.assertEqual(list(folder.iterdir()), [])
        self.win.refresh_all()
        self.win.navigate_to("structure")
        structure = self.win.structure_view
        labels = [structure.tree.topLevelItem(i).text(0) for i in range(structure.tree.topLevelItemCount())]
        self.assertIn("Plan d'action", labels)
        self.assertIn("Bilan et résultats", labels)
        self.assertNotIn("Architecture", labels)
        self.assertEqual(self.vm.coordination.runs.runs(record.coordination_id), [])
        self.assertEqual(self.prompts, [])

    def test_ajouter_un_projet_importe_ou_cree_sans_ia(self) -> None:
        from ai_coordinator_gui.widgets.add_project import AddProjectDialog

        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.vm.remove_project(self.vm.active_project_id)
        dialog = AddProjectDialog(self.vm, "importer", self.win)
        dialog.import_folder.setText(str(self.root))
        dialog.discover()
        self.assertIn("developpement", dialog.facts[3].text())
        dialog.reject()
        self.assertEqual(self.vm.list_projects(), [])  # annuler ne change rien
        dialog.analyse_btn.click()
        self.assertEqual((dialog.action, len(self.vm.list_projects())), ("reprise", 1))
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        again = AddProjectDialog(self.vm, "importer", self.win)
        again.import_folder.setText(str(self.root))
        again.save_btn.setEnabled(True)
        again.save_btn.click()
        self.assertIn("déjà", again.error.text())

        create = AddProjectDialog(self.vm, "creer", self.win)
        create.idea_edit.setPlainText("Un carnet simple")
        create.create_folder.setText(str(self.root))
        create.create_btn.click()
        self.assertIn("pas vide", create.error.text())
        folder = self.tmp / "nouveau"
        create.create_folder.setText(str(folder))
        create.create_btn.click()
        self.assertEqual((create.action, create.idea, list(folder.iterdir())), ("fondations", "Un carnet simple", []))
        self.vm.set_active_project(self.vm.active_project_id)   # comme la fenêtre après un ajout
        self.win.refresh_all()
        self.win._prepare_action(create.action, create.idea)
        self.assertTrue(self.view.idee_edit.toPlainText().endswith("Un carnet simple"))
        self.assertEqual(self.prompts, [])


class RapprochementTextesTests(unittest.TestCase):
    """Sans Qt : _restes et la situation disent la conclusion du même rapprochement (Orchestrator.rapprochement)."""

    RESOLUE = {"presence": True, "maniere": "ascendance", "head": "0123456789abcdef", "raison": "", "resolue": True,
               "leves": [{"id": "test:t.py::a", "valeur": "t.py::a", "provenance": [{"mission": "o", "type": "vérification", "version": "v"}]}],
               "restants": [], "refusees": [], "illisibles": 0, "conclusion": "résolue hors de l’application"}
    PARTIELLE = {**RESOLUE, "resolue": False, "leves": [],
                 "restants": [{"id": "critère:critère 0", "valeur": "critère 0",
                               "raison": "Aucun contrôle d’une version valable ne note ce critère tenu avec une preuve écrite."}]}

    @staticmethod
    def mission(state, vu=None):
        run = {"id": "m", "title": "Registre", "state": state, "message": "Vérifications non concluantes.", "head_sha": "h", "base_sha": "b",
               "review": {"verdict": "changes", "issues": [], "criteria": [{"criterion": "critère 0", "status": "unverified"}]}}
        return {**run, "rapprochement": vu} if vu is not None else run

    def test_une_mission_dont_le_travail_est_dans_le_projet_n_est_plus_a_refaire(self) -> None:
        from ai_coordinator_gui.services.coordination import CoordinationService as S

        dit, = S._restes([self.mission("attention", self.RESOLUE)])
        self.assertEqual(dit, "Registre : mission non terminée (attention), résolue hors de l'application (version 0123456789ab)")
        dit, = S._restes([self.mission("suspended", self.PARTIELLE)])
        self.assertIn("travail présent dans le projet ; reste : critère 0 (Aucun contrôle", dit)
        self.assertNotIn("à reprendre", dit)
        for vu in (None, {**self.RESOLUE, "presence": None}, {**self.RESOLUE, "presence": False}):      # rien d'établi : comme avant
            self.assertEqual(S._restes([self.mission("attention", vu)]), [
                "Registre : critère non confirmé : critère 0", "Registre : mission non terminée (attention), à reprendre avant de la refaire"])
        inconnu = S.dit_rapprochement({**self.PARTIELLE, "erreur": "Preuves illisibles : x", "restants": []})
        self.assertTrue(inconnu.startswith("travail présent dans le projet ; reste : état inconnu"))      # jamais « résolue »

    def test_la_situation_d_une_mission_en_attente_dit_la_meme_conclusion(self) -> None:
        from types import SimpleNamespace

        from ai_coordinator_gui.services.coordination import CoordinationService as S

        for vu, titre, debut in ((self.RESOLUE, "Résolue hors de l'application", "Résolue hors de l'application (version 0123456789ab)."),
                                 (self.PARTIELLE, "Travail déjà dans votre projet", "Travail présent dans le projet ; reste : critère 0")):
            desk = SimpleNamespace(rapprochement=lambda run, vu=vu: vu, dit_rapprochement=S.dit_rapprochement,
                                   decision=lambda run: self.fail("lecture inutile de la décision"))
            now = S._situation(desk, self.mission("attention"), [], False)
            self.assertEqual((now["kind"], now["title"], now["action"]), ("decision", titre, "Votre décision"))
            self.assertTrue(now["lines"][0].startswith(debut))
            self.assertEqual(now["lines"][0][:-1], S.dit_rapprochement(vu)[:1].upper() + S.dit_rapprochement(vu)[1:])
        desk = SimpleNamespace(rapprochement=lambda run: {**self.RESOLUE, "presence": None}, dit_rapprochement=S.dit_rapprochement,
                               decision=lambda run: {"situation": "Le travail est fait. Rien n'a été ajouté à votre projet."})
        now = S._situation(desk, self.mission("attention"), [], False)
        self.assertEqual((now["title"], now["lines"]), ("Votre décision est nécessaire", ["Le travail est fait. Rien n'a été ajouté à votre projet."]))

    def test_rien_n_est_a_refaire_seulement_pour_une_resolution_etablie(self) -> None:
        from types import SimpleNamespace

        from ai_coordinator_gui.services.coordination import CoordinationService as S

        contradictoire = {**self.PARTIELLE, "restants": [{"id": "critère:critère 0", "valeur": "critère 0", "raison": "Preuves contradictoires."}]}
        illisible = {**self.PARTIELLE, "restants": [], "erreur": "Preuves illisibles : x"}
        for vu, rien in ((self.RESOLUE, True), (self.PARTIELLE, False), (contradictoire, False), (illisible, False)):
            desk = SimpleNamespace(rapprochement=lambda run, vu=vu: vu, dit_rapprochement=S.dit_rapprochement,
                                   decision=lambda run: self.fail("lecture inutile de la décision"))
            lignes = S._situation(desk, self.mission("attention"), [], False)["lines"]
            self.assertEqual("Rien n'est à refaire" in " ".join(lignes), rien)
            self.assertIn("La mission reste en attente de votre décision.", lignes[-1])

    def test_la_decision_suit_le_rapprochement_sans_toucher_au_controle(self) -> None:
        from types import SimpleNamespace

        import telemetrie
        from ai_coordinator_gui.services.coordination import CoordinationService as S

        leve = {"id": telemetrie._gap_id("critère", "date exacte"), "valeur": "date exacte",
                "provenance": [{"mission": "o", "type": "contrôle", "version": "v"}]}
        resolue = {**self.RESOLUE, "leves": [leve]}
        partielle = {**self.PARTIELLE, "leves": [leve]}
        run = {**self.mission("attention"), "tests": None, "corrections": 0,
               "review": {"verdict": "changes", "issues": [], "criteria": [{"criterion": "Date  exacte", "status": "unmet"}]}}
        gardee = repr(run["review"])

        def decision(vu):
            engine = SimpleNamespace(reserves=lambda r: ([], []), stalled=lambda r: "", _cut=lambda r: [], _incomplete=lambda r: [],
                                     check_only=lambda r: False, rapprochement=lambda r: vu)
            return S.decision(SimpleNamespace(engine=engine, agent_label=str, cout_reprise=lambda run_id: "Aucun appel."), run)

        avant = decision(None)
        self.assertEqual((avant["points"], avant["conseil"]), (["Demande non remplie : Date  exacte"], "resume"))
        for vu in ({**resolue, "presence": None}, {**resolue, "erreur": "Preuves illisibles : x"}):      # rien d'établi : comme avant
            self.assertEqual(decision(vu)["points"], avant["points"])
        fini = decision(resolue)
        self.assertEqual(fini["points"], [])
        self.assertEqual(fini["conseil"], "wait")
        self.assertIn("Rien n'est à refaire", fini["raison"])
        self.assertNotIn("Demande non remplie : Date  exacte", decision(partielle)["points"])
        self.assertEqual(repr(run["review"]), gardee)       # le contrôle d'origine reste tel quel

    def test_seules_les_missions_en_attente_sont_rapprochees_et_une_erreur_ne_dit_rien(self) -> None:
        from types import SimpleNamespace

        from ai_coordinator_gui.services.coordination import CoordinationService as S

        appels = []
        desk = SimpleNamespace(engine=SimpleNamespace(rapprochement=lambda run: appels.append(run["state"]) or self.RESOLUE))
        self.assertIsNone(S.rapprochement(desk, self.mission("delivered")))
        self.assertIsNone(S.rapprochement(desk, self.mission("running")))
        self.assertEqual(S.rapprochement(desk, self.mission("suspended")), self.RESOLUE)
        self.assertEqual(appels, ["suspended"])

        def casse(run):
            raise RuntimeError("git : illisible")

        self.assertIsNone(S.rapprochement(SimpleNamespace(engine=SimpleNamespace(rapprochement=casse)), self.mission("attention")))


if __name__ == "__main__":
    unittest.main()


def test_ux_master_spec_progress_and_d66_summary(tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from agents import voeu_gratuit
    from framing import _arbitrate_framing_payload
    from ai_coordinator_gui.services.coordination import project_verified_progress
    from ai_coordinator_gui.services.project_store import ProjectStore
    from ai_coordinator_gui.viewmodels import CoordinatorViewModel
    from ai_coordinator_gui.views.missions_view import concise_mission_summary
    from ai_coordinator_gui.views.scoping_view import ScopingView

    runs = [
        {"state": "delivered", "message": "Livrée et vérifiée."},
        {"state": "delivered", "message": "Livrée avec réserve : tests non lancés."},
        {"state": "running", "message": "En cours"},
        {"state": "suspended", "message": "En attente de votre accord"},
    ]
    prog = project_verified_progress(runs)
    assert "verified_pct" not in prog
    assert prog["label"] == "1 prouvée(s) sur 4 répertoriée(s) · 1 avec réserve · 1 en cours · 1 en attente"

    summary = concise_mission_summary({
        "title": "**Finaliser M6**",
        "state": "attention",
        "message": "Votre décision est attendue.\nÉchec : Ruff signale 2 imports inutiles.\nTrace interne...",
    })
    assert summary["title"] == "Finaliser M6"
    assert len(summary["anomalies"]) == 1
    assert summary["has_technical_details"] is True

    assert voeu_gratuit("Intègre une équipe d'agents locaux Ollama.") == ""

    payload = {
        "objective": "Intègre une équipe d'agents locaux Ollama.",
        "questions": [
            "Validation Windows à constater sur GitHub Actions",
            "Quel modèle local utiliser par défaut pour la relecture ?",
        ],
        "exclusions": [],
    }
    res = _arbitrate_framing_payload("Intègre une équipe d'agents locaux Ollama", payload)
    assert res["questions"] == ["Quel modèle local utiliser par défaut pour la relecture ?"]
    assert len(res["exclusions"]) == 1

    view = ScopingView(CoordinatorViewModel(project_store=ProjectStore(tmp_path / 'projects.json')))
    assert not hasattr(view, "btn_quick_send_ignore")



def test_s3_structured_dossier_keeps_all_evidence_readable():
    from ai_coordinator_gui.views.scoping_view import ScopingView
    raw = ["Contestation | M4 | abc:spec.md | Motif : hors ligne | Fait nouveau : test contraire | "
           "Alternative : stockage local | Coût : à mesurer | Retour arrière : fichier initial",
           "Remarque ordinaire"]
    text = ScopingView._liste(object(), "critique", raw, None)
    assert "Remarque ordinaire" in text
    for part in ("M4", "en vigueur", "abc:spec.md", "hors ligne", "test contraire",
                 "stockage local", "à mesurer", "fichier initial"):
        assert part in text
    assert "Contestation |" not in text


def test_waiting_final_review_exposes_current_success_without_claiming_delivery():
    from ai_coordinator_gui.services.coordination import CoordinationService
    service=CoordinationService.__new__(CoordinationService)
    result={'status':'passed','code':0,'output':'19 passed in 7.97s'}
    run={'state':'suspended','message':'Realisation conservee sur la copie. Le controle final reste a effectuer.',
         'head_sha':'new','base_sha':'old','tests':{'commit':'new','results':[result]},'review':None,
         'waiting':{'level':3,'write':False,'strict_level':True},'auto_resume':True,'resume_at':None}
    now=service._situation(run,[],False)
    assert 'contr\u00f4le' in now['title'].casefold() and 'tests' in now['title'].casefold()
    assert any('19' in line and 'copie' in line for line in now['lines'])
    assert any('int\u00e9gr\u00e9' in line for line in now['lines'])
    assert now['kind']=='attente' and not now['live']
    stale={**run,'tests':{'commit':'old','results':[result]}}
    assert 'tests r\u00e9ussis' not in service._situation(stale,[],False)['title'].casefold()
    partial={**run,'tests':{'commit':'new','results':[{**result,'incomplet':True}]}}
    assert 'tests r\u00e9ussis' not in service._situation(partial,[],False)['title'].casefold()
