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


GIT_ERROR = "error: cannot lock ref 'HEAD': unable to create directory for C:/box/temp/.git/HEAD\n"
BLOCKED_NODE = 'tests/test_setup.py::test_new'
ASSERTION_NODE = 'tests/test_other.py::test_assertion'


def diagnostic(node=BLOCKED_NODE, **overrides):
    import json
    row = dict(nodeid=node, phase='setup', operation='init', rc=1, stderr=GIT_ERROR) | overrides
    return '------------------------ Git fixture diagnostic (JSON) ------------------------\n' + json.dumps(row) + '\n'


def test_git_setup_parser_matches_failed_node_and_exact_operation_phase():
    from check_scope import git_init_setup_failures
    output = diagnostic() + diagnostic(ASSERTION_NODE, phase='call')
    assert git_init_setup_failures(output, [BLOCKED_NODE, ASSERTION_NODE]) == [BLOCKED_NODE]
    assert git_init_setup_failures(output, [ASSERTION_NODE]) == []
    assert git_init_setup_failures(diagnostic() + diagnostic(), [BLOCKED_NODE]) == []
    assert git_init_setup_failures(diagnostic(operation='clone'), [BLOCKED_NODE]) == []
    assert git_init_setup_failures(diagnostic(stderr='unrelated permission denied'), [BLOCKED_NODE]) == []
    assert git_init_setup_failures(diagnostic().replace('Git fixture', 'unrelated'), [BLOCKED_NODE]) == []


def test_probe_requires_independent_matching_git_failure():
    import json
    from check_scope import git_init_probe_confirms
    def reply(rc, stderr):
        return 'AIC_GIT_INIT_PROBE_JSON '+json.dumps(dict(rc=rc,stderr=stderr))
    assert git_init_probe_confirms(reply(1,GIT_ERROR), 0)
    assert not git_init_probe_confirms(reply(0,GIT_ERROR), 0)
    assert not git_init_probe_confirms(reply(1,GIT_ERROR), 1)
    assert not git_init_probe_confirms(reply(1,'different error'), 0)
    assert not git_init_probe_confirms(reply(1,GIT_ERROR)+'\n'+reply(1,GIT_ERROR), 0)


@pytest.mark.parametrize('confirmed', [True, False])
def test_real_assertion_survives_independent_probe_and_unverified_result_is_locked(tmp_path, monkeypatch, confirmed):
    import json
    import threading
    from types import SimpleNamespace
    import orchestrator
    output = diagnostic() + f'ERROR {BLOCKED_NODE} - fixture error\nFAILED {ASSERTION_NODE} - assertion\n1 failed, 1 error in 1.0s\n'
    calls=[]
    box=SimpleNamespace(command=lambda argv: (argv, {}),mxc=False,copy=tmp_path,sid='same-box')
    def run(spec, **kwargs):
        calls.append((spec.argv, kwargs['container']))
        if len(calls)==1:
            return SimpleNamespace(status='failed',returncode=1,stderr_tail='',stdout_tail=output,error='',duration_s=1)
        payload='AIC_GIT_INIT_PROBE_JSON '+json.dumps(dict(rc=1 if confirmed else 0,stderr=GIT_ERROR if confirmed else ''))
        return SimpleNamespace(status='passed',returncode=0,stderr_tail='',stdout_tail=payload,error='',duration_s=1)
    monkeypatch.setattr(orchestrator,'run_allowlisted_command',run)
    argv=['python','-c','import pytest; pytest.main([])']
    result=orchestrator.run_commands(tmp_path,[(argv,None)],threading.Event(),box=box)[0]
    assert result['status']=='failed' and set(result['failed'])=={BLOCKED_NODE,ASSERTION_NODE}
    assert len(calls)==2 and all(sid=='same-box' for _,sid in calls)
    assert calls[1][0][1:5]==('-I','-B','-c',orchestrator.GIT_INIT_PROBE)
    assert result.get('git_setup_blocked',[])==([BLOCKED_NODE] if confirmed else [])
    engine=orchestrator.Orchestrator.__new__(orchestrator.Orchestrator)
    engine._tell_apart({},result,argv,{},None,None)
    assert result['nouveaux']==([ASSERTION_NODE] if confirmed else sorted([BLOCKED_NODE,ASSERTION_NODE]))
    run={'baseline':[], 'tests':{'results':[result]}}
    assert ASSERTION_NODE in engine._failures(run)[0]
    if confirmed:
        assert result['non_verifies']==[BLOCKED_NODE] and engine._cut(run)==[result]
        assert engine._recheck_candidates(run)==[]
    else:
        assert not result.get('non_verifies')
