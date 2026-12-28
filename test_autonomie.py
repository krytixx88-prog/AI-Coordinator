"""Poursuivre le plus loin possible : étapes indépendantes, contrôle en gratuit seul, correction qui ne converge pas."""
from agents import AgentError, ECONOMY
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
