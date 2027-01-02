@echo off
setlocal
rem Apercu de la version source courante avec une copie distincte des projets.
set "AIC_DEV_PROFILE=%~dp0.local\mode-developpement-actuel"
set "AIC_DEV_PREVIEW=1"
if not exist "%AIC_DEV_PROFILE%\preuve-snapshot.json" (
  echo Profil d'apercu introuvable. Creez une copie distincte de vos projets avant d'ouvrir l'apercu.
  if /I not "%~1"=="--probe" pause
  exit /b 1
)
call "%~dp0scripts\Lancer developpement.cmd" %*
exit /b %errorlevel%
