"""Per-task-kind evidence from the isolated agent qualification protocol."""

NATURES = {
    "lecture": "lecture",
    "cadrage": "cadrage",
    "developpement": "ecriture",
    "correction": "correction",
    "controle": "controle",
}


def qualification_par_nature(stages, *, reelle, mxc):
    """Only a checked, zero-cost live result inside MXC qualifies a task kind."""
    evidence = {}
    for stage, nature in NATURES.items():
        result = stages.get(stage, {})
        detail = result.get("detail")
        nested = detail if isinstance(detail, dict) else {}
        cost = result.get("cost", nested.get("cost"))
        validated = result.get("validated") is True
        zero_cost = isinstance(cost, (int, float)) and not isinstance(cost, bool) and cost == 0
        qualified = reelle is True and mxc is True and result.get("status") == "ok" and validated and zero_cost
        reasons = []
        if not reelle:
            reasons.append("aucun essai réel")
        if not mxc:
            reasons.append("enceinte MXC non confirmée")
        if result.get("status") != "ok":
            reasons.append("essai absent ou en échec")
        if not validated:
            reasons.append("contrôle du résultat non réussi")
        if not zero_cost:
            reasons.append("coût nul non confirmé")
        evidence[nature] = {
            "stage": stage,
            "qualified": qualified,
            "cost_zero_confirmed": zero_cost,
            "reason": "contrôle réussi sous MXC, coût nul confirmé" if qualified else "; ".join(reasons),
        }
    return evidence
