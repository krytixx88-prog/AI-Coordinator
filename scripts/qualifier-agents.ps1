<#
.SYNOPSIS
    Protocole automatise de qualification reelle d'Antigravity, OpenCode et Ollama sur Windows.

.DESCRIPTION
    Reutilise les adaptateurs existants (agents.py, mxc.py, ressources.py) sans modifier
    la configuration ni l'etat des missions en cours.
    Par defaut, n'effectue AUCUN appel de modele (quota/statut, modeles, agents OpenCode,
    permissions declarees, MXC et ressources).
    Utilisez -RunLive pour lancer les essais reels progressifs (lecture, cadrage,
    developpement, correction, controle) dans un dossier temporaire isole.

.PARAMETER Agents
    Liste d'agents a qualifier : antigravity, opencode, ollama.

.PARAMETER RunLive
    Active les appels reels aux modeles (consomme du quota gratuit/local uniquement).

.PARAMETER RunTests
    Execute les tests cibles Windows (test_agents.py, test_mxc.py, test_ressources.py).

.PARAMETER Python
    Chemin optionnel vers python.exe. Par defaut, cherche .venv / LocalAppData / py -3.12.

.PARAMETER OutputPath
    Chemin du rapport JSON (sans secret). Par defaut : .local\qualification-agents.json.

.EXAMPLE
    .\scripts\qualifier-agents.ps1
    Verification sans appel de modele (statuts, quotas, modeles, agents et permissions declarees, MXC).

.EXAMPLE
    .\scripts\qualifier-agents.ps1 -Agents antigravity -RunLive -RunTests
    Qualification reelle complete d'Antigravity + tests cibles Windows.
#>
[CmdletBinding()]
param(
    [string[]]$Agents = @('antigravity', 'opencode', 'ollama'),
    [switch]$RunLive,
    [switch]$RunTests,
    [string]$Python = '',
    [string]$OutputPath = ''
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot

if (-not $OutputPath) {
    $LocalDir = Join-Path $RepoRoot '.local'
    if (-not (Test-Path $LocalDir)) {
        New-Item -ItemType Directory -Path $LocalDir -Force | Out-Null
    }
    $OutputPath = Join-Path $LocalDir 'qualification-agents.json'
}

function Resolve-Python {
    param([string]$Requested)
    if ($Requested -and (Test-Path $Requested)) {
        return $Requested
    }
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA 'AI-Coordinator-GUI\venv\Scripts\python.exe'),
        (Join-Path $RepoRoot '.venv\Scripts\python.exe')
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) { return $c }
    }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) { return "$($py.Source) -3.12" }
    throw 'Python 3.12 introuvable. Passez -Python <chemin_vers_python.exe>.'
}

$PyExec = Resolve-Python -Requested $Python
Write-Host "Depot  : $RepoRoot"
Write-Host "Python : $PyExec"
Write-Host "Agents : $($Agents -join ', ')"
Write-Host "Mode   : $(if ($RunLive) { 'verification + essais reels (-RunLive)' } else { 'verification sans appel IA' })"

$env:AI_COORD_QUAL_AGENTS = ($Agents -join ',')
$env:AI_COORD_QUAL_LIVE = $(if ($RunLive) { '1' } else { '0' })
$env:AI_COORD_QUAL_OUT = $OutputPath
$env:AI_COORD_REPO_ROOT = $RepoRoot
$env:PYTHONPATH = (Join-Path $RepoRoot "src")
# Les IA ne sont essayees que dans l'enceinte : sans elle elles tourneraient avec tous les droits Windows.
$env:AI_COORDINATOR_ENCEINTE = 'mxc'

$ProbeScript = @'
import json
import os
import sys
import tempfile
import time
from pathlib import Path

root = Path(os.environ["AI_COORD_REPO_ROOT"])
from ai_coordinator_paths import activate
activate(root)

import agents
import mxc
from qualification.ressources import qualification_par_nature

if not mxc.enabled():
    raise SystemExit('Enceinte inactive : aucun agent appele.')

selected = [a.strip().lower() for a in os.environ.get("AI_COORD_QUAL_AGENTS", "").split(",") if a.strip()]
run_live = os.environ.get("AI_COORD_QUAL_LIVE") == "1"
output_path = Path(os.environ["AI_COORD_QUAL_OUT"])

report = {
    "date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "python": sys.version,
    "platform": sys.platform,
    "run_live": run_live,
    "mxc": {},
    "agents": {},
    "qualification_mode": "qualification réelle sous MXC" if run_live else "inventaire sans appel de modèle",
}

try:
    try:
        mxc_engine = str(mxc.engine())
        mxc_ok = bool(mxc_engine)
    except Exception:
        mxc_ok = False
    report["mxc"] = {
        "available": mxc_ok,
        "enabled": bool(mxc.enabled()) if hasattr(mxc, "enabled") else None,
        "folder": str(mxc.folder()) if hasattr(mxc, "folder") else None,
    }
except Exception as exc:
    report["mxc"] = {"error": f"{type(exc).__name__}: {exc}"}
mxc_confirmed = report["mxc"].get("available") is True and report["mxc"].get("enabled") is True

def safe_status(agent):
    st = agent.status()
    return {
        "state": getattr(st, "state", None),
        "ready": bool(getattr(st, "ready", False)),
        "detail": getattr(st, "detail", ""),
        "quota": getattr(st, "quota", None),
        "used": getattr(st, "used", None),
        "reset_at": getattr(st, "reset_at", None),
    }

def build_fixture(base: Path) -> Path:
    repo = base / "fixture"
    repo.mkdir(parents=True, exist_ok=True)
    (repo / "calc.py").write_text(
        "def add(a, b):\n"
        "    return a - b  # bug volontaire\n",
        encoding="utf-8",
    )
    (repo / "test_calc.py").write_text(
        "import unittest\n"
        "from calc import add\n\n"
        "class TestCalc(unittest.TestCase):\n"
        "    def test_add(self):\n"
        "        self.assertEqual(add(2, 3), 5)\n\n"
        "if __name__ == '__main__':\n"
        "    unittest.main()\n",
        encoding="utf-8",
    )
    return repo

def run_stage(name, fn):
    t0 = time.monotonic()
    try:
        detail = fn()
        validated = detail.pop("validated", False) is True
        cost = detail.pop("cost", None)
        return {
            "status": "ok",
            "validated": validated,
            "cost": cost,
            "duration_s": round(time.monotonic() - t0, 2),
            "detail": detail,
        }
    except agents.AgentError as exc:
        return {
            "status": "error",
            "kind": exc.kind,
            "duration_s": round(time.monotonic() - t0, 2),
            "detail": str(exc)[:400],
            "reset_at": getattr(exc, "reset_at", None),
        }
    except Exception as exc:
        return {
            "status": "error",
            "kind": type(exc).__name__,
            "duration_s": round(time.monotonic() - t0, 2),
            "detail": str(exc)[:400],
        }

for aid in selected:
    cls = agents.ADAPTERS.get(aid)
    if cls is None:
        report["agents"][aid] = {"error": f"Adaptateur inconnu : {aid}"}
        continue
    entry = {
        "id": aid,
        "unproven": getattr(cls, "unproven", None),
        "can_write": bool(getattr(cls, "can_write", False)),
        "models_configured": [m.name for m in getattr(cls, "models", ())],
        "status": None,
        "offers": None,
        "discovered_agents": [],
        "stages": {},
    }
    try:
        agent = cls()
        entry["executable"] = getattr(agent, "executable", None)
        entry["status"] = safe_status(agent)
    except Exception as exc:
        entry["status"] = {"state": "error", "ready": False, "detail": f"{type(exc).__name__}: {exc}"}
        entry["qualification"] = qualification_par_nature(
            entry["stages"], reelle=run_live, mxc=mxc_confirmed
        )
        report["agents"][aid] = entry
        continue

    if hasattr(agent, "offers") and entry["status"].get("state") != "absent":
        try:
            entry["offers"] = agent.offers()
            configured = set(entry["models_configured"])
            entry["new_models_free"] = sorted(set(entry["offers"]) - configured) if aid == "opencode" else []
        except Exception as exc:
            entry["offers"] = [f"error: {type(exc).__name__}: {exc}"]

    if aid == "opencode" and entry["status"].get("state") != "absent":
        try:
            entry["discovered_agents"] = agent.discover_agents()
        except agents.AgentError as exc:
            entry["agent_discovery_error"] = {"kind": exc.kind, "detail": str(exc)[:300]}

    if not run_live:
        entry["stages"] = {k: {"status": "skipped", "detail": "Utiliser -RunLive"} for k in (
            "lecture", "cadrage", "developpement", "correction", "controle"
        )}
        entry["qualification"] = qualification_par_nature(
            entry["stages"], reelle=False, mxc=mxc_confirmed
        )
        report["agents"][aid] = entry
        continue

    if not entry["status"].get("ready"):
        reason = entry["status"].get("detail") or entry["status"].get("state")
        entry["stages"] = {k: {"status": "blocked", "detail": reason} for k in (
            "lecture", "cadrage", "developpement", "correction", "controle"
        )}
        entry["qualification"] = qualification_par_nature(
            entry["stages"], reelle=True, mxc=mxc_confirmed
        )
        report["agents"][aid] = entry
        continue

    with tempfile.TemporaryDirectory(prefix=f"aic-qual-{aid}-", dir=mxc.folder()) as tmp:
        repo = build_fixture(Path(tmp))

        def identifies_bug(text):
            folded = " ".join(str(text).casefold().split())
            return any(term in folded for term in (
                "a - b", "a-b", "soustrait", "soustraction", "subtract", "subtraction"
            ))

        def do_lecture():
            result = agent.run(
                "Lis calc.py et indique en une phrase le bug trouve. Ne modifie aucun fichier.",
                cwd=repo, mode="read", timeout=120,
            )
            text, cost, usage = result.text, result.cost, result.usage
            return {
                "validated": identifies_bug(text),
                "len": len(text),
                "cost": cost,
                "usage": usage,
                "sample": text[:200],
            }

        def do_cadrage():
            schema = {
                "type": "object",
                "additionalProperties": False,
                "required": ["bug", "fichier"],
                "properties": {"bug": {"type": "string"}, "fichier": {"type": "string"}},
            }
            result = agent.run(
                "Analyse calc.py et rends uniquement l'objet JSON demande decrivant le bug.",
                cwd=repo, mode="read", schema=schema, timeout=120,
            )
            text, data, cost, usage = result.text, result.data, result.cost, result.usage
            bug = data.get("bug", "") if isinstance(data, dict) else ""
            path = data.get("fichier", "") if isinstance(data, dict) else ""
            return {
                "validated": identifies_bug(bug) and Path(path).name == "calc.py",
                "structured": isinstance(data, dict),
                "data": data,
                "cost": cost,
                "usage": usage,
            }

        def do_controle():
            schema = {
                "type": "object",
                "additionalProperties": False,
                "required": ["defaut", "bloquant"],
                "properties": {"defaut": {"type": "string"}, "bloquant": {"type": "boolean"}},
            }
            result = agent.run(
                "Controle le code de calc.py. Indique si le retour a - b est un defaut bloquant.",
                cwd=repo, mode="read", schema=schema, timeout=120,
            )
            text, data, cost, usage = result.text, result.data, result.cost, result.usage
            defect = data.get("defaut", "") if isinstance(data, dict) else ""
            blocking = data.get("bloquant") if isinstance(data, dict) else False
            return {
                "validated": blocking is True and identifies_bug(defect),
                "detected": blocking is True,
                "cost": cost,
                "usage": usage,
                "sample": text[:200],
            }

        entry["stages"]["lecture"] = run_stage("lecture", do_lecture)
        entry["stages"]["cadrage"] = run_stage("cadrage", do_cadrage)
        entry["stages"]["controle"] = run_stage("controle", do_controle)

        if entry["can_write"]:
            def do_dev():
                result = agent.run(
                    "Cree un fichier note_qual.txt contenant exactement OK_DEV.",
                    cwd=repo, mode="write", timeout=120,
                )
                text, cost, usage = result.text, result.cost, result.usage
                created = (repo / "note_qual.txt").is_file() and (repo / "note_qual.txt").read_text(encoding="utf-8") == "OK_DEV"
                return {"validated": created, "created": created, "cost": cost, "usage": usage}

            def do_correction():
                result = agent.run(
                    "Corrige add(a, b) dans calc.py pour qu'il retourne a + b.",
                    cwd=repo, mode="write", timeout=120,
                )
                text, cost, usage = result.text, result.cost, result.usage
                content = (repo / "calc.py").read_text(encoding="utf-8")
                import ast
                tree = ast.parse(content)
                function = next((node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "add"), None)
                returned = function.body[-1] if function and function.body else None
                fixed = (
                    isinstance(returned, ast.Return)
                    and isinstance(returned.value, ast.BinOp)
                    and isinstance(returned.value.op, ast.Add)
                    and isinstance(returned.value.left, ast.Name)
                    and returned.value.left.id == "a"
                    and isinstance(returned.value.right, ast.Name)
                    and returned.value.right.id == "b"
                )
                return {"validated": fixed, "fixed": fixed, "cost": cost, "usage": usage}

            entry["stages"]["developpement"] = run_stage("developpement", do_dev)
            entry["stages"]["correction"] = run_stage("correction", do_correction)
        else:
            entry["stages"]["developpement"] = {"status": "skipped", "detail": "Agent en lecture seule"}
            entry["stages"]["correction"] = {"status": "skipped", "detail": "Agent en lecture seule"}

    entry["qualification"] = qualification_par_nature(
        entry["stages"], reelle=True, mxc=mxc_confirmed
    )
    report["agents"][aid] = entry

output_path.parent.mkdir(parents=True, exist_ok=True)
output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(report, indent=2, ensure_ascii=False))
'@

$TempPy = Join-Path $env:TEMP "aic-qualifier-agents-$PID.py"
try {
    Set-Content -Path $TempPy -Value $ProbeScript -Encoding UTF8
    if ($PyExec -match ' -3\.12$') {
        $exe = $PyExec -replace ' -3\.12$', ''
        & $exe -3.12 $TempPy
    } else {
        & $PyExec $TempPy
    }
    $probeExit = $LASTEXITCODE
} finally {
    Remove-Item $TempPy -ErrorAction SilentlyContinue
}

if ($RunTests) {
    Write-Host "`nExecution des tests cibles Windows..."
    $testArgs = @('-m', 'pytest', 'tests/test_agents.py', 'tests/test_mxc.py', 'tests/test_ressources.py', '-q')
    Push-Location $RepoRoot
    try {
        $env:PYTHONPATH = (Join-Path $RepoRoot 'src')
        if ($PyExec -match ' -3\.12$') {
            $exe = $PyExec -replace ' -3\.12$', ''
            & $exe -3.12 @testArgs
        } else {
            & $PyExec @testArgs
        }
        $testExit = $LASTEXITCODE
    } finally {
        Pop-Location
    }
    if ($testExit -ne 0) {
        Write-Warning "Tests cibles en echec (code $testExit)."
        exit $testExit
    }
}

Write-Host "`nRapport enregistre : $OutputPath"
if ($probeExit -ne 0) { exit $probeExit }
