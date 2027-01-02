"""Captured Git setup failures remain failures and retain a bounded diagnostic."""
import json
import subprocess
import unittest
from types import SimpleNamespace

import pytest

from conftest import GIT_FAILURE_SECTION, _git_failure_diagnostic, pytest_runtest_makereport


NODE = 'tests/test_example.py::TestFixture::test_one'


def failure(cmd=('git', '-C', 'witness', '-c', 'user.name=T', 'init'), stderr=b'cannot lock ref HEAD'):
    raise subprocess.CalledProcessError(1, cmd, stderr=stderr)


def captured(callback):
    with pytest.raises(subprocess.CalledProcessError) as error:
        callback()
    return error


@pytest.mark.parametrize('when', ['setup', 'call', 'teardown'])
def test_literal_git_stderr_reports_exact_node_and_phase(when):
    diagnostic = _git_failure_diagnostic(NODE, when, captured(failure))
    assert diagnostic == {'nodeid': NODE, 'phase': when, 'operation': 'init',
                          'rc': 1, 'stderr': 'cannot lock ref HEAD'}


@pytest.mark.parametrize('when', ['setup', 'teardown'])
def test_unittest_phase_is_the_actual_dispatch_frame(when):
    class Fixture(unittest.TestCase):
        def setUp(self):
            failure()
        def tearDown(self):
            failure()
    callback = Fixture()._callSetUp if when == 'setup' else Fixture()._callTearDown
    assert _git_failure_diagnostic(NODE, 'call', captured(callback))['phase'] == when


def test_method_name_alone_does_not_make_an_error_setup():
    def setUp():
        failure()
    assert _git_failure_diagnostic(NODE, 'call', captured(setUp))['phase'] == 'call'


@pytest.mark.parametrize('cmd', ['git init', ('other', 'init'), ('not-git.exe', 'init'), ()])
def test_ambiguous_or_non_git_command_is_not_enriched(cmd):
    assert _git_failure_diagnostic(NODE, 'setup', captured(lambda: failure(cmd))) is None


def test_unrecognised_git_global_option_does_not_claim_an_operation():
    cmd = ('git.exe', '--ambiguous-option', 'init')
    assert _git_failure_diagnostic(NODE, 'setup', captured(lambda: failure(cmd)))['operation'] is None


def test_text_stderr_is_redacted_and_bounded():
    secret = 'ghp_' + 'X'*30
    raw = 'prefix '*1000 + 'password ' + secret
    error = captured(lambda: failure(stderr=raw))
    text = _git_failure_diagnostic(NODE, 'setup', error)['stderr']
    assert secret not in text and '[JETON_MASQUE]' in text
    assert len(text.encode('utf-8')) < 2200


@pytest.mark.parametrize('stderr', [None, '', b''])
def test_no_stderr_adds_no_diagnostic(stderr):
    assert _git_failure_diagnostic(NODE, 'setup', captured(lambda: failure(stderr=stderr))) is None


def test_hook_adds_only_a_section_and_keeps_failed_state():
    report = SimpleNamespace(nodeid=NODE, when='setup', failed=True, sections=[])
    call = SimpleNamespace(excinfo=captured(failure))
    hook = pytest_runtest_makereport(None, call)
    next(hook)
    with pytest.raises(StopIteration):
        hook.send(SimpleNamespace(get_result=lambda: report))
    assert report.failed is True
    assert report.sections[0][0] == GIT_FAILURE_SECTION
    assert json.loads(report.sections[0][1]) == _git_failure_diagnostic(NODE, 'setup', call.excinfo)


def test_hook_does_not_enrich_a_non_failed_report():
    report = SimpleNamespace(nodeid=NODE, when='call', failed=False, sections=[])
    hook = pytest_runtest_makereport(None, SimpleNamespace(excinfo=captured(failure)))
    next(hook)
    with pytest.raises(StopIteration):
        hook.send(SimpleNamespace(get_result=lambda: report))
    assert report.failed is False and not report.sections
