@echo off
rem Lance l'interface sans console, avec le premier environnement Python disponible.
setlocal
set "PYTHONPATH=%~dp0src;%~dp0src\coordinator;%~dp0src\audit;%~dp0src\security;%~dp0src\core;%~dp0executor\src;%~dp0"
cd /d "%~dp0src"
for %%P in ("%LOCALAPPDATA%\AI-Coordinator-GUI\venv" "%~dp0..\AI-Coordinator-GUI\.venv") do (
  if exist "%%~P\Scripts\pythonw.exe" (
    start "" "%%~P\Scripts\pythonw.exe" -m ai_coordinator_gui %*
    exit /b 0
  )
)
echo Environnement Python introuvable. Lancez d'abord installer.ps1 :
echo   powershell -ExecutionPolicy Bypass -File "%~dp0installer.ps1"
pause
exit /b 1
