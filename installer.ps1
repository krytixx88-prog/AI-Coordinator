# Cree l'environnement Python de l'application, hors du Bureau, et un raccourci.
# Telecharge PySide6 depuis PyPI. Ne modifie aucun projet ni aucun autre environnement.
$ErrorActionPreference = 'Stop'
$venv = Join-Path $env:LOCALAPPDATA 'AI-Coordinator-GUI\venv'
$python = Join-Path $venv 'Scripts\python.exe'

if (-not (Test-Path $python)) {
    & py -3.12 -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 est requis : https://www.python.org/downloads/' }
}
& $python -m pip install --disable-pip-version-check -r (Join-Path $PSScriptRoot 'requirements-gui.txt')
if ($LASTEXITCODE -ne 0) { throw 'Installation des dependances impossible.' }

$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'AI Coordinator.lnk'))
$link.TargetPath = Join-Path $venv 'Scripts\pythonw.exe'
$link.Arguments = '-m ai_coordinator_gui'
$link.WorkingDirectory = Join-Path $PSScriptRoot 'src'
$link.Save()
Write-Host 'AI Coordinator est installe. Raccourci cree sur le Bureau.'
