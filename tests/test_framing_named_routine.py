"""Do not require an architectural choice to perform an explicitly requested ordinary fix."""
from test_framing_chain_contract import IDEA, _frame
from test_framing_chain_scope import _current

BAD = 'Voie | Calculer le total | Conserver | Correction attendue | Retenue | S1 indique le calcul | justification incorrecte'
LOT = 'Corriger le calcul dans a.py pour appliquer le résultat attendu sans modifier les tests existants.'


def routine(p):
    _current(p)
    p.update(lots=[LOT], etapes=['1 | standard | 1 | a.py | T1'], critique=[BAD])


def test_exact_ordinary_correction_needs_no_advisory_comparison_or_extra_plan(tmp_path):
    payload, (rules, _) = _frame(tmp_path, routine)
    assert 'Only for a structural choice or blockage' not in rules
    assert payload['questions'] == []
    assert payload['etapes'] == ['1 | standard | a.py | -']
    assert any('non concluante' in note for note in payload['assumptions'])


def test_real_question_is_not_removed(tmp_path):
    def uncertain(p):
        routine(p)
        p['questions'] = ['Quel comportement voulez-vous pour une valeur absente ?']
    payload, _ = _frame(tmp_path, uncertain)
    assert 'Quel comportement voulez-vous pour une valeur absente ?' in payload['questions']


def test_structural_request_does_not_get_routine_exception(tmp_path):
    payload, (rules, _) = _frame(tmp_path, routine, idea=IDEA.replace('corriger a.py', 'restructurer architecture de a.py'))
    assert 'Only for a structural choice or blockage' in rules
    assert not payload['questions'] and any('Comparaison' in gap for gap in payload['missing_sources'])


def test_malformed_step_cannot_hide_a_future_file(tmp_path):
    def wrong(p):
        routine(p)
        p['etapes'] = ['1 | standard | 1 | b.py | T1']
    payload, _ = _frame(tmp_path, wrong)
    assert not payload['lots'] and not payload['etapes']


def test_complex_level_is_not_lowered(tmp_path):
    def complex_plan(p):
        routine(p)
        p['etapes'] = ['1 | complex | 1 | a.py | T1']
    payload, _ = _frame(tmp_path, complex_plan)
    assert not payload['etapes'] or 'complex' in payload['etapes'][0]
    assert any('Comparaison' in gap for gap in payload['missing_sources'])
