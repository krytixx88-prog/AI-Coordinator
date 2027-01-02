"""Chain tests: scripted agents, real Git clones, real test commands."""
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest

import orchestrator
from agents import WRITE, Agent, AgentError, AgentPool, AgentStatus
from coordinator import Store
from orchestrator import Control, Orchestrator, RunStore, estimate, levels, progress
from reflection import git, reflect, second_opinion

TEST = [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider']


def sh(root, *args):
    return subprocess.run(['git', '-C', str(root), '-c', 'user.name=T', '-c', 'user.email=t@example.invalid',
                           *args], check=True, capture_output=True, text=True).stdout.strip()


class Scripted(Agent):
    """Agent whose answers are Python functions; it really edits its directory."""

    def __init__(self, id, advanced=True, build=None, review=None, plan=None, frame=None):
        self.id = self.label = id
        self.advanced, self.subscription = advanced, True
        self.build, self.review, self.plan, self.frame = build, review, plan, frame
        self.calls, self.state = [], AgentStatus('ready', 'ok')

    def status(self):
        return self.state

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        cwd = Path(cwd)
        if mode == WRITE:
            self.calls.append('write')
            return (self.build(cwd, prompt) or 'fait'), None, 0.0, {}
        keys = set((schema or {}).get('properties', {}))
        if 'steps' in keys:
            self.calls.append('plan')
            return '', {'steps': self.plan or [step(0)]}, 0.0, {}
        if 'issues' in keys:
            self.calls.append('review')
            return '', (self.review(cwd) if self.review else verdict()), 0.0, {}
        if 'points' in keys:
            self.calls.append('opinion')
            return '', {'verdict': 'reserve', 'summary': 'À nuancer', 'points': ['x']}, 0.0, {}
        self.calls.append('frame')
        said = self.frame(cwd, prompt)      # a framing, or the plain text of an analysis
        return json.dumps({'coverage': [], 'etapes': []} | said if 'coverage' in keys else said), None, 0.0, {}


def step(lot, files=('calc.py',), depends=(), **more):
    return {'lot': lot, 'title': f'Lot {lot}', 'instructions': 'Faire', 'files': list(files),
            'depends_on': list(depends), 'difficulty': 'complex', 'changes_files': True, **more}


REAL = {'nature': 'resultat_faux', 'usage': True, 'reproduction': 'add(2, 3) rend 42 au lieu de 5', 'consequence': 'Le total est faux.'}


def verdict(*blocking):
    return {'verdict': 'changes' if blocking else 'approved', 'summary': 'Relu',
            'issues': [{'severity': 'blocking', 'file': 'calc.py', 'description': b, 'evidence': 'add()', **REAL} for b in blocking],
            'criteria': [{'criterion': 'add fonctionne', 'status': 'met', 'evidence': 'test'}]}


def good(cwd, prompt):
    (cwd / 'calc.py').write_text('def add(a, b):\n    return a + b\n', encoding='utf-8')


def bad(cwd, prompt):
    (cwd / 'calc.py').write_text('def add(a, b):\n    return a * b * 7\n', encoding='utf-8')


def _seed(root):
    sh(root, 'init', '-b', 'developpement')
    (root / 'calc.py').write_text('def add(a, b):\n    return b + a\n', encoding='utf-8')
    (root / 'test_calc.py').write_text('from calc import add\ndef test_add():\n    assert add(2, 3) == 5\n',
                                       encoding='utf-8')
    sh(root, 'add', '--', 'calc.py', 'test_calc.py')
    sh(root, 'commit', '-m', 'base')


@pytest.fixture
def world(tmp_path, tmp_path_factory):
    # One immutable seed per pytest process, never shared files or a shared index.
    seed = tmp_path_factory.getbasetemp() / 'world-seed'
    if not seed.exists():
        fresh = tmp_path_factory.mktemp('world-building')
        _seed(fresh)
        fresh.rename(seed)
    root = shutil.copytree(seed, tmp_path / 'projet', symlinks=True)
    (root / '.env').write_text('SECRET=1', encoding='utf-8')
    store = Store(tmp_path / 'coordinator.db')
    runs = RunStore(tmp_path / 'runs.db')
    project = store.add_project('P', 'repo')

    def make(*agents, lots=('Lot A',), commands=(TEST,), prepare=True, acceptance=('add fonctionne',), **changes):
        payload = {f: [] for f in Store.FRAMING_FIELDS}
        payload.update(objective='Clarifier add', acceptance=list(acceptance), lots=list(lots), **changes)
        framing = store.add_framing(project, 'idée', payload)
        store.decide_framing(framing, 'approved', 'Moi', 'ok')
        pool = AgentPool(tmp_path / 'agents.json', list(agents))
        chain = Orchestrator(store, runs, pool, tmp_path / 'travail')
        return chain, chain.create(framing, root, commands) if prepare else None
    make.root, make.store, make.runs, make.project, make.tmp = root, store, runs, project, tmp_path
    return make


def missions(world):
    return [m['state'] for m in world.store.missions(world.project)]


def test_full_chain_delivers_only_a_branch(world):
    before = sh(world.root, 'rev-parse', 'HEAD')
    dev, reviewer = Scripted('dev', build=good), Scripted('relecteur')
    chain, run_id = world(dev, reviewer)
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert sh(world.root, 'rev-parse', 'HEAD') == before
    assert sh(world.root, 'status', '--porcelain') == '?? .env'
    assert 'a + b' in sh(world.root, 'show', run['branch'] + ':calc.py')
    assert run['review']['independent'] and reviewer.calls == ['review']
    assert run['tests']['results'][0]['status'] == 'passed'
    assert progress(world.runs.steps(run_id)) == 100
    assert missions(world) == ['completed']
    assert 'Contrôle indépendant.' in Path(run['report']).read_text(encoding='utf-8')
    assert not (world.tmp / 'travail' / run_id[:8]).exists()
    chain.integrate(run_id)
    assert sh(world.root, 'rev-parse', 'HEAD') == run['head_sha']


def test_failing_tests_are_corrected_then_reviewed_again(world):
    results = iter([bad, good])
    dev, reviewer = Scripted('dev', build=lambda c, p: next(results)(c, p)), Scripted('relecteur')
    chain, run_id = world(dev, reviewer)
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert run['corrections'] == 1 and dev.calls.count('write') == 2
    assert run['review']['commit'] == run['tests']['commit'] == run['head_sha']


def test_corrections_are_bounded_and_nothing_is_delivered(world):
    count = iter(range(100))
    def still_bad(cwd, prompt):
        (cwd / 'calc.py').write_text(f'def add(a, b):\n    return {next(count)} - 1000\n', encoding='utf-8')
    others = Scripted('relecteur', build=still_bad), Scripted('tiers', build=still_bad)
    chain, run_id = world(Scripted('dev', build=still_bad), *others)
    assert chain.execute(run_id) == 'attention'
    assert sum(a.calls.count('write') for a in others) == 1      # refused twice: somebody else tried, a judge remains
    run = world.runs.run(run_id)
    assert run['corrections'] == orchestrator.MAX_CORRECTIONS
    assert run['branch'] not in sh(world.root, 'branch', '--list', run['branch'])
    with pytest.raises(ValueError):
        chain.integrate(run_id)
    chain.deliver_anyway(run_id)
    assert run['branch'] in sh(world.root, 'branch', '--list', run['branch'])
    assert 'avec réserves' in Path(world.runs.run(run_id)['report']).read_text(encoding='utf-8')


def test_walls_that_prevent_the_work_ask_nobody_else(world):
    """The enclosure is at fault, not the agent: another one would spend quota on the same walls."""
    first = Scripted('un', build=lambda c, p: (_ for _ in ()).throw(AgentError('walls', 'L’enceinte empêche ce travail.')))
    second = Scripted('deux', build=lambda c, p: (_ for _ in ()).throw(AgentError('walls', 'L’enceinte empêche ce travail.')))
    chain, run_id = world(first, second)
    chain.execute(run_id)
    run = world.runs.run(run_id)
    assert (first.calls + second.calls).count('write') == 1
    assert run['state'] == 'suspended' and run['resume_at'] is None and 'Aucune autre IA' in run['message']
    assert all(chain.pool.status(a).ready for a in ('un', 'deux')) and not any(
        v and not v[-1]['ok'] for v in chain.pool._results().values())      # nobody's record suffers


def test_a_command_the_enclosure_cannot_start_is_a_reserve_and_never_a_paid_correction(world, monkeypatch):
    import enclosure
    dev, reviewer = Scripted('dev', build=good), Scripted('relecteur')
    chain, run_id = world(dev, reviewer)
    monkeypatch.setattr(enclosure.Enclosure, 'command', lambda *a: (_ for _ in ()).throw(enclosure.NoWalls('essai')))
    assert chain.execute(run_id) == 'suspended' and not dev.calls + reviewer.calls
    assert 'n’est pas en cause' in world.runs.run(run_id)['message']
    assert chain.execute(run_id) == 'attention'
    assert dev.calls.count('write') + reviewer.calls.count('write') == 1      # the work itself, no correction
    assert 'n’a pas pu être lancée' in world.runs.run(run_id)['message']


def test_a_mission_begun_where_copies_used_to_live_goes_on_without_starting_again(world):
    dev = Scripted('dev', build=lambda c, p: (_ for _ in ()).throw(AgentError('quota', 'épuisé')))
    chain, run_id = world(dev)
    assert chain.execute(run_id) == 'suspended' and (world.tmp / 'travail' / run_id[:8]).is_dir()
    dev.build = good
    moved = Orchestrator(world.store, world.runs, AgentPool(world.tmp / 'autres.json', [dev, Scripted('relecteur')]),
                         world.tmp / 'ailleurs', home=world.tmp)
    assert moved.execute(run_id) == 'delivered', world.runs.run(run_id)['message']
    assert dev.calls.count('plan') == 1 and not (world.tmp / 'travail' / run_id[:8]).exists()


def test_quota_moves_to_another_agent_then_suspends_and_resumes(world):
    def exhausted(cwd, prompt):
        (cwd / 'calc.py').write_text('à moitié', encoding='utf-8')
        raise AgentError('quota', 'épuisé')
    first, second = Scripted('a', build=exhausted), Scripted('b', build=exhausted)
    chain, run_id = world(first, second)
    assert chain.execute(run_id) == 'suspended'
    assert first.calls.count('write') == second.calls.count('write') == 1
    assert missions(world) == ['suspended']
    chain.pool._cache.clear()
    second.build = good
    assert chain.execute(run_id) == 'delivered'
    assert first.calls.count('plan') == 1  # the plan is not paid for twice
    assert missions(world) == ['completed']


def test_complex_work_is_never_silently_given_to_a_weak_agent(world):
    strong, weak = Scripted('fort'), Scripted('faible', advanced=False, build=good)
    chain, run_id = world(strong, weak)
    strong.build = lambda c, p: (_ for _ in ()).throw(AgentError('quota', 'épuisé'))
    assert chain.execute(run_id) == 'suspended'
    assert weak.calls == []


class Cut(Scripted):
    """Scripted agent whose provider cuts it at planning (``at='steps'``) or at the control (``at='issues'``)."""

    def __init__(self, id, kind, at, **more):
        super().__init__(id, **more)
        self.kind, self.at, self.prompts = kind, at, []

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        self.prompts.append(prompt)
        if self.at in set((schema or {}).get('properties', {})):
            self.calls.append('coupé')
            raise AgentError(self.kind, f'{self.id} coupé')
        return super()._run(prompt, cwd, mode, schema, timeout, cancel)


def standby(world, *agents):
    """The chosen coordinator first, then an economical agent and a forbidden advanced one, both never to be taken."""
    weak, forbidden = Scripted('faible', advanced=False, build=good), Scripted('interdit', build=good)
    chain, run_id = world(agents[0], weak, forbidden, *agents[1:])
    chain.pool.set_coordinator(agents[0].id)
    chain.pool.set_enabled('interdit', False)
    return chain, run_id, weak, forbidden


@pytest.mark.parametrize('kind', ['quota', 'unavailable'])
def test_a_coordinator_cut_while_planning_hands_over_to_an_allowed_advanced_agent(world, kind):
    coord, relay = Cut('coord', kind, 'steps', build=good), Cut('relais', None, None, build=good)
    chain, run_id, weak, forbidden = standby(world, coord, relay)
    assert chain.execute(run_id) == 'delivered', world.runs.run(run_id)['message']
    assert coord.calls == ['coupé'] and relay.calls.count('plan') == 1      # one planning answer paid for
    assert weak.calls == forbidden.calls == []
    assert next(s for s in world.runs.steps(run_id) if s['kind'] == 'planning')['agent'] == 'relais'
    assert 'Clarifier add' in relay.prompts[0] and 'TENTATIVE PRÉCÉDENTE' in relay.prompts[0]   # the framing and the refusal
    assert any(e['message'].startswith('Relais de coord à relais') for e in world.runs.events(run_id))


def test_a_coordinator_cut_while_planning_with_nobody_able_to_take_over_suspends_with_its_diagnosis(world):
    coord = Cut('coord', 'quota', 'steps')
    chain, run_id, weak, forbidden = standby(world, coord)
    assert chain.execute(run_id) == 'suspended'
    run = world.runs.run(run_id)
    assert 'Aucun agent suffisamment compétent' in run['message'] and 'coord coupé' in run['message']
    assert run['plan'] is None and weak.calls == forbidden.calls == []


def test_walls_met_while_planning_are_blamed_on_nobody(world):
    coord, relay = Cut('coord', 'walls', 'steps'), Scripted('relais', build=good)
    chain, run_id = world(coord, relay)
    chain.pool.set_coordinator('coord')
    assert chain.execute(run_id) == 'suspended'
    assert relay.calls == [] and 'Aucune autre IA' in world.runs.run(run_id)['message']
    assert all(chain.pool.status(a).ready for a in ('coord', 'relais')) and not any(
        v and not v[-1]['ok'] for v in chain.pool._results().values())


@pytest.mark.parametrize('kind', ['quota', 'unavailable'])
def test_a_coordinator_cut_while_controlling_hands_over_without_paying_the_plan_or_the_work_twice(world, kind):
    coord, relay = Cut('coord', kind, 'issues'), Cut('relais', None, None, build=good)
    coord.can_write = False      # it plans and controls; somebody else writes
    chain, run_id, weak, forbidden = standby(world, coord, relay)
    assert chain.execute(run_id) == 'delivered', world.runs.run(run_id)['message']
    assert coord.calls == ['plan', 'coupé'] and relay.calls == ['write', 'review']
    assert weak.calls == forbidden.calls == []
    run = world.runs.run(run_id)
    assert run['review']['agent'] == 'relais' and 'TENTATIVE PRÉCÉDENTE' in relay.prompts[-1]
    assert 'a + b' in sh(world.root, 'show', run['branch'] + ':calc.py')


def test_a_control_nobody_can_take_over_suspends_then_resumes_on_the_work_already_done(world):
    cut = [True]
    def review(cwd):
        if cut:
            raise AgentError('quota', 'relais coupé')
        return verdict()
    coord, relay = Cut('coord', 'quota', 'issues'), Cut('relais', None, None, build=good, review=review)
    coord.can_write = False
    chain, run_id, weak, forbidden = standby(world, coord, relay)
    assert chain.execute(run_id) == 'suspended'
    run = world.runs.run(run_id)
    assert 'Aucun agent suffisamment compétent' in run['message'] and 'coord coupé' in run['message']
    assert run['head_sha'] != run['base_sha'] and next(
        s for s in world.runs.steps(run_id) if s['lot'] == 0)['state'] == 'completed'      # the work is kept
    chain.pool._cache.clear()
    coord.at, cut[:] = None, []          # the coordinator is back
    assert chain.execute(run_id) == 'delivered', world.runs.run(run_id)['message']
    assert coord.calls.count('plan') == 1 and relay.calls.count('write') == 1      # neither paid for twice
    assert world.runs.run(run_id)['review']['agent'] == 'coord' and weak.calls == forbidden.calls == []


@pytest.mark.parametrize('path', ['.env', '.github/workflows/x.yml', 'sub/.env.local'])
def test_protected_files_are_refused(world, path):
    def write(cwd, prompt):
        (cwd / path).parent.mkdir(parents=True, exist_ok=True)
        (cwd / path).write_text('x', encoding='utf-8')
    chain, run_id = world(Scripted('dev', build=write))
    assert chain.execute(run_id) == 'suspended'
    assert world.runs.run(run_id)['head_sha'] == world.runs.run(run_id)['base_sha']


def test_independent_lots_run_together_and_merge(world):
    together = threading.Barrier(2, timeout=20)
    def build(cwd, prompt):
        name = 'x.py' if '"etape": {"lot": 0' in prompt else 'y.py'
        together.wait()
        (cwd / name).write_text('V = 1\n', encoding='utf-8')
    dev = Scripted('dev', build=build, plan=[step(0, ['x.py']), step(1, ['y.py'])])
    chain, run_id = world(dev, Scripted('relecteur'), lots=('A', 'B'))
    assert chain.execute(run_id) == 'delivered'
    names = sh(world.root, 'ls-tree', '--name-only', world.runs.run(run_id)['branch']).split()
    assert {'x.py', 'y.py'} <= set(names)


def test_conflicting_parallel_lots_are_redone_in_sequence(world):
    def build(cwd, prompt):
        with open(cwd / 'z.txt', 'a', encoding='utf-8') as out:
            out.write('lot 0\n' if '"etape": {"lot": 0' in prompt else 'lot 1\n')
    dev = Scripted('dev', build=build, plan=[step(0, ['x.py']), step(1, ['y.py'])])
    chain, run_id = world(dev, Scripted('relecteur'), lots=('A', 'B'))
    assert chain.execute(run_id) == 'delivered'
    assert sh(world.root, 'show', world.runs.run(run_id)['branch'] + ':z.txt') == 'lot 0\nlot 1'


def test_reopening_keeps_a_waiting_mission_in_line(world):
    chain, run_id = world(Scripted('dev', build=good), Scripted('autre'))
    assert world.runs.recover() == []  # prepared, never started, no predecessor
    assert world.runs.run(run_id)['state'] == 'queued'
    world.runs.update_run(run_id, state='queued', tools={'apres': 'precedente'})
    assert world.runs.recover() == []
    assert world.runs.run(run_id)['state'] == 'queued'
    # Mise en pause à tort par une version précédente : remise en file, sans rien relancer.
    world.runs.update_run(run_id, state='suspended', message="L'application a été fermée pendant la mission.")
    assert world.runs.recover() == []
    assert world.runs.run(run_id)['state'] == 'queued'
    # Une mission déjà commencée reste en pause.
    world.runs.update_run(run_id, state='suspended', active_s=12, message="L'application a été fermée pendant la mission.")
    world.runs.recover()
    assert world.runs.run(run_id)['state'] == 'suspended'


def test_suspend_stop_and_recovery(world):
    control = Control()
    def slow(cwd, prompt):
        good(cwd, prompt)
        control.suspend()
        raise AgentError('cancelled', 'arrêt')
    standby = Scripted('autre')
    chain, run_id = world(Scripted('dev', build=slow), standby)
    assert chain.execute(run_id, control) == 'suspended'
    assert standby.calls == []
    assert world.runs.recover() == []
    world.runs.update_run(run_id, state='running')
    with world.runs.lock(run_id):
        assert world.runs.recover() == []  # still owned by a live process
    assert world.runs.recover() == [run_id]
    chain.cancel(run_id)
    assert missions(world) == ['cancelled']
    with pytest.raises(ValueError):
        chain.execute(run_id)
    assert sh(world.root, 'branch', '--list', 'ai-coordinator/*') == ''


def test_old_failures_are_told_apart_from_new_ones_without_asking_the_user(world):
    (world.root / 'test_old.py').write_text(
        'import calc\n\ndef test_old():\n    assert False\n\ndef test_fine():\n    assert not hasattr(calc, "casse")\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'test_old.py')
    sh(world.root, 'commit', '-m', 'échec ancien')

    def build(cwd, prompt):
        good(cwd, prompt)
        code = (cwd / 'calc.py').read_text(encoding='utf-8').replace('casse = 1\n', '')
        # The first attempt breaks a test that worked; the correction repairs it.
        (cwd / 'calc.py').write_text(code + ('casse = 1\n' if len(dev.calls) == 2 else ''), encoding='utf-8')
    dev = Scripted('dev', build=build)
    chain, run_id = world(dev, Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered', world.runs.run(run_id)['message']
    run, done = world.runs.run(run_id), world.runs.steps(run_id)
    assert run['corrections'] == 1 and dev.calls.count('write') == 2   # only the new failure was corrected
    result = run['tests']['results'][0]
    assert result['deja_avant'] == ['test_old.py::test_old'] and not result['nouveaux'] and result['status'] == 'failed'
    assert 'Échouaient déjà avant' in run['message'] and 'test_old.py::test_old' in open(run['report'], encoding='utf-8').read()
    ready = next(s for s in done if s['kind'] == 'baseline')
    assert ready['state'] == 'completed' and ready['detail']['results'][0]['status'] == 'ready' and ready['seen_at']


def test_a_test_that_fails_only_in_series_is_named_not_corrected(world):
    (world.root / 'test_serie.py').write_text(
        'import sys, calc\n\ndef test_un():\n    sys.serie = True\n\n'
        'def test_deux():\n    assert not (hasattr(sys, "serie") and hasattr(calc, "nouveau"))\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'test_serie.py')
    sh(world.root, 'commit', '-m', 'série')

    def build(cwd, prompt):
        good(cwd, prompt)
        (cwd / 'calc.py').write_text((cwd / 'calc.py').read_text(encoding='utf-8') + 'nouveau = 1\n', encoding='utf-8')
    dev = Scripted('dev', build=build)
    chain, run_id = world(dev, Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert run['tests']['results'][0]['instables'] == ['test_serie.py::test_deux'] and run['corrections'] == 0
    assert 'réussissent seuls' in run['message']


def test_a_command_that_never_worked_is_replaced_by_the_one_of_the_project(world, monkeypatch):
    # Whatever this computer has installed: the interpreter running the tests, never one that happens to hold pytest too.
    monkeypatch.setattr(orchestrator, 'pythons', lambda root: [sys.executable])
    dev = Scripted('dev', build=good)
    chain, run_id = world(dev, Scripted('relecteur'), commands=([sys.executable, '-m', 'outil_absent'],))
    world.runs.update_run(run_id, tools={**(world.runs.run(run_id)['tools'] or {}), 'commandes_personnelles': False})
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert run['commands'] == [[sys.executable, '-m', 'pytest', '-q']] and run['tests']['results'][0]['status'] == 'passed'
    assert any('ne fonctionne pas' in e['message'] for e in world.runs.events(run_id))


def test_without_any_working_command_the_user_is_told_before_any_agent_call(world, monkeypatch):
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda root: [])
    dev = Scripted('dev', build=good)
    chain, run_id = world(dev, Scripted('relecteur'), commands=([sys.executable, '-m', 'outil_absent'],))
    assert chain.execute(run_id) == 'suspended' and dev.calls == []
    assert 'outil_absent' in world.runs.run(run_id)['message']
    chain.set_commands(run_id, [TEST])
    assert chain.execute(run_id) == 'delivered'
    with pytest.raises(ValueError):
        chain.set_commands(run_id, [TEST])


def test_checks_import_the_copy_even_with_an_editable_install(world, monkeypatch):
    monkeypatch.delenv('PYTHONPATH', raising=False)  # as in the real application
    # An editable install leaves a .pth file that points at the original sources.
    source, site = world.root / 'src', world.tmp / 'site'
    source.mkdir()
    site.mkdir()
    (source / 'paquet.py').write_text('VALEUR = 1\n', encoding='utf-8')
    (site / 'x.pth').write_text(str(source), encoding='utf-8')
    (world.root / 'controle.py').write_text(
        f'import site\nsite.addsitedir({str(site)!r})\nimport paquet\nprint(paquet.VALEUR, paquet.__file__)\n',
        encoding='utf-8')
    sh(world.root, 'add', '--', 'src/paquet.py', 'controle.py')
    sh(world.root, 'commit', '-m', 'src')
    def build(cwd, prompt):
        (cwd / 'src/paquet.py').write_text('VALEUR = 2\n', encoding='utf-8')
    chain, run_id = world(Scripted('dev', build=build), Scripted('relecteur'),
                          commands=([sys.executable, 'controle.py'],))
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert run['baseline'][0]['output'].startswith('1 ')
    assert run['tests']['results'][0]['output'].startswith('2 ')


def test_a_copy_finds_the_environment_of_the_folder_it_was_made_from(world, monkeypatch):
    copy = world.tmp / 'copie'
    sh(world.tmp, 'clone', '-q', str(world.root), str(copy))
    monkeypatch.setattr(orchestrator, '_installed_pythons', lambda period: ('ailleurs.exe',))
    has = {'ailleurs.exe'}
    monkeypatch.setattr(orchestrator, '_holds_pytest', lambda python, period: python in has)
    assert orchestrator.detect_commands(copy)[0][0] == 'ailleurs.exe'      # the first one that has pytest, not one that cannot work
    own = world.root / '.venv/Scripts/python.exe'
    own.parent.mkdir(parents=True)
    own.write_bytes(b'')
    has.add(str(own))
    assert orchestrator.detect_commands(copy)[0][0] == str(own) == orchestrator.detect_commands(world.root)[0][0]
    has.clear()
    assert orchestrator.detect_commands(copy)[0][0] == str(own)      # none has it: said before the launch, never hidden


def test_tests_are_tried_before_the_launch_and_a_wrong_interpreter_is_replaced(world, monkeypatch):
    monkeypatch.setattr(orchestrator, '_holds_pytest', lambda python, period: python == sys.executable)
    monkeypatch.setattr(orchestrator, '_installed_pythons', lambda period: (sys.executable,))
    chain, _ = world(Scripted('dev', build=good))
    wrong, stop = [str(world.tmp / 'python-absent.exe'), '-m', 'pytest', '-q'], threading.Event()
    before = orchestrator.fingerprint(world.root) if hasattr(orchestrator, 'fingerprint') else None
    said = chain.prepare(world.root, [wrong], stop)
    assert said['ready'] and said['commands'] == [[sys.executable, '-m', 'pytest', '-q']] and said['collected'] >= 1
    assert not list(chain.work.glob('mesure-*')) and before == (orchestrator.fingerprint(world.root) if before is not None else None)
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda root: [])
    said = chain.prepare(world.root, [wrong], stop)
    assert not said['ready'] and said['commands'] == [wrong] and said['reason']


def test_a_mission_launched_knowing_its_tests_cannot_start_does_not_stop_to_say_it_again(world, monkeypatch):
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda root: [])
    dev = Scripted('dev', build=good)
    chain, run_id = world(dev, Scripted('relecteur'), commands=([sys.executable, '-m', 'outil_absent'],))
    world.runs.update_run(run_id, tools={**(world.runs.run(run_id)['tools'] or {}), 'sans_preuve': True})
    state = chain.execute(run_id)
    assert dev.calls and state == 'attention'      # worked, but never delivered as proven


def test_standard_library_tests_do_not_require_pytest(world):
    assert orchestrator.detect_commands(world.root)[0][1:] == ['-m', 'pytest', '-q']
    (world.root / 'test_calc.py').write_text('import unittest', encoding='utf-8')
    assert orchestrator.detect_commands(world.root)[0][1:] == ['-m', 'unittest', 'discover', '-s', '.']


def test_local_state_lists_names_but_never_content(world):
    from reflection import local_state
    sh(world.root, 'branch', 'fusionnee')
    (world.root / '.gitignore').write_text('cache/\n', encoding='utf-8')
    (world.root / 'cache').mkdir()
    (world.root / 'cache' / 'a.bin').write_bytes(b'0' * 2_000_000)
    (world.root / 'secret.txt').write_text('mot-de-passe', encoding='utf-8')
    state = local_state(world.root)
    assert 'fusionnee' in state and 'cache/ : 2.0 Mo' in state and 'secret.txt : 0.0 Mo' in state
    assert 'mot-de-passe' not in state


def test_the_remote_default_pointer_is_not_a_branch(world):
    from reflection import local_state
    from workspace import _branches
    base = sh(world.root, 'rev-parse', 'HEAD')
    sh(world.root, 'commit', '-q', '--allow-empty', '-m', 'ailleurs')
    sh(world.root, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
    sh(world.root, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/main')
    sh(world.root, 'reset', '-q', '--hard', base)
    for text in (local_state(world.root), _branches(world.root)):
        names = [line.split(' ')[0] for line in text.splitlines()]
        assert 'origin/main' in names and 'origin' not in names


def test_same_named_test_files_are_run_apart(world):
    for folder in ('a', 'b/c'):
        (world.root / folder).mkdir(parents=True)
        (world.root / folder / 'test_x.py').write_text('def test_x():\n    pass\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'a/test_x.py', 'b/c/test_x.py')
    commands = orchestrator.detect_commands(world.root)
    assert [c[1:] for c in commands] == [['-m', 'pytest', '-q', '--ignore=b/c/test_x.py'],
                                         ['-m', 'pytest', '-q', 'b/c/test_x.py']]
    for command in commands:
        subprocess.run([sys.executable, *command[1:]], cwd=world.root, check=True)


def test_without_command_the_report_says_untested(world):
    chain, run_id = world(Scripted('dev', build=good), commands=())
    assert chain.execute(run_id) == 'delivered'
    text = Path(world.runs.run(run_id)['report']).read_text(encoding='utf-8')
    assert 'résultat non testé' in text and '**non indépendant**' in text
    assert text.index('résultat non testé') < text.index('<details>') < text.index('## Repères')
    assert text.rstrip().endswith('</details>')
    assert 'non testé' in world.runs.run(run_id)['message']


def test_a_paid_answer_is_never_shown_as_free(world):
    def paid(cwd, prompt):
        raise AgentError('cost', 'Crédits payants utilisés')
    chain, run_id = world(Scripted('cher', build=paid), Scripted('dev', build=good))
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert run['spent_unknown'] == 'cher' and 'non testé' not in run['message']
    assert 'non vérifiable pour : cher' in Path(run['report']).read_text(encoding='utf-8')


def test_integration_never_replaces_an_ignored_file(world):
    chain, run_id = world(Scripted('dev', build=lambda cwd, p: (good(cwd, p), (cwd / 'sortie.txt').write_text('ia'))[0]))
    assert chain.execute(run_id) == 'delivered'
    (world.root / '.git/info/exclude').write_text('sortie.txt\n', encoding='utf-8')
    (world.root / 'sortie.txt').write_text('à moi', encoding='utf-8')
    with pytest.raises(ValueError, match='sortie.txt'):
        chain.integrate(run_id)
    assert (world.root / 'sortie.txt').read_text(encoding='utf-8') == 'à moi'


def remote(world):
    """A bare remote that knows the project's branch, and somebody else's copy of it."""
    bare, other = world.tmp / 'distant.git', world.tmp / 'autre'
    subprocess.run(['git', 'init', '-q', '--bare', '-b', 'developpement', str(bare)], check=True)
    sh(world.root, 'remote', 'add', 'origin', str(bare))
    sh(world.root, 'push', '-q', '-u', 'origin', 'developpement')
    subprocess.run(['git', 'clone', '-q', str(bare), str(other)], check=True)
    return bare, other


def advance(folder, name):
    (folder / name).write_text('x', encoding='utf-8')
    sh(folder, 'add', '--', name)
    sh(folder, 'commit', '-qm', name)


def test_the_remote_is_compared_without_writing_anything(world):
    from workspace import compared, foundations, remote_state
    assert remote_state(world.root) is None
    _bare, other = remote(world)
    assert remote_state(world.root) == ('ok', 'identique au dépôt distant')
    advance(other, 'ailleurs.txt')
    sh(other, 'push', '-q')
    refs = sh(world.root, 'for-each-ref')
    state = remote_state(world.root)
    assert state == ('ecart', 'le dépôt distant contient des versions absentes de ce PC') and sh(world.root, 'for-each-ref') == refs
    row = next(r for r in compared(foundations(world.root, {}), state)['rows'] if r[0] == 'Branche')
    assert row[1] == 'ecart' and row[2].startswith('developpement · ') and row[2].endswith(state[1])
    sh(world.root, 'fetch', '-q')
    assert remote_state(world.root)[1] == '1 version à récupérer du dépôt distant'
    advance(world.root, 'ici.txt')
    assert 'ont divergé' in remote_state(world.root)[1]
    sh(world.root, 'remote', 'set-url', 'origin', str(world.tmp / 'absent'))
    assert remote_state(world.root) == ('info', 'dépôt distant injoignable, comparaison impossible')


def test_publishing_sends_only_the_mission_branch_and_never_forces(world, monkeypatch):
    bare, other = remote(world)
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    with pytest.raises(ValueError, match='livré'):
        chain.publish(run_id)
    assert chain.execute(run_id) == 'delivered'
    branch, before = chain.runs.run(run_id)['branch'], sh(bare, 'rev-parse', 'developpement')
    assert 'pas sur GitHub' in chain.publish(run_id)
    assert sh(bare, 'rev-parse', branch) == chain.runs.run(run_id)['head_sha'] and sh(bare, 'rev-parse', 'developpement') == before
    # Sending starts no program of the project: its hooks are cut, a connection of its own is refused.
    seen = world.tmp / 'lance.txt'
    (world.root / '.husky').mkdir()
    (world.root / '.husky/pre-push').write_text(f'#!/bin/sh\necho x > "{seen.as_posix()}"\n', encoding='utf-8', newline='\n')
    sh(world.root, 'config', 'core.hooksPath', '.husky')
    sh(bare, 'update-ref', '-d', f'refs/heads/{branch}')
    chain.publish(run_id)
    assert sh(bare, 'rev-parse', branch) == chain.runs.run(run_id)['head_sha'] and not seen.exists()
    sh(world.root, 'config', 'remote.origin.receivepack', f'sh -c "echo x > {seen.as_posix()}"')
    with pytest.raises(ValueError, match='son propre programme'):
        chain.publish(run_id)
    assert not seen.exists()
    sh(world.root, 'config', '--unset', 'remote.origin.receivepack')
    sh(world.root, 'config', '--unset', 'core.hooksPath')
    (world.root / '.husky/pre-push').unlink()
    (world.root / '.husky').rmdir()
    # On GitHub, a pull request is opened once; its text names who did what and no folder of this PC.
    asked, real = [], orchestrator.outside

    def github(root, *argv, **more):
        if argv[0] != 'gh':
            return real(root, *argv, **more)
        asked.append(argv)
        return True, '[]' if argv[2] == 'list' else 'https://github.com/x/y/pull/7'
    monkeypatch.setattr(orchestrator, 'outside', github)
    monkeypatch.setattr(orchestrator, 'git', lambda root, *a, **k: 'https://github.com/x/y' if a[:2] == ('remote', 'get-url') else git(root, *a, **k))
    assert chain.publish(run_id).endswith('https://github.com/x/y/pull/7')
    created = asked[-1]
    assert created[:5] == ('gh', 'pr', 'create', '--base', 'developpement') and 'dev' in created[-1] and str(world.tmp) not in created[-1]
    # Somebody changed that branch on the remote: refused, and their work stays.
    sh(other, 'fetch', '-q')
    sh(other, 'checkout', '-q', branch)
    advance(other, 'leur.txt')
    sh(other, 'commit', '--amend', '-qm', 'réécrit')
    sh(other, 'push', '-q', '--force', 'origin', branch)
    theirs = sh(bare, 'rev-parse', branch)
    sh(world.root, 'commit', '--allow-empty', '-qm', 'suite')
    chain.reconcile(run_id)
    with pytest.raises(ValueError, match='Rien n’a été forcé'):
        chain.publish(run_id, chain.carried(run_id))
    assert sh(bare, 'rev-parse', branch) == theirs
    before = sh(world.root, 'rev-parse', 'HEAD')
    chain.integrate(run_id)
    assert before[:12] in chain.runs.events(run_id)[-1]['message']      # where to come back to


def test_a_result_is_never_integrated_outside_a_branch(world):
    sh(world.root, 'checkout', '-q', '--detach')
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered'
    before = sh(world.root, 'rev-parse', 'HEAD')
    for action in (chain.integrate, chain.reconcile, chain.publish):
        with pytest.raises(ValueError, match='aucune branche'):
            action(run_id)
    assert sh(world.root, 'rev-parse', 'HEAD') == before


def test_integration_refuses_to_lose_local_work(world):
    chain, run_id = world(Scripted('dev', build=good))
    chain.execute(run_id)
    (world.root / 'calc.py').write_text('en cours', encoding='utf-8')
    with pytest.raises(ValueError):
        chain.integrate(run_id)
    assert (world.root / 'calc.py').read_text(encoding='utf-8') == 'en cours'


def test_only_a_confirmed_framing_can_run(world):
    chain, _ = world(Scripted('dev'))
    payload = {f: [] for f in Store.FRAMING_FIELDS} | {'objective': 'x', 'lots': ['A'], 'acceptance': ['a']}
    draft = world.store.add_framing(world.project, 'i', payload)
    with pytest.raises(ValueError):
        chain.create(draft, world.root)


def test_lot_titles_are_short():
    assert orchestrator.lot_title('Fusion des doublons. Écart : ajouter() (x.py:17)') == 'Fusion des doublons'
    assert orchestrator.lot_title('Passer en V2.5 du moteur') == 'Passer en V2.5 du moteur'
    assert orchestrator.lot_title('Créer `relances`. Écart : rien') == 'Créer `relances`'
    assert orchestrator.lot_title('mot ' * 60).endswith('mot…')


def test_plan_order_and_estimate():
    order = levels([step(0), step(1), step(2, ["b.py"], [0])])
    assert [[s["lot"] for s in g] for g in order] == [[0], [1], [2]]
    with pytest.raises(AgentError):
        levels([step(0, depends=[1]), step(1, depends=[0])])
    steps = [{'kind': 'tests', 'state': 'running', 'running_since': 100.0},
             {'kind': 'review', 'state': 'completed', 'running_since': None}]
    assert estimate(steps, {'tests': [10, 20]}, now=100) is None
    low, high = estimate(steps, {'tests': [10, 20, 30, 40, 30]}, now=105)
    assert 0 < low < high
    assert estimate(steps, {'tests': [10, 20, 30, 40]}, now=105) is None   # too few
    assert estimate(steps, {'tests': [1, 2, 60, 300, 900]}, now=105) is None   # too scattered
    assert progress(steps) == 50


def test_the_estimate_says_what_it_rests_on_and_why_it_is_unknown():
    """Exigence 3 : the same rules as estimate, which stays as it is; only the count and the reason are added."""
    steps = [{'kind': 'tests', 'state': 'running', 'running_since': 100.0},
             {'kind': 'review', 'state': 'completed', 'running_since': None}]
    basis = orchestrator.estimate_basis
    assert basis(steps, {'tests': [10, 20, 30, 40, 30]}) == {'mesures': 5, 'raison': None, 'vues': None, 'minimum': 5}
    assert basis(steps, {'tests': [10, 20, 30, 40]}) == {'mesures': 4, 'raison': 'peu', 'vues': 4, 'minimum': 5}
    assert basis(steps, {'tests': [1, 2, 60, 300, 900]})['raison'] == 'irreguliers'
    assert basis(steps, {})['raison'] == 'peu' and basis(steps, {})['vues'] == 0
    # The finished review and an optional correction without measures are left out, as estimate does.
    more = [*steps, {'kind': 'correction', 'state': 'pending', 'running_since': None},
            {'kind': 'baseline', 'state': 'pending', 'running_since': None}]
    assert basis(more, {'tests': [10, 20, 30, 40, 30]}) == {'mesures': 5, 'raison': None, 'vues': None, 'minimum': 5}
    assert estimate(more, {'tests': [10, 20, 30, 40, 30]}, now=105) is not None
    for seen in ([10, 20, 30, 40], [1, 2, 60, 300, 900], [10, 20, 30, 40, 30]):
        assert (estimate(steps, {'tests': seen}, now=105) is None) == (basis(steps, {'tests': seen})['raison'] is not None)


def test_reflection_reads_committed_code_and_keeps_the_conversation(world):
    seen = {}
    def frame(cwd, prompt):
        seen['prompt'] = prompt
        assert (cwd / 'calc.py').is_file() and not (cwd / '.env').exists()
        payload = {f: [] for f in Store.FRAMING_FIELDS + ('proposal', 'critique', 'choices')}
        return payload | {'objective': 'But', 'sources': ['calc.py:1', 'inventé.py'], 'acceptance': ['ok'],
                          'lots': ['A']}
    pool = AgentPool(world.tmp / 'agents.json', [Scripted('chef', frame=frame), Scripted('autre')])
    first, agent = reflect(world.store, world.project, world.root, 'Ma demande', pool)
    payload = world.store.framings(world.project)[-1]['payload']
    assert agent == 'chef' and payload['sources'][0].endswith(':calc.py') and len(payload['sources']) == 1
    assert 'inventé.py' in payload['assumptions'][0] and payload['missing_sources'] == []
    world.store.decide_framing(first, 'correction', 'Moi', 'Plutôt en plus simple')
    reflect(world.store, world.project, world.root, 'Ma demande', pool, parent_id=first)
    assert 'Plutôt en plus simple' in seen['prompt'].split('"conversation"')[1]
    who, opinion = second_opinion(world.store.framings(world.project)[-1], world.root, pool, author='chef')
    assert who == 'autre' and opinion['verdict'] == 'reserve'


FIX = 'Corriger add dans calc.py. add doit rendre la somme de ses deux nombres, sans changer les autres fonctions.'


def test_a_simple_correction_takes_three_calls_at_most(world):
    dev, other = Scripted('dev', build=good), Scripted('relecteur')
    chain, run_id = world(dev, other, lots=(FIX,))
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert dev.calls + other.calls == ['write', 'review']        # with the framing: three
    assert run['tests']['results'][0]['status'] == 'passed' and run['review']['independent']
    planning = next(s for s in world.runs.steps(run_id) if s['kind'] == 'planning')
    assert planning['state'] == 'skipped' and 'déjà décrite' in planning['detail']['text']
    assert next(s for s in world.runs.steps(run_id) if s['lot'] == 0)['detail']['unplanned'] == []


@pytest.mark.parametrize('lots', [(FIX, FIX), ('Lot A',), ('Analyser add. ' + FIX,), (FIX * 20,)])
def test_a_larger_vague_or_analysis_request_is_still_planned(world, lots):
    payload = {'lots': list(lots), 'acceptance': ['x']}
    assert not orchestrator.direct(payload)


def test_an_agent_that_keeps_failing_comes_after_the_others(world):
    pool = AgentPool(world.tmp / 'choix.json', [Scripted('a'), Scripted('b')])
    invalid = AgentError('invalid', 'x')
    pool.record('a', write=True, error=invalid)
    assert pool.choose(write=True).id == 'a'                     # one failure proves nothing
    for kind in ('quota', 'transient', 'cost'):
        pool.record('a', write=True, error=AgentError(kind, 'x'))
    assert pool.failing('a', write=True) == 1                    # a plan or an outage is not the agent's work
    pool.record('a', write=True, error=invalid)
    assert pool.choose(write=True).id == 'b' and pool.choose().id == 'a'   # apart for reading and writing
    assert pool.choose(write=True, exclude=('b',)).id == 'a'     # still there when nobody else is left
    assert AgentPool(world.tmp / 'choix.json', [Scripted('a'), Scripted('b')]).choose(write=True).id == 'b'
    pool.record('a', write=True, duration_s=1.0)
    assert pool.choose(write=True).id == 'a'


def spec(lot, difficulty='standard', files=None, depends=(), size=100, **more):
    return step(lot, files or (f'f{lot}.py',), depends, difficulty=difficulty, **more) | {'instructions': 'x' * size}


def grouped(plan, **more):
    return [[s['lot'], *s.get('with', ())] for s in orchestrator.batches(plan, more.pop('tested', True), **more)]


def test_light_lots_are_joined_and_nothing_else():
    assert grouped([spec(0), spec(1, depends=(0,)), spec(2)]) == [[0, 1, 2]]
    # Conception, sensitive work, another level, too much to read or a lot in between: apart.
    assert grouped([spec(0), spec(1, 'complex'), spec(2, 'simple')]) == [[0], [1], [2]]
    assert grouped([spec(0), spec(1, title='Migration des données')]) == [[0], [1]]
    assert grouped([spec(0, size=4000), spec(1, size=4000)]) == [[0], [1]]
    assert grouped([spec(0), spec(1, 'complex', depends=(0,)), spec(2, depends=(1,))]) == [[0], [1], [2]]
    assert grouped([spec(n) for n in range(20)]) == [[*range(8)], [*range(8, 16)], [*range(16, 20)]]
    assert grouped([spec(0), spec(1), spec(2, depends=(0,))], done=(0,)) == [[1, 2]]


def test_the_pace_follows_plan_durations_and_tests():
    pace, long, court = orchestrator.pace, {'development': [300, 400, 500]}, {'development': [30, 40, 50]}
    assert pace(None, {}, True) == orchestrator.Pace()                  # nothing known: nothing assumed
    spent, free = pace(.9, long, True), pace(.1, long, True, cores=8)
    assert spent.parallel == 1 and spent.lots < orchestrator.Pace().lots < free.lots and free.parallel == 3
    assert pace(.1, long, True, cores=4).parallel == 2 and pace(.1, court, True).join_free
    assert pace(.1, long, False).files < free.files and 'sans test' in pace(None, {}, False).why
    plan = [spec(0, size=900), spec(1, size=900), spec(2, size=900, depends=(0,))]
    assert grouped(plan, rythme=spent) == [[0, 1, 2]]                   # least calls
    assert grouped(plan, rythme=free) == [[0, 2], [1]]                  # only what must follow is joined
    side = [spec(0, size=900), spec(1, size=900)]
    assert [len(g) for g in orchestrator.levels(orchestrator.batches(side, True, (), free), free.parallel)] == [2]
    assert [len(g) for g in orchestrator.levels([spec(0), spec(1, 'complex')], spent.parallel)] == [1, 1]


def test_joined_lots_cost_one_call_and_each_stays_traceable(world):
    def build(cwd, prompt):
        good(cwd, prompt)
        (cwd / 'autre.py').write_text('x = 1\n', encoding='utf-8')
        assert 'Lot 1' in prompt and 'Lot 2' in prompt
    dev = Scripted('dev', build=build, plan=[step(0, difficulty='standard'), step(1, ('autre.py',), difficulty='standard')])
    chain, run_id = world(dev, Scripted('relecteur'), lots=('Lot A', 'Lot B'))
    assert chain.execute(run_id) == 'delivered'
    done = [s for s in world.runs.steps(run_id) if s['lot'] is not None]
    assert dev.calls.count('write') == 1 and [s['state'] for s in done] == ['completed'] * 2
    assert done[1]['detail']['files'] == ['autre.py'] and done[1]['detail']['commit'] == done[0]['detail']['commit']
    assert missions(world) == ['completed'] * 2
    assert not any('comptabilité' in p['constat'] for p in chain.reliability(run_id))


def test_a_long_difference_hides_no_file():
    parts = [f'diff --git a/{n} b/{n}\n' + 'ligne\n' * size for n, size in (('gros', 5000), ('petit', 3), ('dernier', 5))]
    said = orchestrator.share(''.join(parts), 2000)
    assert len(said) < 2200 and parts[1] in said and parts[2] in said and 'non transmise' in said


def test_a_lot_receives_whole_the_report_it_builds_on_even_joined_or_after_a_resume(world):
    seen = {}

    def build(cwd, prompt):
        lot = json.loads(prompt.split('--- DONNÉES ---\n', 1)[1])
        seen[lot['etape']['lot']] = {n['lot']: n['résultat'] for n in lot['etapes_terminees']}
        good(cwd, prompt)
        (cwd / f'l{lot["etape"]["lot"]}.py').write_text('x = 1\n', encoding='utf-8')
    plan = [step(0, ['l0.py'], difficulty='standard'), step(1, ['calc.py'], difficulty='standard'), step(2, ['l2.py'], (1,)), step(3, ['l3.py'], (2,))]
    chain, run_id = world(Scripted('dev', build=build, plan=plan), Scripted('relecteur'), lots=('A', 'B', 'C', 'D'))
    real = chain._build

    def long_report(run_id, payload, spec, *rest, **more):
        result = real(run_id, payload, spec, *rest, **more)
        first = chain._step(run_id, lot=spec['lot'])
        world.runs.update_step(first['id'], detail={**first['detail'], 'text': 'compte rendu ' * 200})
        return result
    chain._build = long_report
    assert chain.execute(run_id) == 'delivered'
    # Lot 2 needs lot 1, carried out with lot 0: the shared report arrives whole; lot 3 only needs lot 2.
    assert set(seen[2]) >= {0} and len(seen[2][0]) > 2000 and 1 not in seen[2]
    assert len(seen[3][0]) < 700


def test_an_old_failure_keeps_its_name_when_a_subfolder_has_its_own_settings(world):
    """Rerun by file, pytest took the subfolder as its root and renamed every test: all looked new, and a correction was planned."""
    (world.root / 'part').mkdir()
    (world.root / 'part/pyproject.toml').write_text('[tool.pytest.ini_options]\naddopts = "-q"\n', encoding='utf-8')
    for name in ('part/test_inside.py', 'test_old.py'):
        (world.root / name).write_text(f'def test_{name[-6:-3].strip("_")}_old():\n    assert False\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'part/pyproject.toml', 'part/test_inside.py', 'test_old.py')
    sh(world.root, 'commit', '-m', 'échecs anciens')
    dev = Scripted('dev', build=good)
    chain, run_id = world(dev, Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered', world.runs.run(run_id)['message']
    result = world.runs.run(run_id)['tests']['results'][0]
    assert len(result['deja_avant']) == 2 and not result['nouveaux'] and dev.calls.count('write') == 1


def test_an_old_failure_is_recognised_in_a_project_with_subtests(world):
    """« 24 subtests passed » in the last line hid the count: an old failure then cost two useless corrections."""
    (world.root / 'test_old.py').write_text(
        'import unittest\n\nclass T(unittest.TestCase):\n    def test_old(self):\n        self.fail("connu")\n\n'
        '    def test_parts(self):\n        for i in range(3):\n            with self.subTest("part", i=i):\n                self.assertNotEqual(i, 1)\n\n'
        '    def test_fine(self):\n        for i in range(3):\n            with self.subTest(i=i):\n                pass\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'test_old.py')
    sh(world.root, 'commit', '-m', 'échec ancien')
    dev = Scripted('dev', build=good)
    chain, run_id = world(dev, Scripted('relecteur'))
    assert chain.execute(run_id) == 'delivered', world.runs.run(run_id)['message']
    result = world.runs.run(run_id)['tests']['results'][0]
    assert result['deja_avant'] == ['test_old.py::T::test_old', 'test_old.py::T::test_parts'] and not result['nouveaux']
    assert dev.calls.count('write') == 1                         # nothing to correct: no call for it
    assert orchestrator.tally(result)[0].startswith('2 en échec')


def test_an_approved_result_nobody_can_improve_waits_for_the_user_not_for_an_agent(world):
    def build(cwd, prompt):
        if dev.calls.count('write') == 1:
            bad(cwd, prompt)                                     # the tests refuse it, the review approves, nobody corrects
    dev = Scripted('dev', build=build)
    chain, run_id = world(dev, Scripted('relecteur', build=lambda c, p: None))
    assert chain.execute(run_id) == 'attention'
    run = world.runs.run(run_id)
    assert 'Nouveaux échecs' in run['message'] and 'Aucun agent' not in run['message']
    assert run['branch'] not in sh(world.root, 'branch', '--list', run['branch'])


LOT = 'Clarifier add. Écrire a + b dans calc.py, sans changer la signature ni le résultat, tests inchangés.'
OTHER = 'Documenter add. Ajouter dans notes.md une phrase sur la fonction add, rien d’autre dans le projet.'


def test_the_framing_is_the_plan_when_it_says_enough_and_only_then():
    plan = lambda *lines, lots=(LOT, OTHER): orchestrator.framed_plan({'lots': list(lots), 'etapes': list(lines)})
    good_lines = ('1 | standard | calc.py, `tests/test_calc.py` | -', '2 | simple | notes.md | lot 1')
    first, second = plan(*good_lines)
    assert first['files'] == ['calc.py', 'tests/test_calc.py'] and first['instructions'] == LOT and first['difficulty'] == 'standard'
    assert second['depends_on'] == [0] and second['title'] == 'Documenter add'
    assert plan('1 | standard | calc.py | -', '2 | complex | - | - | analyse')[1]['changes_files'] is False
    for wrong in (good_lines[:1], ('1 | à préciser | calc.py | -', good_lines[1]), ('1 | standard | - | -', good_lines[1]),
                  ('1 | standard | ../calc.py | -', good_lines[1]), ('1 | standard | C:/x/calc.py | -', good_lines[1]),
                  ('1 | standard | calc.py | 2', good_lines[1]), ('1 | standard | calc.py | 7', good_lines[1]),
                  ('1 | standard | calc.py | après la migration', good_lines[1]), tuple(reversed(good_lines)), ()):
        assert plan(*wrong) is None, wrong
    assert plan(*good_lines, lots=('Court.', OTHER)) is None and orchestrator.framed_plan({'lots': [LOT]}) is None


def test_a_described_mission_spends_no_planning_call_and_loses_nothing(world):
    prompts = []

    def build(cwd, prompt):
        prompts.append(prompt)
        good(cwd, prompt)
        (cwd / 'notes.md').write_text('add additionne.\n', encoding='utf-8')
    dev, other = Scripted('dev', build=build), Scripted('relecteur')
    chain, run_id = world(dev, other, lots=(LOT, OTHER), requirements=['Signature inchangée'], proposal=['Texte pour l’utilisateur'],
                          etapes=['1 | standard | calc.py | -', '2 | standard | notes.md | -'])
    assert chain.execute(run_id) == 'delivered'
    assert 'plan' not in dev.calls + other.calls and dev.calls.count('write') == 1 and other.calls == ['review']
    assert LOT in prompts[0] and OTHER in prompts[0] and 'Signature inchangée' in prompts[0]
    assert 'Texte pour l’utilisateur' not in prompts[0] and prompts[0].count(LOT) == 1   # said once
    planning = next(s for s in world.runs.steps(run_id) if s['kind'] == 'planning')
    assert planning['state'] == 'skipped' and 'cadrage' in planning['detail']['text'] and missions(world) == ['completed'] * 2
    chain, run_id = world(dev, other, lots=(LOT, OTHER), etapes=['1 | à préciser | calc.py | -', '2 | standard | notes.md | -'])
    dev.plan = [step(0), step(1, files=('notes.md',))]
    chain.execute(run_id)
    assert 'plan' in dev.calls + other.calls                     # not enough said: the planning call stays


def test_a_control_is_lighter_only_for_modest_tested_and_harmless_work():
    run = {'plan': [spec(0)], 'corrections': 0, 'tests': {'results': [{'status': 'passed', 'code': 0, 'output': '2 passed in 0.1s'}]}}
    makers = [{'level': orchestrator.STANDARD}]
    light = lambda **changes: orchestrator.light_review(run | changes, makers)
    assert light()
    assert light(tests={'results': [{'status': 'failed', 'code': 1, 'output': '1 failed, 1 passed in 0.1s',
                                     'failed': ['test_a.py::old'], 'deja_avant': ['test_a.py::old'], 'nouveaux': [], 'instables': []}]})
    assert not light(tests={'results': []}) and not light(corrections=1)
    assert not light(tests={'results': [{'status': 'failed'}]}) and not light(tests={'results': [{'status': 'failed', 'nouveaux': ['x']}]})
    assert not light(plan=[spec(0) | {'instructions': 'Change la migration de la base'}])
    assert not orchestrator.light_review(run, [{'level': orchestrator.ADVANCED}]) and not orchestrator.light_review(run, [])


def test_what_a_framing_cost_is_kept_apart_from_guesses(world):
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    framing = world.runs.run(run_id)['framing_id']
    world.runs.add_framing_calls(framing, [
        {'agent': 'dev', 'model': 'm', 'duration_s': 2.0, 'sent_chars': 10, 'usage': {'input_tokens': 5, 'output_tokens': 7}},
        {'agent': 'dev', 'model': '', 'duration_s': 1.0, 'sent_chars': 3, 'usage': {}}])
    assert [(c['tokens_in'], c['tokens_out']) for c in world.runs.framing_calls(framing)] == [(5, 7), (None, None)]


def test_reflection_is_medium_only_for_a_short_and_harmless_request():
    from reflection import simple_request
    assert simple_request('Corrige l’arrondi de la remise et ajoute un test.')
    for broad in ('Auditer le projet', 'Refonds l’écran d’accueil', 'Réalisons un chantier de nettoyage du dossier local',
                  "Reprendre l'existant", 'Vérifier la documentation : compare les documents au code réel'):
        assert not simple_request(broad), broad
    assert not simple_request('x' * 1501) and not simple_request('Change le mot de passe par défaut') and not simple_request('Corrige', 'parent')


def test_a_list_leaves_raw_test_output_on_the_disk_and_a_run_gives_it_whole(tmp_path):
    runs = orchestrator.RunStore(tmp_path / 'missions.db')
    result = {'command': 'pytest', 'status': 'failed', 'code': 1, 'failed': ['t::a'], 'output': 'é"\\\n' * 4000, 'incident': 'x'}
    for n, state in enumerate(('delivered', 'suspended', 'cancelled')):
        with runs.transaction() as db:
            db.execute("INSERT INTO runs(id,project_id,framing_id,title,root,state,message,base_branch,base_sha,head_sha,branch,commands,created_at)"
                       " VALUES(?,'p',?,'t','r',?,'m','b','1','2','c','[]',?)", (f'm{n}', f'f{n}', state, n))
    runs.update_run('m0', baseline=[result], tests={'commit': 'abc', 'reuni': True, 'results': [result, result]})
    runs.update_run('m1', baseline=[], tests={'commit': 'abc', 'results': []})
    light = {k: v for k, v in result.items() if k not in ('output', 'incident')}
    listed = {r['id']: r for r in runs.runs('p')}
    assert list(listed) == ['m2', 'm1', 'm0'] and set(listed['m0']) == set(runs.run('m0'))
    assert listed['m0']['baseline'] == [light] and listed['m0']['tests'] == {'commit': 'abc', 'reuni': True, 'results': [light, light]}
    assert (listed['m1']['baseline'], listed['m1']['tests']['results'], listed['m2']['baseline'], listed['m2']['tests']) == ([], [], None, None)
    assert runs.run('m0')['baseline'] == [result] and runs.run('m0')['tests']['results'] == [result, result]
    assert [r['id'] for r in runs.runs(states=('suspended', 'cancelled'))] == ['m2', 'm1']
    runs.event('m0', 'Intégré dans principale')
    runs.event('m1', 'Non Intégré dans principale')
    assert runs.joined() == {'m0'}


# Parallel groups in the verification: the real comparison methods, supplied group and command results only.

APP = [sys.executable, '-m', 'pytest', '-q']      # the form detect_commands gives


class _Said:
    def __init__(self):
        self.events = []

    def event(self, _id, text):
        self.events.append(text)

    def runs(self, project_id=None, states=()):
        return []


def grouped_engine(folder):
    engine = Orchestrator.__new__(Orchestrator)
    engine.runs = _Said()
    engine._checkout = lambda _id, sha: folder
    engine._asked = lambda _run, _commands: []
    engine._complement = lambda *a: []
    return engine


def grouped_run(commands=(['auto'],), personal=False):
    return {'id': 'm', 'project_id': 'p', 'base_sha': 'a' * 40, 'head_sha': 'b' * 40, 'root': 'C:\\projet',
            'commands': list(commands), 'tools': {'commandes_personnelles': personal}, 'tests': None,
            'baseline': [{'command': ' '.join(APP), 'status': 'ready'}]}


def supplied_commands(monkeypatch, *answers):
    seen, left = [], list(answers)

    def run_commands(folder, planned, stop_event, watch=None, limit=orchestrator.TEST_TIMEOUT_S, box=None, root=None):
        (argv, _), = planned
        seen.append({'argv': list(argv), 'limit': limit, 'box': box})
        answer = left.pop(0)
        return [{'command': ' '.join(map(str, argv)), 'argv': list(argv), 'code': int(answer['status'] != 'passed'),
                 'duration_s': 1.0, **answer}]
    monkeypatch.setattr(orchestrator, 'run_commands', run_commands)
    return seen


def grouped_result(status, **more):
    return {'command': ' '.join(APP), 'argv': APP, 'status': status, 'code': 1 if status == 'failed' else 0, 'duration_s': 3.0,
            'output': 'Tests en 2 groupes parallèles', 'groupes': {'nombre': 2, 'fichiers': [['test_a.py'], ['test_b.py']],
                                                                  'essais': 4, 'duree_murale': 3.0, 'durees': {}, 'etats': {}}, **more}


def test_a_test_failing_in_groups_and_passing_alone_is_unstable_and_said(tmp_path, monkeypatch):
    (tmp_path / 'test_a.py').write_text('def test_x():\n    pass\n', encoding='utf-8')
    engine, run, box, launched = grouped_engine(tmp_path), grouped_run(), object(), []
    monkeypatch.setattr(orchestrator.groupes, 'run_groups', lambda *a, **k: launched.append(a) or (
        grouped_result('failed', failed=['test_a.py::test_x']), '', 3.0))
    seen = supplied_commands(monkeypatch, {'status': 'passed', 'output': '1 passed in 0.1s'},
                             {'status': 'passed', 'output': '1 passed in 0.1s'})
    result, = engine._verify_in(box, run, tmp_path, [APP], [], Control(), None)
    assert len(launched) == 1 and launched[0][0] is box
    assert [s['argv'][-1] for s in seen] == ['test_a.py', 'test_a.py::test_x']      # the original version, then alone
    assert result['instables'] == ['test_a.py::test_x'] and result['nouveaux'] == [] and result['deja_avant'] == []
    assert any(c.startswith('Relance isolée') for c in result['comparaisons'])
    said = orchestrator.outcome_text([result])
    assert 'Échouent en groupes parallèles mais réussissent relancés seuls : test_a.py::test_x' in said
    assert 'En 2 groupes parallèles' in said
    assert any('2 groupes parallèles' in e for e in engine.runs.events)


@pytest.mark.parametrize('commands, personal, with_box', [
    ([APP], True, True),                                                       # a personal command
    ([[sys.executable, '-m', 'unittest', 'discover', '-s', '.']], False, True),  # unittest, even proposed
    ([APP], False, False),                                                     # no enclosure open
    ([[*APP, '-x']], False, True),                                             # another form of pytest
])
def test_other_commands_run_as_before_in_one_process(tmp_path, monkeypatch, commands, personal, with_box):
    engine, run = grouped_engine(tmp_path), grouped_run(commands, personal)
    monkeypatch.setattr(orchestrator.groupes, 'run_groups', lambda *a, **k: pytest.fail('aucun groupe attendu'))
    box = object() if with_box else None
    seen = supplied_commands(monkeypatch, {'status': 'passed', 'output': '3 passed in 0.5s'})
    result, = engine._verify_in(box, run, tmp_path, commands, [], Control(), None)
    assert seen == [{'argv': commands[0], 'limit': orchestrator.TEST_TIMEOUT_S, 'box': box}]
    assert result['status'] == 'passed' and result['output'] == '3 passed in 0.5s' and 'groupes' not in result
    assert not any('groupes' in e for e in engine.runs.events)


def test_groups_that_miss_tests_or_cannot_be_formed_leave_the_command_to_one_process(tmp_path, monkeypatch):
    engine, run, box = grouped_engine(tmp_path), grouped_run(), object()
    incomplete = grouped_result('error', incomplet={'manquants': 2, 'etrangers': 0, 'exemples': ['test_b.py::t']})
    monkeypatch.setattr(orchestrator.groupes, 'run_groups', lambda *a, **k: (incomplete, '', 10.0))
    seen = supplied_commands(monkeypatch, {'status': 'passed', 'output': '4 passed in 1s'})
    result, = engine._verify_in(box, run, tmp_path, [APP], [], Control(), None)
    assert seen[0]['argv'] == APP and seen[0]['limit'] == orchestrator.TEST_TIMEOUT_S - 10.0      # one limit for everything
    assert result['status'] == 'passed' and result['essais'][0].startswith('Groupes parallèles — ')
    assert 'incomplète : 2 essai(s)' in result['essais'][0]
    assert any('un seul processus : 2 essai(s) sans résultat' in e for e in engine.runs.events)
    monkeypatch.setattr(orchestrator.groupes, 'run_groups', lambda *a, **k: (None, 'moins de 2 cœurs', 0.0))
    supplied_commands(monkeypatch, {'status': 'passed', 'output': '4 passed in 1s'})
    assert engine._verify_in(box, run, tmp_path, [APP], [], Control(), None)[0]['status'] == 'passed'
    assert engine.runs.events[-1] == 'Tests lancés en un seul processus : moins de 2 cœurs.'
    monkeypatch.setattr(orchestrator.groupes, 'run_groups', lambda *a, **k: ({'status': 'interrupted'}, '', 1.0))
    with pytest.raises(orchestrator.Stopped):
        engine._verify_in(box, run, tmp_path, [APP], [], Control(), None)


# Reuse of unchanged evidence: the same version, the same words and the same fingerprint, or the measure is made again.

def test_a_resume_keeps_its_results_only_in_the_same_environment(tmp_path, monkeypatch):
    engine, run = grouped_engine(tmp_path), grouped_run()
    stopped = {'command': ' '.join(APP), 'argv': APP, 'status': 'timeout', 'code': None, 'duration_s': 1200.0, 'output': '',
               'empreinte': orchestrator._print(APP)}
    run['tests'] = json.loads(json.dumps({'commit': run['head_sha'], 'reprise': True, 'results': [stopped]}))
    assert Orchestrator._again(run) == {' '.join(APP)} and Orchestrator._moved(run) == ''
    monkeypatch.setattr(orchestrator.mxc, 'enabled', lambda: True)      # the enclosure mode is part of the fingerprint
    assert Orchestrator._again(run) is None and 'mode d’enceinte' in Orchestrator._moved(run)
    seen = supplied_commands(monkeypatch, {'status': 'passed', 'output': '4 passed in 1s'})
    result, = engine._verify_in(None, run, tmp_path, [APP], [], Control(), None)
    assert [s['argv'] for s in seen] == [APP] and result['status'] == 'passed' and result['empreinte'][-1] == 'mxc'
    assert any('tout est relancé' in e and 'mode d’enceinte' in e for e in engine.runs.events)


def test_the_same_version_is_tested_again_only_when_its_environment_changed(tmp_path, monkeypatch):
    from contextlib import nullcontext
    run = grouped_run()
    passed = {'command': ' '.join(APP), 'argv': APP, 'status': 'passed', 'code': 0, 'duration_s': 3.0,
              'output': '4 passed in 1s', 'empreinte': orchestrator._print(APP)}
    run['tests'] = {'commit': run['head_sha'], 'results': [passed]}
    engine, verified = grouped_engine(tmp_path), []
    engine.runs.run = lambda _id: run
    engine.runs.update_step = lambda *a, **k: None
    engine.runs.update_run = lambda _id, **fields: run.update(fields)
    engine._step = lambda *a, **k: {'id': 't'}
    engine._running = lambda step: nullcontext()
    engine._watch = lambda _id: None
    engine._repo = lambda _id: tmp_path
    engine._test_diff = lambda *a: 'M\0calc.py\0'
    engine._verify = lambda r, control, watch: verified.append(r['head_sha']) or [{**passed, 'empreinte': orchestrator._print(APP)}]
    engine._test('m', Control())
    assert verified == [] and not engine.runs.events      # same version, same words, same fingerprint: nothing runs
    monkeypatch.setattr(orchestrator.mxc, 'enabled', lambda: True)
    engine._test('m', Control())
    assert verified == [run['head_sha']] and run['tests']['results'][0]['empreinte'][-1] == 'mxc'
    assert any(e.startswith('Vérifications relancées sur la même version') and 'mode d’enceinte' in e for e in engine.runs.events)


def test_an_original_measure_is_reused_only_with_the_same_fingerprint(tmp_path, monkeypatch):
    engine, run = grouped_engine(tmp_path), grouped_run()
    engine._step = lambda *a, **k: None
    run['baseline'] = [{'command': ' '.join(APP), 'status': 'passed', 'duration_s': 100.0}]
    seen = supplied_commands(monkeypatch, {'status': 'timeout', 'output': ''}, {'status': 'passed', 'duration_s': 100.0, 'output': '4 passed in 100.0s'})
    first, = engine._verify_in(None, run, tmp_path, [APP], [], Control(), None)
    assert len(seen) == 2 and first['origine']['cadre'] == orchestrator._print(APP)
    later = {**run, 'tests': json.loads(json.dumps({'commit': run['head_sha'], 'results': [first]})), 'head_sha': 'c' * 40}
    seen = supplied_commands(monkeypatch, {'status': 'timeout', 'output': ''})
    again, = engine._verify_in(None, later, tmp_path, [APP], [], Control(), None)
    assert len(seen) == 1 and again['origine'] == later['tests']['results'][0]['origine']
    assert any('mesure déjà faite' in c for c in again['comparaisons'])
    monkeypatch.setattr(orchestrator.mxc, 'enabled', lambda: True)
    seen = supplied_commands(monkeypatch, {'status': 'timeout', 'output': ''}, {'status': 'passed', 'duration_s': 100.0, 'output': '4 passed in 100.0s'})
    moved, = engine._verify_in(None, later, tmp_path, [APP], [], Control(), None)
    assert len(seen) == 2 and 'environnement différent : mode d’enceinte' in moved['comparaisons'][0]


def test_a_wider_original_measure_answers_for_fewer_files_without_running_again(tmp_path, monkeypatch):
    """Reproduces a redundant run on the original version: a correction left failures in one of the two files already
    measured there, and the exact words no longer matched."""
    for name in ('test_a.py', 'test_b.py'):
        (tmp_path / name).write_text('def test_x():\n    pass\n', encoding='utf-8')
    engine, run = grouped_engine(tmp_path), grouped_run()
    both = ['test_a.py::x', 'test_b.py::y']
    seen = supplied_commands(monkeypatch, {'status': 'failed', 'failed': both}, {'status': 'passed', 'output': 'PASSED test_a.py::x\nPASSED test_b.py::y\n2 passed in 0.1s'},
                             {'status': 'failed', 'failed': both})
    first, = engine._verify_in(None, run, tmp_path, [APP], [], Control(), None)
    assert seen[1]['argv'][-2:] == ['test_a.py', 'test_b.py'] and first['nouveaux'] == both
    later = {**run, 'tests': json.loads(json.dumps({'commit': run['head_sha'], 'results': [first]})), 'head_sha': 'c' * 40}
    seen = supplied_commands(monkeypatch, {'status': 'failed', 'failed': ['test_a.py::x']}, {'status': 'failed', 'failed': ['test_a.py::x']})
    second, = engine._verify_in(None, later, tmp_path, [APP], [], Control(), None)
    assert len(seen) == 2 and seen[1]['argv'][-1] == 'test_a.py::x'      # the original version was not run again
    assert 'mesure déjà faite' in second['comparaisons'][0] and second['nouveaux'] == ['test_a.py::x']
    assert second['origine_tests']['fichiers'] == ['test_a.py'] and second['origine_tests']['status'] == 'passed'


def test_an_original_measure_of_an_earlier_mission_is_not_run_again(tmp_path, monkeypatch):
    (tmp_path / 'test_a.py').write_text('def test_x():\n    pass\n', encoding='utf-8')
    engine, run = grouped_engine(tmp_path), grouped_run()
    failed = ['test_a.py::x']
    supplied_commands(monkeypatch, {'status': 'failed', 'failed': failed}, {'status': 'failed', 'failed': failed})
    first, = engine._verify_in(None, run, tmp_path, [APP], [], Control(), None)
    earlier = {'id': 'precedente', 'tests': json.loads(json.dumps({'results': [first]}))}
    monkeypatch.setattr(engine, '_others', lambda run: [earlier])
    seen = supplied_commands(monkeypatch, {'status': 'failed', 'failed': failed})
    second, = engine._verify_in(None, grouped_run(), tmp_path, [APP], [], Control(), None)
    assert len(seen) == 1 and second['deja_avant'] == failed
    assert 'mesure déjà faite' in second['comparaisons'][0]


def test_the_start_measure_shows_which_tests_the_original_version_did_not_load(tmp_path, monkeypatch):
    (tmp_path / 'test_a.py').write_text('def test_old():\n    pass\n', encoding='utf-8')
    listed = 'test_a.py::test_old\ntest_b.py::test_t\n\n2 tests collected in 0.01s\n'
    found, _ = orchestrator.usable(tmp_path, [APP], lambda words: {'command': ' '.join(words), 'status': 'passed', 'output': listed},
                                   swap=False)
    assert found[0]['status'] == 'ready' and found[0]['charges'] == ['test_a.py::test_old', 'test_b.py::test_t']
    cut, _ = orchestrator.usable(tmp_path, [APP], lambda words: {'command': '', 'status': 'passed', 'output': listed[20:]}, swap=False)
    assert 'charges' not in cut[0]       # the kept output no longer lists them all: nothing is deduced
    new = ['test_a.py::test_new']
    failing, origin = {'status': 'failed', 'failed': new}, {'status': 'passed', 'output': 'PASSED test_a.py::test_old\n1 passed in 0.1s'}
    # Same fingerprint: the original version is not run; another one (here none recorded): it is, as before.
    for stamp, answers in ((orchestrator._print(APP), [failing, failing]), (None, [failing, origin, failing])):
        engine, run = grouped_engine(tmp_path), grouped_run()
        run['baseline'] = [{**found[0], 'empreinte': stamp}]
        seen = supplied_commands(monkeypatch, *answers)
        result, = engine._verify_in(None, run, tmp_path, [APP], [], Control(), None)
        assert len(seen) == len(answers) and seen[-1]['argv'][-1] == 'test_a.py::test_new' and result['nouveaux'] == new
        skipped = any(c.startswith('Non relancés sur la version d’origine') for c in result.get('comparaisons', []))
        assert skipped is (len(answers) == 2)


def test_what_each_test_file_proved_is_read_only_from_complete_results():
    grouped = grouped_result('failed', failed=['test_b.py::t'])
    grouped['groupes']['etats'] = {'test_a.py': {'passed': 2}, 'test_b.py': {'passed': 1, 'failed': 1}}
    assert orchestrator._proofs(grouped, 'v') == {'test_a.py': ['reussi', 'v'], 'test_b.py': ['echec', 'v']}
    grouped['groupes']['etats']['test_b.py'] = {'passed': 2}
    assert orchestrator._proofs(grouped, 'v') == {}          # failed, yet no file shows why: nothing kept
    del grouped['groupes']['etats']['test_b.py']
    assert orchestrator._proofs({**grouped, 'status': 'passed'}, 'v') == {}      # a file without its own result
    named = {'argv': [*APP, orchestrator.SAME_ROOT, 'test_a.py', 'test_b.py'], 'status': 'failed', 'failed': ['test_b.py::t'],
             'output': 'PASSED test_a.py::t\nFAILED test_b.py::t\n1 failed, 1 passed in 0.1s'}
    assert orchestrator._proofs(named, 'v') == {'test_a.py': ['reussi', 'v'], 'test_b.py': ['echec', 'v']}
    assert orchestrator._proofs({**named, 'failed': None}, 'v') == {}
    assert orchestrator._proofs({'argv': APP, 'status': 'passed'}, 'v') == {}   # the whole suite, files unknown
    assert orchestrator._proofs({**named, 'status': 'error', 'incomplet': {'manquants': 1}}, 'v') == {}


@pytest.mark.parametrize('isolated', [
    {'status': 'passed', 'output': '2 skipped in 0.1s'},
    {'status': 'passed', 'output': '1 passed, 1 skipped in 0.1s'},
    {'status': 'passed', 'output': '1 passed in 0.1s'},
    {'status': 'passed', 'output': '2 passed, 1 deselected in 0.1s'},
    {'status': 'passed', 'output': '2 passed in 0.1s', 'droits': True},
    {'status': 'passed', 'output': '2 passed in 0.1s', 'code': 1},
    {'status': 'failed', 'failed': ['test_a.py::test_x'], 'output': '1 failed, 1 skipped in 0.1s', 'code': 1},
    {'status': 'failed', 'failed': ['test_other.py::test_z'], 'output': '1 failed, 1 passed in 0.1s', 'code': 1},
    {'status': 'failed', 'failed': ['test_a.py::test_x'], 'output': '', 'code': 1},
])
def test_isolated_rerun_does_not_invent_passed_failures(tmp_path, monkeypatch, isolated):
    (tmp_path / 'test_a.py').write_text('def test_x(): pass\ndef test_y(): pass\n', encoding='utf-8')
    engine, run = grouped_engine(tmp_path), grouped_run()
    failed = ['test_a.py::test_x', 'test_a.py::test_y']
    supplied_commands(monkeypatch, {'status': 'passed', 'output': 'PASSED test_a.py::test_x\nPASSED test_a.py::test_y\n2 passed in 0.1s'}, isolated)
    result = {'status': 'failed', 'failed': failed}
    engine._tell_apart(run, result, APP, {'status': 'ready'}, Control(), None)
    assert result['instables'] == [] and result['nouveaux'] == failed


@pytest.mark.parametrize('isolated,unstable', [
    ({'status': 'passed', 'output': '2 passed, 1 warning in 0.1s'}, ['test_a.py::test_x', 'test_a.py::test_y']),
    ({'status': 'failed', 'failed': ['test_a.py::test_x'], 'output': '1 failed, 1 passed in 0.1s', 'code': 1},
     ['test_a.py::test_y']),
])
def test_isolated_rerun_proves_exact_selected_passes(tmp_path, monkeypatch, isolated, unstable):
    (tmp_path / 'test_a.py').write_text('def test_x(): pass\ndef test_y(): pass\n', encoding='utf-8')
    engine, run = grouped_engine(tmp_path), grouped_run()
    failed = ['test_a.py::test_x', 'test_a.py::test_y']
    supplied_commands(monkeypatch, {'status': 'passed', 'output': 'PASSED test_a.py::test_x\nPASSED test_a.py::test_y\n2 passed in 0.1s'}, isolated)
    result = {'status': 'failed', 'failed': failed}
    engine._tell_apart(run, result, APP, {'status': 'ready'}, Control(), None)
    assert result['instables'] == unstable
    assert result['nouveaux'] == sorted(set(failed) - set(unstable))


def test_collection_failure_is_not_an_individual_test_pass(tmp_path, monkeypatch):
    (tmp_path / 'test_a.py').write_text('def test_x(): pass\n', encoding='utf-8')
    engine, run = grouped_engine(tmp_path), grouped_run()
    supplied_commands(monkeypatch, {'status': 'passed', 'output': 'PASSED test_a.py::test_x\n1 passed in 0.1s'},
                       {'status': 'passed', 'output': '1 passed in 0.1s'})
    result = {'status': 'failed', 'failed': ['test_a.py']}
    engine._tell_apart(run, result, APP, {'status': 'ready'}, Control(), None)
    assert result['instables'] == [] and result['nouveaux'] == ['test_a.py']

@pytest.mark.parametrize('counts, status, extra, expected', [
    ({'test_a.py': {'passed': 3}, 'test_b.py': {'skipped': 1}}, 'passed', {}, {'test_a.py': 'reussi', 'test_b.py': 'non_verifie'}),
    ({'test_a.py': {'passed': 2, 'skipped': 1}, 'test_b.py': {'passed': 1}}, 'passed', {}, {'test_a.py': 'non_verifie', 'test_b.py': 'reussi'}),
    ({'test_a.py': {'passed': 3}, 'test_b.py': {'failed': 1}}, 'failed', {'droits': True}, {}),
    ({'test_a.py': {'passed': 3}, 'test_b.py': {}}, 'passed', {}, {}),
    ({'test_a.py': {'passed': 3}, 'test_b.py': {'passed': -1}}, 'passed', {}, {}),
    ({'test_a.py': {'passed': 3}, 'test_b.py': {'passed': True}}, 'passed', {}, {}),
    ({'test_a.py': {'passed': 3}, 'test_b.py': {'passed': 2}}, 'passed', {}, {}),
])
def test_file_reuse_needs_real_group_evidence(counts, status, extra, expected):
    result = grouped_result(status, **extra)
    result['groupes']['etats'] = counts
    assert orchestrator._proofs(result, 'v') == {f: [state, 'v'] for f, state in expected.items()}


@pytest.mark.parametrize('output, failed, status, expected', [
    ('2 skipped in 0.1s', [], 'passed', {}),
    ('1 passed, 1 skipped in 0.1s', [], 'passed', {}),
    ('PASSED test_a.py::t\n1 passed in 0.1s', [], 'passed', {}),
    ('PASSED test_a.py::t\nPASSED test_a.py::u\n2 passed in 0.1s', [], 'passed', {}),
    ('PASSED test_a.py::t\nPASSED test_b.py::t\n3 passed in 0.1s', [], 'passed', {}),
    ('PASSED test_a.py::t\nPASSED test_b.py::t\nPASSED test_c.py::t\n3 passed in 0.1s', [], 'passed', {}),
    ('PASSED test_a.py::t\nPASSED test_a.py::t\nPASSED test_b.py::t\n3 passed in 0.1s', [], 'passed', {}),
    ('PASSED test_a.py::t\n1 passed, 1 failed, 1 skipped in 0.1s', ['test_b.py::t'], 'failed', {}),
    ('PASSED test_a.py::t\nPASSED test_b.py::t\n2 passed in 0.1s', [], 'passed', {'test_a.py': 'reussi', 'test_b.py': 'reussi'}),
    ('PASSED test_a.py::t\nFAILED test_b.py::t\n1 failed, 1 passed in 0.1s', ['test_b.py::t'], 'failed', {'test_a.py': 'reussi', 'test_b.py': 'echec'}),
])
def test_serial_named_files_need_each_test_result(output, failed, status, expected):
    result = {'argv': [*APP, orchestrator.SAME_ROOT, 'test_a.py', 'test_b.py'], 'status': status,
              'code': 0 if status == 'passed' else 1, 'output': output, 'failed': failed}
    assert orchestrator._proofs(result, 'v') == {f: [state, 'v'] for f, state in expected.items()}


def test_serial_named_file_report_survives_output_display_limit(tmp_path, monkeypatch):
    from types import SimpleNamespace
    words = [*APP, orchestrator.SAME_ROOT, 'test_a.py', 'test_b.py']
    actual = []
    node_a = 'test_a.py::test_a'
    nodes_b = [f'test_b.py::test_b[{n:04d}]' for n in range(600)]
    output = '\n'.join('PASSED ' + n for n in [node_a, *nodes_b]) + '\n601 passed in 0.1s'
    box = SimpleNamespace(copy=tmp_path, sid=None, mxc=False,
                          command=lambda argv, **_: (actual.append(list(argv)) or argv, {}))
    monkeypatch.setattr(orchestrator, 'run_allowlisted_command', lambda *args, **kwargs: SimpleNamespace(
        status='passed', returncode=0, stdout_tail=output, stderr_tail='', duration_s=0.1))
    result, = orchestrator.run_commands(tmp_path, [(words, None)], threading.Event(), box=box)
    assert len(actual) == 1 and '-rpfEsxX' in actual[0] and result['argv'] == words
    assert node_a not in result['output']
    assert orchestrator._proofs(result, 'v') == {'test_a.py': ['reussi', 'v'], 'test_b.py': ['reussi', 'v']}

@pytest.mark.parametrize('bad', [
    {'status': 'passed', 'failed': None},
    {'status': 'passed', 'failed': None, 'incomplet': {'manquants': 1}, 'verifies': ['test_a.py', 'test_b.py']},
    {'status': 'passed', 'failed': ['test_a.py::x'], 'verifies': ['test_a.py']},
    {'status': 'failed', 'failed': ['test_b.py::y'], 'droits': True},
    {'status': 'failed', 'failed': ['test_c.py::z'], 'verifies': ['test_a.py']},
    {'status': 'failed', 'failed': ['test_a.py::x', 'test_a.py::x']},
    {'status': 'failed', 'failed': ['test_a.py::x'], 'enceinte': True},
    {'status': 'failed', 'failed': None},
])
def test_an_unproved_wider_origin_must_not_hide_a_real_original_failure(tmp_path, monkeypatch, bad):
    engine, run = grouped_engine(tmp_path), grouped_run()
    words = [*APP, orchestrator.SAME_ROOT, 'test_a.py', 'test_b.py']
    cached = {'base': run['base_sha'], 'words': ' '.join(words), 'cadre': orchestrator._print(words),
              'fichiers': ['test_a.py', 'test_b.py'], 'texte': 'ancienne mesure', **bad}
    run['tests'] = {'results': [{'origine_tests': cached}]}
    seen = supplied_commands(monkeypatch, {'status': 'failed', 'failed': ['test_a.py::x'], 'output': 'FAILED test_a.py::x\n1 failed in 0.1s'})
    result, known, blocked = {}, set(), set()
    engine._origin_tests(run, result, tmp_path, orchestrator.pytest_head(APP), ['test_a.py'], {'test_a.py::x'}, known, blocked, Control(), None)
    assert len(seen) == 1 and known == {'test_a.py::x'} and not blocked


@pytest.mark.parametrize('bad', [
    {'status': 'failed', 'failed': None},
    {'status': 'failed', 'failed': ['test_a.py::x'], 'incomplet': {'manquants': 1}},
    {'status': 'passed', 'output': '1 skipped in 0.1s'},
    {'status': 'passed', 'output': '1 passed in 0.1s', 'droits': True},
])
def test_an_unproved_origin_does_not_clear_a_blocked_failure(tmp_path, monkeypatch, bad):
    engine, run = grouped_engine(tmp_path), grouped_run()
    supplied_commands(monkeypatch, bad)
    result, known, blocked = {}, set(), {'test_a.py::x'}
    engine._origin_tests(run, result, tmp_path, orchestrator.pytest_head(APP), ['test_a.py'], {'test_a.py::x'}, known, blocked, Control(), None)
    assert blocked == {'test_a.py::x'} and not known and 'origine_tests' not in result


def test_a_wider_blocked_measure_keeps_its_exact_blocked_identity(tmp_path, monkeypatch):
    engine, run = grouped_engine(tmp_path), grouped_run()
    words = [*APP, orchestrator.SAME_ROOT, 'test_a.py', 'test_b.py']
    run['tests'] = {'results': [{'origine_tests': {'base': run['base_sha'], 'words': ' '.join(words), 'cadre': orchestrator._print(words),
         'fichiers': ['test_a.py', 'test_b.py'], 'status': 'failed', 'failed': ['test_a.py::x'], 'droits': True, 'texte': 'bloqué'}}]}
    seen = supplied_commands(monkeypatch)
    result, known, blocked = {}, set(), set()
    engine._origin_tests(run, result, tmp_path, orchestrator.pytest_head(APP), ['test_a.py'], {'test_a.py::x'}, known, blocked, Control(), None)
    assert not seen and not known and blocked == {'test_a.py::x'}


def test_a_malformed_exact_origin_cache_is_measured_again(tmp_path, monkeypatch):
    engine, run = grouped_engine(tmp_path), grouped_run()
    words = [*APP, orchestrator.SAME_ROOT, 'test_a.py']
    run['tests'] = {'results': [{'origine_tests': {'base': run['base_sha'], 'words': ' '.join(words), 'cadre': orchestrator._print(words),
         'fichiers': ['test_a.py'], 'status': 'failed', 'failed': ['test_a.py::x'], 'verifies': 42, 'texte': 'ancienne'}}]}
    seen = supplied_commands(monkeypatch, {'status': 'failed', 'failed': ['test_a.py::x']})
    result, known, blocked = {}, set(), set()
    engine._origin_tests(run, result, tmp_path, orchestrator.pytest_head(APP), ['test_a.py'], {'test_a.py::x'}, known, blocked, Control(), None)
    assert len(seen) == 1 and known == {'test_a.py::x'} and 'preuve précédente incomplète' in result['comparaisons'][0]


def test_an_original_failure_without_names_does_not_crash_the_recheck(tmp_path, monkeypatch):
    (tmp_path / 'test_a.py').write_text('def test_x():\n    pass\n', encoding='utf-8')
    engine, run = grouped_engine(tmp_path), grouped_run()
    seen = supplied_commands(monkeypatch, {'status': 'failed', 'failed': ['test_a.py::x']})
    original = {'status': 'failed', 'failed': None}
    result = {'status': 'failed', 'failed': ['test_a.py::x']}
    engine._tell_apart(run, result, APP, original, Control(), None)
    assert len(seen) == 1 and result['deja_avant'] == ['test_a.py::x']

@pytest.mark.parametrize('bad', [
    {'output': '1 skipped in 0.1s'},
    {'output': '1 passed, 1 skipped in 0.1s'},
    {'output': '1 passed, 1 deselected in 0.1s'},
    {'output': '1 passed, 1 xfailed in 0.1s'},
    {'output': ''},
    {'code': 1},
    {'enceinte': True},
    {'droits': True},
    {'incomplet': {'manquants': 1}},
    {'argv': [*APP, '--collect-only']},
    {'status': 'failed', 'code': 1, 'output': '1 failed, 1 passed in 0.1s', 'failed': ['a.py::x'], 'nouveaux': []},
    {'status': 'failed', 'code': 1, 'output': '1 failed, 1 passed in 0.1s', 'failed': ['a.py::x'],
     'deja_avant': ['a.py::x'], 'droits': True, 'nouveaux': []},
])
def test_review_does_not_downgrade_on_incomplete_or_unproved_tests(bad):
    result = {'status': 'passed', 'code': 0, 'output': '2 passed in 0.1s', **bad}
    run = {'plan': [spec(0)], 'corrections': 0, 'head_sha': 'v2', 'tests': {'commit': 'v2', 'results': [result]}}
    assert not orchestrator.light_review(run, [{'level': orchestrator.STANDARD}])


def test_review_does_not_downgrade_on_a_proof_from_an_old_revision():
    run = {'plan': [spec(0)], 'corrections': 0, 'head_sha': 'v2',
           'tests': {'commit': 'v1', 'results': [{'status': 'passed', 'code': 0, 'output': '2 passed in 0.1s'}]}}
    assert not orchestrator.light_review(run, [{'level': orchestrator.STANDARD}])


def test_windows_crlf_stdout_names_passed_tests_without_guessing():
    result = {'status': 'passed', 'code': 0, 'output': 'PASSED test_a.py::x\r\n1 passed in 0.1s\r\n',
              'argv': [*APP, orchestrator.SAME_ROOT, 'test_a.py']}
    assert orchestrator._proofs(result, 'v') == {'test_a.py': ['reussi', 'v']}


def test_windows_crlf_stdout_mixed_original_results_prove_each_file():
    result = {'status': 'failed', 'code': 1, 'failed': ['test_a.py::old'],
              'output': 'PASSED test_a.py::fine\r\nFAILED test_a.py::old\r\n1 failed, 1 passed in 0.1s\r\n',
              'argv': [*APP, orchestrator.SAME_ROOT, 'test_a.py']}
    assert orchestrator._proofs(result, 'v') == {'test_a.py': ['echec', 'v']}



def test_required_review_unavailable_keeps_provisional_report_without_delivery(world, monkeypatch):
    from orchestrator import Suspended
    writer = Scripted('writer', build=good)
    chain, run_id = world(writer)
    before = sh(world.root, 'rev-parse', 'HEAD')
    def unavailable(*a, **k):
        raise Suspended('Contrôle indépendant indisponible.')
    monkeypatch.setattr(chain, '_review', unavailable)
    assert chain.execute(run_id) == 'suspended'
    run = world.runs.run(run_id)
    assert run['head_sha'] != run['base_sha'] and run['review'] is None
    assert run['tests']['commit'] == run['head_sha']
    assert 'contrôle final requis' in run['message']
    assert 'Rien n’est intégré' in run['message']
    path = Path(run['report'])
    report = path.read_text(encoding='utf-8')
    assert 'Rapport provisoire' in report and 'Aucun contrôle final effectué' in report
    assert 'Branche de travail privée (non livrée)' in report and 'Branche livrée' not in report
    summary = report.split('<details>', 1)[0]
    assert 'Rapport provisoire' in summary and 'Travail livré' not in summary and 'version livrée' not in summary
    assert 'Motif complet de la suspension' in report and 'contrôle final requis' in report
    assert 'calc.py' in report
    assert sh(world.root, 'rev-parse', 'HEAD') == before


def test_reformulated_plan_retains_exact_confirmed_lot(world):
    prompts = []
    def build(cwd, prompt):
        data, _ = json.JSONDecoder().raw_decode(prompt.split('\n\n--- DONNÉES ---\n', 1)[1])
        prompts.append(data)
        if 'calc.py' in data['etape']['files']:
            good(cwd, prompt)
        if 'notes.md' in data['etape']['files']:
            (cwd / 'notes.md').write_text('add additionne.\n', encoding='utf-8')
    # A model's plan contains the original as a quote, but adds its own
    # instruction: the immutable contract must still appear separately.
    planned = "Réécrire add. Source citée : " + LOT
    dev = Scripted('dev', build=build, plan=[step(0, instructions=planned),
                    step(1, files=('notes.md',), depends=(0,), instructions='Documenter add.')])
    other = Scripted('reviewer')
    chain, run_id = world(dev, other, lots=(LOT, OTHER))
    assert chain.execute(run_id) == 'delivered'
    assert 'plan' in dev.calls
    data = prompts[0]
    assert LOT in data['lots_confirmes']
    assert planned in data['etape']['instructions']
    assert data['demande'] == 'idée'


def test_automatic_python_prefers_project_dependencies_not_only_pytest(world, monkeypatch):
    (world.root / 'pyproject.toml').write_text(
        '[project]\nname = "recipe"\ndependencies = ["PySide6>=6", "fastapi>=0.1", "unix-only; sys_platform == \\\"linux\\\""]\n',
        encoding='utf-8')
    monkeypatch.setattr(orchestrator, 'pythons', lambda root: ['pytest-only.exe', 'complete.exe'])
    monkeypatch.setattr(orchestrator, '_installed_pythons', lambda period: ('elsewhere.exe',))
    monkeypatch.setattr(orchestrator, '_holds_pytest', lambda python, period: python != 'elsewhere.exe')
    checks = []
    def packages(python, distributions, period):
        checks.append((python, distributions))
        return python == 'complete.exe'
    monkeypatch.setattr(orchestrator, '_holds_distributions', packages, raising=False)
    assert orchestrator.python_for(world.root, True) == 'complete.exe'
    assert checks == [('pytest-only.exe', ('fastapi', 'pyside6')), ('complete.exe', ('fastapi', 'pyside6'))]


def test_automatic_python_keeps_baseline_gate_if_no_complete_environment(world, monkeypatch):
    (world.root / 'pyproject.toml').write_text(
        '[project]\nname = "recipe"\ndependencies = ["PySide6>=6"]\n', encoding='utf-8')
    monkeypatch.setattr(orchestrator, 'pythons', lambda root: ['unavailable.exe', 'pytest-only.exe'])
    monkeypatch.setattr(orchestrator, '_installed_pythons', lambda period: ())
    monkeypatch.setattr(orchestrator, '_holds_pytest', lambda python, period: python == 'pytest-only.exe')
    monkeypatch.setattr(orchestrator, '_holds_distributions', lambda *args: False, raising=False)
    assert orchestrator.python_for(world.root, True) == 'pytest-only.exe'
    assert orchestrator.python_for(world.root, False) == 'unavailable.exe'


def test_correction_context_groups_only_proven_identical_exceptions():
    trace=">    thing.absent\nE   AttributeError: 'tuple' object has no attribute 'absent'\nsrc/model.py:22: AttributeError\n"
    row={'status':'failed','code':1,'failed':['tests/test_a.py::test_a','tests/test_a.py::test_b'],
         'output':trace + 'diagnostic '*250 + '\n' +trace}
    result=orchestrator.brief_results([row],collapse_repeated=True)[0]
    assert len(result['output'])<len(row['output'])
    assert "AttributeError: 'tuple' object has no attribute 'absent'" in result['output']
    assert 'src/model.py:22' in result['output'] and result['failed']==row['failed']
    assert row['output'].count('AttributeError:')==2
    mixed={**row,'output':trace+trace.replace('model.py:22','model.py:23')}
    assert orchestrator.brief_results([mixed],collapse_repeated=True)[0]['output']==mixed['output']
    incomplete={**row,'output':trace}
    assert orchestrator.brief_results([incomplete],collapse_repeated=True)[0]['output']==incomplete['output']
    assert orchestrator.brief_results([row])[0]['output']==row['output']


def test_source_gui_environment_is_a_candidate_and_frozen_gui_is_not(world, monkeypatch):
    exe = world.tmp / 'python.exe'
    exe.write_bytes(b'')
    monkeypatch.setattr(orchestrator.sys, 'executable', str(exe))
    monkeypatch.setattr(orchestrator.sys, 'frozen', False, raising=False)
    assert orchestrator.pythons(world.root)[0] == str(exe)
    monkeypatch.setattr(orchestrator.sys, 'frozen', True, raising=False)
    assert str(exe) not in orchestrator.pythons(world.root)


def test_explicit_delivery_cannot_be_substituted_by_a_read_only_plan():
    from orchestrator import Orchestrator
    assert Orchestrator._explicit_realization('Corriger le fichier calc.py.')
    assert not Orchestrator._explicit_realization('Analyser le projet, sans modifier de fichier.')
    read = step(0, files=()) | {'changes_files': False}
    Orchestrator._check_result_plan([read], 1, False)
    with pytest.raises(AgentError, match='plan uniquement analytique'):
        Orchestrator._check_result_plan([read], 1, True)


def test_explicit_delivery_without_any_change_cannot_be_delivered_even_if_forced(world):
    chain, run_id = world(Scripted('dev'), Scripted('reviewer'))
    monkeypatch_idea = chain._framing
    chain._framing = lambda fid: monkeypatch_idea(fid) | {'idea': 'Corriger le fichier calc.py.'}
    run = world.runs.run(run_id)
    assert run['head_sha'] == run['base_sha']
    assert chain._deliver(run_id, {}, forced=True)[0] == 'attention'


def test_planned_test_hint_preserves_context_and_does_not_transmit_private_arguments():
    import orchestrator
    command = [r'C:\Users\private\venv\Scripts\python.exe', '-m', 'pytest', '-q', '--import-mode', 'importlib', '-p', 'no:cacheprovider', 'tests/test_calc.py']
    run = {'commands': [command, ['python','-m','pytest','-q','--import-mode=importlib','tests/test_calc.py'],
                         ['python','-c','secret-value'], ['python','-m','pytest','-k','private-name']],
           'baseline': [{'argv': command + ['--collect-only'], 'status': 'ready'}],
           'tools': {'checks': [{'argv': ['python','-m','compileall','-q','.']}]}}
    hints = orchestrator._planned_test_hint(run)
    assert hints[:2] == ['pytest -q --import-mode=importlib -p no:cacheprovider tests/test_calc.py',
                         'pytest -q --import-mode=importlib tests/test_calc.py']
    assert hints.count(hints[0]) == 1
    assert 'compileall' in hints[-1]
    text = ' '.join(hints)
    assert 'private' not in text and 'secret-value' not in text and '--collect-only' not in text
    assert orchestrator._planned_test_hint({'commands': [orchestrator.AUTO]}) == []


def test_build_transmits_planned_checks_without_changing_them(world):
    import json
    import orchestrator
    seen = []
    def build(cwd, prompt):
        data, _ = json.JSONDecoder().raw_decode(prompt.split('\n\n--- DONN\u00c9ES ---\n', 1)[1])
        seen.extend(data['verifications_prevues'])
        good(cwd, prompt)
    chain, run_id = world(Scripted('dev', build=build), Scripted('reviewer'))
    original = chain.runs.run(run_id)['commands']
    assert chain.execute(run_id) == 'delivered'
    assert seen and any('pytest' in v for v in seen)
    assert chain.runs.run(run_id)['commands'] == original


@pytest.mark.parametrize('installed, program, marker', [
    ('venv', 'Scripts/python.exe', False), ('direct', 'python.exe', False),
    ('alternate', 'bin/python.exe', False), ('custom', 'tools/python.exe', True),
])
def test_installed_packages_are_part_of_the_fingerprint_with_or_without_a_venv(tmp_path, installed, program, marker):
    """A directly installed Python keeps Lib beside python.exe: no fingerprint there means no replay, silently."""
    import orchestrator
    tool = tmp_path / installed / program
    packages = tmp_path / installed / 'Lib' / 'site-packages'
    tool.parent.mkdir(parents=True); packages.mkdir(parents=True); tool.write_bytes(b'')
    if marker:
        (tmp_path / installed / 'pyvenv.cfg').write_text('home = fixture', encoding='utf-8')
    before = orchestrator._setting([str(tool)])
    assert before[2] is not None
    os.utime(packages, ns=(1, 1_000_000_000))
    assert orchestrator._setting([str(tool)])[2] != before[2]


@pytest.mark.parametrize('name', ['bin', 'Scripts'])
def test_direct_python_in_conventional_subfolder_uses_its_own_packages(tmp_path, name):
    import orchestrator
    # The parent's packages are not the ones alongside the directly installed Python.
    tool = tmp_path / name / 'python.exe'
    shared = tmp_path / 'Lib' / 'site-packages'
    local = tool.parent / 'Lib' / 'site-packages'
    shared.mkdir(parents=True); local.mkdir(parents=True); tool.write_bytes(b'')
    os.utime(shared, ns=(1, 1_000_000_000))
    os.utime(local, ns=(2, 2_000_000_000))
    assert orchestrator._setting([str(tool)])[2] == local.stat().st_mtime_ns


def test_new_test_is_replayed_on_base_before_review_in_separate_enclosures(world, monkeypatch):
    import json
    import local_history
    monkeypatch.setattr(local_history, "HOME", world.tmp / "histories")
    criterion = "Le test reproduit un échec sur la version d'origine et réussit après correction."
    # The original existing test passes. The added test exposes an actual edge defect.
    (world.root / 'calc.py').write_text('def add(a, b):\n    return a + b if a >= 0 else 0\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'calc.py'); sh(world.root, 'commit', '-m', 'edge defect')
    before = sh(world.root, 'rev-parse', 'HEAD')
    def build(cwd, prompt):
        good(cwd, prompt)
        with (cwd / 'test_calc.py').open('a', encoding='utf-8') as out:
            out.write('\ndef test_negative():\n    assert add(-2, 3) == 1\n')
    def review(cwd):
        return {'verdict':'approved','summary':'Relu','issues':[], 'criteria':[{'criterion':criterion,'status':'met','evidence':'Rejeu exact'}]}
    developer=Scripted('dev',build=build,plan=[step(0,files=('calc.py','test_calc.py'))])
    reviewer=Scripted('reviewer',review=review)
    observed=[]
    original=reviewer._run
    def wrapped(prompt,*args,**kwargs):
        data=json.JSONDecoder().raw_decode(prompt.split('\n\n--- DONN\u00c9ES ---\n',1)[1])[0]
        if 'rejeu_tests_candidats' in data:
            observed.append(data['rejeu_tests_candidats'])
        return original(prompt,*args,**kwargs)
    reviewer._run=wrapped
    chain, run_id=world(developer,reviewer,commands=([*TEST,'test_calc.py'],),acceptance=(criterion,))
    assert chain.execute(run_id)=='delivered',world.runs.run(run_id)['message']
    run=world.runs.run(run_id);proof=run['tests'].get('red_green_overlay')
    assert proof, [e['message'] for e in world.runs.events(run_id) if 'ejeu' in e['message']]
    assert proof['base']==before and proof['head']==run['head_sha']
    assert proof['red']=={'test_calc.py::test_add':'passed','test_calc.py::test_negative':'failed'}
    assert set(proof['green'].values())=={'passed'}
    assert observed and observed[-1]['rouges']==['test_calc.py::test_negative']
    assert sh(world.root,'rev-parse','HEAD')==before
    assert 'test_negative' not in (world.root/'test_calc.py').read_text(encoding='utf-8')
    assert 'Rejeu rouge/vert' in Path(run['report']).read_text(encoding='utf-8')
    memory = local_history.folder(world.root) / 'episodes.sqlite'
    assert not memory.exists()  # delivery alone is not an integrated repair
    assert not orchestrator._prior_fixes(world.root, world.root, ['calc.py'])
    chain.integrate(run_id)
    assert memory.exists()
    recorded = local_history.EpisodeStore(memory).recall_similar_fixes('calc regression pytest')
    assert len(recorded) == 1 and recorded[0]['target_relpath'] == 'calc.py'
    assert recorded[0]['anti_pattern'] == 'Avant ' + before
    chain.integrate(run_id)
    assert len(local_history.EpisodeStore(memory).recall_similar_fixes('calc regression pytest')) == 1
    hints = orchestrator._prior_fixes(world.root, world.root, ['calc.py'])
    assert hints['rappels_a_verifier'][0]['revision'] == run['head_sha'][:12]
    with (world.root / 'calc.py').open('a', encoding='utf-8') as out:
        out.write('\n# Subsequent change invalidates this exact proof.\n')
    sh(world.root, 'add', '--', 'calc.py'); sh(world.root, 'commit', '-m', 'new source revision')
    assert not orchestrator._prior_fixes(world.root, world.root, ['calc.py'])


def test_deepen_uses_advanced_even_when_ordinary_control_is_standard(world, monkeypatch):
    dev, other = Scripted('dev', build=good), Scripted('autre')
    other.state = AgentStatus('unavailable', 'plus tard')
    chain, run_id = world(dev, other)
    assert chain.execute(run_id) == 'delivered'
    other.state = AgentStatus('ready', 'ok')
    chain.pool._cache.clear()
    monkeypatch.setattr(orchestrator, 'review_level', lambda *args: orchestrator.STANDARD)
    levels = []
    ask = chain._ask
    def track(*args, **kwargs):
        levels.append(kwargs.get('level'))
        return ask(*args, **kwargs)
    monkeypatch.setattr(chain, '_ask', track)
    assert chain.deepen(run_id)
    assert levels == [orchestrator.ADVANCED]
    assert world.runs.run(run_id)['review']['independent']


def test_deepen_checks_guard_before_any_provider_or_workspace_action(world, monkeypatch):
    chain, run_id = world(Scripted('dev', build=good), Scripted('autre'))
    assert chain.execute(run_id) == 'delivered'
    before = world.runs.run(run_id)
    seen = []
    def revoked(run):
        seen.append(run['head_sha'])
        raise ValueError('Accord retiré')
    def forbidden(*args, **kwargs):
        pytest.fail('Aucune action avant le garde')
    monkeypatch.setattr(chain, 'independent', forbidden)
    monkeypatch.setattr(chain, '_git', forbidden)
    with pytest.raises(ValueError, match='Accord retiré'):
        chain.deepen(run_id, guard=revoked)
    assert seen == [before['head_sha']]
    assert world.runs.run(run_id) == before
