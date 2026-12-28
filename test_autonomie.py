"""Poursuivre le plus loin possible : étapes indépendantes, contrôle en gratuit seul, correction qui ne converge pas."""
import pytest

from agents import ECONOMY, AgentPool, AgentStatus
from orchestrator import NEW_APPROACH
from test_orchestrator import Scripted, bad, good, step, verdict, world  # noqa: F401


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
    with pytest.raises(ValueError, match='attend la fin'):
        chain.execute(second)
    assert chain.execute(first) == 'delivered'
    assert chain.execute(second) == 'delivered'
    assert world.runs.run(second)['base_sha'] == world.runs.run(first)['head_sha'] != before
    with pytest.raises(ValueError, match='ajoutez d’abord'):
        chain.integrate(second)
    chain.integrate(first)
    chain.integrate(second)
