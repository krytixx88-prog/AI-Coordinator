"""Tests de non-régression et de conformité V0.3 (design graphite, honnêteté métier, UI)."""

from __future__ import annotations

import ast
import importlib.util
from pathlib import Path
import tempfile
import unittest

from ai_coordinator_gui.models import (
    ConfigValidationResult,
    ProjectLiveSnapshot,
    ProjectRecord,
)
from ai_coordinator_gui.services.home_insights import build_project_home_summary
from ai_coordinator_gui.services.project_store import ProjectStore
from ai_coordinator_gui.theme import PALETTE, build_stylesheet

SRC_ROOT = Path(__file__).resolve().parents[1] / "src" / "ai_coordinator_gui"


def _make_record(pid: str = "p1", name: str = "FICSIT AI") -> ProjectRecord:
    return ProjectRecord(
        project_id=pid,
        name=name,
        config_path="C:/configs/ficsit.json",
        description="Projet suivi localement.",
        owner="Équipe Plateforme",
        tags=("windows", "local"),
        created_at="2026-01-01T00:00:00+00:00",
        updated_at="2026-01-01T00:00:00+00:00",
    )


class TestGuiV03Contracts(unittest.TestCase):
    def test_last_selected_project_and_intent_draft_persist(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store_path = Path(tmp) / "projects.json"
            store = ProjectStore(store_path)
            p1 = store.add_project(name="Alpha", config_path="C:/a.json")
            p2 = store.add_project(name="Bêta", config_path="C:/b.json")
            store.set_last_selected_project_id(p1.project_id)
            store.save_intent_draft(p1.project_id, "Préparer l'audit de nettoyage.")
            store.save_intent_draft(p2.project_id, "Vérifier la branche main.")

            reloaded = ProjectStore(store_path)
            self.assertEqual(reloaded.get_last_selected_project_id(), p1.project_id)
            self.assertEqual(
                reloaded.get_intent_draft(p1.project_id),
                "Préparer l'audit de nettoyage.",
            )
            self.assertEqual(
                reloaded.get_intent_draft(p2.project_id),
                "Vérifier la branche main.",
            )

    def test_home_summary_empty_state_is_strictly_honest(self) -> None:
        home = build_project_home_summary(
            None,
            executor_available=False,
            scoping_available=False,
            agents_available=False,
            saved_intent_draft="",
            all_projects_count=0,
        )
        self.assertIsNone(home.snapshot)
        self.assertFalse(home.technical_readiness.analyzed)
        self.assertIsNone(home.technical_readiness.percent)
        self.assertFalse(home.business_progress.available)
        self.assertIsNone(home.business_progress.percent)
        self.assertEqual(home.business_progress.label, "Non raccordé")
        self.assertFalse(home.blockers_analyzed)
        self.assertEqual(
            home.blockers_empty_message,
            "Analyse requise avant de vérifier les blocages.",
        )
        self.assertNotIn("Aucun blocage détecté", home.blockers_empty_message)
        self.assertEqual(home.agents_headline, "Non raccordé")

    def test_project_without_executor_separates_applicable_checks(self) -> None:
        rec = ProjectRecord(project_id="p", name="Découvert",
                            root_path="C:/projets/ficsit",
                            git_branch="developpement", git_commit="a" * 40)
        vide = ConfigValidationResult(valid=False, config_path="",
                                      error="Aucune configuration TOML fournie.")
        snap = ProjectLiveSnapshot(project=rec, validation=vide)
        home = build_project_home_summary(
            snap,
            executor_available=True,
            scoping_available=False,
            agents_available=False,
            saved_intent_draft="",
            all_projects_count=1,
        )
        tr = home.technical_readiness
        self.assertFalse(tr.executor_configured)
        # Seules les vérifications du projet comptent dans le pourcentage.
        self.assertEqual([libelle for libelle, _ in tr.steps],
                         ["Dossier du projet renseigné", "Dépôt Git lu"])
        self.assertEqual(tr.percent, 100)
        self.assertEqual(len(tr.executor_steps), 3)
        self.assertEqual(home.snapshot.display_status, "discovery_only")
        # L'accueil montre le dossier, pas le chemin d'un TOML.
        self.assertEqual(home.technical_details["Dossier du projet"], "C:/projets/ficsit")
        self.assertNotIn("Fichier de configuration", home.technical_details)
        self.assertIn("Non configurés (facultatifs", home.technical_details["Contrôles programmés"])
        self.assertNotIn("—", "".join(home.technical_details.values()))

    def test_home_summary_analyzed_clean_and_suspended(self) -> None:
        rec = _make_record()
        valid_cfg = ConfigValidationResult(
            valid=True,
            config_path=rec.config_path,
            repo_path="C:/repos/ficsit",
            branch="main",
            command_ids=("pytest",),
            commands_fingerprint="abc123",
            isolated_from_repo=True,
        )
        clean_snap = ProjectLiveSnapshot(
            project=rec,
            validation=valid_cfg,
            git_branch="main",
            git_commit="1234567890abcdef",
            last_status="passed",
            last_tested_commit="1234567890abcdef",
            report_count=3,
        )
        clean_home = build_project_home_summary(
            clean_snap,
            executor_available=True,
            scoping_available=False,
            agents_available=False,
            saved_intent_draft="",
            all_projects_count=1,
        )
        self.assertTrue(clean_home.technical_readiness.analyzed)
        self.assertEqual(clean_home.technical_readiness.percent, 100)
        self.assertFalse(clean_home.business_progress.available)
        self.assertIsNone(clean_home.business_progress.percent)
        self.assertTrue(clean_home.blockers_analyzed)
        self.assertEqual(clean_home.blockers, ())
        self.assertEqual(
            clean_home.blockers_empty_message,
            "Aucun blocage détecté sur ce projet.",
        )
        self.assertLessEqual(len(clean_home.suggestions), 3)
        for sug in clean_home.suggestions:
            self.assertNotIn("contextuats", sug.title.lower())

        suspended_snap = ProjectLiveSnapshot(
            project=rec,
            validation=valid_cfg,
            git_branch="main",
            git_commit="1234567890abcdef",
            last_status="cleanup_suspended",
            cleanup_failed=True,
            suspended=True,
            report_count=4,
        )
        susp_home = build_project_home_summary(
            suspended_snap,
            executor_available=True,
            scoping_available=False,
            agents_available=False,
            saved_intent_draft="",
            all_projects_count=1,
        )
        self.assertTrue(susp_home.blockers_analyzed)
        self.assertTrue(any(b.requires_explicit_confirmation for b in susp_home.blockers))
        self.assertTrue(
            any(s.suggestion_id == "review_suspension" and not s.action_id for s in susp_home.suggestions)
        )
        self.assertLess(susp_home.technical_readiness.percent or 0, 100)

    def test_theme_follows_the_validated_palette(self) -> None:
        # Nouvelle direction ardoise demandée : les surfaces évoluent,
        # les teintes d'état métier validées ci-dessous restent identiques.
        self.assertEqual(PALETTE["bg_canvas"], "#101722")
        self.assertEqual(PALETTE["bg_surface"], "#1C293B")
        self.assertEqual(PALETTE["accent"], "#9ACBFF")
        # Palette sémantique commune (PILOTAGE_INTELLIGENT, section 3)
        self.assertEqual(PALETTE["status_ok"], "#78C6A0")
        self.assertEqual(PALETTE["status_alert"], "#E47878")
        self.assertEqual(PALETTE["status_wait"], "#D9AC63")
        # D66 : cinq teintes d'état seulement ; l'orange et le gris-violet quittent la palette.
        self.assertNotIn("status_fix", PALETTE)
        self.assertNotIn("status_hold", PALETTE)
        from ai_coordinator_gui.theme import SENS
        from ai_coordinator_gui.theme import etat_etape
        from ai_coordinator_gui.views.missions_view import LEVELS, STEP_STATES
        from ai_coordinator_gui.views.structure_view import TONES
        teintes = {t for t, *_ in SENS.values()}
        etats = teintes | {t for _, t in TONES.values()} | {t for _, t in LEVELS.values()}
        self.assertEqual(teintes, {"text_secondary", "accent", "status_ok", "status_wait", "status_alert"})
        self.assertNotIn("status_fix", etats)
        self.assertNotIn("status_hold", etats)
        # Une seule règle : les étapes et les points de fiabilité tirent icône et teinte du même sens.
        self.assertEqual((STEP_STATES["completed"], STEP_STATES["running"]), (etat_etape("reussi", "Terminé"), etat_etape("actif", "En cours")))
        self.assertEqual({k: t for k, (_, t) in LEVELS.items()},
                         {"critique": SENS["bloque"][0], "a_voir": SENS["vigilance"][0], "confirme": SENS["reussi"][0]})

        qss = build_stylesheet()
        self.assertIn("Segoe UI", qss)
        self.assertIn("QFrame#IntentCard", qss)
        self.assertIn("QTabBar::tab:selected", qss)
        self.assertEqual(qss.count("{"), qss.count("}"))
        # Un état se dessine d'une seule façon, réglée ici pour tous les écrans
        for famille in ("success", "warning", "danger", "running", "neutral"):
            bloc = qss.split(f'QFrame[etat="{famille}"]', 1)[1].split("}", 1)[0]
            for part in ("_bg", "_bd", "_fg"):
                self.assertIn(PALETTE[famille + part], bloc)
        # Texture restaurée : la surface centrale ne reçoit aucune couleur pleine
        # qui recouvrirait le fond peint par GraphiteCanvas.
        canvas_block = qss.split("QWidget#Canvas", 1)[1][:200]
        self.assertNotIn(PALETTE["bg_canvas"], canvas_block)
        self.assertIn("transparent", canvas_block)


    def test_every_text_colour_is_readable_and_no_view_brings_its_own(self) -> None:
        import re
        from pathlib import Path

        from ai_coordinator_gui.theme import contrast
        for front in ("text_primary", "text_secondary", "text_muted", "accent", "status_ok", "status_alert", "status_wait"):
            for back in ("bg_canvas", "bg_surface", "bg_elevated", "bg_input"):
                self.assertGreaterEqual(contrast(PALETTE[front], PALETTE[back]), 4.5, (front, back))
        for front, back in (("nav_active", "bg_selection"), ("text_primary", "bg_selection"), ("on_primary", "primary")):
            self.assertGreaterEqual(contrast(PALETTE[front], PALETTE[back]), 4.5, (front, back))
        for path in (Path(__file__).resolve().parents[1] / "src/ai_coordinator_gui/views").glob("*.py"):
            self.assertEqual(re.findall(r"#[0-9A-Fa-f]{6}\\b", path.read_text(encoding="utf-8")), [], path.name)

    def test_v03_architecture_and_separation_of_concerns(self) -> None:
        # Aucun import Qt dans models / viewmodels / services
        core_paths = [
            SRC_ROOT / "models.py",
            SRC_ROOT / "viewmodels.py",
            *sorted((SRC_ROOT / "services").glob("*.py")),
        ]
        for path in core_paths:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertFalse(alias.name.startswith("PySide6"), str(path))
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertFalse(node.module.startswith("PySide6"), str(path))

        # Aucun subprocess ni import direct de ai_coordinator.executor dans views/widgets
        ui_paths = [
            *sorted((SRC_ROOT / "views").glob("*.py")),
            *sorted((SRC_ROOT / "widgets").glob("*.py")),
        ]
        for path in ui_paths:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertNotEqual(alias.name, "subprocess", str(path))
                        self.assertFalse(
                            alias.name.startswith("ai_coordinator.executor"), str(path)
                        )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertNotEqual(node.module, "subprocess", str(path))
                    self.assertFalse(
                        node.module.startswith("ai_coordinator.executor"), str(path)
                    )

        # La barre latérale V0.3 suit la navigation validée
        sidebar_src = (SRC_ROOT / "widgets" / "sidebar.py").read_text(encoding="utf-8")
        for label in ("Projet", "Structure", "Missions", "Agents IA", "Outils", "Paramètres"):
            self.assertIn(label, sidebar_src)

    @unittest.skipUnless(
        importlib.util.find_spec("PySide6") is not None,
        "PySide6 non installé dans cet environnement Linux.",
    )
    def test_v03_window_offscreen_smoke(self) -> None:
        import os

        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication

        from ai_coordinator_gui.app import build_viewmodel
        from ai_coordinator_gui.main_window import MainWindow

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            vm = build_viewmodel(Path(tmp) / "projects.json")
            win = MainWindow(vm)
            self.assertEqual(win.windowTitle(), "AI Coordinator")
            self.assertFalse(win.dashboard_view.blockers_row.is_expanded())
            # Texture graphite minérale restaurée : surface centrale peinte,
            # jamais masquée par un fond de feuille de style.
            from ai_coordinator_gui.widgets.graphite_canvas import GraphiteCanvas

            canvas = win.centralWidget()
            self.assertIsInstance(canvas, GraphiteCanvas)
            self.assertFalse(canvas.testAttribute(Qt.WidgetAttribute.WA_StyledBackground))
            texture = canvas._build_texture(64, 48)
            self.assertFalse(texture.isNull())
            self.assertEqual((texture.width(), texture.height()), (64, 48))
            canvas._cache, canvas._cache_size = texture, (64, 48)
            self.assertIsNotNone(canvas._cache)
            win.navigate_to("quality")
            win.navigate_to("dashboard")
            win.close()
        app.processEvents()
