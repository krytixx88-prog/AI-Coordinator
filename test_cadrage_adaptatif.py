"""Niveau de cadrage selon la demande, et qualification progressive des IA gratuites."""
import pytest

from agents import ADVANCED, ECONOMY, STANDARD, AgentPool, appliquer_voeu
from reflection import niveau_cadrage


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
