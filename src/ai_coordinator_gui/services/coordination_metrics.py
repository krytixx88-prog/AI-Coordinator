"""Verified project progress metrics (UX/UI master spec: exact counts, no misleading global percentages)."""


def project_verified_progress(runs: list[dict]) -> dict:
    """Exact mission counts per project (UX/UI master spec: never emit a misleading global percentage)."""
    total = len(runs)
    if total == 0:
        return {
            "total": 0, "verified": 0, "with_reserves": 0,
            "active": 0, "blocked": 0,
            "label": "Aucune mission répertoriée",
        }
    verified = with_reserves = active = blocked = 0
    for r in runs:
        state = r.get("state", "")
        msg = (r.get("message") or "").lower()
        if state == "delivered":
            if "réserve" in msg or "reserve" in msg or "sans cette preuve" in msg:
                with_reserves += 1
            else:
                verified += 1
        elif state in ("running", "queued"):
            active += 1
        elif state in ("suspended", "attention"):
            blocked += 1
    parts = [f"{verified} prouvée(s) sur {total} répertoriée(s)"]
    if with_reserves:
        parts.append(f"{with_reserves} avec réserve")
    if active:
        parts.append(f"{active} en cours")
    if blocked:
        parts.append(f"{blocked} en attente")
    return {
        "total": total,
        "verified": verified,
        "with_reserves": with_reserves,
        "active": active,
        "blocked": blocked,
        "label": " · ".join(parts),
    }
