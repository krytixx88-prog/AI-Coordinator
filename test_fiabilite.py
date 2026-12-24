"""The delivery report against recorded facts, and what the final control does with it."""
import sqlite3

import pytest

import fiabilite
from agents import AgentError, AgentStatus
from orchestrator import RunStore, clip, clip_title, tally
from test_orchestrator import Scripted, good, sh, verdict, world  # noqa: F401 (fixture)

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
    return {**verdict(), 'issues': [{'severity': 'minor', 'file': 'calc.py', 'description': 'nom', 'evidence': 'l.1', 'fix': fix}]}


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
