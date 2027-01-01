"""The enclosed discovery plan must never pretend deferred tests were run."""

import pytest
from orchestrator_local import _adapt_pytest_for_enclosure, plan_pytest_for_enclosure

HEAD = ['python', '-m', 'pytest', '-q']
LEGACY = ('tests/test_enclosure.py', 'tests/test_reliability.py',
          'tests/test_selection.py', 'tests/test_mxc.py')


@pytest.fixture
def self_repo(tmp_path):
    marker = tmp_path / 'src/security/enclosure.py'
    marker.parent.mkdir(parents=True)
    marker.write_text('# test fixture only')
    for name in (*LEGACY, 'tests/test_regular.py', 'executor/tests/test_regular.py'):
        test = tmp_path / name
        test.parent.mkdir(exist_ok=True, parents=True)
        test.write_text('def test_ok(): pass')
    return tmp_path


@pytest.mark.parametrize('selection', [
    ['tests/test_regular.py'],
    ['tests/test_enclosure.py::test_real'],
    ['tests\\test_enclosure.py'],
    ['executor/tests'],
    ['-k', 'test_real'],
    ['--', 'tests/test_regular.py'],
])
def test_scoped_or_ambiguous_commands_do_not_get_unrelated_ignores(self_repo, selection):
    command = [*HEAD, *selection]
    assert _adapt_pytest_for_enclosure(self_repo, command) == command


def test_pytest_named_argument_does_not_make_another_command_pytest(self_repo):
    command = ['git', 'show', 'docs/pytest-notes.txt']
    assert _adapt_pytest_for_enclosure(self_repo, command) == command


def test_automatic_discovery_deferrals_reported_with_exact_paths_and_reasons(self_repo):
    command = [*HEAD, '--import-mode=importlib', 'tests', 'executor/tests']
    plan = plan_pytest_for_enclosure(self_repo, command)
    assert plan.command == (*command, *('--ignore=' + name for name in LEGACY))
    assert tuple(name for name, _ in plan.deferred) == LEGACY
    assert all(reason and 'non ex\u00e9cut\u00e9' in reason for _, reason in plan.deferred)
    assert command == [*HEAD, '--import-mode=importlib', 'tests', 'executor/tests']
    assert 'non d\u00e9montr\u00e9' in dict(plan.deferred)['tests/test_reliability.py']


def test_existing_exclusions_reported_without_duplicating_flags(self_repo):
    command = [*HEAD, '--ignore=tests/test_selection.py']
    plan = plan_pytest_for_enclosure(self_repo, command)
    assert tuple(name for name, _ in plan.deferred) == LEGACY
    assert 'd\u00e9j\u00e0 pr\u00e9sente' in dict(plan.deferred)['tests/test_selection.py']
    assert plan.command.count('--ignore=tests/test_selection.py') == 1
    command = [*HEAD, '--ignore', 'tests']
    assert plan_pytest_for_enclosure(self_repo, command).command == tuple(command)
    assert plan_pytest_for_enclosure(self_repo, command).deferred == ()


@pytest.mark.parametrize('automatic,enclosed', [(False, True), (True, False)])
def test_personal_or_host_command_never_adapted(self_repo, automatic, enclosed):
    plan = plan_pytest_for_enclosure(self_repo, HEAD, enclosed, automatic=automatic)
    assert plan.command == tuple(HEAD) and plan.deferred == ()


def test_missing_legacy_suite_is_not_claimed_deferred(self_repo):
    (self_repo / LEGACY[-1]).unlink()
    plan = plan_pytest_for_enclosure(self_repo, HEAD)
    assert tuple(name for name, _ in plan.deferred) == LEGACY[:-1]


def test_other_project_is_not_adapted_even_with_matching_test_names(tmp_path):
    (tmp_path / 'tests').mkdir()
    (tmp_path / LEGACY[0]).touch()
    plan = plan_pytest_for_enclosure(tmp_path, HEAD)
    assert plan.command == tuple(HEAD) and plan.deferred == ()


def test_known_context_flags_keep_scope(self_repo):
    command = [*HEAD, '-p', 'no:cacheprovider', '--rootdir=.', '--import-mode', 'append', 'tests']
    plan = plan_pytest_for_enclosure(self_repo, command)
    assert plan.command == (*command, *('--ignore=' + name for name in LEGACY))
    assert len(plan.deferred) == 4


def test_empty_legacy_inputs_preserved(self_repo):
    assert _adapt_pytest_for_enclosure(self_repo, None) is None
    assert _adapt_pytest_for_enclosure(self_repo, ()) == ()
    assert plan_pytest_for_enclosure(self_repo, None).command == ()


def test_orchestrator_keeps_deferred_proof_missing_in_readiness_and_verification(self_repo, monkeypatch):
    from contextlib import nullcontext
    import orchestrator
    from test_decision import selection_engine
    engine, run = selection_engine(self_repo)
    monkeypatch.setenv('AI_COORDINATOR_ENCEINTE', 'mxc')
    monkeypatch.setattr(orchestrator, 'Enclosure', lambda *args: nullcontext())
    seen = []
    def measurement(box, mission, folder, commands, tools, control, watch):
        seen.extend(commands)
        return [{'command': 'ordinary test', 'status': 'passed', 'code': 0, 'duration_s': 1, 'output': ''}]
    engine._probe_in = measurement
    engine._verify_in = measurement
    baseline = engine._readiness(run, None, None)
    result = engine._verify(run, None, None)
    for records in (baseline, result):
        waiting = [row for row in records if row.get('deferred')]
        assert len(waiting) == len(LEGACY)
        assert [row['argv'][-1] for row in waiting] == list(LEGACY)
        assert all(not orchestrator.verification_finished(row) and not orchestrator.launched(row) for row in waiting)
        assert all(row['status'] == 'error' and row['nature'] == 'non_execute' for row in waiting)
        detail = orchestrator.verification_detail(run, records)['text']
        assert 'contr\u00f4le diff\u00e9r\u00e9' in detail and all(name in detail for name in LEGACY)
    run['baseline'] = baseline
    run['tests'] = {'results': result}
    assert len(engine._cut(run)) == len(LEGACY)
    assert engine._recheck_candidates(run) == []  # no pointless repetition of the same excluded files
    assert engine._failures(run) == []  # no invented new defects
    assert all(any(name in arg for arg in seen[0]) for name in LEGACY)
    assert len(seen) == 2  # only the actual command, no implicit host launch


def test_deferred_rows_are_not_duplicated_when_verifying_again(self_repo, monkeypatch):
    from contextlib import nullcontext
    import orchestrator
    from test_decision import selection_engine
    engine, run = selection_engine(self_repo)
    monkeypatch.setenv('AI_COORDINATOR_ENCEINTE', 'mxc')
    monkeypatch.setattr(orchestrator, 'Enclosure', lambda *args: nullcontext())
    prior = engine._planned(run, self_repo, report_deferred=True)[2]
    engine._verify_in = lambda *args: prior + [{'command': 'ordinary', 'status': 'passed'}]
    assert len([r for r in engine._verify(run, None, None) if r.get('deferred')]) == len(LEGACY)
