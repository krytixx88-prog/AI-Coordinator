"""The delivery report against recorded facts, and what the final control does with it."""
import sqlite3
import time
from pathlib import Path

import pytest

import fiabilite
from agents import AgentError, AgentStatus
from orchestrator import Orchestrator, RunStore, clip, clip_title, tally
from test_orchestrator import REAL, Scripted, good, sh, verdict  # noqa: F401 (fixture)

HEAD, BASE = 'b' * 40, 'a' * 40


def facts(**changes):
    run = {'head_sha': HEAD, 'base_sha': BASE, 'baseline': [],
           'tests': {'commit': HEAD, 'results': [{'command': 'pytest', 'status': 'passed'}]},
           'review': {'commit': HEAD, 'independent': True, 'agent': 'Codex', 'summary': 'Relu',
                      'criteria': [{'criterion': 'add', 'status': 'met', 'evidence': 'calc.py:2'}]}} | changes
    steps = [{'id': 1, 'kind': 'development', 'state': 'completed', 'agent': 'claude', 'title': 'Lot A',
              'detail': {'text': 'Fait.', 'files': ['calc.py']}}]
    calls = [{'step_id': 1, 'outcome': 'ok', 'tokens_out': 5, 'tokens_in': 9}]
    return run, steps, calls, ['calc.py'], ['calc.py', 'autre.py']


def levels(points):
    return {p['niveau'] for p in points}


def test_a_true_report_is_confirmed_without_a_score():
    points = fiabilite.examine(*facts())
    assert levels(points) == {fiabilite.CONFIRMED} and not fiabilite.critical(points)
    assert '%' not in fiabilite.summary(points)


def test_false_claims_and_another_version_are_critical():
    run, steps, calls, files, tracked = facts()
    steps[0]['detail']['text'] = "Aucun fichier calc.py ni src/ n'a été modifié."
    assert 'calc.py' in fiabilite.critical(fiabilite.examine(run, steps, calls, files, tracked))[0]
    run, steps, calls, files, tracked = facts()
    assert fiabilite.critical(fiabilite.examine(run, steps, calls, files, tracked, tip='c' * 40))
    run['tests']['commit'] = 'c' * 40
    assert 'autre version' in fiabilite.critical(fiabilite.examine(run, steps, calls, files, tracked))[0]


def test_omissions_are_said_but_do_not_block():
    run, steps, calls, files, tracked = facts()
    steps[0]['detail']['text'] = "J'ai lancé les tests.\n\n**Contradictions non réglées**\n1. TASKS dit 3, ROADMAP dit 5.\n2. Seconde."
    calls[0]['tokens_in'] = None
    run['review'] |= {'independent': False}
    run['baseline'] = [{'command': 'pytest', 'status': 'failed'}]
    points = fiabilite.examine(run, steps, calls, [*files, 'oubli.py'], tracked)
    said = ' '.join(p['constat'] + p['preuve'] for p in points)
    assert not fiabilite.critical(points)
    for word in ('TASKS dit 3', 'Seconde', 'oubli.py', 'indépendant', 'partielle', 'lancé des tests', 'échouaient avant'):
        assert word in said, word


def test_long_texts_say_what_was_cut_and_never_split_a_word():
    assert clip('court', 10) == 'court'
    cut = clip('mot ' * 100, 50)
    assert 'caractères non repris' in cut and cut.splitlines()[0].endswith('mot')
    assert clip_title('Auditer les autres documents actifs', 20) == 'Auditer les autres…'


def test_the_report_counts_exclusions_and_reasons():
    said, left, why = tally({'command': 'pytest --deselect a.py::t --ignore=b.py', 'output':
                             'SKIPPED [8] t/x.py:3: compilateur absent\n1692 passed, 10 skipped, 1 deselected in 287.12s'})
    assert said.startswith('1692 réussis, 10 ignorés, 1 écartés') and left == ['a.py::t', 'b.py']
    assert why == ['compilateur absent (8)']


def test_the_reviewer_reads_the_whole_summary_of_an_agent(world):
    seen = []

    class Reader(Scripted):
        def _run(self, prompt, *rest):
            seen.append(prompt)
            return super()._run(prompt, *rest)
    chain, run_id = world(Scripted('dev', build=lambda c, p: good(c, p) or 'long ' * 1500 + 'FIN-DU-COMPTE-RENDU'), Reader('relecteur'))
    assert chain.execute(run_id) == 'delivered'
    assert any('FIN-DU-COMPTE-RENDU' in p for p in seen)


def minor(fix):
    return {**verdict(), 'issues': [{'severity': 'minor', 'file': 'calc.py', 'description': 'nom', 'evidence': 'l.1', 'fix': fix, **REAL}]}


@pytest.mark.parametrize('fix, writes', [(True, 2), (False, 1)])
def test_a_proven_small_defect_is_finished_once_and_only_then(world, fix, writes):
    built = []

    def build(cwd, prompt):
        built.append(1)
        (cwd / 'calc.py').write_text(f'def add(a, b):\n    return a + b  # {len(built)}\n', encoding='utf-8')
    dev = Scripted('dev', build=build)
    chain, run_id = world(dev, Scripted('relecteur', review=lambda c: minor(fix)))
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert dev.calls.count('write') == writes
    assert run['tests']['commit'] == run['review']['commit'] == run['head_sha']


def test_a_finishing_pass_without_quota_delivers_the_checked_result(world):
    built = []

    def build(cwd, prompt):
        built.append(1)
        if len(built) > 1:
            raise AgentError('quota', 'forfait épuisé')
        good(cwd, prompt)
    chain, run_id = world(Scripted('dev', build=build), Scripted('relecteur', build=build, review=lambda c: minor(True)))
    assert chain.execute(run_id) == 'delivered'
    run = world.runs.run(run_id)
    assert run['corrections'] == 0 and run['review']['commit'] == run['head_sha'] and 'a + b' in sh(world.root, 'show', run['branch'] + ':calc.py')


def test_a_branch_changed_after_the_control_is_not_integrated(world):
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    chain.execute(run_id)
    run, before = world.runs.run(run_id), sh(world.root, 'rev-parse', 'HEAD')
    assert not fiabilite.critical(chain.reliability(run_id))
    other = sh(world.root, 'commit-tree', run['head_sha'] + '^{tree}', '-p', run['head_sha'], '-m', 'ajout')
    sh(world.root, 'update-ref', 'refs/heads/' + run['branch'], other)
    with pytest.raises(ValueError, match='bloquée'):
        chain.integrate(run_id)
    assert sh(world.root, 'rev-parse', 'HEAD') == before


def test_deepening_needs_somebody_else_and_never_loses_the_first_control(world):
    dev, other = Scripted('dev', build=good), Scripted('autre')
    other.state = AgentStatus('unavailable', 'forfait épuisé')
    chain, run_id = world(dev, other)
    assert chain.execute(run_id) == 'delivered'
    first = world.runs.run(run_id)['review']
    assert not first['independent']
    with pytest.raises(ValueError, match='Rien n’a été lancé'):
        chain.deepen(run_id)
    other.state = AgentStatus('ready', 'ok')
    chain.pool._cache.clear()

    def broken(cwd):
        raise AgentError('invalid', 'réponse illisible')
    other.review = broken
    with pytest.raises(ValueError, match='précédent reste valable'):
        chain.deepen(run_id)
    run = world.runs.run(run_id)
    assert run['state'] == 'delivered' and run['review'] == first
    other.review = None
    assert chain.deepen(run_id)
    run = world.runs.run(run_id)
    assert run['review']['independent'] and run['state'] == 'delivered'
    assert not (world.tmp / 'travail' / run_id[:8]).exists()


def test_a_defect_found_by_the_second_reading_returns_to_the_ordinary_correction(world):
    dev, other = Scripted('dev', build=good), Scripted('autre', review=lambda c: verdict('faux'))
    other.state = AgentStatus('unavailable', 'plus tard')
    chain, run_id = world(dev, other)
    chain.execute(run_id)
    other.state = AgentStatus('ready', 'ok')
    chain.pool._cache.clear()
    assert chain.deepen(run_id) is False
    assert world.runs.run(run_id)['state'] == 'attention'
    with pytest.raises(ValueError):
        chain.integrate(run_id)


def test_a_defect_found_after_the_integration_never_reopens_the_mission(world):
    dev, other = Scripted('dev', build=good), Scripted('autre', review=lambda c: verdict('faux'))
    other.state = AgentStatus('unavailable', 'plus tard')
    chain, run_id = world(dev, other)
    chain.execute(run_id)
    chain.integrate(run_id)
    after = sh(world.root, 'rev-parse', 'HEAD')
    other.state = AgentStatus('ready', 'ok')
    chain.pool._cache.clear()
    assert chain.deepen(run_id) is False
    run = world.runs.run(run_id)
    assert run['state'] == 'delivered' and run['review']['independent'] and sh(world.root, 'rev-parse', 'HEAD') == after
    assert 'déjà intégré' in chain.runs.events(run_id)[-1]['message'] and chain.integrated(run_id)


def test_the_commands_of_a_pull_request_are_exact_without_the_folders_of_this_pc():
    root = r'C:\Users\Moi\Mon projet - X'
    argv = [root + r'\.venv\Scripts\python.exe', '-m', 'pytest', '--ignore=tests/a/test_b.py', '-x', r'[\\/](a|b)[\\/]', 'deux mots']
    run = {'root': root, 'commands': [argv], 'tools': None}
    assert Orchestrator.shown_command(run, {'command': ' '.join(argv)}) == (
        r'.venv\Scripts\python.exe -m pytest --ignore=tests/a/test_b.py -x [\\/](a|b)[\\/] "deux mots"')


def test_a_file_the_program_writes_itself_is_not_an_inconsistency(world):
    from ai_coordinator_gui.services.coordination import CoordinationService
    (world.root / 'etat.py').write_text('ETAT = "occupe.json"\n', encoding='utf-8')
    (world.root / 'NOTES.md').write_text('"perdu.json"\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'etat.py', 'NOTES.md')
    sh(world.root, 'commit', '-m', 'x')
    desk = CoordinationService(world.store, world.tmp / 'donnees', [Scripted('dev')])
    assert desk._nomme_par_le_code(str(world.root), 'occupe.json', True)
    assert not desk._nomme_par_le_code(str(world.root), 'perdu.json', True)      # a document only


def test_a_second_reading_cut_short_leaves_the_mission_delivered(world):
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    chain.execute(run_id)
    review = next(s for s in world.runs.steps(run_id) if s['kind'] == 'review')
    world.runs.update_step(review['id'], state='running')
    world.runs.recover()
    assert world.runs.run(run_id)['state'] == 'delivered'
    assert all(s['state'] != 'running' for s in world.runs.steps(run_id))


def test_an_older_missions_file_keeps_its_calls_and_learns_the_tokens_read(tmp_path):
    path = tmp_path / 'm.db'
    RunStore(path)
    with sqlite3.connect(path) as db:
        db.execute('ALTER TABLE calls DROP COLUMN tokens_in')
        db.execute('PRAGMA user_version=4')
    RunStore(path)
    with sqlite3.connect(path) as db:
        assert 'tokens_in' in [r[1] for r in db.execute('PRAGMA table_info(calls)')]
        assert db.execute('PRAGMA user_version').fetchone()[0] == 5


def move_on(world, text, name='recent.py'):
    (world.root / name).write_text(text, encoding='utf-8')
    sh(world.root, 'add', '--', name)
    sh(world.root, 'commit', '-m', 'travail recent')
    return sh(world.root, 'rev-parse', 'HEAD')


def test_a_project_that_moved_on_receives_the_result_only_once_joined_and_tested_again(world):
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    chain.execute(run_id)
    delivered, asked = world.runs.run(run_id), len(world.runs.calls(run_id))
    assert not chain.evolved(run_id)
    recent = move_on(world, 'x = 1\n')
    assert chain.evolved(run_id)
    with pytest.raises(ValueError, match='réuni'):
        chain.integrate(run_id)
    assert sh(world.root, 'rev-parse', 'HEAD') == recent
    chain.reconcile(run_id)
    run = world.runs.run(run_id)
    assert sh(world.root, 'rev-parse', 'HEAD') == recent                  # the project itself waits for the integration
    assert run['base_sha'] == recent and run['tests']['commit'] == run['review']['commit'] == run['head_sha'] != delivered['head_sha']
    assert run['review']['avant_reunion'] == delivered['head_sha'] and len(world.runs.calls(run_id)) == asked      # no AI
    points = chain.reliability(run_id)
    assert not fiabilite.critical(points) and any('avant sa réunion' in p['constat'] for p in points)
    assert 'recent.py' not in Path(run['report']).read_text(encoding='utf-8')     # the user's own work is not claimed by the mission
    chain.integrate(run_id)
    assert (world.root / 'recent.py').is_file() and 'a + b' in (world.root / 'calc.py').read_text(encoding='utf-8')
    assert not (world.tmp / 'travail' / run_id[:8]).exists()


def test_joining_refuses_a_conflict_or_a_broken_test_and_changes_nothing(world):
    chain, run_id = world(Scripted('dev', build=good), Scripted('relecteur'))
    chain.execute(run_id)
    before = world.runs.run(run_id)
    recent = move_on(world, 'def add(a, b):\n    return b - a\n', 'calc.py')
    with pytest.raises(ValueError, match='mêmes lignes dans calc.py'):
        chain.reconcile(run_id)
    sh(world.root, 'reset', '--hard', before['base_sha'])
    broken = move_on(world, 'raise SystemExit(1)\n', 'sitecustomize_essai.py')
    chain._verify = lambda run, control, watch: [{'command': 'pytest', 'status': 'failed', 'duration_s': 1, 'output': '', 'nouveaux': ['t::x']}]
    with pytest.raises(ValueError, match='ne passent plus les tests'):
        chain.reconcile(run_id)
    after = world.runs.run(run_id)
    assert (after['head_sha'], after['review'], after['tests']) == (before['head_sha'], before['review'], before['tests'])
    assert sh(world.root, 'rev-parse', 'HEAD') == broken != recent and sh(world.root, 'rev-parse', before['branch']) == before['head_sha']


def test_a_control_agreed_beforehand_starts_when_the_plan_comes_back(world):
    from ai_coordinator_gui.services.coordination import CoordinationService
    dev, other = Scripted('dev', build=good), Scripted('autre')
    back = time.time() + 3600
    other.state = AgentStatus('quota', 'forfait épuisé', reset_at=back)
    chain, run_id = world(dev, other)
    chain.execute(run_id)
    desk = CoordinationService(world.store, world.tmp / 'donnees', [dev, other])
    desk.engine, desk.runs, desk.pool = chain, world.runs, chain.pool
    assert desk.control_offer(run_id) == (other.label, back) and desk.control_due(back + 99) is None      # never without the user's agreement
    desk.plan_control(run_id, back + 60)
    assert desk.control_due(back) is None                                  # not before the plan is back
    assert desk.control_due(back + 61) is None and desk.planned_control(run_id)      # still refused: it keeps waiting
    # While waiting, somebody competent freed earlier is used, looked for once per quarter of an hour.
    assert 'programmé' in desk.etat_controle(run_id) and other.label in desk.etat_controle(run_id)
    other.state = AgentStatus('ready', 'ok')
    chain.pool._cache.clear()
    desk.plan_control(run_id, back + 9000)
    desk._revus[run_id] = back
    assert desk.control_due(back + 10) is None and desk.control_due(back + desk.REVOIR_S).run_id == run_id
    desk.plan_control(run_id, back + 60)
    ticket = desk.control_due(back + 61)
    assert ticket.run_id == run_id
    assert desk.run_control(run_id, scheduled=ticket) and desk.planned_control(run_id) is None
    assert world.runs.run(run_id)['review']['independent'] and desk.control_due(back + 9999) is None


def test_a_control_cut_again_by_a_quota_waits_three_times_at_most(world):
    from ai_coordinator_gui.services.coordination import CoordinationService
    dev, other = Scripted('dev', build=good), Scripted('autre')
    other.state = AgentStatus('unavailable', 'plus tard')
    chain, run_id = world(dev, other)
    chain.execute(run_id)
    first, desk = world.runs.run(run_id)['review'], CoordinationService(world.store, world.tmp / 'donnees', [dev, other])
    desk.engine, desk.runs, desk.pool = chain, world.runs, chain.pool

    def cut(cwd):
        other.state = AgentStatus('quota', 'épuisé', reset_at=time.time() + 60)
        raise AgentError('quota', 'épuisé', reset_at=time.time() + 60)
    other.review = cut
    seen = []
    for _ in range(3):
        other.state = AgentStatus('ready', 'ok')
        chain.pool._cache.clear()
        with pytest.raises(ValueError, match='précédent reste valable'):
            desk.run_control(run_id)
        seen.append(bool(desk.planned_control(run_id)))
    assert seen == [True, True, False] and world.runs.run(run_id)['review'] == first


def test_a_planned_control_refused_without_an_hour_is_not_forgotten(world):
    from ai_coordinator_gui.services.coordination import CoordinationService
    dev, other = Scripted('dev', build=good), Scripted('autre')
    other.state = AgentStatus('unavailable', 'plus tard')
    chain, run_id = world(dev, other)
    chain.execute(run_id)
    desk = CoordinationService(world.store, world.tmp / 'donnees', [dev, other])
    desk.engine, desk.runs, desk.pool = chain, world.runs, chain.pool

    def refuse(cwd):
        raise AgentError('quota', 'limite')          # said available, refused when asked, no hour given
    other.review, waits = refuse, []
    for _ in range(3):
        other.state = AgentStatus('ready', 'ok')
        chain.pool._cache.clear()
        with pytest.raises(ValueError, match='précédent reste valable'):
            desk.run_control(run_id)
        at = desk.planned_control(run_id)
        waits.append(at and round((at - time.time()) / 3600))
    assert waits == [2, 4, None]                     # beyond a five-hour window, then said, never in silence
    assert any("n'est plus programmé" in e['message'] for e in world.runs.events(run_id))
