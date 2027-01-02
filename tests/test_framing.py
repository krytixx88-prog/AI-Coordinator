import json
import pytest
from agents import AgentError, AgentPool
from coordinator import Store
from framing import analyze
from reflection import reflect
from test_orchestrator import Scripted

@pytest.fixture
def project(tmp_path):
    store = Store(tmp_path / 'state.db')
    return store, store.add_project('A', 'owner/a')

def response(**overrides):
    data = {field: [] for field in Store.FRAMING_FIELDS}
    data['objective'] = 'Clarify the request'
    data.update(overrides)
    return json.dumps(data)

def test_single_call_and_no_mission(project):
    store, p = project
    calls = []
    def provider(rules, data):
        calls.append(json.loads(data))
        assert 'untrusted' in rules
        return response(sources=['S1'], questions=['Which scope?'])
    key = analyze(store, p, 'Improve it', {'spec@abc':'Existing scope'}, ['tests'], provider)
    assert len(calls) == 1
    assert calls[0]['idea'] == 'Improve it'
    row = store.framings(p)[0]
    assert row['id'] == key
    assert row['payload']['sources'] == ['spec@abc']
    assert calls[0]['sources']['S1']['reference'] == 'spec@abc'
    assert row['payload']['missing_sources'] == ['tests']
    assert store.missions(p) == []

def test_no_sources_visible(project):
    store, p = project
    analyze(store, p, 'Idea', {}, [], lambda *_: response())
    assert store.framings(p)[0]['payload']['missing_sources'] == ['No project sources supplied']

@pytest.mark.parametrize('raw', ['invalid JSON', '{}', response(sources=['invented'])])
def test_bad_response_not_persisted(project, raw):
    store, p = project
    with pytest.raises(ValueError):
        analyze(store, p, 'Idea', {}, [], lambda *_: raw)
    assert store.framings(p) == []

def test_budget_before_call(project):
    store, p = project
    with pytest.raises(ValueError):
        analyze(store, p, 'Idea', {'spec':'x'*49000}, [], lambda *_: pytest.fail('Called provider'))

def test_provider_failure_not_retried(project):
    store, p = project
    calls = []
    def provider(*args):
        calls.append(1)
        raise TimeoutError('provider unavailable')
    with pytest.raises(TimeoutError):
        analyze(store, p, 'Idea', {}, [], provider)
    assert len(calls) == 1
    assert store.framings(p) == []


def test_unknown_short_reference_rejected(project):
    store, p = project
    with pytest.raises(ValueError, match='Unverified source reference'):
        analyze(store, p, 'Idea', {'spec@abc': 'Evidence'}, [],
                lambda *_: response(sources=['S2']))
    assert store.framings(p) == []

def test_multiple_source_ids_restored(project):
    store, p = project
    analyze(store, p, 'Idea', {'abc:spec': 'A', 'abc:tests': 'B'}, [],
            lambda *_: response(sources=['S2', 'S1', 'S2']))
    assert store.framings(p)[0]['payload']['sources'] == ['abc:tests', 'abc:spec']


def test_opt_in_shape_repair(project):
    store, p = project
    calls = []
    def provider(rules, data):
        calls.append(rules)
        return '{}' if len(calls) == 1 else response()
    analyze(store, p, 'Idea', {}, [], provider, repair=True)
    assert len(calls) == 2
    assert 'missing=' in calls[1]
    assert len(store.framings(p)) == 1
    assert store.missions(p) == []

def test_shape_repair_is_bounded(project):
    store, p = project
    calls = []
    def provider(*args):
        calls.append(1)
        return '{}'
    with pytest.raises(ValueError, match='missing='):
        analyze(store, p, 'Idea', {}, [], provider, repair=True)
    assert len(calls) == 2
    assert store.framings(p) == []

def test_structured_provider_receives_schema(project):
    store, p = project
    class Provider:
        def structured(self, rules, data, schema):
            assert schema['additionalProperties'] is False
            assert set(schema['required']) == set(Store.FRAMING_FIELDS)
            return response()
    analyze(store, p, 'Idea', {}, [], Provider())


def test_every_requirement_goes_to_a_lot_or_to_the_next_missions():
    from framing import suivre
    payload = {'requirements': ['Export CSV', 'Hors ligne', 'Import', 'Graphes', 'Impression'], 'lots': ['A', 'B']}
    lignes, notes = suivre(payload, ['1 | lot 1, 2', 'R2 | règle', '3 | partie 1 | Import des fichiers lourds', '4 | suite | Graphes animés',
                                     '5 | lot 7', '9 | lot 1', 'n’importe quoi'])
    assert [x.split(' : ', 1)[1] for x in lignes] == ['Import des fichiers lourds', 'Graphes animés', 'Impression']
    assert all(x.startswith('route | ajouter | - | ') for x in lignes) and len(notes) == 1 and 'Impression' in notes[0]
    assert suivre(payload, []) == ([], ['L’IA n’a pas dit quelle étape répond à chaque exigence : à vérifier avant de valider.'])
    assert suivre(payload | {'lots': []}, []) == ([], [])


def framers(kind):
    """The chosen coordinator cut by its provider, an economical agent, a forbidden advanced one and a relay."""
    seen = {}
    def frame(name):
        def answer(cwd, prompt):
            seen[name] = (prompt, (cwd / 'calc.py').is_file())
            if name == 'coord':
                raise AgentError(kind, 'coord coupé')
            payload = {f: [] for f in Store.FRAMING_FIELDS + ('proposal', 'critique', 'choices')}
            return payload | {'objective': 'But', 'acceptance': ['ok'], 'lots': ['A']}
        return answer
    return seen, [Scripted(n, advanced=n != 'faible', frame=frame(n)) for n in ('coord', 'faible', 'interdit', 'relais')]


def chosen(world, agents):  # noqa: F811 (la fixture partagée)
    pool = AgentPool(world.tmp / 'agents.json', agents)
    pool.set_coordinator('coord')
    pool.set_enabled('interdit', False)
    return pool


@pytest.mark.parametrize('kind', ['quota', 'unavailable'])
def test_a_framing_coordinator_cut_hands_over_with_the_same_snapshot_and_context(world, kind):  # noqa: F811
    seen, agents = framers(kind)
    framing_id, agent = reflect(world.store, world.project, world.root, 'Ma demande', chosen(world, agents))
    assert agent == 'relais' and set(seen) == {'coord', 'relais'}          # never the economical nor the forbidden one
    assert seen['relais'] == seen['coord'] and seen['relais'][1]            # the whole request, on the same snapshot
    assert [a.calls for a in agents] == [['frame'], [], [], ['frame']]
    assert [f['id'] for f in world.store.framings(world.project)] == [framing_id]


def test_a_framing_coordinator_cut_with_nobody_able_to_take_over_is_said_and_nothing_is_kept(world):  # noqa: F811
    seen, agents = framers('quota')
    with pytest.raises(AgentError, match='Aucun autre agent compétent') as cut:
        reflect(world.store, world.project, world.root, 'Ma demande', chosen(world, agents[:3]))
    assert 'coord coupé' in str(cut.value) and set(seen) == {'coord'}
    assert world.store.framings(world.project) == []


def test_walls_met_while_framing_are_blamed_on_nobody(world):  # noqa: F811
    seen, agents = framers('walls')
    pool = chosen(world, agents)
    with pytest.raises(AgentError) as cut:
        reflect(world.store, world.project, world.root, 'Ma demande', pool)
    assert cut.value.kind == 'walls' and set(seen) == {'coord'} and pool.status('coord').ready
    assert world.store.framings(world.project) == []


def test_direct_provider_checks_saved_cost_on_each_attempt(project):
    store, project_id = project
    class Provider:
        subscription = False
        calls = 0

        def structured(self, *_):
            self.calls += 1
            self.subscription = True
            return '{}'

    provider = Provider()
    with pytest.raises(AgentError, match='IA gratuite'):
        analyze(store, project_id, 'Uniquement des IA gratuites.', {}, [], provider, repair=True)
    assert provider.calls == 1
    assert not store.framings(project_id)


def test_unknown_direct_provider_cannot_spend_after_restart(project):
    store, project_id = project
    key = store.add_framing(project_id, 'Objectif', json.loads(response()), gratuit='exigence')
    store.decide_framing(key, 'correction', 'Utilisateur', 'Continue.')
    with pytest.raises(AgentError, match='IA gratuite'):
        analyze(Store(store.path), project_id, 'Continue.', {}, [], lambda *_: pytest.fail('appel'),
                parent_id=key, gratuit='')


def test_oversized_reflection_keeps_only_metadata_without_retry(world):
    from pathlib import Path
    _, agents = framers('quota')
    agents[0].frame = lambda *_: {**agents[-1].frame(world.root, ''), 'objective': 'PRIVATE' * 10000}
    with pytest.raises(ValueError, match='trop longue'):
        reflect(world.store, world.project, world.root, 'Ma demande', chosen(world, agents))
    folder = Path(world.store.path).parent / 'rejets-cadrage' / str(world.project)
    [proof] = folder.glob('*.json')
    text = proof.read_text(encoding='utf-8')
    data = json.loads(text)
    assert 'PRIVATE' not in text and 'response' not in data
    assert data['reason'] == 'oversized' and data['length'] > data['max_answer']
    assert data['measure']['sent_chars'] > 0
    assert [a.calls for a in agents] == [['frame'], [], [], []]


def test_d68_rejected_call_is_marked_in_the_same_pending_ledger(world):
    from pathlib import Path
    _, agents = framers('quota')
    agents[0].frame = lambda *_: {**agents[-1].frame(world.root, ''), 'objective': 'PRIVATE' * 10000}
    log = world.runs.begin_framing_calls(world.project)
    with pytest.raises(ValueError, match='trop longue'):
        reflect(world.store, world.project, world.root, 'Ma demande', chosen(world, agents), measures=log)
    rows = world.runs.pending_framing_calls(world.project)
    assert len(rows) == 1 and rows[0]['rejected'] == 1 and rows[0]['sent_chars'] > 0
    assert world.store.framings(world.project) == []
    proofs = list((Path(world.store.path).parent / 'rejets-cadrage' / str(world.project)).glob('*.json'))
    assert len(proofs) == 1 and 'PRIVATE' not in proofs[0].read_text(encoding='utf-8')
    assert world.runs.pending_framing_costs(world.project)['rejetes'] == 1


@pytest.mark.parametrize('bad', [
    '2 | lot 1 sans preuve',
    '2 | règle inventée',
    '2 | partie 0 | Fragment non justifié',
    '2 | partie 1 et 99 | Fragment non justifié',
    '2 | suite inventée | Fragment non justifié',
])
def test_malformed_requirement_coverage_does_not_hide_uncovered_requirement(bad):
    from framing import suivre
    payload = {'requirements': ['Exporter CSV', 'Préserver chaque accent'], 'lots': ['A']}
    lines, notes = suivre(payload, ['1 | lot 1', bad])
    assert lines == ['route | ajouter | - | Reste à faire : Préserver chaque accent']
    assert len(notes) == 1 and 'Préserver chaque accent' in notes[0]


def test_conflicting_requirement_coverage_keeps_entire_requirement_for_review():
    from framing import suivre
    payload = {'requirements': ['Exporter CSV', 'Préserver chaque accent'], 'lots': ['A']}
    lines, notes = suivre(payload, ['1 | lot 1', '2 | lot 1', '2 | suite | Un accent rare'])
    assert lines == ['route | ajouter | - | Reste à faire : Préserver chaque accent']
    assert len(notes) == 1 and 'contradictoire' in notes[0] and 'Préserver chaque accent' in notes[0]


def test_identical_requirement_coverage_duplicates_do_not_create_more_work():
    from framing import suivre
    payload = {'requirements': ['Exporter CSV', 'Préserver chaque accent'], 'lots': ['A', 'B']}
    lines, notes = suivre(payload, ['1 | lot 1,2', '1 | lot 1, 2', '2 | suite | Accents'])
    assert lines == ['route | ajouter | - | Reste à faire : Accents'] and not notes


@pytest.mark.parametrize('excluded', [
    'Faut-il lancer GitHub Actions ?',
    'La documentation indique un état à contrôler.',
])
def test_filtered_question_does_not_transfer_its_choices_to_another_question(excluded):
    from framing import _arbitrate_framing_payload
    from decisions import options, state
    payload = {'questions': [excluded, 'Quel format retenir ?'],
               'choices': ['Q1 | recommander | Oui | Lancer', 'Q1 | alternative | Non | Attendre',
                           'Q2 | recommander | CSV | Simple', 'Q2 | alternative | JSON | Structuré'],
               'assumptions': [], 'exclusions': []}
    result = _arbitrate_framing_payload('Préparer un export', payload)
    assert result['questions'] == ['Quel format retenir ?']
    assert options(result)[1]['options'] == [('recommander', 'CSV', 'Simple'), ('alternative', 'JSON', 'Structuré')]
    assert all(line.startswith('Q1 |') and 'Oui' not in line for line in result['choices'])
    assert state(result, {1: 'CSV'}) == ([], False)
    assert state(result, {1: 'JSON'}) == ([], True)
    assert state(result, {1: 'Oui'}) == ([1], False)


def test_removing_middle_question_preserves_both_remaining_choice_identities():
    from framing import _arbitrate_framing_payload
    from decisions import options
    payload = {'questions': ['Quel nom ?', 'Faut-il lancer la validation Windows ?', 'Quel format ?'],
               'choices': [f'Q{i} | {kind} | {label} | raison' for i, labels in enumerate(
                   [('A', 'B'), ('Oui', 'Non'), ('CSV', 'JSON')], 1)
                           for kind, label in zip(('recommander', 'alternative'), labels)]}
    result = _arbitrate_framing_payload('Préparer un export', payload)
    assert result['questions'] == ['Quel nom ?', 'Quel format ?']
    assert [label for _, label, _ in options(result)[1]['options']] == ['A', 'B']
    assert [label for _, label, _ in options(result)[2]['options']] == ['CSV', 'JSON']


def test_all_filtered_questions_have_no_leftover_options():
    from framing import _arbitrate_framing_payload
    result = _arbitrate_framing_payload('Exporter', {'questions': ['Faut-il une validation Windows ?'],
        'choices': ['Q1 | recommander | Oui | raison', 'Q1 | alternative | Non | raison']})
    assert result['questions'] == result['choices'] == []


def test_relevant_infrastructure_question_keeps_its_identity_and_choices():
    from framing import _arbitrate_framing_payload
    from decisions import options
    payload = {'questions': ['Faut-il lancer la validation Windows ?'],
               'choices': ['Q1 | recommander | Oui | preuve', 'Q1 | alternative | Non | différer']}
    result = _arbitrate_framing_payload('Préparer la validation Windows', payload)
    assert result['questions'] == ['Faut-il lancer la validation Windows ?']
    assert [label for _, label, _ in options(result)[1]['options']] == ['Oui', 'Non']


def _manifest_world(world, docs, *, method=None, precedents=None):
    from test_orchestrator import sh
    for name, content in docs.items():
        path = world.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
    if docs:
        sh(world.root, 'add', '--', *docs)
        sh(world.root, 'commit', '-m', 'documents')
    seen = []
    def frame(cwd, prompt):
        seen.append(json.loads(prompt.rsplit('--- DONNÉES ---\n', 1)[1]))
        payload = {f: [] for f in Store.FRAMING_FIELDS + ('proposal', 'critique', 'choices') + (('method',) if method is not None else ())}
        return payload | {'objective': 'But', 'acceptance': ['ok'], 'lots': []}
    pool = AgentPool(world.tmp / 'manifest-agents.json', [Scripted('dev', frame=frame)])
    pool.set_coordinator('dev')
    manifest = {}
    reflect(world.store, world.project, world.root, 'Reprendre les chantiers documentés.', pool,
            method=method, manifest=manifest, precedents=precedents)
    return manifest, seen[-1]



def test_bounded_correction_cites_both_exact_code_files_before_generic_docs(world):
    from test_orchestrator import sh
    targets = {'src/core/tableaux.py': 'def mesure():\n    return 40\n',
               'tests/test_tableaux.py': 'def test_mesure():\n    assert mesure() == 35\n'}
    docs = {'AGENTS.md': 'R\u00e8gle : conserver les tests.', 'TASKS.md': 'Autres chantiers. ' * 1000,
            'docs/ROADMAP.md': 'Autres travaux. ' * 1500}
    for name, content in (targets | docs).items():
        path = world.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
    sh(world.root, 'add', '--', *(targets | docs))
    sh(world.root, 'commit', '-m', 'sources exactes')
    revision = sh(world.root, 'rev-parse', 'HEAD')
    # The uncommitted file must never be used as evidence.
    (world.root / 'src/core/tableaux.py').write_text('UNCOMMITTED', encoding='utf-8')
    seen = []
    def respond(cwd, prompt):
        body = json.loads(prompt.rsplit('--- DONN\u00c9ES ---\n', 1)[1])
        seen.append(body)
        ids = [key for key, value in body['sources'].items()
               if value['reference'].split(':', 1)[-1] in targets]
        payload = {f: [] for f in Store.FRAMING_FIELDS + ('proposal','critique','choices','method')}
        return payload | {'objective': 'Corriger le calcul', 'sources': ids, 'acceptance': ['35 attendu'],
                          'lots': ['Corriger et tester'], 'etapes': ['1 | simple | src/core/tableaux.py, tests/test_tableaux.py | -']}
    pool = AgentPool(world.tmp / 'explicit-agents.json', [Scripted('dev', frame=respond)])
    pool.set_coordinator('dev')
    method = {'text': '[exigences]\nM1 : garder les calculs exacts',
              'items': [{'id': 'M1', 'state': 'actif', 'phase': 'exigences', 'text': 'Garder les calculs exacts'}]}
    manifest = {}
    fid, _ = reflect(world.store, world.project, world.root,
                    'Corriger seulement src/core/tableaux.py et tests/test_tableaux.py : 35 attendu, garder les tests.',
                    pool, method=method, manifest=manifest)
    observed = {v['reference']: v['text'] for v in seen[0]['sources'].values()}
    assert list(observed)[:2] == [revision + ':' + name for name in targets]
    assert all(observed[revision + ':' + name] == value for name, value in targets.items())
    assert revision + ':AGENTS.md' in observed and 'M1' in seen[0]['project_method']
    assert set(world.store.framings(world.project)[-1]['payload']['sources']) == {revision + ':' + name for name in targets}
    assert not set(targets) & manifest['sources'].keys()  # code is not an unchanged documentary proof
    assert world.store.missions(world.project) == []


def test_local_explicit_source_budget_cannot_be_bypassed_by_opportunistic_annex(world, monkeypatch):
    import reflection
    from test_orchestrator import sh
    targets = {'src/large.py': 'x' * 3000, 'tests/test_large.py': 'assert True\n'}
    for name, content in targets.items():
        path = world.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
    sh(world.root, 'add', '--', *targets)
    sh(world.root, 'commit', '-m', 'bounded code')
    seen = []
    class Local(Scripted):
        local = True
        def context_budget(self, mode=None):
            return {'max_input_chars': 2000}
    def respond(cwd, prompt):
        body = json.loads(prompt.rsplit('--- DONN\u00c9ES ---\n', 1)[1])
        seen.append((prompt, body))
        assert 'src/large.py' in ' '.join(body['missing_sources'])
        assert 'x' * 3000 not in prompt
        return {key: [] for key in ('sources','requirements','assumptions','exclusions','risks',
                                    'dependencies','questions','missing_sources')}
    local = Local('local-cadre', frame=respond)
    pool = AgentPool(world.tmp / 'explicit-local-agents.json', [local])
    pool.set_coordinator(local.id)
    fid, _ = reflect(world.store, world.project, world.root,
                    'Corriger seulement src/large.py et tests/test_large.py et tester.', pool,
                    method={'text':'R\u00e8gles actives', 'items': []})
    assert seen and all('[Fichiers locaux autoris\u00e9s transmis comme contexte :]' in p for p,_ in seen)
    payload = world.store.framings(world.project)[-1]['payload']
    assert not payload['lots'] and any('src/large.py' in m for m in payload['missing_sources'])
    assert world.store.missions(world.project) == []

def test_reflection_manifest_distinguishes_survey_from_fully_transmitted_sources(world):
    docs = {'TASKS.md': '# Suivi\n- Travail',
            'README.md': 'Règle courte',
            'docs/DETAIL.md': 'Détail volumineux. ' * 1000}
    survey = {'text': 'Référentiel', 'items': [], 'releve': {
        'R1': {'source': 'TASKS.md', 'texte': 'Travail', 'genre': 'item', 'ligne': 2}},
        'releve_documents': ['TASKS.md']}
    manifest, request = _manifest_world(world, docs, method=survey)
    assert 'Travail' in request['releve']
    assert 'README.md' in manifest['sources']
    assert 'TASKS.md' not in manifest['sources'] and 'docs/DETAIL.md' not in manifest['sources']


def test_reflection_manifest_does_not_certify_byte_budget_excerpts(world):
    manifest, request = _manifest_world(world, {'README.md': 'Règle immense. ' * 4000,
                                               'docs/Court.md': 'Source entière'})
    assert 'README.md' not in manifest['sources']
    assert 'docs/Court.md' in manifest['sources']
    assert any('README.md: partiel' in note for note in request['absent_documents'])


def test_reflection_manifest_does_not_certify_compacted_document(world):
    manifest, request = _manifest_world(world, {'README.md': 'Règle utile. ' * 500})
    assert 'README.md' not in manifest['sources']
    assert any('[Extrait' in s['text'] for s in request['sources'].values())


def test_reflection_manifest_does_not_certify_local_budget_omissions(world, monkeypatch):
    import reflection
    monkeypatch.setattr(reflection, '_local_context_budget', lambda *_: {'max_input_chars': 6000})
    monkeypatch.setattr(reflection, 'selectionner_sources',
                        lambda idea, sources, **_: ({}, [ref + ': différé' for ref in sources]))
    manifest, request = _manifest_world(world, {'README.md': 'Source locale'})
    assert 'README.md' not in manifest['sources']
    assert any('README.md: différé' in note for note in request['absent_documents'])


def test_reflection_manifest_keeps_exact_unchanged_source_without_resending(world):
    first, _ = _manifest_world(world, {'README.md': 'Texte unique et complet'})
    assert 'README.md' in first['sources']
    second, request = _manifest_world(world, {}, precedents=first['sources'])
    assert second['sources'] == first['sources']
    assert all('Texte unique et complet' not in s['text'] for s in request['sources'].values())


def test_reflection_incomplete_survey_does_not_exclude_its_source(world):
    docs = {'TASKS.md': '# Suivi\n- Premier\n- Détail non relevé'}
    survey = {'text': 'Référentiel', 'items': [], 'releve': {
        'R1': {'source': 'TASKS.md', 'texte': 'Premier', 'genre': 'item', 'ligne': 2}},
        'releve_documents': ['TASKS.md'], 'releve_incomplet': ['TASKS.md']}
    manifest, request = _manifest_world(world, docs, method=survey)
    assert any('Détail non relevé' in s['text'] for s in request['sources'].values())
    assert 'TASKS.md' in manifest['sources']


def _no_framing_call(world):
    def forbidden(*_):
        pytest.fail('Aucune IA ne doit recevoir des sources issues de deux révisions')
    agent = Scripted('dev', frame=forbidden)
    pool = AgentPool(world.tmp / 'race-agents.json', [agent])
    pool.set_coordinator('dev')
    return pool, agent


def test_reflection_refuses_sources_from_a_different_revision_before_call(world, monkeypatch):
    import reflection
    from test_orchestrator import sh
    original = reflection.collect_project
    def changed(root, *args, **kwargs):
        (world.root / 'TASKS.md').write_text('Nouvelle révision', encoding='utf-8')
        sh(world.root, 'add', '--', 'TASKS.md')
        sh(world.root, 'commit', '-m', 'concurrent')
        return original(root, *args, **kwargs)
    monkeypatch.setattr(reflection, 'collect_project', changed)
    pool, agent = _no_framing_call(world)
    with pytest.raises(ValueError, match='révision'):
        reflect(world.store, world.project, world.root, 'Demande', pool)
    assert not agent.calls and not world.store.framings(world.project)


def test_reflection_refuses_a_revision_change_during_preparation_before_call(world, monkeypatch):
    import reflection
    from test_orchestrator import sh
    original = reflection.local_state
    def changed(root, *args, **kwargs):
        (world.root / 'TASKS.md').write_text('Nouvelle révision', encoding='utf-8')
        sh(world.root, 'add', '--', 'TASKS.md')
        sh(world.root, 'commit', '-m', 'concurrent')
        return original(root, *args, **kwargs)
    monkeypatch.setattr(reflection, 'local_state', changed)
    pool, agent = _no_framing_call(world)
    with pytest.raises(ValueError, match='révision'):
        reflect(world.store, world.project, world.root, 'Demande', pool)
    assert not agent.calls and not world.store.framings(world.project)


def test_reflection_refuses_survey_from_earlier_revision_before_call(world):
    from test_orchestrator import sh
    old = sh(world.root, 'rev-parse', 'HEAD')
    (world.root / 'TASKS.md').write_text('Nouvelle révision', encoding='utf-8')
    sh(world.root, 'add', '--', 'TASKS.md')
    sh(world.root, 'commit', '-m', 'concurrent')
    pool, agent = _no_framing_call(world)
    method = {'text': 'Référentiel', 'items': [], 'releve': {}, 'releve_revision': old}
    with pytest.raises(ValueError, match='révision'):
        reflect(world.store, world.project, world.root, 'Demande', pool, method=method)
    assert not agent.calls and not world.store.framings(world.project)


_EXPLICIT_WORK = (
    "Complète les fonctions suivantes dans le projet existant. "
    "1) ticket.py : ticket(lignes) reçoit les lignes en centimes et rend un texte, "
    "une ligne par article suivie du total. "
    "2) stock.py : retirer(nom, quantite) refuse un stock insuffisant sans le modifier. "
    "3) export.py : exporter(lignes, chemin) écrit un CSV UTF-8 séparé par des points-virgules. "
    "Chaque module a ses tests. Ne change pas caisse.py, uniquement les fichiers indiqués."
)
_GENERIC_DEMANDS = [
    "Quelles sont les exigences spécifiques pour les fonctions ticket.py, stock.py et export.py ?",
    "Quelles sont les limites et contraintes à respecter lors de l'implémentation de ces fonctions ?",
    "Quelles sont les fonctionnalités attendues pour chaque module et comment elles devraient être testées ?",
]


def test_generic_empty_framing_is_rejected_for_relay(project):
    store, pid = project
    rejected = []
    with pytest.raises(AgentError) as err:
        analyze(store, pid, _EXPLICIT_WORK, {"spec": "Contrats connus."}, [],
                lambda *_: response(sources=["S1"], questions=_GENERIC_DEMANDS),
                on_rejected=rejected.append)
    assert err.value.kind == "invalid"
    assert rejected[-1]["reason"] == "redundant_generic_questions"
    assert store.framings(pid) == []


@pytest.mark.parametrize("idea,questions,lots,missing", [
    ("Faire une caisse", _GENERIC_DEMANDS, [], []),
    (_EXPLICIT_WORK, ["Faut-il arrondir les demi-centimes vers le haut ou vers zéro ?"], [], []),
    (_EXPLICIT_WORK, ["Quelles sont les limites et contraintes de sécurité ?"], [], []),
    (_EXPLICIT_WORK, _GENERIC_DEMANDS, ["Créer les modules."], []),
    (_EXPLICIT_WORK, _GENERIC_DEMANDS, [], ["Contrat externe manquant"]),
])
def test_generic_rejection_keeps_genuine_questions_and_partial_evidence(idea, questions, lots, missing):
    from framing import _redundant_questions_without_plan
    assert not _redundant_questions_without_plan(idea, {"questions": questions, "lots": lots, "missing_sources": missing})


def test_generic_empty_framing_relays_to_other_agent(world):
    def frame(name):
        def answer(cwd, prompt):
            data = {field: [] for field in Store.FRAMING_FIELDS + ("proposal", "critique", "choices")}
            data.update(objective="Contrats", acceptance=["Tests"], lots=["Modules et tests."] if name=="relais" else [],
                        questions=[] if name=="relais" else _GENERIC_DEMANDS)
            return data
        return answer
    agents = [Scripted(n, advanced=True, frame=frame(n)) for n in ("coord", "interdit", "relais")]
    key, agent = reflect(world.store, world.project, world.root, _EXPLICIT_WORK, chosen(world, agents))
    assert agent == "relais" and [a.calls for a in agents] == [["frame"], [], ["frame"]]
    assert [f["id"] for f in world.store.framings(world.project)] == [key]

@pytest.mark.parametrize('bad', [None, 'absent', 'oversize', 'secret'])
def test_local_explicit_sources_are_collected_across_bounded_chunks(world, bad):
    from collections import defaultdict
    import re
    from framing import CHUNK_SCHEMA
    from test_orchestrator import sh
    targets = {'src/core/tableaux.py': '#' + 'x' * 4713 + '\n',
               'tests/test_tableaux.py': '#' + 'y' * 3436 + '\n'}
    if bad == 'absent':
        targets.pop('tests/test_tableaux.py')
    elif bad == 'oversize':
        targets['tests/test_tableaux.py'] = '#' + 'y' * 26000 + '\n'
    elif bad == 'secret':
        targets['tests/test_tableaux.py'] = 'api_key = "sk-' + 'f' * 48 + '"\n'
    for name, content in targets.items():
        path = world.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding='utf-8')
    sh(world.root, 'add', '--', *targets)
    sh(world.root, 'commit', '-m', 'bounded code')
    seen, pieces = [], defaultdict(list)
    class Local(Scripted):
        local = True
        def context_budget(self, mode=None):
            return {'max_input_chars': 6000, 'num_ctx': 4096, 'max_num_ctx': 6144}
    def respond(cwd, prompt):
        body = json.loads(prompt.rsplit('--- DONN\u00c9ES ---\n', 1)[1])
        seen.append((prompt, body))
        if 'chunk' in body:
            for k, v in body['sources'].items():
                pieces[v['reference']].append(re.sub(r'^\[partie \d+/\d+\]\n', '', v['text']))
            notes = {k: list(body['sources']) if k == 'sources' else [] for k in CHUNK_SCHEMA['required']}
            notes['assumptions'] = [f'{k}: code nomm explicitement dans la demande.' for k, v in body['sources'].items() if v['reference'].split(':', 1)[-1] in targets]
            return notes
        payload = {f: [] for f in Store.FRAMING_FIELDS + ('proposal','critique','choices','method')}
        return payload | body.get('extracted', {}) | {'objective': 'Corriger le calcul', 'sources': list(body.get('sources_index', {})),
                          'acceptance': ['35 attendu'], 'lots': ['Corriger et tester.'],
                          'etapes': ['1 | simple | src/core/tableaux.py, tests/test_tableaux.py | -']}
    local = Local('local-cadre', frame=respond)
    pool = AgentPool(world.tmp / 'explicit-chunks-agents.json', [local])
    pool.set_coordinator(local.id)
    reflect(world.store, world.project, world.root,
            'Corriger seulement src/core/tableaux.py et tests/test_tableaux.py, tests/test_tableaux.py et tester.',
            pool, method={'text':'Règles actives', 'items': []})
    assert seen and all('[Fichiers locaux autoris\u00e9s transmis comme contexte :]' in p for p,_ in seen)
    payload = world.store.framings(world.project)[-1]['payload']
    code = {ref.split(':', 1)[1]: ''.join(parts) for ref, parts in pieces.items() if ':' in ref}
    assert code['src/core/tableaux.py'] == targets['src/core/tableaux.py']
    if bad is None:
        assert code['tests/test_tableaux.py'] == targets['tests/test_tableaux.py']
        assert not any('source explicite' in m for m in payload['missing_sources'])
        assert payload['lots'] == ['Corriger et tester.']
    else:
        assert 'tests/test_tableaux.py' not in code
        assert any('tests/test_tableaux.py' in m for m in payload['missing_sources'])
        assert not payload['lots']
    assert world.store.missions(world.project) == []

@pytest.mark.parametrize('strict', [False, True])
def test_direct_framing_missing_named_evidence_cannot_submit_a_plan(project, strict):
    store, pid = project
    analyze(store, pid, 'Corriger le calcul', {'source':'Code existant'}, ['test absent'],
            lambda *_: response(sources=['S1'], lots=['Corriger le calcul.']),
            require_complete_sources=strict)
    payload = store.framings(pid)[-1]['payload']
    assert payload['sources'] == ['source']
    assert payload['missing_sources'] == ['test absent']
    assert payload['lots'] == ([] if strict else ['Corriger le calcul.'])
    assert store.missions(pid) == []

@pytest.mark.parametrize('case', ['empty', 'partial', 'strict', 'advanced_only', 'synthesis_budget', 'relay_bad', 'partial_bad', 'relay_unavailable'])
def test_explicit_code_reference_only_relay_is_bounded_and_authorised(world, case):
    from agents import STANDARD
    from framing import CHUNK_SCHEMA
    from reflection import niveau_cadrage
    from test_orchestrator import sh
    targets = {'src/core/tableaux.py': 'def mesure():\n    return 40\n#' + 'x'*4685 + '\n',
               'tests/test_tableaux.py': 'def test_mesure():\n    assert mesure() == 35\n#' + 'y'*3390 + '\n'}
    for name, text in targets.items():
        path = world.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
    sh(world.root, 'add', '--', *targets)
    sh(world.root, 'commit', '-m', 'bounded code relay')
    local_calls, relay_calls, advanced_calls, rejected = [], [], [], []
    class Local(Scripted):
        local = True
        def __init__(self):
            super().__init__('qwen', advanced=False, frame=local_answer)
            self.subscription = False
        def context_budget(self, mode=None):
            return {'max_input_chars': 6000, 'num_ctx': 4096, 'max_num_ctx': 6144}
    class Normal(Scripted):
        def levels(self):
            return [STANDARD]
    def body(prompt):
        return json.loads(prompt.rsplit('--- DONN\u00c9ES ---\n',1)[1])
    def notes(data, wanted):
        return {k: list(data['sources']) if k == 'sources' else
                [f'{s}: la valeur actuelle ou le témoin demandé figure dans le fichier.' for s in wanted]
                if k == 'assumptions' else [] for k in CHUNK_SCHEMA['required']}
    def local_answer(cwd, prompt):
        data = body(prompt); local_calls.append(data)
        assert 'chunk' in data, 'synthèse hors contexte ne doit pas revenir au local'
        named = set(data['sources']) & {'S1','S2'}
        if case in ('synthesis_budget','relay_unavailable'):
            return notes(data, sorted(named))
        if case in ('partial','partial_bad') and 'S1' in named:
            return notes(data, ['S1'])
        invalid = notes(data, [])
        if not named:
            invalid['requirements'] = list(data['sources'])  # reference-only pseudo-requirements
        return invalid
    def relay_answer(cwd, prompt):
        data = body(prompt); relay_calls.append(data)
        if case == 'relay_unavailable':
            raise AgentError('unavailable', 'relais simulé indisponible')
        if 'chunk' in data:
            return notes(data, [] if case == 'partial_bad' else sorted(set(data['sources']) & {'S1','S2'}))
        fields = {f: [] for f in Store.FRAMING_FIELDS + ('proposal','critique','choices','method')}
        known = data.get('extracted', {})
        sources = list(data.get('sources_index', data.get('sources', {})))
        if case == 'relay_bad':
            known = {'requirements':['S1','S2']}
        elif not known:
            known = {'assumptions':['S1: mesure renvoie 40.', 'S2: test exige 35.']}
        return fields | known | {'objective':'Corriger le calcul', 'sources':sources,
                                'lots':['Corriger le calcul et tester.'], 'acceptance':['35 attendu'],
                                'etapes':['1 | simple | src/core/tableaux.py, tests/test_tableaux.py | -']}
    def advanced_answer(*args):
        advanced_calls.append(True)
        pytest.fail('un modèle avancé ne doit pas suppléer ce cadrage ordinaire')
    local = Local()
    normal = Normal('sonnet', frame=relay_answer)
    advanced = Scripted('opus', frame=advanced_answer)
    pool = AgentPool(world.tmp/'relay-agents.json', [local, advanced] if case == 'advanced_only' else [local, normal, advanced])
    pool.set_coordinator(local.id)
    idea = 'Corriger seulement src/core/tableaux.py et tests/test_tableaux.py et tester.'
    assert niveau_cadrage(idea) <= STANDARD
    # A full reference which intentionally exceeds the local synthesis window.
    method = {'text': 'Règles actives. '*550, 'items': []}
    import reflection
    original = reflection.rejection_handler
    # Keep the existing metadata journal (the test also captures reasons).
    def handler(directory, project_id, measures, watch=None):
        wrapped = original(directory, project_id, measures, watch)
        def log(event):
            rejected.append(event['reason']); wrapped(event)
        return log
    from unittest.mock import patch
    with patch.object(reflection, 'rejection_handler', handler):
        fid, author = reflect(world.store, world.project, world.root, idea, pool,
                              method=method, choix_gratuit=(idea,'exigence' if case == 'strict' else 'preference'))
    payload = world.store.framings(world.project)[-1]['payload']
    assert local_calls and not advanced_calls
    if case in ('strict','advanced_only','relay_bad','partial_bad','relay_unavailable'):
        assert not payload['lots']
        if case != 'relay_unavailable':
            assert payload['missing_sources']
        assert author == local.id
        if case in ('strict','advanced_only'):
            assert not relay_calls
        else:
            assert len(relay_calls) == 1
        if case in ('partial_bad','relay_unavailable'):
            assert any(line.startswith('S1:') for line in payload['assumptions'])
    else:
        assert payload['lots'] == ['Corriger le calcul et tester.']
        assert not payload['missing_sources'] and author == normal.id
        if case == 'empty':
            assert len(relay_calls)==1 and 'sources' in relay_calls[0] and 'chunk' not in relay_calls[0]
            assert relay_calls[0]['project_method'] == method['text']
        elif case == 'partial':
            assert all('S1' not in r['sources'] for r in relay_calls if 'chunk' in r), 'repeat useful code chunk'
            assert 'extracted' in relay_calls[-1]
        else:
            assert len(relay_calls)==1 and 'extracted' in relay_calls[0]
    if case not in ('synthesis_budget','relay_unavailable'):
        assert 'non_substantive_chunk_notes' in rejected
    assert world.store.missions(world.project) == []

@pytest.mark.parametrize('bad', ['S1', 'S1, S2', '[S1 / S2]', 'S1 – S2.'])
def test_direct_named_framing_does_not_promote_reference_only_notes(project, bad):
    store,pid = project
    analyze(store,pid,'Corriger le calcul',{'source':'Code existant','test':'Test existant'},[],
            lambda *_: response(sources=['S1','S2'], requirements=[bad,'Conserver le calcul exact.'], lots=['Corriger.']),
            require_complete_sources=True, named_source_refs=('source','test'))
    payload = store.framings(pid)[-1]['payload']
    assert payload['requirements'] == ['Conserver le calcul exact.']
    assert not payload['lots'] and payload['missing_sources']
