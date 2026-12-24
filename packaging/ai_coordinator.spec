# Recette PyInstaller : dossier autonome, sans console. Lancer packaging/construire.ps1.
from pathlib import Path
import re

from PyInstaller.utils.hooks import copy_metadata
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo)

racine = Path(SPECPATH).parent
icone = racine / "src" / "ai_coordinator_gui" / "assets" / "logo.ico"
licences = copy_metadata("PySide6_Essentials") + copy_metadata("shiboken6") + copy_metadata("certifi")

analyse = Analysis(
    [str(racine / "packaging" / "lancement.py")],
    pathex=[str(racine / "src"), str(racine / "executor" / "src"), str(racine)],
    datas=[(str(racine / "src" / "ai_coordinator_gui" / "assets"), "ai_coordinator_gui/assets"),
           (str(racine / "docs" / "VEILLE_OUTILS.md"), "docs"), (str(racine / "ressources_ia.json"), "."),
           (str(racine / "THIRD_PARTY_NOTICES.md"), "."), *licences],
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
COLLECT(exe, analyse.binaries, analyse.datas, name="AI Coordinator")
