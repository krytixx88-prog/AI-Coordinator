@echo off
setlocal
rem Version source de recette, distincte du logiciel installe et de son profil.
for %%R in ("%~dp0..") do set "ROOT=%%~fR"
set "PROFILE=%ROOT%\.local\mode-developpement"
if not exist "%PROFILE%" mkdir "%PROFILE%"
if not exist "%PROFILE%" exit /b 1
set "PYTHONPATH=%ROOT%\src\coordinator;%ROOT%\src\audit;%ROOT%\src\security;%ROOT%\src\core;%ROOT%\src;%ROOT%\executor\src;%ROOT%"
set "AI_COORDINATOR_CATALOGUE=%PROFILE%\catalogue.db"
set "AI_COORDINATOR_OUTILS=%PROFILE%\outils"
set "AI_COORDINATOR_MIRRORS=%PROFILE%\miroirs"
set "AI_COORDINATOR_ENCEINTES=%PROFILE%\enceintes"
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONW=%AIC_DEV_PYTHON%"
if not defined PYTHONW if exist "%ROOT%\.venv\Scripts\pythonw.exe" set "PYTHONW=%ROOT%\.venv\Scripts\pythonw.exe"
if not defined PYTHONW if exist "%LOCALAPPDATA%\AI-Coordinator-GUI\venv\Scripts\pythonw.exe" set "PYTHONW=%LOCALAPPDATA%\AI-Coordinator-GUI\venv\Scripts\pythonw.exe"
if not defined PYTHONW goto absent
if not exist "%PYTHONW%" goto absent
cd /d "%ROOT%\src"
start "AI Coordinator - Developpement" "%PYTHONW%" -m ai_coordinator_gui --development --projects-store "%PROFILE%\projects.json"
exit /b 0
:absent
echo Interpreteur de developpement introuvable. Utilisez AIC_DEV_PYTHON pour fournir le chemin de pythonw.exe dans un environnement existant.
pause
exit /b 1
