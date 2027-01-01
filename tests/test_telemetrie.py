"""Telemetry stays local, bounded and silent, and finds a mission that worked outside any step."""
import json
import subprocess
import time
from copy import deepcopy
from uuid import uuid4

import pytest

from orchestrator import Orchestrator, RunStore, check_facts  # agents adds executor/src before importing telemetrie
import orchestrator
import telemetrie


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


# Words written by Orchestrator._failures (orchestrator.py:3501) and _cause: frozen here, a change of wording would mute the lessons.
FAIL = 'python -m pytest échoue. Nouveaux échecs : tests/test_a.py::test_x, tests/test_b.py::test_y.'
DAY = 86400.0


def ended(when, findings=None, project='p', state='delivered', proven=False):
    """A finished mission and its steps, as RunStore gives them; ``findings`` : what its correction was sent."""
    run = {'id': uuid4().hex, 'project_id': project, 'state': state, 'created_at': when - 60, 'finished_at': when, 'head_sha': 'h' * 40,
           'review': {'verdict': 'approved' if proven else 'changes', 'commit': 'h' * 40}}
    steps = [{'kind': 'development', 'detail': None}]
    if findings is not None:
        steps.append({'kind': 'correction', 'detail': {'defauts': [{'correction': 1, 'constats': findings}]}})
    return run, steps


def learned(missions, project='p', removed=()):
    found = telemetrie.lessons(project, [r for r, _ in missions], {r['id']: s for r, s in missions}, removed)
    return found, {lesson['cle']: lesson for lesson in found['lecons']}


def test_a_test_failing_in_two_missions_becomes_a_lesson_with_its_origin_read_from_the_real_store(tmp_path):
    store, ids = RunStore(tmp_path / 'missions.db'), []
    for n, proven in enumerate((True, False)):
        run_id = mission(store, f'f{n}', state='delivered', finished_at=1_800_000_000 + n * DAY,
                         review={'verdict': 'approved' if proven else 'changes', 'commit': 'a' * 40})
        store.update_step(store.steps(run_id)[1]['id'], kind='correction',
                          detail={'defauts': [{'correction': 1, 'constats': [FAIL, 'src/app.py : la date est fausse']}]})
        ids.append(run_id)
    runs = store.runs('p')
    found, by_key = learned([(r, store.steps(r['id'])) for r in runs])
    lesson = by_key['test:tests/test_a.py::test_x']
    assert lesson['etat'] == 'actif' and lesson['missions'] == 2 and lesson['provenance'] == [ids[1][:8], ids[0][:8]]
    assert lesson['derniere'] == 1_800_000_000 + DAY and lesson['derniere_le'] == telemetrie.datetime.fromtimestamp(1_800_000_000 + DAY).date().isoformat()
    assert (lesson['eprouvees'], lesson['non_eprouvees']) == (1, 1)
    assert lesson['texte'] == ('Le test tests/test_a.py::test_x a échoué pendant une correction dans 2 missions ; '
                               'correction éprouvée dans 1, non dans 1.')
    assert {'test:tests/test_b.py::test_y', 'fichier:src/app.py', 'cause:tests', 'cause:contrôle'} <= set(by_key)
    assert 'date est fausse' not in json.dumps(found, ensure_ascii=False) and found['illisibles'] == 0


def test_seen_in_one_mission_it_stays_an_observation(tmp_path):
    _, by_key = learned([ended(1_800_000_000, [FAIL]), ended(1_800_000_100, ['Critère non atteint : Import complet'])])
    assert {k: v['etat'] for k, v in by_key.items() if k.startswith('test:')} == {
        'test:tests/test_a.py::test_x': 'observation', 'test:tests/test_b.py::test_y': 'observation'}
    assert by_key['cause:critère']['etat'] == 'observation' and 'Import complet' not in json.dumps(by_key, ensure_ascii=False)


def test_missions_of_another_project_change_neither_the_count_nor_the_list():
    mine = [ended(1_800_000_000, [FAIL, 'a.py : x']), ended(1_800_000_100, [FAIL])]
    others = [ended(1_800_000_200 + n, [FAIL, 'a.py : x'], project='autre') for n in range(3)]
    alone, with_others = learned(mine)[0], learned(mine + others)[0]
    assert alone == with_others and alone['missions'] == 2
    assert learned(mine + others)[1]['fichier:a.py']['etat'] == 'observation'


def test_a_lesson_older_than_the_last_ten_missions_is_old_and_only_finished_missions_count():
    old = [ended(1_000 + n, [FAIL]) for n in range(2)]
    later = [ended(10_000 + n, []) for n in range(telemetrie.LESSONS_RECENT)]
    running = ended(20_000, [FAIL], state='running')
    _, by_key = learned(old + later + [running])
    assert by_key['test:tests/test_a.py::test_x']['etat'] == 'ancien' and by_key['test:tests/test_a.py::test_x']['missions'] == 2
    _, by_key = learned(old + later[1:])
    assert by_key['test:tests/test_a.py::test_x']['etat'] == 'actif'


def test_at_most_eight_lessons_are_active_the_most_frequent_then_the_latest_first():
    names = [f't{n}' for n in range(12)]
    missions = [ended(1_000 + n, [f'pytest échoue. Nouveaux échecs : {", ".join(names[:n + 2])}.']) for n in range(10)]
    found, _ = learned(missions)
    active = [lesson['cle'] for lesson in found['lecons'] if lesson['etat'] == 'actif']
    assert len(active) == telemetrie.LESSONS_SENT == len(set(active))
    assert active[:3] == ['cause:tests', 'test:t0', 'test:t1'] and 'test:t11' not in active


def test_a_cut_list_of_failures_keeps_only_whole_names():
    cut = 'pytest échoue. Nouveaux échecs : t_a, t_b,\n[… 300 caractères non repris]'
    _, by_key = learned([ended(1_000, [cut]), ended(2_000, [cut])])
    assert {k for k in by_key if k.startswith('test:')} == {'test:t_a', 'test:t_b'}


def test_a_comma_inside_the_parameters_of_a_test_never_makes_a_name_of_its_own():
    said = lambda p: f'pytest échoue. Nouveaux échecs : tests/test_a.py::test_x[{p}], t_b.'
    _, by_key = learned([ended(1_000, [said('1, 2')]), ended(2_000, [said('1, 3')])])
    assert {k: v['etat'] for k, v in by_key.items() if k.startswith('test:')} == {
        'test:tests/test_a.py::test_x[1, 2]': 'observation', 'test:tests/test_a.py::test_x[1, 3]': 'observation',
        'test:t_b': 'actif'}
    cut = 'pytest échoue. Nouveaux échecs : t_a, tests/test_a.py::test_x[1,\n[… 300 caractères non repris]'
    _, by_key = learned([ended(1_000, [cut]), ended(2_000, [cut])])
    assert {k for k in by_key if k.startswith('test:')} == {'test:t_a'}      # un nom coupé dans ses paramètres n'est pas repris


@pytest.mark.parametrize('param', ['(', ')', '[', '(]', '1, (2', 'a)) b'])
def test_a_literal_bracket_inside_the_parameters_never_hides_this_name_or_the_next_ones(param):
    said = f'pytest échoue. Nouveaux échecs : t.py::test_symbole[{param}], t.py::test_ok.'
    _, by_key = learned([ended(1_000, [said]), ended(2_000, [said])])
    assert {k: v['etat'] for k, v in by_key.items() if k.startswith('test:')} == {
        f'test:t.py::test_symbole[{param}]': 'actif', 'test:t.py::test_ok': 'actif'}


def test_a_choice_of_removals_reads_nothing_again_and_leaves_what_was_read_untouched():
    missions = [ended(1_000, [FAIL]), ended(2_000, [FAIL])]
    found = telemetrie.lesson_findings('p', [r for r, _ in missions], {r['id']: s for r, s in missions})
    before = json.dumps(found, sort_keys=True)
    key = 'test:tests/test_a.py::test_x'
    removed = {x['cle']: x['etat'] for x in telemetrie.lessons_chosen(found, {key})['lecons']}
    assert removed[key] == 'retiré' and json.dumps(found, sort_keys=True) == before
    assert telemetrie.lessons_chosen(found) == learned(missions)[0]


def test_missions_without_defects_or_with_damaged_ones_teach_nothing_and_say_so():
    earlier = [ended(1_000 + n) for n in range(3)]
    for run, steps in earlier:
        steps.append({'kind': 'correction', 'detail': {'note': 'version antérieure'}})
    damaged = ended(5_000)
    damaged[1].append({'kind': 'correction', 'detail': '{abîmé'})
    found, by_key = learned([*earlier, damaged])
    assert by_key == {} and found['missions'] == 4 and found['illisibles'] == 1
    assert telemetrie.lessons('p', [], {}) == {'lecons': [], 'missions': 0, 'illisibles': 0}


def test_removing_a_lesson_is_kept_apart_repeated_safely_and_undone(tmp_path):
    store = RunStore(tmp_path / 'missions.db')
    mission(store, 'f1', state='delivered')
    before = (tmp_path / 'missions.db').read_bytes()
    missions = [ended(1_000, [FAIL]), ended(2_000, [FAIL])]
    key = 'test:tests/test_a.py::test_x'
    assert telemetrie.removed_lessons(tmp_path, 'p') == set()
    assert telemetrie.set_lesson_removed(tmp_path, 'p', key) == {key} == telemetrie.set_lesson_removed(tmp_path, 'p', key)
    telemetrie.set_lesson_removed(tmp_path, 'autre', 'cause:tests')
    assert learned(missions, removed=telemetrie.removed_lessons(tmp_path, 'p'))[1][key]['etat'] == 'retiré'
    assert telemetrie.set_lesson_removed(tmp_path, 'p', key, removed=False) == set()
    assert learned(missions, removed=telemetrie.removed_lessons(tmp_path, 'p'))[1][key]['etat'] == 'actif'
    saved = json.loads((tmp_path / 'telemetrie' / telemetrie.REMOVED).read_text(encoding='utf-8'))
    assert saved == {'autre': ['cause:tests']} and (tmp_path / 'missions.db').read_bytes() == before
    assert [p.name for p in (tmp_path / 'telemetrie').iterdir()] == [telemetrie.REMOVED]      # no temporary file left


def test_a_damaged_file_of_removals_is_never_taken_for_none_and_never_overwritten(tmp_path):
    path = tmp_path / 'telemetrie' / telemetrie.REMOVED
    path.parent.mkdir()
    path.write_text('{"p": ["test:a"', encoding='utf-8')
    for action in (lambda: telemetrie.removed_lessons(tmp_path, 'p'), lambda: telemetrie.set_lesson_removed(tmp_path, 'p', 'test:b')):
        try:
            action()
            raise AssertionError('un fichier abîmé a été pris pour une absence de retrait')
        except ValueError as error:
            assert 'illisible' in str(error)
    assert path.read_text(encoding='utf-8') == '{"p": ["test:a"'
    try:
        telemetrie.set_lesson_removed(tmp_path, 'p', 'sans genre')
        raise AssertionError('une clé sans genre a été enregistrée')
    except ValueError:
        pass


def test_lessons_need_no_ai_git_or_network_and_their_key_follows_the_finished_missions(monkeypatch):
    import socket
    import subprocess

    def forbidden(*_, **__):
        raise AssertionError('appel extérieur pendant le calcul des enseignements')
    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    monkeypatch.setattr(socket, 'socket', forbidden)
    missions = [ended(1_000, [FAIL]), ended(2_000, [FAIL])]
    assert learned(missions)[1]['test:tests/test_a.py::test_x']['etat'] == 'actif'
    runs = [r for r, _ in missions]
    key = telemetrie.lessons_key('p', runs)
    assert telemetrie.lessons_key('p', [*runs, ended(3_000, project='autre')[0], ended(3_000, state='running')[0]]) == key
    assert telemetrie.lessons_key('p', [*runs, ended(3_000)[0]]) != key
    runs[0]['review'] = {'verdict': 'approved', 'commit': 'h' * 40}
    assert telemetrie.lessons_key('p', runs) != key      # a proof given later changes what is told


def test_a_parameter_holding_a_list_never_gives_a_false_test_name():
    assert telemetrie._names('t.py::test_x[[1], 2], t.py::test_ok') == ['t.py::test_x[[1], 2]', 't.py::test_ok']
    assert telemetrie._names('t.py::test_x[(], t.py::test_ok, t.py::test_y[[1], ') == ['t.py::test_x[(]', 't.py::test_ok']


def test_findings_that_are_not_a_list_are_told_and_a_missing_version_proves_nothing():
    runs = [{'id': i, 'project_id': 'p', 'state': 'delivered', 'finished_at': n, 'review': {'verdict': 'approved'}}
            for n, i in enumerate('ab', 1)]
    step = lambda said: [{'kind': 'correction', 'detail': {'defauts': [{'constats': said}]}}]
    read = telemetrie.lessons('p', runs, {i: step('abc') for i in 'ab'})
    assert read['lecons'] == [] and read['illisibles'] == 2
    read = telemetrie.lessons('p', runs, {i: step(['a.py : défaut']) for i in 'ab'})
    assert read['lecons'] and all(r['eprouvees'] == 0 for r in read['lecons'])


def checked(name, passed=False):
    argv = ['python', '-m', 'pytest', '-q', name]
    return {'command': ' '.join(argv), 'argv': argv, 'status': 'passed', 'output': '1 passed in 0.1s'} if passed else {
        'command': ' '.join(argv), 'argv': argv, 'status': 'failed', 'failed': [name], 'nouveaux': [name]}


def rounds(*results):
    """Checks before each recorded correction, then the current verification."""
    history = [{'correction': n, 'avant': str(n), 'apres': str(n + 1), 'fichiers': ['calc.py'], 'constats': [],
                'resultats': [check_facts(r) for r in checks]} for n, checks in enumerate(results[:-1], 1)]
    head = str(len(results))
    return ({'id': 'mission', 'head_sha': head, 'tests': {'commit': head, 'results': results[-1]}},
            [{'kind': 'correction', 'detail': {'defauts': history}}])


def test_replaying_a_mission_reuses_the_reading_without_an_agent_or_a_second_gap(tmp_path, monkeypatch):
    def forbidden(*_, **__):
        raise AssertionError('appel IA pendant la lecture')

    monkeypatch.setattr(Orchestrator, '_ask', forbidden)
    store = RunStore(tmp_path / 'missions.db')
    engine = Orchestrator(None, store, None, tmp_path)
    run, steps = rounds([checked('t.py::test_a')], [checked('t.py::test_a')])
    control = {'commit': '2', 'agent': 'a', 'constats': [
        {'file': 'src\\a.py', 'description': 'X', 'severity': 'blocking'},
        {'file': 'src/a.py', 'description': 'Y', 'severity': 'blocking'},
        {'description': 'Critère non atteint : Date exacte', 'severity': 'blocking'}]}
    review = {'commit': '2', 'verdict': 'changes', 'criteria': [{'criterion': 'Date  exacte', 'status': 'unmet'}]}
    run_id = mission(store, 'f', head_sha='2', tests=run['tests'], controls=[control], review=review)
    step = store.steps(run_id)[1]
    store.update_step(step['id'], **steps[0])
    first = engine.gaps(store.run(run_id))
    hits = telemetrie._gaps.cache_info().hits
    again = engine.gaps(store.run(run_id))
    assert first == again and telemetrie._gaps.cache_info().hits > hits
    again['ecarts'].clear()
    assert engine.gaps(store.run(run_id)) == first
    steps[0]['detail']['defauts'] *= 2
    store.update_step(step['id'], **steps[0])
    run['tests']['results'] *= 2
    store.update_run(run_id, tests=run['tests'], controls=[control, control])
    assert engine.gaps(store.run(run_id)) == first
    assert len({r['id'] for r in first['ecarts']}) == 4
    assert all(r['etat'] == 'ouvert' and r['preuve']['commit'] == '2' for r in first['ecarts'])
    store.update_run(run_id, tests={'commit': '2', 'results': [checked('t.py::test_a', True)]})
    assert next(r for r in engine.gaps(store.run(run_id))['ecarts'] if r['genre'] == 'test')['etat'] == 'corrigé'


def test_one_project_gap_follows_an_omission_its_attachments_and_an_interrupted_reading():
    import exigences
    import method

    text = 'Date exacte'
    e, = exigences.enonces('EXIGENCES.md', text, 'exigences')
    items = method.reference([{'id': 'f', 'decision': 'approved', 'decided_at': '1', 'payload': {'method': [
        'route | ajouter | ici | Préparer', 'route | ajouter | ici | Date priorité 2 dépend de M1']}}])
    runs = [{'id': 'r', 'project_id': 'p', 'framing_id': 'f'}, {'id': 'autre', 'project_id': 'p', 'framing_id': 'g'}]
    covered = exigences.couverture([e], {}, items, preuve=lambda _: {})
    first = telemetrie.requirement_gaps('p', covered, items, runs, ())
    row, = first['ecarts']
    assert row['cause'] == 'rattachement manquant' and row['prise_en_charge'] == 'reprise' and row['criteres']
    assert row['mission'] is None and row['etat'] == 'ouvert'
    assert telemetrie.requirement_gaps('p', covered, items, runs[::-1], ()) == first
    assert telemetrie.requirement_gaps('q', covered, items, [], ())['ecarts'][0]['id'] != row['id']

    d = e | {'etat': 'reprise', 'cible': 'M2', 'aussi': ['M1', 'M2']}
    attached, current = exigences.attachees([('f', {e['cle']: d})], items)
    for item in items:
        item['enonces'] = attached[item['id']]
    covered = exigences.couverture([e], current, items, preuve=lambda _: {})
    project = telemetrie.requirement_gaps('p', covered, items, runs, ())
    linked, = project['ecarts']
    assert linked['id'] == row['id'] and linked['etat'] == 'inconnu' and linked['preuve'] is None
    assert linked['priorite'] == 2 and linked['dependances'] == ['M1'] and linked['elements'] == ['M2', 'M1']
    assert telemetrie.gaps(runs[0], [], requirements=project)['ecarts'] == [linked]
    assert not telemetrie.gaps(runs[1], [], requirements=project)['ecarts']
    partial = telemetrie.requirement_gaps('p', None, items, runs, None)
    left, = partial['ecarts']
    assert partial['illisibles'] and left['id'] == row['id'] and left['cause'] == 'source indisponible'
    assert telemetrie.requirement_gaps('p', covered, items, runs, ()) == project


def test_correction_and_its_proof_are_saved_together_or_not_at_all(tmp_path):
    store = RunStore(tmp_path / 'missions.db')
    ident = mission(store, 'f', head_sha='avant')
    step = store.steps(ident)[1]
    with pytest.raises(ValueError, match='correction introuvable'):
        store.update_run(ident, head_sha='apres', corrections=1, correction=(step['id'], {'defauts': []}))
    assert store.run(ident)['head_sha'] == 'avant' and store.run(ident)['corrections'] == 0
    assert store.step(step['id'])['detail'] is None


def test_direct_requirement_needs_current_execution_and_a_matching_control():
    import exigences
    import method

    text = 'Date exacte'
    framing = {'id': 'f', 'decision': 'approved', 'decided_at': '1',
               'payload': {'method': ['route | ajouter | ici | Date'], 'acceptance': [text]}}
    items = method.reference([framing], lambda _: 'prouvé')
    e, = exigences.enonces('EXIGENCES.md', text, 'exigences')
    _, current = exigences.attachees([('f', {e['cle']: e | {'etat': 'reprise', 'cible': 'M1'}})], items)
    run = {'id': 'r', 'project_id': 'p', 'framing_id': 'f', 'head_sha': 'v', 'state': 'delivered',
           'review': {'commit': 'v', 'verdict': 'approved', 'criteria': [
               {'criterion': text, 'status': 'met', 'evidence': 'test_date.py'}]}}

    def read(revision='v', issues=()):
        proof = exigences.preuves_missions('p', revision, [run], [framing])
        covered = exigences.couverture([e], current, items, preuve=lambda _: proof(run), dates={'f': '1'})
        row, = telemetrie.requirement_gaps('p', covered, items, [run], issues)['ecarts']
        return row
    before = read()
    assert before['etat'] == 'inconnu' and before['preuve'] is None
    run['tests'] = {'commit': 'v', 'results': [passing('test_date.py')]}
    after = read()
    assert after['id'] == before['id'] and after['etat'] == 'corrigé' and after['preuve']['commit'] == 'v'
    assert read('autre')['etat'] == read(issues=None)['etat'] == 'inconnu'
    assert read() == after


def test_documentary_discrepancies_keep_their_owner_and_are_not_duplicated():
    import method

    items = method.reference([{'id': 'f', 'decision': 'approved', 'decided_at': '1', 'payload': {'method': [
        'route | ajouter | ici | Voir docs/date.md']}}])
    runs = [{'id': 'r', 'project_id': 'p', 'framing_id': 'f'}]

    def read(pending):
        issues = method.incoherences(items, runs, ['README.md'], attente=pending)
        row, = telemetrie.requirement_gaps('p', {}, items, runs, issues * 2)['ecarts']
        return row
    absent, waiting = read([]), read(['docs/date.md'])
    assert absent['id'] == waiting['id'] and absent['mission'] == waiting['mission'] == 'r'
    assert absent['cause'] == 'source_absente' and waiting['cause'] == 'source_en_attente'
    assert waiting['prise_en_charge'] == 'documentation' and waiting['criteres']


def test_corrections_reversing_two_results_must_share_a_file_and_three_proven_versions():
    a, b = 't.py::test_a', 't.py::test_b'
    one, two = [checked(a), checked(b, True)], [checked(a, True), checked(b)]
    run, steps = rounds(one, two, one)
    found = telemetrie.gaps(run, steps)
    assert {r['id']: r['etat'] for r in found['ecarts']} == {'test:' + a: 'revenu', 'test:' + b: 'corrigé'}
    assert found['contradictions'] == [{'corrections': [1, 2], 'fichiers': ['calc.py'],
                                        'revenus': ['test:' + a], 'corriges': ['test:' + b]}]
    steps[0]['detail']['defauts'][1]['fichiers'] = ['other.py']
    assert not telemetrie.gaps(run, steps)['contradictions']
    steps[0]['detail']['defauts'][1]['avant'] = 'autre'
    assert not telemetrie.gaps(run, steps)['contradictions']
    progress = telemetrie.gaps(*rounds([checked(a), checked(b)], two, [checked(a, True), checked(b, True)]))
    assert not progress['contradictions'] and [r['etat'] for r in progress['ecarts']] == ['corrigé', 'corrigé']


def test_stagnation_requires_two_consecutive_corrections_without_new_evidence():
    failed = [checked('t.py::test_a')]
    run, steps = rounds(failed, failed, failed)
    assert telemetrie.gaps(run, steps)['ecarts'][0]['etat'] == 'stagnant'
    run['tests']['results'] = [dict(failed[0], argv=['pytest', '-v', 't.py::test_a'])]
    assert telemetrie.gaps(run, steps)['ecarts'][0]['etat'] == 'ouvert'
    run['tests']['results'] = [dict(failed[0], output='FAILED t.py::test_a - autre erreur')]
    assert telemetrie.gaps(run, steps)['ecarts'][0]['etat'] == 'ouvert'
    assert telemetrie.gaps(*rounds(failed, failed))['ecarts'][0]['etat'] == 'ouvert'
    assert telemetrie.gaps(*rounds(failed, [], failed))['ecarts'][0]['etat'] == 'ouvert'


def test_a_first_failure_is_not_a_return_and_a_skipped_test_is_not_a_fix():
    name = 't.py::test_a'
    passing, failing = [checked(name, True)], [checked(name)]
    assert telemetrie.gaps(*rounds(passing, passing, failing))['ecarts'][0]['etat'] == 'ouvert'
    for output in ('1 skipped in 0.1s', ''):
        found = telemetrie.gaps(*rounds(failing, [dict(passing[0], output=output)]))
        assert found['ecarts'][0]['etat'] == 'inconnu'
    assert telemetrie.gaps(*rounds(failing, passing, [], failing))['ecarts'][0]['etat'] == 'revenu'


def test_a_new_failure_does_not_change_the_cause_of_the_others_in_the_same_command():
    checks = [{'command': 'pytest', 'status': 'failed', 'failed': ['a', 'b', 'c'], 'nouveaux': ['a'],
               'deja_avant': ['b'], 'droits': True, 'instables': ['c']}]
    found = telemetrie.gaps(*rounds(checks, checks, checks))
    assert {r['valeur']: (r['cause'], r['etat']) for r in found['ecarts']} == {
        'a': ('code', 'stagnant'), 'b': ('environnement', 'ouvert'), 'c': ('a_etablir', 'ouvert')}


def test_a_clipped_legacy_request_does_not_prove_a_fix_and_an_unreadable_sibling_is_reported():
    run, steps = ended(1000, [FAIL, 'src/a.py : date fausse'], proven=True)
    steps[-1]['detail'] = json.dumps(steps[-1]['detail'])
    run['controls'] = [{'commit': run['head_sha'], 'constats': [None, {'file': 'src/a.py', 'description': 'date fausse'}]}]
    event = {'message': 'Arrêt des corrections : un même point revient après sa correction.'}
    found = telemetrie.gaps(run, steps, [event, event])
    assert found['arret'] == event['message'] and found['illisibles'] == 1
    assert len(found['ecarts']) == 3
    assert [r['etat'] for r in found['ecarts'] if r['genre'] == 'test'] == ['inconnu', 'inconnu']


def test_an_opinion_a_missing_check_or_another_version_never_proves_a_fix():
    name = 't.py::test_a'
    run, steps = rounds([checked(name)], [{'command': 'pytest', 'status': 'passed'}])
    run['controls'] = [{'commit': '1', 'constats': [{'description': 'Critère non atteint : Import', 'severity': 'blocking'}]}]
    run['review'] = {'verdict': 'approved', 'commit': '2', 'criteria': [{'criterion': 'Import', 'status': 'met', 'evidence': 'OK'}]}
    for tests in (run['tests'], {'commit': '1', 'results': [checked(name, True)]}, {'results': [checked(name, True)]}, None):
        found = telemetrie.gaps(dict(run, tests=tests), steps)
        assert len(found['ecarts']) == 2
        assert all(r['etat'] == 'inconnu' and r['raison'] and not r['preuve'] for r in found['ecarts'])
    damaged = telemetrie.gaps({'controls': '{', 'tests': {'results': [None]}}, [{'kind': 'correction', 'detail': 'abc'}])
    assert damaged['illisibles'] == 3
    assert telemetrie.gaps(*rounds([]))['ecarts'] == []


@pytest.mark.parametrize('file', ['', 'src/a.py'])
@pytest.mark.parametrize('case,expected', [('absent', 'levé'), ('reformulé', 'ouvert'),
                                           ('autre fichier', 'levé'), ('sans contrôle', 'inconnu'),
                                           ('incomplet', 'inconnu'), ('autre version', 'inconnu')])
def test_a_previous_remark_depends_on_the_current_complete_control(file, case, expected):
    old = {'file': file, 'description': 'La date de livraison est toujours fausse.', 'severity': 'blocking'}
    run, steps = rounds([], [])
    run['controls'] = [{'commit': '1', 'constats': [old]}]
    if case != 'sans contrôle':
        new = dict(old, description='La date de livraison est encore fausse.')
        if case == 'autre fichier':
            new['file'] = 'src/b.py'
        elif case == 'incomplet':
            del new['severity']
        run['controls'].append({'commit': '3' if case == 'autre version' else '2',
                                'constats': [] if case == 'absent' else [new]})
    rows = telemetrie.gaps(run, steps)['ecarts']
    previous = next(r for r in rows if r['valeur'].endswith(old['description']))
    assert previous['etat'] == expected
    assert all(r['etat'] != 'corrigé' for r in rows)
    if expected == 'levé':
        assert previous['raison'] and not previous['preuve']
    elif expected == 'ouvert':
        assert previous['preuve']['commit'] == '2'


def test_a_current_control_cannot_lift_an_old_tool_failure():
    run, steps = rounds([], [])
    steps[0]['detail']['defauts'][0]['constats'] = ['Ruff signale 1 point(s) de plus qu’avant la mission.']
    run['controls'] = [{'commit': '2', 'constats': []}]
    row, = telemetrie.gaps(run, steps)['ecarts']
    assert row['cause'] == 'outil' and row['etat'] == 'inconnu'


@pytest.mark.parametrize('baseline,expected', [
    ({'status': 'failed', 'output': 'Found 5 errors.'}, 'anterieur'),
    ({'status': 'failed', 'output': 'Found 4 errors.'}, 'anterieur'),
    ({'status': 'failed', 'output': 'Found 3 errors.'}, 'code'),
    ({'status': 'passed'}, 'code'),
    ({'status': 'failed', 'output': 'Interruption'}, 'a_etablir'),
    ({'status': 'failed', 'output': None}, 'a_etablir'),
    ({'status': 'error'}, 'a_etablir'),
    (None, 'a_etablir'),
])
def test_a_catalogue_failure_uses_the_same_baseline_as_corrections(baseline, expected):
    result = {'command': 'ruff check', 'tool': 'Ruff', 'status': 'failed', 'output': 'Found 4 errors.'}
    run, steps = rounds([result])
    run['tools'] = {'checks': [{'name': 'Ruff', 'url': 'https://github.com/astral-sh/ruff'}]}
    run['baseline'] = [dict(baseline, command=result['command'])] if baseline else []
    row, = telemetrie.gaps(run, steps)['ecarts']
    assert (row['genre'], row['etat'], row['cause']) == ('commande', 'ouvert', expected)
    assert bool(Orchestrator._failures(run)) == (expected == 'code')
    assert 'nature' not in result
    key = telemetrie.gaps_key(run, steps)
    run['baseline'] = [{'command': result['command'], 'status': 'failed', 'output': 'Found 9 errors.'}]
    if expected != 'anterieur':
        assert telemetrie.gaps_key(run, steps) != key
    assert telemetrie.gaps(run, steps)['ecarts'][0]['cause'] == 'anterieur'


@pytest.mark.parametrize('mission_id,count', [('b594affa', 20), ('5e6474f4', 72)])
def test_reconstructed_009_and_010_original_failures_and_missing_proof(mission_id, count):
    """docs/INTELLIGENCE_ADAPTATIVE_POST_V1.md, Cas pilote, 28 December 2026. Synthetic names, no mission database."""
    names = [f'test_decision.py::test_{n}' for n in range(count)]
    checks = [{'command': 'pytest test_decision.py', 'status': 'failed', 'droits': True, 'failed': names, 'deja_avant': names}]
    if count == 72:
        checks[0]['command'] += ' test_telemetrie.py test_reliability.py tests/test_gui_coordination.py'
        checks.append({'command': 'pytest test_telemetrie.py test_reliability.py', 'status': 'failed',
                       'output': "ModuleNotFoundError: No module named 'ai_coordinator'\n1 error during collection"})
    run, steps = rounds(checks, checks, checks)
    run['id'] = mission_id
    run['review'] = {'commit': '3', 'verdict': 'approved', 'criteria': [
        {'criterion': f'Critère {i}', 'status': 'unverified', 'hors_enceinte': count == 72} for i in range(2 if count == 20 else 1)]}
    found = telemetrie.gaps(run, steps)
    tests = [r for r in found['ecarts'] if r['genre'] == 'test']
    assert len(tests) == count and all(r['cause'] == 'environnement' and r['etat'] == 'ouvert' for r in tests)
    unknown = [r for r in found['ecarts'] if r['etat'] == 'inconnu']
    assert len(unknown) == 2 and all(r['raison'] for r in unknown)
    assert {r['cause'] for r in unknown} == ({'critère'} if count == 20 else {'non_execute', 'environnement'})
    assert not found['contradictions']


# ------------------------------------------------------------------ the work of a pending mission found in the project

NAMES_010 = [f'test_decision.py::test_{n}' for n in range(72)]
COLLECTED = 'pytest test_telemetrie.py test_reliability.py'


def reconstructed_010():
    """The 010 case of test_reconstructed_009_and_010…: 72 failures « environnement », one command stopped at the
    collection and one criterion outside the enclosure."""
    checks = [{'command': 'pytest test_decision.py test_telemetrie.py test_reliability.py tests/test_gui_coordination.py',
               'status': 'failed', 'droits': True, 'failed': NAMES_010, 'deja_avant': NAMES_010},
              {'command': COLLECTED, 'status': 'failed',
               'output': "ModuleNotFoundError: No module named 'ai_coordinator'\n1 error during collection"}]
    run, steps = rounds(checks, checks, checks)
    run['id'] = '5e6474f4'
    run['review'] = {'commit': '3', 'verdict': 'approved', 'criteria': [
        {'criterion': 'Critère 0', 'status': 'unverified', 'hors_enceinte': True}]}
    return run, steps


def passing(*targets):
    argv = ['python', '-m', 'pytest', '-q', *targets]
    return {'command': ' '.join(argv), 'argv': argv, 'status': 'passed', 'output': f'{len(targets)} passed in 1.0s'}


def proof(kind, version, *items, mission='autre'):
    return {'mission': mission, 'type': kind, 'version': version,
            ('criteres' if kind == 'controle' else 'resultats'): list(items)}


def complete():
    return [proof('tests', 'v2', passing(*NAMES_010), {'command': COLLECTED, 'status': 'passed', 'output': '9 passed in 1.0s'}),
            proof('controle', 'v2', {'criterion': 'critère  0', 'status': 'met', 'evidence': 'Lu dans le code.'})]


def valid(_version):
    return 'valable'


def forbidden(*_, **__):
    raise AssertionError('appel IA ou commande pendant le rapprochement')


def test_the_reconstructed_010_is_resolved_outside_by_valid_local_proofs_with_their_origin(monkeypatch):
    monkeypatch.setattr(Orchestrator, '_ask', forbidden)
    monkeypatch.setattr(subprocess, 'run', forbidden)
    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    found = telemetrie.gaps(*reconstructed_010())
    asked = []
    done = telemetrie.reconcile(found, complete(), lambda version: asked.append(version) or 'valable')
    assert done['resolue'] and not done['restants'] and not done['refusees'] and len(done['leves']) == 74
    assert asked == ['v2']
    for row in done['leves']:
        kind = 'contrôle' if row['genre'] == 'critère' else 'vérification'
        assert row['provenance'] == [{'mission': 'autre', 'type': kind, 'version': 'v2'}]


def test_partial_proofs_leave_only_the_gaps_they_do_not_lift_each_with_its_reason():
    found = telemetrie.gaps(*reconstructed_010())
    suite = {'command': 'pytest test_decision.py', 'status': 'passed', 'output': '72 passed in 1.0s'}
    done = telemetrie.reconcile(found, [proof('tests', 'v2', passing(*NAMES_010[:70]), suite)], valid)
    assert not done['resolue'] and len(done['leves']) == 70
    left = {r['id']: r for r in done['restants']}
    assert set(left) == {'test:' + n for n in NAMES_010[70:]} | {'commande:' + COLLECTED, 'critère:critère 0'}
    assert all(r['raison'] for r in left.values())
    assert left['critère:critère 0']['raison_registre'] == 'À vérifier hors de l’enceinte.'


def test_a_criterion_naming_tests_is_proven_file_by_file_never_by_a_suite_a_selection_or_an_opinion():
    text = 'Les tests test_decision.py et tests/test_gui_coordination.py réussissent'
    run, steps = rounds([])
    run['review'] = {'commit': '1', 'verdict': 'approved', 'criteria': [{'criterion': text, 'status': 'unverified'}]}
    found = telemetrie.gaps(run, steps)
    assert [r['genre'] for r in found['ecarts']] == ['critère']
    suite = {'command': 'python -m pytest -q', 'status': 'passed', 'output': '300 passed in 9.0s'}
    argv = ['python', '-m', 'pytest', '-q', '-k', 'date', 'tests/test_gui_coordination.py']
    selected = dict(passing(), command=' '.join(argv), argv=argv)
    opinion = {'criterion': text, 'status': 'met', 'evidence': 'Vu.'}
    done = telemetrie.reconcile(found, [proof('tests', 'v', suite, passing('test_decision.py'), selected),
                                        proof('controle', 'v', opinion)], valid)
    row, = done['restants']
    assert not done['resolue'] and row['raison'].endswith(': tests/test_gui_coordination.py.')
    done = telemetrie.reconcile(found, [proof('tests', 'v', passing('test_decision.py')),
                                        proof('baseline', 'w', passing('tests/test_gui_coordination.py'))], valid)
    assert done['resolue'] and {(p['type'], p['version']) for p in done['leves'][0]['provenance']} == {
        ('vérification', 'v'), ('tests avant modification', 'w')}


@pytest.mark.parametrize('version,answer,reason', [
    ('v1', ('périmée', 'La version ne contient pas le travail de la mission.'), 'ne contient pas le travail'),
    ('v9', ('périmée', 'Version hors de l’historique de HEAD.'), 'hors de l’historique'),
    ('v3', ('périmée', 'Fichiers de la mission modifiés depuis cette version.'), 'modifiés depuis'),
    ('', None, 'Identifiant de version vide.'),
    (None, None, 'Identifiant de version vide.'),
])
def test_a_stale_proof_is_refused_with_its_reason_and_an_empty_version_is_never_asked(version, answer, reason):
    name = 't.py::test_a'
    found = telemetrie.gaps(*rounds([checked(name)]))
    asked = []
    done = telemetrie.reconcile(found, [proof('tests', version, passing(name))],
                                lambda v: asked.append(v) or answer)
    assert not done['resolue'] and not done['leves'] and [r['id'] for r in done['restants']] == ['test:' + name]
    refused, = done['refusees']
    assert refused['etat'] == 'périmée' and reason in refused['raison'] and refused['mission'] == 'autre'
    assert asked == ([] if answer is None else [version])


def test_an_unverifiable_version_or_a_damaged_proof_lifts_nothing():
    name = 't.py::test_a'
    found = telemetrie.gaps(*rounds([checked(name)]))

    def broken(_version):
        raise RuntimeError('git rev-list : fatal')

    for valable in (lambda v: 'non vérifiable', broken, lambda v: 'oui', lambda v: ('valable',)):
        done = telemetrie.reconcile(found, [proof('tests', 'v2', passing(name))], valable)
        assert not done['leves'] and [r['etat'] for r in done['refusees']] == ['non vérifiable']
    damaged = [proof('tests', 'v2', None, 'x'), dict(proof('tests', 'v2'), resultats=3), None,
               proof('controle', 'v2', {'status': 'met'})]
    done = telemetrie.reconcile(found, damaged, valid)
    assert not done['resolue'] and not done['leves'] and {r['etat'] for r in done['refusees']} == {'illisible'}


def test_a_success_and_a_failure_on_valid_versions_are_both_refused_as_contradictory():
    name = 't.py::test_a'
    run, steps = rounds([checked(name)])
    run['review'] = {'commit': '1', 'verdict': 'changes', 'criteria': [{'criterion': 'Date exacte', 'status': 'unmet'}]}
    found = telemetrie.gaps(run, steps)
    failing = {'command': 'pytest t.py', 'status': 'failed', 'failed': [name]}
    done = telemetrie.reconcile(found, [
        proof('tests', 'v2', passing(name)), proof('baseline', 'v3', failing, mission='tierce'),
        proof('controle', 'v2', {'criterion': 'date exacte', 'status': 'met', 'evidence': 'vu'}),
        proof('controle', 'v4', {'criterion': 'Date exacte', 'status': 'unmet'}, mission='tierce')], valid)
    assert not done['resolue'] and not done['leves']
    assert {r['id']: r['raison'] for r in done['restants']} == {
        'test:' + name: telemetrie.CONTRADICTORY, 'critère:date exacte': telemetrie.CONTRADICTORY}
    assert sorted((r['ecart'], r['mission']) for r in done['refusees']) == [
        ('critère:date exacte', 'autre'), ('critère:date exacte', 'tierce'), ('test:' + name, 'autre'), ('test:' + name, 'tierce')]
    assert {r['etat'] for r in done['refusees']} == {'contradictoire'}


def test_reconciling_again_gives_the_same_result_and_changes_neither_the_register_nor_the_proofs():
    run, steps = reconstructed_010()
    found = telemetrie.gaps(run, steps)
    before, proofs = deepcopy(found), complete()
    kept = deepcopy(proofs)
    first = telemetrie.reconcile(found, proofs, valid)
    first['leves'][0]['provenance'][0]['version'] = 'abîmée'
    first['leves'][0]['etat'] = 'abîmé'
    again = telemetrie.reconcile(found, proofs, valid)
    assert found == before and proofs == kept and telemetrie.gaps(run, steps) == before
    assert again == telemetrie.reconcile(found, proofs, valid) and again['resolue'] and len(again['leves']) == 74
    assert again['leves'][0]['provenance'][0]['version'] == 'v2'


def test_proofs_come_from_the_other_missions_of_the_project_and_a_baseline_before_a_merge_is_refused():
    mine = {'id': 'm', 'project_id': 'p'}
    other = {'id': 'o', 'project_id': 'p', 'base_sha': 'b', 'baseline': json.dumps([passing('t.py::test_a')]),
             'tests': {'commit': 'h', 'results': [passing('t.py::test_a')]},
             'review': {'commit': 'h', 'criteria': [{'criterion': 'X', 'status': 'met', 'evidence': 'vu'}]}}
    runs = [mine, other, dict(other, id='q', project_id='autre'), dict(other, id='m')]
    found = telemetrie.preuves(mine, runs)
    assert [(p['mission'], p['type'], p['version'], p['refus']) for p in found] == [
        ('o', 'baseline', 'b', ''), ('o', 'tests', 'h', ''), ('o', 'controle', 'h', '')]
    assert telemetrie.preuves({'id': 'm'}, runs) == []
    merged = dict(other, review={**other['review'], 'avant_reunion': 'x'})
    baseline = telemetrie.preuves(mine, [merged])[0]
    assert baseline['type'] == 'baseline' and 'réunion' in baseline['refus']
    done = telemetrie.reconcile({'ecarts': [], 'illisibles': 0}, [baseline], valid)
    assert [r['etat'] for r in done['refusees']] == ['périmée']
    damaged = telemetrie.preuves(mine, [dict(other, review='{')])
    assert [(p['type'], bool(p['refus'])) for p in damaged] == [('baseline', True), ('tests', False), ('controle', True)]


# ------------------------------------------------------------------ the same, from a real RunStore and a real Git project

def git_in(root, *args):
    return subprocess.run(['git', '-C', str(root), '-c', 'user.name=T', '-c', 'user.email=t@example.invalid', '-c', 'core.autocrlf=false',
                           *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(root, name, text):
    (root / name).write_text(text, encoding='utf-8')
    git_in(root, 'add', '--', name)
    git_in(root, 'commit', '-qm', name)
    return git_in(root, 'rev-parse', 'HEAD')


def built(store, run_id):
    for step in store.steps(run_id):
        if step['kind'] == 'development':
            store.update_step(step['id'], state='completed')


def noted(store, run_id):
    return [e['message'] for e in store.events(run_id) if e['message'].startswith(orchestrator.RECONCILED)]


@pytest.fixture
def project(tmp_path, monkeypatch):
    """A project holding a mission merged as is (m), another one taken by an equivalent commit (m2), and the verification
    of a third mission (o) at a later version E1."""
    root = tmp_path / 'projet'
    root.mkdir()
    git_in(root, 'init', '-q', '-b', 'main')
    base = commit(root, 'calc.py', 'v0\n')
    git_in(root, 'checkout', '-qb', 'm')
    mine = commit(root, 'calc.py', 'v1\n')
    git_in(root, 'checkout', '-qb', 'side', base)
    equivalent = commit(root, 'side.py', 'x\n')
    git_in(root, 'checkout', '-q', 'main')
    git_in(root, 'merge', '-q', '--ff-only', 'm')
    later = commit(root, 'other.py', 'y\n')
    git_in(root, 'cherry-pick', equivalent)
    store = RunStore(tmp_path / 'missions.db')
    m = mission(store, 'f1', state='attention', root=str(root), base_sha=base, head_sha=mine,
                tests={'commit': mine, 'results': [checked('t.py::test_a')]})
    m2 = mission(store, 'f2', state='suspended', root=str(root), base_sha=base, head_sha=equivalent,
                 tests={'commit': equivalent, 'results': [passing('t.py::test_b')]})
    o = mission(store, 'f3', state='delivered', root=str(root), base_sha=mine, head_sha=later,
                tests={'commit': later, 'results': [passing('t.py::test_a')]})
    for waiting in (m, m2):     # verified missions waiting for a decision: their development is finished
        built(store, waiting)
    monkeypatch.setattr(Orchestrator, '_ask', forbidden)
    calls, real = [], subprocess.run

    def spy(argv, *args, **kwargs):
        calls.append(list(argv))
        return real(argv, *args, **kwargs)

    monkeypatch.setattr(subprocess, 'run', spy)       # subprocess.run starts Popen itself: only its callers are watched
    monkeypatch.setattr(orchestrator, 'RECONCILED_S', 0.0)     # each call reads Git again
    return {'root': root, 'store': store, 'engine': Orchestrator(None, store, None, tmp_path / 'travail'),
            'm': m, 'm2': m2, 'o': o, 'later': later, 'calls': calls}


def test_a_waiting_mission_found_in_the_project_is_reconciled_once_without_ai_command_or_change(project):
    store, engine, m, o = project['store'], project['engine'], project['m'], project['o']
    before = [store.run(i) for i in (m, project['m2'], o)]
    first = engine.rapprochement(store.run(m))
    assert first['presence'] is True and first['maniere'] == 'ascendance' and first['resolue']
    lifted, = first['leves']
    assert lifted['id'] == 'test:t.py::test_a'
    assert lifted['provenance'] == [{'mission': o, 'type': 'vérification', 'version': project['later']}]
    head = git_in(project['root'], 'rev-parse', 'HEAD')
    assert noted(store, m) == [f'{orchestrator.RECONCILED}{head[:12]} : résolue hors de l’application.']
    for _ in range(2):      # replayed, the cache emptied too: no second event, the same answer
        engine._rapproches.clear()
        assert engine.rapprochement(store.run(m)) == first
    assert len(noted(store, m)) == 1
    assert [store.run(i) for i in (m, project['m2'], o)] == before       # state, tests, review and baseline untouched
    assert all(c[0] == 'git' for c in project['calls'])                   # Git only: no test command
    assert not {'commit', 'push', 'fetch', 'checkout', 'reset', 'branch', 'update-ref', 'tag', 'gc'} & {
        w for c in project['calls'] for w in c}


def test_an_equivalent_commit_is_a_presence_and_a_head_changing_the_conclusion_adds_exactly_one_event(project):
    store, engine, m, root = project['store'], project['engine'], project['m'], project['root']
    other = engine.rapprochement(store.run(project['m2']))
    assert other['presence'] is True and other['maniere'] == 'équivalents' and other['resolue'] and not other['restants']
    engine.rapprochement(store.run(m))
    commit(root, 'calc.py', 'v2\n')         # the mission's file changed since the proof: it is stale now
    moved = engine.rapprochement(store.run(m))
    assert moved['presence'] is True and not moved['resolue']
    assert [r['id'] for r in moved['restants']] == ['test:t.py::test_a']
    assert any(r['mission'] == project['o'] and r['etat'] == 'périmée' and 'calc.py' in r['raison'] for r in moved['refusees'])
    said = noted(store, m)
    assert len(said) == 2 and said[-1].endswith(' : travail présent dans le projet, 1 écart restant.')
    commit(root, 'notes.txt', 'z\n')        # another HEAD, the same conclusion: nothing new
    engine.rapprochement(store.run(m))
    assert noted(store, m) == said


def test_changed_test_output_invalidates_the_external_proof_even_when_the_list_is_unchanged(project, monkeypatch):
    store, engine, m, o = project['store'], project['engine'], project['m'], project['o']
    monkeypatch.setattr(orchestrator, 'RECONCILED_S', 1000)
    assert engine.rapprochement(store.run(m))['resolue']
    listed = store.runs('p')
    tests = store.run(o)['tests']
    tests['results'][0]['output'] = '1 skipped'
    store.update_run(o, tests=tests)
    assert store.runs('p') == listed
    assert not engine.rapprochement(store.run(m))['resolue']


def test_requirement_reuses_external_proofs_and_reopens_on_new_results_at_the_same_head(project, monkeypatch):
    from types import SimpleNamespace

    import exigences
    from ai_coordinator_gui.services.coordination import CoordinationService

    store, engine, m, o = project['store'], project['engine'], project['m'], project['o']
    text = 'Les tests test_date.py réussissent'
    framing = {'id': 'f1', 'idea': text, 'decision': 'approved', 'decided_at': '1', 'created_at': '1',
               'payload': {'method': ['route | ajouter | ici | Date'], 'acceptance': [text]}}
    mine = store.run(m)['head_sha']
    store.update_run(m, tests=None, review={'commit': mine, 'verdict': 'changes',
                                            'criteria': [{'criterion': text, 'status': 'unmet'}]})
    success = {'commit': project['later'], 'results': [passing('test_date.py')]}
    store.update_run(o, tests=success)
    elements = exigences.Inventaire(git_in(project['root'], 'rev-parse', 'HEAD'))
    e, = exigences.enonces('EXIGENCES.md', text, 'exigences')
    elements.append(e)
    desk = CoordinationService.__new__(CoordinationService)
    desk.engine, desk.runs = engine, store
    desk.store = SimpleNamespace(framings=lambda _: [framing])
    desk._registres = lambda _: [('f1', {e['cle']: e | {'etat': 'reprise', 'cible': 'M1'}})]
    desk._enonces = lambda *_: elements
    desk._listing = lambda _: ({'calc.py'}, True)
    desk._relire = lambda *_: {}
    desk._en_attente = lambda *_, **kw: set()
    engine.requirement_gaps = desk.ecarts_exigences
    monkeypatch.setattr(orchestrator, 'RECONCILED_S', 1000)

    def read():
        row, = [e for e in engine.gaps(store.run(m))['ecarts'] if e['genre'] == 'exigence']
        return row
    first = read()
    assert first['etat'] == 'corrigé' and first['preuve']['provenance'][0]['mission'] == o
    assert read() == first and len(noted(store, m)) == 1
    store.update_run(o, tests={'commit': project['later'], 'results': [checked('test_date.py::test_a')]})
    opened = read()
    assert opened['id'] == first['id'] and opened['etat'] != 'corrigé' and not opened['preuve']
    store.update_run(o, tests=success)
    assert read() == first and len(noted(store, m)) == 3


def test_unreadable_git_absent_work_or_another_state_leave_the_journal_as_it_was(project, tmp_path):
    store, engine, m = project['store'], project['engine'], project['m']
    git_in(project['root'], 'checkout', '-qb', 'ailleurs', 'side')
    absent = commit(project['root'], 'side.py', 'pas dans main\n')
    git_in(project['root'], 'checkout', '-q', 'main')
    store.update_run(m, head_sha=absent)
    assert engine.rapprochement(store.run(m))['presence'] is False
    (tmp_path / 'vide').mkdir()
    store.update_run(m, root=str(tmp_path / 'vide'))
    unknown = engine.rapprochement(store.run(m))
    assert unknown['presence'] is None and unknown['raison']
    store.update_run(m, root='')
    assert engine.rapprochement(store.run(m))['presence'] is None
    assert engine.rapprochement(store.run(project['o'])) is None                       # delivered: unchanged
    assert engine.rapprochement({**store.run(m), 'head_sha': store.run(m)['base_sha']}) is None
    assert engine.rapprochement({**store.run(m), 'head_sha': ''}) is None
    assert noted(store, m) == []


@pytest.mark.parametrize('words', [['-ksmoke'], ['-mfast'], ['-qk', 'smoke'], ['-k=smoke'], ['-vmslow']])
def test_a_selection_attached_to_its_option_never_proves_a_whole_file(words):
    run, steps = rounds([])
    run['review'] = {'commit': '1', 'verdict': 'approved',
                     'criteria': [{'criterion': 'Les tests test_decision.py réussissent', 'status': 'unverified'}]}
    found = telemetrie.gaps(run, steps)
    argv = ['python', '-m', 'pytest', '-q', 'test_decision.py', *words]
    selected = {'command': ' '.join(argv), 'argv': argv, 'status': 'passed', 'output': '1 passed, 1 deselected in 1.0s'}
    done = telemetrie.reconcile(found, [proof('tests', 'v', selected)], valid)
    row, = done['restants']
    assert not done['resolue'] and not done['leves'] and row['raison'].endswith(': test_decision.py.')
    argv = ['python', '-m', 'pytest', '-q', '-x', '-rfE', 'test_decision.py']      # an option's value is no selection
    whole = dict(passing('test_decision.py'), command=' '.join(argv), argv=argv)
    assert telemetrie.reconcile(found, [proof('tests', 'v', whole)], valid)['resolue']


def test_a_new_head_is_read_at_once_and_a_reading_error_is_never_kept(project, monkeypatch):
    import sqlite3

    store, engine, m, root = project['store'], project['engine'], project['m'], project['root']
    real_run, real_git = store.run, orchestrator._git_answer

    def flaky(run_id):
        if run_id == project['o']:
            raise sqlite3.Error('base occupée')
        return real_run(run_id)

    monkeypatch.setattr(store, 'run', flaky)        # the source of the proof cannot be read for a moment
    assert engine.rapprochement(real_run(m))['erreur'].startswith('Preuves illisibles')
    monkeypatch.setattr(store, 'run', real_run)
    assert engine.rapprochement(store.run(m))['resolue']       # same HEAD, same records: read again, never the error
    assert len(noted(store, m)) == 1

    def no_diff(where, *args):
        if args[0] == 'diff':
            raise RuntimeError('git diff : verrou')
        return real_git(where, *args)

    engine._rapproches.clear()
    monkeypatch.setattr(orchestrator, '_git_answer', no_diff)   # Git fails while a proof is checked
    unknown = engine.rapprochement(store.run(m))
    assert unknown['presence'] is None and 'Git illisible' in unknown['raison']
    monkeypatch.setattr(orchestrator, '_git_answer', real_git)
    assert engine.rapprochement(store.run(m))['resolue'] and len(noted(store, m)) == 1

    monkeypatch.setattr(orchestrator, 'RECONCILED_S', 1000.0)
    assert engine.rapprochement(store.run(m))['resolue']
    commit(root, 'calc.py', 'v2\n')         # within the delay, but another HEAD: its proof is stale at once
    moved = engine.rapprochement(store.run(m))
    assert not moved['resolue'] and moved['head'] == git_in(root, 'rev-parse', 'HEAD')
    assert len(noted(store, m)) == 2


# ------------------------------------------------------------------ one reading of a proof, whatever the gap it lifts

def criterion_gap(text, status='unverified'):
    run, steps = rounds([])
    run['review'] = {'commit': '1', 'verdict': 'changes', 'criteria': [{'criterion': text, 'status': status}]}
    return telemetrie.gaps(run, steps)


def test_a_control_copied_by_a_merge_proves_only_the_version_it_read():
    other = {'id': 'o', 'project_id': 'p', 'review': {'commit': 'M', 'avant_reunion': 'A', 'criteria': [
        {'criterion': 'Date exacte', 'status': 'met', 'evidence': 'Lu dans le code.'}]}}
    control, = telemetrie.preuves({'id': 'm', 'project_id': 'p'}, [other])
    assert control['type'] == 'controle' and control['version'] == 'A'
    answers = {'A': ('périmée', 'La version ne contient pas le travail de la mission.'), 'M': 'valable'}
    done = telemetrie.reconcile(criterion_gap('Date exacte', 'unmet'), [control], answers.get)
    assert not done['resolue'] and not done['leves']
    refused, = done['refusees']
    assert (refused['version'], refused['etat']) == ('A', 'périmée') and 'ne contient pas le travail' in refused['raison']


def test_a_failure_inside_a_named_file_or_an_unmet_control_contradicts_its_whole_success():
    text = 'Les tests test_date.py réussissent'
    found = criterion_gap(text)
    argv = ['python', '-m', 'pytest', '-q', 'test_date.py::test_fevrier']
    single = {'command': ' '.join(argv), 'argv': argv, 'status': 'failed', 'failed': ['test_date.py::test_fevrier']}
    argv = ['python', '-m', 'pytest', '-q', '-k', 'fevrier', 'test_date.py']
    selected = dict(single, command=' '.join(argv), argv=argv)
    unmet = {'criterion': text, 'status': 'unmet'}
    for failing in (proof('tests', 'w', single), proof('tests', 'w', selected), proof('controle', 'w', unmet, mission='tierce')):
        done = telemetrie.reconcile(found, [proof('tests', 'v', passing('test_date.py')), failing], valid)
        row, = done['restants']
        assert not done['resolue'] and not done['leves'] and row['raison'] == telemetrie.CONTRADICTORY
        assert {r['version'] for r in done['refusees'] if r['etat'] == 'contradictoire'} == {'v', 'w'}


@pytest.mark.parametrize('text,expected', [
    ('Ajouter dans test_auth.py un test qui vérifie le masquage du mot de passe.', False),
    ('Un test de test_auth.py vérifie le mot de passe', False),
    ('Écrire test_auth.py : ses tests passent', False),
    ('test_auth.py et test_session.py passent', True),
    ('Les essais existants de test_auth.py réussissent toujours', True),
    ('La suite test_auth.py est verte', True)])
def test_only_a_criterion_asking_tests_to_pass_is_proven_by_a_command(text, expected):
    from orchestrator import asks_tests_to_pass
    assert asks_tests_to_pass(text) is expected
    done = telemetrie.reconcile(criterion_gap(text), [proof('tests', 'v', passing('test_auth.py')),
                                                      proof('tests', 'v', passing('test_session.py'))], valid)
    assert done['resolue'] is expected


def test_a_control_whose_original_version_is_lost_proves_nothing():
    other = {'id': 'o', 'project_id': 'p', 'review': {'commit': 'M', 'avant_reunion': '', 'criteria': [
        {'criterion': 'Date exacte', 'status': 'met', 'evidence': 'Lu dans le code.'}]}}
    done = telemetrie.reconcile(criterion_gap('Date exacte', 'unmet'),
                                telemetrie.preuves({'id': 'm', 'project_id': 'p'}, [other]), valid)
    assert not done['resolue'] and [r['etat'] for r in done['refusees']] == ['périmée']


def test_a_criterion_naming_a_test_for_another_purpose_needs_a_control_of_that_criterion():
    text = 'Ajouter dans test_date.py un essai du 29 février'
    found = criterion_gap(text)
    done = telemetrie.reconcile(found, [proof('tests', 'v', passing('test_date.py'))], valid)
    row, = done['restants']
    assert not done['resolue'] and row['raison'].startswith('Aucun contrôle d’une version valable')
    met = {'criterion': text, 'status': 'met', 'evidence': 'Essai test_29_fevrier lu dans test_date.py.'}
    done = telemetrie.reconcile(found, [proof('controle', 'v', met)], valid)
    assert done['resolue'] and done['leves'][0]['provenance'] == [{'mission': 'autre', 'type': 'contrôle', 'version': 'v'}]


def test_a_folder_named_by_the_criterion_is_never_matched_by_another_folder():
    found = criterion_gap('Les tests tests/test_dates.py réussissent')
    done = telemetrie.reconcile(found, [proof('tests', 'v', passing('ancien/tests/test_dates.py'))], valid)
    row, = done['restants']
    assert not done['resolue'] and not done['leves'] and row['raison'].endswith(': tests/test_dates.py.')
    assert telemetrie.reconcile(found, [proof('tests', 'v', passing('./tests/test_dates.py'))], valid)['resolue']
    bare = criterion_gap('Les tests test_dates.py réussissent')        # no folder given: the name in any folder
    assert telemetrie.reconcile(bare, [proof('tests', 'v', passing('tests/test_dates.py'))], valid)['resolue']


def test_an_empty_register_with_an_unfinished_lot_is_never_resolved():
    done = telemetrie.reconcile({'ecarts': [], 'illisibles': 0}, [], valid, ['Lot 2'])
    left, = done['restants']
    assert not done['resolue'] and (left['genre'], left['valeur']) == ('étape', 'Lot 2') and 'inachevée' in left['raison']
    assert telemetrie.reconcile({'ecarts': [], 'illisibles': 0}, [], valid)['resolue']


def test_a_mission_suspended_between_two_lots_is_present_but_never_resolved(project):
    store, engine, m2 = project['store'], project['engine'], project['m2']
    step = next(s for s in store.steps(m2) if s['kind'] == 'development')
    store.update_step(step['id'], state='pending')
    store.update_run(m2, tests=None, review=None)
    vu = engine.rapprochement(store.run(m2))
    assert vu['presence'] is True and not vu['resolue']
    left, = vu['restants']
    assert left['genre'] == 'étape' and 'inachevée' in left['raison']
    assert noted(store, m2) and noted(store, m2)[-1].endswith(' : travail présent dans le projet, 1 écart restant.')
    store.update_step(step['id'], state='completed')           # same HEAD, same mission: the lot built is seen
    assert not engine.rapprochement(store.run(m2))['restants']


def _framing_step(store, run_id, duration=12):
    with store.transaction() as db:
        db.execute("INSERT INTO steps(run_id,position,kind,title,state,duration_s) VALUES(?,9,'framing','Cadrage','completed',?)",
                   (run_id, duration))


def _call_cost(agent, cost, tokens=10, duration=1):
    return {'agent': agent, 'model': 'm', 'duration_s': duration, 'sent_chars': 20,
            'usage': {'input_tokens': tokens, 'output_tokens': tokens}, 'cost': cost}


def test_accepted_costs_includes_known_framing_euros_and_unknown_separately(tmp_path):
    store = RunStore(tmp_path / 'missions.db')
    run = mission(store, 'f1', state='delivered')
    _framing_step(store, run)
    store.add_framing_calls('f1', [_call_cost('free', 0), _call_cost('payante', 0.10), _call_cost('muette', None)])
    dev = store.steps(run)[1]
    store.add_call(run, dev['id'], 'dev', 'm', 2, 1, 10, 10, 'ok', 10)
    store.add_spent(run, 'Dev', 0.25, dev['id'])
    found = telemetrie.accepted_costs(store.path, [run])
    row = {r['etape']: r for r in found['etapes']}['framing']
    assert (row['euros'], row['euros_inconnu'], row['appels'], row['jetons_lus']) == (0.10, True, 3, 30)
    assert found['euros'] == 0.35 and 'muette' in ' '.join(found['euros_inconnus'])


def test_accepted_costs_counts_shared_framing_lineage_once_and_excludes_pending(tmp_path):
    store = RunStore(tmp_path / 'missions.db')
    a, b = mission(store, 'a', state='delivered'), mission(store, 'b', state='delivered')
    for r in (a, b):
        _framing_step(store, r, 4)
    store.add_framing_calls('parent', [_call_cost('p', 0.04, 40, 2)])
    store.set_author('parent', 'p', 3)
    store.add_framing_calls('a', [_call_cost('a', 0.06, 60)])
    store.add_framing_calls('b', [_call_cost('b', 0.03, 30)])
    store.add_framing_calls('unrelated', [_call_cost('unused', 0.5)])
    pending = store.begin_framing_calls('p')
    pending.append(_call_cost('pending', 0.8))
    parents = {'parent': None, 'a': 'parent', 'b': 'parent', 'unrelated': None}
    found = telemetrie.accepted_costs(store.path, [a, b, a], framing_parents=parents)
    row = {r['etape']: r for r in found['etapes']}['framing']
    assert (row['appels'], row['jetons_lus'], row['duree_s']) == (3, 130, 11)
    assert (row['euros'], row['euros_inconnu'], found['euros'], found['euros_inconnus']) == (0.13, False, 0.13, [])


def test_accepted_costs_does_not_invent_zero_for_unmeasured_framing(tmp_path):
    store = RunStore(tmp_path / 'missions.db')
    run = mission(store, 'legacy', state='delivered')
    _framing_step(store, run)
    found = telemetrie.accepted_costs(store.path, [run])
    row = {r['etape']: r for r in found['etapes']}['framing']
    assert row['jetons_lus'] is None and row['euros_inconnu'] and found['euros_inconnus']


def test_accepted_costs_refuses_cyclic_or_unknown_framing_lineage(tmp_path):
    import pytest
    store = RunStore(tmp_path / 'missions.db')
    run = mission(store, 'f1', state='delivered')
    _framing_step(store, run)
    for parents in ({'f1': 'p', 'p': 'f1'}, {'f1': 'outside-project'}):
        with pytest.raises(ValueError, match='Filiation'):
            telemetrie.accepted_costs(store.path, [run], framing_parents=parents)


def test_experience_counts_each_corrected_mission_and_cause_once(tmp_path):
    store = RunStore(tmp_path / 'missions.db')
    key = mission(store, 'f1', state='delivered', review={'verdict': 'approved', 'commit': 'a' * 40})
    for step in store.steps(key):
        store.update_step(step['id'], kind='correction', detail={'defauts': [{'constats': [FAIL]}]})
    assert telemetrie.experience(tmp_path)['corrections'] == {
        'missions': 1, 'corrigees': 1, 'eprouvees': 1, 'causes': {'tests': 1},
    }
    second = mission(store, 'f2', state='delivered', review={'verdict': 'changes', 'commit': 'a' * 40})
    store.update_step(store.steps(second)[1]['id'], kind='correction', detail={'defauts': [{'constats': [FAIL, 'Crit\u00e8re non atteint : Date']}]})
    assert telemetrie.experience(tmp_path)['corrections'] == {
        'missions': 2, 'corrigees': 2, 'eprouvees': 1, 'causes': {'tests': 2, 'crit\u00e8re': 1},
    }
