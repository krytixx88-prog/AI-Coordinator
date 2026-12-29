"""Niveau de cadrage selon la demande, et qualification progressive des IA gratuites."""
import json

import pytest

from agents import ADVANCED, ECONOMY, STANDARD, Agent, AgentError, AgentPool, AgentStatus, Model, appliquer_voeu
from test_orchestrator import world
import reflection
from reflection import niveau_cadrage, niveau_voeu


@pytest.mark.parametrize('demande,niveau', [
    ('Ajoute la fonction tripler à calc.py avec son test.', ECONOMY),
    ('Ajoute un bouton pour exporter la liste des clients.', STANDARD),
    ('Corrige le paiement dans caisse.py.', ADVANCED),          # sensible
    ('Fais un audit du projet.', ADVANCED),                     # large
])
def test_le_niveau_suit_la_difficulte_et_le_risque(demande, niveau):
    assert niveau_cadrage(demande) == niveau


def test_une_reponse_ne_fait_que_relever_le_niveau():
    premiere = 'Ajoute la fonction tripler à calc.py.'
    assert niveau_cadrage('Oui, comme proposé.', premiere) == ECONOMY
    assert niveau_cadrage('Gère aussi le mot de passe.', premiere) == ADVANCED


def test_automatique_garde_une_preference_ecrite():
    assert appliquer_voeu('', 'Privilégie une IA gratuite.', 'pas_consigne') == 'preference'
    assert appliquer_voeu('exigence', 'Corrige add.', 'pas_consigne') == ''     # seul le sélecteur lève
    assert appliquer_voeu('', 'Uniquement des IA gratuites.', 'preference') == 'exigence'


@pytest.mark.parametrize('reussites,total,admis', [(10, 10, True), (8, 10, True), (7, 10, False), (9, 9, False)])
def test_une_ia_gratuite_se_qualifie_par_ses_reponses(tmp_path, monkeypatch, reussites, total, admis):
    pool = AgentPool(tmp_path / 'agents.json')
    agent = pool.agents['opencode']
    pool.set_enabled('opencode', True)
    nom = agent.variants(ECONOMY)[0][1].key.partition('/')[2]
    monkeypatch.setattr(pool, 'observed', lambda ident, write=None: {nom: (reussites, total, 5)} if ident == 'opencode' else {})
    assert (agent in pool.eligible(level=STANDARD)) is admis
    assert agent not in pool.eligible(level=ADVANCED)
    assert agent not in pool.eligible(level=STANDARD, write=True)


def demande_decomposee():
    return '\n'.join(
        f'- Ajoute la fonction calcul_{n} dans module_{n}.py.'
        for n in range(40))


class AgentEconomique(Agent):
    id, label = 'economique', 'IA économique simulée'
    models = (Model('compact', ECONOMY, '', '', '', ''),)
    can_write = False

    def __init__(self):
        self.calls = []
        self.parts = ()

    def status(self):
        return AgentStatus('ready', 'disponible')

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        self.calls.append(self.model)
        payload = {field: [] for field in schema['required']}
        payload.update(
            objective='Réaliser les éléments explicitement listés, sans ajouter de périmètre.',
            requirements=list(self.parts),
            acceptance=[f'La demande {n} est couverte par son étape.' for n, _ in enumerate(self.parts, 1)],
            lots=[f'Ajouter {part} dans une étape dédiée, vérifier le changement par un test ciblé et préserver les autres comportements.'
                  for part in self.parts],
            etapes=[f'{n} | standard | module_{n - 1}.py, tests/test_module_{n - 1}.py | -'
                    for n, _ in enumerate(self.parts, 1)],
            coverage=[f'{n} | lot {n}' for n, _ in enumerate(self.parts, 1)],
            proposal=['Traiter chaque élément séparément et vérifier sa couverture.'])
        return json.dumps(payload, ensure_ascii=False), payload, 0.0, {'model': 'compact'}


def agent_economique(tmp_path, *, preuve):
    agent = AgentEconomique()
    pool = AgentPool(tmp_path / 'agents.json', [agent])
    pool.set_enabled(agent.id, True)
    if preuve:
        pool.observed = lambda ident, write=None: (
            {'compact': (8, 10, 1)} if ident == agent.id and write in (None, False) else {})
    return pool


def test_une_demande_complexe_explicitement_decomposee_utilise_la_competence_prouvee(tmp_path, world):
    demande = demande_decomposee()
    assert len(demande) > 1500
    niveau = niveau_cadrage(demande)
    assert niveau == STANDARD
    assert niveau_voeu('exigence', demande) == niveau

    pool = agent_economique(tmp_path, preuve=True)
    agent = pool.agents['economique']
    agent.parts = tuple(line[2:] for line in demande.splitlines())
    etats = []
    framing_id, agent_id = reflection.reflect(
        world.store, world.project, world.root, demande, pool,
        choix_gratuit=(demande, 'exigence'), watch=etats.append)
    framing = world.store.framings(world.project)[0]
    assert framing_id == framing['id'] and agent_id == 'economique'
    assert len(framing['payload']['requirements']) == len(framing['payload']['lots']) == 40
    assert len(framing['payload']['etapes']) == 40
    assert world.store.missions(world.project) == []
    assert agent.calls == ['compact']
    assert len(etats) == 2 and etats[0].startswith('Décomposition locale')
    from orchestrator import framed_plan
    assert len(framed_plan(framing['payload'])) == 40


def test_une_demande_non_decomposable_ou_sans_competence_prouvee_attend(tmp_path):
    demande = 'Audite l’authentification dans auth.py.'
    assert niveau_cadrage(demande) == ADVANCED
    pool = agent_economique(tmp_path, preuve=True)
    with pytest.raises(AgentError) as error:
        pool.lead(level=niveau_cadrage(demande), gratuit='exigence')
    assert 'Aucune IA payante n’a été appelée' in str(error.value)
    assert pool.agents['economique'].calls == []


@pytest.mark.parametrize('demande', [
    'Travaille sur les éléments suivants :\n' + demande_decomposee(),
    demande_decomposee() + '\n- Audite l’authentification dans auth.py.',
    demande_decomposee() + '\nPoursuis avec les vérifications habituelles.',
    '\n'.join([*demande_decomposee().splitlines()[:-1], '- Ajoute la fonction calcul_0 dans module_0.py.']),
])
def test_une_liste_incomplete_sensible_ou_dupliquee_ne_qualifie_pas_la_demande(demande):
    assert niveau_cadrage(demande) == ADVANCED


def test_une_demande_decomposee_attend_si_le_niveau_courant_n_est_pas_prouve(tmp_path):
    pool = agent_economique(tmp_path, preuve=False)
    with pytest.raises(AgentError) as error:
        pool.lead(level=niveau_cadrage(demande_decomposee()), gratuit='exigence')
    assert 'niveau insuffisant' in str(error.value)
    assert 'Aucune IA payante n’a été appelée' in str(error.value)
    assert pool.agents['economique'].calls == []
