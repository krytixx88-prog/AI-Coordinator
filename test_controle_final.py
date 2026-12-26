"""rc16: who checks the final version, and the checks an agent asks for."""
import json
import sys
from pathlib import Path

import pytest

import orchestrator
import toolbox
from agents import AgentStatus
from reflection import git
from test_orchestrator import Scripted, bad, good, remote, sh, verdict, world  # noqa: F401


def in_turn(*builds):
    left = list(builds)
    return lambda cwd, prompt: (left.pop(0) if len(left) > 1 else left[0])(cwd, prompt)


def still_wrong(cwd, prompt):
    (cwd / 'calc.py').write_text('def add(a, b):\n    return a * b * 9\n', encoding='utf-8')


def test_the_only_judge_never_writes_the_correction_it_will_judge(world):
    """Missions 2 and 3: refused twice, the work went to the reviewer, who then approved itself."""
    dev, judge = Scripted('dev', build=in_turn(bad, still_wrong, good)), Scripted('juge', build=good)
    chain, run_id = world(dev, judge)
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert run['corrections'] == 2 and 'write' not in judge.calls
    assert run['review']['independent'] and run['review']['agent'] == 'juge' and run['review']['commit'] == run['head_sha']


def test_with_a_third_agent_the_second_correction_still_changes_hands(world):
    dev = Scripted('dev', build=in_turn(bad, still_wrong))
    others = Scripted('juge', build=good), Scripted('tiers', build=good)
    chain, run_id = world(dev, *others)
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert dev.calls.count('write') == 2 and sum(a.calls.count('write') for a in others) == 1
    assert run['review']['independent']


def test_a_later_step_leaves_the_only_judge_free(world):
    """The user's coordinator would take every step: the last stranger is kept for the final control."""
    from test_orchestrator import step

    def second(cwd, prompt):
        (cwd / 'autre.py').write_text('x = 1\n', encoding='utf-8')
    first = Scripted('dev', build=in_turn(good, second), plan=[step(0), step(1, ('autre.py',), (0,))])
    judge = Scripted('juge', build=second, plan=[step(0), step(1, ('autre.py',), (0,))])
    chain, run_id = world(first, judge, lots=('Lot A', 'Lot B'))
    real = chain.pool.select
    chain.pool.select = lambda **k: real(**{**k, 'prefer': k.get('prefer') or ('juge' if first.calls.count('write') else 'dev')})
    assert chain.execute(run_id) == 'delivered'
    assert 'write' not in judge.calls and world.runs.run(run_id)['review']['independent']


def test_when_the_judge_alone_can_correct_the_first_author_reads_that_part(world):
    """Nobody neutral is left: said as such, and at least nobody approves its own last words."""
    def gone(cwd, prompt):
        dev.state = AgentStatus('quota', 'épuisé', reset_at=9e9)
        return bad(cwd, prompt)

    def fixed(cwd, prompt):
        dev.state = AgentStatus('ready', 'ok')
        return good(cwd, prompt)
    dev, judge = Scripted('dev', build=gone), Scripted('juge', build=fixed)
    chain, run_id = world(dev, judge)
    assert chain.execute(run_id) == 'delivered'
    review = world.runs.run(run_id)['review']
    assert judge.calls.count('write') == 1 and review['agent'] == 'dev' and not review['independent']


def no_ruff(monkeypatch):
    real = toolbox.shutil.which
    monkeypatch.setattr(toolbox.shutil, 'which', lambda name, *a, **k: None if name == 'ruff' else real(name, *a, **k))


@pytest.fixture
def ruff(tmp_path, monkeypatch):
    """The application's own Ruff, absent from Windows: here a program that counts the word 'souci'."""
    where = tmp_path / 'outils'
    monkeypatch.setenv('AI_COORDINATOR_OUTILS', str(where))
    no_ruff(monkeypatch)
    script = ("import sys, pathlib; n = sum(p.read_text(encoding='utf-8').count('souci') for p in pathlib.Path('.').glob('*.py')); "
              "print(f'Found {n} errors.' if n else 'All checks passed!'); sys.exit(bool(n))")
    real = toolbox.asked
    monkeypatch.setattr(toolbox, 'asked', lambda argv, root: (
        lambda found: ([sys.executable, '-c', script], found[1]) if found[1] else found)(real(argv, root)))
    exe = where / 'ruff' / 'Scripts' / 'ruff.exe'
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b'')
    return exe


def test_an_asked_tool_is_the_one_the_application_installed(ruff, monkeypatch, tmp_path):
    monkeypatch.undo()
    monkeypatch.setenv('AI_COORDINATOR_OUTILS', str(tmp_path / 'outils'))
    no_ruff(monkeypatch)
    project = tmp_path / 'vide'
    project.mkdir()
    argv, url = toolbox.asked(['ruff', 'check', 'a.py'], project)
    assert argv == [str(ruff), 'check', '--select', 'E9,F', 'a.py'] and url == toolbox.RUFF
    assert toolbox.asked(['python', '-m', 'ruff', 'check', 'a.py'], project)[0][0] == str(ruff)
    (project / 'pyproject.toml').write_text('[tool.ruff]\n', encoding='utf-8')      # its own rules are never replaced
    assert toolbox.asked(['ruff', 'check', 'a.py'], project)[0] == [str(ruff), 'check', 'a.py']
    assert toolbox.asked(['npm', 'run', 'build'], project) == (['npm', 'run', 'build'], None)


def test_what_the_tool_already_said_before_the_mission_is_not_a_new_defect(world, ruff):
    (world.root / 'vieux.py').write_text('# souci\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'vieux.py')
    sh(world.root, 'commit', '-m', 'ancien')
    dev = Scripted('dev', build=lambda c, p: good(c, p) or 'Fait.\nLANCER : ruff check calc.py')
    chain, run_id = world(dev, Scripted('juge'))
    assert chain.execute(run_id) == 'delivered'
    asked = [r for r in world.runs.run(run_id)['tests']['results'] if r.get('asked')]
    assert dev.calls.count('write') == 1 and asked[0]['deja_avant'] and not asked[0]['nouveaux']


def test_what_the_mission_adds_is_a_defect_to_correct(world, ruff):
    def worse(cwd, prompt):
        (cwd / 'calc.py').write_text('def add(a, b):\n    return a + b  # souci\n', encoding='utf-8')
        return 'LANCER : ruff check calc.py'
    dev = Scripted('dev', build=in_turn(worse, good))
    chain, run_id = world(dev, Scripted('juge'))
    state = chain.execute(run_id)
    assert (state, world.runs.run(run_id)['corrections'], world.runs.run(run_id)['message'][:0]) == ('delivered', 1, ''), [e['message'][-160:] for e in world.runs.events(run_id)][-8:]


def test_a_tool_that_stops_before_checking_is_a_reserve(world, ruff, monkeypatch):
    monkeypatch.setattr(toolbox, 'asked', lambda argv, root: ([sys.executable, '-c', 'import sys; sys.exit("réglage illisible")'], toolbox.RUFF))
    dev = Scripted('dev', build=lambda c, p: good(c, p) or 'LANCER : ruff check .')
    chain, run_id = world(dev, Scripted('juge'))
    assert chain.execute(run_id) == 'attention' and dev.calls.count('write') == 1


def test_the_same_text_written_again_is_no_work(world):
    dev = Scripted('dev', build=bad)
    chain, run_id = world(dev)
    assert chain.execute(run_id) == 'attention'
    assert 'Erreur inattendue' not in str([e['message'] for e in world.runs.events(run_id)]) and world.runs.run(run_id)['corrections'] == 0


def test_a_tool_nobody_has_stays_a_reserve(world, monkeypatch):
    dev = Scripted('dev', build=lambda c, p: good(c, p) or 'LANCER : outil-introuvable-xyz .')
    chain, run_id = world(dev, Scripted('juge'))
    assert chain.execute(run_id) == 'attention' and dev.calls.count('write') == 1
    assert 'n’a pas pu être lancée' in world.runs.run(run_id)['message']
    assert Path(world.root).is_dir() and verdict()


def test_work_already_there_is_announced_before_sending_and_named_in_the_request(world, monkeypatch):
    """Mission 3: its request also showed three earlier commits, already in another open request."""
    bare, _ = remote(world)
    (world.root / 'avant.txt').write_text('avant', encoding='utf-8')
    sh(world.root, 'add', '--', 'avant.txt')
    sh(world.root, 'commit', '-qm', 'travail précédent')
    earlier = sh(world.root, 'rev-parse', 'HEAD')
    chain, run_id = world(Scripted('dev', build=good), Scripted('juge'))
    assert chain.execute(run_id) == 'delivered'
    asked, real = [], orchestrator.outside

    def github(root, *argv, **more):
        if argv[0] != 'gh':
            return real(root, *argv, **more)
        asked.append(argv)
        return True, (json.dumps([{'number': 7, 'title': 'Avant', 'headRefOid': earlier}]) if '--base' in argv else '[]') if argv[2] == 'list' else 'https://github.com/x/y/pull/8'
    monkeypatch.setattr(orchestrator, 'outside', github)
    monkeypatch.setattr(orchestrator, 'git', lambda root, *a, **k: 'https://github.com/x/y' if a[:2] == ('remote', 'get-url') else git(root, *a, **k))
    also = chain.carried(run_id)
    assert [title for _, title in also['commits']] == ['travail précédent'] and also['files'] == 1 and also['requests'] == [(7, 'Avant')]
    branch = world.runs.run(run_id)['branch']
    with pytest.raises(ValueError, match='Rien n’a été envoyé.*travail précédent.*n° 7'):
        chain.publish(run_id)
    assert branch not in sh(bare, 'branch', '--list', branch)
    assert chain.publish(run_id, also).endswith('/pull/8') and branch in sh(bare, 'branch', '--list', branch)
    body = asked[-1][-1]
    assert 'Déjà présents avant ce travail, non contrôlés ici' in body and 'travail précédent' in body and 'voir le rapport' not in body


def test_nothing_is_announced_when_only_the_mission_leaves_and_doubt_is_said(world):
    remote(world)
    chain, run_id = world(Scripted('dev', build=good), Scripted('juge'))
    assert chain.execute(run_id) == 'delivered'
    assert chain.carried(run_id) == {'commits': [], 'files': 0, 'requests': [], 'doubt': ''}
    sh(world.root, 'remote', 'set-url', 'origin', str(world.tmp / 'absent'))
    assert 'n’a pas répondu' in chain.carried_text(chain.carried(run_id), 'developpement')


def test_what_is_published_holds_no_folder_of_this_pc():
    tool = r'C:\Users\Moi\.ai-coordinator\outils\ruff\Scripts\ruff.exe'
    run = {'commands': [], 'tools': None, 'root': r'C:\Users\Moi\projet', 'baseline': []}
    asked = {'command': tool + ' check a.py', 'argv': [tool, 'check', 'a.py']}
    assert orchestrator.Orchestrator.shown_command(run, asked) == 'ruff.exe check a.py'
    assert orchestrator.Orchestrator.shown_command(run, {'command': tool + ' check a.py'}) == 'ruff.exe check a.py'
