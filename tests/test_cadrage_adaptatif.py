"""Niveau de cadrage selon la demande, et qualification progressive des IA gratuites."""
import json
import re

import pytest

from agents import ADVANCED, ECONOMY, STANDARD, Agent, AgentError, AgentPool, AgentStatus, Model, appliquer_voeu
from test_orchestrator import sh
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
    assert niveau_cadrage('Ajoute aussi un écran de configuration.', premiere) == STANDARD
    assert niveau_cadrage('OK', premiere) == ECONOMY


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


class AgentDocumentaire(AgentEconomique):
    local = True

    def __init__(self):
        super().__init__()
        self.operations = []
        self.covered = []

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        required = set(schema['required'])
        self.calls.append(self.model)
        if 'elements' in required:
            self.operations.append('classement-documentaire')
            data = json.loads(prompt.rsplit('--- DONNÉES ---\n', 1)[1])
            rows = re.findall(r'(?m)^R(\d+)\s+(.+)$', data['enonces'])
            payload = {
                'elements': [{'ref': f'@x{n}', 'phase': 'exigences', 'texte': text, 'ids': f'R{n}'}
                             for n, text in rows],
                'rattachees': [], 'exclues': [], 'contradictions': []}
        else:
            self.operations.append('consolidation-cadrage')
            data = json.loads(prompt.rsplit('--- DONNÉES ---\n', 1)[1])
            self.covered[:] = [part for part in self.parts
                               if part in data.get('releve', '') + data.get('project_method', '')]
            payload = {field: [] for field in required}
            payload.update(
                objective='Reprendre les faits documentés sans engager de mission.',
                requirements=self.covered,
                acceptance=['Chaque énoncé extrait reste rattaché à sa source.'],
                lots=[], sources=list(data['sources']))
        return json.dumps(payload, ensure_ascii=False), payload, 0.0, {'model': 'compact'}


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


@pytest.mark.parametrize("politique", ["exigence", "pas_consigne"])
def test_reprise_documentaire_libre_fractionne_et_consolide_avec_une_ia_economique(tmp_path, world, politique):
    from ai_coordinator_gui.services.coordination import CoordinationService
    from agents import load_kept
    from workspace import RESUME, request

    expected = [
        'Le produit conserve les données du projet.',
        'Chaque décision cite son document source.',
        'Les étapes de reprise restent indépendantes.',
        'Le contrôle distingue réalisé et restant.',
        'Le chantier documentaire reste à reprendre.',
    ]
    classified = expected[:3]
    documents = {
        'docs/CAHIER_DES_CHARGES.md': '# Exigences\n\n- ' + expected[0] + '\n- ' + expected[1] + '\n',
        'docs/ARCHITECTURE.md': '# Architecture\n\n- ' + expected[2] + '\n',
        'docs/ROADMAP.md': '# Suite\n\n- ' + expected[3] + '\n',
        'TASKS.md': '# Suivi\n\n- ' + expected[4] + '\n',
    }
    for path, text in documents.items():
        target = world.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding='utf-8')
    sh(world.root, 'add', '--', *documents)
    sh(world.root, 'commit', '-m', 'seed documentary recovery test')

    idea = request(RESUME)
    assert niveau_cadrage(idea) == ADVANCED
    assert niveau_voeu('exigence', idea) == ADVANCED
    agent = AgentDocumentaire()
    agent.parts = tuple(expected)
    service = CoordinationService(world.store, tmp_path / 'coordination', agents=[agent])
    service.essai_avant = False
    service.pool.set_enabled(agent.id, True)
    service.pool.observed = lambda ident, write=None: (
        {'compact': (8, 10, 1)} if ident == agent.id and write in (None, False) else {})

    framing_id = service.reflect(
        world.project, str(world.root), idea, choix_gratuit=(idea, politique))

    framing = next(row for row in world.store.framings(world.project) if row['id'] == framing_id)
    registre = load_kept(service._registre_path(world.project, framing_id))
    assert {row['texte'] for row in registre.values()} == set(classified)
    assert all(any(text in line for line in framing['payload']['method']) for text in classified)
    assert set(framing['payload']['requirements']) == set(expected)
    assert set(agent.covered) == set(expected)
    assert framing['payload']['lots'] == []
    assert world.store.missions(world.project) == []
    assert agent.operations == ['classement-documentaire', 'consolidation-cadrage']
    assert agent.calls == ['compact', 'compact']


@pytest.mark.parametrize("politique", ["exigence", "pas_consigne"])
def test_reprise_documentaire_sensible_refuse_la_consolidation_economique(tmp_path, world, politique):
    from ai_coordinator_gui.services.coordination import CoordinationService
    from workspace import RESUME, request

    path = 'docs/CAHIER_DES_CHARGES.md'
    target = world.root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('# Sécurité\n\n- Le secret d’authentification ne doit jamais être exposé.\n', encoding='utf-8')
    sh(world.root, 'add', '--', path)
    sh(world.root, 'commit', '-m', 'seed sensitive documentary recovery test')

    idea = request(RESUME)
    agent = AgentDocumentaire()
    service = CoordinationService(world.store, tmp_path / 'coordination', agents=[agent])
    service.essai_avant = False
    service.pool.set_enabled(agent.id, True)
    service.pool.observed = lambda ident, write=None: (
        {'compact': (8, 10, 1)} if ident == agent.id and write in (None, False) else {})

    with pytest.raises(AgentError, match='Aucune IA payante|Aucun coordinateur avancé'):
        service.reflect(world.project, str(world.root), idea, choix_gratuit=(idea, politique))

    assert 'consolidation-cadrage' not in agent.operations
    assert all(call == 'compact' for call in agent.calls)
    assert world.store.missions(world.project) == []


def test_une_preuve_sensible_hors_releve_interdit_la_consolidation_economique(tmp_path, world):
    from workspace import RESUME, request

    demande = request(RESUME)
    rules = world.root / 'AGENTS.md'
    rules.write_text('Ne jamais exposer un secret.', encoding='utf-8')
    sh(world.root, 'add', '--', 'AGENTS.md')
    sh(world.root, 'commit', '-m', 'seed sensitive framing source test')
    pool = agent_economique(tmp_path, preuve=True)
    with pytest.raises(ValueError, match='opération documentaire sensible'):
        reflection.reflect(
            world.store, world.project, world.root, demande, pool,
            choix_gratuit=(demande, 'exigence'),
            method={'text': '', 'releve': {'R1': {'section': '', 'texte': 'Élément ordinaire.'}}},
            niveau_operation=STANDARD)
    assert pool.agents['economique'].calls == []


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


@pytest.mark.parametrize("confirmation", ["OK", "OK go", "Oui, comme proposé."])
def test_le_niveau_garde_toute_la_filiation(confirmation):
    from types import SimpleNamespace
    first = "Ajoute la fonction tripler à calc.py."
    second = "Ajoute aussi un écran de configuration."
    rows = [dict(id="f1", idea=first, parent_id=None, reason="", gratuit=""),
            dict(id="f2", idea=second, parent_id="f1", reason="", gratuit="")]
    store = SimpleNamespace(framings=lambda _: rows)
    assert reflection.voeu_cadrage(store, "p", first)[1] == ECONOMY
    assert reflection.voeu_cadrage(store, "p", second, "f1")[1] == STANDARD
    assert reflection.voeu_cadrage(store, "p", confirmation, "f2")[1] == STANDARD
    assert reflection.voeu_cadrage(store, "p", "OK, gère aussi le mot de passe.", "f2")[1] == ADVANCED
    rows[0]["reason"] = "Gère aussi le mot de passe."
    assert reflection.voeu_cadrage(store, "p", confirmation, "f2")[1] == ADVANCED


@pytest.mark.parametrize('where', ['survey_tail', 'source_tail', 'unreadable'])
def test_economic_documentary_consolidation_never_uses_truncated_safety_proof(tmp_path, world, where):
    from framing_sources import relever
    from workspace import RESUME, request
    original = '# Suivi\n- Travail ordinaire.\n'
    docs = {'TASKS.md': original.encode('utf-8')}
    if where == 'survey_tail':
        docs['TASKS.md'] = ('# Suivi\n- ' + 'Travail ordinaire. ' * 45 +
                            'Ne jamais exposer le secret.').encode('utf-8')
    elif where == 'source_tail':
        docs['README.md'] = ('Documentation ordinaire. ' * 3000 +
                             'Ne jamais exposer le secret.').encode('utf-8')
    else:
        docs['SPEC.md'] = b'\x00\xff'
    for name, data in docs.items():
        (world.root / name).write_bytes(data)
    sh(world.root, 'add', '--', *docs)
    sh(world.root, 'commit', '-m', 'safety proof beyond displayed budget')
    survey = relever(world.root)
    assert not any('secret' in e['texte'] for e in survey['elements'].values())
    method = {'text': 'Référentiel ordinaire', 'items': [], 'releve': survey['elements'],
              'releve_documents': survey['documents'], 'releve_revision': survey['revision']}
    idea = request(RESUME)
    pool = agent_economique(tmp_path, preuve=True)
    with pytest.raises(reflection.SensitiveDocument, match='opération documentaire'):
        reflection.reflect(world.store, world.project, world.root, idea, pool,
                           choix_gratuit=(idea, 'exigence'), method=method, niveau_operation=STANDARD)
    assert pool.agents['economique'].calls == []
    assert not world.store.framings(world.project)
