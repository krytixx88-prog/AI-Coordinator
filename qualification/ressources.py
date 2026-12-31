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

def qualification_controle_borne(results, *, reelle, mxc, model, digest):
    """Credit only paired genuine controls, not syntactic refusals or basic-stage success."""
    expected = {(name, variant) for name in ('libelle', 'dernier_indice', 'intervalle')
                for variant in ('correct', 'defect')}
    if reelle is not True or mxc is not True or not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
        return {'qualified': False, 'reason': 'Essai réel MXC et empreinte exacte requis.'}
    pairs = [(r.get('name'), r.get('variant')) for r in results]
    if len(pairs) != len(expected) or set(pairs) != expected:
        return {'qualified': False, 'reason': 'Corpus apparié incomplet ou dupliqué.'}
    passed = 0
    for r in results:
        correct = r['variant'] == 'correct'
        verified = (r.get('public_before') == 1 and r.get('public_after') == 0
                    and r.get('oracle_code') == (0 if correct else 1)
                    and r.get('model') == model and r.get('model_digest') == digest
                    and type(r.get('cost')) in (int, float) and r['cost'] == 0
                    and 'error' not in r and r.get('approved') is correct
                    and (correct or r.get('detected') is True))
        passed += bool(verified)
    return {'qualified': passed == len(expected), 'passed': passed, 'total': len(expected),
            'reason': 'Banc borné réussi, pas une qualification avancée.' if passed == len(expected)
                      else 'Contrôle borné non qualifié ; erreurs, omissions ou refus non démontrés.'}
