"""Poursuivre le plus loin possible : étapes indépendantes, contrôle en gratuit seul, correction qui ne converge pas."""
import time

import pytest

import orchestrator
from agents import ECONOMY, NO_TERMINAL, AgentError, AgentPool, AgentStatus, CodexAgent
from orchestrator import NEW_APPROACH
from test_orchestrator import Scripted, bad, good, sh, step, verdict  # noqa: F401


def _lot(prompt):
    return next(n for n in range(3) if f'"etape": {{"lot": {n}' in prompt)


def _plan(*files):
    return [step(0, [files[0]]), step(1, [files[1]]), step(2, [files[2]], depends=(0,))]


def test_une_etape_en_attente_n_arrete_pas_les_etapes_independantes(world):  # noqa: F811
    tried = []

    def build(cwd, prompt):
        lot = _lot(prompt)
        tried.append(lot)
        if lot:
            (cwd / 'xyz'[lot]).with_suffix('.py').write_text('V = 1\n', encoding='utf-8')
    dev = Scripted('dev', build=build, plan=_plan('x.py', 'y.py', 'z.py'))
    chain, run_id = world(dev, lots=('A', 'B', 'C'))
    assert chain.execute(run_id) != 'delivered'
    states = {s['lot']: s['state'] for s in world.runs.steps(run_id) if s['kind'] == 'development'}
    assert states[1] == 'completed' and states[0] != 'completed' and states[2] != 'completed'
    assert 2 not in tried      # il repose sur l'étape qui attend
    assert any('n’en dépendent pas' in e['message'] for e in world.runs.events(run_id))


def test_gratuit_seul_le_travail_modeste_et_teste_est_controle(world):  # noqa: F811
    libre = Scripted('libre', advanced=False, build=good)
    libre.subscription = False
    chain, run_id = world(libre, requirements=['Uniquement des IA gratuites.'],
                          lots=('Lot A',))
    chain.pool.set_enabled('libre', True)
    chain._voeu = lambda run: ('exigence', ECONOMY)
    libre.plan = [step(0) | {'difficulty': 'simple'}]
    assert chain.execute(run_id) == 'delivered'
    assert world.runs.run(run_id)['review']['independent'] is False
    assert any('niveau économique' in e['message'] for e in world.runs.events(run_id))


def test_un_travail_sensible_n_est_pas_confie_au_niveau_economique(world):  # noqa: F811
    libre = Scripted('libre', advanced=False, build=good)
    libre.subscription = False
    libre.plan = [step(0) | {'difficulty': 'simple', 'instructions': 'Changer le mot de passe'}]
    chain, run_id = world(libre)
    chain.pool.set_enabled('libre', True)
    chain._voeu = lambda run: ('exigence', ECONOMY)
    assert chain.execute(run_id) != 'delivered'
    assert 'write' not in libre.calls
    assert 'review' not in libre.calls


def test_un_point_qui_revient_change_la_consigne_de_correction(world):  # noqa: F811
    prompts = []

    def build(cwd, prompt):
        prompts.append(prompt)
        (cwd / 'calc.py').write_text(f'def add(a, b):\n    return a + b + 0 * {len(prompts)}\n', encoding='utf-8')
    dev = Scripted('dev', build=build)
    chain, run_id = world(dev, Scripted('relecteur', review=lambda c: verdict('add() rend un faux total')))
    chain.execute(run_id)
    assert len(prompts) == 3
    assert NEW_APPROACH not in prompts[1] and NEW_APPROACH in prompts[2]


@pytest.mark.parametrize('seuil,used,abonnement,ready', [
    (None, 0.95, True, True), (0.7, 0.69, True, True), (0.7, 0.71, True, False),
    (0.5, None, True, True),          # consommation inconnue : jamais devinée
    (0.5, 0.99, False, True),         # une IA gratuite n'a pas d'abonnement à préserver
])
def test_le_seuil_choisi_arrete_les_appels_a_un_abonnement(tmp_path, seuil, used, abonnement, ready):
    agent = Scripted('a')
    agent.subscription, agent.state = abonnement, AgentStatus('ready', 'ok', used=used)
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled('a', True)
    pool.status('a')
    pool.set_seuil(seuil)              # appliqué aussitôt, même à un état déjà lu
    assert pool.status('a').ready is ready
    assert pool.settings()['enabled']['a'] and pool.settings().get('seuil') == seuil


def test_une_etape_trop_grande_est_reprise_fichier_par_fichier(world):  # noqa: F811
    def build(cwd, prompt):
        for name in ('x.py', 'y.py'):
            if f'ne traite maintenant que `{name}`' in prompt:
                (cwd / name).write_text('V = 1\n', encoding='utf-8')
    dev = Scripted('dev', build=build, plan=[step(0, ['x.py', 'y.py'])])
    chain, run_id = world(dev, Scripted('relecteur', build=lambda c, p: None), lots=('A', 'B'))
    dev.plan = [step(0, ['x.py', 'y.py']), step(1, ['x.py', 'y.py'], depends=(0,))]
    chain.execute(run_id)
    done = [s for s in world.runs.steps(run_id) if s['kind'] == 'development' and s['state'] == 'completed']
    assert done and set(done[0]['detail']['files']) == {'x.py', 'y.py'}
    assert any('reprise en 2 parties' in e['message'] for e in world.runs.events(run_id))


def test_une_partie_impossible_laisse_la_copie_comme_avant(world):  # noqa: F811
    def build(cwd, prompt):
        if 'ne traite maintenant que `x.py`' in prompt:
            (cwd / 'x.py').write_text('V = 1\n', encoding='utf-8')
    dev = Scripted('dev', build=build, plan=[step(0, ['x.py', 'y.py'])])
    chain, run_id = world(dev, Scripted('relecteur', build=lambda c, p: None), lots=('A', 'B'))
    assert chain.execute(run_id) != 'delivered'
    repo = chain._repo(run_id)
    assert not (repo / 'x.py').exists() and not chain._git(repo, 'status', '--porcelain').strip()


class Planificateur(Scripted):
    """Rend un découpage quand on le lui demande."""
    parts = ()

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        if 'REDÉCOUPE' in prompt:
            self.calls.append('replan')
            return '', {'steps': list(self.parts)}, 0.0, {}
        return super()._run(prompt, cwd, mode, schema, timeout, cancel)


@pytest.mark.parametrize('files,accepte', [(('x.py', 'y.py'), True), (('x.py', 'hors.py'), False)])
def test_le_decoupage_d_un_planificateur_reste_dans_le_perimetre(world, files, accepte):  # noqa: F811
    def build(cwd, prompt):
        for name in ('x.py', 'y.py'):
            if 'seule à traiter maintenant' in prompt and prompt.rsplit('Fichiers : ', 1)[1].startswith(name):
                (cwd / name).write_text('V = 1\n', encoding='utf-8')
    dev = Planificateur('dev', build=build)
    dev.parts = [step(0, [files[0]]), step(1, [files[1]])]
    chain, run_id = world(dev, Scripted('relecteur', build=lambda c, p: None), lots=('A', 'B'))
    dev.plan = [step(0, ['x.py', 'y.py']), step(1, ['x.py', 'y.py'], depends=(0,))]
    chain.execute(run_id)
    messages = ' '.join(e['message'] for e in world.runs.events(run_id))
    assert 'replan' in dev.calls
    assert ('Découpage proposé refusé' in messages) is not accepte
    first = next(s for s in world.runs.steps(run_id) if s['lot'] == 0)
    assert first['state'] == 'completed'      # à défaut de découpage valable, fichier par fichier


def test_une_mission_en_file_s_enchaine_et_s_integre_dans_l_ordre(world):  # noqa: F811
    def build(cwd, prompt):
        name = 'un.py' if not (cwd / 'un.py').exists() else 'deux.py'
        (cwd / name).write_text('V = 1\n', encoding='utf-8')
    chain, first = world(Scripted('dev', build=build), Scripted('relecteur', build=lambda c, p: None))
    before = world.runs.run(first)['base_sha']
    chain, second = world(Scripted('dev', build=build), Scripted('relecteur', build=lambda c, p: None))
    world.runs.update_run(second, tools={'apres': first})
    assert chain.execute(second) == 'queued'
    assert chain.execute(first) == 'delivered'
    assert chain.execute(second) == 'delivered'
    assert world.runs.run(second)['base_sha'] == world.runs.run(first)['head_sha'] != before
    with pytest.raises(ValueError, match='ajoutez d’abord'):
        chain.integrate(second)
    chain.integrate(first)
    chain.integrate(second)


def _file(world):  # noqa: F811 (la fixture partagée)
    """Deux missions du même projet, la seconde en file derrière la première."""
    def build(cwd, prompt):
        name = 'un.py' if not (cwd / 'un.py').exists() else 'deux.py'
        (cwd / name).write_text('V = 1\n', encoding='utf-8')
    chain, first = world(Scripted('dev', build=build), Scripted('relecteur', build=lambda c, p: None))
    chain, second = world(Scripted('dev', build=build), Scripted('relecteur', build=lambda c, p: None))
    world.runs.update_run(second, tools={'apres': first})
    return chain, first, second


def test_mission_014_une_precedente_integree_ailleurs_libere_la_file_meme_en_reprise_automatique(world):  # noqa: F811
    """Attendus 1 et 12, vu le 28/12 : reprise automatique active, la précédente fusionnée hors de l'application retenait la file."""
    chain, first, second = _file(world)
    assert chain.execute(first) == 'delivered'
    branch = world.runs.run(first)['branch']
    world.runs.update_run(first, state='suspended', auto_resume=1, finished_at=None, message='Forfait épuisé.')
    assert chain.held_by(world.runs.run(second))['id'] == first
    assert chain.execute(second) == 'queued'
    assert chain.settle(first) is False                 # travail absent du projet : rien n'est clos
    assert world.runs.run(first)['state'] == 'suspended'
    sh(world.root, 'merge', '-q', '--ff-only', branch)
    assert chain.settle(first) is True
    prior = world.runs.run(first)
    assert prior['state'] == 'cancelled' and 'déjà dans votre projet' in prior['message']
    assert chain.held_by(world.runs.run(second)) is None
    top = sh(world.root, 'rev-parse', 'HEAD')
    assert chain.execute(second) == 'delivered'
    assert world.runs.run(second)['base_sha'] == top    # partie du projet, qui contient la précédente
    assert not any('part de l’état actuel' in e['message'] for e in world.runs.events(second))


def test_mission_014_une_precedente_arretee_par_l_utilisateur_libere_la_file_et_le_journal_le_dit(world):  # noqa: F811
    chain, first, second = _file(world)
    top = sh(world.root, 'rev-parse', 'HEAD')
    chain.cancel(first)
    assert chain.held_by(world.runs.run(second)) is None
    assert chain.execute(second) == 'delivered'
    assert world.runs.run(second)['base_sha'] == top
    assert any('part de l’état actuel du projet' in e['message'] for e in world.runs.events(second))


def test_mission_014_une_presence_absente_ou_non_verifiable_ne_libere_rien(world, monkeypatch):  # noqa: F811
    chain, first, second = _file(world)
    assert chain.execute(first) == 'delivered'
    world.runs.update_run(first, state='suspended', auto_resume=1, finished_at=None, message='Forfait épuisé.')
    sh(world.root, 'merge', '-q', '--ff-only', world.runs.run(first)['branch'])

    def illisible(*args, **kwargs):
        raise ValueError('git illisible')

    def muet(*args, **kwargs):
        raise OSError('git introuvable')
    monkeypatch.setattr(orchestrator, 'git', illisible)
    monkeypatch.setattr(orchestrator, '_git_answer', muet)
    assert chain.settle(first) is False                 # présence non vérifiable : jamais une supposition
    assert world.runs.run(first)['state'] == 'suspended'
    assert chain.held_by(world.runs.run(second))['id'] == first
    assert chain.execute(second) == 'queued'
    monkeypatch.undo()
    # Une version de la mission inconnue du projet : None, rien n'est clos.
    world.runs.update_run(first, head_sha='f' * 40)
    assert chain.settle(first) is False and world.runs.run(first)['state'] == 'suspended'


def test_mission_014_une_cloture_exige_toujours_toutes_les_etapes_de_developpement(world):  # noqa: F811
    chain, first, second = _file(world)
    assert chain.execute(first) == 'delivered'
    world.runs.update_run(first, state='attention', auto_resume=1, finished_at=None)
    sh(world.root, 'merge', '-q', '--ff-only', world.runs.run(first)['branch'])
    built = next(s for s in world.runs.steps(first) if s['kind'] == 'development')
    world.runs.update_step(built['id'], state='pending')
    assert chain.settle(first) is False and chain.held_by(world.runs.run(second))['id'] == first
    world.runs.update_step(built['id'], state='completed')
    assert chain.settle(first) is True and chain.held_by(world.runs.run(second)) is None


def _reads_by_command(id, build, read=False):
    """An agent like Codex: its only way to read is a command, that it may or may not use."""
    dev = Scripted(id, build=build)
    dev.reading, dev.seen = CodexAgent.reading, []
    plain = dev._run

    def run(self, prompt, *given):
        dev.seen.append(prompt)
        if read:
            self.watch('Lance une commande : Get-Content calc.py')
        return plain(prompt, *given)
    dev._run = run.__get__(dev)
    before = dev.watched

    def watched(watch):
        same = before(watch)
        same._run = run.__get__(same)
        return same
    dev.watched = watched
    return dev


def test_each_agent_is_told_how_it_can_really_read():
    for rules in (orchestrator.PLAN_RULES, orchestrator.BUILD_RULES, orchestrator.ANALYSIS_RULES, orchestrator.REVIEW_RULES, orchestrator.FIX_RULES):
        assert rules.count(NO_TERMINAL) == 1
    other = Scripted('autre', build=lambda cwd, prompt: said.append(prompt))
    said = []
    other.run(orchestrator.BUILD_RULES, cwd='.', mode='write')
    assert NO_TERMINAL in said[0] and 'Get-Content' not in said[0]


def test_an_agent_that_read_nothing_is_neither_judged_nor_its_step_cut(world):
    dev = _reads_by_command('codex', lambda cwd, prompt: 'Lecture impossible sans terminal.')
    dev.plan = [step(0, files=('calc.py', 'autre.py'))]
    chain, run_id = world(dev)
    chain.execute(run_id)
    said = ' '.join(e['message'] for e in world.runs.events(run_id))
    assert orchestrator.NOTHING_READ in said and 'trop pour un seul appel' not in said
    assert dev.calls.count('write') == 1 and not chain.pool.failing('codex', write=True)
    wrote = next(p for p in dev.seen if 'Tu réalises une étape' in p)
    assert NO_TERMINAL not in wrote and 'Get-Content' in wrote


def test_an_agent_that_read_and_changed_nothing_is_still_judged(world):
    dev = _reads_by_command('codex', lambda cwd, prompt: 'Je ne sais pas faire.', read=True)
    chain, run_id = world(dev)
    chain.execute(run_id)
    said = ' '.join(e['message'] for e in world.runs.events(run_id))
    assert orchestrator.NOTHING_READ not in said and chain.pool.failing('codex', write=True)


def test_resuming_without_any_available_agent_is_not_an_attempt(world):
    dev = Scripted('dev', build=good)
    chain, run_id = world(dev)

    def exhausted(cwd, prompt):
        dev.state = AgentStatus('quota', 'épuisé', reset_at=time.time() + 3600)
        raise AgentError('quota', 'épuisé', reset_at=time.time() + 3600)
    dev.build = exhausted
    tries = lambda: next(s['attempts'] for s in world.runs.steps(run_id) if s['kind'] == 'development')
    chain.execute(run_id)
    assert tries() == 1
    chain.execute(run_id)
    chain.execute(run_id)
    assert tries() == 1 and dev.calls.count('write') == 1


def test_concurrent_queue_appends_form_one_chain(world, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    chain, first = world(Scripted('dev'))
    world.runs.update_run(first, state='running')
    payload = world.store.framings(world.project)[0]['payload']
    framings = [world.store.add_framing(world.project, title, payload) for title in ('Suite A', 'Suite B')]
    for framing in framings:
        world.store.decide_framing(framing, 'approved', 'Moi', 'ok')
    ready, create = Barrier(2), world.runs.create

    def simultaneous(*args):
        ready.wait(timeout=10)
        return create(*args)

    monkeypatch.setattr(world.runs, 'create', simultaneous)
    with ThreadPoolExecutor(2) as workers:
        ids = list(workers.map(lambda framing: chain.create(framing, world.root), framings))
    parents = {key: world.runs.run(key)['tools']['apres'] for key in ids}
    assert list(parents.values()).count(first) == 1
    assert next(value for value in parents.values() if value != first) in ids
    assert all(chain.held_by(world.runs.run(key))['id'] == parent for key, parent in parents.items())


def test_recovery_rechecks_state_under_lock(world, monkeypatch):
    _, key = world(Scripted('dev'))
    world.runs.update_run(key, state='running')
    snapshot = world.runs.runs()
    world.runs.update_run(key, state='delivered')
    monkeypatch.setattr(world.runs, 'runs', lambda: snapshot)
    assert world.runs.recover() == []
    assert world.runs.run(key)['state'] == 'delivered'


@pytest.mark.parametrize('independent,analysis,allowed', [
    (True, True, True),
    (False, True, False),
    (True, False, False),
])
def test_s1_independent_analysis_queue(world, monkeypatch, independent, analysis, allowed):
    chain, first, second = _file(world)
    world.runs.update_run(first, state='suspended')
    original = chain._framing
    framing_id = world.runs.run(second)['framing_id']
    def framing(key):
        value = original(key)
        if key != framing_id:
            return value
        objective = 'Analyser calc.py sans modifier aucun fichier'
        if independent:
            objective += ' indépendamment des missions précédentes'
        return {**value, 'payload': {**value['payload'], 'objective': objective,
                'lots': ['Analyser le contenu de calc.py et expliquer précisément son fonctionnement actuel.'],
                'etapes': ['1 | simple | calc.py | - | ' + ('analyse' if analysis else 'modification')]}}
    monkeypatch.setattr(chain, '_framing', framing)
    run = world.runs.run(second)
    assert (chain.held_by(run) is None) is allowed
    before = world.runs.run(first)
    if allowed:
        monkeypatch.setattr(chain, '_deliver_all', lambda *args: ('delivered', 'Analyse terminée.'))
        assert chain.execute(second) == 'delivered'
        assert 'apres' not in world.runs.run(second)['tools']
        assert world.runs.run(second)['base_sha'] == run['base_sha']
    else:
        assert chain.execute(second) == 'queued'
    assert world.runs.run(first) == before

def test_a_queued_first_run_is_a_predecessor_before_it_starts(world):
    chain, first = world(Scripted('dev'))
    assert world.runs.run(first)['state'] == 'queued'
    _, second = world(Scripted('dev'))
    assert world.runs.run(second)['tools']['apres'] == first
    assert chain.held_by(world.runs.run(second))['id'] == first
    assert world.runs.run(first)['state'] == 'queued'
