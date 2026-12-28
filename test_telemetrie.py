"""Telemetry stays local, bounded and silent, and finds a mission that worked outside any step."""
import json
import time
from uuid import uuid4

import telemetrie
from orchestrator import RunStore


def test_the_journal_is_bounded_and_keeps_no_personal_data(tmp_path, monkeypatch):
    monkeypatch.setattr(telemetrie, 'FILE_BYTES', 2000)
    log = telemetrie.Journal(tmp_path)
    log.note('demarrage', version='1')
    for n in range(300):
        log.note('erreur', message=f'{telemetrie.Path.home()}\\projet a.b@exemple.fr ghp_' + 'a' * 36, n=n)
        if n % 50 == 0:
            time.sleep(0.05)
    log.close()
    files = list(tmp_path.glob('journal*.jsonl'))
    text = ''.join(f.read_text(encoding='utf-8') for f in files)
    assert len(files) <= telemetrie.FILES and all(f.stat().st_size < 3000 for f in files)
    assert 'exemple.fr' not in text and 'ghp_' not in text and str(telemetrie.Path.home()) not in text
    assert telemetrie.journal(tmp_path)[-1]['n'] == 299


def test_a_full_queue_never_waits(tmp_path, monkeypatch):
    monkeypatch.setattr(telemetrie.Journal, '_write', lambda self: None)
    log, began = telemetrie.Journal(tmp_path), time.monotonic()
    for _ in range(5000):
        log.note('x')
    assert log.lost == 5000 - telemetrie.WAITING and time.monotonic() - began < 1


def mission(store, framing, **values):
    run = uuid4().hex
    store.create({'id': run, 'state': 'running', 'message': '', 'created_at': time.time(), 'project_id': 'p', 'framing_id': framing, 'title': 'Titre privé', 'root': 'C:/x', 'base_branch': 'main',
                        'base_sha': 'a' * 40, 'head_sha': 'a' * 40, 'branch': 'b', 'commands': '[]', 'tools': None},
                       [{'kind': 'baseline', 'title': 'Tests', 'position': 0}, {'kind': 'development', 'title': 'Secret du client', 'lot': 0, 'position': 1}])
    store.update_run(run, **values)
    return run


def test_the_mission_stuck_without_a_step_is_found_and_reported_once(tmp_path):
    store = RunStore(tmp_path / 'missions.db')
    stuck = mission(store, 'f1', state='suspended', active_s=738.0, message='Les tests échouaient déjà.')
    good = mission(store, 'f2', state='delivered', active_s=90.0)
    store.update_step(store.steps(good)[0]['id'], duration_s=85.0, state='completed')
    store.event(stuck, 'Secret du client : confié à Claude')
    paths = telemetrie.review(tmp_path)
    assert [p.stem for p in paths] == [f'mission-{stuck[:8]}'] and telemetrie.review(tmp_path) == []
    data = json.loads(paths[0].with_suffix('.json').read_text(encoding='utf-8'))
    assert [a['code'] for a in data['anomalies']] == ['travail_hors_etape', 'suspendue_sans_reprise']
    assert data['hors_etape_s'] == 738 and 'client' not in json.dumps(data) and 'privé' not in json.dumps(data)


def test_versions_are_compared_only_with_enough_missions(tmp_path):
    store = RunStore(tmp_path / 'missions.db')
    log = telemetrie.Journal(tmp_path / 'telemetrie')
    for version in ('1.0', '2.0'):
        log.note('demarrage', version=version)
        time.sleep(0.03)
        for n in range(3):
            mission(store, version + str(n), state='delivered', active_s=100.0 if version == '1.0' else 10.0)
        time.sleep(0.03)
        said = telemetrie.compare(tmp_path)['conclusion']
        assert 'Une seule version' in said if version == '1.0' else 'hors_etape_s : 100.0 → 10.0' in said
    log.close()


def test_time_and_tokens_are_told_step_by_step_and_unknown_stays_unknown(tmp_path):
    store = RunStore(tmp_path / 'missions.db')
    run_id = mission(store, 'f1', state='delivered', active_s=90.0)
    step = store.steps(run_id)[0]
    store.update_step(step['id'], duration_s=90.0, state='completed')
    store.add_call(run_id, step['id'], 'a', 'm', 2, 9.0, 100, 40, 'ok', 300)
    read = lambda: {c['etape']: c for c in telemetrie.report(tmp_path, run_id)['couts']}[step['kind']]
    assert (read()['part'], read()['appels'], read()['jetons_lus'], read()['jetons_produits']) == (100, 1, 300, 40)
    store.add_call(run_id, step['id'], 'b', 'm', 2, 9.0, 100, None, 'ok', 5)
    assert read()['jetons_produits'] is None and read()['jetons_lus'] == 305
    text = telemetrie.write(tmp_path, run_id).read_text(encoding='utf-8')
    assert '## Temps et jetons par étape' in text and 'non communiqué' in text


def test_accepted_missions_are_summed_by_kind_free_agents_included_and_unknown_kept(tmp_path):
    """Exigence 6 : a free call counts with its tokens and no spending; a token count not given stays None."""
    store = RunStore(tmp_path / 'missions.db')
    accepted, refused = mission(store, 'f1', state='delivered', active_s=90.0), mission(store, 'f2', state='delivered', active_s=50.0)
    for run_id, seconds in ((accepted, 30.0), (refused, 500.0)):
        for step in store.steps(run_id):
            store.update_step(step['id'], duration_s=seconds, state='completed')
    development = store.steps(accepted)[1]
    store.add_call(accepted, development['id'], 'gratuite', 'm-free', 1, 9.0, 100, 40, 'ok', 300)
    store.add_spent(accepted, 'Gratuite', 0.0, development['id'])
    store.add_call(accepted, development['id'], 'payante', 'm', 2, 9.0, 100, 60, 'ok', 700)
    store.add_spent(accepted, 'Payante', 0.25, development['id'])
    store.add_call(refused, store.steps(refused)[1]['id'], 'payante', 'm', 2, 9.0, 100, 999, 'ok', 999)
    store.add_spent(refused, 'Payante', 3.0, store.steps(refused)[1]['id'])
    found = telemetrie.accepted_costs(store.path, [accepted])
    kinds = {c['etape']: c for c in found['etapes']}
    assert (found['missions'], found['absentes'], found['euros'], found['euros_inconnus']) == (1, 0, 0.25, [])
    assert kinds['development'] == {'etape': 'development', 'missions': 1, 'duree_s': 30.0, 'appels': 2, 'jetons_lus': 1000, 'jetons_produits': 100,
                                    'euros': 0.25, 'euros_inconnu': False}
    assert kinds['baseline']['appels'] == 0 and kinds['baseline']['duree_s'] == 30.0
    assert (kinds['baseline']['euros'], kinds['baseline']['euros_inconnu']) == (0.0, False)
    # An agent that did not give its tokens or its cost: unknown, never zero.
    store.add_call(accepted, development['id'], 'muette', 'm', 1, 9.0, 100, None, 'ok', None)
    store.add_spent(accepted, 'Muette', None, development['id'])
    found = telemetrie.accepted_costs(store.path, [accepted, 'disparue'])
    development = {c['etape']: c for c in found['etapes']}['development']
    assert (development['appels'], development['jetons_lus'], development['jetons_produits']) == (3, None, None)
    assert (development['euros'], development['euros_inconnu']) == (0.25, True)      # the known part, said as such
    assert found['euros_inconnus'] == ['Muette'] and found['absentes'] == 1 and found['missions'] == 1
    assert telemetrie.accepted_costs(store.path, []) == {'missions': 0, 'absentes': 0, 'etapes': [], 'euros': 0.0, 'euros_inconnus': []}


def test_euros_are_given_by_kind_of_step_and_an_older_mission_stays_unknown(tmp_path):
    """Exigence 6 : 0,25 € of work and 0,10 € of checks are two amounts, not one total of 0,35 €."""
    store = RunStore(tmp_path / 'missions.db')
    run_id, older = mission(store, 'f1', state='delivered'), mission(store, 'f2', state='delivered')
    baseline, development = store.steps(run_id)
    store.add_call(run_id, development['id'], 'payante', 'm', 2, 9.0, 100, 60, 'ok', 700)
    store.add_spent(run_id, 'Payante', 0.25, development['id'])
    store.add_call(run_id, baseline['id'], 'payante', 'm', 2, 9.0, 100, 10, 'ok', 100)
    store.add_spent(run_id, 'Payante', 0.10, baseline['id'])
    kinds = {c['etape']: c for c in telemetrie.accepted_costs(store.path, [run_id])['etapes']}
    assert {k: (c['euros'], c['euros_inconnu']) for k, c in kinds.items()} == {'baseline': (0.1, False), 'development': (0.25, False)}
    # Spending recorded by mission only, as an earlier version did: its steps' euros are unknown, its total stays known.
    store.add_call(older, store.steps(older)[1]['id'], 'payante', 'm', 2, 9.0, 100, 10, 'ok', 100)
    store.add_spent(older, 'Payante', 0.40)
    found = telemetrie.accepted_costs(store.path, [run_id, older])
    kinds = {c['etape']: c for c in found['etapes']}
    assert (kinds['development']['euros'], kinds['development']['euros_inconnu']) == (0.25, True)
    assert (kinds['baseline']['euros'], kinds['baseline']['euros_inconnu']) == (0.1, False)
    assert found['euros'] == 0.75 and found['euros_inconnus'] == []


def test_a_step_without_its_own_amount_stays_unknown_even_when_another_step_of_its_mission_has_one(tmp_path):
    """Contrôle 2 : known by step, never by mission. 0,40 € recorded by mission only, 0,25 € with its step."""
    store = RunStore(tmp_path / 'missions.db')
    run_id = mission(store, 'f1', state='delivered')
    baseline, development = store.steps(run_id)
    store.add_call(run_id, baseline['id'], 'payante', 'm', 2, 9.0, 100, 10, 'ok', 100)
    store.add_spent(run_id, 'Payante', 0.40)
    store.add_call(run_id, development['id'], 'payante', 'm', 2, 9.0, 100, 60, 'ok', 700)
    store.add_spent(run_id, 'Payante', 0.25, development['id'])
    found = telemetrie.accepted_costs(store.path, [run_id])
    kinds = {c['etape']: c for c in found['etapes']}
    assert (kinds['baseline']['euros'], kinds['baseline']['euros_inconnu']) == (0.0, True)       # never « 0,00 € »
    assert (kinds['development']['euros'], kinds['development']['euros_inconnu']) == (0.25, False)
    assert (found['euros'], found['euros_inconnus']) == (0.65, [])      # the mission's total stays known


def test_small_amounts_by_step_are_rounded_once_not_per_mission(tmp_path):
    store = RunStore(tmp_path / 'missions.db')
    ids = [mission(store, f'f{n}', state='delivered') for n in range(3)]
    for run_id in ids:
        development = store.steps(run_id)[1]
        store.add_call(run_id, development['id'], 'payante', 'm', 2, 9.0, 100, 10, 'ok', 100)
        store.add_spent(run_id, 'Payante', 0.004, development['id'])
    found = telemetrie.accepted_costs(store.path, ids)
    development = {c['etape']: c for c in found['etapes']}['development']
    assert (development['euros'], development['euros_inconnu'], found['euros']) == (0.01, False, 0.01)


def test_the_comparison_counts_calls_and_tokens_over_the_same_work(tmp_path):
    """Tokens included the framing and calls did not: the audit of 26 December 2026 found it by reading."""
    store = RunStore(tmp_path / 'missions.db')
    run_id = mission(store, 'f1', state='delivered', active_s=90.0)
    step = store.steps(run_id)[0]
    store.update_step(step['id'], state='completed')
    store.add_call(run_id, step['id'], 'a', 'm', 2, 9.0, 100, 40, 'ok', 300)
    with store.transaction() as db:
        db.execute("INSERT INTO steps(run_id,position,kind,title,state) VALUES(?,9,'framing','Cadrage','completed')", (run_id,))
    seen = lambda: next(iter(telemetrie.compare(tmp_path)['versions'].values()))
    assert (seen()['appels'], seen()['jetons_lus'], seen()['jetons_produits']) == (None, None, None)      # its framing was not recorded: unknown
    with store.transaction() as db:
        db.execute("INSERT INTO framing_calls(framing_id,at,agent,model,duration_s,sent_chars,tokens_in,tokens_out) VALUES('f1',1,'a','m',1,1,700,60)")
    assert (seen()['appels'], seen()['jetons_lus'], seen()['jetons_produits']) == (2, 1000, 100)
