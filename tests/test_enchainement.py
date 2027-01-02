"""Continuité sans geste : réouverture de l'application et missions suivantes d'un même accord (Q-B, Q-C, G1-CHAIN-01)."""

import sqlite3
import time
from pathlib import Path

import pytest

from agents import ECONOMY, AgentError
from ai_coordinator_gui.services.coordination import CoordinationService
from ai_coordinator_gui.services.objectifs import suites
from coordinator import Store
from orchestrator import CLOSED, QUICK_RESUMES
from test_orchestrator import TEST, Scripted, good, sh, step, verdict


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
    assert any('Application rouverte' in e['message'] for e in rouvert.runs.events(run_id))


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


# ------------------------------------------- un accord, plusieurs missions (G1-CHAIN-01)

PARTIES = ['Écrire x.py', 'Écrire y.py']


def _cadrage(lot, suites=(), **plus):
    return {f: [] for f in Store.FRAMING_FIELDS + Store.OPTIONAL_FRAMING_FIELDS} | {
        'objective': lot, 'proposal': [lot], 'acceptance': ['le fichier existe'], 'lots': [lot],
        'method': [f'route | ajouter | - | Reste à faire : {s}' for s in suites]} | plus


class Chef(Scripted):
    """Cadre la partie demandée ; garde ce qu'il a lu du projet et de la demande."""

    def __init__(self, **reponses):
        super().__init__('chef', build=self._ecrire, frame=self._cadrer)
        self.reponses, self.demandes, self.vus = reponses, [], []

    def _cadrer(self, cwd, prompt):
        self.demandes.append(prompt)
        self.vus.append({p.name for p in Path(cwd).glob('*.py')})
        for partie, nom in zip(PARTIES, ('x', 'y')):
            if f'seulement cela : {partie}' in prompt:
                return _cadrage(partie, **self.reponses.get(nom, {}))
        return _cadrage('Clarifier add', PARTIES)

    def _ecrire(self, cwd, prompt):
        nom = 'x.py' if 'Écrire x.py' in prompt else 'y.py' if 'Écrire y.py' in prompt else 'calc.py'
        (cwd / nom).write_text('def add(a, b):\n    return a + b\n', encoding='utf-8')


def _suivre(service, tours=12):
    """Ce que fait l'horloge de l'application, sans attendre la minute."""
    for _ in range(tours):
        service.resume_due()
        service.enchainer()
        if service._fil_suite is not None:
            service._fil_suite.join(60)
        for thread, _ in list(service._active.values()):
            thread.join(60)
    return sorted(service.runs.runs(), key=lambda r: r['created_at'])


def _accord(service, demande='Objectif : calc, puis x, puis y', enchainer=True):
    world_root, projet = str(service.racine), service.projet
    service._remember(projet, [TEST])
    framing = service.reflect(projet, world_root, demande)
    return service.confirm(framing, projet, world_root, service.suggestion(projet, world_root)[0], enchainer=enchainer)


@pytest.fixture
def objectif(bureau):
    def ouvrir(*agents):
        service = bureau(*agents)
        service.racine, service.projet, service.essai_avant = bureau.world.root, bureau.world.project, False
        return service
    return ouvrir


def _bon(cwd):
    return verdict() | {'criteria': [{'criterion': 'le fichier existe', 'status': 'met', 'evidence': 'fichier lu'}]}


def _relecteur():
    return Scripted('relecteur', review=_bon)


def test_un_seul_accord_mene_toutes_les_missions_annoncees(objectif):
    chef = Chef()
    service = objectif(chef, _relecteur())
    avant = sh(service.racine, 'rev-parse', 'HEAD')
    _accord(service)
    runs = _suivre(service)
    assert [r['state'] for r in runs] == ['delivered'] * 3, [service.runs.events(r['id']) for r in runs]
    assert chef.calls.count('frame') == 3                                # un cadrage par mission, aucun payé deux fois
    assert 'x.py' in chef.vus[2] and 'x.py' not in chef.vus[1]           # chaque cadrage lit le résultat précédent
    assert sh(service.racine, 'rev-parse', 'HEAD') == avant              # rien n'est ajouté au projet sans accord
    fichiers = sh(service.racine, 'ls-tree', '--name-only', runs[2]['branch']).split()
    assert {'x.py', 'y.py'} <= set(fichiers)
    assert [r['tools']['objectif']['rang'] for r in runs] == [1, 2, 3]
    raisons = [f['reason'] for f in service.store.framings(service.projet)]
    assert raisons[0] == "Confirmé dans l'interface" and all('votre accord' in r for r in raisons[1:])
    assert not list(service.engine.work.glob('suite-*'))


def test_sans_accord_explicite_rien_ne_s_enchaine(objectif):
    chef = Chef()
    service = objectif(chef, _relecteur())
    _accord(service, enchainer=False)
    assert len(_suivre(service, 3)) == 1 and chef.calls.count('frame') == 1


def test_une_question_arrete_la_suite_puis_votre_reponse_la_reprend(objectif):
    chef = Chef(x={'questions': ['Quel nom garder ?']})
    service = objectif(chef, _relecteur())
    premiere = _accord(service)
    assert len(_suivre(service, 4)) == 1 and chef.calls.count('frame') == 2
    assert 'Quel nom garder ?' in service.dit_objectif(service.runs.run(premiere))
    question = service.store.framings(service.projet)[-1]
    service.store.decide_framing(question['id'], 'correction', 'Utilisateur', 'Garde x')
    chef.reponses.clear()
    chef._cadrer = chef.frame
    chef.frame = lambda cwd, prompt: _cadrage('Écrire x.py') if 'Garde x' in prompt and 'Écrire y.py.' not in prompt \
        and 'seulement cela : Écrire y.py' not in prompt else chef._cadrer(cwd, prompt)
    racine = str(service.racine)
    reponse = service.reflect(service.projet, racine, 'Garde x', question['id'])
    service.confirm(reponse, service.projet, racine, service.suggestion(service.projet, racine)[0])
    runs = _suivre(service)
    assert [r['tools']['objectif']['rang'] for r in runs] == [1, 2, 3]
    assert {r['state'] for r in runs} == {'delivered'}


def test_l_enchainement_survit_a_la_fermeture_sans_repayer_le_cadrage(objectif):
    chef = Chef()
    service = objectif(chef, _relecteur())
    premiere = _accord(service)
    service._active[premiere][0].join(60)
    # Fermée juste après le cadrage de la suite, avant son lancement.
    service.confirm = lambda *a, **k: service._arret_suite.set() or (_ for _ in ()).throw(RuntimeError('fermée'))
    service.enchainer()
    service._fil_suite.join(60)
    assert chef.calls.count('frame') == 2
    service.runs.update_run(premiere, tools=service.runs.run(premiere)['tools'] | {
        'objectif': {k: v for k, v in service.runs.run(premiere)['tools']['objectif'].items() if k not in ('a', 'essais')}})
    rouvert = objectif(chef, _relecteur())
    assert [r['state'] for r in _suivre(rouvert)] == ['delivered'] * 3
    assert chef.calls.count('frame') == 3


@pytest.mark.parametrize('cause', ['depense', 'reserve', 'arret', 'retrait'])
def test_l_enchainement_rend_la_main(objectif, cause):
    chef = Chef()
    service = objectif(chef, _relecteur())
    premiere = _accord(service)
    service._active[premiere][0].join(60)
    if cause == 'depense':
        service.runs.update_run(premiere, spent=0.5)
    elif cause == 'reserve':
        service.runs.update_run(premiere, review=verdict('défaut accepté') | {'commit': 'x'})
    elif cause == 'arret':
        service.runs.update_run(premiere, state='cancelled')
    else:
        service.arreter_suite(premiere)
    assert len(_suivre(service, 2)) == 1 and chef.calls.count('frame') == 1
    assert 'rrêté' in service.dit_objectif(service.runs.run(premiere))
    assert not service.suite_en_attente(service.runs.run(premiere))


def _bases(service, tmp_path):
    # Le programme lit les deux bases du même dossier, comme dans l'application installée.
    dossier = tmp_path / 'releve'
    dossier.mkdir(exist_ok=True)
    for source, nom in ((service.runs.path, 'missions.db'), (service.store.path, 'coordinator.db')):
        (dossier / nom).unlink(missing_ok=True)
        with sqlite3.connect(source) as de, sqlite3.connect(dossier / nom) as vers:
            de.backup(vers)
        de.close()
        vers.close()
    return dossier


@pytest.mark.parametrize('deja', ['x', 'y'])
def test_une_partie_deja_realisee_est_dite_sans_arreter_les_autres(objectif, deja, tmp_path):
    from qualification.demonstration import PROUVE, VOIR, releve

    chef = Chef(**{deja: {'lots': []}})
    service = objectif(chef, _relecteur())
    _accord(service)
    runs = _suivre(service)
    partie, rang = (PARTIES[0], 3) if deja == 'x' else (PARTIES[1], 2)
    assert [r['state'] for r in runs] == ['delivered'] * 2 and chef.calls.count('frame') == 3
    assert runs[1]['tools']['objectif']['rang'] == rang           # chaque partie garde le numéro annoncé
    dernier = service.runs.run(runs[1]['id'])
    assert f'Jugé déjà réalisé au cadrage, donc non lancé : {partie}' in service.dit_objectif(dernier)
    assert not service.suite_en_attente(dernier)
    criteres = releve(_bases(service, tmp_path))['criteres']
    assert criteres['Q-A'][0] == criteres['Q-G'][0] == VOIR and criteres['Q-B'][0] == PROUVE
    assert f'à relire : {partie}' in criteres['Q-A'][1] and partie in criteres['Q-G'][1]
    assert any(partie in e['message'] and 'non lancée' in e['message'] for r in runs for e in service.runs.events(r['id']))


def test_une_partie_nouvelle_est_dite_mais_jamais_lancee(objectif):
    chef = Chef(y={'method': ['route | ajouter | - | Reste à faire : Réécrire tout le projet']})
    service = objectif(chef, _relecteur())
    _accord(service)
    runs = _suivre(service)
    assert len(runs) == 3
    assert any('Hors de votre accord' in e['message'] and 'Réécrire tout' in e['message'] for e in service.runs.events(runs[2]['id']))


def test_sans_ia_disponible_la_suite_attend_et_le_dit_puis_abandonne_sur_un_vrai_defaut(objectif):
    chef = Chef()
    service = objectif(chef, _relecteur())
    premiere = _accord(service)
    service._active[premiere][0].join(60)

    def panne(*a, **k):
        raise AgentError('quota', 'Forfait épuisé', reset_at=time.time() + 600)
    service.reflect = panne
    service._cadrer_suite = panne
    service.enchainer()
    service._fil_suite.join(30)
    note = service.runs.run(premiere)['tools']['objectif']
    assert note['a'] > time.time() + 500 and 'cadrée de nouveau' in note['dit'] and not note.get('fin')
    assert service.enchainer() is None                    # pas avant l'heure

    def defaut(*a, **k):
        raise ValueError('réponse illisible')
    service._cadrer_suite = defaut
    for _ in range(3):
        if service.enchainer(now=time.time() + 1e7):
            service._fil_suite.join(30)
    assert service.runs.run(premiere)['tools']['objectif']['fin'] is True


def test_le_suivi_du_cadrage_suivant_accepte_la_fin_d_activite(monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace
    from ai_coordinator_gui.services.objectifs import ObjectifsMixin
    import reflection

    monkeypatch.setattr(reflection, "voeu_cadrage", lambda *a, **k: ("", 1))
    saved, events, reads = [], [], []
    run = {"id": "mission", "project_id": "projet", "root": "dossier", "spent": 0.0, "spent_unknown": ""}

    def current(run_id):
        reads.append(run_id)
        assert run_id == run["id"]
        return dict(run)

    class Service(ObjectifsMixin):
        def __init__(self):
            self._init_objectifs()
            self.store = SimpleNamespace(framings=lambda project_id: saved)
            self.runs = SimpleNamespace(run=current, event=lambda run_id, message: events.append(message))

        @contextmanager
        def _dossier_de(self, run):
            yield run["root"]

        def reflect(self, project_id, root, idea, **kwargs):
            self._dire_reflexion("lecture ordinaire")
            self._dire_reflexion(None)  # StreamFollower releases the current activity.
            self._dire_reflexion(reflection.SANS_AVANCEE + " : relais")
            saved.append({"idea": idea})

    service = Service()
    objectif = {"accord": "accord", "reste": ["test"], "total": 2, "demande": "test", "gratuit": ""}
    assert service._cadrer_suite(run, objectif) == saved[0]
    assert events == [reflection.SANS_AVANCEE + " : relais"]
    assert reads == [run["id"]]


def test_un_defaut_interne_de_cadrage_est_trace_et_borne():
    from types import SimpleNamespace
    from ai_coordinator_gui.services.objectifs import ObjectifsMixin, ESSAIS, ATTENTE_S

    objectif = {"reste": ["test"], "essais": 0}
    run = {"tools": {"objectif": objectif}}

    class Service(ObjectifsMixin):
        def __init__(self):
            self.runs = SimpleNamespace(run=lambda run_id: run)

        def _cadrer_suite(self, run, objectif):
            raise AttributeError("activite invalide")

        def _note_objectif(self, run_id, dit, **changes):
            objectif.update(changes, dit=dit)

    service = Service()
    for i in range(ESSAIS):
        service._suivante("mission")
        assert "AttributeError: activite invalide" in objectif["dit"]
        if i < ESSAIS - 1:
            assert objectif["a"] >= time.time() + ATTENTE_S - 1
    assert objectif["fin"] is True


def test_seules_les_parties_reellement_a_venir_sont_proposees():
    assert suites({'method': ['route | ajouter | - | Reste à faire : B', 'route | ajouter | ici | A', 'route | ajouter | - | C',
                              'regles | ajouter | - | R', 'route | ajouter | plus tard | D', 'route | terminer | M1 | E',
                              'route | ajouter | - | B']}) == ['B']
    assert suites({}) == []


def test_le_releve_de_demonstration_ne_prouve_que_ce_qui_est_enregistre(objectif, tmp_path):
    from qualification.demonstration import NON, PROUVE, VOIR, releve, texte
    chef = Chef()
    service = objectif(chef, _relecteur())
    premiere = _accord(service)
    service._active[premiere][0].join(60)
    etats = {c: e for c, (e, _) in releve(_bases(service, tmp_path))['criteres'].items()}
    assert etats['Q-A'] == etats['Q-B'] == etats['Q-C'] == NON       # une mission livrée sur trois ne prouve pas l'objectif
    runs = _suivre(service)
    trouve = releve(_bases(service, tmp_path))
    etats = {c: e for c, (e, _) in trouve['criteres'].items()}
    assert etats == {'Q-A': PROUVE, 'Q-B': PROUVE, 'Q-C': NON, 'Q-D': NON, 'Q-E': PROUVE, 'Q-F': NON, 'Q-G': PROUVE, 'Q-H': VOIR, 'Q-I': PROUVE}
    assert trouve['reel'] is False and 'SIMULATION' in texte(trouve)
    # Coupure, relais, contrôle par l'auteur et dépense : chacun change son critère, et lui seul.
    service.runs.event(runs[1]['id'], 'Application rouverte : la mission reprend seule, le travail terminé est conservé.')
    etape = service.runs.steps(runs[1]['id'])[-1]['id']
    for agent, issue in (('codex', 'quota'), ('ollama', 'ok')):
        service.runs.add_call(runs[1]['id'], etape, agent, '', 1, 1.0, 10, None, issue)
    service.runs.update_run(runs[2]['id'], spent=0.2, review=runs[2]['review'] | {'independent': False})
    etats = {c: e for c, (e, _) in releve(_bases(service, tmp_path))['criteres'].items()}
    assert (etats['Q-C'], etats['Q-D'], etats['Q-F']) == (PROUVE,) * 3 and (etats['Q-G'], etats['Q-I']) == (NON, NON)


# ------------------------------------------- deux fichiers de tests du même nom (constaté sur FICSIT AI)

SUITE_ENTIERE = TEST[:4]      # la forme que l'application écrit elle-même


@pytest.mark.parametrize('personnelle', [False, True])
def test_renommer_un_doublon_ne_casse_pas_la_commande_de_l_application(world, personnelle):
    """L'application lance à part le fichier en double ; la mission le renomme, ce qui est la bonne réparation."""
    (world.root / 'sous').mkdir()
    (world.root / 'sous' / 'test_calc.py').write_text('def test_sous():\n    assert True\n', encoding='utf-8')
    sh(world.root, 'add', '--', 'sous')
    sh(world.root, 'commit', '-m', 'doublon')

    def renomme(cwd, prompt):
        good(cwd, prompt)
        if (cwd / 'sous' / 'test_calc.py').exists():
            (cwd / 'sous' / 'test_calc.py').rename(cwd / 'sous' / 'test_sous.py')
    commandes = [[*SUITE_ENTIERE, '--ignore=sous/test_calc.py'], [*SUITE_ENTIERE, 'sous/test_calc.py']]
    chain, _ = world(Scripted('dev', build=renomme, plan=[step(0, ['calc.py', 'sous/test_calc.py', 'sous/test_sous.py'])]),
                     Scripted('relecteur'), prepare=False)
    run_id = chain.create(world.store.framings(world.project)[0]['id'], world.root, commandes,
                          {'commandes_personnelles': personnelle})
    chain.execute(run_id)
    run = world.runs.run(run_id)
    faits = [r for r in run['tests']['results'] if not r.get('tool')]
    if personnelle:       # la vôtre n'est jamais réécrite : son échec reste visible
        assert run['state'] != 'delivered' and [r['argv'] for r in faits][:2] == commandes
        return
    assert run['state'] == 'delivered', world.runs.events(run_id)
    assert [(r['argv'], r['status']) for r in faits] == [(SUITE_ENTIERE, 'passed')]
    assert '2 passed' in faits[0]['output']       # le fichier renommé est bien exécuté, pas oublié


def test_seul_un_fichier_absent_quitte_la_commande_separee(tmp_path):
    from orchestrator import _regrouped

    (tmp_path / 'test_b.py').touch()
    separees = [[*SUITE_ENTIERE, '--ignore=a/test_b.py', '--ignore=test_b.py'], [*SUITE_ENTIERE, 'a/test_b.py'], [*SUITE_ENTIERE, 'test_b.py']]
    assert _regrouped(tmp_path, separees) == [[*SUITE_ENTIERE, '--ignore=test_b.py'], [*SUITE_ENTIERE, 'test_b.py']]
    for autre in ([SUITE_ENTIERE], [[*SUITE_ENTIERE, 'a/test_b.py']], [SUITE_ENTIERE, ['npm', 'test']], []):
        assert _regrouped(tmp_path, autre) == autre


def test_une_couverture_absente_n_autorise_pas_la_suite_seule(objectif):
    chef = Chef(x={'requirements': ['Écrire x.py'], 'coverage': []})
    service = objectif(chef, _relecteur())
    premiere = _accord(service)
    assert len(_suivre(service, 4)) == 1
    assert 'cadrage' in service.dit_objectif(service.runs.run(premiere)).lower()
    assert service.store.framings(service.projet)[-1]['decision'] is None


def test_une_synthese_partielle_sans_lot_n_est_pas_declaree_realisee(objectif):
    chef = Chef(x={'lots': [], 'assumptions': ['Consolidation locale déterministe après découpage : synthèse inutilisable.']})
    service = objectif(chef, _relecteur())
    premiere = _accord(service)
    assert len(_suivre(service, 4)) == 1
    run = service.runs.run(premiere)
    assert 'cadrage est incomplet' in service.dit_objectif(run)
    assert not run['tools']['objectif'].get('deja')
    assert run['tools']['objectif']['reste'] == PARTIES


def test_le_releve_ne_prouve_pas_un_cadrage_non_enregistre_ni_un_cout_inconnu(objectif, tmp_path):
    from qualification.demonstration import NON, VOIR, releve, _controle
    service = objectif(Chef(), _relecteur())
    _accord(service)
    runs = _suivre(service)
    assert all(r['state'] == 'delivered' for r in runs)
    dossier = _bases(service, tmp_path)
    with sqlite3.connect(dossier / 'missions.db') as db:
        db.executemany('DELETE FROM framing_calls WHERE framing_id=?', [(r['framing_id'],) for r in runs[1:]])
        db.execute('UPDATE framing_calls SET cost=NULL WHERE framing_id=?', (runs[0]['framing_id'],))
    result = releve(dossier)
    assert result['criteres']['Q-E'][0] == NON
    assert result['criteres']['Q-I'][0] == VOIR
    run = {'head_sha': 'b', 'tests': '{"commit":"b","results":[{"status":"passed","code":0}]}', 'review': None}
    assert _controle(run) == 'contrôle final absent'


@pytest.mark.parametrize('dit,mur', [
    ("FileNotFoundError: [Errno 2] No such file or directory: 'passerelle.json'", False),
    ("ModuleNotFoundError: No module named 'absent'", False),
    ('npm error code ENOTFOUND', True),
    ('Error: getaddrinfo ENOTFOUND registry.npmjs.org', True),
    ('OSError: [WinError 10013] accès refusé', True),
])
def test_un_fichier_absent_n_est_pas_un_acces_refuse(dit, mur):
    from orchestrator import WALL

    assert bool(WALL.search(dit)) is mur


def test_un_fichier_deja_absent_avant_la_mission_n_arrete_pas_l_objectif(objectif, tmp_path):
    """Constaté sur FICSIT AI : un essai exige un dossier .venv, qu'aucune copie du projet ne contient."""
    chef = Chef()
    service = objectif(chef, _relecteur())
    (service.racine / 'test_poste.py').write_text("def test_poste():\n    open('absent/passerelle.json')\n", encoding='utf-8')
    sh(service.racine, 'add', '--', 'test_poste.py')
    sh(service.racine, 'commit', '-m', 'essai propre au poste')
    _accord(service)
    runs = _suivre(service)
    assert [r['state'] for r in runs] == ['delivered'] * 3, [service.runs.events(r['id']) for r in runs]
    faits = next(r for r in runs[0]['tests']['results'] if not r.get('tool'))
    assert faits['deja_avant'] == ['test_poste.py::test_poste'] and not faits.get('droits')
    from qualification.demonstration import NON, PROUVE, releve

    etat, preuve = releve(_bases(service, tmp_path))['criteres']['Q-G']
    assert etat == PROUVE and 'déjà en échec avant la mission : test_poste.py::test_poste' in preuve
    tests = runs[2]['tests']                      # le même échec, sans preuve qu'il est ancien, ne passe pas
    service.runs.update_run(runs[2]['id'], tests=tests | {'results': [t | {'origine_tests': {}} for t in tests['results']]})
    assert releve(_bases(service, tmp_path))['criteres']['Q-G'][0] == NON
    service.runs.update_run(runs[2]['id'], tests=tests | {'results': [t | {'comparaison_non_verifiee': True} for t in tests['results']]})
    assert releve(_bases(service, tmp_path))['criteres']['Q-G'][0] == NON
    service.runs.update_run(runs[2]['id'], tests=tests | {'results': [t | {'deja_avant': []} for t in tests['results']]})
    assert releve(_bases(service, tmp_path))['criteres']['Q-G'][0] == NON


def test_controle_auto_optin_suit_exactement_les_missions_annoncees(objectif):
    from agents import AgentStatus
    chef, reviewer = Chef(), _relecteur()
    chef.review = _bon
    reviewer.reads_quota = True  # the fake provider attests live quota without inference
    reviewer.state = AgentStatus("unavailable", "en attente")
    service = objectif(chef, reviewer)
    root, project = str(service.racine), service.projet
    before = sh(service.racine, "rev-parse", "HEAD")
    service._remember(project, [TEST])
    framing = service.reflect(project, root, "Objectif : calc, puis x, puis y")
    first = service.confirm(framing, project, root, service.suggestion(project, root)[0],
                            enchainer=True, controle_auto=True)
    service._active[first][0].join(60)
    original = service.runs.run(first)
    assert original["state"] == "delivered" and not original["review"]["independent"]
    assert service.auto_control_state(original) == "pending"
    assert service.enchainer() is None
    reviewer.state = AgentStatus("ready", "ok", paid_credits=False)
    service.pool._cache.clear()
    ticket = service.control_due()
    assert ticket and ticket.run_id == first
    assert service.enchainer() is None
    assert service.run_control(first, scheduled=ticket)
    for _ in range(10):
        service.resume_due()
        due = service.control_due()
        if due:
            service.run_control(due.run_id, scheduled=due)
        service.enchainer()
        if service._fil_suite is not None:
            service._fil_suite.join(60)
        for thread, _ in list(service._active.values()):
            thread.join(60)
    runs = sorted(service.runs.runs(), key=lambda r: r["created_at"])
    assert [r["state"] for r in runs] == ["delivered"] * 3
    grants = [r["tools"]["controle_auto"] for r in runs]
    assert [g["state"] for g in grants] == ["completed"] * 3
    assert all(g["scope"] == "objective" and g["origine"] == framing and g["agents"] == ["chef", "relecteur"] for g in grants)
    assert len({g["id"] for g in grants}) == 3
    assert reviewer.calls.count("review") == 3  # once per revision, no repeated advanced proof
    assert sh(service.racine, "rev-parse", "HEAD") == before
