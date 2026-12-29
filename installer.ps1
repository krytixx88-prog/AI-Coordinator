# Cree l'environnement Python de l'application, hors du Bureau, et un raccourci.
# Telecharge PySide6 depuis PyPI. Ne modifie aucun projet ni aucun autre environnement.
$ErrorActionPreference = 'Stop'
$venv = Join-Path $env:LOCALAPPDATA 'AI-Coordinator-GUI\venv'
$python = Join-Path $venv 'Scripts\python.exe'

if (-not (Test-Path $python)) {
    & py -3.12 -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 est requis : https://python.org' }
}

& $python -m pip install --disable-pip-version-check -r (Join-Path $PSScriptRoot 'requirements-gui.txt')
if ($LASTEXITCODE -ne 0) { throw 'Installation des dependances impossible.' }

# Enregistrement permanent des chemins internes dans le venv via un fichier .pth
$sitePackages = Join-Path $venv 'Lib\site-packages'
$pthFile = Join-Path $sitePackages 'ai_coordinator_paths.pth'
$paths = @(
    (Join-Path $PSScriptRoot 'src\coordinator')
    (Join-Path $PSScriptRoot 'src\audit')
    (Join-Path $PSScriptRoot 'src\security')
    (Join-Path $PSScriptRoot 'src\core')
    (Join-Path $PSScriptRoot 'src')
    (Join-Path $PSScriptRoot 'executor\src')
    $PSScriptRoot
)
[System.IO.File]::WriteAllLines($pthFile, [string[]]$paths, [System.Text.UTF8Encoding]::new($false))

# Optimisation automatique d'Ollama pour RTX 4060 (8 Go VRAM) si present
if (Get-Command ollama -ErrorAction SilentlyContinue) {
    [System.Environment]::SetEnvironmentVariable('OLLAMA_FLASH_ATTENTION', '1', 'User')
    [System.Environment]::SetEnvironmentVariable('OLLAMA_KV_CACHE_TYPE', 'q8_0', 'User')
    [System.Environment]::SetEnvironmentVariable('OLLAMA_MAX_LOADED_MODELS', '1', 'User')
    [System.Environment]::SetEnvironmentVariable('OLLAMA_KEEP_ALIVE', '3m', 'User')
}

$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'AI Coordinator.lnk'))
$link.TargetPath = Join-Path $venv 'Scripts\pythonw.exe'
$link.Arguments = '-m ai_coordinator_gui'
$link.WorkingDirectory = Join-Path $PSScriptRoot 'src'
$link.Save()

Write-Host 'AI Coordinator est installe. Raccourci cree sur le Bureau.' -ForegroundColor Green
