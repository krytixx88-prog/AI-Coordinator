"""Avancer sans Claude ni Codex, et relayer une IA trop lente (Q-D, Q-E, S2c). IA simulées, Git et tests réels."""
import json
import time
from pathlib import Path

import pytest

from agents import ADVANCED, ECONOMY, STANDARD, WRITE, AgentError, AgentPool, AgentStatus
import orchestrator
from reflection import SANS_AVANCEE, relais_partie
from test_enchainement import Chef, _accord, _bases, _bon, _suivre, bureau, objectif  # noqa: F401
from test_orchestrator import Scripted, good

LOT = 'Dans calc.py, écrire le retour de add dans l’ordre naturel de ses deux paramètres, a puis b.'


def _gratuit(agent, niveau=ECONOMY):
    """La même IA simulée, gratuite et au niveau donné."""
    agent.subscription, agent.advanced = False, False
    agent.levels = lambda: [niveau]
    return agent


def _epuise(*agents, retour=5 * 86400):
    for agent in agents:
        agent.state = AgentStatus('quota', 'Forfait épuisé', reset_at=time.time() + retour)


def _mission(world, *agents, difficulte='simple'):
    chain, run_id = world(*agents, lots=(LOT,), etapes=[f'1 | {difficulte} | calc.py | -'])
    for agent in agents:
        chain.pool.set_enabled(agent.id, True)
    return chain, run_id


# ------------------------------------------------------- livrer, ou dire ce qui attend

def test_une_mission_simple_est_livree_sans_claude_ni_codex(world):
    claude, codex = Scripted('claude'), Scripted('codex')
    _epuise(claude, codex)
    auteur, relecteur = _gratuit(Scripted('petite', build=good)), _gratuit(Scripted('courante'), STANDARD)
    chain, run_id = _mission(world, claude, codex, auteur, relecteur)
    assert chain.execute(run_id) == 'delivered'
    assert world.runs.run(run_id)['review']['independent'] is True
    assert (auteur.calls, relecteur.calls, claude.calls, codex.calls) == (['write'], ['review'], [], [])


def test_un_travail_ecrit_sans_controleur_competent_attend_et_dit_pourquoi(world):
    claude = Scripted('claude')
    _epuise(claude)
    libre = _gratuit(Scripted('courante', build=good), STANDARD)
    chain, run_id = _mission(world, claude, libre, difficulte='standard')
    assert chain.execute(run_id) == 'suspended'
    dit = world.runs.run(run_id)['message']
    assert 'contrôle' in dit and 'niveau avancé' in dit and 'ses tests réussissent' in dit
    assert 'ni contrôlé ni livré' in dit
    assert 'courante : niveau insuffisant' in dit
    assert libre.calls == ['write']                    # jamais contrôlé par une IA sous le niveau requis


def test_une_etape_complexe_attend_sans_etre_confiee_a_une_ia_gratuite(world):
    claude = Scripted('claude')
    _epuise(claude)
    libre = _gratuit(Scripted('courante', build=good), STANDARD)
    chain, run_id = _mission(world, claude, libre, difficulte='complex')
    assert chain.execute(run_id) == 'suspended'
    run = world.runs.run(run_id)
    assert 'En attente : étape' in run['message'] and 'contrôlé' not in run['message']
    assert libre.calls == [] and run['resume_at'] > time.time() + 4 * 86400


# ------------------------------------------------------- cadrage sans IA avancée

@pytest.mark.parametrize('partie,idee,attendu', [
    ('Écrire x.py', 'Écrire x.py, puis y.py', True),
    ('Refondre toute l’architecture', 'Objectif', False),
    ('Corriger la documentation dans TASKS.md', 'Objectif', True),
    ('Corriger la documentation', 'Objectif', False),
    ('Réécrire toute la documentation, TASKS.md compris', 'Objectif', False),
    ('Écrire x.py', 'Renforcer la sécurité, puis écrire x.py', False),       # l’objectif entier est sensible
    ('Écrire x.py ' + 'et encore ' * 200, 'Objectif', False),
])
def test_seule_une_partie_ordinaire_d_un_objectif_sur_se_cadre_au_niveau_courant(tmp_path, partie, idee, attendu):
    petite, courante = _gratuit(Scripted('petite')), _gratuit(Scripted('courante'), STANDARD)
    pool = AgentPool(tmp_path / 'agents.json', [petite, courante])
    for agent in (petite, courante):
        pool.set_enabled(agent.id, True)
    relais = relais_partie(pool, partie, idee)
    assert (relais.agent is courante if attendu else relais is None)
    assert relais_partie(pool, partie, idee, exclude=('courante',)) is None     # jamais sous le niveau courant


def test_l_objectif_continue_quand_les_ia_avancees_s_epuisent_apres_la_premiere_mission(objectif):  # noqa: F811
    chef, gratuite = Chef(), Chef()
    chef.reponses = gratuite.reponses = {
        nom: {'lots': [f'Écrire {nom}.py avec une fonction add qui additionne ses deux paramètres et rend leur somme.'],
              'etapes': [f'1 | simple | {nom}.py | -']} for nom in 'xy'}
    gratuite.id = gratuite.label = 'courante'
    _gratuit(gratuite, STANDARD)
    petite = _gratuit(Chef())
    petite.id = petite.label = 'petite'
    service = objectif(chef, Scripted('relecteur', review=_bon), petite, gratuite)
    gratuite.review = _bon
    premiere = _accord(service, 'Améliorer le projet : calc, puis x, puis y')
    service._active[premiere][0].join(60)
    assert service.runs.run(premiere)['state'] == 'delivered'
    _epuise(*(a for a in service.pool.agents.values() if a.id in ('chef', 'relecteur')))
    service.pool._cache.clear()
    avant = list(chef.calls)
    runs = _suivre(service)
    assert [r['state'] for r in runs] == ['delivered'] * 3, [service.runs.events(r['id']) for r in runs]
    assert chef.calls == avant and gratuite.calls.count('frame') == 2
    assert any(SANS_AVANCEE in e['message'] for e in service.runs.events(premiere))


def test_les_demandes_de_la_demonstration_ne_bloquent_pas_la_suite_sans_ia_avancee(tmp_path):
    """Un mot sensible dans ces textes ferait attendre chaque mission suivante."""
    texte = (Path(__file__).parents[1] / 'docs/DEMONSTRATION_AUTONOMIE.md').read_text(encoding='utf-8')
    demandes = [ligne[2:] for ligne in texte.splitlines() if ligne.startswith('> ')]
    courante = _gratuit(Scripted('courante'), STANDARD)
    pool = AgentPool(tmp_path / 'agents.json', [courante])
    pool.set_enabled('courante', True)
    assert len(demandes) == 2
    assert all(relais_partie(pool, 'Corriger la documentation dans TASKS.md', d) for d in demandes)


def test_une_demande_neuve_et_large_attend_toujours_une_ia_avancee(objectif):  # noqa: F811
    chef = Chef()
    _epuise(chef)
    gratuite = _gratuit(Scripted('courante'), STANDARD)
    service = objectif(chef, gratuite)
    with pytest.raises(AgentError):
        service.reflect(service.projet, str(service.racine), 'Améliorer toute l’architecture du projet')
    assert gratuite.calls == []


def test_le_cadrage_sait_ce_que_l_absence_d_ia_avancee_change(objectif):  # noqa: F811
    chef, gratuite = Scripted('chef'), _gratuit(Scripted('petite'))
    service = objectif(chef, gratuite)
    faits = lambda: service.action_facts(service.projet, str(service.racine), 'Corrige add dans calc.py')
    assert 'IA avancées' not in faits() and 'IA gratuites autorisées' not in faits()
    _epuise(chef)
    service.pool._cache.clear()
    assert 'N’abaisse jamais la difficulté' in faits()['IA avancées'] and 'petite' in faits()['IA gratuites autorisées']
    service.pool.set_enabled('petite', False)
    assert 'IA avancées' not in faits()                # personne ne peut écrire entre-temps : rien à découper autrement


# ------------------------------------------------------- retour plus tôt que la date gardée

class Forfait(Scripted):
    """Refuse une fois en annonçant un retour lointain ; son état est ensuite relu, et compté."""
    def __init__(self, ident, lisible):
        super().__init__(ident, build=self._refuse)
        self.reads_quota, self.lectures, self.refus = lisible, [], [1]      # listes : partagées par les copies du moteur

    def _refuse(self, cwd, prompt):
        if self.refus:
            self.refus.clear()
            raise AgentError('quota', 'Forfait épuisé', reset_at=time.time() + 5 * 86400)
        good(cwd, prompt)

    def status(self):
        self.lectures.append(time.time())
        return self.state


def _en_attente(world, lisible):
    from test_reliability import service

    dev = Forfait('dev', lisible)
    chain, run_id = _mission(world, dev, difficulte='complex')
    assert chain.execute(run_id) == 'suspended'
    dev.lectures.clear()
    return dev, service(world, chain), run_id


def test_un_forfait_lisible_revenu_plus_tot_relance_la_mission_sans_geste(world):
    dev, desk, run_id = _en_attente(world, True)
    dev.state = AgentStatus('quota', 'Forfait épuisé', reset_at=time.time() + 5 * 86400)
    assert desk.resume_due() == [] and len(dev.lectures) == 1
    dev.state = AgentStatus('ready', 'ok')
    assert desk.resume_due() == []                                           # pas relu chaque minute
    assert desk.resume_due(now=time.time() + desk.REVOIR_S + 1) == [run_id]
    desk._active[run_id][0].join(60)
    assert world.runs.run(run_id)['state'] == 'delivered'


def test_un_etat_qui_ne_lit_pas_le_forfait_ne_relance_rien_mais_reprendre_le_relit(world):
    dev, desk, run_id = _en_attente(world, False)
    assert desk.resume_due() == [] and not dev.lectures                      # « prêt » y voudrait dire « inconnu »
    desk.start(run_id)
    desk._active[run_id][0].join(60)
    assert dev.lectures and world.runs.run(run_id)['state'] == 'delivered'


def test_apres_des_reponses_inutilisables_une_ia_absente_qui_revient_relance_la_mission(world):
    from test_reliability import service

    def inutilisable(cwd, prompt):
        raise AgentError('failed', 'réponse inutilisable')
    fautive, absente = Scripted('fautive', build=inutilisable), Scripted('absente', build=good)
    absente.state = AgentStatus('unavailable', 'Service en panne')
    chain, run_id = _mission(world, fautive, absente, difficulte='complex')
    desk = service(world, chain)
    assert chain.execute(run_id) == 'suspended'
    assert desk.resume_due(now=time.time() + 120) == [run_id]                # le seul nouvel essai de la fautive
    desk._active[run_id][0].join(60)
    ecrits = fautive.calls.count('write')
    attente = world.runs.run(run_id)['waiting']
    assert attente['exclude'] == ['fautive'] and attente['level'] == ADVANCED
    plus_tard = time.time() + 86400
    assert desk.resume_due(now=plus_tard) == [] and fautive.calls.count('write') == ecrits      # jamais relancée pour elle seule
    absente.state = AgentStatus('ready', 'ok')
    chain.pool._cache.clear()
    assert desk.resume_due(now=plus_tard) == [run_id]
    desk._active[run_id][0].join(60)
    assert absente.calls.count('write') == 1


# ------------------------------------------------------- lenteur

def _durees(pool, agent, *secondes, write=True):
    for duree in secondes:
        pool.record(agent.key, write=write, duration_s=duree)


class Lente(Scripted):
    """Travaille sans finir quand un délai lui est donné ; finit si on lui laisse tout son temps."""
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.delais = []           # partagé par les copies que fait le moteur

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        if mode == WRITE:
            self.delais.append(timeout)
            if timeout < orchestrator.CALL_S:
                (Path(cwd) / 'calc.py').write_text('# début du travail lent\n', encoding='utf-8')
                time.sleep(timeout + 0.05)
                raise AgentError('timeout', f'Aucune réponse en {timeout:.0f} s.')
        return super()._run(prompt, cwd, mode, schema, timeout, cancel)


@pytest.fixture
def presse(monkeypatch):
    monkeypatch.setattr(AgentPool, 'SLOW_MIN_S', 0.05)


def _lente(world, *autres, durees=(0.02,) * 5, **plus):
    lente = Lente('lente', build=good)
    chain, run_id = _mission(world, lente, *autres, **plus)
    chain.pool.set_coordinator('lente')
    _durees(chain.pool, lente, *durees)
    return lente, chain, run_id


def test_une_ia_trop_lente_est_relayee_avec_son_travail(world, presse):
    recu = []
    autre = Scripted('autre', build=lambda cwd, prompt: recu.append(prompt) or good(cwd, prompt))
    lente, chain, run_id = _lente(world, autre, Scripted('relecteur'), difficulte='complex')
    assert chain.execute(run_id) == 'delivered'
    assert lente.delais == [0.05] and len(recu) == 1
    assert 'début du travail lent' in recu[0]
    dits = ' '.join(e['message'] for e in world.runs.events(run_id))
    assert 'Plus lente que d’habitude' in dits and 'Relais de lente à autre' in dits
    assert chain.pool.status('lente').ready            # lente n’est pas en panne


def test_la_lente_reprend_si_son_relais_echoue_et_le_delai_ne_s_applique_plus(world, presse):
    def panne(cwd, prompt):
        raise AgentError('quota', 'Forfait épuisé')
    lente, chain, run_id = _lente(world, Scripted('autre', build=panne), difficulte='complex')
    chain.execute(run_id)
    assert lente.delais == [0.05, orchestrator.CALL_S]
    developpement = next(s for s in world.runs.steps(run_id) if s['lot'] == 0)
    assert developpement['state'] == 'completed' and developpement['agent'] == 'lente'


def test_deux_echecs_ne_tournent_pas_en_boucle(world, presse):
    def panne(cwd, prompt):
        raise AgentError('quota', 'Forfait épuisé')
    lente, chain, run_id = _lente(world, Scripted('autre', build=panne), difficulte='complex')
    lente.build = panne
    assert chain.execute(run_id) == 'suspended'
    assert lente.delais == [0.05, orchestrator.CALL_S]


@pytest.mark.parametrize('cas', ['seule', 'peu_mesuree', 'relais_trop_faible', 'relais_en_echec'])
def test_sans_relais_sur_ou_sans_mesure_elle_garde_tout_son_temps(world, presse, cas):
    autre = _gratuit(Scripted('autre', build=good), STANDARD) if cas == 'relais_trop_faible' else Scripted('autre', build=good)
    lente, chain, run_id = _lente(world, *(() if cas == 'seule' else (autre,)), difficulte='complex',
                                  durees=(0.02,) * (4 if cas == 'peu_mesuree' else 5))
    if cas == 'relais_en_echec':
        for _ in range(2):
            chain.pool.record(autre.key, write=True, error=AgentError('invalid', 'x'))
    chain.execute(run_id)
    assert lente.delais[0] == orchestrator.CALL_S


def test_ni_la_gratuite_demandee_ni_l_independance_ne_cedent_a_la_vitesse(tmp_path, world, presse):
    libre, payante = Scripted('libre'), Scripted('payante')
    libre.subscription = False
    chain, _ = _mission(world, libre, payante)
    _durees(chain.pool, libre, *(0.02,) * 5)
    mesure = lambda voeu='', avoid=(): chain._patience(libre, True, voeu, ADVANCED, {}, avoid, ())
    assert mesure() is not None
    assert mesure('preference') is None and mesure(avoid=('payante',)) is None


def test_la_reference_est_le_plus_long_succes_recent_et_jamais_moins_de_cinq_minutes(tmp_path):
    agent = Scripted('a')
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    _durees(pool, agent, 10, 20, 30, 40)
    assert pool.patience(agent, write=True) is None
    _durees(pool, agent, 50)
    assert pool.patience(agent, write=True) == (300.0, 50)
    _durees(pool, agent, 400)
    assert pool.patience(agent, write=True) == (800, 400) and pool.patience(agent, write=False) is None
    rows = json.loads((tmp_path / 'resultats-agents.json').read_text(encoding='utf-8'))
    for row in rows['a:write']:
        row['at'] = 0
    (tmp_path / 'resultats-agents.json').write_text(json.dumps(rows), encoding='utf-8')
    assert pool.patience(agent, write=True) is None


# ------------------------------------------------------- la démonstration entière, en une fois

@pytest.mark.parametrize('ordre', ['guide', 'deux pannes ensemble'])
def test_le_scenario_complet_de_la_demonstration_prouve_chaque_critere_ensemble(objectif, tmp_path, ordre):  # noqa: F811
    """Une demande, trois missions, l'ordre des incidents du guide : fermeture et panne d'Ollama pendant la deuxième,
    Claude et Codex absents pendant la troisième. Les deux pannes ensemble ne laissent personne pour contrôler."""
    from qualification.demonstration import NON, PROUVE, VOIR, releve

    service, incidents = None, []
    lots = {nom: {'lots': [f'Écrire {nom}.py avec une fonction add qui additionne ses deux paramètres et rend leur somme.'],
                  'etapes': [f'1 | simple | {nom}.py | -']} for nom in 'xy'}

    def ia(nom, niveau=None):
        agent = Chef(**lots)
        agent.id = agent.label = nom
        agent.review = _bon
        return agent if niveau is None else _gratuit(agent, niveau)

    def se_ferme_puis_tombe(cwd, prompt):
        incidents.append(len(incidents))
        if len(incidents) == 1:
            for _, control in service._active.values():
                control.suspend(closing=True)
            raise AgentError('cancelled', 'fermeture')
        if len(incidents) == 2:
            raise AgentError('unavailable', 'Ollama ne répond pas')
        ollama._ecrire(cwd, prompt)
    claude, codex, opencode, ollama = ia('claude'), ia('codex'), ia('opencode', STANDARD), ia('ollama', ECONOMY)
    ollama.build = se_ferme_puis_tombe
    tous = (claude, codex, opencode, ollama)

    def absents():
        _epuise(claude, codex)
        service.pool._cache.clear()
    service = objectif(*tous)
    premiere = _accord(service, 'Améliorer le projet : calc, puis x, puis y')
    service._active[premiere][0].join(60)
    if ordre != 'guide':
        absents()
    _suivre(service, 1)
    assert len(incidents) == 1
    service = objectif(*tous)                           # l'application est rouverte
    _suivre(service, 1)
    if ordre == 'guide':
        absents()
    runs = _suivre(service)
    dit = [[e['message'] for e in service.runs.events(r['id'])] for r in runs]
    record = releve(_bases(service, tmp_path))
    from qualification.demonstration import texte
    assert record['reel'] is None and 'réelle ou simulée' in texte(record)
    criteres = record['criteres']
    if ordre != 'guide':
        assert criteres['Q-G'][0] == NON, (criteres, dit)
        return
    assert [r['state'] for r in runs] == ['delivered'] * 3, dit
    assert {c: e for c, (e, _) in criteres.items()} == dict.fromkeys(
        ('Q-A', 'Q-B', 'Q-C', 'Q-D', 'Q-E', 'Q-F', 'Q-G', 'Q-I'), PROUVE) | {'Q-H': VOIR}, (criteres, dit)
