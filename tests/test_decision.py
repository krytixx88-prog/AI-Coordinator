"""What stops a mission, what the user may accept, and what another round costs. Scripted agents only.

The controls replayed here are those of the real mission of 26 December 2026 on a conveyor calculator, which went
round in circles: six controls, four corrections, and an integration refused after the user had accepted the reserves.
"""
import json
from pathlib import Path

import pytest

import fiabilite
import orchestrator
from orchestrator import MAX_CORRECTIONS
from test_orchestrator import Scripted, bad, sh  # noqa: F401


def mission(world, *agents):
    """Without a test command: these trials are about decisions, and starting an enclosure each time takes minutes."""
    return world(*agents, commands=())


def issue(text, *, usage=True, nature='resultat_faux', severity='blocking', **more):
    return {'severity': severity, 'fix': True, 'nature': nature, 'usage': usage, 'reproduction': 'entrée 1, obtenu 2, attendu 3',
            'consequence': 'Le résultat affiché est faux.', 'file': 'calc.py', 'description': text, 'evidence': 'add()', **more}


def said(*issues, unmet=()):
    return {'verdict': 'changes', 'summary': 'Relu', 'issues': list(issues), 'criteria': [
        {'criterion': 'add fonctionne', 'status': 'met', 'evidence': 'test'},
        *({'criterion': c, 'status': 'unmet', 'evidence': 'add()'} for c in unmet)]}


class Writer(Scripted):
    """Changes something each time, and keeps what it was asked."""

    def __init__(self, id='dev', build=None):
        super().__init__(id, build=self._work)
        self.asked, self._made = [], build or self._valid

    def _valid(self, cwd, prompt):
        (cwd / 'calc.py').write_text(f'def add(a, b):\n    return a + b      # {len(self.asked)}\n', encoding='utf-8')

    def _work(self, cwd, prompt):
        self.asked.append(prompt)
        return self._made(cwd, prompt)


class Judge(Scripted):
    """Gives the prepared controls in order, then approves; keeps what it was sent."""

    def __init__(self, *controls, id='juge'):
        super().__init__(id)
        self.controls, self.asked = list(controls), []

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        if 'issues' in (schema or {}).get('properties', {}):
            self.asked.append(prompt)
            self.review = lambda _cwd: self.controls.pop(0) if self.controls else {'verdict': 'approved', 'summary': 'Relu', 'issues': [], 'criteria': []}
        return super()._run(prompt, cwd, mode, schema, timeout, cancel)


def sent(prompt):
    return json.loads(prompt.split('--- DONNÉES ---\n')[1])


# The six real controls, shortened. ``usage``: whether the point can happen with ordinary flows, judged afterwards by hand.
CONVOYEUR = [
    said(issue('Le dossier temporaire des essais n’existe pas.', nature='regression'), unmet=['La suite est verte.']),
    said(issue('Le texte annonce tout satisfait alors qu’il manque 0,00001.', usage=False),
         issue('Un retour à la ligne dans un nom coupe la sortie.', usage=False, severity='minor')),
    said(issue('La tolérance par liaison élimine des débits de 0,0000000008.', usage=False)),
    said(issue('Le cumul des arrondis déclare un réseau insuffisant.', usage=False)),
    said(issue('La tolérance relative peut choisir une liaison un peu moins bonne.', usage=False)),
    said(issue('Un gain de 40,00015 est affiché 40,0001.', usage=False), issue('Les chiffres au-delà du dix-septième sont perdus.', usage=False)),
]


def test_the_real_mission_no_longer_goes_round_in_circles(world):
    """Only the first control had an effect on the user's need; the next one now delivers, the rest is never paid for."""
    judge, dev = Judge(*CONVOYEUR), Writer()
    chain, run_id = mission(world, dev, judge)
    assert chain.execute(run_id) == 'delivered'
    assert len(judge.asked) == 2 and len(dev.asked) == 2      # the work, then one correction
    run = world.runs.run(run_id)
    assert run['review']['independent'] and run['review']['verdict'] == 'approved'
    assert 'sans effet démontré' in run['review']['issues'][0]['description']      # kept in sight, not hidden
    chain.integrate(run_id)
    assert sh(world.root, 'rev-parse', 'HEAD') == run['head_sha']


def test_a_blocking_point_needs_a_case_a_consequence_and_an_ordinary_use(world):
    weak = [issue('a', usage=False), issue('b', reproduction=' '), issue('c', consequence='')]
    chain, run_id = mission(world, Writer(), Judge(said(*weak)))
    assert chain.execute(run_id) == 'delivered'
    assert {i['severity'] for i in world.runs.run(run_id)['review']['issues']} == {'minor'}


@pytest.mark.parametrize('nature', ['securite', 'perte'])
def test_a_danger_blocks_even_badly_justified_and_no_agreement_lifts_it(world, nature):
    danger = said(issue('Un fichier hors du projet est effacé.', nature=nature, usage=False, reproduction='', consequence=''))
    chain, run_id = mission(world, Writer(), Judge(*[danger] * 5))
    assert chain.execute(run_id) == 'attention'
    accept, locked = chain.reserves(world.runs.run(run_id))
    assert not accept and len(locked) == 1
    chain.deliver_anyway(run_id, accept)
    assert 'restera bloquée' in world.runs.run(run_id)['message'] and 'Cliquez' not in world.runs.run(run_id)['message']
    for action in (chain.integrate, chain.reconcile):
        with pytest.raises(ValueError, match='Intégration bloquée'):
            action(run_id)


def test_accepted_reserves_let_this_version_in_and_stay_written(world):
    before = sh(world.root, 'rev-parse', 'HEAD')
    chain, run_id = mission(world, Writer(), Judge(*[said(issue(f'Point réel {n}.')) for n in range(6)]))
    assert chain.execute(run_id) == 'attention'
    accept, locked = chain.reserves(world.runs.run(run_id))
    assert len(accept) == 1 and not locked
    with pytest.raises(ValueError, match='ont changé'):
        chain.deliver_anyway(run_id, ['autre chose'])
    chain.deliver_anyway(run_id, accept)
    points = chain.reliability(run_id)
    assert not fiabilite.critical(points) and any('acceptée par vous' in p['constat'] and p['niveau'] == fiabilite.CHECK for p in points)
    run = world.runs.run(run_id)
    assert 'acceptée par vous' in Path(run['report']).read_text(encoding='utf-8')
    assert sh(world.root, 'rev-parse', 'HEAD') == before
    chain.integrate(run_id)
    assert sh(world.root, 'rev-parse', 'HEAD') == run['head_sha']


def delivered_with_reserves(world):
    chain, run_id = mission(world, Writer(), Judge(*[said(issue(f'Point réel {n}.')) for n in range(6)]))
    chain.execute(run_id)
    chain.deliver_anyway(run_id, chain.reserves(world.runs.run(run_id))[0])
    return chain, run_id


def test_a_mission_delivered_before_agreements_were_kept_asks_for_one(world):
    chain, run_id = delivered_with_reserves(world)
    world.runs.update_run(run_id, accepted=None)
    with pytest.raises(ValueError, match='Votre accord'):
        chain.integrate(run_id)
    waiting = fiabilite.to_accept(chain.reliability(run_id))
    with pytest.raises(ValueError, match='ont changé'):
        chain.accept_reserves(run_id, [])
    chain.accept_reserves(run_id, waiting)
    chain.integrate(run_id)
    assert sh(world.root, 'rev-parse', 'HEAD') == world.runs.run(run_id)['head_sha']


def test_an_agreement_covers_neither_another_version_nor_a_new_reserve(world):
    chain, run_id = delivered_with_reserves(world)
    run = world.runs.run(run_id)
    world.runs.update_run(run_id, review={**run['review'], 'issues': [*run['review']['issues'], issue('Nouveau.')]})
    with pytest.raises(ValueError, match='Votre accord.*Nouveau'):
        chain.integrate(run_id)
    world.runs.update_run(run_id, review=run['review'], accepted={**run['accepted'], 'commit': 'a' * 40})
    with pytest.raises(ValueError, match='Votre accord'):
        chain.integrate(run_id)
    world.runs.update_run(run_id, accepted=run['accepted'])
    sh(world.root, 'branch', '-f', run['branch'], run['base_sha'])      # the delivered branch was moved
    with pytest.raises(ValueError, match='Intégration bloquée'):
        chain.integrate(run_id)


def test_failing_tests_stay_locked_after_a_forced_delivery(world):
    chain, run_id = world(Writer(build=bad), Judge())
    assert chain.execute(run_id) in ('attention', 'suspended')
    world.runs.update_run(run_id, state='attention')
    accept, locked = chain.reserves(world.runs.run(run_id))
    assert not accept and 'Nouveaux échecs' in locked[0]
    chain.deliver_anyway(run_id, accept)
    with pytest.raises(ValueError, match='Intégration bloquée'):
        chain.integrate(run_id)


def test_agreement_follows_the_result_joined_to_recent_changes(world):
    chain, run_id = delivered_with_reserves(world)
    (world.root / 'autre.py').write_text('x = 1\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'autre.py')
    sh(world.root, 'commit', '-m', 'travail récent')
    chain.reconcile(run_id)
    chain.integrate(run_id)
    assert (world.root / 'autre.py').is_file() and 'a + b' in (world.root / 'calc.py').read_text(encoding='utf-8')


def test_the_next_reader_knows_the_history_and_the_users_own_words(world):
    judge, dev = Judge(said(issue('Premier point.')), said(issue('Second point.'))), Writer()
    chain, run_id = mission(world, dev, judge)
    assert chain.execute(run_id) == 'delivered'
    first, second, third = map(sent, judge.asked)
    assert first['demande'] == 'idée' and 'historique' not in first
    assert [c['constats'][0]['description'] for c in third['historique']['controles']] == ['Premier point.', 'Second point.']
    assert 'Correction 2' in third['historique']['corrections'] and '# 2' in second['depuis'] + third['depuis']
    assert 'Premier point.' in json.dumps(sent(dev.asked[2])['historique'], ensure_ascii=False)
    assert world.runs.run(run_id)['review']['independent'] and 'write' not in judge.calls


def test_a_resume_pays_one_round_and_never_reads_the_same_version_twice(world):
    judge, dev = Judge(*[said(issue(f'Point réel {n}.')) for n in 'abcdefgh']), Writer()
    chain, run_id = mission(world, dev, judge)
    assert chain.execute(run_id) == 'attention'
    assert (len(judge.asked), len(dev.asked)) == (3, 3)
    plan = chain.resume_plan(run_id)
    assert (plan['corrections'], plan['controles']) == (1, 1) and plan['jetons'] is None      # scripted agents say nothing
    assert chain.execute(run_id) == 'attention'
    assert (len(judge.asked), len(dev.asked)) == (4, 4)      # exactly what was announced
    run = world.runs.run(run_id)
    assert run['corrections'] == MAX_CORRECTIONS and len(run['controls']) == 4
    assert [d['correction'] for d in chain._step(run_id, 'correction')['detail']['defauts']] == [1, 2, 3]


def test_the_cost_of_a_resume_comes_from_this_missions_own_calls(world):
    chain, run_id = mission(world, Writer(), Judge(*[said(issue(f'Point réel {n}.')) for n in 'abcd']))
    chain.execute(run_id)
    with world.runs.transaction() as db:
        for kind, read in (('correction', 400000), ('review', 100000)):
            db.execute('UPDATE calls SET tokens_in=? WHERE step_id=?', (read, chain._step(run_id, kind)['id']))
    assert chain.resume_plan(run_id)['jetons'] == 500000


@pytest.mark.parametrize('points,expected', [
    (['Le total est faux.', 'Le total est faux.', 'Le total est faux.'], 'un même point'),
    (['Total faux.', 'Nom coupé en deux.', 'Encodage refusé ici.'], 'nouveau point')])
def test_the_lack_of_convergence_is_said(world, points, expected):
    chain, run_id = mission(world, Writer(), Judge(*[said(issue(p)) for p in points]))
    assert chain.execute(run_id) == 'attention'
    assert expected in chain.stalled(world.runs.run(run_id))
    assert any(e['message'].startswith('Arrêt des corrections') for e in world.runs.events(run_id))
    run = world.runs.run(run_id)
    found = chain.gaps(run)
    assert found['stagnation_controle'] == chain.stalled(run)
    assert found['arret'] == 'Arrêt des corrections : ' + chain.stalled(run)
    assert [r['etat'] for r in found['ecarts'] if r['etat'] == 'stagnant'] == (['stagnant'] if len(set(points)) == 1 else [])
    corrections = chain._step(run_id, 'correction')['detail']['defauts']
    assert [d['avant'] for d in corrections] == [c['commit'] for c in run['controls'][:-1]]
    assert all(d['fichiers'] == ['calc.py'] and d['resultats'] == [] for d in corrections)


def test_a_mission_that_improves_is_not_called_stuck(world):
    chain, run_id = mission(world, Writer(), Judge(said(issue('Total faux.'), issue('Nom coupé.'), issue('Encodage.')),
                                          said(issue('Virgule absente.'), issue('Unité oubliée ici.')), said(issue('Accent perdu en route.'))))
    assert chain.execute(run_id) == 'attention' and chain.stalled(world.runs.run(run_id)) == ''
    found = chain.gaps(world.runs.run(run_id))
    assert not found['contradictions'] and not found['stagnation_controle'] and not found['arret']
    # A remark the current control no longer makes is « levé »: set apart, never said corrected.
    assert all(r['etat'] in ('ouvert', 'inconnu', 'levé') for r in found['ecarts'])


def trace_project(world, text, *agents):
    from ai_coordinator_gui.services.coordination import CoordinationService
    from test_telemetrie import commit

    commit(world.root, 'EXIGENCES.md', f'- {text}\n')
    return CoordinationService(world.store, world.tmp / 'donnees', list(agents))


def approved_calculation(world, desk, text, commands=()):
    from agents import keep

    payload = {field: [] for field in world.store.FRAMING_FIELDS}
    payload.update(objective='Clarifier add', acceptance=[text], lots=['Calcul'], method=['route | ajouter | ici | Calcul'])
    framing = world.store.add_framing(world.project, 'Calcul', payload)
    statement, = desk._enonces(str(world.root))
    keep(desk._registre_path(world.project, framing),
         {statement['cle']: statement | {'etat': 'reprise', 'cible': 'M1'}})
    world.store.decide_framing(framing, 'approved', 'Moi', 'ok')
    return desk.engine.create(framing, world.root, commands)


def calculation_detail(world, desk):
    tree = desk.structure(world.project, root=str(world.root))
    development = next(n for n in tree['nodes'] if n['id'] == 'developpement')
    item = next(n for n in development['children'] if n['id'] == 'M1')
    detail, = item['exigences']
    assert tree['exigences'] == [detail]
    assert [r for r in tree['ecarts_exigences']['ecarts'] if r['genre'] == 'exigence'] == [detail['ecart']]
    return detail


def test_trace_omission_correction_and_proof_in_structure(world):
    from test_orchestrator import TEST, good

    text = 'add fonctionne'
    changes = iter([bad, good])
    refused = said()
    refused['criteria'][0]['status'] = 'unmet'
    dev = Writer(build=lambda cwd, prompt: next(changes)(cwd, prompt))
    judge = Judge(refused, said() | {'verdict': 'approved'})
    desk = trace_project(world, text, dev, judge)
    tree = desk.structure(world.project, root=str(world.root))
    omitted, = tree['exigences']
    gap = omitted['ecart']
    assert tree['manquent'] == 1 and tree['couverture'] == 'incomplete'
    assert gap['cause'] == 'rattachement manquant' and gap['prise_en_charge'] == 'reprise'
    assert gap['criteres'] and gap['mission'] is None and not desk.runs.runs(world.project)

    run_id = approved_calculation(world, desk, text, [TEST])
    assert desk.engine.execute(run_id) == 'delivered'
    assert sent(dev.asked[1])['exigences'] == [gap['id']]
    assert calculation_detail(world, desk)['conformite'] == 'inconnue'  # still on the delivery branch
    desk.engine.integrate(run_id)
    done = calculation_detail(world, desk)
    row = done['ecart']
    assert row['id'] == gap['id'] and row['etat'] == 'corrigé' and done['conformite'] == 'conforme'
    assert row['preuve']['commit'] == sh(world.root, 'rev-parse', 'HEAD')
    assert row['preuve']['provenance'][0]['mission'] == run_id and done['trace']['liens'][0]['verifications']
    saved, = [r for r in desk.ecarts_mission(run_id)['ecarts'] if r['genre'] == 'exigence']
    correction, = saved['corrections']
    assert saved['id'] == gap['id'] and correction['apres'] == row['preuve']['commit']
    before = desk.runs.calls(run_id), desk.runs.events(run_id)
    assert calculation_detail(world, desk) == done
    assert before == (desk.runs.calls(run_id), desk.runs.events(run_id))
    assert len(desk.runs.runs(world.project)) == 1


def test_trace_external_correction_and_lost_proof_in_structure(world):
    from test_telemetrie import built, checked, commit, noted, passing

    text = 'Les tests test_calc.py réussissent'
    desk = trace_project(world, text, Writer(), Judge())
    waiting = approved_calculation(world, desk, text)
    mine = commit(world.root, 'calc.py', 'def add(a, b): return a - b\n')
    built(desk.runs, waiting)
    correction = next(s for s in desk.runs.steps(waiting) if s['kind'] == 'correction')
    desk.runs.update_step(correction['id'], state='skipped')
    desk.runs.update_run(waiting, state='attention', head_sha=mine, review={
        'commit': mine, 'verdict': 'changes', 'issues': [], 'criteria': [{'criterion': text, 'status': 'unmet'}]})
    first = calculation_detail(world, desk)
    assert first['conformite'] == 'non conforme'
    fixed = commit(world.root, 'calc.py', 'def add(a, b): return a + b\n')
    assert calculation_detail(world, desk)['conformite'] == 'inconnue'
    payload = {field: [] for field in world.store.FRAMING_FIELDS}
    payload.update(objective='Vérifier le calcul', lots=['Vérification'], acceptance=['La vérification est faite'])
    framing = world.store.add_framing(world.project, 'Vérifier', payload)
    world.store.decide_framing(framing, 'approved', 'Moi', 'ok')
    other = desk.engine.create(framing, world.root)
    desk.runs.update_run(other, state='delivered', tests={'commit': fixed, 'results': [passing('test_calc.py')]})
    done = calculation_detail(world, desk)
    assert done['conformite'] == 'conforme' and done['ecart']['id'] == first['ecart']['id']
    proof = done['ecart']['preuve']
    assert proof['source'] == 'rapprochement' and proof['provenance'][0]['mission'] == other
    events = noted(desk.runs, waiting)
    assert events and calculation_detail(world, desk) == done and noted(desk.runs, waiting) == events
    desk.runs.update_run(other, tests={'commit': fixed, 'results': [checked('test_calc.py::test_add')]})
    reopened = calculation_detail(world, desk)
    assert reopened['ecart']['id'] == first['ecart']['id'] and not reopened['ecart']['preuve']
    assert reopened['conformite'] != 'conforme' and not desk.runs.calls(waiting) and not desk.runs.calls(other)


def test_authorised_corrections_follow_only_their_requirement_across_restart(world, monkeypatch):
    from agents import keep
    from ai_coordinator_gui.services.coordination import CoordinationService

    text = 'add fonctionne'
    (world.root / 'EXIGENCES.md').write_text(f'- {text}\n- Exporter les dates\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'EXIGENCES.md')
    sh(world.root, 'commit', '-m', 'Exigences')
    control = said()
    control['criteria'][0]['status'] = 'unmet'
    dev, judge = Writer(), Judge(control, control, control)
    payload = {field: [] for field in world.store.FRAMING_FIELDS}
    payload.update(objective='Clarifier add', acceptance=[text], lots=['Calcul'], method=['route | ajouter | ici | Calcul'])
    framing = world.store.add_framing(world.project, 'Calcul', payload)
    world.store.decide_framing(framing, 'approved', 'Moi', 'ok')
    desk = CoordinationService(world.store, world.tmp / 'donnees', [dev, judge])
    chain = desk.engine
    run_id = chain.create(framing, world.root)
    statements = desk._enonces(str(world.root))
    keep(desk._registre_path(world.project, framing),
         {e['cle']: e | {'etat': 'reprise', 'cible': 'M1'} for e in statements})
    assert chain.execute(run_id) == 'attention'
    run = desk.runs.run(run_id)
    assert len(dev.asked) == len(judge.asked) == MAX_CORRECTIONS + 1
    rows = {r['valeur']: r for r in chain.gaps(run)['ecarts'] if r['genre'] == 'exigence'}
    gap = rows[text]
    assert gap['etat'] == 'stagnant' and [a['correction'] for a in gap['corrections']] == [1, 2]
    assert rows['Exporter les dates']['etat'] == 'inconnu' and 'corrections' not in rows['Exporter les dates']
    assert all(sent(prompt.removesuffix(orchestrator.NEW_APPROACH))['exigences'] == [gap['id']] for prompt in dev.asked[1:])
    before = desk.runs.calls(run_id), desk.runs.events(run_id)
    restarted = CoordinationService(world.store, desk.data_dir, [dev, judge])

    def locked(*_):
        raise PermissionError('registre occupé')

    with monkeypatch.context() as patch:
        patch.setattr(restarted, '_registres', locked)
        partial = restarted.ecarts_mission(run_id)
        saved, = [r for r in partial['ecarts'] if r['id'] == gap['id']]
        assert partial['illisibles'] and saved['etat'] == 'inconnu' and saved['corrections'] == gap['corrections']
    for _ in range(2):
        assert gap in restarted.ecarts_mission(run_id)['ecarts']
    assert before == (restarted.runs.calls(run_id), restarted.runs.events(run_id))
    assert len(restarted.runs.runs(world.project)) == 1


def test_the_history_of_a_mission_led_by_an_earlier_release_is_rebuilt(world):
    chain, run_id = mission(world, Writer(), Judge(*[said(issue(p)) for p in ('Total faux.', 'Nom coupé en deux.', 'Encodage refusé ici.')]))
    chain.execute(run_id)
    world.runs.update_run(run_id, controls=None)
    run = world.runs.run(run_id)
    assert [len(c['constats']) for c in chain._controls(run)] == [1, 1, 1] and 'nouveau point' in chain.stalled(run)


def test_small_points_join_the_first_round_only(world):
    small = issue('Petit défaut.', severity='minor')
    dev = Writer()
    chain, run_id = mission(world, dev, Judge(said(issue('Premier.'), small), said(issue('Second.'), {**small, 'description': 'Autre détail.'})))
    assert chain.execute(run_id) == 'delivered'
    first, second = (sent(p)['defauts'] for p in dev.asked[1:])
    assert len(first) == 2 and second == ['calc.py : Second.']


def test_the_rules_say_what_they_enforce():
    assert all(word in orchestrator.REVIEW_RULES for word in ('demande', 'usage', 'reproduction', 'consequence', 'historique', 'depuis'))
    assert set(orchestrator.GRAVE) <= set(orchestrator.REVIEW_SCHEMA['properties']['issues']['items']['properties']['nature']['enum'])
    from framing import RULES
    assert 'did not ask' in RULES


def test_the_use_announced_before_a_mission_covers_its_corrections():
    """The real mission had been told 1.26 million tokens at most, and read 3.13: corrections and controls were left out."""
    past = {'development': [100, 200, 300, 400], 'review': [10, 20, 30], 'correction': [50, 60, 70]}
    seen = orchestrator.forecast(2, past)
    assert seen['appels'] == (2, 2 + (MAX_CORRECTIONS + 1) + MAX_CORRECTIONS)
    assert seen['jetons'] == (2 * 250 + 2 * 20 + 60, 2 * 400 + 3 * 30 + 2 * 70)
    assert orchestrator.forecast(1, {**past, 'review': [10, 20]})['jetons'] is None      # too few: unknown, never guessed
    assert orchestrator.forecast(1, {})['appels'] == (2, 6)


def test_what_past_calls_read_ignores_failures_and_silence(world):
    chain, run_id = mission(world, Writer(), Judge())
    step = next(s for s in world.runs.steps(run_id) if s['kind'] == 'development')
    for tokens, outcome in ((500, 'ok'), (None, 'ok'), (900, 'failed')):
        world.runs.add_call(run_id, step['id'], 'a', 'm', 2, 1.0, 1, 1, outcome, tokens)
    assert world.runs.reading() == {'development': [500]}


def screen(world, chain, run_id):
    from types import SimpleNamespace

    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    stub = SimpleNamespace(engine=chain, runs=world.runs, agent_label=str, jetons=Service.jetons)
    stub.cout_reprise = lambda r: Service.cout_reprise(stub, r)
    return Service.decision(stub, world.runs.run(run_id))


def test_the_stop_is_explained_simply_and_advises_one_action(world):
    chain, run_id = mission(world, Writer(), Judge(*[said(issue(f'Point réel {n}.')) for n in range(6)]))
    assert chain.execute(run_id) == 'attention'
    seen = screen(world, chain, run_id)
    assert seen['points'] == ['Le résultat affiché est faux.'] and "Rien n'a été ajouté à votre projet." in seen['situation']
    assert seen['conseil'] == 'wait' and [c[0] for c in seen['choix']] == ['resume', 'force', 'stop']
    assert seen['choix'][0][2].startswith('Au plus 1 correction') and seen['choix'][1][2] == 'Aucun appel à une IA.'
    assert seen['reserves'] == chain.reserves(world.runs.run(run_id))[0]


def test_a_danger_is_never_presented_as_something_to_accept(world):
    danger = said(issue('Un fichier hors du projet est effacé.', nature='perte'))
    chain, run_id = mission(world, Writer(), Judge(*[danger] * 5))
    chain.execute(run_id)
    seen = screen(world, chain, run_id)
    assert 'danger' in seen['situation'] and not seen['reserves'] and 'restera bloqué' in seen['choix'][1][4]


def test_a_mission_that_still_improves_is_advised_to_go_on(world):
    rounds = [said(issue('a'), issue('b très différent'), issue('zzz')), said(issue('Autre sujet complet'), issue('123456')), said(issue('Dernier reste'))]
    chain, run_id = mission(world, Writer(), Judge(*rounds))
    assert chain.execute(run_id) == 'attention'
    assert screen(world, chain, run_id)['conseil'] == 'resume'


# Choice of the tests: small temporary trees, read only; no mission, no command, no waiting.

def tree(root, files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding='utf-8')
    return root


PROJET = {
    'calc.py': 'def add(a, b):\n    return a + b\n',
    'test_calc.py': 'from calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n',
    'test_other.py': "FICHIER = 'calc.py'\n",
    'test_unrelated.py': 'def test_rien():\n    assert True\n',
    'notes.md': '# Notes\n',
    'guide.md': '# Guide\n',
    'lecteur.py': "TEXTE = open('guide.md', encoding='utf-8').read\n",
    'test_lecteur.py': 'import lecteur\n',
    'orphan.py': 'VALEUR = 1\n',
    'guard.py': 'PERMIS = ()\n',
    'test_guard.py': 'import guard\n',
    'conftest.py': '',
    'pytest.ini': '[pytest]\n',
    'pyproject.toml': '[project]\nname = "x"\n',
    'requirements-dev.txt': 'pytest\n',
    'pkg/__init__.py': '',
    'pkg/base.py': 'X = 1\n',
    'pkg/mid.py': 'from .base import X\n',
    'pkg/top.py': 'from . import mid\n',
    'tests/test_top.py': 'from pkg.top import mid\n',
    'tests/test_base.py': 'from pkg import base\n',
}


def every_test(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob('test_*.py'))


def test_the_choice_has_three_fields_and_neither_writes_nor_runs_anything(tmp_path, monkeypatch):
    root = tree(tmp_path, PROJET)
    before = {p: p.read_bytes() if p.is_file() else None for p in root.rglob('*')}

    def forbidden(*args, **kwargs):
        raise AssertionError('aucune commande ne doit être lancée')
    for name in ('run', 'Popen', 'check_output', 'call'):
        monkeypatch.setattr(orchestrator.subprocess, name, forbidden)
    monkeypatch.setattr(orchestrator.os, 'system', forbidden)
    chosen = orchestrator.choisir_tests(root, ['calc.py'])
    assert set(chosen) == {'portee', 'tests', 'raison'}
    assert chosen['raison'].endswith('.') and chosen['raison'].count('.') == 1 and 'vérification complète' not in chosen['raison']
    assert {p: p.read_bytes() if p.is_file() else None for p in root.rglob('*')} == before
    assert orchestrator.choisir_tests(root, ['calc.py', './calc.py']) == chosen == orchestrator.choisir_tests(root, ('calc.py',))


def test_a_module_keeps_the_tests_that_import_or_name_it_and_a_changed_test_is_kept(tmp_path):
    root = tree(tmp_path, PROJET)
    assert orchestrator.choisir_tests(root, ['calc.py']) | {'raison': ''} == {
        'portee': 'liees', 'tests': ['test_calc.py', 'test_other.py'], 'raison': ''}
    assert orchestrator.choisir_tests(root, ['test_unrelated.py'])['tests'] == ['test_unrelated.py']
    assert orchestrator.choisir_tests(root, ['test_unrelated.py'])['portee'] == 'liees'


def test_a_documentation_counts_only_through_the_code_that_reads_it(tmp_path):
    root = tree(tmp_path, PROJET)
    unused = orchestrator.choisir_tests(root, ['notes.md'])
    assert unused['portee'] == 'liees' and unused['tests'] == [] and 'documentation' in unused['raison']
    assert orchestrator.choisir_tests(root, ['guide.md'])['tests'] == ['test_lecteur.py']
    assert orchestrator.choisir_tests(root, ['calc.py', 'notes.md'])['tests'] == ['test_calc.py', 'test_other.py']
    assert orchestrator.choisir_tests(root, [])['portee'] == 'entiere'
    assert orchestrator._diff_choice(root, '') == {'portee': 'liees', 'tests': [], 'raison': 'Aucun fichier modifié : aucun test à lancer.'}


def test_documentation_counts_only_for_the_path_actually_named(tmp_path):
    root = tree(tmp_path, {
        'requirements/README.md': '# Dépendances\n',
        'docs/fr/guide.md': 'Bonjour', 'docs/en/guide.md': 'Hello',
        'test_fr.py': "from pathlib import Path\ndef test_fr(): assert Path('docs/fr/guide.md').read_text()\n",
        'docs/tools/reader.py': "from pathlib import Path\nguide = Path(__file__).parent / '../fr/guide.md'\n",
        'test_reader.py': 'import docs.tools.reader\n',
    })
    assert orchestrator.choisir_tests(root, ['requirements/README.md'])['tests'] == []
    unused = orchestrator.choisir_tests(root, ['docs/en/guide.md'])
    assert unused['portee'] == 'liees' and unused['tests'] == []
    assert orchestrator.choisir_tests(root, ['docs/fr/guide.md'])['tests'] == ['test_fr.py', 'test_reader.py']


@pytest.mark.parametrize('package, call', [
    ('pkg', "import_module('.base', __package__)"),
    ('pkg/sub', "import_module('..base', package=__package__)"),
    ('other', "import_module('.base', 'pkg')"),
])
def test_chain_of_imports_keeps_the_package_of_dynamic_relative_imports(tmp_path, package, call):
    root = tree(tmp_path, {
        'pkg/__init__.py': '', 'pkg/base.py': 'X = 2\n', 'other/base.py': 'X = 0\n',
        f'{package}/__init__.py': '', f'{package}/api.py': f'from importlib import import_module\nbase = {call}\n',
        'test_base.py': 'import pkg.base\n', 'test_api.py': f"import {package.replace('/', '.')}.api\n",
        'test_other.py': 'import other.base\n',
    })
    choice = orchestrator.choisir_tests(root, ['pkg/base.py'])
    assert choice['portee'] == 'elargie' and choice['tests'] == ['test_api.py', 'test_base.py']


@pytest.mark.parametrize('call', ["load('pkg.base')", "load('.base', __package__)"])
def test_chain_of_imports_follows_an_explicit_importlib_alias(tmp_path, call):
    root = tree(tmp_path, {
        'pkg/__init__.py': '', 'pkg/base.py': 'X = 1\n',
        'pkg/api.py': f'from importlib import import_module as load\nbase = {call}\n',
        'test_api.py': 'import pkg.api\n', 'test_base.py': 'import pkg.base\n',
        'test_other.py': 'def test_other(): pass\n',
    })
    choice = orchestrator.choisir_tests(root, ['pkg/base.py'])
    assert choice['portee'] == 'elargie' and choice['tests'] == ['test_api.py', 'test_base.py']


@pytest.mark.parametrize('config, settings', [
    ('pytest.ini', '[pytest]\npythonpath = lib\n'),
    ('pyproject.toml', '[tool.pytest.ini_options]\npythonpath = ["lib", "src"]\npython_files = ["test_*.py"]\n'),
])
def test_chain_of_imports_uses_the_pytest_pythonpath(tmp_path, config, settings):
    root = tree(tmp_path, {
        config: settings, 'lib/db.py': 'X = 1\n', 'api.py': 'import db\nX = db.X\n',
        'test_direct.py': 'from lib import db\ndef test_direct(): assert db.X\n',
        'test_api.py': 'import api\ndef test_api(): assert api.X == 1\n',
        'other/db.py': 'X = 2\n', 'test_other.py': 'from other import db\n',
    })
    choice = orchestrator.choisir_tests(root, ['lib/db.py'])
    assert choice['portee'] == 'elargie' and choice['tests'] == ['test_api.py', 'test_direct.py']


def test_short_names_follow_the_declared_pythonpath_order(tmp_path):
    root = tree(tmp_path, {
        'pytest.ini': '[pytest]\npythonpath = second first\n',
        'first/db.py': 'X = 1\n', 'second/db.py': 'X = 2\n',
        'test_first.py': 'from first import db\n', 'test_second.py': 'from second import db\n',
        'test_short.py': 'import db\n',
    })
    assert orchestrator.choisir_tests(root, ['first/db.py'])['tests'] == ['test_first.py']
    assert orchestrator.choisir_tests(root, ['second/db.py'])['tests'] == ['test_second.py', 'test_short.py']


def test_a_chain_of_imports_widens_to_every_concerned_test_and_no_other(tmp_path):
    root = tree(tmp_path, PROJET)
    chosen = orchestrator.choisir_tests(root, ['pkg/base.py'])
    assert chosen['portee'] == 'elargie' and chosen['tests'] == ['tests/test_base.py', 'tests/test_top.py']
    assert 'indirect' in chosen['raison']
    both = orchestrator.choisir_tests(root, ['calc.py', 'pkg/base.py'])
    assert both['portee'] == 'elargie' and both['tests'] == ['test_calc.py', 'test_other.py', 'tests/test_base.py', 'tests/test_top.py']


def test_a_shared_package_file_and_a_conftest_reach_their_users(tmp_path):
    root = tree(tmp_path, {'helper.py': 'X = 1\n', 'tests/conftest.py': 'import helper\n',
                           'tests/test_x.py': 'def test_x():\n    pass\n', 'test_y.py': 'Y = 2\n',
                           'pkg/__init__.py': '', 'pkg/a.py': 'A = 1\n', 'test_a.py': 'from pkg.a import A\n'})
    assert orchestrator.choisir_tests(root, ['helper.py']) | {'raison': ''} == {
        'portee': 'elargie', 'tests': ['tests/test_x.py'], 'raison': ''}
    assert orchestrator.choisir_tests(root, ['pkg/__init__.py'])['tests'] == ['test_a.py']


def test_cycles_end_and_keep_every_concerned_test(tmp_path):
    root = tree(tmp_path, {'a.py': 'import b\n', 'b.py': 'import a\n', 'test_a.py': 'import a\n',
                           'test_b.py': 'import b\n', 'test_c.py': 'C = 1\n'})
    chosen = orchestrator.choisir_tests(root, ['a.py'])
    assert chosen['portee'] == 'elargie' and chosen['tests'] == ['test_a.py', 'test_b.py']


def test_short_names_and_same_named_modules_are_told_apart(tmp_path):
    root = tree(tmp_path, {'db.py': 'D = 1\n', 'test_db.py': 'import db\n', 'test_misc.py': 'NOM = "db"\n',
                           'one/__init__.py': '', 'one/util.py': 'U = 1\n', 'two/__init__.py': '', 'two/util.py': 'U = 2\n',
                           'test_one.py': 'from one import util\n', 'test_two.py': 'from two import util\n',
                           'test_broken.py': 'import db\ndef oops(:\n'})
    assert orchestrator.choisir_tests(root, ['db.py'])['tests'] == ['test_broken.py', 'test_db.py']
    assert orchestrator.choisir_tests(root, ['one/util.py'])['tests'] == ['test_one.py']
    assert orchestrator.choisir_tests(root, ['two/util.py'])['tests'] == ['test_two.py']


def test_short_names_never_match_the_tail_of_another_dotted_name(tmp_path):
    root = tree(tmp_path, {
        'client.py': '', 'test_http.py': 'import http.client\nconn = http.client.HTTPConnection\n',
        'a/__init__.py': '', 'a/util.py': '', 'b/a/util.py': '',
        'test_a.py': "MODULE = 'a.util'\n", 'test_b.py': 'import b.a.util\n',
    })
    choice = orchestrator.choisir_tests(root, ['client.py'])
    assert choice['portee'] == 'entiere' and 'client.py' in choice['raison']
    assert orchestrator.choisir_tests(root, ['a/util.py'])['tests'] == ['test_a.py']


def test_documentation_counts_after_a_formatted_root_without_matching_a_suffix(tmp_path):
    root = tree(tmp_path, {
        'docs/guide.md': 'Guide', 'translations/docs/guide.md': 'Traduction',
        'test_guide.py': 'from pathlib import Path\ndef test_guide(): assert Path(f"{Path.cwd()}/docs/guide.md").read_text()\n',
        'test_other.py': 'from pathlib import Path\np = Path(f"{Path.cwd()}/translations/docs/guide.md")\n',
    })
    choice = orchestrator.choisir_tests(root, ['docs/guide.md'])
    assert choice['portee'] == 'liees' and choice['tests'] == ['test_guide.py']
    assert orchestrator.choisir_tests(root, ['translations/docs/guide.md'])['tests'] == ['test_other.py']


@pytest.mark.parametrize('source', [
    'from http import client\nconn = client.HTTPConnection\n',
    'from http import client as remote\nconn = remote.HTTPConnection\n',
    'import http.client as client\nconn = client.HTTPConnection\n',
])
def test_short_names_imported_from_another_package_are_not_local_coverage(tmp_path, source):
    root = tree(tmp_path, {'client.py': 'X = 1\n', 'test_http.py': source, 'test_other.py': 'def test_other(): pass\n'})
    choice = orchestrator.choisir_tests(root, ['client.py'])
    assert choice['portee'] == 'entiere' and 'client.py' in choice['raison']
    tree(root, {'test_local.py': source + 'FILE = "client.py"\n'})
    choice = orchestrator.choisir_tests(root, ['client.py'])
    assert choice['portee'] == 'liees' and choice['tests'] == ['test_local.py']


def test_nested_paths_and_a_src_layout_resolve_their_modules(tmp_path):
    root = tree(tmp_path, {'src/app/__init__.py': '', 'src/app/core/__init__.py': '', 'src/app/core/engine.py': 'def run():\n    pass\n',
                           'src/app/core/api.py': 'from .engine import run\nfrom ..core import engine\n',
                           'tests/unit/test_engine.py': 'from app.core.engine import run\n',
                           'tests/unit/test_api.py': 'import app.core.api\n', 'tests/unit/test_other.py': 'import os\n'})
    chosen = orchestrator.choisir_tests(root, ['src\\app\\core\\engine.py'])
    assert chosen['portee'] == 'elargie' and chosen['tests'] == ['tests/unit/test_api.py', 'tests/unit/test_engine.py']
    assert orchestrator.choisir_tests(root, [str(root / 'src/app/core/api.py')])['tests'] == ['tests/unit/test_api.py']


@pytest.mark.parametrize('fichiers, jalon, cause', [
    (['calc.py'], True, 'jalon'),
    (['calc.py', 'conftest.py'], False, 'conftest.py'),
    (['calc.py', 'pytest.ini'], False, 'pytest.ini'),
    (['pyproject.toml', 'calc.py'], False, 'pyproject.toml'),
    (['calc.py', 'requirements-dev.txt'], False, 'requirements-dev.txt'),
    (['calc.py', 'guard.py'], False, 'guard.py'),
    (['calc.py', 'gone.py'], False, 'gone.py'),
    (['calc.py -> calcul.py'], False, 'renommé'),
    (['calc.py', 'orphan.py'], False, 'orphan.py'),
    (['calc.py', 'pkg'], False, 'pkg'),
    (['calc.py', '../dehors.py'], False, 'inconnue'),
    (None, False, 'inconnue'),
    ('calc.py', False, 'inconnue'),
    (['calc.py', 42], False, 'inconnue'),
])
def test_each_critical_change_imposes_the_whole_suite_even_with_covered_files(tmp_path, fichiers, jalon, cause):
    root = tree(tmp_path, PROJET)
    chosen = orchestrator.choisir_tests(root, fichiers, jalon=jalon)
    assert chosen['portee'] == 'entiere' and cause in chosen['raison'] and chosen['raison'].startswith('Suite entière')
    assert chosen['tests'] == every_test(root) and all((root / t).is_file() for t in chosen['tests'])


@pytest.mark.parametrize('changed', ['requirements/base.txt', 'requirements/dev/test.in', 'authorization.py', 'access_control.py'])
def test_critical_changes_include_split_requirements_and_authorization(tmp_path, changed):
    root = tree(tmp_path, {
        'requirements.txt': '-r requirements/base.txt\n', 'requirements/base.txt': 'pytest\n',
        'requirements/dev/test.in': 'pytest\n', 'authorization.py': 'def can_delete(user): return user.is_admin\n',
        'access_control.py': 'def can_delete(user): return user.is_admin\n', 'test_access.py': 'import access_control\n',
        'test_authorization.py': 'import authorization\n', 'test_other.py': 'def test_other(): pass\n',
    })
    for files in ([changed], ['test_other.py', changed]):
        choice = orchestrator.choisir_tests(root, files)
        assert choice['portee'] == 'entiere' and choice['tests'] == every_test(root)
        assert changed in choice['raison']
        if changed.endswith('.py'):
            assert 'protections' in choice['raison']


def test_critical_changes_follow_local_requirement_and_constraint_includes(tmp_path):
    root = tree(tmp_path, {
        'requirements.txt': '-r deps/base.txt\n# -r deps/notes.txt\n',
        'deps/base.txt': 'pytest==8.3.5\n--constraint=../pins/common.txt  # versions\n',
        'pins/common.txt': '--requirement ../requirements.txt\n',
        'deps/notes.txt': 'Notes\n', 'test_app.py': 'def test_app(): pass\n', 'test_other.py': '',
    })
    for changed in ('deps/base.txt', 'pins/common.txt'):
        for files in ([changed], ['test_app.py', changed]):
            choice = orchestrator.choisir_tests(root, files)
            assert choice['portee'] == 'entiere' and choice['tests'] == every_test(root)
            assert changed in choice['raison']
    unused = orchestrator.choisir_tests(root, ['deps/notes.txt'])
    assert unused['portee'] == 'liees' and unused['tests'] == []


def test_an_unreadable_python_file_is_never_taken_for_an_absence_of_dependency(tmp_path, monkeypatch):
    root = tree(tmp_path, PROJET)
    real = Path.read_text

    def read(path, *args, **kwargs):
        if path.name == 'test_unrelated.py':
            raise PermissionError('occupé')
        return real(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'read_text', read)
    chosen = orchestrator.choisir_tests(root, ['calc.py'])
    assert chosen['portee'] == 'entiere' and 'test_unrelated.py' in chosen['raison']
    assert orchestrator.choisir_tests(tmp_path / 'absent', ['calc.py'])['portee'] == 'entiere'


# Commands chosen by the user: direct calls on stand-ins, no mission, no command, no waiting.

SUGGEREE = ['python', '-m', 'pytest', '-q']


def coordination(tmp_path, monkeypatch, prepared=None):
    """The real confirmation and memory of the service, around stand-ins for what they call."""
    import threading
    from types import SimpleNamespace

    import reflection
    import toolbox
    from ai_coordinator_gui.services.coordination import CoordinationService as Service
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda root: [list(SUGGEREE)])
    monkeypatch.setattr(toolbox, 'mission_tools', lambda payload, catalogue, root, project_id=None: {'checks': [], 'choices': [], 'blocked': [], 'forbidden': []})
    monkeypatch.setattr(reflection, 'head', lambda root: 'v1')
    made, service = [], Service.__new__(Service)
    service._init_objectifs()  # instantiate the production synchronization used by confirm
    service.data_dir, service._prets, service._reflection = tmp_path / 'donnees', {}, threading.Event()
    service.data_dir.mkdir()
    service.runs = SimpleNamespace(run_for_framing=lambda framing_id: None, event=lambda *a: None)
    service.store = SimpleNamespace(framings=lambda project_id: [{'id': 'f', 'payload': {'lots': ['x']}, 'decision': 'approved'}])
    service.engine = SimpleNamespace(create=lambda framing_id, root, parsed, tools: made.append((parsed, tools)) or 'r',
                                     prepare=lambda root, commands, stop: {'commit': 'v1', 'reason': '', **(prepared or {
                                         'commands': commands, 'ready': True, 'collected': 2})})
    for name in ('catalogue', 'refresh_history', 'distant', 'start'):
        setattr(service, name, lambda *a: None)
    service._mission_reference = lambda *a: None
    return service, made


def saved(service):
    return json.loads((service.data_dir / 'verifications.json').read_text(encoding='utf-8'))


def test_the_suggestion_kept_as_shown_stays_automatic_and_any_change_is_the_users(tmp_path, monkeypatch):
    service, made = coordination(tmp_path, monkeypatch)
    root = str(tmp_path)
    assert service.suggestion('p', root) == ('python -m pytest -q', False)
    service.confirm('f', 'p', root, 'python -m pytest -q', ('python -m pytest -q', False))
    assert made[-1] == ([SUGGEREE], {'checks': [], 'choices': [], 'blocked': [], 'forbidden': [], 'reference': None, 'commandes_personnelles': False})
    assert saved(service)['p'] == {'commandes': [SUGGEREE], 'origine': 'automatique'}
    # Typed again identical to the suggestion, without the screen's help: still the suggestion.
    service.confirm('f', 'p', root, '  python  -m pytest   -q ')
    assert made[-1][1]['commandes_personnelles'] is False
    # Edited by hand: the user's own, with every argument, kept for the next mission.
    service.confirm('f', 'p', root, 'python -m pytest -q -k "rapide et sûr"', ('python -m pytest -q', False))
    mine = SUGGEREE + ['-k', 'rapide et sûr']
    assert made[-1] == ([mine], {'checks': [], 'choices': [], 'blocked': [], 'forbidden': [], 'reference': None, 'commandes_personnelles': True})
    assert saved(service)['p'] == {'commandes': [mine], 'origine': 'personnelle'}
    assert service.suggestion('p', root) == ('python -m pytest -q -k "rapide et sûr"', True)
    # Retyped identical to a personal suggestion: it stays personal.
    service.confirm('f', 'p', root, 'python -m pytest -q -k "rapide et sûr"', service.suggestion('p', root))
    assert made[-1][1]['commandes_personnelles'] is True
    # « auto » remains the discovery, whatever was shown.
    service.confirm('f', 'p', root, 'auto', ('python -m pytest -q', True))
    assert made[-1][1]['commandes_personnelles'] is False and saved(service)['p']['origine'] == 'automatique'


@pytest.mark.parametrize('modified', [False, True])
def test_retyping_the_same_suggestion_preserves_the_manual_choice(tmp_path, monkeypatch, modified):
    from types import SimpleNamespace
    from ai_coordinator_gui.views.scoping_view import ScopingView

    service, made = coordination(tmp_path, monkeypatch)
    text = 'python -m pytest -q'
    field = SimpleNamespace(text=lambda: text, isModified=lambda: modified)
    view = SimpleNamespace(_projet=SimpleNamespace(coordination_id='p'), commandes_edit=field,
                           _suggestion=('p', text, False))
    service.confirm('f', 'p', str(tmp_path), field.text(), ScopingView._prerempli(view))
    assert made[-1][0] == [SUGGEREE] and made[-1][1]['commandes_personnelles'] is modified
    assert service.suggestion('p', str(tmp_path)) == (text, modified)


def test_an_old_record_without_provenance_is_personal_and_an_unavailable_one_is_said_not_replaced(tmp_path, monkeypatch):
    service, made = coordination(tmp_path, monkeypatch, prepared={'commands': [SUGGEREE], 'ready': True, 'collected': 3})
    root, ancienne = str(tmp_path), ['mon-python', '-m', 'pytest', '-q', '-k', 'rapide']
    (service.data_dir / 'verifications.json').write_text(json.dumps({'p': [ancienne]}), encoding='utf-8')
    assert service.suggestion('p', root) == ('mon-python -m pytest -q -k rapide', True)
    # The project's command would start: it is named, never put in place of the user's.
    pret = service.preparer_tests('p', root)
    assert not pret['ready'] and pret['commands'] == [ancienne] and pret['collected'] == 0
    assert 'python -m pytest -q' in pret['reason'] and 'pas appliquée' in pret['reason']
    assert service.suggestion('p', root) == ('mon-python -m pytest -q -k rapide', True)
    service.confirm('f', 'p', root, 'mon-python -m pytest -q -k rapide', service.suggestion('p', root))
    assert made[-1] == ([ancienne], {'checks': [], 'choices': [], 'blocked': [], 'forbidden': [], 'reference': None, 'sans_preuve': True, 'commandes_personnelles': True})
    assert saved(service)['p'] == {'commandes': [ancienne], 'origine': 'personnelle'}


def test_an_automatic_record_may_still_be_replaced_by_one_that_starts(tmp_path, monkeypatch):
    bonne = ['bon-python.exe', '-m', 'pytest', '-q']
    service, _ = coordination(tmp_path, monkeypatch, prepared={'commands': [bonne], 'ready': True, 'collected': 3})
    service._remember('p', [SUGGEREE])
    assert service.preparer_tests('p', str(tmp_path))['ready']
    assert service.suggestion('p', str(tmp_path)) == ('bon-python.exe -m pytest -q', False)
    # A project still without tests keeps its discovery.
    assert service.suggestion('neuf', str(tmp_path)) == ('python -m pytest -q', False)
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda root: [])
    assert service.suggestion('neuf', str(tmp_path)) == ('auto', False)


def test_saved_and_replaced_commands_keep_who_chose_them(tmp_path, monkeypatch):
    from types import SimpleNamespace
    service, _ = coordination(tmp_path, monkeypatch)
    service.save_checks('p', 'python -m pytest -q')        # recorded explicitly by the user
    assert saved(service)['p']['origine'] == 'personnelle'
    service.save_checks('p', 'auto')
    assert saved(service)['p']['origine'] == 'automatique'
    tools = {}
    service.engine = SimpleNamespace(set_commands=lambda run_id, parsed: None)
    service.runs = SimpleNamespace(run=lambda run_id: {'project_id': 'p', 'tools': tools})
    service.change_commands('r', 'python -m pytest -q --maxfail=1')
    assert saved(service)['p'] == {'commandes': [SUGGEREE + ['--maxfail=1']], 'origine': 'personnelle'}   # unknown: the user's
    tools['commandes_personnelles'] = False
    service.change_commands('r', 'python -m pytest -q')
    assert saved(service)['p']['origine'] == 'automatique'
    (service.data_dir / 'verifications.json').write_text(json.dumps({'p': {'commandes': 'abîmé'}}), encoding='utf-8')
    assert service.suggestion('p', str(tmp_path)) == ('python -m pytest -q', False)    # unusable entry: never run as such


@pytest.mark.parametrize('damaged', ['abîmé', [['pytest', None]], ['pytest']])
def test_damaged_personal_commands_are_reported_before_any_replacement(tmp_path, monkeypatch, damaged):
    service, made = coordination(tmp_path, monkeypatch)
    record = {'p': {'commandes': damaged, 'origine': 'personnelle'}}
    (service.data_dir / 'verifications.json').write_text(json.dumps(record), encoding='utf-8')
    root = str(tmp_path)
    assert service.commande_illisible('p')
    assert service.suggestion('p', root) == ('', True)
    assert service.preparer_tests('p', root) is None
    with pytest.raises(ValueError, match='personnelle illisible'):
        service.confirm('f', 'p', root, '', ('', True))
    assert not made and saved(service) == record
    service.confirm('f', 'p', root, 'auto', ('', True))
    assert saved(service)['p'] == {'commandes': [['auto']], 'origine': 'automatique'}
    assert not service.commande_illisible('p')
    service._remember('p', [], True)
    assert not service.commande_illisible('p')


def engine_stand_in(run, tried):
    from contextlib import nullcontext
    from types import SimpleNamespace

    events = []

    def update(run_id, outils=None, **values):      # same contract as RunStore.update_run
        run.update(values)
        if outils is not None:
            run['tools'] = outils(run.get('tools') or {})
    runs = SimpleNamespace(lock=lambda run_id: nullcontext(), run=lambda run_id: run, update_run=update,
                           update_step=lambda *a, **k: None, event=lambda run_id, text: events.append(text))

    def sure(_run, folder, words, control, watch, box=None):
        tried.append(words)
        ok = words[0] == 'python'
        return {'command': ' '.join(words), 'status': 'passed' if ok else 'failed',
                'output': '2 tests collected' if ok else 'mon-outil introuvable'}
    from types import MethodType
    stand_in = SimpleNamespace(runs=runs, _sure=sure, _step=lambda run_id, kind=None: None)
    # The fixture has no catalogue checks. Exercise the real authorization gate,
    # including its no-tools path, instead of bypassing or dropping the new guard.
    stand_in._still_authorized = MethodType(orchestrator.Orchestrator._still_authorized, stand_in)
    return stand_in, events


def test_a_personal_command_that_cannot_start_is_kept_and_said_never_swapped(tmp_path, monkeypatch):
    found = []
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda root: found.append(root) or [list(SUGGEREE)])
    mine = [['mon-outil', '--rapide']]
    run, tried = {'id': 'r', 'root': str(tmp_path), 'commands': mine, 'tools': {'commandes_personnelles': True}}, []
    stand_in, events = engine_stand_in(run, tried)
    results = orchestrator.Orchestrator._probe_in(stand_in, None, run, tmp_path, mine, [], None, None)
    assert [r['status'] for r in results] == ['failed'] and tried == mine and not found
    assert run['commands'] == mine and any('sans remplacement' in e for e in events)
    # Une ancienne mission conserve elle aussi la commande enregistrée, même si pytest est disponible.
    old = dict(run, tools={})
    attempts = []
    legacy, messages = engine_stand_in(old, attempts)
    results = orchestrator.Orchestrator._probe_in(legacy, None, old, tmp_path, mine, [], None, None)
    assert [r['status'] for r in results] == ['failed'] and attempts == mine and not found
    assert old['commands'] == mine and any('sans remplacement' in e for e in messages)
    # Le remplacement reste possible si la provenance automatique est établie.
    run['tools'], events[:] = {}, []
    run['tools'] = {**(run.get('tools') or {}), 'commandes_personnelles': False}
    orchestrator.Orchestrator._probe_in(stand_in, None, run, tmp_path, mine, [], None, None)
    assert run['commands'] == [SUGGEREE] and any('ne fonctionne pas' in e for e in events)


def test_a_replacement_in_pause_keeps_the_provenance_of_unchanged_commands(tmp_path):
    run = {'id': 'r', 'state': 'suspended', 'commands': [SUGGEREE], 'tools': {'commandes_personnelles': False, 'checks': []}}
    stand_in, _ = engine_stand_in(run, [])
    orchestrator.Orchestrator.set_commands(stand_in, 'r', [SUGGEREE])
    assert run['tools'] == {'commandes_personnelles': False, 'checks': []}
    orchestrator.Orchestrator.set_commands(stand_in, 'r', [SUGGEREE + ['-x']])
    assert run['tools']['commandes_personnelles'] is True and run['commands'] == [SUGGEREE + ['-x']]
    orchestrator.Orchestrator.set_commands(stand_in, 'r', [SUGGEREE + ['-x']])
    assert run['tools']['commandes_personnelles'] is True
    orchestrator.Orchestrator.set_commands(stand_in, 'r', [['auto']])
    assert run['tools']['commandes_personnelles'] is False
    run.update(commands=[SUGGEREE], tools={})
    orchestrator.Orchestrator.set_commands(stand_in, 'r', [SUGGEREE])
    assert run['tools'] == {}                                   # nothing invented for an older mission


@pytest.mark.parametrize('commands, tools, expected', [
    ([['auto']], {}, 'automatique'),
    ([['auto']], None, 'automatique'),
    ([SUGGEREE], {'commandes_personnelles': False}, 'automatique'),
    ([SUGGEREE], {'commandes_personnelles': True}, 'personnelle'),
    ([SUGGEREE], {}, 'inconnue'),
    ([SUGGEREE], None, 'inconnue'),
    ([], {}, 'inconnue'),
    ([SUGGEREE], {'commandes_personnelles': 'oui'}, 'inconnue'),
    ([SUGGEREE], {'commandes_personnelles': 0}, 'inconnue'),
])
def test_the_provenance_of_the_commands_has_one_rule(commands, tools, expected):
    run = {'commands': commands, 'tools': tools}
    assert orchestrator._provenance(run) == expected
    assert orchestrator._automatic(run) is (expected == 'automatique')


def test_an_old_auto_mission_without_mark_stays_automatic_and_is_never_said_kept(tmp_path, monkeypatch):
    found = []
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda root: found.append(root) or [list(SUGGEREE)])
    run, tried = {'id': 'r', 'root': str(tmp_path), 'commands': [['auto']], 'tools': {}}, []
    stand_in, events = engine_stand_in(run, tried)
    assert orchestrator._provenance(run) == 'automatique'
    orchestrator.Orchestrator._probe_in(stand_in, None, run, tmp_path, [['mon-outil']], [], None, None)
    assert run['commands'] == [['auto']] and not found
    assert not any('sans remplacement' in e for e in events)


def test_a_proposed_command_kept_in_pause_stays_replaceable(tmp_path, monkeypatch):
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda root: [list(SUGGEREE)])
    proposed = [['mon-python', '-m', 'pytest', '-q']]
    run = {'id': 'r', 'root': str(tmp_path), 'state': 'suspended', 'commands': proposed,
           'tools': {'commandes_personnelles': False}}
    stand_in, events = engine_stand_in(run, [])
    orchestrator.Orchestrator.set_commands(stand_in, 'r', proposed)
    assert run['tools']['commandes_personnelles'] is False
    orchestrator.Orchestrator._probe_in(stand_in, None, run, tmp_path, proposed, [], None, None)
    assert run['commands'] == [SUGGEREE] and any('ne fonctionne pas' in e for e in events)
    assert not any('sans remplacement' in e for e in events)


def test_an_old_mission_kept_as_is_in_pause_is_still_never_swapped(tmp_path, monkeypatch):
    found = []
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda root: found.append(root) or [list(SUGGEREE)])
    old = [['mon-outil', '--rapide']]
    run = {'id': 'r', 'root': str(tmp_path), 'state': 'suspended', 'commands': old, 'tools': {}}
    stand_in, events = engine_stand_in(run, [])
    orchestrator.Orchestrator.set_commands(stand_in, 'r', old)
    assert run['tools'] == {}
    results = orchestrator.Orchestrator._probe_in(stand_in, None, run, tmp_path, old, [], None, None)
    assert [r['status'] for r in results] == ['failed'] and not found and run['commands'] == old
    kept = [e for e in events if 'sans remplacement' in e]
    assert kept and 'faute de savoir' in kept[0] and 'Suspendez la mission pour la modifier' in kept[0]


# Applying the decision: real planning and comparison methods, supplied Git and command results only.

PREVISION = {'lots': ['Corriger le calcul de la somme dans calc.py et conserver les résultats déjà justes.'],
             'etapes': ['1 | standard | calc.py | -']}


def selection_engine(root):
    run = {'id': 'r', 'root': str(root), 'commands': [SUGGEREE], 'tools': {'commandes_personnelles': False},
           'base_sha': 'base', 'head_sha': 'base', 'baseline': [], 'tests': None, 'plan': [], 'review': None}
    engine = orchestrator.Orchestrator.__new__(orchestrator.Orchestrator)
    engine.runs = engine_stand_in(run, [])[0].runs
    engine.runs.steps = lambda _id: []
    engine._checkout = lambda _id, sha: root
    engine._repo = lambda _id: root
    engine._git = lambda *args: pytest.fail('lecture Git imprévue')
    engine._related = lambda *args: pytest.fail('aucune présélection supplémentaire')
    return engine, run


def supplied(monkeypatch, *answers):
    seen, pending = [], list(answers)

    def commands(folder, planned, *args, **kwargs):
        (argv, tool), = planned
        seen.append((folder, argv))
        return [{'command': ' '.join(argv), 'output': '', 'duration_s': 2, **({'tool': tool} if tool else {}),
                 **pending.pop(0)}]
    monkeypatch.setattr(orchestrator, 'run_commands', commands)
    return seen


def verify(engine, run, root):
    return engine._verify_in(None, run, root, *engine._planned(run, root), orchestrator.Control(), None)


@pytest.mark.parametrize('config, content', [
    ('pytest.ini', '[pytest]\npython_files = test_*.py check_*.py\n'),
    ('pyproject.toml', '[tool.pytest.ini_options]\npython_files = ["test_*.py", "check_*.py"]\n'),
    ('setup.cfg', '[tool:pytest]\npython_files =\n    test_*.py\n    check_*.py\n'),
])
def test_module_keeps_configured_pytest_files_through_command_selection(tmp_path, monkeypatch, config, content):
    root = tree(tmp_path, {
        config: content, 'calc.py': 'X = 2\n',
        'test_calc.py': 'import calc\ndef test_positive(): assert calc.X > 0\n',
        'check_total.py': 'import calc\ndef test_total(): assert calc.X == 1\n',
        'check_other.py': 'def test_other(): pass\n', 'excluded_test.py': 'import calc\n',
    })
    chosen = orchestrator.choisir_tests(root, ['calc.py'])
    assert chosen['portee'] == 'liees' and chosen['tests'] == ['check_total.py', 'test_calc.py']
    assert orchestrator.choisir_tests(root, ['check_other.py'])['tests'] == ['check_other.py']
    engine, run = selection_engine(root)
    seen = supplied(monkeypatch, {'status': 'passed'})
    engine._start_selection(run, PREVISION, root)
    verify(engine, run, root)
    assert seen == [(root, [*SUGGEREE, '--rootdir=.', 'check_total.py', 'test_calc.py'])]


def test_configured_test_names_remain_safe_when_a_choice_is_restored(tmp_path):
    root = tree(tmp_path, {'pytest.ini': '[pytest]\npython_files = check_*.py\n',
                           'check_sum.py': 'def test_sum(): pass\n'})
    chosen = orchestrator.choisir_tests(root, ['check_sum.py'])
    assert orchestrator._valid_choice(chosen) and chosen['tests'] == ['check_sum.py']
    for path in ('../check_sum.py', '/check_sum.py', 'C:/check_sum.py', '--option.py', 'check_sum.txt'):
        assert not orchestrator._valid_choice({**chosen, 'tests': [path]})


def test_selection_precedes_collection_and_keeps_the_general_command(tmp_path, monkeypatch):
    from contextlib import nullcontext
    root = tree(tmp_path, PROJET)
    engine, run = selection_engine(root)
    monkeypatch.setattr(orchestrator, 'Enclosure', lambda *args: nullcontext())
    seen = supplied(monkeypatch, {'status': 'passed', 'output': '2 tests collected'}, {'status': 'passed'})
    engine._start_selection(run, PREVISION, root)
    run['baseline'] = engine._readiness(run, orchestrator.Control(), None)
    assert run['baseline'][0]['status'] == 'ready' and run['commands'] == [SUGGEREE]
    aimed = [*SUGGEREE, '--rootdir=.', 'test_calc.py', 'test_other.py']
    result, = verify(engine, run, root)
    assert seen == [(root, [*aimed, '--collect-only']), (root, aimed)]
    assert result['partial'] and result['argv'] == aimed and result['command'] == ' '.join(aimed)


@pytest.mark.parametrize('payload', [{}, {'lots': ['À planifier']}, {**PREVISION, 'etapes': [None]}, {**PREVISION, 'jalon': True}])
def test_selection_without_a_forecast_or_at_a_milestone_is_whole(tmp_path, payload):
    root = tree(tmp_path, PROJET)
    engine, run = selection_engine(root)
    engine._start_selection(run, payload, root)
    assert run['tools']['selection']['portee'] == 'entiere'
    assert engine._planned(run, root) == ([SUGGEREE], [])


@pytest.mark.parametrize('method, whole', [
    (['route | terminer | M2 | Les essais de la somme le prouvent'], True),
    (['livraison | ajouter | - | Les additions sont justes'], True),
    ([' Route | TERMINER | M2 | casse et espaces '], True),
    ([], False),
    (['route | ajouter | - | Une étape de plus', 'exigences | modifier | M1 | En centimes'], False),
    (['route | terminer'], False),          # unreadable line: decides nothing
    ([None, 42], False),
])
def test_a_framing_that_finishes_or_delivers_is_a_milestone(tmp_path, method, whole):
    """Exigence 5 : the milestone is read from the framing's method lines; an ordinary framing keeps its selection."""
    root = tree(tmp_path, PROJET)
    assert orchestrator.milestone({**PREVISION, 'method': method}) is whole
    engine, run = selection_engine(root)
    engine._start_selection(run, {**PREVISION, 'method': method}, root)
    chosen = run['tools']['selection']
    if whole:
        assert chosen['portee'] == 'entiere' and chosen['raison'] == 'Suite entière : un jalon exige la suite complète.'
    else:
        assert chosen == orchestrator.choisir_tests(root, ['calc.py']) and chosen['portee'] != 'entiere'


def test_selection_probes_a_replacement_at_the_same_scope_but_saves_all_its_groups(tmp_path, monkeypatch):
    root = tree(tmp_path, {**PROJET, 'bis/test_calc.py': 'import calc\n'})
    engine, run = selection_engine(root)
    run['commands'] = [['missing', '-m', 'pytest', '-q']]
    found = [[*SUGGEREE, '--ignore=bis/test_calc.py'], [*SUGGEREE, 'bis/test_calc.py']]
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda folder: found)
    engine._start_selection(run, {**PREVISION, 'etapes': ['1 | standard | guide.md | -']}, root)
    tried = []
    engine._sure = engine_stand_in(run, tried)[0]._sure
    results = engine._probe_in(None, run, root, *engine._planned(run, root), orchestrator.Control(), None)
    assert len(tried) == 2 and tried[-1] == [*found[0], '--rootdir=.', 'test_lecteur.py', '--collect-only']
    assert results[0]['status'] == 'ready' and run['commands'] == found


def test_selection_widens_at_each_integration_and_survives_correction_and_resume(tmp_path):
    root = tree(tmp_path, PROJET)
    engine, run = selection_engine(root)
    engine._start_selection(run, PREVISION, root)
    changes = iter(['M\0pkg/base.py\0', 'M\0notes.md\0', 'A\0test_unrelated.py\0', 'D\0notes.md\0', 'M\0calc.py\0'])

    def diff(folder, *args):
        assert folder == root and args[:4] == ('diff', '--name-status', '-z', '-M')
        return next(changes)
    engine._git = diff
    engine._advance('r', root, 'lot')
    expected = ['test_calc.py', 'test_other.py', 'tests/test_base.py', 'tests/test_top.py']
    assert run['tools']['selection']['tests'] == expected
    engine._advance('r', root, 'correction', corrections=1)
    assert run['tools']['selection']['portee'] == 'elargie' and run['tools']['selection']['tests'] == expected
    run['tests'] = {'commit': 'correction', 'results': [{'status': 'passed'}]}
    engine._start_selection(run, {}, root)
    assert run['tests'] is None and run['tools']['selection']['tests'] == sorted([*expected, 'test_unrelated.py'])
    engine._advance('r', root, 'réunion')
    engine._advance('r', root, 'suite')
    assert run['tools']['selection']['portee'] == 'entiere'


@pytest.mark.parametrize('raw', ['D\0notes.md\0', 'R097\0notes.md\0guide.md\0', 'M\0calc.py', 'M\0', 'U\0notes.md\0', None])
def test_selection_uses_git_status_and_never_takes_an_unknown_change_for_none(tmp_path, raw):
    root = tree(tmp_path, PROJET)
    assert orchestrator._diff_choice(root, raw)['portee'] == 'entiere'


def test_selection_falls_back_to_the_approved_command_on_lost_evidence(tmp_path, monkeypatch):
    root = tree(tmp_path, PROJET)
    engine, run = selection_engine(root)
    engine._start_selection(run, PREVISION, root)
    choice = run['tools']['selection']
    for missing in ('test_disparu.py', '../test_dehors.py', '@dossier/test_options.py'):
        invalid = {**choice, 'tests': [*choice['tests'], missing]}
        assert orchestrator._targeted(root, run['commands'], invalid) == [SUGGEREE]
    assert orchestrator._wider('abîmé', choice)['portee'] == 'entiere'
    original = Path.open

    def busy(path, *args, **kwargs):
        if path.name == 'test_other.py':
            raise PermissionError('occupé')
        return original(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', busy)
    assert engine._planned(run, root) == ([SUGGEREE], [])

    def unavailable(*args):
        raise RuntimeError('git diff indisponible')
    engine._git = unavailable
    engine._advance('r', root, 'inconnu')
    assert run['tools']['selection']['portee'] == 'entiere'


def test_selection_preserves_the_detected_groups_and_catalogue(tmp_path, monkeypatch):
    root = tree(tmp_path, {**PROJET, 'bis/test_calc.py': 'import calc\n'})
    engine, run = selection_engine(root)
    main = [*SUGGEREE, '--ignore=bis/test_calc.py']
    separate = [*SUGGEREE, 'bis/test_calc.py']
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda folder: [main, separate])
    run['commands'] = [orchestrator.AUTO]
    run['tools']['checks'] = [{'name': 'Ruff', 'argv': ['ruff', 'check'], 'only': '.py'}]
    engine._start_selection(run, PREVISION, root)
    checks = [(['ruff', 'check'], 'Ruff')]
    assert engine._planned(run, root) == ([[*main, '--rootdir=.', 'test_calc.py', 'test_other.py'], separate], checks)
    run['tools']['selection'] = orchestrator.choisir_tests(root, ['bis/test_calc.py'])
    assert engine._planned(run, root) == ([separate], checks)
    run['tools']['selection'] = orchestrator.choisir_tests(root, ['notes.md'])
    assert engine._planned(run, root) == ([], checks)


def test_selection_leaves_personal_and_incompatible_commands_alone(tmp_path, monkeypatch):
    root = tree(tmp_path, PROJET)
    engine, run = selection_engine(root)
    engine._start_selection(run, PREVISION, root)
    for commands in ([['python', '-m', 'unittest', 'discover', '-s', 'tests']], [['npm', 'run', 'build'], ['npm', 'test']],
                     [['node', '--test']], [['cargo', 'test']], [['go', 'test', './...']], [[*SUGGEREE, '-k', 'rapide']]):
        run['commands'] = commands
        assert engine._planned(run, root) == (commands, [])
    run['tools']['commandes_personnelles'] = True
    run['commands'] = [SUGGEREE, [*SUGGEREE, '-k', 'rapide et sûr']]
    seen = supplied(monkeypatch, {'status': 'passed'}, {'status': 'passed'})
    verify(engine, run, root)
    assert [argv for _, argv in seen] == run['commands']


def test_selection_compares_only_the_late_tests_present_on_each_version(tmp_path, monkeypatch):
    origin = tree(tmp_path / 'avant', PROJET)
    root = tree(tmp_path / 'apres', {**PROJET, 'test_new.py': 'import lecteur\n'})
    engine, run = selection_engine(root)
    engine._start_selection(run, PREVISION, origin)
    engine._checkout = lambda _id, sha: origin if sha == 'base' else root
    engine._git = lambda *args: 'M\0guide.md\0'
    engine._advance('r', root, 'apres')
    old, new, unstable = 'test_lecteur.py::test_old', 'test_new.py::test_new', 'test_new.py::test_series'
    seen = supplied(monkeypatch, {'status': 'failed', 'failed': [old, new, unstable]},
                    {'status': 'failed', 'failed': [old]},
                    {'status': 'failed', 'failed': [new], 'output': '1 failed, 1 passed in 0.1s'})
    result, = verify(engine, run, root)
    assert seen[0][1][-4:] == ['test_calc.py', 'test_lecteur.py', 'test_new.py', 'test_other.py']
    assert seen[1:] == [(origin, [*SUGGEREE, '--rootdir=.', 'test_lecteur.py']),
                       (root, [*SUGGEREE, '--rootdir=.', new, unstable])]
    assert result['deja_avant'] == [old] and result['nouveaux'] == [new] and result['instables'] == [unstable]
    run['tests'] = {'results': [result]}
    assert not engine.earlier_failures(run)[0]
    detail = orchestrator.verification_detail(run, [result])
    for text in (detail['text'], _tests_section(engine, run, tests=detail)):
        assert 'Sur la version d’origine' in text and ' '.join(seen[1][1]) in text
        assert 'Relance isolée' in text and ' '.join(seen[2][1]) in text


def test_selection_does_not_repeat_a_measure_on_an_identical_tree(tmp_path, monkeypatch):
    engine, run = selection_engine(tmp_path)
    run.update(head_sha='annulation', baseline=[{'status': 'ready', 'command': ' '.join(SUGGEREE)}])
    engine._step = lambda *args: {'id': 't'}
    step = {}
    engine.runs.update_step = lambda _id, **fields: step.update(fields)
    engine._git = lambda *args: ''
    seen = supplied(monkeypatch)
    engine._test('r', orchestrator.Control())
    assert not seen and run['tests'] == {'commit': 'annulation', 'results': []}
    assert step['state'] == 'skipped' and 'tests non relancés' in step['detail']['text']
    assert 'tests non relancés' in _tests_section(engine, run, tests=step['detail'])


@pytest.mark.parametrize('whole', [False, True])
def test_selection_stopped_once_stays_locked_and_resumes_only_the_stopped_form(tmp_path, monkeypatch, whole):
    root = tree(tmp_path, PROJET)
    engine, run = selection_engine(root)
    engine._start_selection(run, {} if whole else PREVISION, root)
    seen = supplied(monkeypatch, {'status': 'timeout'}, {'status': 'passed'})
    run['tests'] = {'commit': 'base', 'results': verify(engine, run, root)}
    stopped, = run['tests']['results']
    words = SUGGEREE if whole else [*SUGGEREE, '--rootdir=.', 'test_calc.py', 'test_other.py']
    assert seen == [(root, words)] and stopped['command'] == ' '.join(words)
    assert engine._incomplete(run) and not engine._problems(run)
    run['tests']['reprise'] = True
    kept = {'tool': 'Ruff', 'command': 'ruff check', 'status': 'passed'}
    run['tests']['results'].append(kept)
    results = verify(engine, run, root)
    assert seen == [(root, words)] * 2 and kept in results and all(r['status'] == 'passed' for r in results)
    assert 'conservés sans relance pour ruff check' in orchestrator.verification_detail(run, results)['text']


def test_selection_does_not_erase_a_stop_when_discovery_finds_nothing(tmp_path, monkeypatch):
    engine, run = selection_engine(tmp_path)
    run['commands'] = [orchestrator.AUTO]
    stopped = {'status': 'timeout', 'command': ' '.join(SUGGEREE)}
    run['tests'] = {'commit': 'base', 'reprise': True, 'results': [stopped]}
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda root: [])
    assert verify(engine, run, tmp_path) == [stopped]


@pytest.mark.parametrize('duration, slower', [(10, True), (orchestrator.TEST_TIMEOUT_S / 2, False)])
def test_selection_preserves_the_proof_needed_for_a_slowdown(tmp_path, monkeypatch, duration, slower):
    engine, run = selection_engine(tmp_path)
    command = ['python', '-m', 'unittest', 'discover', '-s', '.']
    run['commands'] = [command]
    engine._start_selection(run, {}, tmp_path)
    run.update(head_sha='apres', baseline=[{'command': ' '.join(command), 'status': 'passed'}])
    seen = supplied(monkeypatch, {'status': 'timeout'}, {'status': 'passed', 'code': 0, 'duration_s': duration, 'output': f'Ran 3 tests in {duration}s\nOK'})
    result, = verify(engine, run, tmp_path)
    assert seen == [(tmp_path, command)] * 2 and result['origine']['base'] == 'base'
    assert orchestrator.slower(result) is slower
    run['tests'] = {'results': [result]}
    assert bool(engine._incomplete(run)) is not slower and bool(engine._failures(run)) is slower


# After a correction: the files the change reaches, and those that had not passed, run again; the others keep their proof.

def _corrected(tmp_path, payload=None, stamp=True):
    """A mission at its second version: the whole suite (an earlier critical change), proved file by file at « v1 »."""
    root = tree(tmp_path, PROJET)
    engine, run = selection_engine(root)
    engine._start_selection(run, {}, root)
    events = []
    engine.runs.event = lambda _id, text: events.append(text)
    engine._framing = lambda _id: {'payload': payload or {}}
    proofs = {f: ['echec' if f == 'test_unrelated.py' else 'reussi', 'v1'] for f in every_test(root)}
    run.update(framing_id='c', head_sha='v2', tests={'commit': 'v1', 'results': [{
        'command': ' '.join(SUGGEREE), 'argv': SUGGEREE, 'status': 'failed', 'failed': ['test_unrelated.py::test_rien'],
        'output': '', 'empreinte': orchestrator._print(SUGGEREE) if stamp else ['autre'], 'preuves': proofs}]})
    return root, engine, run, events


def test_after_a_local_correction_only_the_reached_and_unsuccessful_files_run_again(tmp_path, monkeypatch):
    root, engine, run, events = _corrected(tmp_path)
    diffs = []
    engine._git = lambda folder, *args: diffs.append(args[-3:-1]) or 'M\0calc.py\0'
    aimed = [*SUGGEREE, '--rootdir=.', 'test_calc.py', 'test_other.py', 'test_unrelated.py']
    seen = supplied(monkeypatch, {'status': 'passed', 'output': 'PASSED test_calc.py::test_add\nPASSED test_other.py::test_other\nPASSED test_unrelated.py::test_rien\n3 passed in 0.1s'})
    result, = verify(engine, run, root)
    kept = {'test_guard.py', 'test_lecteur.py', 'tests/test_base.py', 'tests/test_top.py'}
    assert seen == [(root, aimed)] and diffs == [('v1', 'v2')]
    assert result['status'] == 'passed' and result['command'] == ' '.join(SUGGEREE) and result['argv'] == aimed
    assert result['conserves'] == dict.fromkeys(kept, 'v1')
    assert result['preuves'] == {**{f: ['reussi', 'v1'] for f in kept}, **{f: ['reussi', 'v2'] for f in aimed[-3:]}}
    assert any('3 fichier(s) d’essais relancés' in e and '4 conservés de la version v1' in e for e in events)
    text = orchestrator.verification_detail(run, [result])['text']
    assert '4 fichier(s) d’essais conservés sans relance de la version v1, suite entière non relancée en totalité' in text
    assert 'Conservés sans relance' in text and 'tests/test_top.py' in text
    # One more correction: each kept file keeps the version that proved it.
    run.update(tests=json.loads(json.dumps({'commit': 'v2', 'results': [result]})), head_sha='v3')
    engine._git = lambda folder, *args: 'M\0guide.md\0'
    seen = supplied(monkeypatch, {'status': 'passed', 'output': '1 passed in 0.1s'})
    third, = verify(engine, run, root)
    assert seen == [(root, [*SUGGEREE, '--rootdir=.', 'test_lecteur.py'])] and third['status'] == 'passed'
    assert third['conserves']['test_calc.py'] == 'v2' and third['conserves']['test_guard.py'] == 'v1' and len(third['conserves']) == 6


def test_a_failure_after_a_local_correction_is_never_hidden_by_the_kept_files(tmp_path, monkeypatch):
    root, engine, run, _ = _corrected(tmp_path)
    engine._git = lambda folder, *args: 'M\0calc.py\0'
    broken = 'test_calc.py::test_add'
    seen = supplied(monkeypatch, {'status': 'failed', 'failed': [broken], 'output': 'PASSED test_other.py::test_other\nPASSED test_unrelated.py::test_rien\nFAILED test_calc.py::test_add\n1 failed, 2 passed in 0.1s'}, {'status': 'passed', 'output': 'PASSED test_calc.py::test_add\n1 passed in 0.1s'},
                    {'status': 'failed', 'failed': [broken]})
    result, = verify(engine, run, root)
    assert seen[0][1][-3:] == ['test_calc.py', 'test_other.py', 'test_unrelated.py'] and len(seen) == 3
    assert result['status'] == 'failed' and result['nouveaux'] == [broken] and result['nature'] == 'code'
    assert result['preuves']['test_calc.py'] == ['echec', 'v2'] and result['preuves']['test_guard.py'] == ['reussi', 'v1']


@pytest.mark.parametrize('case, said', [
    ('critique', ['est critique', 'conftest.py']),
    ('jalon', ['mission jalon']),
    ('empreinte', ['environnement des tests changé depuis la version v1', 'empreinte absente ou illisible']),
])
def test_a_critical_correction_a_milestone_or_another_environment_runs_everything_again(tmp_path, monkeypatch, case, said):
    root, engine, run, events = _corrected(tmp_path, {'jalon': True} if case == 'jalon' else None, stamp=case != 'empreinte')
    if case == 'critique':
        engine._git = lambda *args: 'M\0conftest.py\0'      # otherwise no Git reading is expected at all
    seen = supplied(monkeypatch, {'status': 'passed', 'output': '7 passed in 0.5s'})
    result, = verify(engine, run, root)
    assert seen == [(root, SUGGEREE)] and result['status'] == 'passed' and 'conserves' not in result
    assert any(e.startswith('Tous les fichiers d’essais retenus relancés après la correction') and all(w in e for w in said)
               for e in events)


# Direct rendering of recorded checks. No mission, checkout or command.

def _tests_section(engine, run, **details):
    from types import SimpleNamespace

    run.update(title='Calcul', branch='travail', base_branch='base', active_s=0, running_since=None,
               corrections=0, spent=0, spent_unknown=0, framing_id='f')
    engine.pool = SimpleNamespace(agents={})
    engine.runs.calls = lambda _id: []
    # This fixture renders recorded checks without a framing or any AI call.
    def no_framing_authorship(framing_id):
        assert framing_id == run['framing_id']
        return {'final': None, 'participants': []}
    engine.runs.framing_authorship = no_framing_authorship
    engine.reliability = lambda _id: []
    engine.runs.steps = lambda _id: [
        dict(kind=kind, title=kind, detail=detail, agent='local', model='', reason='', duration_s=2, attempts=1)
        for kind, detail in details.items()]
    return engine.report('r', {'objective': 'Calcul'}, []).split('## Tests\n')[1].split('## Repères')[0]


def test_selection_text_keeps_collection_separate_from_wider_execution(tmp_path, monkeypatch):
    root = tree(tmp_path, PROJET)
    engine, run = selection_engine(root)
    service, _ = coordination(tmp_path, monkeypatch)
    service.runs = engine.runs
    engine._start_selection(run, PREVISION, root)
    supplied(monkeypatch, {'status': 'passed', 'output': '2 tests collected'}, {'status': 'passed'})
    run['baseline'] = engine._probe_in(None, run, root, *engine._planned(run, root), orchestrator.Control(), None)
    before = orchestrator.verification_detail(run, run['baseline'], before=True)
    engine._git = lambda *args: 'M\0pkg/base.py\0'
    engine._advance('r', root, 'apres')
    results = verify(engine, run, root)
    run.update(tests={'commit': 'apres', 'results': results}, state='delivered')
    after = orchestrator.verification_detail(run, results)
    report = _tests_section(engine, run, baseline=before, tests=after)
    assert before['selection']['portee'] == 'liees' and after['selection']['portee'] == 'elargie'
    assert before['results'][0]['command'].endswith('--collect-only')
    step = {'kind': 'baseline', 'state': 'completed', 'detail': before}
    title, _, shown = service.explication(run, [step], step)
    assert title == 'Collecte préalable' and 'tests non exécutés' in shown and shown in report
    actual = service.run_commands('r')
    assert 'tests/test_top.py' in actual and '--collect-only' not in actual
    for text in (after['text'], report):
        assert actual in text and after['selection']['raison'] in text
        assert 'suite entière non lancée' in text and 'vérification complète' not in text.lower()
    run['state'] = 'suspended'
    assert service.run_commands('r') == ' '.join(SUGGEREE)


def test_selection_text_keeps_the_legacy_target_and_the_resume_key(tmp_path, monkeypatch):
    engine, run = selection_engine(tmp_path)
    run.update(tools={}, head_sha='apres')
    engine._related = lambda *args: ['test_a.py']
    supplied(monkeypatch, {'status': 'timeout'})
    results = verify(engine, run, tmp_path)
    run['tests'] = {'results': results}
    detail = orchestrator.verification_detail(run, results)
    assert results[0]['command'] == ' '.join(SUGGEREE)
    assert detail['results'][0]['command'] == 'python -m pytest -q --rootdir=. test_a.py'
    for text in (detail['text'], _tests_section(engine, run, tests=detail)):
        assert 'test_a.py' in text and 'vérification incomplète' in text and 'suite entière non lancée' in text
        assert '`python -m pytest -q`' not in text


def test_selection_text_does_not_infer_a_launch_from_the_plan(tmp_path):
    root = tree(tmp_path, PROJET)
    engine, run = selection_engine(root)
    engine._start_selection(run, PREVISION, root)
    run.update(head_sha='apres', baseline=None)
    for data in (None, {'commit': 'apres', 'results': None}, {'commit': 'avant', 'results': [{'status': 'passed'}]}):
        run['tests'] = data
        report = _tests_section(engine, run)
        assert 'lancement non établi' in report and run['tools']['selection']['raison'] in report
        assert 'réussi' not in report and 'autorisé' not in report


@pytest.mark.parametrize('case', ['documentation', 'catalogue', 'absente', 'refus', 'arrêt', 'incompatible'])
def test_selection_text_explains_what_did_not_run(tmp_path, monkeypatch, case):
    root = tree(tmp_path, PROJET)
    engine, run = selection_engine(root)
    service, _ = coordination(tmp_path, monkeypatch)
    run.update(head_sha='apres', baseline=None)
    run['tools']['selection'] = orchestrator.choisir_tests(root, ['notes.md'] if case in ('documentation', 'catalogue')
                                                          else ['calc.py'], jalon=case in ('arrêt', 'refus'))
    results = []
    if case == 'catalogue':
        results = [{'command': 'ruff check', 'tool': 'Ruff', 'status': 'passed'}]
    elif case == 'absente':
        run['commands'] = [orchestrator.AUTO]
    elif case == 'refus':
        results = [orchestrator.not_run(SUGGEREE, None, 'indisponible')]
    elif case == 'arrêt':
        results = [{'command': ' '.join(SUGGEREE), 'status': 'timeout'}]
    elif case == 'incompatible':
        run['commands'] = [['node', '--test']]
        results = [{'command': 'node --test', 'status': 'passed'}]
    run['tests'] = {'commit': 'apres', 'results': results}
    detail = orchestrator.verification_detail(run, results)
    expected = {'documentation': 'documentation', 'catalogue': 'ruff check', 'absente': 'détectée',
                'refus': 'non lancée (isolation impossible)', 'arrêt': 'Suite entière interrompue',
                'incompatible': 'commande générale conservée'}
    for text in (detail['text'], _tests_section(engine, run, tests=detail)):
        assert expected[case] in text and 'aucune commande autorisée' not in text.lower()
        assert ('suite entière non lancée' in text) == (case not in ('arrêt', 'incompatible'))
        assert 'vérification complète' not in text.lower()
    assert service.controle(run)['lancees'] == int(case in ('catalogue', 'arrêt', 'incompatible'))


def test_a_central_module_does_not_drag_the_whole_suite_outside_a_milestone(tmp_path):
    """Mission 009 : the automatic choice of an ordinary change reached 37 test files out of 42."""
    files = {'coeur.py': 'X = 1\n', 'facade.py': 'import coeur\n', 'test_coeur.py': 'import coeur\n',
             **{f'test_loin{n}.py': 'import facade\n' for n in range(12)}}
    root = tree(tmp_path, files)
    chosen = orchestrator.choisir_tests(root, ['coeur.py'])
    assert (chosen['portee'], chosen['tests']) == ('liees', ['test_coeur.py'])
    assert '12 atteints seulement par des imports indirects' in chosen['raison']      # said, never hidden
    assert len(orchestrator.choisir_tests(root, ['coeur.py'], jalon=True)['tests']) == 13
    assert orchestrator.choisir_tests(root, ['coeur.py', 'pytest.ini'])['portee'] == 'entiere'
    # Reached only from afar: they are all there is, they stay.
    (tmp_path / 'test_coeur.py').unlink()
    assert len(orchestrator.choisir_tests(root, ['coeur.py'])['tests']) == 12


@pytest.mark.parametrize('command, added', [
    ([*SUGGEREE, 'test_autre.py'], ['test_calc.py', 'test_neuf.py']),
    ([*SUGGEREE, 'test_calc.py::test_un'], ['test_calc.py', 'test_neuf.py']),
    ([*SUGGEREE, '-k', 'rapide'], ['test_calc.py', 'test_neuf.py']),
    ([*SUGGEREE, 'test_calc.py', './test_neuf.py'], []),
    ([*SUGGEREE, '.'], []), (SUGGEREE, []), ([*SUGGEREE, '--ignore', 'test_calc.py'], []),
    (['npm', 'test'], []),
])
def test_a_personal_command_is_kept_and_never_hides_the_tests_of_the_change(tmp_path, monkeypatch, command, added):
    """Mission 009 : three changed test files were never run, the saved command named another one."""
    root = tree(tmp_path, {'calc.py': 'X = 1\n', 'test_calc.py': 'import calc\n', 'test_neuf.py': 'Y = 1\n', 'test_autre.py': 'Z = 1\n'})
    engine, run = selection_engine(root)
    run.update(commands=[command], tools={'commandes_personnelles': True}, head_sha='apres')
    engine._git = lambda _where, *args: 'calc.py\ntest_neuf.py' if args[0] == 'diff' else 'calc.py\ntest_autre.py\ntest_calc.py\ntest_neuf.py'
    seen = supplied(monkeypatch, {'status': 'passed'}, {'status': 'passed'})
    results = verify(engine, run, root)
    assert [argv for _, argv in seen] == [command, *([[*SUGGEREE, '--rootdir=.', *added]] if added else [])]
    assert run['commands'] == [command] and len(results) == len(seen)


def test_launcher_compares_real_git_trees_before_reusing_a_selection(tmp_path, monkeypatch):
    from test_orchestrator import sh

    root = tree(tmp_path, PROJET)
    sh(root, 'init')
    sh(root, 'add', '.')
    sh(root, 'commit', '-m', 'base')
    base = sh(root, 'rev-parse', 'HEAD')
    sh(root, 'commit', '--allow-empty', '-m', 'identique')
    engine, run = selection_engine(root)
    del engine._git  # use Git in the private repository
    run.update(head_sha=sh(root, 'rev-parse', 'HEAD'), base_sha=base)
    scans = []
    import selection_s4
    read = selection_s4._read_project
    monkeypatch.setattr(selection_s4, '_read_project', lambda *args: scans.append(1) or read(*args))
    engine._start_selection(run, PREVISION, root)
    assert run['tools']['selection']['portee'] != 'entiere'
    assert len(scans) == 1  # forecast only, an empty Git diff needs no second scan
    run['base_sha'] = 'missing-revision'
    engine._start_selection(run, PREVISION, root)
    assert run['tools']['selection']['portee'] == 'entiere'


@pytest.mark.parametrize('retry', [True, False], ids=['interrupted', 'environment-changed'])
def test_verified_empty_diff_cannot_cancel_a_required_recheck(world, monkeypatch, retry):
    chain, key = world(Writer())
    run = world.runs.run(key)
    world.runs.update_run(key, tests={'commit': run['head_sha'], 'results': [], 'reprise': retry})
    monkeypatch.setattr(chain, '_moved', lambda run: '' if retry else 'environnement changé')
    launches = []
    monkeypatch.setattr(chain, '_verify', lambda run, *_: launches.append(run['id']) or [])
    chain._test(key, orchestrator.Control())
    assert launches == [key]


def test_final_launcher_widens_if_git_evidence_disappears(world, monkeypatch):
    chain, key = world(Writer())
    tools = {'commandes_personnelles': False, 'selection': {
        'portee': 'liees', 'raison': 'Prévision du lot', 'tests': ['test_calc.py']}}
    world.runs.update_run(key, tools=tools, head_sha='missing-revision')
    monkeypatch.setattr(chain, '_repo', lambda _: world.root)
    launches = []
    monkeypatch.setattr(chain, '_verify', lambda run, *_: launches.append(run['tools']['selection']['portee']) or [])
    chain._test(key, orchestrator.Control())
    assert launches == ['entiere']
    assert world.runs.run(key)['tools']['selection']['portee'] == 'entiere'


def test_unchanged_tree_cannot_reuse_baseline_from_a_previous_environment(world, monkeypatch):
    chain, key = world(Writer())
    old = {'command': 'python -m pytest', 'argv': ['python', '-m', 'pytest'],
           'status': 'passed', 'empreinte': ['ancien environnement']}
    world.runs.update_run(key, baseline=[old])
    launches = []
    monkeypatch.setattr(chain, '_verify', lambda run, *_: launches.append(run['id']) or [])
    chain._test(key, orchestrator.Control())
    assert launches == [key] and world.runs.run(key)['tests']['results'] == []

def test_direct_action_uses_saved_personal_command_without_creating_a_mission(tmp_path, monkeypatch):
    service, made = coordination(tmp_path, monkeypatch)
    root = str(tmp_path)
    personal = 'python -m pytest -q -k rapide'
    service.confirm('f', 'p', root, personal)
    assert made[-1][0] == [SUGGEREE + ['-k', 'rapide']]
    assert made[-1][1]['commandes_personnelles'] is True
    before = len(made)
    service.reflect = lambda *a, **k: pytest.fail('artificial framing')
    service.confirm = lambda *a, **k: pytest.fail('artificial mission')
    measure = {'results': [{'argv': SUGGEREE + ['-k', 'rapide']}]}
    service.last_measure = lambda *_: measure
    service.measure_tests = lambda *a, **kw: pytest.fail('valid proof rerun')
    kind, result = service.lancer_action_directe('p', root, 'tests')
    assert kind == 'outil' and result['réutilisé'] and result['mesure'] == measure
    assert len(made) == before
    service.last_measure = lambda *_: None
    called = []
    service.measure_tests = lambda *a, **kw: called.append((a, kw)) or measure
    kind, result = service.lancer_action_directe('p', root, 'tests')
    assert kind == 'outil' and not result['réutilisé']
    assert called == [(('p', root, personal), {'explicit': True})]
    assert len(made) == before


def _stalled_controls(*rows):
    chain = object.__new__(orchestrator.Orchestrator)
    return chain.stalled({'controls': list(rows), 'review': {'verdict': 'changes'}})


def _control_round(revision, *points):
    return {'commit': revision, 'agent': 'judge', 'verdict': 'changes', 'constats': list(points)}


def _blocking(text, file='calc.py', nature='resultat_faux'):
    return {'severity': 'blocking', 'file': file, 'description': text, 'nature': nature}


@pytest.mark.parametrize('previous,current', [
    (_blocking('Le total est faux.', 'first.py'), _blocking('Le total est faux.', 'second.py')),
    (_blocking('Le calcul autorise une entrée invalide.'), _blocking('Le calcul interdit une entrée invalide.')),
    (_blocking('Le fichier DATA.csv est absent.'), _blocking('Le fichier data.csv est absent.')),
    (_blocking('Même description.', nature='resultat_faux'), _blocking('Même description.', nature='protection')),
    (_blocking('Même extrait.\n[… 30 caractères non repris]'), _blocking('Même extrait.\n[… 30 caractères non repris]')),
])
def test_stagnation_requires_exact_point_identity(previous, current):
    assert not _stalled_controls(_control_round('a', previous), _control_round('b', current))


def test_repeated_review_on_same_revision_is_not_a_correction():
    point = _blocking('Le total est faux.')
    assert not _stalled_controls(_control_round('a', point), _control_round('a', point))


def test_no_stagnation_claim_without_two_distinct_known_revisions():
    point = _blocking('Le total est faux.')
    assert not _stalled_controls(_control_round('', point), _control_round('b', point))


def test_exact_repeated_point_on_successive_revisions_requests_new_approach():
    point = _blocking('Le total est faux.')
    assert 'un même point' in _stalled_controls(_control_round('a', point), _control_round('b', point))


def test_last_count_alone_does_not_prove_all_corrections_failed_to_progress():
    assert not _stalled_controls(_control_round('a', _blocking('A'), _blocking('B'), _blocking('C')),
                                 _control_round('b', _blocking('D')),
                                 _control_round('c', _blocking('E')))


def test_malformed_control_cannot_prove_stagnation_or_crash_the_diagnostic():
    assert not _stalled_controls(None, _control_round('b', _blocking('Un point')))
    assert not _stalled_controls(_control_round('a', _blocking('Un point')),
                                 _control_round('b', _blocking('Un point', nature=['invalide'])))


@pytest.mark.parametrize('bad', [
    'missing', 'foreign', 'incomplete', 'rights', 'wrong_version', 'invalid_fingerprint', 'missing_file',
])
def test_whole_suite_reuse_cannot_silently_omit_an_unproved_file(tmp_path, monkeypatch, bad):
    root, engine, run, events = _corrected(tmp_path)
    prior = run['tests']['results'][0]
    engine._git = lambda *args: 'M\0calc.py\0'
    if bad == 'missing':
        del prior['preuves']['test_guard.py']
    elif bad == 'foreign':
        prior['preuves']['outside.py'] = ['reussi', 'v1']
    elif bad == 'incomplete':
        prior['incomplet'] = {'manquants': 1}
    elif bad == 'rights':
        prior['droits'] = True
    elif bad == 'wrong_version':
        prior['preuves']['test_guard.py'] = ['reussi', 'unrelated']
    elif bad == 'invalid_fingerprint':
        prior['empreinte'] = ['malformee']
        monkeypatch.setattr(orchestrator, '_print', lambda *args: ['malformee'])
    elif bad == 'missing_file':
        (root / 'test_guard.py').unlink()
    plan = engine._kept(run, root, SUGGEREE, None)
    if bad == 'wrong_version':
        assert plan and 'test_guard.py' in plan[0] and 'test_guard.py' not in plan[1]
    else:
        assert plan is None and events


def test_a_named_scope_replays_missing_proof_but_keeps_its_other_valid_files(tmp_path, monkeypatch):
    root, engine, run, events = _corrected(tmp_path)
    prior = run['tests']['results'][0]
    words = [*SUGGEREE, '--rootdir=.', 'test_guard.py', 'test_calc.py', 'test_other.py']
    prior.update(command=' '.join(words), argv=words, empreinte=orchestrator._print(words), status='passed', failed=None,
                 output='PASSED test_guard.py::t\nPASSED test_calc.py::t\nPASSED test_other.py::t\n3 passed in 0.1s',
                 preuves={'test_guard.py': ['reussi', 'v1'], 'test_calc.py': ['reussi', 'v1']})
    engine._git = lambda *args: ''
    again, kept, before = engine._kept(run, root, words, None)
    assert again == ['test_other.py'] and kept == {'test_guard.py': ['reussi', 'v1'], 'test_calc.py': ['reussi', 'v1']}


def test_previously_conserved_revision_is_still_valid_when_its_provenance_matches(tmp_path, monkeypatch):
    root, engine, run, events = _corrected(tmp_path)
    prior = run['tests']['results'][0]
    prior['preuves']['test_guard.py'] = ['reussi', 'v0']
    prior['conserves'] = {'test_guard.py': 'v0'}
    engine._git = lambda *args: 'M\0calc.py\0'
    again, kept, _ = engine._kept(run, root, SUGGEREE, None)
    assert 'test_guard.py' not in again and kept['test_guard.py'] == ['reussi', 'v0']

def test_an_old_grouped_success_for_a_skipped_file_is_not_reused(tmp_path, monkeypatch):
    root, engine, run, events = _corrected(tmp_path)
    prior = run['tests']['results'][0]
    files = every_test(root)
    prior['groupes'] = {'fichiers': [files], 'essais': len(files), 'etats': {
        f: {'skipped' if f == 'test_guard.py' else 'failed' if f == 'test_unrelated.py' else 'passed': 1}
        for f in files}}
    engine._git = lambda *args: 'M\0calc.py\0'
    again, kept, _ = engine._kept(run, root, SUGGEREE, None)
    assert 'test_guard.py' in again and 'test_guard.py' not in kept


def test_remembered_automatic_python_can_be_refreshed_without_changing_test_scope(tmp_path, monkeypatch):
    service, _ = coordination(tmp_path, monkeypatch)
    old = ['old-python.exe', '-m', 'pytest', '-q']
    service._remember('auto', [old])
    service._remember('manual', [old], True)
    service._remember('wider', [old + ['tests']])
    monkeypatch.setattr(orchestrator, 'detect_commands', lambda root: [['better.exe', '-m', 'pytest', '-q']])
    assert service.suggestion('auto', str(tmp_path)) == ('better.exe -m pytest -q', False)
    assert service.suggestion('manual', str(tmp_path)) == ('old-python.exe -m pytest -q', True)
    assert service.suggestion('wider', str(tmp_path)) == ('old-python.exe -m pytest -q tests', False)
