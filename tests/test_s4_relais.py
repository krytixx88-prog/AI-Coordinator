import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import comparer
import s4_relais as relay
from test_orchestrator import sh


@pytest.fixture
def case(tmp_path, monkeypatch):
    root = tmp_path / 'repo'
    root.mkdir()
    sh(root, 'init')
    (root / 'test_example.py').write_text('def test_ok(): pass')
    sh(root, 'add', '--', 'test_example.py')
    sh(root, 'commit', '-m', 'test')
    sha = sh(root, 'rev-parse', 'HEAD')
    monkeypatch.setattr(comparer, 'RACINE', root)
    monkeypatch.setattr(comparer, 'SORTIE', tmp_path / 'qualification')
    monkeypatch.setattr(relay, 'detect_commands', lambda _: [[sys.executable, '-m', 'pytest', '-q']])
    monkeypatch.setattr(relay, '_get', lambda _: {'jobs': [], 'total_count': 0})
    run = dict(id=9, head_sha=sha, path='.github/workflows/validation.yml',
               status='queued', run_attempt=1, event='push', created_at='2026-01-01T10:00:00Z')
    calls = []
    result = dict(status='passed', output='PASSED test_example.py::test_ok\n1 passed in 0.1s', duration_s=0.1, code=0)

    def launch(clone, commands, stop):
        assert clone != root and sh(clone, 'rev-parse', 'HEAD') == sha
        calls.append(commands)
        return [{'argv': commands[0][0], **result}]

    monkeypatch.setattr(relay, 'run_commands', launch)
    return SimpleNamespace(run=run, calls=calls, result=result, home=tmp_path)


def check(case):
    return relay.relay(comparer, 9, 300, read=lambda _: case.run)


@pytest.mark.parametrize('status', ['queued', 'pending'])
def test_local_once(case, status):
    case.run['status'] = status
    report = check(case)
    assert report['etat'] == 'local_reussi'
    assert Path(report['preuve']).exists()
    assert check(case)['etat'] == 'deja_mesure'
    assert len(case.calls) == 1
    case.run.update(status='completed', conclusion='failure')
    assert check(case)['etat'] == 'github_failure'


@pytest.mark.parametrize('status', ['in_progress', 'waiting', 'completed', 'requested'])
def test_no_launch(case, status):
    case.run['status'] = status
    assert check(case)['etat'].startswith('github_')
    assert not case.calls


def test_remote_started_during_clone(case):
    events = iter([case.run, dict(case.run, status='in_progress')])
    assert relay.relay(comparer, 9, 300, read=lambda _: next(events))['etat'] == 'github_in_progress'
    assert not case.calls


def test_other_revision(case):
    case.run['head_sha'] = 'f' * 40
    assert check(case)['etat'] == 'revision_ou_workflow_incompatible'
    assert not case.calls


def test_active_mission(case):
    with sqlite3.connect(case.home / 'missions.db') as db:
        db.execute('create table runs(state text)')
        db.execute("insert into runs values('running')")
    assert check(case)['etat'] == 'pc_occupe'
    assert not case.calls


@pytest.mark.parametrize('result', [dict(output=''), dict(status='failed'), dict(incomplet=True),
                                    dict(enceinte=True), dict(output='1 skipped in 0.2s')])
def test_no_false_success(case, result):
    case.result.update(result)
    assert check(case)['etat'] == 'local_non_valide'


def test_legacy_relay_never_starts_an_automatic_full_suite(case, monkeypatch):
    monkeypatch.setattr(relay, 'choisir_tests', lambda root, changed:
                        {'portee': 'entiere', 'tests': ['test_example.py'], 'raison': 'risque critique'})
    assert check(case)['etat'] == 'jalon_requis'
    assert not case.calls


def test_delay(case):
    from datetime import datetime
    now = datetime.fromisoformat(case.run['created_at']).timestamp()
    assert relay.decide(case.run, case.run['head_sha'], now + 299, 300) == 'attente'
    assert relay.decide(case.run, case.run['head_sha'], now + 300, 300) == 'local'


def test_auto_discovery(case, monkeypatch):
    monkeypatch.setattr(relay, '_get', lambda url: dict(workflow_runs=[
        dict(case.run, id=1, path='other', event='push'), dict(case.run, event='pull_request')]))
    assert relay.relay(comparer, 0, 300, read=lambda _: case.run)['run'] == 9


def test_stops_only_own_work_when_remote_starts(case, monkeypatch):
    def run(clone, commands, stop):
        assert stop.wait(2)
        raise relay.Stopped
    monkeypatch.setattr(relay, 'run_commands', run)
    assert relay.guarded(case.home, [], lambda: 'github_in_progress', case.home, 0.01) == ([], 'github_in_progress')


def test_lock_held(case):
    dest = comparer.SORTIE / 'relais-s4'
    dest.mkdir(parents=True)
    with relay.verrou_checkpoint(dest / 'pc'):
        with pytest.raises(RuntimeError):
            check(case)
    assert not case.calls


def _successful_jobs(case):
    def done(name, state='success'):
        return dict(name=name, conclusion=state, status='completed')
    steps = [
        [done('Plan deterministic test groups (4 total runners by default)'), done('Upload plan manifest')],
        [done('Reference full collection (nodeid baseline)'), done('Tests (isolated)'), done('Upload group report')],
        [done('Merge JUnit reports and verify exact nodeid coverage'), done('Upload consolidated report')],
    ]
    return [dict(id=i, name=n, conclusion='success', status='completed', run_id=9, run_attempt=1,
                 head_sha=case.run['head_sha'], steps=row)
            for i, (n, row) in enumerate(zip(('plan', 'tests (isolated)', 'report'), steps), 1)]


@pytest.mark.parametrize('complete', [True, False])
def test_remote_report_required(case, monkeypatch, complete):
    case.run.update(status='completed', conclusion='success', event='push')
    jobs = _successful_jobs(case)
    if not complete:
        jobs[2]['steps'] = []
    monkeypatch.setattr(relay, '_get', lambda url: dict(total_count=3, jobs=jobs))
    assert check(case)['etat'] == ('github_success' if complete else 'github_rapport_non_confirme')
    assert not case.calls


def test_remote_state_takes_priority_even_when_local_finishes_before_watcher(case, monkeypatch):
    def launch(*args):
        case.calls.append('local')
        case.run.update(status='completed', conclusion='failure')
        return [{'argv': args[1][0][0], **case.result}]
    monkeypatch.setattr(relay, 'run_commands', launch)
    report = check(case)
    assert report['etat'] == 'github_failure'
    assert report['local_termine'] and report['resultat_local'] == 'local_reussi'
    assert Path(report['preuve']).exists()  # isolated evidence survives, never becomes a remote verdict
    assert check(case)['etat'] == 'github_failure' and len(case.calls) == 1


def test_remote_state_is_rechecked_before_returning_cached_local_result(case):
    assert check(case)['etat'] == 'local_reussi'
    events = iter([case.run, dict(case.run, status='in_progress')])
    report = relay.relay(comparer, 9, 300, read=lambda _: next(events))
    assert report['etat'] == 'github_in_progress' and len(case.calls) == 1


def test_explicit_manual_workflow_is_not_used_as_full_validation_relay(case):
    case.run['event'] = 'workflow_dispatch'
    assert check(case)['etat'] == 'validation_non_relayable'
    assert not case.calls


def test_merge_commit_uses_first_parent_diff_for_test_selection(case, monkeypatch):
    root = comparer.RACINE
    branch = sh(root, 'branch', '--show-current').strip()
    sh(root, 'checkout', '-b', 'branche-test')
    (root / 'test_example.py').write_text('def test_ok(): assert 1 == 1')
    sh(root, 'add', '--', 'test_example.py')
    sh(root, 'commit', '-m', 'change')
    sh(root, 'checkout', branch)
    sh(root, 'merge', '--no-ff', 'branche-test', '-m', 'merge')
    case.run['head_sha'] = sh(root, 'rev-parse', 'HEAD')
    seen = []
    original = relay.choisir_tests
    def choose(clone, changed):
        seen.extend(changed)
        return original(clone, changed)
    monkeypatch.setattr(relay, 'choisir_tests', choose)
    monkeypatch.setattr(relay, 'run_commands', lambda *args: [{'argv': args[1][0][0], **case.result}])
    assert check(case)['etat'] == 'local_reussi'
    assert seen == ['test_example.py']


def test_local_environment_change_during_run_invalidates_the_result(case, monkeypatch):
    version = [1]
    monkeypatch.setattr(relay, '_print', lambda _: list(version))
    def launch(*args):
        version[0] = 2
        return [{'argv': args[1][0][0], **case.result}]
    monkeypatch.setattr(relay, 'run_commands', launch)
    report = check(case)
    assert report['etat'] == 'local_non_valide' and report['raison'] == 'environnement_modifie'
    assert 'preuve' not in report


def test_contradictory_pass_summary_is_not_a_local_proof(case):
    case.result.update(output='1 failed, 1 passed in 0.1s', status='passed')
    report = check(case)
    assert report['etat'] == 'local_non_valide' and 'preuve' not in report


def test_infrastructure_failure_does_not_prevent_later_valid_measurement(case):
    case.result.update(status='failed', output='1 failed in 0.1s', enceinte=True, failed=['test_example.py::test_ok'])
    first = check(case)
    assert first['etat'] == 'local_non_valide' and 'preuve' not in first
    case.result.update(status='passed', output='PASSED test_example.py::test_ok\n1 passed in 0.1s', enceinte=False, failed=[], code=0)
    assert check(case)['etat'] == 'local_reussi' and len(case.calls) == 2


def test_invalid_cached_report_is_never_reused(case):
    import json
    first = check(case)
    proof = Path(first['preuve'])
    data = json.loads(proof.read_text(encoding='utf-8'))
    data['mesures'] = []
    proof.write_text(json.dumps(data), encoding='utf-8')
    assert check(case)['etat'] == 'local_reussi' and len(case.calls) == 2


def test_failure_with_missing_names_is_not_reusable_proof(case):
    case.result.update(status='failed', output='2 failed in 0.1s', failed=['test_example.py::test_ok'])
    first = check(case)
    assert first['etat'] == 'local_non_valide' and 'preuve' not in first

def test_remote_failure_groups_verified_job_steps_without_guessing_code_defects(case, monkeypatch):
    case.run.update(status='completed', conclusion='failure')
    jobs = [
        dict(id=1, name='plan', conclusion='success', steps=[]),
        dict(id=2, name='tests (isolated)', conclusion='failure',
             steps=[dict(name='Dependencies', conclusion='failure')]),
        dict(id=3, name='tests (targeted)', conclusion='failure',
             steps=[dict(name='Tests (targeted)', conclusion='failure')]),
        dict(id=4, name='report', conclusion='failure',
             steps=[dict(name='Merge JUnit reports and verify exact nodeid coverage', conclusion='failure')]),
    ]
    seen = []
    def get(url):
        seen.append(url)
        return {'total_count': len(jobs), 'jobs': jobs}
    monkeypatch.setattr(relay, '_get', get)
    result = check(case)
    assert result['etat'] == 'github_failure' and not case.calls
    diag = result['diagnostic_distant']
    assert diag['etat'] == 'partiel' and not diag['correction_automatique']
    assert {g['cause'] for g in diag['groupes']} == {
        'preparation', 'tests_a_diagnostiquer', 'preuve_de_couverture'}
    assert {p['job_id'] for g in diag['groupes'] for p in g['points']} == {2, 3, 4}
    assert len(seen) == 1 and '/attempts/1/jobs?' in seen[0]


@pytest.mark.parametrize('bad', ['partial', 'unavailable', 'wrong_run'])
def test_unverified_remote_failure_detail_never_becomes_a_diagnosis(case, monkeypatch, bad):
    case.run.update(status='completed', conclusion='failure')
    def get(_):
        if bad == 'unavailable':
            raise OSError('indisponible')
        return {'total_count': 2 if bad == 'partial' else 1, 'jobs': [
            dict(id=2, run_id=99 if bad == 'wrong_run' else 9, name='tests (targeted)', conclusion='failure',
                 steps=[dict(name='Tests (targeted)', conclusion='failure')])]}
    monkeypatch.setattr(relay, '_get', get)
    result = check(case)
    assert result['etat'] == 'github_failure' and not case.calls
    diag = result['diagnostic_distant']
    assert diag['etat'] == ('indisponible' if bad == 'unavailable' else 'incomplet')
    assert not diag['groupes'] and not diag['correction_automatique']


def test_remote_failure_after_local_success_retains_remote_diagnosis_and_local_proof(case, monkeypatch):
    def launch(*args):
        case.calls.append('local')
        case.run.update(status='completed', conclusion='failure')
        return [{'argv': args[1][0][0], **case.result}]
    monkeypatch.setattr(relay, 'run_commands', launch)
    monkeypatch.setattr(relay, '_get', lambda _: {'total_count': 1, 'jobs': [
        dict(id=42, name='tests (targeted)', conclusion='failure',
             steps=[dict(name='Tests (targeted)', conclusion='failure')])]})
    result = check(case)
    assert result['etat'] == 'github_failure' and result['resultat_local'] == 'local_reussi'
    assert Path(result['preuve']).exists()
    assert result['diagnostic_distant']['groupes'][0]['cause'] == 'tests_a_diagnostiquer'
    assert not result['diagnostic_distant']['correction_automatique']


@pytest.mark.parametrize('bad', ['duplicate_id', 'wrong_attempt', 'nonterminal'])
def test_remote_failure_rejects_unreconciled_job_list(case, monkeypatch, bad):
    case.run.update(status='completed', conclusion='failure')
    job = dict(id=2, run_attempt=1, name='plan', conclusion='failure', steps=[
        dict(name='Plan deterministic test groups (4 total runners by default)', conclusion='failure')])
    other = dict(job, id=2 if bad == 'duplicate_id' else 3,
                 run_attempt=2 if bad == 'wrong_attempt' else 1,
                 conclusion=None if bad == 'nonterminal' else 'failure')
    monkeypatch.setattr(relay, '_get', lambda _: {'total_count': 2, 'jobs': [job, other]})
    diag = check(case)['diagnostic_distant']
    assert diag == dict(etat='incomplet', correction_automatique=False, groupes=[])


def test_unknown_step_and_runner_failure_are_not_code_diagnoses(case, monkeypatch):
    case.run.update(status='completed', conclusion='failure')
    monkeypatch.setattr(relay, '_get', lambda _: {'total_count': 2, 'jobs': [
        dict(id=2, name='tests (targeted)', conclusion='failure',
             steps=[dict(name='Unknown step', conclusion='failure')]),
        dict(id=3, name='tests (isolated)', conclusion='timed_out', steps=[])]})
    diag = check(case)['diagnostic_distant']
    assert diag['etat'] == 'partiel' and not diag['correction_automatique']
    assert {g['cause'] for g in diag['groupes']} == {'non_etabli', 'infrastructure_ou_preparation'}


@pytest.mark.parametrize('bad', [
    'duplicate_id', 'wrong_run', 'wrong_attempt', 'wrong_sha', 'duplicate_report',
    'contradictory_merge', 'malformed_steps', 'invalid_count', 'unavailable', 'nonterminal_status',
])
def test_success_without_exact_remote_job_identity_is_not_confirmed(case, monkeypatch, bad):
    case.run.update(status='completed', conclusion='success')
    merge = dict(name='Merge JUnit reports and verify exact nodeid coverage', conclusion='success')
    rows = [dict(id=i, name=n, conclusion='success', run_id=9, run_attempt=1,
                 head_sha=case.run['head_sha'], steps=[merge] if n == 'report' else [])
            for i, n in enumerate(('plan', 'tests (isolated)', 'report'), 1)]
    if bad == 'duplicate_id':
        rows[1]['id'] = rows[0]['id']
    elif bad == 'wrong_run':
        rows[2]['run_id'] = 999
    elif bad == 'wrong_attempt':
        rows[2]['run_attempt'] = 2
    elif bad == 'wrong_sha':
        rows[2]['head_sha'] = 'f' * 40
    elif bad == 'duplicate_report':
        rows.append(dict(rows[2], id=4))
    elif bad == 'contradictory_merge':
        rows[2]['steps'].append(dict(merge, conclusion='failure'))
    elif bad == 'malformed_steps':
        rows[2]['steps'] = [merge, None]
    elif bad == 'nonterminal_status':
        rows[2]['status'] = 'in_progress'
    def get(_):
        if bad == 'unavailable':
            raise OSError('indisponible')
        return dict(total_count=float(len(rows)) if bad == 'invalid_count' else len(rows), jobs=rows)
    monkeypatch.setattr(relay, '_get', get)
    assert check(case)['etat'] == 'github_rapport_non_confirme'
    assert not case.calls

@pytest.mark.parametrize('bad', [
    {'output': 'PASSED test_example.py::test_ok\n1 passed, 1 skipped in 0.1s'},
    {'output': 'PASSED test_example.py::test_ok\n1 passed, 1 deselected in 0.1s'},
    {'output': 'PASSED test_example.py::test_ok\n1 passed, 1 xfailed in 0.1s'},
    {'output': 'PASSED test_example.py::test_ok\n1 passed, 1 xpassed in 0.1s'},
    {'code': 1},
    {'droits': True},
    {'argv': ['python', '-m', 'pytest', '-q', 'other.py']},
    {'argv': None},
    {'output': '1 passed in 0.1s'},
    {'output': 'PASSED other.py::test_ok\n1 passed in 0.1s'},
    {'status': 'failed', 'code': 1, 'output': '1 failed in 0.1s',
     'failed': ['test_example.py::test_ok', 'test_example.py::test_ok']},
])
def test_local_relay_never_stores_an_unproved_or_different_command(case, bad):
    case.result.update(bad)
    report = check(case)
    assert report['etat'] == 'local_non_valide' and 'preuve' not in report


@pytest.mark.parametrize('bad', ['command', 'skipped', 'file_states'])
def test_local_relay_rechecks_a_cache_without_consistent_command_proof(case, bad):
    import json
    first = check(case)
    p = Path(first['preuve'])
    data = json.loads(p.read_text(encoding='utf-8'))
    measure = data['mesures'][0]
    if bad == 'command':
        measure['commande'] = ['python', '-m', 'pytest', '-q', 'other.py']
    elif bad == 'skipped':
        measure['comptes']['skipped'] = 1
    else:
        measure['fichiers'] = {'other.py': 'reussi'}
    p.write_text(json.dumps(data), encoding='utf-8')
    assert check(case)['etat'] == 'local_reussi' and len(case.calls) == 2


def test_local_relay_can_cache_a_named_failure_without_calling_it_success(case):
    case.result.update(status='failed', code=1, output='FAILED test_example.py::test_ok\n1 failed in 0.1s',
                       failed=['test_example.py::test_ok'])
    first = check(case)
    assert first['etat'] == 'local_non_valide' and 'preuve' in first
    assert check(case)['etat'] == 'deja_mesure' and len(case.calls) == 1


@pytest.mark.parametrize('bad', [
    'no_plan', 'no_tests', 'skipped_tests', 'wrong_group_step', 'duplicate_test_step',
    'no_collection', 'duplicate_collection', 'unfinished_step', 'no_group_upload',
    'no_consolidated_upload',
])
def test_remote_success_requires_all_stages_for_packaged_coverage(case, monkeypatch, bad):
    case.run.update(status='completed', conclusion='success')
    jobs = _successful_jobs(case)
    plan, tests, report = (job['steps'] for job in jobs)
    if bad == 'no_plan':
        plan.pop(0)
    elif bad == 'no_tests':
        tests.pop(1)
    elif bad == 'skipped_tests':
        tests[1]['conclusion'] = 'skipped'
    elif bad == 'wrong_group_step':
        tests[1]['name'] = 'Tests (another-group)'
    elif bad == 'duplicate_test_step':
        tests.append(dict(tests[1]))
    elif bad == 'no_collection':
        tests[0]['conclusion'] = 'skipped'
    elif bad == 'duplicate_collection':
        tests.append(dict(tests[0]))
    elif bad == 'unfinished_step':
        report[0]['status'] = 'in_progress'
    elif bad == 'no_group_upload':
        tests.pop()
    elif bad == 'no_consolidated_upload':
        report.pop()
    monkeypatch.setattr(relay, '_get', lambda _: dict(total_count=len(jobs), jobs=jobs))
    assert check(case)['etat'] == 'github_rapport_non_confirme'
    assert not case.calls


def test_remote_success_accepts_one_reference_collector_and_all_groups(case, monkeypatch):
    case.run.update(status='completed', conclusion='success')
    jobs = _successful_jobs(case)
    other = dict(jobs[1], id=4, name='tests (other, group, files...)',
                 steps=[dict(s) for s in jobs[1]['steps']])
    other['steps'][0]['conclusion'] = 'skipped'
    other['steps'][1]['name'] = 'Tests (other)'
    jobs.append(other)
    monkeypatch.setattr(relay, '_get', lambda _: dict(total_count=len(jobs), jobs=jobs))
    assert check(case)['etat'] == 'github_success'
    assert not case.calls


def _queued_windows_jobs(case):
    return [
        dict(id=1, name='plan', status='completed', conclusion='success', run_id=9,
             run_attempt=case.run['run_attempt'], head_sha=case.run['head_sha'], steps=[]),
        dict(id=2, name='tests (isolated)', status='queued', conclusion=None, run_id=9,
             run_attempt=case.run['run_attempt'], head_sha=case.run['head_sha'], steps=[]),
        dict(id=3, name='tests (shard-1)', status='queued', conclusion=None, run_id=9,
             run_attempt=case.run['run_attempt'], head_sha=case.run['head_sha'], steps=[]),
    ]


def _watch_queued(case, monkeypatch, jobs, *, delay=120, on_sleep=lambda seconds: None):
    case.run.update(status='in_progress')
    elapsed = [0]
    def get(_):
        rows = jobs()
        return dict(total_count=len(rows), jobs=rows)
    def sleep(seconds):
        elapsed[0] += seconds
        on_sleep(elapsed[0])
    monkeypatch.setattr(relay, '_get', get)
    monkeypatch.setattr(relay.time, 'monotonic', lambda: elapsed[0])
    result = relay.relay(comparer, 9, delay, read=lambda _: case.run, sleep=sleep)
    return result, elapsed[0]


def test_s4_relay_waits_for_real_windows_jobs_even_when_workflow_is_running(case, monkeypatch):
    result, elapsed = _watch_queued(case, monkeypatch, lambda: _queued_windows_jobs(case))
    assert result['etat'] == 'local_reussi' and elapsed == 120
    assert len(case.calls) == 1


def test_s4_relay_does_not_repeat_wait_across_new_attempt(case, monkeypatch):
    def rerun(elapsed):
        if elapsed == 60:
            case.run['run_attempt'] = 2
    result, elapsed = _watch_queued(case, monkeypatch, lambda: _queued_windows_jobs(case), on_sleep=rerun)
    assert result['etat'] == 'local_reussi' and elapsed == 180
    assert len(case.calls) == 1


@pytest.mark.parametrize('bad', ['worker_running', 'worker_completed', 'plan_running', 'missing_status', 'wrong_attempt'])
def test_s4_relay_never_starts_local_when_windows_queue_not_proved(case, monkeypatch, bad):
    def jobs():
        rows = _queued_windows_jobs(case)
        if bad == 'worker_running':
            rows[1]['status'] = 'in_progress'
        elif bad == 'worker_completed':
            rows[1].update(status='completed', conclusion='success')
        elif bad == 'plan_running':
            rows[0].update(status='in_progress', conclusion=None)
        elif bad == 'missing_status':
            rows[2].pop('status')
        elif bad == 'wrong_attempt':
            rows[2]['run_attempt'] = 2
        return rows
    result, elapsed = _watch_queued(case, monkeypatch, jobs)
    assert result['etat'] == 'github_in_progress' and elapsed == 0
    assert not case.calls


def test_s4_relay_stops_waiting_if_cloud_worker_starts(case, monkeypatch):
    started = [False]
    def jobs():
        rows = _queued_windows_jobs(case)
        if started[0]:
            rows[1]['status'] = 'in_progress'
        return rows
    result, elapsed = _watch_queued(case, monkeypatch, jobs, on_sleep=lambda _: started.__setitem__(0, True))
    assert result['etat'] == 'github_in_progress' and elapsed == 60
    assert not case.calls


def test_s4_relay_retains_local_proof_if_window_worker_starts_during_tests(case, monkeypatch):
    started = [False]
    def jobs():
        rows = _queued_windows_jobs(case)
        if started[0]:
            rows[1]['status'] = 'in_progress'
        return rows
    def launch(*args):
        case.calls.append('local')
        started[0] = True
        return [{'argv': args[1][0][0], **case.result}]
    monkeypatch.setattr(relay, 'run_commands', launch)
    result, elapsed = _watch_queued(case, monkeypatch, jobs)
    assert elapsed == 120 and result['etat'] == 'github_in_progress'
    assert result['resultat_local'] == 'local_reussi' and Path(result['preuve']).exists()
    assert len(case.calls) == 1


def test_s4_relay_keeps_watching_plan_to_observe_future_windows_queue(case, monkeypatch):
    stage = ['planning']
    def jobs():
        rows = _queued_windows_jobs(case)
        if stage[0] == 'planning':
            return [dict(rows[0], status='in_progress', conclusion=None)]
        return rows
    result, elapsed = _watch_queued(case, monkeypatch, jobs, on_sleep=lambda _: stage.__setitem__(0, 'workers'))
    assert result['etat'] == 'local_reussi' and elapsed == 180
    assert len(case.calls) == 1


def test_s4_relay_plan_only_never_triggers_local_and_has_bounded_wait(case, monkeypatch):
    def jobs():
        return [dict(_queued_windows_jobs(case)[0], status='in_progress', conclusion=None)]
    result, elapsed = _watch_queued(case, monkeypatch, jobs)
    assert result['etat'] == 'github_in_progress' and elapsed == 300
    assert not case.calls


def test_s4_relay_plan_finished_but_matrix_not_yet_visible_waits_without_local(case, monkeypatch):
    stage = ['only_plan']
    def jobs():
        rows = _queued_windows_jobs(case)
        if stage[0] == 'only_plan':
            return rows[:1]
        rows[1]['status'] = 'in_progress'
        return rows
    result, elapsed = _watch_queued(case, monkeypatch, jobs, on_sleep=lambda _: stage.__setitem__(0, 'worker'))
    assert result['etat'] == 'github_in_progress' and elapsed == 60
    assert not case.calls


def test_s4_relay_zero_delay_does_not_spam_plan_polling(case, monkeypatch):
    waits = []
    def jobs():
        return [dict(_queued_windows_jobs(case)[0], status='in_progress', conclusion=None)]
    result, elapsed = _watch_queued(case, monkeypatch, jobs, delay=0, on_sleep=waits.append)
    assert result['etat'] == 'github_in_progress' and elapsed == 300
    assert waits == [60, 120, 180, 240, 300]
    assert not case.calls


def test_s4_pr_success_does_not_certify_local_head_without_checkout_trace(case, monkeypatch):
    case.run.update(status='completed', conclusion='success', event='pull_request')
    jobs = _successful_jobs(case)
    monkeypatch.setattr(relay, '_get', lambda _: dict(total_count=len(jobs), jobs=jobs))
    result = check(case)
    assert result['etat'] == 'github_rapport_non_confirme'
    assert result['resultat_github'] == 'success' and result['portee_github'] == 'fusion_pr'
    assert result['raison'] == 'revision_fusion_pr_non_attestee'
    assert not case.calls


def test_s4_pr_failure_reports_merge_scope_without_attributing_a_local_defect(case, monkeypatch):
    case.run.update(status='completed', conclusion='failure', event='pull_request')
    monkeypatch.setattr(relay, '_get', lambda _: {'total_count': 1, 'jobs': [
        dict(id=42, name='tests (isolated)', conclusion='failure',
             steps=[dict(name='Tests (isolated)', conclusion='failure')])]})
    result = check(case)
    assert result['etat'] == 'github_failure' and result['portee_github'] == 'fusion_pr'
    assert not result['diagnostic_distant']['correction_automatique'] and not case.calls
