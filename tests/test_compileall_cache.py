"""The built-in syntax check must not pollute other checkers' evidence."""
from types import SimpleNamespace
import threading

import pytest
import orchestrator
import toolbox


def standard():
    return ['python.exe', '-m', 'compileall', *toolbox.CHECKERS[toolbox.BUILT_IN][4]]


def test_catalogue_compileall_redirects_only_its_generated_cache(tmp_path):
    argv = standard()
    box = SimpleNamespace(own=tmp_path / 'personnel')
    actual = orchestrator._isolated_compileall(argv, box)
    assert actual == [argv[0], '-X', 'pycache_prefix=' + str(box.own / 'temp' / 'compileall-cache'), *argv[1:]]
    assert argv == standard()


@pytest.mark.parametrize('argv', [
    ['python.exe', '-m', 'pytest', '.'],
    ['python.exe', '-m', 'compileall', '.'],
    ['python.exe', '-m', 'compileall', '-b', '.'],
    ['other.exe', *standard()[1:]],
    ['gitleaks.exe', 'dir', '.', '--redact'],
    [*standard(), '--legacy'],
])
def test_other_commands_are_never_transformed(tmp_path, argv):
    box = SimpleNamespace(own=tmp_path / 'personnel')
    assert orchestrator._isolated_compileall(argv, box) == argv


def test_measure_preserves_authorized_argv_and_gitleaks_scope(tmp_path, monkeypatch):
    checked, actual = [], []
    box = SimpleNamespace(own=tmp_path / 'personnel', copy=tmp_path / 'project', sid=None, mxc=False,
                          command=lambda argv, **_: (actual.append(list(argv)) or argv, {}))
    monkeypatch.setattr(orchestrator, 'run_allowlisted_command', lambda *args, **kwargs: SimpleNamespace(
        status='passed', returncode=0, stdout_tail='', stderr_tail='', duration_s=.1, error=''))
    compileall, gitleaks = standard(), ['gitleaks.exe', *toolbox.CHECKERS[toolbox.GITLEAKS][4]]
    results = orchestrator.run_commands(box.copy, [(compileall, 'compileall'), (gitleaks, 'Gitleaks')],
                                       threading.Event(), box=box, guard=lambda argv, tool: checked.append((argv, tool)))
    assert checked == [(compileall, 'compileall'), (gitleaks, 'Gitleaks')]
    assert [r['argv'] for r in results] == [compileall, gitleaks]
    assert actual[0][1:3] == ['-X', 'pycache_prefix=' + str(box.own / 'temp' / 'compileall-cache')]
    assert actual[1] == gitleaks
    assert all(r['status'] == 'passed' for r in results)
