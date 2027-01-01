"""Continuité sans geste : réouverture de l'application et missions suivantes d'un même accord (Q-B, Q-C, G1-CHAIN-01)."""

import pytest

from agents import ECONOMY
from ai_coordinator_gui.services.coordination import CoordinationService
from orchestrator import CLOSED, QUICK_RESUMES
from test_orchestrator import TEST, Scripted, good, step


def _fini(service, run_id, delai=60):
    service._active[run_id][0].join(delai)
    assert not service.executing(run_id), service.runs.events(run_id)
    return service.runs.run(run_id)


@pytest.fixture
def bureau(world, tmp_path):
    """Le même dossier de données, rouvert autant de fois que voulu."""
    ouverts = []

    def ouvrir(*agents):
        service = CoordinationService(world.store, tmp_path / 'donnees', list(agents))
        for agent in agents:
            service.pool.set_enabled(agent.id, True)
        ouverts.append(service)
        return service
    ouvrir.world = world
    yield ouvrir
    for service in ouverts:
        for _, control in service._active.values():
            control.stop()
        for thread, _ in service._active.values():
            thread.join(15)


def _cadre(world, lots=('Lot A',), **plus):
    payload = {f: [] for f in world.store.FRAMING_FIELDS}
    payload.update(objective='Clarifier add', acceptance=['add fonctionne'], lots=list(lots), **plus)
    framing = world.store.add_framing(world.project, 'idée', payload)
    world.store.decide_framing(framing, 'approved', 'Moi', 'ok')
    return framing


def test_une_mission_coupee_par_la_fermeture_reprend_seule_a_la_reouverture(bureau):
    world, service = bureau.world, None

    def ferme_pendant(cwd, prompt):
        if 'x.py' in prompt and '"lot": 0' in prompt:
            (cwd / 'x.py').write_text('V = 1\n', encoding='utf-8')
            return
        for thread, control in service._active.values():
            control.suspend(closing=True)           # ce que fait shutdown, sans attendre ce même fil
        from agents import AgentError
        raise AgentError('cancelled', 'fermeture')
    plan = [step(0, ['x.py']), step(1, ['calc.py'], depends=(0,))]
    service = bureau(Scripted('dev', build=ferme_pendant, plan=plan), Scripted('relecteur'))
    run_id = service.engine.create(_cadre(world, ('A', 'B')), world.root, [TEST], {})
    service.start(run_id)
    run = _fini(service, run_id)
    assert (run['state'], run['message']) == ('suspended', CLOSED) and run['resume_at']
    assert service.overview(run_id)['now']['title'] == 'Reprend seule, application ouverte'

    dev = Scripted('dev', build=good, plan=plan)
    rouvert = bureau(dev, Scripted('relecteur'))
    assert rouvert.resume_due() == [run_id]          # aucun clic
    assert _fini(rouvert, run_id)['state'] == 'delivered'
    assert dev.calls.count('plan') == 0 and dev.calls.count('write') == 1      # rien n'est payé deux fois
    assert any('Application rouverte' in e['message'] for e in world_events(rouvert, run_id))


def world_events(service, run_id):
    return service.runs.events(run_id)


def test_apres_une_coupure_la_mission_reprend_meme_sans_ia_avancee(bureau):
    """Seule une IA gratuite de petit niveau est là : l'exigence d'une IA avancée ne doit pas empêcher la reprise."""
    world = bureau.world

    def libre():
        agent = Scripted('libre', advanced=False, build=good, plan=[step(0) | {'difficulty': 'simple'}])
        agent.subscription = False
        return agent
    service = bureau(libre())
    run_id = service.engine.create(_cadre(world), world.root, [TEST], {})
    service.runs.update_run(run_id, state='running', active_s=5)      # le programme a disparu pendant le travail
    rouvert = bureau(libre())
    rouvert.engine._voeu = lambda run: ('exigence', ECONOMY)
    assert rouvert.resume_due() == [run_id]
    assert _fini(rouvert, run_id)['state'] == 'delivered'


def test_une_pause_demandee_ancienne_ou_sans_reprise_automatique_ne_repart_pas(bureau):
    world = bureau.world
    service = bureau(Scripted('dev', build=good))
    ids = [service.engine.create(_cadre(world), world.root, [TEST], {}) for _ in range(4)]
    for run_id in ids:
        service.runs.update_run(run_id, tools={}, active_s=5)
    demandee, ancienne, refusee, repetee = ids
    service.runs.update_run(demandee, state='suspended', message='À votre demande. Le travail terminé est conservé.')
    service.runs.update_run(ancienne, state='suspended', message=CLOSED)      # fermée par une version précédente
    service.runs.update_run(refusee, state='running', auto_resume=0)
    service.runs.update_run(repetee, state='running', resumes=QUICK_RESUMES)
    rouvert = bureau(Scripted('dev', build=good))
    assert rouvert.resume_due() == []
    assert {rouvert.runs.run(i)['state'] for i in ids} == {'suspended'}


def test_fermer_ne_change_pas_une_pause_que_vous_aviez_demandee():
    from orchestrator import Control

    control = Control()
    control.suspend()
    control.suspend(closing=True)
    assert not control.closing
    control = Control()
    control.suspend(closing=True)
    assert control.closing and not control.final
