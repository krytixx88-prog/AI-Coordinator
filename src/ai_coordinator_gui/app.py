"""Point d'entrée de l'application PySide6 AI Coordinator V0.3."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
from typing import Sequence

# Lancement depuis les sources : les moteurs sont à la racine du dépôt.
_ROOT = Path(__file__).resolve().parents[2]
if (_ROOT / "coordinator.py").is_file():
    for _path in (_ROOT, _ROOT / "executor" / "src"):
        if str(_path) not in sys.path:
            sys.path.append(str(_path))

from .services.executor_adapter import ExecutorAdapter
from .services.module_registry import ModuleRegistry
from .services.project_store import ProjectStore
from .viewmodels import CoordinatorViewModel


def default_data_dir() -> Path:
    """Répertoire de données utilisateur hors de tout dépôt Git surveillé."""
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "AI-Coordinator-GUI"
    xdg = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(xdg) / "ai-coordinator-gui"


def build_viewmodel(store_path: Path | None = None) -> CoordinatorViewModel:
    from coordinator import Store

    from .services.coordination import CoordinationService

    target = store_path if store_path is not None else (default_data_dir() / "projects.json")
    # Le registre de cadrage vit à côté du registre GUI, hors de tout dépôt.
    coordination_path = Path(target).parent / "coordinator.db"
    adapter = ExecutorAdapter()
    coordination_path.parent.mkdir(parents=True, exist_ok=True)
    coordinator_store = Store(coordination_path)
    registry = ModuleRegistry(executor_available=adapter.is_available(),
                              scoping_available=True, agents_available=True,
                              catalog_available=True)
    return CoordinatorViewModel(
        project_store=ProjectStore(target),
        executor_adapter=adapter,
        module_registry=registry,
        coordinator_store=coordinator_store,
        coordination=CoordinationService(
            coordinator_store, coordination_path.parent,
            # Un registre de test garde son propre catalogue.
            catalogue_path=Path(os.environ.get("AI_COORDINATOR_CATALOGUE") or (
                Path.home() / ".ai-coordinator" / "catalogue.db" if store_path is None
                else coordination_path.parent / "catalogue.db"))),
    )


def _prepare_windows() -> None:
    """Verrou lu par l'installateur, et bibliothèques de l'exécutable réservées à lui-même."""
    if os.name != "nt":
        return
    import ctypes

    kernel = ctypes.WinDLL("kernel32")
    # Gardé ouvert par Windows jusqu'à la fin du programme.
    kernel.CreateMutexW(None, False, "AI-Coordinator-Ouvert")
    if getattr(sys, "frozen", False):
        # Sans cela, Git, Python et les agents lancés par l'application hériteraient de ses DLL.
        kernel.SetDllDirectoryW(None)
        ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID("AICoordinator.V1")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ai-coordinator-gui",
        description="Interface graphique native Windows (PySide6) pour AI Coordinator.",
    )
    parser.add_argument(
        "--projects-store",
        type=Path,
        default=None,
        help="Chemin alternatif vers projects.json (hors des dépôts surveillés).",
    )
    args = parser.parse_args(argv)

    try:
        from PySide6.QtCore import QLibraryInfo, QTranslator
        from PySide6.QtGui import QFont, QIcon
        from PySide6.QtWidgets import QApplication
    except ImportError:
        sys.stderr.write(
            "PySide6 n'est pas installé dans cet environnement.\n"
            "Installez-le avec : pip install -e .[gui]  (ou pip install PySide6)\n"
        )
        return 2

    from .main_window import MainWindow
    from .theme import build_stylesheet

    _prepare_windows()
    app = QApplication(sys.argv[:1])
    app.setApplicationName("AI Coordinator")
    app.setOrganizationName("AI Coordinator")
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent / "assets" / "logo.ico")))
    # Boutons standards de Qt (Oui, Annuler…) en français, comme le reste de l'interface.
    translator = QTranslator(app)
    if translator.load("qtbase_fr", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)

    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(build_stylesheet())

    import telemetrie

    from . import __version__

    vm = build_viewmodel(args.projects_store)
    telemetrie.start(vm.coordination.data_dir / "telemetrie", __version__)
    liberer = vm.coordination.garder_bases()
    window = MainWindow(vm)
    window.show()
    try:
        return int(app.exec())
    finally:
        liberer()
        telemetrie.stop()
