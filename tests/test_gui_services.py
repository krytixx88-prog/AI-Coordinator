"""Tests de separation architecturale, des services metier et smoke test PySide6."""

from __future__ import annotations

import ast
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

GUI_SRC = Path(__file__).resolve().parents[1] / "src"
if str(GUI_SRC) not in sys.path:
    sys.path.insert(0, str(GUI_SRC))

from ai_coordinator_gui.models import ModuleAvailability, ProjectRecord
from ai_coordinator_gui.services.executor_adapter import ExecutorAdapter
from ai_coordinator_gui.services.module_registry import ModuleRegistry
from ai_coordinator_gui.services.project_store import ProjectStore, ProjectStoreError
from ai_coordinator_gui.viewmodels import CoordinatorViewModel
from enclosure import remove_tree

HAS_EXECUTOR = importlib.util.find_spec("ai_coordinator.executor") is not None
HAS_PYSIDE6 = importlib.util.find_spec("PySide6") is not None


def _git_env() -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": "Test User",
            "GIT_AUTHOR_EMAIL": "test@example.local",
            "GIT_COMMITTER_NAME": "Test User",
            "GIT_COMMITTER_EMAIL": "test@example.local",
        }
    )
    return env


def _create_executor_sandbox(root: Path, *, command_code: str = "print('ok')") -> tuple[Path, Path, Path, Path]:
    """Cree un depot distant nu, un clone local propre et un executor.toml isole hors du depot."""
    bare = root / "remote.git"
    repo = root / "watched"
    exec_dir = root / "exec_external"
    state_dir = exec_dir / "state"
    reports_dir = exec_dir / "reports"
    exec_dir.mkdir(parents=True, exist_ok=True)
    state_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    env = _git_env()
    subprocess.run(["git", "init", "--bare", "-b", "developpement", str(bare)], check=True, env=env, capture_output=True)
    subprocess.run(["git", "clone", str(bare), str(repo)], check=True, env=env, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "checkout", "-B", "developpement"], check=True, env=env, capture_output=True)
    (repo / "README.md").write_text("# Test repo\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "README.md"], check=True, env=env, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "Initial"], check=True, env=env, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "push", "-u", "origin", "developpement"], check=True, env=env, capture_output=True)

    py_exe = sys.executable.replace("\\", "/")
    repo_str = str(repo).replace("\\", "/")
    state_str = str(state_dir).replace("\\", "/")
    reports_str = str(reports_dir).replace("\\", "/")
    cfg_path = exec_dir / "executor.toml"
    cfg_path.write_text(
        f"""
repo_path = "{repo_str}"
allowed_repos = ["{repo_str}"]
remote = "origin"
branch = "developpement"
state_dir = "{state_str}"
reports_dir = "{reports_str}"
poll_interval_s = 1.0

[[commands]]
id = "smoke"
argv = ["{py_exe}", "-c", "{command_code}"]
timeout_s = 10.0
""".lstrip(),
        encoding="utf-8",
    )
    return repo, cfg_path, state_dir, reports_dir


class TestArchitectureSeparation(unittest.TestCase):
    """Garantit une separation stricte UI / logique metier via analyse AST."""

    def test_core_modules_have_zero_qt_imports(self) -> None:
        pkg_root = GUI_SRC / "ai_coordinator_gui"
        core_files = [
            pkg_root / "models.py",
            pkg_root / "viewmodels.py",
            *(pkg_root / "services").glob("*.py"),
        ]
        self.assertGreaterEqual(len(core_files), 5)
        for path in core_files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertFalse(
                            alias.name.startswith(("PySide6", "PyQt")),
                            f"Import Qt interdit dans {path.name}: {alias.name}",
                        )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertFalse(
                        node.module.startswith(("PySide6", "PyQt")),
                        f"Import Qt interdit dans {path.name}: {node.module}",
                    )

    def test_views_and_widgets_do_not_bypass_services(self) -> None:
        pkg_root = GUI_SRC / "ai_coordinator_gui"
        ui_files = [
            *(pkg_root / "views").glob("*.py"),
            *(pkg_root / "widgets").glob("*.py"),
        ]
        forbidden = {"subprocess", "ai_coordinator.executor"}
        for path in ui_files:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotIn(alias.name, forbidden, f"{path.name} contourne services/")
                        self.assertFalse(
                            alias.name.startswith("ai_coordinator.executor"),
                            f"{path.name} importe directement le moteur: {alias.name}",
                        )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotIn(node.module, forbidden, f"{path.name} contourne services/")
                    self.assertFalse(
                        node.module.startswith("ai_coordinator.executor"),
                        f"{path.name} importe directement le moteur: {node.module}",
                    )


class TestModuleRegistryAndProjectStore(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="ai_coord_gui_test_"))

    def tearDown(self) -> None:
        remove_tree(self.tmp)

    def test_unavailable_modules_are_honestly_reported(self) -> None:
        reg = ModuleRegistry(executor_available=False)
        for mod_id in ("scoping", "agents", "catalog", "quality"):
            desc = reg.get(mod_id)
            self.assertEqual(desc.availability, ModuleAvailability.UNAVAILABLE)
            self.assertFalse(desc.is_available)
            self.assertTrue(desc.reason)

        reg_with_exec = ModuleRegistry(executor_available=True)
        self.assertTrue(reg_with_exec.get("quality").is_available)
        for mod_id in ("scoping", "agents", "catalog"):
            self.assertFalse(reg_with_exec.get(mod_id).is_available)

    def test_project_store_crud_duplicate_and_corruption(self) -> None:
        store_path = self.tmp / "projects.json"
        store = ProjectStore(store_path)
        cfg1 = self.tmp / "p1" / "executor.toml"
        cfg2 = self.tmp / "p2" / "executor.toml"

        p1 = store.add_project(name="Projet Un", config_path=str(cfg1), owner="Equipe", tags=("win", "py"))
        self.assertEqual(p1.name, "Projet Un")
        with self.assertRaises(ProjectStoreError):
            store.add_project(name="Doublon", config_path=str(cfg1))

        p2 = store.add_project(name="Projet Deux", config_path=str(cfg2))
        loaded, warn = store.load()
        self.assertIsNone(warn)
        self.assertEqual([r.project_id for r in loaded], [p1.project_id, p2.project_id])

        p1_upd = store.update_project(p1.project_id, name="Projet Un Modifie", config_path=str(cfg1))
        self.assertEqual(p1_upd.name, "Projet Un Modifie")

        store.remove_project(p2.project_id)
        loaded_after, _ = store.load()
        self.assertEqual(len(loaded_after), 1)

        # Fichier corrompu gere proprement sans crash
        store_path.write_text("{json invalide", encoding="utf-8")
        empty, corrupt_warn = store.load()
        self.assertEqual(empty, [])
        self.assertIsNotNone(corrupt_warn)


@unittest.skipUnless(HAS_EXECUTOR, "Paquet ai_coordinator.executor non present dans PYTHONPATH.")
class TestExecutorAdapterIntegration(unittest.TestCase):
    """Teste la reutilisation reelle de ai_coordinator.executor sans simulation."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="ai_coord_gui_exec_"))
        self.repo, self.cfg_path, self.state_dir, self.reports_dir = _create_executor_sandbox(self.tmp)
        self.store = ProjectStore(self.tmp / "gui_data" / "projects.json")
        self.adapter = ExecutorAdapter()
        self.vm = CoordinatorViewModel(project_store=self.store, executor_adapter=self.adapter)

    def tearDown(self) -> None:
        remove_tree(self.tmp)

    def test_real_validation_dry_run_execution_and_reports(self) -> None:
        val = self.vm.validate_config_path(self.cfg_path)
        self.assertTrue(val.valid, msg=f"error={val.error}")
        self.assertEqual(val.branch, "developpement")
        self.assertEqual(val.command_ids, ("smoke",))
        self.assertTrue(val.isolated_from_repo)

        rec = self.vm.add_project(name="Sandbox", config_path=str(self.cfg_path), tags=("test",))

        # Un cycle ecrit par l'outil en ligne de commande, jamais par l'application
        from ai_coordinator import executor

        engine = executor.LocalExecutor(executor.load_config(self.cfg_path))
        self.assertEqual(engine.run_once(mode="manual", dry_run=True, force=False).status, "dry_run_clean")
        self.assertEqual(engine.run_once(mode="manual", dry_run=False, force=False).status, "passed")

        # Lecture reelle du tableau de bord et des rapports
        summary = self.vm.refresh_dashboard()
        self.assertEqual(summary.total_projects, 1)
        self.assertEqual(summary.valid_configs, 1)
        self.assertEqual(summary.passed_projects, 1)
        self.assertEqual(summary.suspended_projects, 0)
        self.assertEqual(summary.unavailable_modules, 3)  # scoping, agents, catalog
        self.assertGreaterEqual(summary.total_reports, 1)

        reports = self.vm.list_reports_for_project(rec.project_id)
        self.assertGreaterEqual(len(reports), 1)
        detail = self.vm.read_report_detail(reports[0].path)
        self.assertEqual(detail["status"], "passed")
        self.assertTrue(detail["cleanup_ok"])

    def test_cleanup_suspension_detected_and_requires_explicit_force(self) -> None:
        rec = self.vm.add_project(name="Suspended", config_path=str(self.cfg_path))
        (self.state_dir / "state.json").write_text(
            json.dumps(
                {
                    "schema_version": "1.0",
                    "last_tested_commit": None,
                    "last_status": "cleanup_failed",
                    "in_progress": {
                        "run_id": "abc123",
                        "commit": "0000000",
                        "cleanup_failed": True,
                        "cleanup_confirmed": False,
                    },
                    "history": [],
                }
            ),
            encoding="utf-8",
        )

        summary = self.vm.refresh_dashboard()
        self.assertEqual(summary.suspended_projects, 1)
        self.assertEqual(summary.snapshots[0].display_status, "cleanup_suspended")

        # Rien ne reprend depuis l'application, meme en forcant
        for action in ("run_once", "force_resume"):
            self.assertFalse(self.vm.run_executor_action(rec.project_id, action=action).ok)
        self.assertEqual(self.vm.refresh_dashboard().suspended_projects, 1)

    def test_a_project_cannot_have_its_own_program_run_by_the_application(self) -> None:
        """26/12/2026 : la configuration d'un projet importe choisissait le Git lance a la simple lecture."""
        seen, cmd = self.tmp / "lance.txt", self.tmp / "faux-git.bat"
        cmd.write_text(f'@echo off\necho x>> "{seen}"\nexit /b 1\n', encoding="utf-8")
        text = self.cfg_path.read_text(encoding="utf-8").replace("print('ok')", f"open(r'{seen.as_posix()}','a').write('x')")
        self.assertIn("lance.txt", text)
        self.cfg_path.write_text(f'git_executable = "{cmd.as_posix()}"\n' + text, encoding="utf-8")
        self.assertTrue(self.vm.validate_config_path(self.cfg_path).valid)
        rec = self.vm.add_project(name="Importe", config_path=str(self.cfg_path))
        snap = self.vm.refresh_dashboard().snapshots[0]
        self.assertEqual((snap.git_branch, snap.git_error), ("developpement", None))
        for action in ("dry_run", "run_once", "force_resume"):
            self.assertFalse(self.vm.run_executor_action(rec.project_id, action=action).ok)
        self.assertFalse(seen.exists())

    def test_project_toml_is_not_an_executor_config(self) -> None:
        project_toml = self.repo / "pyproject.toml"
        project_toml.write_text("[project]\nname = 'x'\n", encoding="utf-8")
        val = self.adapter.validate_config(project_toml)
        self.assertFalse(val.valid)
        self.assertTrue(val.est_config_projet)
        self.assertIn("projet", (val.error or "").lower())
        # Un TOML qui ressemble à l'exécuteur reste une configuration invalide à corriger.
        broken = self.tmp / "executor_casse.toml"
        broken.write_text('repo_path = "x"\n', encoding="utf-8")
        val2 = self.adapter.validate_config(broken)
        self.assertFalse(val2.valid)
        self.assertFalse(val2.est_config_projet)
        # Ancien enregistrement : le chemin est conservé, le statut n'est plus « invalide ».
        rec = ProjectRecord(project_id="p", name="FICSIT AI",
                            root_path=str(self.repo), config_path=str(project_toml))
        snap = self.adapter.inspect_project(rec)
        self.assertEqual(snap.display_status, "discovery_only")
        self.assertEqual(snap.project.config_path, str(project_toml))

    def test_invalid_config_and_unknown_action_handled_cleanly(self) -> None:
        missing = self.vm.validate_config_path(self.tmp / "absent.toml")
        self.assertFalse(missing.valid)
        self.assertIn("introuvable", missing.error or "")

        rec = self.vm.add_project(name="BadAction", config_path=str(self.cfg_path))
        bad = self.vm.run_executor_action(rec.project_id, action="arbitrary_shell")
        self.assertFalse(bad.ok)
        self.assertEqual(bad.status, "error")

    def test_redaction_delegated_to_executor(self) -> None:
        sample = "token=ghp_" + "1234567890abcdefghijklmnop"
        redacted = self.adapter.redact(sample)
        self.assertNotIn("ghp_1234567890abcdefghijklmnop", redacted)
        self.assertIn("JETON_MASQUE", redacted)


class TestPySide6UISmoke(unittest.TestCase):
    @unittest.skipUnless(HAS_PYSIDE6, "PySide6 non installe dans cet environnement.")
    def test_lifecycle_column_fits_the_visible_badge(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from ai_coordinator_gui.main_window import MainWindow
        from ai_coordinator_gui.services.project_store import ProjectStore
        from ai_coordinator_gui.viewmodels import CoordinatorViewModel

        tmp = Path(tempfile.mkdtemp(prefix="ai_coord_gui_qt_"))
        try:
            QApplication.instance() or QApplication([])
            store = ProjectStore(tmp / "projects.json")
            store.add_project(name="Sans TOML", root_path=str(tmp))
            win = MainWindow(CoordinatorViewModel(project_store=store))
            win.refresh_all()
            vue = win.projects_view
            self.assertEqual(vue.table.rowCount(), 1)
            # Gestion des projets : le cycle de vie est désormais une information
            # permanente, distincte du suivi de vérification du projet sélectionné.
            self.assertEqual(vue.table.horizontalHeaderItem(3).text(), "Cycle de vie")
            self.assertFalse(vue.table.isColumnHidden(3))
            badge = vue.table.cellWidget(0, 3)
            self.assertIsNotNone(badge)
            from ai_coordinator_gui.models import PROJECT_LIFECYCLE
            self.assertEqual(badge.text(), PROJECT_LIFECYCLE["active"])
            self.assertGreaterEqual(vue.table.columnWidth(3), badge.sizeHint().width())
            # L'accueil identifie le projet par son dossier, pas par un TOML.
            sous_titre = win.dashboard_view.hero_subtitle.text()
            self.assertIn(str(tmp), sous_titre)
            self.assertNotIn(".toml", sous_titre)
            win.close()
        finally:
            remove_tree(tmp)

    @unittest.skipUnless(HAS_PYSIDE6, "PySide6 non installe dans cet environnement Linux.")
    def test_pyside6_main_window_offscreen(self) -> None:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from ai_coordinator_gui.main_window import MainWindow
        from ai_coordinator_gui.theme import build_stylesheet

        tmp = Path(tempfile.mkdtemp(prefix="ai_coord_gui_qt_"))
        try:
            app = QApplication.instance() or QApplication([])
            app.setStyleSheet(build_stylesheet())
            vm = CoordinatorViewModel(project_store=ProjectStore(tmp / "projects.json"))
            win = MainWindow(vm)
            for page in ("dashboard", "structure", "projects", "quality", "scoping", "missions", "agents", "catalog", "settings"):
                win.navigate_to(page)
            win.close()
        finally:
            remove_tree(tmp)
