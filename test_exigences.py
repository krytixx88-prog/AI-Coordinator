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
    assert dits.pop(1) is None and dits == ['A.md (ligne 7) dit 30 m, alors que le référentiel (« Relier 671 m… ») dit 671 m. Le référentiel est le plus récent.',
                    'B.md (ligne 9) est ambigu.']


AMBITIONS = """## Ordre de travail

- Conserver la défense, les chantiers multi-étages et la coopération dans leurs lots dédiés.
- J4 · Escorte : démontrer d'abord l'alerte, puis la défense désactivable.
- Pilote : bloc de 30 poutres. Ne pas tenter les usines multi-étages avant que ce pilote soit validé.
"""
CONNUS = [{'id': 'M2', 'text': 'Hors périmètre : phase 6 (défense, combat, multi-drones).', 'state': 'ouvert'},
          {'id': 'M3', 'text': 'Bloc de 30 poutres vérifié.', 'state': 'ouvert'}, {'id': 'M4', 'text': 'Usines par étapes.', 'state': 'ouvert'}]


def lire(premiere, seconde=None, texte=AMBITIONS, **plus):
    demandes = []

    def demander(regles, donnees, schema, fort):
        demandes.append(json.loads(donnees))
        return seconde or premiere if fort else premiere
    return x.lire(lu(texte), CONNUS, demander, **plus), demandes


def test_a_postponed_ambition_is_kept_as_waiting_never_dropped():
    lecture, _ = lire(rep(exclues=[('hors_perimetre', 'R1-R2', 'défense et escorte : phase 6 suspendue', 'M2')], rattachees=[('M3', 'R3')]))
    assert all(d['etat'] == 'reprise' for d in lecture['registre'].values())
    escorte = next(d for d in lecture['registre'].values() if d['texte'].startswith('J4'))
    assert escorte['cible'] == 'M2' and x.dit(escorte).startswith('[En attente') and 'rien n’est abandonné' in ' '.join(x.notes(lecture))


def test_a_statement_with_several_decisions_is_judged_part_by_part():
    tout = rep(exclues=[('hors_perimetre', 'R1', 'défense : phase 6 suspendue', 'M2')], rattachees=[('M3', 'R2-R3')])
    juste = rep(exclues=[('hors_perimetre', 'R1', 'défense et coopération : phase 6', 'M2')], rattachees=[('M4', 'R1')])
    lecture, demandes = lire(tout, juste)
    assert 'multi-étages' in demandes[1]['doutes']['R1']['doute']        # the application itself finds the forgotten subject
    premier = next(iter(lecture['registre'].values()))
    assert premier['cible'] == 'M4' and 'attente' not in premier and 'défense' in premier['sauf'] and premier['texte'] in x.dit(premier)


def test_one_statement_reaches_every_element_it_rules():
    lecture, _ = lire(rep(rattachees=[('M3', 'R1-R3'), ('M4', 'R3')]))
    regle = list(lecture['registre'].values())[2]
    assert x.cibles(regle) == ['M3', 'M4']
    items = [i | {'history': [{'framing': 'f'}]} for i in CONNUS]
    exige, _ = x.attachees([('f', lecture['registre'])], items)
    assert regle['texte'] in [d['texte'] for d in exige['M3']] and [d['texte'] for d in exige['M4']] == [regle['texte']]


def test_a_compound_statement_said_replaced_is_questioned_for_what_the_reason_forgets():
    lecture, demandes = lire(rep(exclues=[('remplacee', 'R1', 'défense retirée', 'M2')], rattachees=[('M3', 'R2-R3')]), rep(rattachees=[('M4', 'R1')]))
    assert 'multi-étages' in demandes[1]['doutes']['R1']['doute'] and lecture['relus'] == 1
    assert not x.sans_appui('Fenêtre Windows supprimée.', 'autre chose')      # one subject: the reason alone is judged


def test_the_same_words_under_two_headings_are_two_statements():
    trouves = lu('## Pose\n\n- Interdit sans accord.\n\n## Démontage\n\n- Interdit sans accord.')
    assert len({e['cle'] for e in trouves}) == 2 and trouves[0]['cle'] == x.cle('docs/REGLES.md', 'Interdit sans accord.')


def test_a_component_given_up_elsewhere_is_compared_with_what_is_about_to_be_added():
    dits = [{'source': 'TASKS.md', 'ligne': 118, 'texte': 'Le joueur ne se sert plus de la conversation Ollama locale : modèles effacés.'},
            {'source': 'TASKS.md', 'ligne': 9, 'texte': 'Ancien bouton supprimé.'}]
    ajoute = rep(elements=[('@x1', 'architecture', 'Conversation Ollama locale : liste de modèles autorisés', 'R1')], rattachees=[('M3', 'R2-R3')])
    arbitre = rep(contradictions=[]) | {'contradictions': [{'ids': 'R1', 'constat': 'R1 active Ollama, TASKS.md le dit abandonné.', 'nature': 'arbitrage', 'conseil': 'Suspendre.'},
                                                           {'ids': 'R2', 'constat': 'R2 est dépassé.', 'nature': 'evolution', 'conseil': ''}]}
    lecture, demandes = lire(ajoute, arbitre, dits=dits)
    assert demandes[1]['abandons'] == ['@e1 Conversation Ollama locale : liste de modèles autorisés // TASKS.md:118 ' + dits[0]['texte']]
    notes = x.notes(lecture)
    assert notes[-2].startswith('Contradiction dans vos documents') and notes[-2].endswith('Conseil : Suspendre.') and notes[-1].startswith('Évolution normale')
    assert x.ABANDON.search('TASKS : ollama-local.bat obsolète') and not x.ABANDON.search('Le drone relie deux machines.')
