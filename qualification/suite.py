"""Run one complete Windows qualification, or a named subset, in isolated pytest processes."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
# Deadlines must be exercised at idle, unchanged, before starting parallel work.
SERIAL = ('test_a_stop_ends_every_process', 'test_graceful_stop_kills_tree',
          'test_fermer_pendant', 'test_les_tests_lances_a_la_main_s_arretent',
          'test_fermer_quand', 'test_process_input_output_and_cancel', 'test_process_timeout_kills',
          'test_a_stop_does_not_wait', 'test_a_stop_is_obeyed', 'test_command_timeout_kills')


def weight(key, history):
    if key in history:
        return history[key]
    if 'parcours_complet' in key or 'second_correction' in key or 'only_judge' in key:
        return 80
    return {'test_reliability.py': 18, 'test_orchestrator.py': 20, 'test_controle_final.py': 24,
            'test_adoption.py': 18, 'test_fiabilite.py': 14, 'test_decision.py': 12,
            'test_gui_coordination.py': 5, 'test_enclosure.py': 7, 'test_qualification.py': 10,
            'test_mxc.py': 4, 'test_selection.py': 8}.get(Path(key.split('::')[0]).name, 1)


def usable_times(summary):
    # Early failures and skips underestimate the next successful run.
    # summarize already checks exit codes, including empty groups with exit 5.
    if summary.get('errors') or any(c not in (0, 5) for c in summary.get('codes', {}).values()):
        return {}
    skipped = set(summary.get('skipped', []))
    return {k: v for k, v in summary['times'].items() if k not in skipped}


def balance(keys, n, history):
    loads = [0.] * n
    plan = {}
    for key in sorted(keys, key=lambda x: -weight(x, history)):
        if any(s in key for s in SERIAL):
            plan[key] = -1
        else:
            group = loads.index(min(loads))
            plan[key] = group
            loads[group] += max(.01, weight(key, history))
    return plan


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf8')


def read(path):
    return json.loads(path.read_text(encoding='utf8'))


def identity(item):
    return item.path.relative_to(ROOT).as_posix() + '::' + item.nodeid.split('::', 1)[-1]


class Group:
    def __init__(self, args):
        from qualification.mesures import Measures
        self.args = args
        self.metrics = Measures()
        self.rows = {}
        self.started = time.perf_counter()
        self.log = (args.out / f'{args.worker}.jsonl').open('x', encoding='utf8')
        self.metrics.install()

    def pytest_collection_modifyitems(self, config, items):
        a = self.args
        keys = [identity(t) for t in items]
        self.ids = {t.nodeid: k for t, k in zip(items, keys)}
        if not keys or len(self.ids) != len(keys) or len(set(keys)) != len(keys):
            raise ValueError('Empty or ambiguous collection')
        if a.worker == -1:
            history = usable_times(read(a.history)) if a.history else {}
            plan = balance(keys, a.jobs, history)
            save(a.out / 'plan.json', plan)
        else:
            plan = read(a.out / 'plan.json')
            if set(keys) != set(plan):
                raise ValueError('Inconsistent collection')
        keep, drop = [], []
        for t, k in zip(items, keys):
            (keep if plan[k] == a.worker else drop).append(t)
        items[:] = keep
        config.hook.pytest_deselected(items=drop)
        save(a.out / f'{a.worker}.collection.json',
             dict(seconds=time.perf_counter() - self.started, metrics=self.metrics.take(), count=len(keys)))

    def pytest_runtest_logreport(self, report):
        if getattr(report, 'context', None) is not None:  # pytest subtests
            return
        key = self.ids[report.nodeid]
        self.log.write(json.dumps(dict(id=key, phase=report.when, status=report.outcome,
                                      seconds=report.duration, metrics=self.metrics.take())) + '\n')
        self.log.flush()


def worker(a):
    from src.ai_coordinator_paths import activate
    activate(ROOT)  # measurements import runtime modules before pytest loads pythonpath
    import pytest
    files = a.tests or ['tests', 'executor/tests', 'qualification']
    return pytest.main(['-q', '--rootdir=.', '--import-mode=importlib', '-p', 'no:cacheprovider',
                        '--durations=10', '-rs', *files], plugins=[Group(a)])


def summarize(out, plan, codes):
    errors, times, phases, counts = [], Counter(), {}, Counter()
    for i, code in codes.items():
        expected = {k for k in plan if plan[k] == i}
        if code != 0 and not (code == 5 and not expected):
            errors.append(f'worker {i}: exit {code}')
        for line in (out / f'{i}.jsonl').read_text(encoding='utf8').splitlines():
            row = json.loads(line)
            k, phase = row['id'], row['phase']
            current = phases.setdefault(k, {})
            if k not in expected or phase in current or row['status'] not in ('passed', 'skipped'):
                errors.append(f'{i}: {k} {phase} {row["status"]}')
            current[phase] = row['status']
            times[k] += row['seconds']
    for k in plan:
        p = phases.get(k, {})
        if (p.get('teardown') != 'passed' or
                list(p) != (['setup', 'teardown'] if p.get('setup') == 'skipped' else ['setup', 'call', 'teardown'])):
            errors.append(f'incomplete: {k}')
        counts[p.get('call', p.get('setup', 'missing'))] += 1
    return dict(times=times, counts=counts, errors=errors, codes=codes,
                skipped=[k for k, p in phases.items() if 'skipped' in p.values()])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('out', type=Path)
    parser.add_argument('--mode', choices=['sans', 'mxc'], required=True)
    parser.add_argument('--jobs', type=int, choices=range(1, 9), default=4)
    parser.add_argument('--worker', type=int)
    parser.add_argument('--history', type=Path)
    parser.add_argument('--tests', nargs='+')
    parser.add_argument('--native-git', action='store_true', help='Opt in to the Git for Windows native binary')
    a = parser.parse_args()
    if Path.cwd() != ROOT:
        parser.error('Run from repository root')
    if a.worker is not None:
        return worker(a)
    a.out.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1',
               QT_QPA_PLATFORM='offscreen', PYTHONIOENCODING='utf8')
    env.pop('PYTEST_ADDOPTS', None)
    env.pop('PYTHONPATH', None)
    if a.native_git and os.name == 'nt':
        # Use the same installation. Bypass only Git for Windows' cmd trampoline.
        git = Path(shutil.which('git') or '')
        if git.parent.name == 'cmd' and git.parent.parent == Path(os.environ['ProgramFiles']) / 'Git':
            for arch in ('ucrt64', 'mingw64'):
                native = git.parent.parent / arch / 'bin' / 'git.exe'
                if native.is_file() and subprocess.check_output([git, '--version']) == subprocess.check_output([native, '--version']):
                    env['PATH'] = str(native.parent) + os.pathsep + env['PATH']
                    break
    if a.mode == 'mxc':
        env['AI_COORDINATOR_ENCEINTE'] = 'mxc'
    else:
        env.pop('AI_COORDINATOR_ENCEINTE', None)
    if a.history and read(a.history)['mode'] != a.mode:
        parser.error('timings must match mode')
    start = time.perf_counter()
    codes = {}

    def launch(i):
        with (a.out / f'{i}.log').open('xb') as log:
            return subprocess.Popen([sys.executable, *sys.argv, '--worker', str(i)], env=env,
                                    stdout=log, stderr=subprocess.STDOUT)

    codes[-1] = launch(-1).wait()
    plan = read(a.out / 'plan.json')
    children = {}
    try:
        for i in sorted(set(plan.values()) - {-1}):
            children[i] = launch(i)
    finally:
        for i, child in children.items():
            codes[i] = child.wait()
    summary = summarize(a.out, plan, codes)
    if not a.tests:
        if len(plan) < 838:
            summary['errors'].append('collection below rc17 baseline')
        if len(summary['skipped']) > (3 if a.mode == 'mxc' else 1):
            summary['errors'].append('additional skips vs rc17')
    summary.update(mode=a.mode, jobs=a.jobs, full=not a.tests, wall=time.perf_counter() - start)
    save(a.out / 'summary.json', summary)
    print(summary['counts'], codes, round(summary['wall'], 2), summary['errors'][:3])
    return int(bool(summary['errors']))


if __name__ == '__main__':
    sys.exit(main())

