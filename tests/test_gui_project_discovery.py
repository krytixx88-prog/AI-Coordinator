"""Découverte de projet en lecture seule et enregistrement par dossier (hors Qt)."""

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

from ai_coordinator_gui.models import (  # noqa: E402
    ConfigValidationResult,
    ProjectLiveSnapshot,
    ProjectRecord,
)
from ai_coordinator_gui.services.project_discovery import (  # noqa: E402
    ProjectDiscoveryError,
    discover_project,
)
from ai_coordinator_gui.services.project_store import (  # noqa: E402
    ProjectStore,
    ProjectStoreError,
)
from ai_coordinator_gui.viewmodels import CoordinatorViewModel  # noqa: E402
from enclosure import remove_tree  # noqa: E402


def _git(repo: Path, *args: str) -> bytes:
    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
        }
    )
    return subprocess.check_output(["git", "-C", str(repo), *args], env=env)


def _depot(base: Path) -> Path:
    repo = base / "mon-projet"
    repo.mkdir()
    _git(repo, "init")
    (repo / "README.md").write_text("# Mon projet\n\nDécouverte de projet.\n", encoding="utf-8")
    (repo / "pyproject.toml").write_text("[project]\nname = 'x'\n", encoding="utf-8")
    (repo / "executor.toml").write_text("branch = 'developpement'\n", encoding="utf-8")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_x.py").write_text("pass\n", encoding="utf-8")
    _git(repo, "add", "--", "README.md", "pyproject.toml", "executor.toml", "tests/test_x.py")
    _git(repo, "commit", "-m", "fixture")
    return repo


def _instantane(dossier: Path) -> tuple[list[str], dict[str, bytes]]:
    chemins = sorted(str(p.relative_to(dossier)) for p in dossier.rglob("*"))
    contenus = {
        rel: (dossier / rel).read_bytes()
        for rel in chemins
        if (dossier / rel).is_file() and ".git" not in Path(rel).parts
    }
    return chemins, contenus


class DiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="ai_coord_disc_")).resolve()
        self.addCleanup(remove_tree, self.tmp)

    def test_git_project_discovery_is_read_only(self) -> None:
        repo = _depot(self.tmp)
        avant = _instantane(repo)
        found = discover_project(repo)
        self.assertEqual(found.name, "mon-projet")
        self.assertEqual(found.description, "Mon projet")
        for etiquette in ("python", "tests", "git", "configuration"):
            self.assertIn(etiquette, found.tags)
        self.assertTrue(found.git_branch)
        self.assertEqual(found.git_commit, _git(repo, "rev-parse", "HEAD").decode().strip())
        self.assertIn(str((repo / "executor.toml").resolve()), found.config_candidates)
        # pyproject.toml est une configuration du projet, jamais de l'exécuteur.
        self.assertIn(str((repo / "pyproject.toml").resolve()), found.project_configs)
        self.assertNotIn(str((repo / "pyproject.toml").resolve()), found.config_candidates)
        self.assertGreater(found.source_count, 0)
        self.assertEqual(avant, _instantane(repo))      # aucun fichier créé ou modifié

    def test_android_kotlin_gradle_is_recognized_without_running_project(self) -> None:
        repo = self.tmp / "android-demo"
        repo.mkdir()
        _git(repo, "init")
        files = {
            "README.md": "# Courses\n",
            "settings.gradle.kts": 'include(":app")\n',
            "build.gradle.kts": 'plugins { id("com.android.application") apply false }\n',
            "app/build.gradle.kts": 'plugins { id("com.android.application") }\n',
            "app/src/main/AndroidManifest.xml": "<manifest />\n",
            "app/src/main/java/demo/Total.kt": "fun total() = 0\n",
            "app/src/test/java/demo/TotalTest.kt": "class TotalTest\n",
        }
        for name, content in files.items():
            path = repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "Android fixture")
        avant = _instantane(repo)
        found = discover_project(repo)
        self.assertTrue({"android", "gradle", "kotlin", "tests"} <= set(found.tags))
        self.assertIn("kotlin", found.languages)
        self.assertIn(str(repo / "build.gradle.kts"), found.project_configs)
        self.assertEqual(found.config_candidates, ())
        self.assertTrue(any("Gradle" in text and "contr" in text for text in found.warnings))
        self.assertEqual(avant, _instantane(repo))
        from workspace import foundations, traces
        from ai_coordinator_gui.services.coordination import CoordinationService
        technologies = CoordinationService.technologies(str(repo))
        self.assertTrue({"android", "gradle", "kotlin"} <= set(technologies))
        result = foundations(repo, traces(repo), technologies=technologies)
        dependencies = next(row for row in result["rows"] if row[0] == "Dépendances")
        self.assertIn("build.gradle.kts", dependencies[2])
        from ai_coordinator_gui.app import build_viewmodel
        vm = build_viewmodel(self.tmp / "profil" / "projects.json")
        rec = vm.add_project(name="Android", root_path=str(repo), kind="software")
        cid = vm.coordination_project_id(rec.project_id)
        mode, report = vm.coordination.lancer_action_directe(cid, str(repo), "tests")
        self.assertEqual((mode, report["status"]), ("outil", "inconnu"))
        self.assertIn("Gradle", report["raison"])
        self.assertIn("non", report["raison"])
        self.assertEqual(vm.coordination.runs.runs(cid), [])
        self.assertEqual(avant, _instantane(repo))

    def test_plain_gradle_does_not_imply_android_or_kotlin_source(self) -> None:
        repo = self.tmp / "gradle-jvm"
        repo.mkdir()
        (repo / "build.gradle.kts").write_text("plugins { java }\n", encoding="utf-8")
        found = discover_project(repo)
        self.assertIn("gradle", found.tags)
        self.assertNotIn("android", found.tags)
        self.assertNotIn("kotlin", found.languages)

    def test_unversioned_android_conventional_layout_is_read_only(self) -> None:
        repo = self.tmp / "android-local"
        manifest = repo / "app/src/main/AndroidManifest.xml"
        manifest.parent.mkdir(parents=True)
        manifest.write_text("<manifest />", encoding="utf-8")
        (repo / "settings.gradle").write_text("include ':app'", encoding="utf-8")
        avant = _instantane(repo)
        found = discover_project(repo)
        self.assertTrue({"android", "gradle"} <= set(found.tags))
        self.assertIsNone(found.git_commit)
        self.assertEqual(avant, _instantane(repo))

    def test_maven_java_is_not_an_android_project(self) -> None:
        repo = self.tmp / "java"
        repo.mkdir()
        _git(repo, "init")
        (repo / "pom.xml").write_text("<project />", encoding="utf-8")
        (repo / "Main.java").write_text("class Main {}", encoding="utf-8")
        _git(repo, "add", ".")
        _git(repo, "commit", "-m", "Java fixture")
        found = discover_project(repo)
        self.assertTrue({"maven", "java"} <= set(found.tags))
        self.assertIn("java", found.languages)
        self.assertNotIn("android", found.tags)
        self.assertEqual(found.config_candidates, ())
        self.assertIn(str(repo / "pom.xml"), found.project_configs)

    def test_pyproject_is_never_proposed_as_executor_config(self) -> None:
        dossier = self.tmp / "ficsit-like"
        dossier.mkdir()
        (dossier / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
        found = discover_project(dossier)
        self.assertEqual(found.config_candidates, ())
        self.assertIn(str((dossier / "pyproject.toml").resolve()), found.project_configs)
        store = ProjectStore(self.tmp / "projects.json")
        vm = CoordinatorViewModel(project_store=store)
        rec = vm.add_project(name=found.name, root_path=found.root_path,
                             tags=found.tags, description=found.description,
                             config_path=(found.config_candidates[0]
                                          if found.config_candidates else ""))
        self.assertEqual(rec.config_path, "")
        snap = ProjectLiveSnapshot(
            project=rec,
            validation=ConfigValidationResult(valid=False, config_path="",
                                              error="Aucune configuration TOML fournie."))
        self.assertEqual(snap.display_status, "discovery_only")

    def test_legacy_project_toml_record_displays_discovery_only(self) -> None:
        projet = ProjectRecord(project_id="p", name="FICSIT AI",
                               root_path=str(self.tmp),
                               config_path=str(self.tmp / "pyproject.toml"))
        validation = ConfigValidationResult(
            valid=False, config_path=projet.config_path,
            error="Configuration du projet, non utilisée par l'exécuteur AI Coordinator.",
            est_config_projet=True)
        snap = ProjectLiveSnapshot(project=projet, validation=validation)
        self.assertEqual(snap.display_status, "discovery_only")
        self.assertFalse(snap.executor_available)
        self.assertTrue(snap.project_usable)
        self.assertEqual(projet.config_path, str(self.tmp / "pyproject.toml"))  # rien effacé

    def test_non_git_folder_is_reported_not_initialized(self) -> None:
        dossier = self.tmp / "simple"
        dossier.mkdir()
        (dossier / "README.md").write_text("Un dossier simple\n", encoding="utf-8")
        found = discover_project(dossier)
        self.assertTrue(any("Git" in a for a in found.warnings))
        self.assertIsNone(found.git_commit)
        self.assertFalse((dossier / ".git").exists())   # jamais de dépôt créé

    def test_missing_or_invalid_folder_refused(self) -> None:
        with self.assertRaises(ProjectDiscoveryError):
            discover_project(self.tmp / "absent")
        fichier = self.tmp / "f.txt"
        fichier.write_text("x", encoding="utf-8")
        with self.assertRaises(ProjectDiscoveryError):
            discover_project(fichier)


class ProjectStoreDiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="ai_coord_store_"))
        self.addCleanup(remove_tree, self.tmp)
        self.store = ProjectStore(self.tmp / "projects.json")

    def test_folder_only_project_without_owner(self) -> None:
        rec = self.store.add_project(name="Projet", root_path=str(self.tmp / "p1"))
        self.assertEqual((rec.owner, rec.config_path), ("", ""))
        loaded, warn = self.store.load()
        self.assertIsNone(warn)
        self.assertEqual(loaded[0].root_path, str(self.tmp / "p1"))
        with self.assertRaises(ProjectStoreError):
            self.store.add_project(name="Doublon", root_path=str(self.tmp / "p1"))
        with self.assertRaises(ProjectStoreError):
            self.store.add_project(name="Sans emplacement")

    def test_existing_config_only_record_still_loads(self) -> None:
        path = self.tmp / "projects.json"
        path.write_text(json.dumps({
            "schema_version": "1.1",
            "projects": [{"project_id": "x", "name": "Ancien",
                          "config_path": str(self.tmp / "exec.toml"),
                          "owner": "Equipe"}]}), encoding="utf-8")
        records, warn = ProjectStore(path).load()
        self.assertIsNone(warn)
        self.assertEqual((records[0].owner, records[0].root_path), ("Equipe", ""))

    def test_update_keeps_legacy_config_and_owner(self) -> None:
        rec = self.store.add_project(name="P", config_path=str(self.tmp / "e.toml"),
                                     owner="Equipe")
        maj = self.store.update_project(rec.project_id, name="P2")
        self.assertEqual((maj.config_path, maj.owner), (str(self.tmp / "e.toml"), "Equipe"))

    def test_project_lifecycle_roundtrip_preserves_history_draft_and_files(self) -> None:
        folder = self.tmp / "project"
        folder.mkdir()
        (folder / "preuve.txt").write_text("preuve initiale", encoding="utf-8")
        rec = self.store.add_project(name="P", root_path=str(folder))
        self.store.set_coordination_id(rec.project_id, "ref")
        self.store.save_intent_draft(rec.project_id, "Idée à reprendre")
        with self.assertRaises(ProjectStoreError):
            self.store.transition_lifecycle(rec.project_id, "archived", "jamais terminé")
        with self.assertRaises(ProjectStoreError):
            self.store.transition_lifecycle(rec.project_id, "completed", "")
        self.store.transition_lifecycle(rec.project_id, "completed", "Résultat livré ; évolution ultérieure", facts=("Preuve déclarée",))
        self.store.transition_lifecycle(rec.project_id, "archived", "Archivage choisi")
        archived = self.store.load()[0][0]
        self.assertTrue(archived.archived)
        self.assertIsNone(self.store.get_last_selected_project_id())
        reopened = self.store.transition_lifecycle(rec.project_id, "active", "Nouvelle fonction")
        self.assertEqual([event.state for event in reopened.lifecycle], ["completed", "archived", "active"])
        self.assertEqual(reopened.lifecycle[0].facts, ("Preuve déclarée",))
        self.assertEqual(reopened.coordination_id, "ref")
        self.assertEqual(self.store.get_intent_draft(rec.project_id), "Idée à reprendre")
        self.assertEqual((folder / "preuve.txt").read_text(encoding="utf-8"), "preuve initiale")
        self.assertEqual(self.store.get_last_selected_project_id(), rec.project_id)
        self.assertEqual(ProjectRecord.from_dict(reopened.to_dict()), reopened)
        self.assertEqual(ProjectRecord.from_dict({"project_id": "old", "name": "Ancien"}).lifecycle_state, "active")

    def test_kind_persists_without_losing_existing_reference(self) -> None:
        rec = self.store.add_project(name="Opération", root_path=str(self.tmp / "preuve"),
                                     kind="operation", description="Diagnostiquer sans modifier")
        self.store.set_coordination_id(rec.project_id, "ref-existante")
        updated = self.store.update_project(rec.project_id, name="Opération renommée", description=rec.description)
        self.assertEqual((updated.kind, updated.coordination_id), ("operation", "ref-existante"))
        updated = self.store.update_project(rec.project_id, name=updated.name, kind="artifact")
        self.assertEqual((updated.kind, updated.coordination_id), ("artifact", "ref-existante"))
        self.assertEqual(self.store.load()[0][0].kind, "artifact")
        changed = self.store.update_project(rec.project_id, name=updated.name, root_path=str(self.tmp / "autre"))
        self.assertEqual((changed.kind, changed.coordination_id), ("artifact", ""))
        self.assertEqual(ProjectRecord.from_dict({"project_id": "old", "name": "Ancien"}).kind, "unspecified")
        self.assertEqual(ProjectRecord.from_dict({"project_id": "old", "name": "Ancien", "kind": "future"}).kind, "unspecified")

    def test_discovery_fields_are_persisted(self) -> None:
        repo = _depot(self.tmp)
        store = ProjectStore(self.tmp / "projects.json")
        vm = CoordinatorViewModel(project_store=store)
        found = vm.discover_project(repo)
        rec = vm.add_project(name=found.name, root_path=found.root_path,
                             tags=found.tags, description=found.description,
                             git_branch=found.git_branch, git_commit=found.git_commit,
                             git_remote=found.git_remote or "")
        relu = ProjectStore(self.tmp / "projects.json").load()[0][0]
        self.assertEqual(
            (relu.name, relu.description, relu.tags, relu.git_branch,
             relu.git_commit, relu.git_remote),
            (found.name, found.description, found.tags, found.git_branch,
             found.git_commit, found.git_remote or ""))
        # Une modification sans redécouverte garde les informations Git.
        maj = store.update_project(rec.project_id, name="Renommé")
        self.assertEqual((maj.git_branch, maj.git_commit), (rec.git_branch, rec.git_commit))

    def test_project_without_toml_stays_usable(self) -> None:
        projet = ProjectRecord(project_id="p", name="Sans TOML",
                               root_path=str(self.tmp))
        vide = ConfigValidationResult(valid=False, config_path="",
                                      error="Aucune configuration TOML fournie.")
        snap = ProjectLiveSnapshot(project=projet, validation=vide)
        self.assertEqual(snap.display_status, "discovery_only")   # pas « config_error »
        self.assertFalse(snap.executor_available)
        self.assertTrue(snap.project_usable)
        invalide = ProjectLiveSnapshot(
            project=ProjectRecord("q", "TOML cassé", config_path="absent.toml"),
            validation=vide)
        self.assertEqual(invalide.display_status, "config_error")

        from ai_coordinator_gui.theme import resolve_status_style

        self.assertEqual(resolve_status_style("discovery_only")[0], "Vérifications non configurées")
        self.assertNotEqual(resolve_status_style("discovery_only")[0],
                            resolve_status_style("config_error")[0])

        store = ProjectStore(self.tmp / "projects.json")
        rec = store.add_project(name="Dossier", root_path=str(self.tmp))
        vm = CoordinatorViewModel(project_store=store)
        self.assertEqual(vm.list_reports_for_project(rec.project_id), ())
        action = vm.run_executor_action(rec.project_id, action="dry_run")
        self.assertFalse(action.ok)
        self.assertEqual(action.status, "config_error")
        self.assertIn("Aucune configuration TOML", action.message)

    def test_viewmodel_discovers_before_registering(self) -> None:
        repo = _depot(self.tmp)
        vm = CoordinatorViewModel(project_store=self.store)
        found = vm.discover_project(repo)
        self.assertTrue(found.discovered)
        self.assertEqual(self.store.load()[0], [])       # rien tant que non validé
        rec = vm.add_project(name=found.name, root_path=found.root_path,
                             tags=found.tags, description=found.description)
        self.assertEqual(vm.get_active_project().project_id, rec.project_id)
        self.assertEqual(self.store.load()[0][0].root_path, found.root_path)


if __name__ == "__main__":
    unittest.main()
