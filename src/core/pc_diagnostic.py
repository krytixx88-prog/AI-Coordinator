"""Local integration of the qualified PC Optimizer read-only diagnostic.

No AI, shell, installation, cleanup or system modification. Only the exact qualified
Python package is copied to a private temporary directory and executed on explicit
request; reports never enter the workspace, a Git repository or an AI prompt.
"""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from uuid import uuid4

# PC Optimizer 0.1.0, source package exercised on Windows 31 December 2026.
QUALIFIED = {"c992939c166d736c98d7ccd84bfeeedf66608356c646673d4e736be59edb9b46"}
MAX_SOURCE = 2_000_000
MAX_REPORT = 20_000_000
REPORT = re.compile(r"diagnostic_(\d{8}-\d{6}(?:_[1-9]\d*)?)\.json")
STATUS = {"mesure": "Mesuré", "partiel": "Partiel", "hypothese": "Hypothèse", "non_mesure": "Non mesuré"}
DOMAINS = {"materiel", "pilotes", "windows", "cpu", "gpu", "ram", "vram", "temperatures", "stockage",
           "reseau", "logiciels", "processus", "services", "demarrage", "fichiers_temporaires", "organisation_donnees"}
SAFE_ENV = {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "SYSTEMDRIVE", "PROGRAMDATA", "PROGRAMFILES",
            "PROGRAMFILES(X86)", "PROGRAMW6432", "USERPROFILE", "USERNAME", "LOCALAPPDATA", "APPDATA", "TEMP", "TMP",
            "PUBLIC", "HOMEDRIVE", "HOMEPATH", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "ONEDRIVE", "ONEDRIVECONSUMER"}


def _linked(path: Path) -> bool:
    info = path.lstat()
    return path.is_symlink() or bool(getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))


def _local(path: Path) -> Path:
    if not path.is_absolute() or str(path).startswith(("\\\\", "//")):
        raise ValueError("Choisissez un dossier local absolu.")
    for component in (path, *path.parents):
        try:
            linked = _linked(component)
        except FileNotFoundError:
            continue
        if linked:
            raise ValueError("Les liens et jonctions ne sont pas autorisés pour cet outil.")
    return path.resolve()


def qualified_package(folder: str | Path, *, approved=QUALIFIED) -> tuple[str, dict[str, bytes]]:
    """Return immutable snapshot bytes, not a path which can change after approval."""
    package = _local(Path(folder)) / "pcoptimizer"
    if not package.is_dir() or _linked(package):
        raise ValueError("Dossier PC Optimizer non reconnu.")
    files = {}
    total = 0
    for root, dirs, names in os.walk(package, followlinks=False):
        root = Path(root)
        for entry in dirs:
            if _linked(root / entry):
                raise ValueError("Le paquet contient une jonction ou un lien.")
        for name in names:
            path = root / name
            if path.suffix != ".py":
                continue
            if _linked(path) or not path.is_file():
                raise ValueError("Fichier de code non régulier.")
            if len(files) >= 100 or path.stat().st_size + total > MAX_SOURCE:
                raise ValueError("Le paquet dépasse le périmètre qualifié.")
            content = path.read_bytes()
            total += len(content)
            if total > MAX_SOURCE:
                raise ValueError("Le paquet dépasse le périmètre qualifié.")
            files[path.relative_to(package).as_posix()] = content
    fingerprint = hashlib.sha256()
    for name in sorted(files):
        fingerprint.update(name.encode())
        fingerprint.update(b"\0")
        fingerprint.update(hashlib.sha256(files[name]).digest())
    digest = fingerprint.hexdigest()
    if digest not in approved or "__main__.py" not in files or "__init__.py" not in files:
        raise ValueError("Cette version du code PC Optimizer n'a pas été qualifiée. Aucun programme lancé.")
    return digest, files


def project_scope(project_id: str, root: str) -> str:
    """An edited project pointing to another workspace must not inherit the previous report."""
    location = os.path.normcase(os.path.abspath(root))
    return "project:" + hashlib.sha256((project_id + "\0" + location).encode()).hexdigest()


def report_root(scope: str, *, local_appdata: Path | None = None) -> Path:
    raw = local_appdata if local_appdata is not None else os.environ.get("LOCALAPPDATA", "")
    base = _local(Path(raw))
    target = _local(base / "AI-Coordinator" / "diagnostics-pc" / hashlib.sha256(scope.encode()).hexdigest()[:24])
    if any((p / ".git").exists() for p in (target, *target.parents)):
        raise ValueError("Les rapports PC ne peuvent pas être conservés dans un dépôt Git.")
    return target


def _report_text(value) -> str:
    return str(value)[:3000] if isinstance(value, (str, int, float)) else ""


def read_report(path: Path) -> dict:
    path = _local(path)
    match = REPORT.fullmatch(path.name)
    if not match or not path.is_file() or path.stat().st_size > MAX_REPORT:
        raise ValueError("Rapport de diagnostic absent ou non reconnu.")
    check = _local(path.with_name("synthese_" + match.group(1) + ".md"))
    if not check.is_file() or check.stat().st_size > MAX_REPORT:
        raise ValueError("Paire de rapports incomplète.")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or raw.get("version_schema") != "1.0":
        raise ValueError("Format de rapport PC Optimizer non pris en charge.")
    datetime.fromisoformat(raw["horodatage"])
    duration = raw.get("duree_s")
    if type(duration) not in (int, float) or not math.isfinite(duration) or duration < 0:
        raise ValueError("Durée de diagnostic non vérifiable.")
    domains, seen = [], set()
    for section in raw["domaines"]:
        key = section["domaine"]
        status = section["statut"]
        if key not in DOMAINS or key in seen or status not in STATUS:
            raise ValueError("Périmètre du rapport invalide.")
        seen.add(key)
        domains.append(dict(id=key, title=_report_text(section["libelle"]), status=status, reason=_report_text(section.get("raison"))))
    findings = []
    for item in raw["constats"]:
        if item["nature"] not in ("fait_mesure", "hypothese"):
            raise ValueError("Nature du constat non reconnue.")
        findings.append({name: _report_text(item.get(name)) for name in ("titre", "valeur", "nature", "recommandation", "source", "raisonnement")} |
                        {"notes": {name: _report_text(item.get("notes", {}).get(name)) for name in ("benefice", "risque", "difficulte", "reversibilite")}})
    blocked = [{name: _report_text(item.get(name)) for name in ("domaine", "donnee", "raison", "solution")}
               for item in raw["analyses_bloquees"]]
    return {"path": path, "date": raw["horodatage"], "duration": duration, "domains": domains,
            "findings": findings, "blocked": blocked, "measured": sum(d["status"] == "mesure" for d in domains),
            "partial": len(seen) != len(DOMAINS) or any(d["status"] != "mesure" for d in domains) or bool(blocked)}


def latest(scope: str, *, local_appdata: Path | None = None) -> dict | None:
    root = report_root(scope, local_appdata=local_appdata)
    if not root.is_dir():
        return None
    # An interrupted or malformed newer attempt is not shown as a successful fresh report.
    candidates = sorted(root.glob("*/diagnostic_*.json"), key=lambda path: path.parent.name, reverse=True)
    if not candidates:
        return None
    return read_report(candidates[0])


def summary(scope: str, *, local_appdata: Path | None = None) -> dict:
    """Only a bounded status for the project screen; never the PC data itself."""
    try:
        report = latest(scope, local_appdata=local_appdata)
    except (OSError, ValueError, TypeError, KeyError):
        return {"scope": scope, "available": False, "text": "Diagnostic PC : rapport local incomplet ou illisible."}
    if report is None:
        return {"scope": scope, "available": False, "text": "Diagnostic PC : aucune mesure enregistrée pour ce projet."}
    state = "partiel" if report["partial"] else "terminé"
    date = datetime.fromisoformat(report["date"]).strftime("%d/%m/%Y %H:%M")
    return {"scope": scope, "available": True, "partial": report["partial"], "text": f"Diagnostic PC {state} le {date} · {report['measured']}/{len(DOMAINS)} domaines mesurés · {len(report['findings'])} constats. Aucune modification."}


def run_diagnostic(folder: str | Path, scope: str, *, local_appdata: Path | None = None) -> dict:
    """Explicit action only, pinned source bytes and a private report directory."""
    if os.name != "nt":
        raise ValueError("PC Optimizer est qualifié uniquement sous Windows.")
    _, files = qualified_package(folder)
    base = report_root(scope, local_appdata=local_appdata)
    out = base / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8])
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="outil-", dir=base) as tmp:
        root = Path(tmp)
        for name, content in files.items():
            target = root / "pcoptimizer" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        # The isolated interpreter cannot load user site packages or arbitrary PYTHONPATH.
        bootstrap = "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('pcoptimizer',run_name='__main__')"
        env = {k: v for k, v in os.environ.items() if k.upper() in SAFE_ENV}
        try:
            result = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", bootstrap, str(root), "diagnostic", "--sortie", str(out)],
                                    cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                    timeout=1200, shell=False, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError("Le diagnostic n'a pas abouti. Aucun résultat frais validé.") from exc
        if result.returncode:
            raise ValueError("Le diagnostic a échoué. Aucun résultat frais validé.")
    reports = list(out.glob("diagnostic_*.json"))
    if len(reports) != 1:
        raise ValueError("Rapport de diagnostic manquant ou ambigu.")
    return read_report(reports[0])
