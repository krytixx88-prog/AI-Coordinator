"""Generation de rapports JSON structures avec masquage des jetons eventuels."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import platform
import re
import socket
from typing import Any

from .state import atomic_write_json

_TOKEN_PATTERNS = (
    re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"(https?://)[^/@\s]+:[^/@\s]+@"),
    # Recognisable keys of other providers, and private keys.
    re.compile(r"\b(?:sk-(?:ant-|proj-|or-)?[A-Za-z0-9_-]{20,}|glpat-[A-Za-z0-9_-]{20,}|xox[abprs]-[A-Za-z0-9-]{10,}"
               r"|AKIA[0-9A-Z]{16}|AIza[A-Za-z0-9_-]{35}|hf_[A-Za-z0-9]{30,}|npm_[A-Za-z0-9]{36}|[rs]k_live_[A-Za-z0-9]{16,})"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S),
)


def redact_secrets(text: str) -> str:
    """Masque les cles reconnaissables et les identifiants HTTP : journaux, resultats et consignes envoyees aux IA."""
    out = text
    out = _TOKEN_PATTERNS[0].sub("[JETON_MASQUE]", out)
    out = _TOKEN_PATTERNS[1].sub("[JETON_MASQUE]", out)
    out = _TOKEN_PATTERNS[2].sub(r"\1[IDENTIFIANTS_MASQUES]@", out)
    for pattern in _TOKEN_PATTERNS[3:]:
        out = pattern.sub("[JETON_MASQUE]", out)
    return out


def tail_utf8(data: str, max_bytes: int) -> str:
    """Conserve la fin d'une sortie sans depasser max_bytes en UTF-8."""
    redacted = redact_secrets(data)
    encoded = redacted.encode("utf-8", errors="replace")
    if len(encoded) <= max_bytes:
        return redacted
    truncated = encoded[-max_bytes:].decode("utf-8", errors="ignore")
    return f"...[tronque a {max_bytes} octets]...\n{truncated}"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_environment_info() -> dict[str, str]:
    return {
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "hostname": socket.gethostname(),
    }


def write_report(reports_dir: Path, report: dict[str, Any]) -> Path:
    """Enregistre le rapport horodate et met a jour latest.json de maniere atomique."""
    target_dir = Path(reports_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    commit = report.get("tested_commit") or report.get("remote_commit") or report.get("previous_commit") or "unknown"
    short_sha = str(commit)[:12]
    status = str(report.get("status", "unknown"))
    run_id = str(report.get("run_id", "0"))[:8]
    filename = f"{ts}_{short_sha}_{status}_{run_id}.json"
    report_path = target_dir / filename
    atomic_write_json(report_path, report)
    atomic_write_json(target_dir / "latest.json", report)
    return report_path
