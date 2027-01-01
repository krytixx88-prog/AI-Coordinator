"""A complement cannot silently pass omitted files or widen authority."""
import pytest

from check_scope import context_flags, partition_complement


HEAD = ('python', '-m', 'pytest')
COMMON = ('tests/test_structure.py', 'tests/test_enclosure.py', 'tests/test_gui_unclassified.py')


def test_only_explicit_capability_evidence_defers_a_file():
    result = partition_complement(HEAD, (*HEAD, '--import-mode=importlib'), COMMON,
                                  {'tests/test_enclosure.py': 'Requires host-side MXC qualification'})
    assert result.command == (*HEAD, '-q', '--import-mode=importlib', '--rootdir=.',
                              COMMON[0], COMMON[2])
    assert result.deferred == ((COMMON[1], 'Requires host-side MXC qualification'),)


def test_no_proven_reason_preserves_every_test_and_order():
    result = partition_complement(HEAD, HEAD, (*COMMON, COMMON[0]),
                                  {'tests/test_enclosure.py': ''})
    assert result.command == (*HEAD, '-q', '--rootdir=.', *COMMON)
    assert result.deferred == ()


def test_no_command_when_every_candidate_needs_host():
    result = partition_complement(HEAD, HEAD, COMMON, {f: 'explicit host fixture' for f in COMMON})
    assert not result.command
    assert tuple(f for f, _ in result.deferred) == COMMON


def test_persists_import_mode_not_unrelated_selectors_or_plugin_loads():
    original = (*HEAD, '--import-mode', 'append', '-k', 'test_a',
                '--import-mode=importlib', '--ignore=tests/x', '-p', 'anything',
                '-p', 'no:cacheprovider', '-m', 'fast', 'tests/test_a.py')
    assert context_flags(original) == ('--import-mode=importlib', '-p', 'no:cacheprovider')
    assert partition_complement(HEAD, original, COMMON).command[-3:] == COMMON
    assert context_flags((*HEAD, '--', '--import-mode=prepend')) == ()


@pytest.mark.parametrize('bad', ['../test_a.py', 'C:/tests/test_a.py',
                                  '/tests/test_a.py', '-p/test_a.py', '@params/test_a.py', '--help'])
def test_nonproject_or_option_paths_rejected(bad):
    with pytest.raises(ValueError):
        partition_complement(HEAD, HEAD, [bad])


def test_windows_paths_are_normalized_without_mutating_sources():
    original = [*HEAD, '--import-mode', 'importlib']
    files = [r'tests\test_a.py', 'tests/test_b.py']
    source = {'tests/test_a.py': 'explicit evidence'}
    result = partition_complement(HEAD, original, files, source)
    assert result.deferred == (('tests/test_a.py', 'explicit evidence'),)
    assert result.command[-1] == 'tests/test_b.py'
    assert files[0] == r'tests\test_a.py'
    assert source == {'tests/test_a.py': 'explicit evidence'}


def test_personal_complement_preserves_real_command_and_named_proofs(tmp_path, monkeypatch):
    import orchestrator
    from test_decision import selection_engine, supplied, verify
    root = tmp_path
    for name in ('test_direct.py', 'test_other.py'):
        (root / name).write_text('import module\n', encoding='utf-8')
    (root / 'module.py').write_text('PASS = 1\n', encoding='utf-8')
    engine, run = selection_engine(root)
    original = [*HEAD, '-q', '--import-mode=importlib', '-p', 'no:cacheprovider', 'test_direct.py']
    run.update(commands=[original], tools={'commandes_personnelles': True}, head_sha='apres')
    tracked = 'module.py\ntest_direct.py\ntest_other.py'
    engine._git = lambda _where, *args: 'module.py' if args[0] == 'diff' else tracked
    seen = supplied(monkeypatch, {'status': 'passed'}, {'status': 'passed'})
    results = verify(engine, run, root)
    complement = [*HEAD, '-q', '--import-mode=importlib', '-p', 'no:cacheprovider',
                  '--rootdir=.', 'test_other.py']
    assert [argv for _, argv in seen] == [original, complement]
    assert run['commands'] == [original] and len(results) == 2
    assert orchestrator._named_test_files(complement) == ['test_other.py']


def test_origin_and_retest_retain_the_complement_context(tmp_path, monkeypatch):
    import orchestrator
    from types import SimpleNamespace
    engine = orchestrator.Orchestrator.__new__(orchestrator.Orchestrator)
    run = {'id': 'r', 'base_sha': 'before', 'head_sha': 'after'}
    engine._checkout = lambda *a: tmp_path
    name = 'tests/test_case.py'
    (tmp_path / 'tests').mkdir()
    (tmp_path / name).write_text('def test_x(): pass\n', encoding='utf-8')
    node = name + '::test_x'
    measured = []
    def origin(run, result, folder, head, present, *args):
        measured.append(head)
        assert present == [name]
        return set()
    engine._origin_tests = origin
    trials = []
    def commands(folder, items, *args):
        trials.extend(argv for argv, _ in items)
        return [{'status': 'failed', 'output': '', 'failed': [node]}]
    monkeypatch.setattr(orchestrator, 'run_commands', commands)
    argv = [*HEAD, '-q', '--import-mode=importlib', '-p', 'no:cacheprovider', '--rootdir=.', name]
    result = {'failed': [node]}
    engine._tell_apart(run, result, argv, {}, SimpleNamespace(event=None), None)
    assert measured == [[*HEAD, '--import-mode=importlib', '-p', 'no:cacheprovider']]
    assert trials == [[*argv[:-1], node]]
    assert result['nouveaux'] == [node]


def test_named_proofs_do_not_accept_arbitrary_context_options():
    import orchestrator
    assert orchestrator._named_test_files([*HEAD, '-q', '-p', 'arbitrary_plugin',
                                           '--rootdir=.', 'tests/test_x.py']) == []


def test_safe_nested_minus_directory_is_not_silently_lost():
    path = 'tests/-fixtures/test_a.py'
    result = partition_complement(HEAD, HEAD, [path])
    assert result.command[-1] == path and not result.deferred
