"""Point d'entrée de l'application PySide6 AI Coordinator V0.3."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys
import traceback
from typing import Sequence

# En développement, restaurer la priorité des modules déplacés dans src/.
from ai_coordinator_paths import activate
if not getattr(sys, "frozen", False):
    activate()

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


def _emplacements(store_path: Path | None) -> tuple[Path, Path]:
    """Dossier des données et catalogue d'outils ; un registre de test garde son propre catalogue."""
    dossier = Path(store_path).parent if store_path is not None else default_data_dir()
    return dossier, Path(os.environ.get("AI_COORDINATOR_CATALOGUE") or (
        Path.home() / ".ai-coordinator" / "catalogue.db" if store_path is None else dossier / "catalogue.db"))


CONTENUS = {"missions.db": "L'historique des missions", "coordinator.db": "La liste de vos demandes et propositions",
            "catalogue.db": "Le catalogue d'outils"}


def _demander(titre: str, texte: str, details: str, choix: tuple[str, ...]) -> str:
    """Question posée avant que la fenêtre principale existe ; fermer la question revient au dernier choix."""
    from PySide6.QtWidgets import QMessageBox

    boite = QMessageBox(QMessageBox.Icon.Warning, "AI Coordinator", titre)
    boite.setInformativeText(texte)
    boite.setDetailedText(details)
    boutons = [boite.addButton(nom, QMessageBox.ButtonRole.RejectRole if nom == choix[-1] else QMessageBox.ButtonRole.AcceptRole)
               for nom in choix]
    boite.setEscapeButton(boutons[-1])
    boite.setDefaultButton(boutons[-1])
    boite.exec()
    return next((nom for nom, bouton in zip(choix, boutons) if bouton is boite.clickedButton()), choix[-1])


def bases_pretes(store_path: Path | None = None, demander=_demander) -> bool:
    """Vérifie que les bases s'ouvrent ; sinon l'explique et propose quoi faire. Faux : l'utilisateur quitte."""
    import bases

    dossier, catalogue = _emplacements(store_path)
    for role, chemin in (("coordinator.db", dossier / "coordinator.db"), ("missions.db", dossier / "missions.db"), ("catalogue.db", catalogue)):
        while souci := bases.problem(chemin, dossier, role=role):
            nature, cause = souci
            contenu, details = CONTENUS[role], f"Fichier : {chemin}\nCause : {cause}"
            if nature != bases.DAMAGED:
                titre, texte, choix = {
                    bases.BUSY: (f"{contenu} est utilisé par un autre programme.",
                                 "Fermez l'autre fenêtre d'AI Coordinator ou le programme qui lit ce fichier, puis réessayez.",
                                 ("Réessayer", "Quitter")),
                    bases.NEWER: (f"{contenu} vient d'une version plus récente d'AI Coordinator.",
                                  "Installez cette version plus récente pour l'ouvrir. Rien n'a été modifié.", ("Quitter",)),
                    bases.REFUSED: (f"{contenu} ne peut pas être lu.",
                                    "Vérifiez que le disque est accessible et n'est pas plein, puis réessayez. Rien n'a été modifié.",
                                    ("Réessayer", "Quitter")),
                }[nature]
                if demander(titre, texte, details, choix) == "Quitter":
                    return False
                continue
            copie = next(((jour, fichier) for jour, fichier in bases.copies(dossier, chemin.name) if bases.sound(fichier)), None)
            garde = "Le fichier abîmé sera gardé à côté. Vos projets ne sont pas touchés."
            if copie:
                jour = "/".join(reversed(copie[0].split("-")))
                texte, choix = (f"Une sauvegarde du {jour} est disponible. Ce qui a été fait depuis n'y figure pas. {garde}",
                                ("Reprendre la sauvegarde", "Quitter"))
            else:
                texte, choix = (f"Aucune sauvegarde n'est disponible. Vous pouvez continuer sans ces données. {garde}",
                                ("Continuer sans", "Quitter"))
            if demander(f"{contenu} est illisible.", texte, details, choix) == "Quitter":
                return False
            try:
                if copie:
                    bases.restore(chemin, copie[1])
                else:
                    bases.set_aside(chemin)
                    break       # une base neuve sera créée à l'ouverture
            except (OSError, ValueError) as exc:
                if demander("Rien n'a été modifié.", "Le fichier est peut-être ouvert dans un autre programme. Fermez-le, puis "
                            "réessayez.", f"Fichier : {chemin}\nCause : {exc}", ("Réessayer", "Quitter")) == "Quitter":
                    return False
    return True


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
            catalogue_path=_emplacements(store_path)[1]),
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
    parser.add_argument("--development", action="store_true", help="Version source, profil de recette isolé obligatoire.")
    parser.add_argument("--preview", action="store_true", help="Aperçu de recette : reprises automatiques désactivées.")
    args = parser.parse_args(argv)
    if args.preview and not args.development:
        parser.error("Le mode aperçu exige le mode développement.")
    if args.development:
        if getattr(sys, "frozen", False):
            parser.error("Le mode développement nécessite le code source.")
        production = {default_data_dir().resolve()}
        if os.name == "nt":
            production.add((Path.home() / "AppData" / "Local" / "AI-Coordinator-GUI").resolve())
        if args.projects_store is None or any(args.projects_store.resolve().is_relative_to(place) for place in production):
            parser.error("Le mode développement exige un profil de recette distinct via --projects-store.")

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

    app.setFont(QFont("Segoe UI", 11))
    app.setStyleSheet(build_stylesheet())

    import telemetrie

    from . import __version__

    if not bases_pretes(args.projects_store):
        return 1
    try:
        vm = build_viewmodel(args.projects_store)
        telemetrie.start(vm.coordination.data_dir / "telemetrie", __version__)
        liberer = vm.coordination.garder_bases()
        window = MainWindow(vm, preview=args.preview)
        if args.preview:
            window.setWindowTitle("AI Coordinator — Aperçu développement (profil de recette, reprises arrêtées)")
        elif args.development:
            window.setWindowTitle("AI Coordinator — Développement (profil de recette)")
    except Exception:
        _demander("AI Coordinator n'a pas pu démarrer.", "Vos projets et vos données ne sont pas effacés. Fermez les autres "
                  "fenêtres d'AI Coordinator, puis réessayez. Si cela se reproduit, le détail ci-dessous aide à trouver la cause.",
                  traceback.format_exc(), ("Quitter",))
        return 1
    window.show()
    try:
        return int(app.exec())
    finally:
        liberer()
        telemetrie.stop()
