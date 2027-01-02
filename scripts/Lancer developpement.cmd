@echo off
setlocal
rem Version source de recette, distincte du logiciel installe et de son profil.
for %%R in ("%~dp0..") do set "ROOT=%%~fR"
set "PROFILE=%ROOT%\.local\mode-developpement"
if defined AIC_DEV_PROFILE for %%R in ("%AIC_DEV_PROFILE%") do set "PROFILE=%%~fR"

set "PYTHONW=%AIC_DEV_PYTHON%"
if defined PYTHONW (
  call :compatible "%PYTHONW%"
  if errorlevel 1 goto override_invalide
  goto choisi
)
set "PYTHONW=%ROOT%\.venv\Scripts\pythonw.exe"
call :compatible "%PYTHONW%"
if not errorlevel 1 goto choisi
set "PYTHONW=%LOCALAPPDATA%\AI-Coordinator-GUI\venv\Scripts\pythonw.exe"
call :compatible "%PYTHONW%"
if errorlevel 1 goto absent

:choisi
rem Diagnostic du lanceur uniquement : aucun GUI ni modification de profil.
if /I "%~1"=="--probe" (
  echo PYTHONW=%PYTHONW%
  echo PROFILE=%PROFILE%
  exit /b 0
)
if not exist "%PROFILE%" mkdir "%PROFILE%"
if not exist "%PROFILE%" exit /b 1
set "PYTHONPATH=%ROOT%\src\coordinator;%ROOT%\src\audit;%ROOT%\src\security;%ROOT%\src\core;%ROOT%\src;%ROOT%\executor\src;%ROOT%"
set "AI_COORDINATOR_CATALOGUE=%PROFILE%\catalogue.db"
set "AI_COORDINATOR_OUTILS=%PROFILE%\outils"
set "AI_COORDINATOR_MIRRORS=%PROFILE%\miroirs"
set "AI_COORDINATOR_ENCEINTES=%PROFILE%\enceintes"
set "PYTHONDONTWRITEBYTECODE=1"
set "PREVIEW="
if "%AIC_DEV_PREVIEW%"=="1" set "PREVIEW=--preview"
set "AIC_DEV_REVISION="
for /f "delims=" %%S in ('git -C "%ROOT%" rev-parse --short HEAD 2^>nul') do set "AIC_DEV_REVISION=%%S"
cd /d "%ROOT%\src"
start "AI Coordinator - Developpement" "%PYTHONW%" -m ai_coordinator_gui --development %PREVIEW% --projects-store "%PROFILE%\projects.json"
exit /b 0

:compatible
if not exist "%~1" exit /b 1
if /I not "%~nx1"=="pythonw.exe" exit /b 1
if not exist "%~dp1python.exe" exit /b 1
"%~dp1python.exe" -I -c "from PySide6.QtWidgets import QApplication" >nul 2>&1
exit /b %errorlevel%

:override_invalide
echo AIC_DEV_PYTHON invalide : "%PYTHONW%". Pythonw.exe et son python.exe voisin avec PySide6 sont requis. >&2
if /I not "%~1"=="--probe" pause
exit /b 1

:absent
echo Aucun environnement Python compatible PySide6 trouve. Choisissez un pythonw.exe existant via AIC_DEV_PYTHON. >&2
if /I not "%~1"=="--probe" pause
exit /b 1
