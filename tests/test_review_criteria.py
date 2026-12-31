"""Verification must cover the approved criteria, not their number or resemblance."""
from types import SimpleNamespace
import pytest
from orchestrator import Orchestrator


def sound(tmp_path, approved, reports):
    events = []
    chain = object.__new__(Orchestrator)
    chain._repo = lambda _: tmp_path
    chain.runs = SimpleNamespace(run=lambda _: {'tests': None, 'head_sha': 'head'}, event=lambda *args: events.append(args))
    review = dict(verdict='approved', summary='Relu', issues=[], criteria=reports)
    return chain._sound('run', review, {'acceptance': approved}), events


def met(text):
    return {'criterion': text, 'status': 'met', 'evidence': 'preuve'}


@pytest.mark.parametrize('reports', [
    [met('Exporter CSV'), met('Exporter CSV')],
    [met('Exporter CSV'), met('Un autre critère')],
])
def test_equal_number_of_review_entries_does_not_prove_all_criteria(tmp_path, reports):
    review, _ = sound(tmp_path, ['Exporter CSV', 'Conserver les accents'], reports)
    states = {c['criterion']: c['status'] for c in review['criteria']}
    assert states == {'Exporter CSV': 'met', 'Conserver les accents': 'unverified'}


@pytest.mark.parametrize('given,wanted', [
    ('Autoriser les accès externes', 'Ne pas autoriser les accès externes'),
    ('Conserver data.csv', 'Conserver Data.csv'),
])
def test_similar_or_case_sensitive_names_do_not_replace_exact_criterion(tmp_path, given, wanted):
    review, _ = sound(tmp_path, [given, wanted], [met(given)])
    assert [(c['criterion'], c['status']) for c in review['criteria']] == [
        (given, 'met'), (wanted, 'unverified')]


def test_an_invented_criterion_does_not_order_a_correction(tmp_path):
    review, events = sound(tmp_path, ['Exporter CSV'], [met('Exporter CSV'),
        {'criterion': 'Refondre tout le projet', 'status': 'unmet', 'evidence': 'Nouvelle idée'}])
    assert review['verdict'] == 'approved'
    assert review['criteria'] == [met('Exporter CSV')]
    assert review['criteria_unmatched'][0]['criterion'] == 'Refondre tout le projet'
    assert events


def test_conflicting_duplicates_cannot_mask_an_unmet_approved_criterion(tmp_path):
    review, _ = sound(tmp_path, ['Exporter CSV'], [met('Exporter CSV'),
        {'criterion': 'Exporter CSV', 'status': 'unmet', 'evidence': 'Fichier absent'}])
    assert review['verdict'] == 'changes'
    assert review['criteria'] == [{'criterion': 'Exporter CSV', 'status': 'unmet', 'evidence': 'Fichier absent'}]


def test_exact_whitespace_normalized_criterion_keeps_its_proof(tmp_path):
    review, _ = sound(tmp_path, ['Exporter CSV'], [met('  Exporter CSV ')])
    assert review['criteria'] == [met('Exporter CSV')]


def test_unverified_criteria_are_visible_without_inventing_a_paid_correction(world, monkeypatch):
    from pathlib import Path
    from test_orchestrator import Scripted, good
    def review(_):
        return {'verdict': 'approved', 'summary': 'Tout est validé', 'issues': [],
                'criteria': [met('Garder les accents'), met('Garder les accents')]}
    developer, reviewer = Scripted('dev', build=good), Scripted('reviewer', review=review)
    chain, run_id = world(developer, reviewer)
    monkeypatch.setattr(chain, '_readiness', lambda *args: [])
    monkeypatch.setattr(chain, '_verify', lambda *args: [dict(
        command='pytest', status='passed', output='1 passed in 0.02s', duration_s=0.02)])
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert run['corrections'] == 0 and developer.calls.count('write') == 1
    assert '1 critère(s) sans validation' in run['message']
    assert '1 critère(s) sans validation' in chain._step(run_id, 'review')['detail']['text']
    report = Path(run['report']).read_text(encoding='utf-8')
    assert 'add fonctionne' in report and 'Diagnostic des critères écartés' in report

@pytest.mark.parametrize('approved', [False, True])
def test_contradictory_criterion_requests_arbitration_only_if_approved(world, monkeypatch, approved):
    from test_orchestrator import Scripted, good

    criterion = 'La phrase compte 5 mots'
    evidence = 'elle en compte 6 selon l’exigence 2'

    def review(_):
        return {'verdict': 'approved', 'summary': 'Relu', 'issues': [],
                'criteria': [met('add fonctionne'),
                             {'criterion': criterion, 'status': 'contradictory', 'evidence': evidence}]}

    developer = Scripted('dev', build=good)
    chain, run_id = world(developer, Scripted('reviewer', review=review),
                          acceptance=['add fonctionne'] + ([criterion] if approved else []))
    # Simulate the already established test proof, not the review or delivery
    # decision; the Windows enclosure scenario is covered separately.
    monkeypatch.setattr(chain, '_readiness', lambda *args: [])
    monkeypatch.setattr(chain, '_verify', lambda *args: [dict(
        command='pytest', status='passed', output='1 passed in 0.02s', duration_s=0.02)])
    assert chain.execute(run_id) == ('attention' if approved else 'delivered')
    run = world.runs.run(run_id)
    assert run['corrections'] == 0 and developer.calls.count('write') == 1
    if approved:
        assert 'se contredit' in run['message'] and evidence in run['message']
        assert {'criterion': criterion, 'status': 'contradictory', 'evidence': evidence} in run['review']['criteria']
    else:
        assert run['review']['criteria'] == [met('add fonctionne')]
        assert run['review']['criteria_unmatched'] == [
            {'criterion': criterion, 'status': 'contradictory', 'evidence': evidence}]
        assert 'se contredit' not in run['message']
