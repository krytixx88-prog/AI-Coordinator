"""D65 : corriger une proposition garde les fondations d'une nouvelle demande, sans repayer la lecture déjà faite."""
import json

import pytest

from agents import AgentError
from ai_coordinator_gui.services.coordination import CoordinationService
from coordinator import Store
from test_orchestrator import Scripted, sh
from workspace import RESUME, request

REPRISE = request(RESUME)
REGLES = '# Exigences\n\n- La passerelle reste sur 127.0.0.1.\n- Un tapis fait 42 m au plus.\n'


def donnees(prompt):
    return json.loads(prompt.split('--- DONNÉES ---\n')[1])


class Bureau:
    """Un vrai service, un vrai dépôt Git et une IA simulée qui compte ce qu'on lui demande."""

    def __init__(self, world, **documents):
        self.world, self.store, self.lus, self.demandes, self.panne = world, world.store, [], [], None
        self.ecrire(**documents)
        self.projet, self.root = self.store.add_project('Q', 'repo'), str(world.root)
        self.ouvrir()

    def ouvrir(self):
        self.desk = CoordinationService(self.store, self.world.tmp / 'donnees', [Scripted('chef', frame=self.repondre)])

    def ecrire(self, **documents):
        for nom, contenu in documents.items():
            (self.world.root / f'{nom}.md').write_text(contenu, encoding='utf-8')
            sh(self.world.root, 'add', '--', f'{nom}.md')
        sh(self.world.root, 'commit', '-m', 'docs')

    def repondre(self, cwd, prompt):
        if '"enonces"' in prompt:
            texte = donnees(prompt)['enonces']
            self.lus.append(texte)
            ids = ', '.join(ligne.split()[0] for ligne in texte.splitlines() if ligne.strip() and not ligne.startswith('=='))
            return {'elements': [{'ref': '@x', 'phase': 'exigences', 'texte': 'Règles du site', 'ids': ids}],
                    'rattachees': [], 'exclues': [], 'contradictions': []}
        if self.panne:
            raise self.panne
        self.demandes.append(donnees(prompt))
        lignes = [f'route | ajouter | {ident} | {texte}' for ident, texte in (
            ligne.split(' ', 1) for ligne in self.demandes[-1].get('releve', '').splitlines() if ligne.startswith('R'))
            if not texte.startswith('#')]
        return {f: [] for f in Store.FRAMING_FIELDS + Store.OPTIONAL_FRAMING_FIELDS} | {
            'objective': 'x', 'acceptance': ['a'], 'method': lignes}

    def demander(self, demande=REPRISE, parent=None):
        return self.desk.reflect(self.projet, self.root, demande, parent)

    def decider(self, ident, decision, raison='ok'):
        self.store.decide_framing(ident, decision, 'U', raison)

    def corriger(self, ident, message, demande=REPRISE):
        self.decider(ident, 'correction', message)
        return self.demander(demande, ident)

    def contenu(self, ident):
        return next(f['payload'] for f in self.store.framings(self.projet) if f['id'] == ident)

    def registre(self, ident):
        return json.loads(self.desk._registre_path(self.projet, ident).read_text(encoding='utf-8'))

    def couverture(self):
        vu = self.desk._couverture(self.projet, self.desk.method(self.projet)['items'], self.root, True)['exigences']
        return vu['total'], vu['gardes'], vu['non_lus']


@pytest.fixture
def bureau(world):
    return Bureau(world, TASKS='# Suivi\n- chantier-temoin\n', EXIGENCES=REGLES)


def test_une_correction_garde_les_memes_fondations_sans_les_relire(bureau):
    premier = bureau.demander()
    assert len(bureau.lus) == 1
    second = bureau.corriger(premier, 'Le chantier est urgent.')
    bureau.ouvrir()                                            # l'application a été fermée entre-temps
    troisieme = bureau.corriger(second, 'Et il passe avant le reste.')
    assert len(bureau.lus) == 1                                # aucune lecture repayée
    assert [set(bureau.registre(i)) for i in (second, troisieme)] == [set(bureau.registre(premier))] * 2
    assert bureau.contenu(troisieme)['method'] == bureau.contenu(premier)['method']
    assert all('chantier-temoin' in d['releve'] and 'Règles du site' in d['project_method'] for d in bureau.demandes)
    assert bureau.demandes[-1]['conversation'] == [REPRISE, 'Le chantier est urgent.', 'Et il passe avant le reste.']
    assert any('reprise de la proposition que vous corrigez' in n for n in bureau.contenu(troisieme)['assumptions'])
    assert not any('reprise de la proposition' in n for n in bureau.contenu(premier)['assumptions'])
    bureau.decider(troisieme, 'approved')
    assert bureau.couverture() == (2, 2, 0)
    assert bureau.demander() == troisieme and len(bureau.demandes) == 3        # rien à refaire ensuite


def test_un_document_modifie_avant_la_correction_est_relu(bureau):
    premier = bureau.demander()
    bureau.ecrire(EXIGENCES=REGLES.replace('42 m', '40 m'))
    second = bureau.corriger(premier, 'Le chantier est urgent.')
    assert len(bureau.lus) == 2 and '40 m' in bureau.lus[1]
    textes = [d['texte'] for d in bureau.registre(second).values()]
    assert any('40 m' in t for t in textes) and not any('42 m' in t for t in textes)
    assert not any('reprise de la proposition' in n for n in bureau.contenu(second)['assumptions'])
    bureau.decider(second, 'approved')
    assert bureau.couverture() == (2, 2, 0)


def test_un_document_renomme_ou_supprime_avant_la_correction_suit_le_projet(bureau):
    bureau.ecrire(DECISIONS='# Décisions\n\n- Le port reste fermé.\n')
    premier = bureau.demander()
    sh(bureau.world.root, 'mv', 'EXIGENCES.md', 'CAHIER_DES_CHARGES.md')
    sh(bureau.world.root, 'rm', '-q', 'DECISIONS.md')
    sh(bureau.world.root, 'commit', '-m', 'docs')
    second = bureau.corriger(premier, 'Le chantier est urgent.')
    assert {d['source'] for d in bureau.registre(second).values()} == {'CAHIER_DES_CHARGES.md'}
    bureau.decider(second, 'approved')
    assert bureau.couverture() == (2, 2, 0)


def test_une_correction_interrompue_reprend_sans_relire(bureau):
    premier = bureau.demander()
    bureau.panne = AgentError('quota', 'Forfait épuisé')
    with pytest.raises(AgentError):
        bureau.corriger(premier, 'Le chantier est urgent.')
    bureau.panne = None
    bureau.ouvrir()
    second = bureau.demander(parent=premier)
    assert len(bureau.lus) == 1 and set(bureau.registre(second)) == set(bureau.registre(premier))


@pytest.mark.parametrize('contenu', ['{coupé', '{"cadrage": "autre", "lots": {"a": {}}}', '{"lots": []}'])
def test_une_lecture_gardee_inutilisable_est_refaite(bureau, contenu):
    premier = bureau.demander()
    (bureau.desk._registre_path(bureau.projet, premier).parent / 'lecture-proposee.json').write_text(contenu, encoding='utf-8')
    second = bureau.corriger(premier, 'Le chantier est urgent.')
    assert len(bureau.lus) == 2 and set(bureau.registre(second)) == set(bureau.registre(premier))


def test_une_proposition_refusee_ne_prete_pas_sa_lecture(bureau):
    bureau.decider(bureau.demander(), 'rejected', 'non')
    bureau.demander()
    assert len(bureau.lus) == 2


def test_une_correction_est_toujours_lue_meme_quand_seules_des_exigences_sont_nouvelles(bureau):
    """Une autre reprise validée entre-temps ne fait pas répondre à la correction par une proposition toute faite."""
    attente = bureau.demander()
    bureau.ecrire(TASKS='# Suivi\n- chantier-temoin\n- autre-chantier\n')
    bureau.decider(bureau.demander(), 'approved')
    bureau.ecrire(EXIGENCES=REGLES + '- Le port reste fermé.\n')
    appels = len(bureau.demandes)
    bureau.corriger(attente, 'Le chantier est urgent.')
    assert len(bureau.demandes) == appels + 1 and 'Le chantier est urgent.' in bureau.demandes[-1]['conversation']


def test_une_correction_ordinaire_choisit_aussi_les_passages_dont_elle_parle(bureau):
    """Le long document est donné par extraits : ceux de la demande d'origine ne suffisent plus après la correction."""
    remplissage = ''.join(f'## Partie {n}\n' + f'Texte sans rapport numéro {n}. ' * 20 + '\n' for n in range(4))
    bureau.ecrire(ARCHITECTURE='# Architecture\n' + remplissage + '## Export\nExport en tableur par colonnes.\n'
                  + remplissage + '## Passerelle\nPasserelle radio redondante, secours automatique.\n')
    texte = lambda: next(s['text'] for s in bureau.demandes[-1]['sources'].values() if s['reference'].endswith('ARCHITECTURE.md'))
    premier = bureau.demander('Améliore export tableur')
    assert 'par colonnes' in texte() and 'secours automatique' not in texte()
    bureau.corriger(premier, 'Traite aussi la passerelle radio redondante', 'Améliore export tableur')
    assert 'par colonnes' in texte() and 'secours automatique' in texte()
