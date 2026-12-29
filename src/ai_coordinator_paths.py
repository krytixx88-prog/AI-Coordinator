"""Chemins de développement propres à AI Coordinator (jamais ceux d'un projet piloté)."""
from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parents[1]
# Le module historique coordinator.py doit précéder le dossier homonyme dans src.
RUNTIME_DIRS = ('src/coordinator', 'src/audit', 'src/security', 'src/core',
                'src', 'executor/src', '.')


def runtime_paths(root=ROOT):
    return tuple(Path(root).resolve() / directory for directory in RUNTIME_DIRS)


def activate(root=ROOT):
    """Priorité aux modules du checkout, même depuis src/ ou qualification/."""
    paths = [str(path) for path in runtime_paths(root)]
    sys.path[:] = paths + [path for path in sys.path if path not in paths]


def pythonpath(root=ROOT):
    return os.pathsep.join(map(str, runtime_paths(root)))


def resource_root():
    """Les données sont à la racine du dépôt ou du bundle PyInstaller."""
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS)
    return ROOT
