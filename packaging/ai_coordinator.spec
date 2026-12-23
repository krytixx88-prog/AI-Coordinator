# Recette PyInstaller : dossier autonome, sans console. Lancer packaging/construire.ps1.
from pathlib import Path

racine = Path(SPECPATH).parent
icone = racine / "packaging" / "logo" / "ai-coordinator.ico"

analyse = Analysis(
    [str(racine / "packaging" / "lancement.py")],
    pathex=[str(racine / "src"), str(racine / "executor" / "src"), str(racine)],
    datas=[(str(racine / "src" / "ai_coordinator_gui" / "assets"), "ai_coordinator_gui/assets"),
           (str(racine / "docs" / "VEILLE_OUTILS.md"), "docs"),
           (str(racine / "THIRD_PARTY_NOTICES.md"), ".")],
    hiddenimports=["ai_coordinator.executor"],
    excludes=["tkinter", "pytest", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtPdf"],
)
exe = EXE(PYZ(analyse.pure), analyse.scripts, [], exclude_binaries=True, name="AI Coordinator",
          console=False, icon=str(icone) if icone.is_file() else None)
COLLECT(exe, analyse.binaries, analyse.datas, name="AI Coordinator")
