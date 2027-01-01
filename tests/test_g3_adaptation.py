from dataclasses import dataclass
from types import SimpleNamespace

import pytest

import local_history
import orchestrator as engine
from test_orchestrator import Scripted, sh, step


def graph(root):
    sources = {'api.py': 'import core', 'core.py': 'value = 1',
               'view.py': 'import api', 'other.py': 'pass'}
    for name, code in sources.items():
        (root / name).write_text(code + '\n')
    return list(sources)


def test_repeated_verified_change_and_impact(tmp_path, monkeypatch):
    monkeypatch.setattr(local_history, 'HOME', tmp_path / 'memory')
    root = tmp_path / 'project'
    root.mkdir()
    files = graph(root)
    sh(root, 'init')
    sh(root, 'add', '--', *files)
    sh(root, 'commit', '-m', 'base')
    db = local_history.EpisodeStore(local_history.folder(root) / 'episodes.sqlite')
    for i in [2, 3]:
        base = sh(root, 'rev-parse', 'HEAD')
        (root / 'core.py').write_text(f'value = {i}\n')
        sh(root, 'commit', '-am', 'fix')
        head = sh(root, 'rev-parse', 'HEAD')
        for _ in range(2):
            db.record_validated_fix('core.py', 'resultat_faux', 'Avant ' + base, 'Correction Git ' + head, 'm')
        hint, = engine._prior_fixes(root, root, files)['rappels_a_verifier']
        assert hint['impact_possible_dans_le_lot'] == ['api.py', 'view.py']
        assert bool(hint.get('procedure')) == (i == 3)
    (root / 'core.py').write_text('pass\n')
    sh(root, 'commit', '-am', 'unrelated')
    assert not engine._prior_fixes(root, root, files)


def test_cycle_kept_and_incomplete_graph_declined(tmp_path):
    files = graph(tmp_path)
    (tmp_path / 'core.py').write_text('import view')
    assert [p['files'] for p in engine._local_parts(tmp_path, files)] == [files[:3], files[3:]]
    assert engine._local_parts(tmp_path, files[:3]) is None
    for extra in ['api.py', 'new.py', '../outside.py', 'note.md']:
        assert engine._local_parts(tmp_path, files + [extra]) is None


@dataclass
class Reply:
    text: str = 'fait'


@pytest.mark.parametrize('outside', [False, True])
def test_local_split_without_planner(world, tmp_path, monkeypatch, outside):
    chain, key = world(Scripted('dev'), Scripted('reviewer'))
    root = tmp_path / 'isolated'
    root.mkdir()
    files = graph(root)
    sh(root, 'init')
    sh(root, 'add', '--', *files)
    sh(root, 'commit', '-m', 'base')
    base = sh(root, 'rev-parse', 'HEAD')
    writer = SimpleNamespace(local=True)
    monkeypatch.setattr(chain.pool, 'eligible', lambda **kw: [writer])
    monkeypatch.setattr(chain, '_replan', lambda *args: pytest.fail('planner called'))
    calls = []

    def ask(*args, **kw):
        calls.append(kw['level'])
        name = 'api.py' if len(calls) == 1 else 'outside.py' if outside else 'other.py'
        (root / name).write_text('value = 42\n')
        kw['check'](None)
        return writer, Reply()

    monkeypatch.setattr(chain, '_ask', ask)
    changed = []
    args = (key, chain._step(key, lot=0), 'objectif', step(0, files), root, None,
            engine.ADVANCED, base, changed, engine.Suspended('failed', spoilt={'write': True}))
    if outside:
        with pytest.raises(engine.Suspended, match='hors du groupe'):
            chain._split(*args)
        assert not changed and not sh(root, 'status', '--porcelain')
    else:
        chain._split(*args)
        assert changed == ['api.py', 'other.py']
    assert calls == [engine.ADVANCED] * 2
    assert sh(root, 'rev-parse', 'HEAD') == base
