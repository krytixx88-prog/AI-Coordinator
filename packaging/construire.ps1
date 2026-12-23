# Fabrique l'executable puis l'installateur dans dist\. N'installe et ne telecharge rien.
# Prerequis, avec l'accord de l'utilisateur : PyInstaller dans l'environnement indique, Inno Setup 6.
param([Parameter(Mandatory)][string]$Python, [string]$InnoSetup = '')
$ErrorActionPreference = 'Stop'
$racine = Split-Path $PSScriptRoot
Push-Location $racine
try {
    & $Python -m PyInstaller --noconfirm --clean --distpath dist --workpath build packaging\ai_coordinator.spec
    if ($LASTEXITCODE -ne 0) { throw 'Fabrication de l''executable impossible.' }
    if ($InnoSetup) {
        $version = [regex]::Match((Get-Content -Raw src\ai_coordinator_gui\__init__.py), '__version__ = "([^"]+)"').Groups[1].Value
        & $InnoSetup /Qp "/DVersion=$version" packaging\installateur.iss
        if ($LASTEXITCODE -ne 0) { throw 'Fabrication de l''installateur impossible.' }
    }
} finally { Pop-Location }
