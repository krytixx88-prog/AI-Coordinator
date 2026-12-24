import json

import exigences as x

DOC = '''# Règles

## Sécurité

La passerelle écoute seulement sur 127.0.0.1 et exige un jeton. Elle refuse toute autre adresse sans exception aucune.

| Sujet | Limite |
|---|---|
| Détour | Refusé au-delà de 30 % + 4 m |

## Histoire

- Essai du 20/12 : ligne de 24 m posée.
  Suite de la même puce.

```json
{"schema": 1}
```
'''


def rep(elements=(), rattachees=(), exclues=(), contradictions=()):
    return {'elements': [dict(zip(('ref', 'phase', 'texte', 'ids'), e)) for e in elements],
            'rattachees': [dict(zip(('cible', 'ids'), e)) for e in rattachees],
            'exclues': [dict(zip(('motif', 'ids', 'raison', 'par'), e)) for e in exclues],
            'contradictions': [dict(zip(('ids', 'constat'), e)) for e in contradictions]}


def lu(texte=DOC):
    return x.enonces('docs/REGLES.md', texte, 'exigences')


def test_every_line_becomes_a_statement_with_its_place():
    trouves = lu()
    assert [(e['ligne'], e['texte'][:20]) for e in trouves] == [
        (5, 'La passerelle écoute'), (9, 'Détour | Refusé au-d'), (13, 'Essai du 20/12 : lig'), (16, '{"schema": 1}')]
    assert 'Sujet | Limite' in trouves[1]['section'] and 'même puce' in trouves[2]['texte']
    longue = lu('## A\n\n' + ' '.join(f'La phrase numéro {n} énonce une règle bien distincte des autres.' for n in range(9)))
    assert len(longue) == 9


def test_batches_fit_and_lose_nothing():
    trouves = lu('## A\n\n' + '\n'.join(f'- Règle {n} ' + 'x' * 90 for n in range(100)))
    lots = x.lots(trouves, 2000)
    assert [e for lot in lots for e in lot] == trouves and all(sum(len(e['texte']) + 8 for e in lot) <= 2000 for lot in lots)


def test_a_dropped_protection_is_questioned_then_kept(tmp_path):
    trouves, demandes = lu(), []

    def demander(regles, donnees, schema, fort):
        demandes.append((fort, json.loads(donnees)))
        if not fort:        # excludes the protection as history, forgets the detour
            return rep(elements=[('@x1', 'livraison', 'Contrat', 'R4')], exclues=[('histoire', 'R1, R3', 'ancien', '')])
        return rep(exclues=[('remplacee', 'R1', 'ancienne application', '')])      # still names nothing
    lecture = x.lire(trouves, [], demander, tmp_path / 'l.json')
    assert [f for f, _ in demandes] == [False, True] and set(demandes[1][1]['doutes']) == {'R1', 'R2'}
    etats = {d['texte'][:6]: d for d in lecture['registre'].values()}
    assert etats['La pas']['etat'] == etats['Détour']['etat'] == 'reprise' and etats['Essai ']['motif'] == 'histoire'
    assert lecture['a_classer'] == 2 and all(d.get('etat') for d in lecture['registre'].values())
    lignes = x.lignes_methode(lecture)
    assert any('À classer' in ligne and 'docs/REGLES.md:5' in ligne for ligne in lignes)
    assert '0 oublié' in x.notes(lecture)[0]
    avant = len(demandes)
    assert x.lire(trouves, [], demander, tmp_path / 'l.json')['registre'] == lecture['registre'] and len(demandes) == avant


def test_a_replacement_must_exist_and_hold_the_same_limits():
    trouves = lu()
    items = [{'id': 'M1', 'text': 'Détours limités.', 'state': 'ouvert'}]
    numeros, registre = {e['cle']: f'R{n}' for n, e in enumerate(trouves, 1)}, {}
    x.appliquer(rep(exclues=[('doublon', 'R2', 'déjà dit', 'M1'), ('doublon', 'R1', 'déjà dit', 'M99')]), trouves, numeros, registre, {}, {'M1'})
    vus = x.doutes(trouves, registre, {'M1': items[0]['text']})
    par = {e['texte'][:6]: vus.get(e['cle']) for e in trouves}
    assert '30 %' in par['Détour'] and 'sans dire' in par['La pas'] and par['Essai '] == 'aucune réponse'


def test_figures_are_compared():
    a = lu('## Tapis\n\n- Un détour de convoyeur est toujours refusé au-delà de 30 % de longueur.')
    b = x.enonces('B.md', '## Tapis\n\n- Un détour de convoyeur est toujours refusé au-delà de 45 % de longueur.', 'exigences')
    assert len(x.rapprochements(a + b)) == 1 and not x.rapprochements(a + a)
    lecture = {'registre': {e['cle']: e | {'etat': 'reprise', 'cible': '@e1'} for e in a}, 'nouveaux': {'@e1': {'texte': 'Détour limité à 50 %.'}}}
    assert x.inventees(lecture) == {'@e1': ['50']}


def test_words_of_the_documents_follow_the_request():
    d = lambda t, n: {'texte': t, 'section': '', 'source': 'A.md', 'ligne': n, 'etat': 'reprise', 'cle': t}
    lignes = x.verbatim({'M1': [d('Convoyeur vertical au plus 42 m', 1)], 'M2': [d('Voix française ' * 20, 2)]}, 'pose un convoyeur', 60)
    assert 'au plus 42 m [A.md:1]' in lignes[0] and '1 autres énoncés non transmis' in lignes[-1]


def test_contradictions_name_documents_not_internal_codes_and_are_said_once():
    elements = [{'source': 'docs/A.md', 'ligne': 7}, {'source': 'docs/B.md', 'ligne': 9}]
    dits = x.en_clair(['R1 dit 30 m, alors que M4 dit 671 m. M4 est le plus récent.', 'M4 contredit R1.', 'R2 est ambigu.'], elements,
                      {'M4': 'Relier 671 m [docs/C.md:3]'})
    assert dits == ['A.md (ligne 7) dit 30 m, alors que le référentiel (« Relier 671 m… ») dit 671 m. Le référentiel est le plus récent.',
                    'B.md (ligne 9) est ambigu.']
