"""S3b: alternatives are kept as evidence-linked reasoning, not implicit authority."""
import json
import pytest
from coordinator import Store
from framing import analyze


def draft(tmp_path, critique, *, compact=False, ask=None, choices=()):
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    calls = []
    def provider(rules, data):
        calls.append(rules)
        p = {f: [] for f in set(Store.FRAMING_FIELDS) | {
            'proposal', 'critique', 'choices', 'coverage', 'etapes'}}
        p.update(objective='Choisir une architecture', acceptance=['Vérifier'], sources=['S1'],
                 critique=critique, lots=['Comparer en isolation.'], questions=list(ask or []),
                 choices=list(choices))
        return json.dumps(p)
    fid = analyze(store, pid, 'Évaluer une architecture', {'abc:preuve.md': 'texte'}, [], provider,
                  snapshot={'revision': 'abc', 'files': {'preuve.md': 'x'}, 'absent': []},
                  compact_rules=compact)
    return store, fid, store.framings(pid)[0]['payload'], calls


VOIES = [
    'Voie | stockage | conserver | Fichier actuel | retenue | simplicité | S1 | coût nul, retour immédiat',
    'Voie | stockage | simplifier | Retirer le cache | écartée | perte de performance | hypothèse | à mesurer',
    'Voie | stockage | autre | Base locale | à tester | reprise possible | hypothèse | comparaison et retour au fichier',
]


@pytest.mark.parametrize('compact', [False, True])
def test_three_distinct_paths_and_rejected_reasons_are_retained(tmp_path, compact):
    store, fid, p, calls = draft(tmp_path, VOIES, compact=compact)
    assert len(calls) == 1 and 'Voie |' in calls[0]
    assert len(p['critique']) == 3 and not p['questions']
    assert any('abc:preuve.md' in line and 'Fichier actuel' in line for line in p['critique'])
    assert any('Retirer le cache' in line and 'perte de performance' in line and 'écartée' in line
               for line in p['critique'])
    assert any('Base locale' in line and 'Hypothèse non mesurée' in line for line in p['critique'])
    store.decide_framing(fid, 'approved', 'moi', 'ok')


@pytest.mark.parametrize('bad', [
    [VOIES[2].replace('à tester', 'retenue').replace('hypothèse', 'S1')],
    [VOIES[0], VOIES[1], VOIES[2].replace('Base locale', 'Fichier actuel').replace('à tester', 'retenue')],
    [VOIES[0].replace('retenue', 'écartée'), VOIES[1], VOIES[2].replace('à tester', 'retenue')],
    [VOIES[0].replace('retenue', 'écartée'), VOIES[1], VOIES[2].replace('à tester', 'retenue').replace('hypothèse', 'S999')],
    [VOIES[0], VOIES[1], VOIES[2].replace('à tester', 'retenue').replace('hypothèse', 'S1')],
])
def test_incomplete_or_conflicting_comparison_cannot_choose_changed_option(tmp_path, bad):
    store, fid, p, _ = draft(tmp_path, bad)
    assert not p['questions'] and any('Comparaison' in q for q in p['missing_sources'])
    assert any('non concluante' in note.lower() for note in p['assumptions'])
    with pytest.raises(ValueError):
        store.decide_framing(fid, 'approved', 'moi', 'ok')


def test_advisory_partial_comparison_does_not_add_a_question(tmp_path):
    _, _, p, _ = draft(tmp_path, [VOIES[2]])
    assert not p['questions']
    assert any('non concluante' in x.lower() for x in p['assumptions'])


def test_simple_request_is_not_forced_to_compare_paths(tmp_path):
    store, fid, p, calls = draft(tmp_path, ['Une petite correction suffit.'])
    assert len(calls) == 1 and not p['questions'] and p['critique'] == ['Une petite correction suffit.']
    store.decide_framing(fid, 'approved', 'moi', 'ok')


def test_complete_comparison_can_propose_an_option_but_still_needs_normal_approval(tmp_path):
    lines = [VOIES[0].replace('retenue', 'écartée'), VOIES[1],
             VOIES[2].replace('à tester', 'retenue').replace('hypothèse', 'S1')]
    store, fid, p, calls = draft(tmp_path, lines)
    assert len(calls) == 1 and not p['questions']
    assert any('ne prouvent pas' in note for note in p['assumptions'])
    # The generated comparison has not approved the real draft.
    with pytest.raises(ValueError):
        store.create_framing_missions(fid)
    store.decide_framing(fid, 'approved', 'moi', 'ok')


def test_conflicting_comparison_cannot_inherit_preselected_buttons(tmp_path):
    question = 'Souhaitez-vous conserver l’existant ou demander une révision de la comparaison C1 ?'
    store, fid, p, _ = draft(tmp_path, [VOIES[2].replace('à tester', 'retenue')],
                            ask=[question], choices=['Q1 | recommander | Oui | adopter',
                                                     'Q1 | alternative | Non | garder'])
    assert not p['questions'] and not p['choices'] and any('Comparaison' in q for q in p['missing_sources'])
    with pytest.raises(ValueError):
        store.decide_framing(fid, 'approved', 'moi', 'ok', {1: 'Oui'})


def test_advisory_instructions_do_not_force_extra_calls_at_context_boundary(tmp_path, monkeypatch):
    import framing
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    method = {'text': 'M1 Architecture.', 'items': [{'id': 'M1', 'state': 'ouvert',
              'phase': 'architecture', 'text': 'Fichier local.'}], 'notes': [], 'lignes': []}
    snapshot = {'revision': 'abc', 'files': {}, 'absent': []}
    calls = []
    def provider(rules, data):
        req = json.loads(data)
        calls.append((len(rules) + len(data), req))
        if 'chunk' in req:
            d = {f: [] for f in framing.CHUNK_SCHEMA['required']}
            d.update(sources=list(req['sources']))
            return json.dumps(d)
        fields = set(Store.FRAMING_FIELDS) | {'proposal', 'critique', 'choices', 'coverage', 'etapes', 'method'}
        p = {f: [] for f in fields}
        p.update(objective='Simple', acceptance=['Vérifier'], sources=['S1'], lots=['Correction.'])
        return json.dumps(p)
    contest = framing.CONTESTATION_RULES
    compare = getattr(framing, 'COMPARISON_RULES', 'new advisory')
    monkeypatch.setattr(framing, 'CONTESTATION_RULES', '')
    monkeypatch.setattr(framing, 'COMPARISON_RULES', '', raising=False)
    analyze(store, pid, 'Correction simple', {'abc:a.md': 'texte'}, [], provider,
            snapshot=snapshot, method=method, compact_rules=True)
    boundary = calls[0][0] + 1
    calls.clear()
    monkeypatch.setattr(framing, 'CONTESTATION_RULES', contest)
    monkeypatch.setattr(framing, 'COMPARISON_RULES', compare)
    analyze(store, pid, 'Correction simple', {'abc:a.md': 'texte'}, [], provider,
            snapshot=snapshot, method=method, compact_rules=True,
            max_input_chars=boundary, chunk_sources=True)
    assert len(calls) == 1 and 'chunk' not in calls[0][1] and calls[0][0] <= boundary


def test_annotated_source_ids_preserve_exact_existing_reference_but_not_conflicts(tmp_path):
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    refs={'abc:docs/EXIGENCES.md': 'Contrat 32 caractères.',
          'abc:README.md': 'Description.', 'inventaire local': 'Fichiers connus.'}
    def provider(rules, data):
        p={f: [] for f in set(Store.FRAMING_FIELDS) | {'proposal', 'critique', 'choices', 'coverage', 'etapes'}}
        p.update(objective='Construire', lots=['Travail.'],
                 sources=['S1 | docs/EXIGENCES.md', 'S2 | abc:README.md', 'S3 | inventaire local',
                          'S1 | README.md', 'S2 | old:README.md', 'S999 | docs/EXIGENCES.md',
                          'S2 | docs/EXIGENCES.md'])
        return json.dumps(p)
    analyze(store, pid, 'Respecter les exigences du projet.', refs, [], provider,
            snapshot={'revision':'abc','files':{'docs/EXIGENCES.md':'x','README.md':'y'},'absent':[]},
            compact_rules=True)
    p=store.framings(pid)[0]['payload']
    assert p['sources']==list(refs)
    inconnu=[a for a in p['assumptions'] if 'Source citée introuvable' in a]
    assert len(inconnu)==4 and any('S999' in a for a in inconnu)
    assert not any('S1 | docs/EXIGENCES.md' in a for a in inconnu)

@pytest.mark.parametrize("covered", [False, True])
def test_explicit_successive_missions_cannot_be_collapsed_into_lots(tmp_path, covered):
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    idea = ("Deux missions successives. Cadrer seulement la premiere maintenant. "
            "Mission 1 : corriger a.py. Mission suivante : corriger b.py.")
    rules_seen = []
    def provider(rules, data):
        rules_seen.append(rules)
        p = {f: [] for f in set(Store.FRAMING_FIELDS) | {
             'proposal','critique','choices','coverage','etapes','method'}}
        p.update(objective='Corriger a.py', acceptance=['a fonctionne'], sources=['S1'],
                 lots=['Corriger a.py.'], etapes=['1 | simple | a.py | -'])
        if covered:
            p.update(requirements=['Corriger a.py','Corriger b.py'],
                     coverage=['1 | lot 1','2 | suite | Corriger b.py'])
        else:
            p['lots'].append('Corriger b.py.')
        return json.dumps(p)
    fid=analyze(store,pid,idea,{'abc:README.md':'Projet fictif'},[],provider,
                snapshot={'revision':'abc','files':{'a.py':'x','b.py':'y'},'absent':[]},
                method={'text':'','items':[]},compact_rules=True)
    row=store.framings(pid)[0]
    assert row['id'] == fid
    p=row['payload']
    assert 'Separate missions, not lots' in rules_seen[0]
    if covered:
        assert p['lots']==['Corriger a.py.']
        assert 'route | ajouter | - | Reste à faire : corriger b.py.' in p['method']
    else:
        assert not p['lots'] and not p['etapes']
        assert any('missions suivantes' in q for q in p['assumptions'])


def test_internal_comparison_failure_keeps_real_question_and_its_own_choices(tmp_path):
    question = 'Souhaitez-vous conserver l’existant ou demander une révision de la comparaison C1 ?'
    real = 'Quel format de sortie souhaitez-vous ?'
    store, fid, p, _ = draft(tmp_path, [VOIES[2].replace('à tester', 'retenue')],
                              ask=[question, real], choices=['Q1 | recommander | Oui | adopter',
                                                            'Q1 | alternative | Non | garder',
                                                            'Q2 | recommander | CSV | simple',
                                                            'Q2 | alternative | JSON | structuré'])
    assert p['questions'] == [real] and all(line.startswith('Q1 |') for line in p['choices'])
    assert {line.split(' | ')[2] for line in p['choices']} == {'CSV', 'JSON'}
    assert any('Comparaison C1' in gap for gap in p['missing_sources'])
    with pytest.raises(ValueError):
        store.decide_framing(fid, 'approved', 'moi', 'ok', {1:'CSV'})
