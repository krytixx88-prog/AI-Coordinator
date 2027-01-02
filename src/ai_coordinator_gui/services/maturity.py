"""Local documentary maturity evidence, without asserting live capability."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

_MATURITY_SOURCE = "docs/VALIDATION_V1.md"
_MATURITY_MAX_BYTES = 16_384
_MATURITY_MAX_ROWS = 16
_MONTHS = ("janvier", "février", "mars", "avril", "mai", "juin",
           "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def read_maturity_summary(resource):
    """Only the dated summary table in the application's existing validation document.

    The evidence is documentary history, never an attestation of the running
    executable. Its date is the date of the summary, not necessarily the test.
    No project, profile, Git command or model is consulted.
    """
    from ai_coordinator.executor.report import redact_secrets

    try:
        root = Path(resource).resolve()
        source = root / _MATURITY_SOURCE
        # The installed resource must not be a link into another project.
        if source.resolve(strict=True) != source or not source.is_file():
            return None
        with source.open("rb") as stream:
            raw = stream.read(_MATURITY_MAX_BYTES + 1)
        if len(raw) > _MATURITY_MAX_BYTES:
            raw = raw[:_MATURITY_MAX_BYTES].rsplit(b"\n", 1)[0]
        lines = raw.decode("utf-8-sig").splitlines()
        header = next((i for i, line in enumerate(lines)
                       if line.startswith("## Lire d'abord :")), None)
        if header is None:
            return None
        match = re.search(r"\((\d{1,2}) (" + "|".join(_MONTHS) + r") (20\d{2})\)\s*$", lines[header])
        if match is None:
            return None
        day, month, year = match.groups()
        date(int(year), _MONTHS.index(month) + 1, int(day))
        stamp = f"{day} {month} {year}"

        def cells(line):
            text = line.strip()
            if not (text.startswith("|") and text.endswith("|")):
                return None
            return [part.strip() for part in text[1:-1].split("|")]

        # A later table or a changed contract is not silently interpreted.
        table = None
        for i in range(header + 1, len(lines)):
            if lines[i].startswith("## "):
                break
            if lines[i].strip().startswith("|"):
                if cells(lines[i]) != ["Sujet", "Dernière preuve", "Limite"]:
                    return None
                table = i
                break
        if table is None or table + 2 >= len(lines):
            return None
        sep = cells(lines[table + 1])
        if sep is None or len(sep) != 3 or not all(re.fullmatch(r":?-{3,}:?", c) for c in sep):
            return None
        rows, seen = [], set()
        for i in range(table + 2, len(lines)):
            line = lines[i]
            if not line.strip():
                return (stamp, rows) if rows else None
            row = cells(line)
            if (row is None or len(row) != 3 or not all(row)
                    or len(rows) >= _MATURITY_MAX_ROWS or any(len(c) > 1600 for c in row)):
                return None
            subject, proof, limit = (redact_secrets(c).replace("`", "").replace("**", "") for c in row)
            if subject.casefold() in seen:
                return None
            seen.add(subject.casefold())
            rows.append((subject, proof, limit, i + 1))
    except (OSError, ValueError, UnicodeError):
        return None
    return None                             # no complete table in the bounded read
