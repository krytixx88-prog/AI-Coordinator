"""S3a: a proven challenge is a proposal, never a silent change."""
import json
import pytest
from coordinator import Store
from framing import analyze


def draft(tmp_path, *, critique=(), changes=(), compact=False, ask=None, choices=(), sources=('S1',), scope=None,
          revision='abc', parent_id=None, idea='Améliorer le projet'):
    if scope is None:
        store = Store(tmp_path / 'c.db')
        pid = store.add_project('P', 'repo', 'developpement')
    else:
        store, pid = scope
    method = {'text': 'M1 Architecture en fichier local, motif hors ligne.',
              'items': [{'id': 'M1', 'state': 'ouvert', 'phase': 'architecture',
                         'text': 'Fichier local : fonctionnement hors ligne.'}],
              'notes': [], 'lignes': []}
    calls = []
    def provider(rules, data):
        calls.append(rules)
        p = {f: [] for f in set(Store.FRAMING_FIELDS) | {
            'proposal', 'critique', 'choices', 'coverage', 'etapes', 'method'}}
        p.update(objective='Améliorer le projet', acceptance=['Vérifier'], sources=list(sources),
                 critique=list(critique), method=list(changes), lots=['Lot indépendant.'],
                 questions=list(ask or []), choices=list(choices))
        return json.dumps(p)
    fid = analyze(store, pid, idea, {f'{revision}:preuve.md': 'Une preuve documentaire'}, [],
                  provider, snapshot={'revision': revision, 'files': {'preuve.md': 'x'}, 'absent': []},
                  method=method, compact_rules=compact, parent_id=parent_id)
    return store, fid, next(row['payload'] for row in store.framings(pid) if row['id'] == fid), calls


DOSSIER = ('Contestation | M1 | S1 | fonctionnement hors ligne | la preuve contredit le motif | '
           'Comparer une base locale | coût à mesurer, risque de migration | revenir au fichier')


@pytest.mark.parametrize('compact', [False, True])
def test_proven_contestation_is_preserved_and_proactive_change_requires_revision(tmp_path, compact):
    store, fid, p, calls = draft(tmp_path, critique=[DOSSIER], compact=compact,
                                changes=['architecture | modifier | M1 | Remplacer le fichier'])
    assert len(calls) == 1 and 'Contestation' in calls[0]
    assert not p['method']
    assert any('M1' in x and 'abc:preuve.md' in x and 'retour' in x.lower()
               and 'Fichier local : fonctionnement hors ligne.' in x for x in p['critique'])
    assert any('M1' in q for q in p['questions'])
    with pytest.raises(ValueError, match='Resolve open questions'):
        store.decide_framing(fid, 'approved', 'moi', 'ok')
    store.decide_framing(fid, 'correction', 'moi', 'Je souhaite étudier la solution.')


def test_advisory_contestation_does_not_create_an_unnecessary_question(tmp_path):
    store, fid, p, calls = draft(tmp_path, critique=[DOSSIER])
    assert len(calls) == 1 and not p['questions'] and not p['method']
    assert any('abc:preuve.md' in x for x in p['critique'])
    store.decide_framing(fid, 'approved', 'moi', 'ok')


def test_unverified_contestation_cannot_smuggle_a_durable_change(tmp_path):
    _, _, p, _ = draft(tmp_path, critique=[DOSSIER.replace('S1', 'S999')],
                       changes=['architecture | retirer | M1 | Supprimer le fichier'])
    assert not p['method'] and any('M1' in q for q in p['questions'])
    assert any('non étayée' in x.lower() for x in p['critique'])


def test_regular_framing_is_unchanged_and_uses_one_call(tmp_path):
    store, fid, p, calls = draft(tmp_path, critique=['Le risque est borné.'])
    assert len(calls) == 1 and not p['questions'] and not p['method']
    assert p['critique'] == ['Le risque est borné.']
    store.decide_framing(fid, 'approved', 'moi', 'ok')



def test_preexisting_recommended_button_cannot_bypass_explicit_revision(tmp_path):
    question = 'Souhaitez-vous maintenir la décision M1 ou demander une proposition de révision ?'
    store, fid, p, _ = draft(tmp_path, critique=[DOSSIER],
        changes=['architecture | modifier | M1 | Remplacer le fichier'],
        ask=[question], choices=['Q1 | recommander | Oui | faire', 'Q1 | alternative | Non | garder'])
    assert p['questions'] == [question] and not p['choices']
    with pytest.raises(ValueError):
        store.decide_framing(fid, 'approved', 'moi', 'ok', {1: 'Oui'})


def test_source_reference_must_be_cited_not_merely_available(tmp_path):
    _, _, p, _ = draft(tmp_path, critique=[DOSSIER], sources=[],
                       changes=['architecture | modifier | M1 | Remplacer le fichier'])
    assert not p['method'] and p['questions']
    assert any('non étayée' in x for x in p['critique'])


def test_same_challenge_without_new_evidence_is_not_repeated(tmp_path):
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    scope = store, pid
    _, fid, first, _ = draft(tmp_path, critique=[DOSSIER], scope=scope)
    assert first['critique']
    store.decide_framing(fid, 'rejected', 'moi', 'Pas de changement sans autre preuve.')
    _, _, same, _ = draft(tmp_path, critique=[DOSSIER], scope=scope)
    assert not same['critique'] and not same['questions']
    _, _, revision_only, _ = draft(tmp_path, critique=[DOSSIER], scope=scope, revision='def')
    assert not revision_only['critique']
    new_fact = DOSSIER.replace('la preuve contredit le motif', 'le test isolé démontre une nouvelle contradiction')
    _, _, new, _ = draft(tmp_path, critique=[new_fact], scope=scope, revision='def')
    assert new['critique'] and 'def:preuve.md' in new['critique'][0]


def test_an_explicit_revised_choice_can_still_propose_the_change(tmp_path):
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    scope = store, pid
    _, fid, _, _ = draft(tmp_path, critique=[DOSSIER], scope=scope,
                        changes=['architecture | modifier | M1 | Remplacer le fichier'])
    store.decide_framing(fid, 'correction', 'moi', 'Je demande explicitement de remplacer le fichier.')
    _, second, p, _ = draft(tmp_path, scope=scope, parent_id=fid,
        idea='Je demande explicitement de remplacer le fichier.',
        changes=['architecture | modifier | M1 | Remplacer le fichier'])
    assert p['method'] == ['architecture | modifier | M1 | Remplacer le fichier'] and not p['questions']
    store.decide_framing(second, 'approved', 'moi', 'ok')


def test_contestation_prompt_does_not_invalidate_existing_chunk_proofs(tmp_path, monkeypatch):
    import framing
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    method = {'text': 'M1 Architecture en fichier local.',
              'items': [{'id': 'M1', 'state': 'ouvert', 'phase': 'architecture',
                         'text': 'Fichier local.'}], 'notes': [], 'lignes': []}
    snapshot = {'revision': 'abc', 'files': {'a.md': 'x', 'b.md': 'y'}, 'absent': []}
    sources = {'abc:a.md': 'a' * 1600, 'abc:b.md': 'b' * 1600}
    calls = []
    def provider(rules, data):
        req = json.loads(data)
        if 'chunk' in req:
            cited = list(req['sources'])
            calls.extend(cited)
            d = {f: [] for f in framing.CHUNK_SCHEMA['required']}
            d.update(sources=cited, requirements=['Exigence ' + x for x in cited])
            return json.dumps(d)
        return '{}'  # leave successful extraction checkpoint for a retry
    # Recreate the previous exact prompt: only the new S3a advice is absent.
    original = getattr(framing, 'CONTESTATION_RULES', 'new advisory')
    monkeypatch.setattr(framing, 'CONTESTATION_RULES', '', raising=False)
    analyze(store, pid, 'Demande', sources, [], provider, snapshot=snapshot,
            method=method, max_input_chars=3800, chunk_sources=True)
    assert set(calls) == {'S1', 'S2'}
    calls.clear()
    monkeypatch.setattr(framing, 'CONTESTATION_RULES', original)
    analyze(Store(store.path), pid, 'Demande', sources, [], provider, snapshot=snapshot,
            method=method, max_input_chars=3800, chunk_sources=True)
    assert not calls


def test_fractionated_snapshot_synthesis_receives_reference_and_can_hold_contestation(tmp_path):
    import framing
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    method = {'text': 'M1 Architecture en fichier local, motif hors ligne.',
              'items': [{'id': 'M1', 'state': 'ouvert', 'phase': 'architecture',
                         'text': 'Fichier local : fonctionnement hors ligne.'}], 'notes': [], 'lignes': []}
    snapshot = {'revision': 'abc', 'files': {'a.md': 'x', 'b.md': 'y'}, 'absent': []}
    sources = {'abc:a.md': 'a' * 1800, 'abc:b.md': 'b' * 1800}
    tools = [{'name': 'Linter', 'utilisable': False}]
    synthesis = []
    def provider(rules, data):
        req = json.loads(data)
        if 'chunk' in req:
            cited = list(req['sources'])
            notes = {f: [] for f in framing.CHUNK_SCHEMA['required']}
            notes.update(sources=cited, requirements=['Exigence ' + x for x in cited])
            return json.dumps(notes)
        synthesis.append((rules, req))
        p = {f: [] for f in req['fields']}
        p.update(req['extracted'])
        p.update(objective='Plan', acceptance=['Vérifier'], lots=['Modifier le stockage.'],
                 method=['architecture | modifier | M1 | Remplacer le fichier'],
                 critique=[DOSSIER])
        return json.dumps(p)
    fid = analyze(store, pid, 'Améliorer le projet', sources, [], provider, snapshot=snapshot,
                  method=method, tools=tools, compact_rules=True, max_input_chars=5200,
                  chunk_sources=True)
    assert len(synthesis) == 1
    rules, request = synthesis[0]
    assert request['project_method'] == method['text'] and request['offered_tools'] == {'T1': tools[0]}
    assert 'Contestation' in rules and 'Voie |' in rules
    p = next(row['payload'] for row in store.framings(pid) if row['id'] == fid)
    assert not p['method'] and any('M1' in q for q in p['questions'])
    with pytest.raises(ValueError):
        store.decide_framing(fid, 'approved', 'moi', 'ok')


def test_fractionated_synthesis_does_not_buy_plan_without_room_for_reference(tmp_path):
    import framing
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    method = {'text': 'Règle essentielle. ' * 600, 'items': [], 'lignes': [], 'notes': []}
    snapshot = {'revision': 'abc', 'files': {}, 'absent': []}
    sources = {'abc:a.md': 'a' * 1500, 'abc:b.md': 'b' * 1500}
    calls = []
    def provider(rules, data):
        req = json.loads(data)
        calls.append(req)
        if 'chunk' in req:
            cited = list(req['sources'])
            p = {f: [] for f in framing.CHUNK_SCHEMA['required']}
            p.update(sources=cited, requirements=['Exigence ' + x for x in cited])
            return json.dumps(p)
        p = {f: [] for f in req['fields']}
        p.update(req['extracted'])
        p.update(objective='Plan non cadré', acceptance=['OK'], lots=['Plan.'])
        return json.dumps(p)
    fid = analyze(store, pid, 'Demande', sources, [], provider, snapshot=snapshot,
                  method=method, compact_rules=True, max_input_chars=4500, chunk_sources=True)
    assert calls and all('chunk' in r for r in calls)
    payload = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert not payload['lots'] and set(payload['requirements']) == {'Exigence S1', 'Exigence S2'}
    assert any('référentiel' in line for line in payload['assumptions'])


def test_fractionated_takeover_keeps_the_exact_survey_and_its_limits(tmp_path):
    import framing
    store = Store(tmp_path / 'c.db')
    pid = store.add_project('P', 'repo', 'developpement')
    method = {'text': 'Référentiel', 'items': [], 'lignes': [], 'notes': [],
              'releve': {'R1': {'source': 'docs/a.md', 'ligne': 7, 'texte': 'Conserver les accents',
                                 'genre': 'puce'}},
              'releve_incomplet': ['docs/b.md']}
    snapshot = {'revision': 'abc', 'files': {}, 'absent': []}
    sources = {'abc:a.md': 'a' * 2000, 'abc:b.md': 'b' * 2000}
    synth = []
    def provider(rules, data):
        req = json.loads(data)
        if 'chunk' in req:
            d = {f: [] for f in framing.CHUNK_SCHEMA['required']}
            d.update(sources=list(req['sources']))
            return json.dumps(d)
        synth.append(req)
        p = {f: [] for f in req['fields']}
        p.update(req['extracted'])
        p.update(objective='Référentiel', acceptance=['Vérifier'], method=[
            'exigences | ajouter | R1 | Conserver les accents'])
        return json.dumps(p)
    fid = analyze(store, pid, "Reprendre l'existant", sources, [], provider, snapshot=snapshot,
                  method=method, compact_rules=True, max_input_chars=5200, chunk_sources=True)
    assert len(synth) == 1
    assert synth[0]['releve'] == '== docs/a.md\nR1 Conserver les accents'
    assert synth[0]['releve_incomplet'] == ['docs/b.md']
    p = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert any('Conserver les accents [docs/a.md:7]' in line for line in p['method'])
    assert any('docs/b.md' in line for line in p['assumptions'])
