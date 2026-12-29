"""Parallel groups of the application's own pytest command: same tests, same states as in one process, nothing hidden."""
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

import groupes
import orchestrator
from enclosure import Enclosure, NoWalls

APP = [sys.executable, '-m', 'pytest', '-q']      # the form detect_commands gives

PROJECT = {
    'calc.py': 'def add(a, b):\n    return a + b\n',
    'test_a.py': ('import pytest\nfrom calc import add\n\n\n@pytest.mark.parametrize("a, b, total", [(1, 2, 3), (2, 2, 4)])\n'
                  'def test_add(a, b, total):\n    assert add(a, b) == total\n\n\n'
                  'def test_tmp(tmp_path):\n    (tmp_path / "f.txt").write_text("x")\n    assert (tmp_path / "f.txt").read_text() == "x"\n'),
    'test_b.py': ('import pytest\nfrom calc import add\n\n\ndef test_zero():\n    assert add(0, 0) == 0\n\n\n'
                  '@pytest.mark.skip(reason="ignoré exprès")\ndef test_skipped():\n    assert False\n'),
    'test_c.py': 'from calc import add\n\n\nclass TestSum:\n    def test_neg(self):\n        assert add(-1, 1) == 0\n',
    'sub/test_d.py': 'from calc import add\n\n\ndef test_big():\n    assert add(10, 5) == 15\n',
}


class Box:
    """An enclosure that only gives each command its environment: the commands run as plain processes."""

    def __init__(self, copy, home, mxc=False):
        self.copy, self.own, self.sid, self.mxc = Path(copy), Path(home) / 'personnel', None, mxc
        (self.own / 'temp').mkdir(parents=True)
        self.seen = []

    def command(self, argv, plain=False, temp=None):
        temp = Path(temp) if temp else self.own / 'temp'
        self.seen.append(([str(w) for w in argv], temp))
        return [str(w) for w in argv], {**dict.fromkeys(('TEMP', 'TMP', 'TMPDIR'), str(temp)), 'PYTHONPATH': str(self.copy)}


def project(tmp_path, files=PROJECT):
    root = tmp_path / 'projet'
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding='utf-8')
    return root, Box(root, tmp_path / 'enceinte')


def serial(root, tmp_path):
    """(states read from JUnit, failed names, output) of the same tests in one process."""
    report = tmp_path / 'serie.xml'
    env = {k: v for k, v in os.environ.items() if not k.startswith('PYTEST')} | {'PYTHONPATH': str(root)}
    done = subprocess.run([*APP, '--rootdir=.', '-p', 'no:cacheprovider', f'--junitxml={report}',
                           f'--basetemp={tmp_path / "serie-base"}'], cwd=root, env=env, capture_output=True, text=True, timeout=300)
    output = done.stdout + done.stderr
    return states(groupes.read_junit(report)), orchestrator.failed_tests(output) if done.returncode else None, output


def states(report):
    return {key: state for key, (state, _seconds) in report.items()}      # durations differ from one run to the next


def grouped_states(box):
    found = {}
    for report in sorted(box.own.glob('temp/groupes-*/groupe-*/rapport.xml')):
        found.update(states(groupes.read_junit(report)))
    return found


def test_the_junit_name_of_a_test_follows_pytest():
    assert groupes.junit_key('sub/test_d.py::TestC::test_x[1-a::b]') == ('sub.test_d.TestC', 'test_x[1-a::b]')
    assert groupes.junit_key('test_a.py::test_add') == ('test_a', 'test_add')


def test_files_are_dealt_the_same_way_every_time_by_duration_then_by_count():
    counts = {'a.py': 10, 'b.py': 1, 'c.py': 1, 'd.py': 1}
    first = groupes.balance(list(counts), 2, counts)
    assert first == groupes.balance(list(reversed(counts)), 2, counts) == [['a.py'], ['b.py', 'c.py', 'd.py']]
    # Measured durations come first; an unmeasured file is converted at the rate seen on the others.
    timed = groupes.balance(list(counts), 2, counts, {'a.py': 1.0, 'b.py': 30.0})
    assert timed == [['b.py'], ['a.py', 'c.py', 'd.py']]
    assert groupes.balance(['a.py'], 4, {'a.py': 1}) == [['a.py']]


def test_groups_give_the_same_tests_and_states_as_one_process_and_each_has_its_own_folders(tmp_path, monkeypatch):
    root, box = project(tmp_path)
    monkeypatch.setattr(groupes, '_clean', lambda place: None)       # the reports stay readable for the comparison
    result, why, spent = groupes.run_groups(box, APP, threading.Event(), 600, cores=4)
    assert why == '' and result['status'] == 'passed', result['output']
    expected, _, _ = serial(root, tmp_path)
    assert grouped_states(box) == expected and len(expected) == 7
    grouped = result['groupes']
    assert grouped['nombre'] == 4 and grouped['essais'] == 7
    assert sorted(f for g in grouped['fichiers'] for f in g) == ['sub/test_d.py', 'test_a.py', 'test_b.py', 'test_c.py']
    assert grouped['etats']['test_b.py'] == {'passed': 1, 'skipped': 1}
    assert set(result) >= {'command', 'argv', 'status', 'code', 'duration_s', 'output'} and 'failed' not in result
    assert result['duration_s'] == pytest.approx(spent, abs=1)
    assert orchestrator.tally(result)[0] == '6 réussis, 1 ignorés'      # one last line for all the groups
    runs = [(argv, temp) for argv, temp in box.seen if '--collect-only' not in argv]
    bases = {w for argv, _ in runs for w in argv if w.startswith('--basetemp=')}
    reports = {w for argv, _ in runs for w in argv if w.startswith('--junitxml=')}
    assert len(runs) == len(bases) == len(reports) == len({temp for _, temp in runs}) == 4
    assert all(['-p', 'no:cacheprovider'] == argv[argv.index('-p'):argv.index('-p') + 2] for argv, _ in runs)
    assert all(temp.is_relative_to(box.own / 'temp') for _, temp in runs)
    assert not (root / '.pytest_cache').exists()


def test_a_defect_is_found_the_same_way_in_groups_and_in_one_process(tmp_path, monkeypatch):
    root, box = project(tmp_path, {**PROJECT, 'calc.py': 'def add(a, b):\n    return a - b\n'})
    monkeypatch.setattr(groupes, '_clean', lambda place: None)
    result, _, _ = groupes.run_groups(box, APP, threading.Event(), 600, cores=4)
    expected, names, _ = serial(root, tmp_path)
    assert result['status'] == 'failed' and names and result['failed'] == names
    assert grouped_states(box) == expected
    assert 'test_a.py::test_add[1-2-3]' in result['failed'] and 'test_c.py::TestSum::test_neg' in result['failed']
    total = orchestrator.TOTAL.findall(result['output'])[-1]
    assert '4 failed' in total and '2 passed' in total and '1 skipped' in total


def test_a_test_missing_from_the_reports_makes_the_check_incomplete_never_passed(tmp_path, monkeypatch):
    root, box = project(tmp_path)
    real, dropped = groupes.read_junit, []

    def lose_one(path):
        found = real(path)
        if found and not dropped:
            dropped.append(next(iter(found)))
            del found[dropped[0]]
        return found
    monkeypatch.setattr(groupes, 'read_junit', lose_one)
    result, _, _ = groupes.run_groups(box, APP, threading.Event(), 600, cores=4)
    assert result['status'] == 'error' and result['code'] == 0 and 'failed' not in result
    assert result['incomplet']['manquants'] == 1 and 'incomplète' in result['output']
    assert orchestrator.nature(result) == 'non_execute'


def test_a_group_that_stops_without_naming_its_tests_is_incomplete(tmp_path):
    files = {**PROJECT, 'test_crash.py': 'import os\n\n\ndef test_boom():\n    os._exit(3)\n\n\ndef test_after():\n    pass\n'}
    root, box = project(tmp_path, files)
    result, _, _ = groupes.run_groups(box, APP, threading.Event(), 600, cores=4)
    assert result['status'] == 'error' and result['code'] == 3 and 'failed' not in result
    assert result['incomplet']['manquants'] >= 2


SLOW = {'test_un.py': 'import time\n\n\ndef test_wait():\n    time.sleep(120)\n',
        'test_deux.py': 'import time\n\n\ndef test_wait():\n    time.sleep(120)\n'}


def test_a_stop_ends_every_group(tmp_path):
    root, box = project(tmp_path, SLOW)
    stop, start, timers = threading.Event(), time.monotonic(), []

    def watch(text):        # asked while every group is already running
        if text and text.startswith('Lance pytest'):
            timers.append(threading.Timer(3, stop.set))
            timers[-1].start()
    result, _, _ = groupes.run_groups(box, APP, stop, 600, cores=2, watch=watch)
    assert timers and result['status'] == 'interrupted' and time.monotonic() - start < 60


def test_the_limit_covers_the_whole_grouped_command(tmp_path):
    root, box = project(tmp_path, SLOW)
    start = time.monotonic()
    result, _, _ = groupes.run_groups(box, APP, threading.Event(), 8, cores=2)
    assert result['status'] == 'timeout' and time.monotonic() - start < 8 + 30
    assert orchestrator.timed_out(result)


def test_what_cannot_be_grouped_is_said_and_left_to_one_process(tmp_path):
    root, box = project(tmp_path)
    assert groupes.run_groups(box, APP, threading.Event(), 600, cores=1)[:2] == (None, 'moins de 2 cœurs')
    mxc_box = Box(root, tmp_path / 'autre', mxc=True)
    result, why, _ = groupes.run_groups(mxc_box, APP, threading.Event(), 600, cores=4)
    assert result['status'] == 'passed' and mxc_box.seen      # MXC groups too, each with its own temporary folder
    lone, lone_box = project(tmp_path / 'seul', {'calc.py': PROJECT['calc.py'], 'test_a.py': PROJECT['test_a.py']})
    assert groupes.run_groups(lone_box, APP, threading.Event(), 600, cores=4)[:2] == (None, 'un seul fichier d’essais')
    broken, broken_box = project(tmp_path / 'casse', {**PROJECT, 'test_e.py': 'import introuvable_xyz\n'})
    result, why, _ = groupes.run_groups(broken_box, APP, threading.Event(), 600, cores=4)
    assert result is None and why == 'collecte en échec'


def test_only_the_application_forms_of_pytest_can_be_grouped():
    assert orchestrator._app_pytest(APP)
    assert orchestrator._app_pytest([*APP, '--ignore=sub/test_x.py'])
    assert orchestrator._app_pytest([*APP, '--ignore=sub/test_x.py', '--rootdir=.', 'test_a.py', 'check_b.py'])
    assert not orchestrator._app_pytest([*APP, 'test_a.py'])                      # one file set apart: as it is
    assert not orchestrator._app_pytest([*APP, '-p', 'no:cacheprovider'])          # a personal form
    assert not orchestrator._app_pytest([sys.executable, '-m', 'unittest', 'discover', '-s', '.'])
    assert not orchestrator._app_pytest(['npm', 'test'])
    assert not orchestrator._app_pytest([*APP, '--rootdir=.', '-x', 'test_a.py'])


def test_a_command_temp_folder_stays_inside_the_enclosure(tmp_path):
    box = Enclosure(tmp_path / 'projet')
    assert box._temp(None) == box.own / 'temp'
    assert box._temp(box.own / 'temp' / 'groupe-1') == box.own / 'temp' / 'groupe-1'
    for wrong in (tmp_path / 'ailleurs', box.own / 'temp', Path('relatif'), box.own / 'temp' / '..' / '..' / 'x'):
        with pytest.raises(NoWalls):
            box._temp(wrong)
