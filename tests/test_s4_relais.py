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
    run = dict(id=9, head_sha=sha, path='.github/workflows/validation.yml',
               status='queued', run_attempt=1, event='push', created_at='2026-01-01T10:00:00Z')
    calls = []
    result = dict(status='passed', output='1 passed in 0.1s', duration_s=0.1)

    def launch(clone, commands, stop):
        assert clone != root and sh(clone, 'rev-parse', 'HEAD') == sha
        calls.append(commands)
        return [result]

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


@pytest.mark.parametrize('complete', [True, False])
def test_remote_report_required(case, monkeypatch, complete):
    case.run.update(status='completed', conclusion='success', event='push')
    merge = dict(name='Merge JUnit reports and verify exact nodeid coverage', conclusion='success')
    jobs = [dict(name=n, conclusion='success', steps=[merge] if complete else [])
            for n in ('plan', 'tests (isolated)', 'report')]
    monkeypatch.setattr(relay, '_get', lambda url: dict(total_count=3, jobs=jobs))
    assert check(case)['etat'] == ('github_success' if complete else 'github_rapport_non_confirme')
    assert not case.calls


def test_remote_state_takes_priority_even_when_local_finishes_before_watcher(case, monkeypatch):
    def launch(*args):
        case.calls.append('local')
        case.run.update(status='completed', conclusion='failure')
        return [case.result]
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
    monkeypatch.setattr(relay, 'run_commands', lambda *args: [case.result])
    assert check(case)['etat'] == 'local_reussi'
    assert seen == ['test_example.py']


def test_local_environment_change_during_run_invalidates_the_result(case, monkeypatch):
    version = [1]
    monkeypatch.setattr(relay, '_print', lambda _: list(version))
    def launch(*args):
        version[0] = 2
        return [case.result]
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
    case.result.update(status='passed', output='1 passed in 0.1s', enceinte=False, failed=[])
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
