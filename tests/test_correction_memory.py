import sqlite3

import pytest

import local_history
import orchestrator
from test_orchestrator import Scripted, bad, good


@pytest.mark.parametrize('unavailable', [False, True])
def test_automatic_episode(world, monkeypatch, unavailable):
    monkeypatch.setattr(local_history, 'HOME', world.tmp / 'memoire')
    builds = iter([bad, good])
    dev = Scripted('dev', build=lambda c, p: next(builds)(c, p))
    chain, run_id = world(dev, Scripted('reviewer'))
    path = local_history.folder(world.root) / 'episodes.sqlite'

    def result(ok):
        return [dict(command='pytest', status='passed' if ok else 'failed',
                     output='1 passed in 0.02s' if ok else '1 failed in 0.02s',
                     failed=[] if ok else ['test_calc.py::test_add'],
                     nouveaux=[] if ok else ['test_calc.py::test_add'], duration_s=0.02)]

    def verify(run, *args):
        assert not path.exists()
        return result('a + b' in (chain._repo(run_id) / 'calc.py').read_text())

    monkeypatch.setattr(chain, '_readiness', lambda *args: result(True))
    monkeypatch.setattr(chain, '_verify', verify)
    if unavailable:
        def busy(*args, **kwargs):
            raise sqlite3.OperationalError('busy')
        monkeypatch.setattr(local_history, 'EpisodeStore', busy)
    assert chain.execute(run_id) == 'delivered', world.runs.run(run_id)['message']
    run = world.runs.run(run_id)
    assert run['corrections'] == 1
    if unavailable:
        assert not path.exists()
        return
    assert path.is_file(), (run['review'], chain._step(run_id, 'correction'))
    chain._remember_correction(run_id)
    assert local_history.skill_report(path)['episodes'] == 1
    hint = orchestrator._episodic_context(world.root, 'calc')
    assert run['head_sha'] in hint and 'a + b' not in hint
    assert not orchestrator._episodic_context(world.tmp, 'calc')


@pytest.fixture
def evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(local_history, 'HOME', tmp_path / 'history')
    head = 'a' * 40
    run = dict(root=tmp_path, state='delivered', head_sha=head,
               review=dict(commit=head, verdict='approved', independent=True, agent='reviewer'),
               tests=dict(commit=head, results=[dict(command='pytest', status='passed', output='2 passed in 1.0s')]))
    step = dict(kind='correction', agent='dev', state='completed', detail=dict(defauts=[
        dict(avant='b' * 40, apres=head, fichiers=['calc.py'],
             resultats=[dict(command='pytest', status='failed', nature='code', failed=['test_calc.py::test_add'])])]))
    steps = [step, dict(kind='review', state='completed', agent='reviewer', level=3)]
    return run, step, steps, local_history.folder(tmp_path) / 'episodes.sqlite'


@pytest.mark.parametrize('case', ['suspended', 'stale', 'self', 'failed', 'skipped', 'other', 'collect',
                                  'empty', 'wrong_revision', 'unverified', 'blocked', 'tool', 'unrelated',
                                  'standard', 'unknown_level', 'mismatch', 'not_completed'])
def test_unproven_never_recorded(evidence, case):
    run, step, steps, path = evidence
    result = run['tests']['results'][0]
    changes = {
        'suspended': (run, dict(state='suspended')),
        'stale': (run['tests'], dict(commit='old')),
        'self': (run['review'], dict(independent=False)),
        'failed': (result, dict(status='failed')),
        'skipped': (result, dict(output='1 passed, 1 skipped in 1.0s')),
        'other': (result, dict(command='pytest elsewhere')),
        'collect': (result, dict(command='pytest --collect-only')),
        'empty': (run['tests'], dict(results=[])),
        'wrong_revision': (step['detail']['defauts'][0], dict(apres='old')),
        'unverified': (run['review'], dict(criteria=[dict(status='unverified')])),
        'blocked': (result, dict(enceinte=True)),
        'tool': (result, dict(tool='ruff')),
        'unrelated': (step['detail']['defauts'][0], dict(resultats=[])),
        'standard': (steps[-1], dict(level=2)),
        'unknown_level': (steps[-1], dict(level=None)),
        'mismatch': (steps[-1], dict(agent='another')),
        'not_completed': (steps[-1], dict(state='running')),
    }
    obj, delta = changes[case]
    obj.update(delta)
    orchestrator._record_verified_episode(run, step, steps)
    assert not path.exists()


def test_review_only_link_and_legacy_rows(evidence):
    run, step, steps, path = evidence
    store = local_history.EpisodeStore(path)
    store.record_validated_fix('old.py', 'old', '', 'legacy', 'dev')
    step['detail']['defauts'][0].update(resultats=[], fichiers=['calc.py', 'other.py'])
    run['controls'] = [dict(commit='b' * 40, constats=[
        dict(file='calc.py:2', severity='blocking', nature='resultat_faux', description='SECRET')])]
    orchestrator._record_verified_episode(run, step, steps)
    with sqlite3.connect(path) as db:
        rows = db.execute('SELECT target_relpath, error_signature FROM validated_episodes ORDER BY id').fetchall()
    assert rows == [('old.py', 'old'), ('calc.py', 'resultat_faux')]


def test_ambiguous_test_recovery(evidence):
    run, step, steps, path = evidence
    step['detail']['defauts'][0]['fichiers'].append('other.py')
    orchestrator._record_verified_episode(run, step, steps)
    assert not path.exists()


def test_atomic_replay(evidence):
    from concurrent.futures import ThreadPoolExecutor

    run, step, steps, path = evidence
    local_history.EpisodeStore(path)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _: orchestrator._record_verified_episode(run, step, steps), range(2)))
    assert local_history.skill_report(path)['episodes'] == 1


def test_reuse_on_next_mission(world, monkeypatch):
    import json

    monkeypatch.setattr(local_history, 'HOME', world.tmp / 'memoire')
    builds = iter([bad, good])
    first, key = world(Scripted('dev', build=lambda c, p: next(builds)(c, p)), Scripted('reviewer'))

    def checks(chain):
        def verify(run, *args):
            ok = 'a + b' in (chain._repo(run['id']) / 'calc.py').read_text()
            names = [] if ok else ['test_calc.py::test_add']
            return [dict(command='pytest', status='passed' if ok else 'failed',
                         output='1 passed in 0.02s' if ok else '1 failed in 0.02s',
                         failed=names, nouveaux=names, duration_s=0.02)]
        monkeypatch.setattr(chain, '_readiness', lambda *args: [])
        monkeypatch.setattr(chain, '_verify', verify)

    checks(first)
    assert first.execute(key) == 'delivered', world.runs.run(key)['message']
    root = world.root
    assert not orchestrator._prior_fixes(root, root, ['calc.py'])
    first.integrate(key)
    assert not orchestrator._prior_fixes(root, root, ['other.py'])
    assert not orchestrator._prior_fixes(world.tmp, root, ['calc.py'])
    seen = []

    def build(cwd, prompt):
        seen.append(json.loads(prompt.split('--- DONNÉES ---\n')[1]))
        (cwd / 'calc.py').write_text('def add(a, b):\n    return (a + b)\n')

    dev = Scripted('other', build=build)
    second, next_key = world(dev, Scripted('reviewer'))
    checks(second)
    assert second.execute(next_key) == 'delivered', world.runs.run(next_key)['message']
    assert dev.calls.count('write') == 1
    hints = seen[0]['rappels_a_verifier']
    assert len(hints) == 1 and hints[0]['revision'] == world.runs.run(key)['head_sha'][:12]
    assert 'pytest' in hints[0]['point_de_vigilance']
    second.integrate(next_key)
    assert not orchestrator._prior_fixes(root, root, ['calc.py'])


def test_memory_unavailable_or_legacy(tmp_path, monkeypatch):
    monkeypatch.setattr(local_history, 'HOME', tmp_path / 'memoire')
    path = local_history.folder(tmp_path) / 'episodes.sqlite'
    assert not orchestrator._prior_fixes(tmp_path, tmp_path, ['calc.py'])
    assert not path.exists()
    local_history.EpisodeStore(path).record_validated_fix('calc.py', 'secret', '', 'legacy', 'model')
    assert not orchestrator._prior_fixes(tmp_path, tmp_path, ['calc.py'])
    broken = local_history.folder(tmp_path / 'other') / 'episodes.sqlite'
    broken.parent.mkdir()
    broken.write_bytes(b'bad')
    assert not orchestrator._prior_fixes(tmp_path / 'other', tmp_path, ['calc.py'])


def test_recall_limit_and_no_raw_content(tmp_path, monkeypatch):
    from test_orchestrator import sh

    monkeypatch.setattr(local_history, 'HOME', tmp_path / 'history')
    root = tmp_path / 'repo'
    root.mkdir()
    sh(root, 'init')
    sh(root, 'commit', '--allow-empty', '-m', 'base')
    base = sh(root, 'rev-parse', 'HEAD')
    files = ['a.py', 'b.py', 'c.py']
    for name in files:
        (root / name).write_text('pass')
    sh(root, 'add', '--', *files)
    sh(root, 'commit', '-m', 'fix')
    head = sh(root, 'rev-parse', 'HEAD')
    store = local_history.EpisodeStore(local_history.folder(root) / 'episodes.sqlite')
    for name in files:
        store.record_validated_fix(name, 'resultat_faux SECRET', 'Avant ' + base, 'Correction Git ' + head, 'SECRET')
    hints = orchestrator._prior_fixes(root, root, files)['rappels_a_verifier']
    assert len(hints) == 2 and 'SECRET' not in str(hints)
    assert all('limite' in h['point_de_vigilance'] for h in hints)
    assert not orchestrator._prior_fixes(root, root, ['../a.py', '.env', '*'])
