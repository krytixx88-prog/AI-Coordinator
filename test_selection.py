"""Levels, explained choices, hand-over, escalation and waiting. Every agent here is simulated."""
import time

import pytest

import orchestrator
from agents import ADVANCED, ECONOMY, STANDARD, AgentError, AgentPool, AgentStatus, ClaudeAgent, CodexAgent, Model
from test_agents import agent_workspace  # noqa: F401
from test_orchestrator import FIX, Scripted, good, step, world  # noqa: F401
from test_reliability import raising, service


class Family(Scripted):
    """One account with three models; ``by_model`` gives what each one writes."""
    models = (Model('leger', ECONOMY, '', '', '', ''), Model('moyen', STANDARD, '', '', '', ''),
              Model('fort', ADVANCED, '', '', '', ''))
    model = 'fort'

    def __init__(self, id='famille', by_model=None, **more):
        super().__init__(id, **more)
        self.by_model, self.used = by_model or {}, []

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        self.used.append((mode, self.model, prompt))
        if mode == 'write' and self.model in self.by_model:
            self.build = self.by_model[self.model]
        return super()._run(prompt, cwd, mode, schema, timeout, cancel)

    def writers(self):
        return [model for mode, model, _ in self.used if mode == 'write']


def pool(tmp_path, *agents):
    return AgentPool(tmp_path / 'agents.json', list(agents))


def test_the_lightest_sufficient_model_is_chosen_and_explained(tmp_path):
    team = pool(tmp_path, Family())
    assert [team.select(level=n).agent.model for n in (1, 2, 3)] == ['leger', 'moyen', 'fort']
    assert 'niveau économique suffisant' in team.select(level=ECONOMY).reason
    assert 'seul agent adapté' in team.select(level=ADVANCED).reason
    assert team.select(level=STANDARD, exclude=('famille/moyen',)).agent.model == 'fort'   # up, never down
    assert team.select(level=ADVANCED, exclude=('famille/fort',)) is None
    assert team.select(level=ECONOMY, exclude=('famille',)) is None


def test_power_is_not_relevance_and_rules_come_in_order(tmp_path):
    strong, light = Scripted('fort'), Scripted('leger', advanced=False)
    team = pool(tmp_path, strong, light)
    assert team.select(level=ECONOMY).agent is light and team.select(level=ADVANCED).agent is strong
    assert team.select(level=ECONOMY, prefer='fort').agent is strong          # already at work on it
    twin = Scripted('autre')
    team = pool(tmp_path, strong, twin)
    strong.state = AgentStatus('ready', 'ok', used=0.85)
    assert team.select().agent is twin                                        # its plan is nearly spent
    team.set_coordinator('fort')
    assert team.select().agent is strong and 'votre coordinateur' in team.select().reason
    twin.state = AgentStatus('quota', 'épuisé')
    team.status('autre', refresh=True)
    assert 'autre indisponible' in team.select().reason


def test_a_model_that_keeps_failing_is_replaced_by_the_next_one_until_forgotten(tmp_path):
    team = pool(tmp_path, Family())
    for _ in range(2):
        team.record('famille/leger', write=True, duration_s=3.0)
        assert team.select(level=ECONOMY, write=True).agent.model == 'leger'
        team.refute('famille/leger', 'contrôle')
    found = team.select(level=ECONOMY, write=True)
    assert found.agent.model == 'moyen' and 'avant lui a échoué' in found.reason
    assert team.select(level=ECONOMY).agent.model == 'leger'                  # reading is another matter
    assert team.observed('famille')['leger'][:2] == (0, 2)
    team.forget()
    assert team.select(level=ECONOMY, write=True).agent.model == 'leger'


@pytest.mark.parametrize('spec,tested,level', [
    ({}, True, ECONOMY), ({}, False, STANDARD), ({'difficulty': 'standard'}, True, STANDARD),
    ({'difficulty': 'complex'}, True, ADVANCED), ({'instructions': 'Corriger la migration'}, True, ADVANCED),
    ({'title': 'Mot de passe oublié'}, True, ADVANCED), ({'changes_files': False}, False, ECONOMY)])
def test_the_needed_level_comes_from_facts(spec, tested, level):
    assert orchestrator.needed(step(0, difficulty='simple') | spec, tested=tested) == level


def test_a_simple_mission_uses_lighter_models_and_a_stronger_checker(world):
    team = Family(by_model={'moyen': good})
    chain, run_id = world(team, lots=(FIX,))
    assert chain.execute(run_id) == 'delivered'
    assert team.writers() == ['moyen'] and team.used[-1][1] == 'fort'
    run, steps = world.runs.run(run_id), world.runs.steps(run_id)
    assert not run['review']['independent'] and run['review']['other_model']  # said, never oversold
    assert any(s['title'] == 'Contrôle par un autre modèle, même fournisseur' for s in steps)
    written = next(s for s in steps if s['lot'] == 0)
    assert (written['model'], written['level']) == ('moyen', STANDARD) and 'niveau courant suffisant' in written['reason']
    assert [(c['model'], c['outcome']) for c in world.runs.calls(run_id)] == [('moyen', 'ok'), ('fort', 'ok')]
    assert 'Raison du choix' in open(run['report'], encoding='utf-8').read()


def test_unusable_work_goes_to_a_stronger_model_of_the_same_agent(world):
    team = Family(by_model={'moyen': lambda cwd, prompt: 'rien', 'fort': good})   # nothing written: unusable
    chain, run_id = world(team, lots=(FIX,))
    assert chain.execute(run_id) == 'delivered'
    assert team.writers() == ['moyen', 'fort']
    assert 'Aucune modification produite' in [p for m, _, p in team.used if m == 'write'][1]   # and it knows why


def test_a_result_refused_by_the_checks_goes_a_level_up(world):
    def wrong(cwd, prompt):
        (cwd / 'calc.py').write_text('def add(a, b):\n    return a * b * 7\n', encoding='utf-8')
    team = Family(by_model={'moyen': wrong, 'fort': good})
    chain, run_id = world(team, lots=(FIX,))
    assert chain.execute(run_id) == 'delivered'
    assert team.writers() == ['moyen', 'fort'] and world.runs.run(run_id)['corrections'] == 1
    assert chain.pool.observed('famille')['moyen'][:2] == (0, 1)              # accepted, then refuted
    said = [e['message'] for e in world.runs.events(run_id) if 'confié' in e['message']]
    assert sum(m.startswith('Contrôle du résultat :') for m in said) == 2      # not titled after the first reviewer


def half_then(error):
    def build(cwd, prompt):
        (cwd / 'calc.py').write_text('def add(a, b):\n    return MOITIE\n', encoding='utf-8')
        (cwd / '.env').write_text('SECRET=2', encoding='utf-8')
        raise error
    return build


def test_unfinished_work_is_handed_over_without_protected_files(world):
    seen = []
    first = Scripted('a', build=half_then(AgentError('quota', 'Forfait épuisé')))
    second = Scripted('b', build=lambda cwd, prompt: (seen.append(((cwd / 'calc.py').read_text(), prompt)), good(cwd, prompt))[1])
    chain, run_id = world(first, second)
    assert chain.execute(run_id) == 'delivered'
    before, prompt = seen[0]
    assert 'MOITIE' not in before                                              # the folder itself is clean
    assert 'MOITIE' in prompt and 'Forfait épuisé' in prompt and 'SECRET' not in prompt
    assert next(s for s in world.runs.steps(run_id) if s['lot'] == 0)['partial'] is None


def test_unfinished_work_survives_a_restart(world):
    dev = Scripted('a', build=half_then(AgentError('quota', 'épuisé', reset_at=time.time() + 1000)))
    chain, run_id = world(dev)
    assert chain.execute(run_id) == 'suspended'
    prompts = []
    dev.build = lambda cwd, prompt: (prompts.append(prompt), good(cwd, prompt))[1]
    again = orchestrator.Orchestrator(world.store, orchestrator.RunStore(world.runs.path),
                                      AgentPool(world.tmp / 'agents.json', [dev]), chain.work)
    assert again.execute(run_id) == 'delivered'
    assert 'MOITIE' in prompts[0] and dev.calls.count('plan') == 1            # nothing already done is redone


def test_work_on_disk_is_salvaged_when_the_process_disappeared(world):
    dev = Scripted('a', build=raising(AgentError('quota', 'épuisé', reset_at=time.time() + 1000)))
    chain, run_id = world(dev)
    assert chain.execute(run_id) == 'suspended'
    (chain._repo(run_id) / 'calc.py').write_text('MOITIE = 1\n', encoding='utf-8')
    prompts = []
    dev.build = lambda cwd, prompt: (prompts.append(prompt), good(cwd, prompt))[1]
    chain.pool._cache.clear()
    assert chain.execute(run_id) == 'delivered' and 'MOITIE' in prompts[0]


def test_a_mission_without_any_agent_waits_and_starts_again_by_itself(world):
    dev = Scripted('a', build=good)
    dev.state = AgentStatus('signed_out', 'Connexion requise')
    chain, run_id = world(dev)
    assert chain.execute(run_id) == 'suspended'
    run = world.runs.run(run_id)
    assert 'Connexion requise' in run['message'] and run['resume_at'] is None and run['waiting'] and dev.calls == []
    desk = service(world, chain)
    assert desk.resume_due() == []
    dev.state = AgentStatus('ready', 'ok')
    chain.pool._cache.clear()
    assert desk.resume_due() == [run_id]
    desk._active[run_id][0].join(60)
    assert world.runs.run(run_id)['state'] == 'delivered'


def test_another_agent_back_first_resumes_before_the_plan(world):
    first = Scripted('a', build=raising(AgentError('quota', 'épuisé', reset_at=time.time() + 90000)))
    second = Scripted('b', build=good)
    second.state = AgentStatus('unavailable', 'arrêté')
    chain, run_id = world(first, second)
    assert chain.execute(run_id) == 'suspended' and world.runs.run(run_id)['resume_at'] > time.time() + 80000
    desk = service(world, chain)
    second.state = AgentStatus('ready', 'ok')
    chain.pool._cache.pop('b')
    assert desk.resume_due() == [run_id]
    desk._active[run_id][0].join(60)
    assert world.runs.run(run_id)['state'] == 'delivered' and first.calls.count('write') == 1


def test_waiting_never_loops(world):
    dev = Scripted('a', build=lambda cwd, prompt: 'rien')
    chain, run_id = world(dev)
    assert chain.execute(run_id) == 'suspended'
    run = world.runs.run(run_id)
    assert run['resume_at'] and dev.calls.count('write') == 1                # its work is refused: asked once more
    world.runs.update_run(run_id, resumes=1, resumed_at=time.time())
    assert chain.execute(run_id) == 'suspended'
    run = world.runs.run(run_id)
    assert run['waiting'] is run['resume_at'] is None and dev.calls.count('write') == 2   # then waiting is useless
    desk = service(world, chain)
    for wrong in ({'resumes': orchestrator.MAX_RESUMES}, {'resumes': 0, 'resumed_at': time.time()},
                  {'resumed_at': None, 'auto_resume': 0}):
        world.runs.update_run(run_id, waiting={'level': 3, 'write': True}, **wrong)
        assert desk.resume_due() == []


def test_real_agents_send_the_chosen_model(monkeypatch, agent_workspace):
    from test_agents import TOOL, asked
    claude, sent = ClaudeAgent(TOOL), []
    monkeypatch.setattr('agents.run_process', lambda argv, **k: (sent.append(asked(argv, k)), (1, '', 'x'))[1])
    for level, model in ((ECONOMY, 'haiku'), (STANDARD, 'sonnet'), (ADVANCED, 'opus')):
        with pytest.raises(AgentError):
            claude.fitted(level).run('x', cwd=agent_workspace)
        assert sent[-1][sent[-1].index('--model') + 1] == model
    codex = CodexAgent('codex.exe')
    monkeypatch.setattr(CodexAgent, '_check_shield', lambda self: None)
    monkeypatch.setattr(CodexAgent, 'status', lambda self: AgentStatus('ready', 'ok', paid_credits=False))
    with pytest.raises(AgentError):
        codex.fitted(STANDARD).run('x', cwd=agent_workspace)
    assert sent[-1][sent[-1].index('-m') + 1] == 'gpt-6.2-sol'
    with pytest.raises(AgentError):
        codex.fitted(ADVANCED).run('x', cwd=agent_workspace)
    assert '-m' not in sent[-1]


def test_a_model_no_longer_offered_does_not_close_the_account(world):
    team = Family(by_model={'moyen': raising(AgentError('unavailable', 'model not found')), 'fort': good})
    chain, run_id = world(team, lots=(FIX,))
    assert chain.execute(run_id) == 'delivered' and team.writers() == ['moyen', 'fort']


def test_an_older_mission_database_is_kept(tmp_path):
    import sqlite3
    runs = orchestrator.RunStore(tmp_path / 'm.db')
    db = sqlite3.connect(runs.path)
    db.executescript("DROP TABLE calls; ALTER TABLE runs DROP COLUMN waiting; ALTER TABLE steps DROP COLUMN model;"
                     "ALTER TABLE steps DROP COLUMN level; ALTER TABLE steps DROP COLUMN reason;"
                     "ALTER TABLE steps DROP COLUMN partial; ALTER TABLE steps DROP COLUMN activity;"
                     "ALTER TABLE steps DROP COLUMN seen_at; PRAGMA user_version=2;"
                     "INSERT INTO authors VALUES('f','claude',3.0);")
    db.close()
    again = orchestrator.RunStore(runs.path)
    assert again.author('f')['agent'] == 'claude' and again.calls('x') == []
    assert orchestrator.RunStore(runs.path).runs() == []


@pytest.mark.parametrize('before,after', [(b'\r\n', b'\n'), (b'\n', b'\r\n')])
def test_the_line_endings_of_a_file_are_kept(world, before, after):
    chain, run_id = world(Scripted('a'))
    folder = world.tmp / 'fins'
    folder.mkdir()
    chain._git(folder, 'init', '--quiet')
    chain._git(folder, 'config', 'core.autocrlf', 'false')
    (folder / 'a.txt').write_bytes(b'un' + before + b'deux' + before)
    chain._git(folder, 'add', '--', 'a.txt')
    chain._git(folder, 'commit', '--quiet', '-m', 'base')
    (folder / 'a.txt').write_bytes(b'un' + after + b'trois' + after)
    chain._commit(folder, ['a.txt'], 'modif')
    assert (folder / 'a.txt').read_bytes() == b'un' + before + b'trois' + before
    (folder / 'a.txt').write_bytes(b'un' + after + b'trois' + after)
    chain._commit(folder, ['a.txt'], 'fins de ligne voulues')
    assert (folder / 'a.txt').read_bytes() == b'un' + after + b'trois' + after


def test_speed_is_compared_on_the_same_kind_of_work(tmp_path):
    """Reading takes seconds and writing minutes: mixed, the one that mostly reads always looked faster."""
    slow, quick = Scripted('lent'), Scripted('vif')
    team = pool(tmp_path, slow, quick)
    for _ in range(3):
        team.record('lent', write=True, duration_s=300.0)
        team.record('vif', write=True, duration_s=100.0)
        team.record('vif', write=False, duration_s=200.0)
        team.record('lent', write=False, duration_s=5.0)
    for _ in range(4):
        team.record('lent', write=False, duration_s=5.0)
    assert team.select(write=True).agent is quick
    assert team.select(write=False).agent is slow


def test_success_only_weighs_once_there_is_enough_of_it(tmp_path):
    first, second = Scripted('premier'), Scripted('second')
    team = pool(tmp_path, first, second)

    def past(name, failures, count):
        for n in range(count):          # the last one succeeds: repeated failures in a row are another rule
            team.record(name, write=True, duration_s=10.0)
            if n % 2 == 0 and n // 2 < failures:
                team.refute(name, 'contrôle')
    past('premier', 4, 9)
    past('second', 0, 9)
    assert team.select(write=True).agent is first                      # nine results: too few to conclude
    team.forget()
    past('premier', 2, 10)
    past('second', 0, 10)
    assert team.select(write=True).agent is first                      # 8 against 10: may be chance
    team.forget()
    past('premier', 5, 10)
    past('second', 0, 10)
    found = team.select(write=True)
    assert found.agent is second and 'réussit plus souvent ici : 10 sur 10' in found.reason
    assert team.select(write=False).agent is first                     # says nothing about reading
    team.set_coordinator('premier')
    assert team.select(write=True).agent is first                      # the user's choice comes first
    team.set_coordinator(None)
    team.forget()
    assert team.select(write=True).agent is first
