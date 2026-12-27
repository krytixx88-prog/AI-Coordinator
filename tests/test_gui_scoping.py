"""Parcours Cadrage de l'interface, testé sur les moteurs réels sans Qt."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

GUI_SRC = Path(__file__).resolve().parents[1] / "src"
RACINE = Path(__file__).resolve().parents[1]
for _chemin in (GUI_SRC, RACINE):
    if str(_chemin) not in sys.path:
        sys.path.insert(0, str(_chemin))

from coordinator import Store  # noqa: E402
from enclosure import remove_tree  # noqa: E402
from ai_coordinator_gui.services.project_store import ProjectStore  # noqa: E402
from ai_coordinator_gui.viewmodels import CoordinatorViewModel  # noqa: E402


def _git(repo: Path, *args: str) -> bytes:
    env = os.environ.copy()
    env.update({
        "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
    })
    return subprocess.check_output(["git", "-C", str(repo), *args], env=env)


def _depot(base: Path) -> Path:
    repo = base / "projet"
    repo.mkdir()
    _git(repo, "init")
    for chemin in ("AGENTS.md", "docs/CAHIER_DES_CHARGES.md", "docs/ROADMAP.md",
                   "docs/ARCHITECTURE.md", "TASKS.md"):
        cible = repo / chemin
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text(f"# {chemin}\ncontention du projet\n", encoding="utf-8")
    _git(repo, "add", "--", ".")
    _git(repo, "commit", "-m", "fixture")
    return repo


def _payload(**overrides) -> str:
    data = {champ: [] for champ in Store.FRAMING_FIELDS}
    data.update(objective="Clarifier la demande",
                acceptance=["Le résultat est observable"],
                lots=["Lot A", "Lot B"])
    data.update(overrides)
    return json.dumps(data, ensure_ascii=False)


class Fournisseur:
    def __init__(self, reponse=None, erreur=None):
        self.reponse, self.erreur, self.appels = reponse, erreur, 0

    def __call__(self, rules, data):
        self.appels += 1
        if self.erreur:
            raise self.erreur
        return self.reponse if self.reponse is not None else _payload()


class ScopingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="ai_coord_scoping_"))
        self.addCleanup(remove_tree, self.tmp)
        self.repo = _depot(self.tmp)
        self.gui_store = ProjectStore(self.tmp / "projects.json")
        self.cadrage_store = Store(self.tmp / "coordinator.db")
        self.vm = CoordinatorViewModel(project_store=self.gui_store,
                                       coordinator_store=self.cadrage_store)
        self.projet = self.vm.add_project(
            name="Projet test", root_path=str(self.repo),
            git_remote="https://github.com/owner/projet",
            git_branch="developpement")

    def _generer(self, fournisseur, **kw):
        sources, manquantes = self.vm.sources_cadrage(self.projet.project_id)
        return self.vm.generer_cadrage(self.projet.project_id, "Idée claire",
                                      sources, manquantes, provider=fournisseur, **kw)

    def test_sources_reelles_et_brouillon(self) -> None:
        self.vm.save_intent_draft(self.projet.project_id, "Mon intention")
        self.assertEqual(
            self.gui_store.get_intent_draft(self.projet.project_id), "Mon intention")
        sources, manquantes = self.vm.sources_cadrage(self.projet.project_id)
        self.assertEqual(manquantes, [])
        self.assertEqual(len(sources), 5)
        self.assertTrue(all(len(ref.split(":")[0]) == 40 for ref in sources))

    def test_generation_persiste_sans_mission(self) -> None:
        fournisseur = Fournisseur()
        identifiant = self._generer(fournisseur)
        self.assertEqual(fournisseur.appels, 1)
        rec = self.vm.get_active_project()
        self.assertTrue(rec.coordination_id)
        self.assertEqual(len(self.cadrage_store.framings(rec.coordination_id)), 1)
        self.assertEqual(self.cadrage_store.missions(rec.coordination_id), [])
        # Le même projet n'est pas recréé dans le Store.
        self.assertEqual(self.vm.coordination_project_id(self.projet.project_id),
                         rec.coordination_id)
        with self.cadrage_store.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) FROM projects").fetchone()[0], 1)
        self.assertTrue(self.vm.module_registry.get("scoping").is_available)

    def test_approbation_puis_missions_explicites(self) -> None:
        identifiant = self._generer(Fournisseur())
        cid = self.vm.get_active_project().coordination_id
        self.vm.decider_cadrage(identifiant, "approved", raison="Périmètre clair")
        self.assertEqual(self.cadrage_store.missions(cid), [])
        missions = self.vm.creer_missions_cadrage(identifiant)
        self.assertEqual(len(missions), 2)
        self.assertEqual(self.vm.creer_missions_cadrage(identifiant), missions)
        self.assertEqual(len(self.cadrage_store.missions(cid)), 2)

    def test_approbation_refusee_avec_questions(self) -> None:
        identifiant = self._generer(Fournisseur(_payload(questions=["Quel périmètre ?"])))
        with self.assertRaises(ValueError):
            self.vm.decider_cadrage(identifiant, "approved", raison="Trop tôt")
        self.vm.decider_cadrage(identifiant, "rejected", raison="Demande floue")
        with self.assertRaises(ValueError):
            self.vm.creer_missions_cadrage(identifiant)

    def test_correction_puis_revision_unique(self) -> None:
        parent = self._generer(Fournisseur())
        self.vm.decider_cadrage(parent, "correction", raison="Objectif à préciser")
        enfant = self._generer(Fournisseur(), parent_id=parent)
        self.assertNotEqual(parent, enfant)
        rows = self.vm.cadrages(self.projet.project_id)
        self.assertEqual(rows[-1]["parent_id"], parent)
        with self.assertRaises(ValueError):
            self._generer(Fournisseur(), parent_id=parent)

    def test_erreur_du_fournisseur_ne_persiste_rien(self) -> None:
        with self.assertRaises(TimeoutError):
            self._generer(Fournisseur(erreur=TimeoutError("muet")))
        cid = self.vm.get_active_project().coordination_id
        self.assertEqual(len(self.cadrage_store.framings(cid)), 0)

    def test_fournisseur_absent_est_signale(self) -> None:
        key = "AI_COORDINATOR_MODEL"
        if key in os.environ:
            self.addCleanup(os.environ.__setitem__, key, os.environ[key])
        else:
            self.addCleanup(os.environ.pop, key, None)
        os.environ[key] = ""
        with self.assertRaises(ValueError):
            self.vm.fournisseur_cadrage()

    def test_projet_inconnu_et_registre_absent(self) -> None:
        with self.assertRaises(ValueError):
            self.vm.sources_cadrage("inconnu")
        vm_sans = CoordinatorViewModel(project_store=self.gui_store)
        with self.assertRaises(RuntimeError):
            vm_sans.generer_cadrage(self.projet.project_id, "Idée", {}, [],
                                   provider=Fournisseur())
        self.assertEqual(vm_sans.cadrages(self.projet.project_id), [])


if __name__ == "__main__":
    unittest.main()
