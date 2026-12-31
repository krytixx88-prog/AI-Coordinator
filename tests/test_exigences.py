import json

import pytest

import exigences as x
import framing_sources as f
from test_framing_sources import _commit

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
        if len(demandes) == 1:  # excludes the protection as history, forgets the detour
            return rep(elements=[('@x1', 'livraison', 'Contrat', 'R4')], exclues=[('histoire', 'R1, R3', 'ancien', '')])
        return rep(exclues=[('remplacee', 'R1', 'ancienne application', '')])      # still names nothing
    lecture = x.lire(trouves, [], demander, tmp_path / 'l.json')
    assert [f for f, _ in demandes] == [True, True] and set(demandes[1][1]['doutes']) == {'R1', 'R2'}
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


def test_coverage_counts_a_statement_once_and_requires_every_link():
    import method

    e, = lu('Vérifier la date.')
    f = {'id': 'f', 'decision': 'approved', 'decided_at': '2026-01-01', 'payload': {'method': [
        'route | ajouter | @g | Objectif', 'route | ajouter | @a ; ici ; dans @g | Lire [date.py:8]',
        'route | ajouter | @b ; ici ; dans @g | Écrire']}}
    items = method.reference([f], lambda _: 'prouvé')
    registre = {e['cle']: e | {'etat': 'reprise', 'cible': '@a', 'aussi': ['@b', 'M2']}}
    attaches, courant = x.attachees([('f', registre)], items)
    assert len(attaches['M2']) == 1 and 'liens' not in registre[e['cle']]
    etats = {'M2': 'conforme'}

    def mesure():
        phase = x.couverture([e], courant, items, preuve=lambda lien: {'conformite': etats.get(lien['element'], 'inconnue')})['exigences']
        assert phase['total'] == phase['gardes'] == 1
        return phase['traces'][e['cle']]

    a, b = mesure()['liens']
    assert a['objectif'] == b['objectif'] == 'M1' and a['sources'] == ['date.py:8']
    assert mesure()['conformite'] == 'inconnue'
    etats['M3'] = 'non conforme'
    assert mesure()['conformite'] == 'non conforme'
    etats['M3'] = 'conforme'
    assert mesure()['conformite'] == 'conforme' and mesure() == mesure()
    incomplet = x.couverture([e], courant, items[:2], preuve=lambda _: {'conformite': 'conforme'})
    assert incomplet['exigences']['traces'][e['cle']]['conformite'] == 'inconnue'
    tardif = x.couverture([e], courant, items, preuve=lambda _: {'conformite': 'conforme'}, dates={'f': '2026-02-01'})
    assert tardif['exigences']['traces'][e['cle']]['conformite'] == 'inconnue'


def _mission_date():
    cadre = {'id': 'f', 'decision': 'approved', 'payload': {'acceptance': ['Date exacte']}}
    run = {'id': 'm', 'framing_id': 'f', 'project_id': 'p', 'head_sha': 'v2', 'state': 'delivered',
           'tests': {'commit': 'v2', 'results': [{'command': 'pytest test_date.py', 'status': 'passed'}]},
           'review': {'verdict': 'approved', 'commit': 'v2', 'criteria': [
               {'criterion': 'Date exacte', 'status': 'met', 'evidence': 'test_date.py:8'}]}}
    return cadre, run


@pytest.mark.parametrize('defaut', ['absent', 'perime', 'fusion', 'texte', 'outil', 'partiel', 'collecte', 'autre', 'echec', 'abime'])
def test_a_document_or_control_alone_never_proves_the_requirement(defaut):
    cadre, run = _mission_date()
    if defaut == 'absent':
        run['tests'] = None
    elif defaut == 'perime':
        run['tests']['commit'] = 'v1'
    elif defaut == 'fusion':
        run['review']['avant_reunion'] = 'v1'
    elif defaut == 'texte':
        run['review']['criteria'][0]['evidence'] = ' '
    elif defaut == 'outil':
        run['tests']['results'][0]['tool'] = 'ruff'
    elif defaut == 'partiel':
        run['tests']['results'][0]['partial'] = True
    elif defaut == 'collecte':
        run['tests']['results'][0]['command'] += ' --collect-only'
    elif defaut == 'autre':
        cadre['payload']['acceptance'].append('Heure exacte')
    elif defaut == 'echec':
        run['tests']['results'].append({'command': 'pytest test_heure.py', 'status': 'failed'})
    else:
        run['tests']['results'].append(None)
    trace = x.preuves_missions('p', 'v2', [run], [cadre])(run)
    assert trace['conformite'] != 'conforme' and trace['restants']


def test_evidence_is_scoped_to_the_project_revision_and_criterion():
    cadre, run = _mission_date()
    autre = run | {'id': 'a', 'review': {'commit': 'v2', 'criteria': [{'criterion': ' DATE  exacte ', 'status': 'unmet'}]}}

    def mesure(revision, tiers):
        return x.preuves_missions('p', revision, [run, tiers], [cadre])(run)

    assert mesure('v3', autre)['conformite'] == 'inconnue'
    ok = mesure('v2', autre | {'project_id': 'ailleurs'})
    assert ok['conformite'] == 'conforme' and not ok['restants']
    assert ok['preuves'][0]['provenance'] == [{'mission': 'm', 'type': 'contrôle', 'version': 'v2'}]
    conflit = mesure('v2', autre)
    assert conflit['conformite'] != 'conforme' and 'contradictoires' in conflit['raison']
    assert conflit['restants'] == ['Date exacte']


def test_external_resolution_requires_matching_reconciled_evidence():
    import telemetrie

    cadre, run = _mission_date()
    run.update(state='attention', tests=None, review=None)
    texte = 'Les tests test_date.py réussissent'
    cadre['payload']['acceptance'] = [texte]
    lire = x.preuves_missions('p', 'v3', [run], [cadre])
    vu = {'presence': True, 'head': 'v3', 'resolue': True, 'leves': [], 'restants': [], 'illisibles': 0}
    assert lire(run, vu)['conformite'] == 'inconnue'
    ident = telemetrie._gap_id('critère', texte.casefold())
    autre = {'id': 'autre', 'project_id': 'p', 'tests': {'commit': 'v3', 'results': [
        {'command': 'pytest test_date.py', 'status': 'passed'}]}}
    ecarts = {'ecarts': [{'id': ident, 'genre': 'critère', 'valeur': texte, 'etat': 'ouvert'}]}
    vu.update(telemetrie.reconcile(ecarts, telemetrie.preuves(run, [autre]), lambda _: telemetrie.VALID))
    assert lire(run, vu)['conformite'] == 'conforme'
    assert lire(run, vu)['preuves'][0]['provenance'][0]['mission'] == 'autre'
    for defaut in ({'head': 'v2'}, {'erreur': 'occupé'}, {'illisibles': 1}, {'presence': None}, {'resolue': False}):
        assert lire(run, vu | defaut)['conformite'] == 'inconnue'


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


@pytest.fixture
def checkout(tmp_path):
    f._git(tmp_path, 'init')
    _commit(tmp_path, {'notes.txt': 'Introduction.'})
    return tmp_path


def test_inventory_keeps_wordings_keys_and_locations_out_of_current_prompts(checkout):
    ancien = 'REQ-7 : Limite de 30 m.'
    regle = 'Toujours conserver la sauvegarde.'
    _commit(checkout, {'VISION.md': f'- {ancien}\n- {regle}\n- Ne jamais publier.'})
    avant = f.inventaire(checkout)[0]
    f._git(checkout, 'rm', 'VISION.md')
    _commit(checkout, {'docs/CAHIER.md': f'- REQ-7 : Limite de 45 m.\n- {regle}\n- {regle}',
                       'docs/notes.md': '# Réunion\nBrouillon.\n## Décisions validées\nAccord pour le mode local.',
                       'archives/FONDATIONS.md': 'Prototype uniquement.'})
    courant = x.inventaire(checkout)
    assert {e['texte'] for e in courant} == {'REQ-7 : Limite de 45 m.', regle, 'Accord pour le mode local.'}
    assert len(courant) == 3
    traces = {e['texte']: e for e in courant.historique}
    assert traces[ancien]['cle'] == x.cle('VISION.md', ancien)
    assert traces[ancien]['revision'] == avant and traces[ancien]['evolution'] == 'modifié'
    assert traces[ancien]['rapprochement'] == x.cle('docs/CAHIER.md', 'REQ-7 : Limite de 45 m.')
    assert traces[regle]['evolution'] == 'déplacé'
    assert traces['Ne jamais publier.']['evolution'] == traces['Prototype uniquement.']['evolution'] == 'à vérifier'
    assert any('VISION.md' in m for m in courant.missing)
    assert courant.manifeste[avant + ':VISION.md']['oid'] == traces[ancien]['oid']
    assert all(e['empreinte'] == f.empreinte(e) for e in courant)
    assert x.inventaire(checkout).historique == courant.historique


def test_inventory_reports_missing_damaged_and_conflicting_sources(checkout, monkeypatch):
    _commit(checkout, {'docs/EXIGENCES.md': '- R42 : Toujours ouvrir.\n- [Voir](absent.md#but)',
                       'DÉCISIONS.md': 'R42 : Ne jamais ouvrir.', 'VISION.md': '', 'FONDEMENTS.md': 'illisible'})
    oid = f.inventaire(checkout)[1]['FONDEMENTS.md'][0]
    monkeypatch.setitem(f.BLOBS, oid, b'\xff')
    courant = x.inventaire(checkout, attendus=['origine.md'])
    assert all(any(c in m for m in courant.missing) for c in ('VISION.md', 'FONDEMENTS.md', 'docs/absent.md', 'origine.md'))
    assert len(courant.contradictions) == 1
    assert set(courant.contradictions[0]) == {e['cle'] for e in courant if e['texte'].startswith('R42')}


def test_only_approved_decisions_can_explain_a_withdrawal(checkout):
    def cadre(n, action, cible, texte, decision='approved'):
        return {'id': f'f{n}', 'decision': decision, 'decided_at': str(n), 'reason': f'accord {n}',
                'payload': {'method': [f'exigences | {action} | {cible} | {texte}']}}

    cadres = [cadre(1, 'ajouter', '-', 'Export local.'), cadre(2, 'modifier', 'M1', 'Export signé.'),
              cadre(3, 'retirer', 'M1', 'Simple proposition.', None), cadre(4, 'retirer', 'M1', 'Format abandonné.')]
    vus = x.inventaire(checkout, cadrages=cadres).decisions
    assert [(d['element'], d['framing']) for d in vus] == [('M1', 'f1'), ('M1', 'f2'), ('M1', 'f4')]
    assert vus[-1]['action'] == 'retirer' and vus[-1]['raison'] == 'accord 4' and vus[-1]['text'] == 'Format abandonné.'


def test_approved_choices_without_method_lines_and_moved_source(checkout):
    _commit(checkout, {'VISION.md': 'R2 : Accès local.'})
    f._git(checkout, 'rm', 'VISION.md')
    _commit(checkout, {'guide.md': 'R2 : Accès local.'})
    _commit(checkout, {'guide.md': 'R2 : Accès local uniquement.'})
    decision = {'id': 'f', 'decision': 'approved', 'decided_at': '2026-12-28',
                'payload': {'questions': ['Accès ?']}, 'reason': 'Accord\nQ1 : local uniquement'}
    courant = x.inventaire(checkout, cadrages=[decision, decision])
    assert [e['source'] for e in courant] == ['guide.md']
    assert all(e['rapprochement'] == courant[0]['cle'] for e in courant.historique)
    assert [d['text'] for d in courant.decisions] == ['Q1 : local uniquement']
    assert not courant.missing


def test_shallow_history_is_not_complete_and_current_provenance_survives_reading(checkout, monkeypatch):
    _commit(checkout, {'CAHIER.md': 'Saisie locale.'})
    real = f._git

    def shallow(root, *args):
        answer = real(root, *args)
        if '--is-shallow-repository' in args:
            answer.stdout = b'true\n'
        return answer

    monkeypatch.setattr(f, '_git', shallow)
    courant = x.inventaire(checkout)
    assert 'Historique Git partiel' in courant.missing
    lecture = x.lire(courant, CONNUS, lambda *args: rep(rattachees=[('M2', 'R1')]))
    d = lecture['registre'][courant[0]['cle']]
    assert d['revision'] == courant.revision and d['oid'] == courant[0]['oid'] and d['empreinte'] == f.empreinte(d)


def test_interrupted_inventory_retries_without_losing_or_duplicating_history(checkout, monkeypatch):
    _commit(checkout, {'VISION.md': 'Avant.'})
    ancien = f.inventaire(checkout)[1]['VISION.md'][0]
    _commit(checkout, {'VISION.md': 'Après.'})
    real = f.blobs

    def busy(root, oids):
        if ancien in oids:
            raise PermissionError('occupé')
        return real(root, oids)

    with monkeypatch.context() as patch:
        patch.setattr(f, 'BLOBS_MAX', 1)
        patch.setattr(f, 'blobs', busy)
        with pytest.raises(PermissionError):
            x.inventaire(checkout)
    reprise = x.inventaire(checkout)
    assert [e['texte'] for e in reprise] == ['Après.']
    assert [e['texte'] for e in reprise.historique] == ['Avant.']


def test_unreadable_progress_does_not_restart_classification(tmp_path):
    path = tmp_path / 'lecture.json'
    path.write_text('{"interrompu":', encoding='utf-8')
    with pytest.raises(ValueError, match='avancement illisible'):
        x.lire(lu(), [], lambda *args: pytest.fail('nouvel appel'), path)
    assert path.read_text(encoding='utf-8') == '{"interrompu":'


def test_d65_statement_with_missing_secondary_link_requires_classification_again():
    e, = lu('Vérifier la date.')
    courant = {e['cle']: {'etat': 'reprise', 'element': 'M1', 'autres': ['M2']}}
    assert x.a_lire(e, courant, {'M1'})
    assert not x.a_lire(e, courant, {'M1', 'M2'})


def test_d65_retired_main_link_cannot_count_as_covered_documentary_statement():
    e, = lu('Vérifier la date.')
    courant = {e['cle']: {'etat': 'reprise', 'element': 'M1', 'autres': []}}
    result = x.couverture([e], courant, [{'id': 'M1', 'state': 'retiré'}])['exigences']
    assert result['non_lus'] == 1 and result['gardes'] == 0


def test_d65_retired_secondary_link_cannot_count_as_covered_documentary_statement():
    e, = lu('Vérifier la date.')
    courant = {e['cle']: {'etat': 'reprise', 'element': 'M1', 'autres': ['M2']}}
    result = x.couverture([e], courant, [{'id': 'M1', 'state': 'ouvert'}, {'id': 'M2', 'state': 'retiré'}])['exigences']
    assert result['non_lus'] == 1 and result['gardes'] == 0


def test_d65_explicit_exclusion_is_not_silently_reopened_because_a_target_was_retired():
    e, = lu('Vérifier la date.')
    courant = {e['cle']: {'etat': 'exclue', 'motif': 'remplacee', 'raison': 'Décision validée.', 'par': 'M2'}}
    result = x.couverture([e], courant, [{'id': 'M2', 'state': 'retiré'}])['exigences']
    assert result['exclus'] == 1 and result['non_lus'] == 0


def test_long_reference_is_exact_and_changed_tail_invalidates_saved_batch(tmp_path):
    e, = lu('Le plafond est de 5 mètres.')
    prefix = 'Conserver les protections et les critères de construction. ' * 8
    calls = []

    def demander(regles, donnees, schema, fort):
        ref = json.loads(donnees)['reference']
        calls.append(ref)
        return rep(rattachees=[('M1', 'R1')] if ref.endswith('5 mètres.') else [],
                   elements=[] if ref.endswith('5 mètres.') else [('@x1', 'exigences', 'Plafond 5 mètres', 'R1')])

    path = tmp_path / 'lecture.json'
    items = [{'state': 'ouvert', 'id': 'M1', 'text': prefix + 'Plafond 5 mètres.'}]
    first = x.lire([e], items, demander, path)
    assert calls == ['M1 ' + items[0]['text']]
    assert first['registre'][e['cle']]['cible'] == 'M1'
    assert x.lire([e], items, demander, path)['appels'] == 0
    items[0]['text'] = prefix + 'Plafond 6 mètres.'
    second = x.lire([e], items, demander, path)
    assert calls[-1] == 'M1 ' + items[0]['text'] and len(calls) == 2
    assert second['registre'][e['cle']]['cible'] != 'M1'


def test_comparison_prompt_keeps_exact_limits_at_end_of_long_statements():
    prefix = 'La protection impose une construction contrôlée et vérifiée avant tout nouveau chantier. ' * 7
    es = [dict(cle=f'e{i}', source=f'{i}.md', ligne=1, section='Limites', phase='exigences',
               texte=prefix + f'Le détour ne doit jamais dépasser {i} m.') for i in (30, 45)]
    calls = []

    def demander(regles, donnees, schema, fort):
        data = json.loads(donnees)
        calls.append(data)
        return rep(elements=[('@x1', 'exigences', 'Limites du détour', 'R1-R2')]) if len(calls) == 1 else rep()

    x.lire(es, [], demander)
    assert len(calls) == 2
    assert calls[1]['a_comparer'] == [['R1 ' + es[0]['texte'], 'R2 ' + es[1]['texte']]]


def test_abandon_prompt_keeps_decisive_qualification_at_end_of_long_source():
    es = lu('Conserver la construction contrôlée et la protection du chantier.')
    old = 'La construction contrôlée et la protection du chantier. ' * 10 + 'Cette décision est désormais abandonnée.'
    calls = []

    def demander(regles, donnees, schema, fort):
        data = json.loads(donnees)
        calls.append(data)
        return rep(elements=[('@x1', 'exigences', 'Construction contrôlée et protection du chantier', 'R1')]) if len(calls) == 1 else rep()

    x.lire(es, [], demander, dits=[{'source': 'A.md', 'ligne': 9, 'texte': old}])
    assert len(calls) == 2
    assert calls[1]['abandons'] == ['@e1 Construction contrôlée et protection du chantier // A.md:9 ' + old]


@pytest.mark.parametrize('texte,motif,raison,par', [
    ('La sécurité impose de toujours vérifier le jeton.', 'histoire', 'Ancienne règle', ''),
    ('La longueur doit rester inférieure à 30 m.', 'procedure', 'Ancienne procédure', ''),
    ('Le détour doit rester au maximum à 30 m.', 'remplacee', 'Remplacé par la décision actuelle', 'M1'),
    ('Essai réussi le 20 décembre.', 'histoire', '', ''),
])
def test_unresolved_exclusion_after_second_reading_is_preserved(texte, motif, raison, par):
    e, = lu(texte)
    items = [{'state': 'ouvert', 'id': 'M1', 'text': 'Le détour peut atteindre 40 m.'}]
    calls = []

    def demander(regles, donnees, schema, fort):
        calls.append(json.loads(donnees))
        return rep(exclues=[(motif, 'R1', raison, par)])

    lecture = x.lire([e], items, demander)
    assert len(calls) == 2 and 'R1' in calls[1]['doutes']
    assert lecture['a_classer'] == 1
    d = lecture['registre'][e['cle']]
    assert d['etat'] == 'reprise' and d['texte'] == e['texte']
    assert lecture['nouveaux'][d['cible']]['texte'].startswith(x.CLASSER)


def test_confirmed_historical_result_is_not_needlessly_reclassified():
    e, = lu('Essai réussi le 20 décembre.')
    calls = []

    def demander(regles, donnees, schema, fort):
        calls.append(1)
        return rep(exclues=[('histoire', 'R1', 'Résultat daté, pas une règle actuelle.', '')])

    lecture = x.lire([e], [], demander)
    assert len(calls) == 1 and not lecture['a_classer']
    assert lecture['registre'][e['cle']]['etat'] == 'exclue'


@pytest.mark.parametrize('motif,par', [('histoire', ''), ('remplacee', 'M99')])
def test_unproven_partial_exception_cannot_weaken_security_requirement(motif, par):
    e, = lu('La sécurité exige de toujours vérifier le jeton et de conserver le journal.')
    items = [{'state': 'ouvert', 'id': 'M1', 'text': 'Vérifier le jeton et conserver le journal.'}]
    calls = []

    def demander(regles, donnees, schema, fort):
        calls.append(json.loads(donnees))
        return rep(rattachees=[('M1', 'R1')], exclues=[(motif, 'R1', 'Vérification du jeton abandonnée', par)])

    lecture = x.lire([e], items, demander)
    assert len(calls) == 2 and 'R1' in calls[1]['doutes']
    regle = lecture['registre'][e['cle']]
    assert lecture['a_classer'] == 1 and regle['etat'] == 'reprise'
    assert regle['texte'] == e['texte'] and not regle.get('sauf')
    assert lecture['nouveaux'][regle['cible']]['texte'].startswith(x.CLASSER)


@pytest.mark.parametrize('placeholder', [False, True])
def test_preserved_unclassified_statement_is_not_functionally_certified(placeholder):
    e, = lu('Le document impose de vérifier la valeur.')
    item = {'id': 'M1', 'state': 'terminé',
            'text': 'À classer : Limites' if placeholder else 'Vérifier la valeur'}
    current = {e['cle']: {'etat': 'reprise', 'element': 'M1', 'autres': [], 'texte': e['texte'],
                         'section': e['section'], 'cadrage': 'f',
                         'liens': [{'element': 'M1', 'engagement': True, 'date': '2026-01-02'}]}}
    calls = []

    def proof(lien):
        calls.append(lien)
        return {'conformite': 'conforme', 'restants': []}

    phase = x.couverture([e], current, [item], preuve=proof, dates={'f': '2026-01-01'})[e['phase']]
    trace = phase['traces'][e['cle']]
    assert phase['gardes'] == 1 and phase['non_lus'] == 0
    assert trace['conformite'] == ('inconnue' if placeholder else 'conforme')
    if placeholder:
        assert phase['a_classer'] == 1 and not calls
        assert 'classement' in trace['liens'][0]['raison'].lower()
        assert trace['restants'] == [e['texte']]
    else:
        assert phase.get('a_classer', 0) == 0 and len(calls) == 1


@pytest.mark.parametrize('etat,change', [
    ('exclue', 'section'), ('reprise', 'section'), ('reprise', 'phase'),
    ('reprise', 'ligne'), ('exclue', 'ligne'),
])
def test_changed_statement_context_invalidates_old_classification_not_line_shift(etat, change):
    old, = x.enonces('A.md', '## Origine\n\nVérifier cette valeur.', 'exigences')
    new, = x.enonces('A.md', '\n\n## ' + ('Nouvelle rubrique' if change == 'section' else 'Origine')
                    + '\n\nVérifier cette valeur.', 'architecture' if change == 'phase' else 'exigences')
    assert old['cle'] == new['cle'] and old['ligne'] != new['ligne']
    current = {old['cle']: old | {'etat': etat, 'cadrage': 'f', 'element': 'M1', 'autres': [],
                               'liens': [{'element': 'M1', 'engagement': True, 'date': '2026-01-02'}],
                               'motif': 'histoire', 'raison': 'Ancienne décision'}}
    item = {'id': 'M1', 'state': 'terminé', 'text': 'Vérifier la valeur'}
    calls = []

    def proof(lien):
        calls.append(lien)
        return {'conformite': 'conforme', 'restants': []}

    stale = change != 'ligne'
    assert x.a_lire(new, current, {'M1'}) == stale
    phase = x.couverture([new], current, [item], preuve=proof, dates={'f': '2026-01-01'})[new['phase']]
    trace = phase['traces'][new['cle']]
    if stale:
        assert (phase['non_lus'], phase['exclus'], phase['gardes']) == (1, 0, 0)
        assert trace['document'] == 'non lu' and trace['conformite'] == 'inconnue'
        assert trace['restants'] == [new['texte']] and not calls
        assert trace['decision'] == {}
    elif etat == 'exclue':
        assert phase['exclus'] == 1 and trace['document'] == 'exclue' and not calls
    else:
        assert phase['gardes'] == 1 and trace['conformite'] == 'conforme' and len(calls) == 1


@pytest.mark.parametrize('second_value', [30, 50])
def test_invented_numeric_limit_rechecked_and_never_proposed_as_approved_requirement(second_value):
    e, = lu('Le détour doit rester au maximum à 30 m.')
    calls = []

    def demander(regles, donnees, schema, fort):
        calls.append(json.loads(donnees))
        value = 50 if len(calls) == 1 else second_value
        return rep(elements=[('@x1', 'exigences', f'Détour limité à {value} m.', 'R1')],
                   rattachees=[('M1', 'R1')])

    items = [{'state': 'ouvert', 'id': 'M1', 'text': 'Contrôler le détour.'}]
    lecture = x.lire([e], items, demander)
    assert len(calls) == 2 and '50' in calls[1]['doutes']['R1']['doute']
    lignes = x.lignes_methode(lecture)
    assert all('50' not in line for line in lignes)
    assert 'M1' in x.cibles(lecture['registre'][e['cle']])
    if second_value == 30:
        assert lecture['a_classer'] == 0 and any('30 m' in line for line in lignes)
    else:
        assert lecture['a_classer'] == 1 and any(x.CLASSER in line for line in lignes)
    assert lecture['registre'][e['cle']]['texte'] == e['texte']
    assert not x.inventees(lecture)


def test_supported_numeric_limit_keeps_single_classification_call():
    e, = lu('Le détour doit rester au maximum à 30 m.')
    calls = []

    def demander(regles, donnees, schema, fort):
        calls.append(1)
        return rep(elements=[('@x1', 'exigences', 'Détour limité à 30 m.', 'R1')])

    lecture = x.lire([e], [], demander)
    assert len(calls) == 1 and lecture['a_classer'] == 0
    assert '30 m' in x.lignes_methode(lecture)[0]


@pytest.mark.parametrize('source,proposition', [
    ('La distance ne doit jamais dépasser 30 m.', 'Distance limitée à 30 kg.'),
    ('La température doit rester à -5 °C.', 'Température à 5 °C.'),
    ('La longueur doit être ≤ 30 m.', 'Longueur ≥ 30 m.'),
    ('La tension doit rester à 30 V.', 'Tension à 30 A.'),
])
def test_changed_explicit_quantity_qualification_is_rechecked(source, proposition):
    e, = lu(source)
    calls = []

    def demander(regles, donnees, schema, fort):
        calls.append(json.loads(donnees))
        return rep(elements=[('@x1', 'exigences', proposition, 'R1')])

    lecture = x.lire([e], [], demander)
    assert len(calls) == 2 and 'R1' in calls[1]['doutes']
    assert lecture['a_classer'] == 1
    assert all(proposition not in ligne for ligne in x.lignes_methode(lecture))
    assert lecture['registre'][e['cle']]['texte'] == source


def test_equivalent_explicit_comparator_and_decimal_stay_single_call():
    e, = lu('Le délai doit être ≤ 2,5 s.')
    calls = []

    def demander(regles, donnees, schema, fort):
        calls.append(1)
        return rep(elements=[('@x1', 'exigences', 'Délai <= 2.5 s.', 'R1')])

    lecture = x.lire([e], [], demander)
    assert len(calls) == 1 and not lecture['a_classer']


def test_distinct_conflicts_between_same_sources_keep_each_ground():
    e = [{'source': 'A.md', 'ligne': 5}, {'source': 'B.md', 'ligne': 8}]
    one = 'R1 impose 30 m, R2 impose 45 m.'
    two = 'R1 impose aussi une confirmation, R2 la supprime.'
    generic = 'R1 contredit R2.'
    shown = x.en_clair([generic, one, two, one, generic], e, {})
    assert shown[0] is None
    assert '30 m' in shown[1] and '45 m' in shown[1]
    assert 'confirmation' in shown[2]
    assert shown[3:] == [None, None]


def test_same_conflict_with_different_arbitration_evidence_does_not_disappear():
    elements = [*lu('La confirmation reste obligatoire.'),
                *x.enonces('B.md', 'La confirmation devient facultative.', 'exigences')]
    items = [{'state': 'ouvert', 'id': 'M1', 'text': 'Confirmer.'}]

    def demander(regles, donnees, schema, fort):
        payload = rep(rattachees=[('M1', 'R1-R2')])
        constat = 'R1 exige une confirmation mais R2 la rend facultative.'
        payload['contradictions'] = [
            {'ids': 'R1-R2', 'constat': constat, 'nature': 'evolution', 'conseil': ''},
            {'ids': 'R1-R2', 'constat': constat, 'nature': 'arbitrage', 'conseil': 'Vérifier la décision approuvée.'},
        ]
        return payload

    lecture = x.lire(elements, items, demander)
    assert [c['nature'] for c in lecture['contradictions']] == ['evolution', 'arbitrage']
    assert lecture['contradictions'][1]['conseil'] == 'Vérifier la décision approuvée.'
    assert any('Contradiction dans vos documents' in n for n in x.notes(lecture))


def test_verbatim_budget_prioritizes_protection_over_topic_words():
    d = lambda texte, ligne: {'texte': texte, 'section': '', 'source': 'A.md', 'ligne': ligne, 'etat': 'reprise'}
    result = '\n'.join(x.verbatim({'M1': [d('Export tableur avec colonnes.', 1)],
                                   'M2': [d('Le jeton doit rester secret.', 2)]}, 'Export tableur colonnes', 44))
    assert 'Le jeton doit rester secret.' in result
    assert 'Export tableur avec colonnes.' not in result
    assert 'non transmis' in result
