"""Outils de test partages : declares ici une seule fois, pytest les fournit a chaque fichier."""
import json
from pathlib import PureWindowsPath
import re
import subprocess
import unittest

import pytest
from ai_coordinator.executor.report import redact_secrets, tail_utf8

from test_agents import agent_workspace  # noqa: F401
from test_orchestrator import world  # noqa: F401


GIT_FAILURE_SECTION = 'Git fixture diagnostic (JSON)'
_GIT_VALUE_OPTIONS = ('-C', '-c', '--git-dir', '--work-tree')


def _git_operation(cmd):
    """Only a literal Git command with understood global options names an operation."""
    words = iter(map(str, cmd[1:]))
    for word in words:
        if word in _GIT_VALUE_OPTIONS:
            if next(words, None) is None:
                return None
            continue
        if word.startswith(('--git-dir=', '--work-tree=')):
            continue
        if word in ('--no-pager', '--no-replace-objects', '--literal-pathspecs'):
            continue
        return word if re.fullmatch(r'[a-z][a-z0-9-]*', word) else None
    return None


def _git_failure_diagnostic(nodeid, when, excinfo):
    """Expose captured stderr; this is a diagnostic, not an environmental verdict."""
    if excinfo is None or not isinstance(exc := excinfo.value, subprocess.CalledProcessError):
        return None
    cmd, stderr = exc.cmd, exc.stderr
    if (not isinstance(cmd, (list, tuple)) or not cmd
            or PureWindowsPath(str(cmd[0])).name.casefold() not in ('git', 'git.exe')
            or not isinstance(stderr, (str, bytes)) or not stderr):
        return None
    # pytest reports unittest setup/teardown failures in its call phase. Identify
    # the standard-library dispatch frames, not a string or a test function name.
    if when == 'call':
        frames = {entry.frame.raw.f_code for entry in excinfo.traceback}
        if unittest.TestCase._callSetUp.__code__ in frames:
            when = 'setup'
        elif unittest.TestCase._callTearDown.__code__ in frames:
            when = 'teardown'
    text = stderr.decode('utf-8', 'replace') if isinstance(stderr, bytes) else stderr
    return {'nodeid': redact_secrets(nodeid), 'phase': when, 'operation': _git_operation(cmd),
            'rc': exc.returncode, 'stderr': tail_utf8(text, 2048)}


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.failed and (diagnostic := _git_failure_diagnostic(report.nodeid, report.when, call.excinfo)):
        report.sections.append((GIT_FAILURE_SECTION, json.dumps(diagnostic, ensure_ascii=True)))
