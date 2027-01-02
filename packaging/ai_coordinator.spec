# Recette PyInstaller : dossier autonome, sans console. Lancer packaging/construire.ps1.
from pathlib import Path
import re
import sys

from PyInstaller.utils.hooks import copy_metadata
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo)

racine = Path(SPECPATH).parent
icone = racine / "src" / "ai_coordinator_gui" / "assets" / "logo.ico"
licences = copy_metadata("PySide6_Essentials") + copy_metadata("shiboken6") + copy_metadata("certifi")

sys.path.insert(0, str(racine / "src"))
from ai_coordinator_paths import activate, runtime_paths
activate(racine)
import mxc
moteur = mxc.engine()    # empreinte vérifiée : seul le fichier éprouvé est livré

analyse = Analysis(
    [str(racine / "packaging" / "lancement.py")],
    pathex=[str(path) for path in runtime_paths(racine)],
    datas=[(str(racine / "src" / "ai_coordinator_gui" / "assets"), "ai_coordinator_gui/assets"),
           (str(racine / "docs" / "VEILLE_OUTILS.md"), "docs"),
           (str(racine / "docs" / "VALIDATION_V1.md"), "docs"), (str(racine / "ressources_ia.json"), "."),
           (str(racine / "THIRD_PARTY_NOTICES.md"), "."), *licences,
           *((str(moteur.with_name(n)), f"moteurs/mxc-{mxc.VERSION}") for n in (moteur.name, "LICENSE.md"))],
    hiddenimports=["ai_coordinator.executor"],
    excludes=["tkinter", "pytest", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtPdf"],
)
version = re.search(r'__version__ = "([^"]+)"', (
    racine / "src" / "ai_coordinator_gui" / "__init__.py").read_text(encoding="utf-8")).group(1)
nombres = tuple(int(n) for n in re.findall(r"\d+", version)[:3]) + (0,)
fiche = VSVersionInfo(
    ffi=FixedFileInfo(filevers=nombres, prodvers=nombres),
    kids=[StringFileInfo([StringTable("040C04B0", [
        StringStruct("FileDescription", "AI Coordinator"), StringStruct("ProductName", "AI Coordinator"),
        StringStruct("FileVersion", version), StringStruct("ProductVersion", version)])]),
        VarFileInfo([VarStruct("Translation", [0x040C, 1200])])])
exe = EXE(PYZ(analyse.pure), analyse.scripts, [], exclude_binaries=True, name="AI Coordinator",
          console=False, icon=str(icone), version=fiche)
# Le relais des IA enfermées : petit programme à part, l'application n'étant pas une console.
relais = Analysis([str(racine / "src" / "coordinator" / "relay.py")], excludes=["tkinter"])
pont = EXE(PYZ(relais.pure), relais.scripts, [], exclude_binaries=True, name="pont", console=True, icon=str(icone), version=fiche)
COLLECT(exe, pont, analyse.binaries, relais.binaries, analyse.datas, relais.datas, name="AI Coordinator")
