"""Regression tests for D65 (reprise lineage) and D68 (rejected framing replies)."""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest

import coordinator
import framing


def _load_coordination_service(monkeypatch):
    """Import CoordinationService; stub workspace.action_of only when Windows relay is absent."""
    try:
        import workspace  # noqa: F401
    except ImportError:
        ws = types.ModuleType('workspace')

        class _Action:
            def __init__(self, action_id):
                self.id = action_id

        ws.action_of = lambda idea: _Action('reprise') if str(idea).startswith('Reprendre') else None
        monkeypatch.setitem(sys.modules, 'workspace', ws)

    src_dir = str(Path(__file__).resolve().parents[1] / 'src')
    if src_dir not in sys.path:
        monkeypatch.syspath_prepend(src_dir)
    from ai_coordinator_gui.services.coordination import CoordinationService
    return CoordinationService


def test_d65_est_reprise_preserves_lineage_and_handles_cycles(monkeypatch):
    service_cls = _load_coordination_service(monkeypatch)

    class _FakeStore:
        def __init__(self, rows):
            self._rows = rows

        def framings(self, project_id):
            return self._rows

    svc = object.__new__(service_cls)
    svc.store = _FakeStore([
        {'id': 'f1', 'idea': 'Reprendre l\'existant : analyser les documents.', 'parent_id': None},
        {'id': 'f2', 'idea': 'Ajoute la contrainte de compatibilité.', 'parent_id': 'f1'},
        {'id': 'f3', 'idea': 'Autre correction mineure.', 'parent_id': 'f2'},
        {'id': 'g1', 'idea': 'Nouvelle fonctionnalité simple.', 'parent_id': None},
        {'id': 'c1', 'idea': 'Cycle A', 'parent_id': 'c2'},
        {'id': 'c2', 'idea': 'Cycle B', 'parent_id': 'c1'},
    ])

    assert svc._est_reprise('p', 'Reprendre l\'existant : test', None) is True
    assert svc._est_reprise('p', 'Correction sans mot-clé', 'f1') is True
    assert svc._est_reprise('p', 'Correction de 2e niveau', 'f2') is True
    assert svc._est_reprise('p', 'Correction de 3e niveau', 'f3') is True
    assert svc._est_reprise('p', 'Correction sur demande normale', 'g1') is False
    assert svc._est_reprise('p', 'Demande normale', None) is False
    assert svc._est_reprise('p', 'Cycle', 'c1') is False


@pytest.mark.parametrize(
    'raw,expected_reason,expected_msg',
    [
        ('x' * 25000, 'oversized', 'trop longue (25000 > 24000'),
        ('{not valid json', 'invalid_json:', 'JSON incomplet ou illisible'),
        (12345, 'non_str', 'type inattendu'),
    ],
)
def test_d68_analyze_reports_actionable_error_and_notifies_callback(tmp_path, raw, expected_reason, expected_msg):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    events = []

    with pytest.raises(ValueError) as exc_info:
        framing.analyze(
            store, pid, 'idea', {'sha:README.md': 'hello'}, [],
            lambda r, d: raw,
            on_rejected=events.append,
        )

    msg = str(exc_info.value)
    assert expected_msg in msg
    assert 'Renvoyez votre demande' not in msg
    assert len(events) == 1
    assert events[0]['project_id'] == pid
    assert events[0]['reason'].startswith(expected_reason)
    assert events[0]['max_answer'] == 24000


def test_d68_callback_failure_does_not_mask_original_error(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))

    def _boom(_event):
        raise RuntimeError('disk full')

    with pytest.raises(ValueError, match='trop longue'):
        framing.analyze(
            store, pid, 'idea', {'sha:README.md': 'hello'}, [],
            lambda r, d: 'z' * 25000,
            on_rejected=_boom,
        )


def test_d68_archive_rejected_redacts_secrets_and_writes_json(tmp_path):
    raw = '{"partial": "ok", "api_key": "SUPER_SECRET_123", "token": "TOK_456"}'
    out = framing.archive_rejected(tmp_path, 'proj-1', 'invalid_json: truncated', raw, max_answer=24000)

    assert out.is_file()
    data = json.loads(out.read_text(encoding='utf-8'))
    assert data['project_id'] == 'proj-1'
    assert data['reason'] == 'invalid_json: truncated'
    assert data['length'] == len(raw)
    assert data['max_answer'] == 24000
    assert 'SUPER_SECRET_123' not in data['response']
    assert 'TOK_456' not in data['response']

def test_rejected_consumption_is_separate_and_unknown_is_not_zero(tmp_path):
    one = framing.archive_rejected(tmp_path, 'p', 'oversized', 'private',
        metadata_only=True, measure={'duration_s': 12, 'sent_chars': 90, 'cost': 0.0,
                                      'usage': {'input_tokens': 100, 'output_tokens': 20}})
    framing.archive_rejected(tmp_path, 'p', 'invalid_json', '', metadata_only=True)
    framing.archive_rejected(tmp_path, 'other', 'invalid_json', '', metadata_only=True)
    (one.parent / 'broken.json').write_text('{', encoding='utf-8')
    data = json.loads(one.read_text(encoding='utf-8'))
    assert 'response' not in data and 'private' not in one.read_text(encoding='utf-8')
    result = framing.rejected_costs(tmp_path, 'p')
    assert result['appels'] == 2 and result['illisibles'] == 1
    assert result['connus'] == {'duration_s': 12, 'tokens_in': 100, 'tokens_out': 20, 'cost': 0}
    assert result['inconnus'] == {k: 1 for k in result['connus']}


def test_two_invalid_field_replies_count_twice(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    events = []
    with pytest.raises(ValueError):
        framing.analyze(store, pid, 'idea', {}, [], lambda *_: '{}', repair=True,
                        on_rejected=events.append)
    assert [event['reason'] for event in events] == ['invalid_fields', 'invalid_fields']
    assert all(event['length'] == 2 for event in events)


def _chunk_reply(sid, **extra):
    data = {field: [] for field in framing.CHUNK_SCHEMA['required']}
    data.update(sources=[sid], requirements=[f'Exigence de {sid}'])
    data.update(extra)
    return json.dumps(data, ensure_ascii=False)


def test_d68_no_silent_trimming_when_consolidation_exceeds_budget(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    notes = [f'Risque distinct {i}: ' + 'détail non abrégé ' * 14 for i in range(12)]
    seen = []

    def provider(rules, data):
        request = json.loads(data)
        seen.append(request)
        if 'chunk' in request:
            return _chunk_reply(next(iter(request['sources'])), risks=notes)
        pytest.fail('Les notes ne doivent pas être tronquées pour appeler la synthèse')

    fid = framing.analyze(store, pid, 'Demande', {'rev:doc.md': 'texte pertinent\n' * 180}, [],
                          provider, max_input_chars=2100, chunk_sources=True)
    result = next(row['payload'] for row in store.framings(pid) if row['id'] == fid)
    assert len(seen) > 1
    assert set(result['risks']) == {' '.join(n.split()) for n in notes}
    assert not result['lots']


@pytest.mark.parametrize('bad_synthesis', ['{incomplete', '{}', 'x' * 25001])
def test_d68_rejected_synthesis_keeps_all_valid_chunks_not_paid_twice(tmp_path, bad_synthesis):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    calls, events = [], []
    def provider(rules, data):
        request = json.loads(data)
        calls.append(request)
        if 'chunk' in request:
            sid = next(iter(request['sources']))
            return _chunk_reply(sid)
        return bad_synthesis

    fid = framing.analyze(store, pid, 'Cadrage', {'rev:a.md': 'a' * 1500, 'rev:b.md': 'b' * 1500}, [],
                          provider, max_input_chars=3600, chunk_sources=True, repair=True,
                          on_rejected=events.append)
    result = next(row['payload'] for row in store.framings(pid) if row['id'] == fid)
    assert set(result['requirements']) == {'Exigence de S1', 'Exigence de S2'}
    assert len([r for r in calls if 'chunk' not in r]) == 1
    assert len(events) == 1
    assert not result['lots'] and any('locale déterministe' in a for a in result['assumptions'])


def test_d68_invalid_chunk_cannot_disappear_or_trigger_replay(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    calls, events = [], []
    def provider(rules, data):
        request = json.loads(data)
        calls.append(request)
        if 'chunk' not in request:
            pytest.fail('Ne pas produire un plan à partir de lots incomplets')
        sid = next(iter(request['sources']))
        return '{}' if sid == 'S2' else _chunk_reply(sid)

    fid = framing.analyze(store, pid, 'Cadrage', {f'rev:{c}.md': c * 1500 for c in 'abc'}, [],
                          provider, max_input_chars=2800, chunk_sources=True,
                          on_rejected=events.append)
    result = next(row['payload'] for row in store.framings(pid) if row['id'] == fid)
    assert set(result['requirements']) == {'Exigence de S1', 'Exigence de S3'}
    assert any('rev:b.md' in m for m in result['missing_sources'])
    assert events and all(e['reason'] == 'invalid_chunk_fields' for e in events)
    assert not result['lots']
    assert all(c.get('chunk') for c in calls)
    assert len({c['chunk'] for c in calls}) == len(calls)
    assert store.missions(pid) == []
    with pytest.raises(ValueError, match='missing sources'):
        store.decide_framing(fid, 'approved', 'user', 'ok')


def test_d65_incomplete_reprise_is_not_reused_as_unchanged(monkeypatch):
    service = object.__new__(_load_coordination_service(monkeypatch))
    import framing_sources
    monkeypatch.setattr(framing_sources, 'etat_sources', lambda *_: {'inchange': True})
    row = {'id': 'draft', 'payload': {'missing_sources': ['rev:b.md : lot 2 non analysé']}}
    service._reprise = lambda *_: ({'inventaire': {'a.md': 'oid'}, '_reference_inchangee': True}, row)
    assert service.reprise_inchangee('p', 'repo') is None
    row['payload']['missing_sources'] = []
    assert service.reprise_inchangee('p', 'repo') is row


def test_d68_restarts_exact_partial_request_reusing_only_valid_chunks(tmp_path):
    database = tmp_path / 'test.db'
    store = coordinator.Store(database)
    pid = store.add_project('Test', str(tmp_path))
    sources = {f'rev:{c}.md': c * 1500 for c in 'abc'}
    calls = []
    def interrupted(rules, data):
        request = json.loads(data)
        sid = next(iter(request['sources']))
        calls.append(sid)
        return '{cut' if sid == 'S2' else _chunk_reply(sid, assumptions=['token=NOT_A_PUBLIC_VALUE'])
    framing.analyze(store, pid, 'Identique', sources, [], interrupted,
                    max_input_chars=2800, chunk_sources=True)
    assert {'S1', 'S2', 'S3'} == set(calls)
    saved = list((tmp_path / 'reprises' / pid).glob('cadrage-lots-*.json'))
    assert len(saved) == 1
    assert 'NOT_A_PUBLIC_VALUE' not in saved[0].read_text(encoding='utf-8')
    assert '{cut' not in saved[0].read_text(encoding='utf-8')
    resumed = []
    def complete(rules, data):
        request = json.loads(data)
        if 'chunk' in request:
            sid = next(iter(request['sources']))
            resumed.append(sid)
            return _chunk_reply(sid)
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final['objective'] = 'Cadrage complet'
        # A complete synthesis must carry each extracted note, including the
        # redacted assumptions from the restored chunks.
        final.update(request['extracted'])
        return json.dumps(final, ensure_ascii=False)
    reopened = coordinator.Store(database)
    fid = framing.analyze(reopened, pid, 'Identique', sources, [], complete,
                          max_input_chars=2800, chunk_sources=True)
    result = next(row['payload'] for row in reopened.framings(pid) if row['id'] == fid)
    assert resumed and set(resumed) == {'S2'}
    assert set(result['requirements']) == {'Exigence de S1', 'Exigence de S2', 'Exigence de S3'}
    assert not result['missing_sources']
    assert not saved[0].exists()


def test_d68_changed_request_cannot_reuse_old_chunk_proof(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    sources = {'rev:a.md': 'texte ' * 500, 'rev:b.md': 'autre ' * 400}
    seen = []
    def provider(rules, data):
        request = json.loads(data)
        if 'chunk' not in request:
            return '{bad-synthesis'
        sid = next(iter(request['sources']))
        seen.append((request['idea'], sid))
        return _chunk_reply(sid)
    for idea in ('Première demande', 'Nouvelle demande'):
        framing.analyze(store, pid, idea, sources, [], provider,
                        max_input_chars=2800, chunk_sources=True)
    assert {sid for idea, sid in seen if idea == 'Première demande'} == {'S1','S2'}
    assert {sid for idea, sid in seen if idea == 'Nouvelle demande'} == {'S1','S2'}


def test_d68_cancel_before_draft_preserves_complete_chunks_for_restart(tmp_path):
    from agents import AgentError
    database = tmp_path / 'test.db'
    store = coordinator.Store(database)
    pid = store.add_project('Test', str(tmp_path))
    sources = {'rev:a.md': 'a' * 1500, 'rev:b.md': 'b' * 1500}
    first = []
    def interrupted(rules, data):
        request = json.loads(data)
        sid = next(iter(request['sources']))
        first.append(sid)
        if sid == 'S2':
            raise AgentError('cancelled', 'Interrompu')
        return _chunk_reply(sid)
    with pytest.raises(AgentError) as caught:
        framing.analyze(store, pid, 'Identique', sources, [], interrupted,
                        max_input_chars=2800, chunk_sources=True)
    assert caught.value.kind == 'cancelled'
    assert store.framings(pid) == []
    second = []
    def complete(rules, data):
        request = json.loads(data)
        if 'chunk' in request:
            sid = next(iter(request['sources']))
            second.append(sid)
            return _chunk_reply(sid)
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(objective='Terminé', requirements=request['extracted']['requirements'], sources=request['extracted']['sources'])
        return json.dumps(final)
    reopened = coordinator.Store(database)
    framing.analyze(reopened, pid, 'Identique', sources, [], complete,
                    max_input_chars=2800, chunk_sources=True)
    assert 'S1' in first and 'S2' in first
    assert second and set(second) == {'S2'}


def test_d68_context_split_preserves_all_short_sources(tmp_path):
    from agents import AgentError
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    seen = []
    def provider(rules, data):
        request = json.loads(data)
        if 'chunk' not in request:
            payload = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
            payload.update(objective='Terminé', requirements=request['extracted']['requirements'], sources=request['extracted']['sources'])
            return json.dumps(payload)
        sids = list(request['sources'])
        seen.append(sids)
        if len(sids) > 1:
            raise AgentError('context_limit', 'contexte insuffisant')
        return _chunk_reply(sids[0])
    framing.analyze(store, pid, 'Analyse courte', {'rev:a.md':'a', 'rev:b.md':'b', 'rev:c.md':'c'}, [],
                    provider, max_input_chars=1000, chunk_sources=True)
    result = store.framings(pid)[0]['payload']
    assert any(len(sids) > 1 for sids in seen)
    assert set(result['requirements']) == {'Exigence de S1','Exigence de S2','Exigence de S3'}
    assert not result['missing_sources']


def test_d68_changed_source_invalidates_old_chunk_proof(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    seen = []
    def provider(rules, data):
        request = json.loads(data)
        if 'chunk' not in request:
            return '{}'
        sid = next(iter(request['sources']))
        seen.append(sid)
        return _chunk_reply(sid)
    sources = {'rev:a.md': 'texte ' * 500, 'rev:b.md': 'autre ' * 400}
    framing.analyze(store, pid, 'Identique', sources, [], provider,
                    max_input_chars=2800, chunk_sources=True)
    seen.clear()
    sources['rev:a.md'] += 'modification'
    framing.analyze(store, pid, 'Identique', sources, [], provider,
                    max_input_chars=2800, chunk_sources=True)
    assert set(seen) == {'S1','S2'}


def test_d68_adapter_rejected_schema_keeps_its_own_measure_not_previous_chunk(tmp_path):
    from agents import Agent, AgentError
    from reflection import _AgentProvider
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    measures, events = [], []
    class Local(Agent):
        id, label, subscription, local = 'local-test', 'Local test', False, True
        def context_budget(self, mode):
            return {'max_input_chars': 2800}
        def _run(self, prompt, cwd, mode, schema, timeout, cancel):
            request = json.loads(prompt.rsplit('--- DONNÉES ---\n', 1)[1])
            sid = next(iter(request['sources']))
            if sid == 'S2':
                return 'unknown_secret_body', {}, 0.0, {'input_tokens': 222, 'output_tokens': 44, 'model': 'demo'}
            reply = _chunk_reply(sid)
            return reply, json.loads(reply), None, {'input_tokens': 111, 'output_tokens': 22, 'model': 'demo'}
    prov = _AgentProvider(Local(), tmp_path, None, measures, gratuit='exigence')
    framing.analyze(store, pid, 'Test', {'rev:a.md': 'a' * 1500, 'rev:b.md': 'b' * 1500}, [], prov,
                    on_rejected=events.append)
    assert events and all(e['reason'] == 'provider_invalid' for e in events)
    assert all(e['raw'] is None for e in events)
    assert all(e['measure']['usage']['input_tokens'] == 222 and e['measure']['cost'] == 0.0 for e in events)
    assert all(e['length'] == len('unknown_secret_body') for e in events)
    event = events[0]
    recorded = framing.archive_rejected(tmp_path, pid, event['reason'], event['raw'], metadata_only=True,
                                        measure=event['measure'], response_length=event['length'])
    archive = json.loads(recorded.read_text(encoding='utf-8'))
    assert archive['length'] == len('unknown_secret_body')
    assert archive['measure']['tokens_in'] == 222 and archive['measure']['cost'] == 0.0
    assert 'unknown_secret_body' not in recorded.read_text(encoding='utf-8')
    assert any(m['usage']['input_tokens'] == 111 for m in measures)
    assert sum(m['usage']['input_tokens'] == 222 for m in measures) == len(events)
    stored = store.framings(pid)[0]['payload']
    assert stored['requirements'] == ['Exigence de S1'] and stored['missing_sources']


def test_d68_rejection_journal_distinguishes_calls_with_same_clock_tick(tmp_path, monkeypatch):
    import time
    monkeypatch.setattr(time, 'monotonic_ns', lambda: 123)
    monkeypatch.setattr(time, 'strftime', lambda *_: 'same-tick')
    first = framing.archive_rejected(tmp_path, 'p', 'first', 'x', metadata_only=True)
    second = framing.archive_rejected(tmp_path, 'p', 'second', 'y', metadata_only=True)
    assert first != second
    assert json.loads(first.read_text(encoding='utf-8'))['reason'] == 'first'
    assert json.loads(second.read_text(encoding='utf-8'))['reason'] == 'second'
    assert framing.rejected_costs(tmp_path, 'p')['appels'] == 2


@pytest.mark.parametrize('omitted', ['sources', 'requirements', 'assumptions', 'exclusions',
                                    'risks', 'dependencies', 'questions'])
def test_d68_valid_json_cannot_silently_drop_a_chunk_note(tmp_path, omitted):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    calls, events = [], []
    notes = {'assumptions': ['Borne locale inconnue'], 'exclusions': ['Pas de dépense'],
             'risks': ['Limite 17'], 'dependencies': ['Prérequis X'],
             'questions': ['Quel format retenir ?']}

    def provider(rules, data):
        request = json.loads(data)
        calls.append(request)
        if 'chunk' in request:
            return _chunk_reply(next(iter(request['sources'])), **notes)
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(request['extracted'])
        final.update(objective='Plan incomplet', lots=['Action qui ne couvre pas toutes les notes.'])
        final[omitted] = []
        return json.dumps(final, ensure_ascii=False)

    fid = framing.analyze(store, pid, 'Cadrage', {'rev:a.md': 'a' * 1600, 'rev:b.md': 'b' * 1600}, [],
                          provider, max_input_chars=3800, chunk_sources=True, repair=True,
                          on_rejected=events.append)
    result = next(row['payload'] for row in store.framings(pid) if row['id'] == fid)
    assert len([r for r in calls if 'chunk' not in r]) == 1
    assert set(result['sources']) == {'rev:a.md', 'rev:b.md'}
    assert set(result['requirements']) == {'Exigence de S1', 'Exigence de S2'}
    for key, values in notes.items():
        assert all(result[key].count(v) == 1 for v in values)
    assert not result['lots']
    assert len(events) == 1 and events[0]['reason'] == 'incomplete_synthesis_notes'


def test_d68_chunk_declares_missing_source_no_synthesis_or_plan(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    calls = []

    def provider(rules, data):
        request = json.loads(data)
        calls.append(request)
        if 'chunk' in request:
            sid = next(iter(request['sources']))
            return _chunk_reply(sid, missing_sources=['Annexe technique absente'] if sid == 'S2' else [])
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(request['extracted'])
        final.update(objective='Plan imprudent', lots=['Faire malgré la pièce manquante.'], missing_sources=[])
        return json.dumps(final, ensure_ascii=False)

    fid = framing.analyze(store, pid, 'Cadrage', {'rev:a.md': 'a' * 1600, 'rev:b.md': 'b' * 1600}, [],
                          provider, max_input_chars=3800, chunk_sources=True)
    result = next(row['payload'] for row in store.framings(pid) if row['id'] == fid)
    assert all('chunk' in r for r in calls)
    assert result['missing_sources'] == ['Annexe technique absente']
    assert not result['lots']
    with pytest.raises(ValueError, match='missing sources'):
        store.decide_framing(fid, 'approved', 'user', 'ok')


def test_d68_case_sensitive_notes_and_duplicate_requirements(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    notes = ['Conserver le fichier A.py', 'Conserver le fichier a.py']
    events = []

    def provider(rules, data):
        request = json.loads(data)
        if 'chunk' in request:
            return _chunk_reply(next(iter(request['sources'])), requirements=notes)
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(request['extracted'])
        final.update(objective='Plan incohérent', lots=['Modifier les fichiers.'], requirements=[notes[0], notes[0]])
        return json.dumps(final, ensure_ascii=False)

    fid = framing.analyze(store, pid, 'Cadrage', {'rev:a.md': 'a' * 1600, 'rev:b.md': 'b' * 1600}, [],
                          provider, max_input_chars=3800, chunk_sources=True, on_rejected=events.append)
    result = next(row['payload'] for row in store.framings(pid) if row['id'] == fid)
    assert result['requirements'] == notes
    assert not result['lots']
    assert events and events[0]['reason'] == 'incomplete_synthesis_notes'


def test_d68_valid_synthesis_retains_same_order_and_permits_plan(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    calls, events = [], []

    def provider(rules, data):
        request = json.loads(data)
        calls.append(request)
        if 'chunk' in request:
            return _chunk_reply(next(iter(request['sources'])), exclusions=['Pas de dépense'])
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(request['extracted'])
        final.update(objective='Plan complet', lots=['Répondre aux deux exigences.'])
        return json.dumps(final, ensure_ascii=False)

    fid = framing.analyze(store, pid, 'Cadrage', {'rev:a.md': 'a' * 1600, 'rev:b.md': 'b' * 1600}, [],
                          provider, max_input_chars=3800, chunk_sources=True, on_rejected=events.append)
    result = next(row['payload'] for row in store.framings(pid) if row['id'] == fid)
    assert result['requirements'] == ['Exigence de S1', 'Exigence de S2']
    assert result['exclusions'] == ['Pas de dépense']
    assert result['lots'] == ['Répondre aux deux exigences.']
    assert not events
    assert len([r for r in calls if 'chunk' not in r]) == 1


def test_d68_missing_evidence_chunk_is_retried_without_repaying_complete_chunk(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    sources = {'rev:a.md': 'a' * 1600, 'rev:b.md': 'b' * 1600}

    def partial(rules, data):
        req = json.loads(data)
        if 'chunk' not in req:
            return '{}'
        sid = next(iter(req['sources']))
        return _chunk_reply(sid, missing_sources=['Annexe technique absente'] if sid == 'S2' else [])

    framing.analyze(store, pid, 'Cadrage', sources, [], partial,
                    max_input_chars=3800, chunk_sources=True)
    repeated = []

    def complete(rules, data):
        req = json.loads(data)
        if 'chunk' in req:
            sid = next(iter(req['sources']))
            repeated.append(sid)
            return _chunk_reply(sid)
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(req['extracted'])
        final.update(objective='Plan repris', lots=['Exécuter le plan.'])
        return json.dumps(final, ensure_ascii=False)

    fid = framing.analyze(coordinator.Store(store.path), pid, 'Cadrage', sources, [], complete,
                          max_input_chars=3800, chunk_sources=True)
    result = next(row['payload'] for row in store.framings(pid) if row['id'] == fid)
    assert repeated == ['S2']
    assert not result['missing_sources']
    assert result['lots'] == ['Exécuter le plan.']


def test_d68_unknown_synthesis_reference_does_not_destroy_valid_notes(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    events = []

    def provider(rules, data):
        req = json.loads(data)
        if 'chunk' in req:
            return _chunk_reply(next(iter(req['sources'])))
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(req['extracted'])
        final.update(objective='Plan douteux', sources=[*req['extracted']['sources'], 'S999'], lots=['Plan.'])
        return json.dumps(final)

    fid = framing.analyze(store, pid, 'Cadrage', {'rev:a.md': 'a' * 1600, 'rev:b.md': 'b' * 1600}, [],
                          provider, max_input_chars=3800, chunk_sources=True, on_rejected=events.append)
    result = next(row['payload'] for row in store.framings(pid) if row['id'] == fid)
    assert set(result['sources']) == {'rev:a.md', 'rev:b.md'}
    assert len(result['requirements']) == 2
    assert not result['lots']
    assert events and events[0]['reason'] == 'incomplete_synthesis_notes'


def test_d68_synthesis_with_all_requirements_but_duplicate_is_not_executable(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    events = []

    def provider(rules, data):
        req = json.loads(data)
        if 'chunk' in req:
            return _chunk_reply(next(iter(req['sources'])))
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(req['extracted'])
        final.update(objective='Plan redondant', lots=['Plan avec indices ambigus.'])
        final['requirements'] = [*final['requirements'], final['requirements'][0]]
        return json.dumps(final)

    fid = framing.analyze(store, pid, 'Cadrage', {'rev:a.md': 'a' * 1600, 'rev:b.md': 'b' * 1600}, [],
                          provider, max_input_chars=3800, chunk_sources=True, on_rejected=events.append)
    result = next(row['payload'] for row in store.framings(pid) if row['id'] == fid)
    assert result['requirements'] == ['Exigence de S1', 'Exigence de S2']
    assert not result['lots']
    assert events and events[0]['reason'] == 'incomplete_synthesis_notes'


def test_d68_local_chunk_notice_does_not_depend_on_model_echo(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    events = []

    def provider(rules, data):
        req = json.loads(data)
        if 'chunk' in req:
            return _chunk_reply(next(iter(req['sources'])))
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(req['extracted'])
        final.update(objective='Plan complet', lots=['Plan.'], assumptions=[])
        return json.dumps(final)

    fid = framing.analyze(store, pid, 'Cadrage', {'rev:a.md': 'a' * 1600, 'rev:b.md': 'b' * 1600}, [],
                          provider, max_input_chars=3800, chunk_sources=True, on_rejected=events.append)
    result = next(row['payload'] for row in store.framings(pid) if row['id'] == fid)
    assert result['lots'] == ['Plan.']
    assert len([a for a in result['assumptions'] if 'lots bornés' in a]) == 1
    assert not events


def test_d68_consumption_survives_interrupted_real_service_framing(world, monkeypatch):
    from agents import AgentError
    from ai_coordinator_gui.services.coordination import CoordinationService
    from test_orchestrator import Scripted
    import reflection

    service = CoordinationService(world.store, world.tmp / 'night-consumption', [Scripted('local')])
    service.essai_avant = False
    project = world.project
    first_measure = {'agent': 'local', 'model': 'mock', 'duration_s': 2.5, 'sent_chars': 80,
                     'usage': {'input_tokens': 100, 'output_tokens': 22}, 'cost': 0.0}

    def interrupted(*args, **kwargs):
        kwargs['measures'].append(first_measure)
        # Reopening during execution must already see the first measured call.
        reopened = CoordinationService(world.store, service.data_dir, [Scripted('local')])
        assert any('jetons lus : 100' in line and 'sans cadrage rattaché' in line
                   for line in reopened.consommation(project))
        raise AgentError('cancelled', 'Interrompu après le premier lot')

    monkeypatch.setattr(reflection, 'reflect', interrupted)
    with pytest.raises(AgentError, match='Interrompu'):
        service.reflect(project, str(world.root), 'Clarifie add.')
    assert world.store.framings(project) == []
    assert any('jetons produits : 22' in line and 'euros : 0,00 €' in line
               for line in service.consommation(project))

    def complete(*args, **kwargs):
        kwargs['measures'].append({'agent': 'local', 'model': 'mock', 'duration_s': 1.0, 'sent_chars': 42,
                                  'usage': {}, 'cost': None})
        payload = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        payload['objective'] = 'Cadrage réussi'
        fid = world.store.add_framing(project, 'Clarifie add.', payload)
        return fid, 'local'

    monkeypatch.setattr(reflection, 'reflect', complete)
    fid = service.reflect(project, str(world.root), 'Clarifie add.')
    assert len(service.runs.framing_calls(fid)) == 1
    assert service.runs.framing_calls(fid)[0]['tokens_in'] is None
    assert service.runs.framing_calls(fid)[0]['cost'] is None
    assert len(service.runs.pending_framing_calls(project)) == 1
    assert service.runs.pending_framing_calls(project)[0]['tokens_in'] == 100


def test_d68_framing_call_ledger_keeps_projects_rejections_and_unknowns_separate(tmp_path):
    from run_store import RunStore
    runs = RunStore(tmp_path / 'runs.db')
    a = runs.begin_framing_calls('p1')
    b = runs.begin_framing_calls('p2')
    known = {'agent': 'local', 'model': 'mock', 'duration_s': 1, 'sent_chars': 20,
             'usage': {'input_tokens': 11, 'output_tokens': 3}, 'cost': 0.0}
    uncertain = {'agent': 'local', 'model': '', 'duration_s': 2, 'sent_chars': 30,
                 'usage': {}, 'cost': None}
    duplicate = dict(known)
    a.append(known)
    a.append(duplicate)
    a.append(uncertain)
    b.append(dict(known))
    a.mark_rejected(duplicate)
    reopened = RunStore(runs.path)
    rows = reopened.pending_framing_calls('p1')
    assert len(rows) == 3
    assert [r['rejected'] for r in rows] == [0, 1, 0]
    assert [r['tokens_in'] for r in rows] == [11, 11, None]
    assert [r['cost'] for r in rows] == [0.0, 0.0, None]
    assert len(reopened.pending_framing_calls('p2')) == 1
    a.attach('f1')
    a.attach('f1')  # idempotent, not a second insertion
    assert not reopened.pending_framing_calls('p1')
    assert len(reopened.framing_calls('f1')) == 3
    assert len(reopened.pending_framing_calls('p2')) == 1


def test_d68_framing_call_ledger_migrates_existing_rows_without_guessing(tmp_path):
    import sqlite3
    from run_store import RunStore
    db = tmp_path / 'runs.db'
    with sqlite3.connect(db) as old:
        old.execute('''CREATE TABLE framing_calls(id INTEGER PRIMARY KEY, framing_id TEXT NOT NULL, at REAL NOT NULL,
            agent TEXT NOT NULL, model TEXT NOT NULL, duration_s REAL NOT NULL, sent_chars INTEGER NOT NULL,
            tokens_in INTEGER, tokens_out INTEGER)''')
        old.execute("INSERT INTO framing_calls VALUES (1,'legacy',1,'a','m',2,3,7,9)")
    runs = RunStore(db)
    legacy = runs.framing_calls('legacy')[0]
    assert (legacy['tokens_in'], legacy['tokens_out'], legacy['cost']) == (7, 9, None)
    assert runs.pending_framing_calls('p') == []


def test_d68_successful_chunk_measure_is_durable_before_cancelled_second_chunk(tmp_path):
    from agents import Agent, AgentError
    from reflection import _AgentProvider
    from run_store import RunStore
    store = coordinator.Store(tmp_path / 'state.db')
    pid = store.add_project('Test', str(tmp_path))
    runs = RunStore(tmp_path / 'runs.db')
    log = runs.begin_framing_calls(pid)
    seen = []

    class Local(Agent):
        id, label, subscription, local = 'local-test', 'Local test', False, True
        def context_budget(self, mode):
            return {'max_input_chars': 2800}
        def _run(self, prompt, cwd, mode, schema, timeout, cancel):
            request = json.loads(prompt.rsplit('--- DONNÉES ---\n', 1)[1])
            sid = next(iter(request['sources']))
            seen.append(sid)
            if sid == 'S2':
                rows = RunStore(runs.path).pending_framing_calls(pid)
                assert len(rows) == 1 and rows[0]['tokens_in'] == 111 and rows[0]['cost'] == 0.0
                raise AgentError('cancelled', 'Interrompu')
            reply = _chunk_reply(sid)
            return reply, json.loads(reply), 0.0, {'input_tokens': 111, 'output_tokens': 22, 'model': 'demo'}

    with pytest.raises(AgentError, match='Interrompu'):
        framing.analyze(store, pid, 'Test', {'rev:a.md': 'a' * 1500, 'rev:b.md': 'b' * 1500}, [],
                        _AgentProvider(Local(), tmp_path, None, log, gratuit='exigence'))
    rows = RunStore(runs.path).pending_framing_calls(pid)
    assert seen == ['S1', 'S2'] and len(rows) == 1
    assert rows[0]['tokens_out'] == 22 and rows[0]['rejected'] == 0
    assert not store.framings(pid)


def test_d68_consumption_counts_real_framing_parent_and_child_once(world, monkeypatch):
    from ai_coordinator_gui.services.coordination import CoordinationService
    from test_orchestrator import Scripted
    from test_telemetrie import mission, _framing_step, _call_cost

    service = CoordinationService(world.store, world.tmp / 'lineage-consumption', [Scripted('local')])
    payload = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
    payload.update(objective='Cadrage', acceptance=['Résultat vérifiable'], lots=['Clarifier add.'])
    parent = world.store.add_framing(world.project, 'Clarifier', payload)
    world.store.decide_framing(parent, 'correction', 'user', 'Préciser')
    child = world.store.add_framing(world.project, 'Préciser', payload, parent_id=parent)
    world.store.decide_framing(child, 'approved', 'user', 'ok')
    service.runs.add_framing_calls(parent, [_call_cost('premier', 0.04, 40)])
    service.runs.add_framing_calls(child, [_call_cost('second', 0.06, 60)])
    service.runs.set_author(parent, 'premier', 2)
    run = mission(service.runs, child, state='delivered', project_id=world.project)
    _framing_step(service.runs, run, 3)
    monkeypatch.setattr(service, '_issue', lambda _: 'prouvé')
    lines = service.consommation(world.project)
    assert any('Proposition : 5 s, 2 appels' in line and 'jetons lus : 100' in line and 'euros : 0,10 €' in line
               for line in lines)
    assert lines[-1] == 'Euros constatés au total : 0,10 €'
    assert world.store.framing_parents(world.project) == {parent: None, child: parent}


@pytest.mark.parametrize('bad_sources', [['S999'], ['S2', 'S1'], []])
def test_d68_chunk_unverified_notes_are_rejected_and_only_bad_lot_retried(tmp_path, bad_sources):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    sources = {f'rev:{c}.md': c * 1500 for c in 'abc'}
    calls, events = [], []
    def incomplete(rules, data):
        request = json.loads(data)
        if 'chunk' not in request:
            # Synthesis must not establish a mission from an unverified lot.
            final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
            final.update(objective='Plan', **request['extracted'])
            return json.dumps(final)
        sid = next(iter(request['sources']))
        calls.append(sid)
        return (_chunk_reply(sid, sources=bad_sources, requirements=['Exigence non prouvée'])
                if sid == 'S2' else _chunk_reply(sid))
    fid = framing.analyze(store, pid, 'Identique', sources, [], incomplete,
                          max_input_chars=2800, chunk_sources=True, on_rejected=events.append)
    partial = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert 'Exigence non prouvée' not in partial['requirements']
    assert {'Exigence de S1', 'Exigence de S3'} <= set(partial['requirements'])
    assert any('rev:b.md' in m for m in partial['missing_sources'])
    assert events and all(e['reason'] == 'invalid_chunk_references' for e in events)
    calls.clear()
    def complete(rules, data):
        request = json.loads(data)
        if 'chunk' in request:
            sid = next(iter(request['sources']))
            calls.append(sid)
            return _chunk_reply(sid)
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(objective='Plan complet', **request['extracted'])
        return json.dumps(final)
    fid = framing.analyze(coordinator.Store(store.path), pid, 'Identique', sources, [], complete,
                          max_input_chars=2800, chunk_sources=True)
    full = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert set(calls) == {'S2'}
    assert not full['missing_sources'] and 'Exigence de S2' in full['requirements']


def test_d68_old_checkpoint_with_foreign_reference_is_not_a_valid_proof(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    sources = {f'rev:{c}.md': c * 1500 for c in 'abc'}
    def interrupted(rules, data):
        request = json.loads(data)
        sid = next(iter(request['sources']))
        return '{}' if sid == 'S2' else _chunk_reply(sid)
    framing.analyze(store, pid, 'Identique', sources, [], interrupted,
                    max_input_chars=2800, chunk_sources=True)
    checkpoint, = (tmp_path / 'reprises' / pid).glob('cadrage-lots-*.json')
    cached = json.loads(checkpoint.read_text(encoding='utf-8'))
    for chunk in cached['chunks'].values():
        if chunk['sources'] == ['S1']:
            chunk['sources'] = ['S999']
            chunk['requirements'] = ['Preuve invalide dans ancien cache']
    checkpoint.write_text(json.dumps(cached), encoding='utf-8')
    calls = []
    def complete(rules, data):
        request = json.loads(data)
        if 'chunk' in request:
            sid = next(iter(request['sources']))
            calls.append(sid)
            return _chunk_reply(sid)
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(objective='Plan complet', **request['extracted'])
        return json.dumps(final)
    fid = framing.analyze(coordinator.Store(store.path), pid, 'Identique', sources, [], complete,
                          max_input_chars=2800, chunk_sources=True)
    payload = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert set(calls) == {'S1', 'S2'}
    assert 'Preuve invalide dans ancien cache' not in payload['requirements']
    assert set(payload['requirements']) == {'Exigence de S1', 'Exigence de S2', 'Exigence de S3'}


def test_d68_irrelevant_chunk_without_citations_is_allowed_when_it_has_no_notes(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    def provider(rules, data):
        request = json.loads(data)
        if 'chunk' in request:
            sid = next(iter(request['sources']))
            if sid == 'S2':
                return json.dumps({field: [] for field in framing.CHUNK_SCHEMA['required']})
            return _chunk_reply(sid)
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(objective='Plan complet', **request['extracted'])
        return json.dumps(final)
    fid = framing.analyze(store, pid, 'Identique', {f'rev:{c}.md': c * 1500 for c in 'abc'}, [],
                          provider, max_input_chars=2800, chunk_sources=True)
    payload = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert not payload['missing_sources']
    assert set(payload['requirements']) == {'Exigence de S1', 'Exigence de S3'}


def test_d68_chunk_cap_pauses_without_permanently_starving_remaining_sources(tmp_path, monkeypatch):
    monkeypatch.setattr(framing, 'MAX_CHUNKS', 2)
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    sources = {f'rev:{c}.md': c * 1500 for c in 'abc'}
    calls = []
    def provider(rules, data):
        request = json.loads(data)
        if 'chunk' in request:
            sid = next(iter(request['sources']))
            calls.append(sid)
            return _chunk_reply(sid)
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(objective='Terminé', **request['extracted'])
        return json.dumps(final)
    fid = framing.analyze(store, pid, 'Identique', sources, [], provider,
                          max_input_chars=2800, chunk_sources=True)
    partial = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert calls == ['S1', 'S2']
    assert {'Exigence de S1', 'Exigence de S2'} == set(partial['requirements'])
    assert any('rev:c.md' in m for m in partial['missing_sources'])
    calls.clear()
    fid = framing.analyze(coordinator.Store(store.path), pid, 'Identique', sources, [], provider,
                          max_input_chars=2800, chunk_sources=True)
    complete = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert calls == ['S3']  # resume the unprocessed lot, don't repay S1/S2
    assert not complete['missing_sources']
    assert set(complete['requirements']) == {'Exigence de S1', 'Exigence de S2', 'Exigence de S3'}


def test_d68_chunk_cap_does_not_starve_later_lot_when_first_ones_repeatedly_fail(tmp_path, monkeypatch):
    monkeypatch.setattr(framing, 'MAX_CHUNKS', 2)
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    sources = {f'rev:{c}.md': c * 1500 for c in 'abc'}
    calls = []
    def provider(rules, data):
        request = json.loads(data)
        assert 'chunk' in request
        sid = next(iter(request['sources']))
        calls.append(sid)
        return _chunk_reply(sid) if sid == 'S3' else '{}'
    framing.analyze(store, pid, 'Identique', sources, [], provider,
                    max_input_chars=2800, chunk_sources=True)
    assert calls == ['S1', 'S2']
    calls.clear()
    fid = framing.analyze(coordinator.Store(store.path), pid, 'Identique', sources, [], provider,
                          max_input_chars=2800, chunk_sources=True)
    assert calls[0] == 'S3' and len(calls) <= 2
    partial = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert partial['requirements'] == ['Exigence de S3']
    assert partial['missing_sources'] and not partial['lots']


def test_d68_cap_resume_reuses_old_checkpoint_without_repaying_valid_lots(tmp_path, monkeypatch):
    import hashlib
    monkeypatch.setattr(framing, 'MAX_CHUNKS', 2)
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    sources = {f'rev:{c}.md': c * 1500 for c in 'abc'}
    requests = []
    def provider(rules, data):
        request = json.loads(data)
        if 'chunk' in request:
            requests.append(request)
            return _chunk_reply(next(iter(request['sources'])))
        final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
        final.update(objective='Terminé', **request['extracted'])
        return json.dumps(final)
    framing.analyze(store, pid, 'Identique', sources, [], provider,
                    max_input_chars=2800, chunk_sources=True)
    checkpoint, = (tmp_path / 'reprises' / pid).glob('cadrage-lots-*.json')
    saved = json.loads(checkpoint.read_text(encoding='utf-8'))
    # Reconstruct the exact pre-fix keys/envelope for the already completed two lots.
    legacy = {}
    for idx, req in enumerate(requests, 1):
        fresh_key = hashlib.sha256(json.dumps(req, ensure_ascii=False).encode()).hexdigest()
        req.update(chunk=f'{idx}/2', missing_sources=['rev:c.md: non analysé (limite locale de 2 lots)'])
        old_key = hashlib.sha256(json.dumps(req, ensure_ascii=False).encode()).hexdigest()
        legacy[old_key] = saved['chunks'][fresh_key]
    checkpoint.write_text(json.dumps({'scope': saved['scope'], 'chunks': legacy}), encoding='utf-8')
    requests.clear()
    fid = framing.analyze(coordinator.Store(store.path), pid, 'Identique', sources, [], provider,
                          max_input_chars=2800, chunk_sources=True)
    assert [next(iter(r['sources'])) for r in requests] == ['S3']
    payload = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert not payload['missing_sources'] and len(payload['requirements']) == 3


@pytest.mark.parametrize('interruption', ['invalid', 'cancelled', 'legacy'])
def test_d68_resume_context_split_never_retries_known_parent_or_valid_leaf(tmp_path, interruption):
    from agents import AgentError
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    sources = {'rev:a.md': 'a', 'rev:b.md': 'b', 'rev:c.md': 'c'}
    calls = []
    def initial(rules, data):
        request = json.loads(data)
        assert 'chunk' in request
        ids = list(request['sources'])
        calls.append(ids)
        if len(ids) > 1:
            raise AgentError('context_limit', 'Réduire le lot')
        if ids == ['S2']:
            if interruption == 'cancelled':
                raise AgentError('cancelled', 'Interrompu')
            return '{}'
        return _chunk_reply(ids[0])
    if interruption == 'cancelled':
        with pytest.raises(AgentError) as caught:
            framing.analyze(store, pid, 'Identique', sources, [], initial,
                            max_input_chars=1000, chunk_sources=True)
        assert caught.value.kind == 'cancelled'
    else:
        framing.analyze(store, pid, 'Identique', sources, [], initial,
                        max_input_chars=1000, chunk_sources=True)
    assert any(len(ids) > 1 for ids in calls) and ['S1'] in calls
    if interruption == 'legacy':
        checkpoint, = (tmp_path / 'reprises' / pid).glob('cadrage-lots-*.json')
        saved = json.loads(checkpoint.read_text(encoding='utf-8'))
        saved.pop('splits', None)
        checkpoint.write_text(json.dumps(saved), encoding='utf-8')
    calls.clear()
    def resumed(rules, data):
        request = json.loads(data)
        if 'chunk' not in request:
            final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
            final.update(objective='Terminé', **request['extracted'])
            return json.dumps(final)
        ids = list(request['sources'])
        calls.append(ids)
        if len(ids) > 1:
            raise AgentError('context_limit', 'Réduire le lot')
        return _chunk_reply(ids[0])
    fid = framing.analyze(coordinator.Store(store.path), pid, 'Identique', sources, [], resumed,
                          max_input_chars=1000, chunk_sources=True)
    payload = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert calls == ([['S2'], ['S3']] if interruption == 'cancelled' else [['S2']])
    assert not payload['missing_sources']
    assert set(payload['requirements']) == {'Exigence de S1', 'Exigence de S2', 'Exigence de S3'}


def test_d68_unverified_unchunked_answer_is_counted_as_rejected(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    events = []
    def provider(*_):
        fields = {f: [] for f in coordinator.Store.FRAMING_FIELDS}
        return json.dumps(fields | {'objective': 'Cadrage', 'sources': ['S999']})
    with pytest.raises(ValueError, match='Unverified source reference'):
        framing.analyze(store, pid, 'Demande', {'rev:a.md': 'texte'}, [], provider,
                        on_rejected=events.append)
    assert store.framings(pid) == []
    assert len(events) == 1 and events[0]['reason'] == 'invalid_source_references'
    assert events[0]['length'] > 0


@pytest.mark.parametrize('bad_reference', ['S999', 'extra.py', 'S3'])
def test_d68_snapshot_synthesis_rejects_references_not_verified_in_chunks(tmp_path, bad_reference):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    events, synths = [], []
    sources = {f'rev:{c}.md': c * 1500 for c in 'abc'}
    snapshot = {'revision': 'rev', 'files': {'a.md': 'a', 'b.md': 'b', 'c.md': 'c', 'extra.py': 'x'},
                'absent': []}
    def provider(rules, data):
        req = json.loads(data)
        if 'chunk' in req:
            cited = [sid for sid in req['sources'] if sid != 'S3']
            data = {field: [] for field in framing.CHUNK_SCHEMA['required']}
            data.update(sources=cited, requirements=[f'Exigence de {sid}' for sid in cited])
            return json.dumps(data)
        synths.append(req)
        final = {field: [] for field in req['fields']}
        final.update(req['extracted'])
        final.update(objective='Plan', sources=[*req['extracted']['sources'], bad_reference], lots=['Plan.'])
        return json.dumps(final)
    fid = framing.analyze(store, pid, 'Cadrage', sources, [], provider, snapshot=snapshot,
                          max_input_chars=4500, chunk_sources=True, on_rejected=events.append)
    payload = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert synths and set(payload['sources']) == {'rev:a.md', 'rev:b.md'}
    assert set(payload['requirements']) == {'Exigence de S1', 'Exigence de S2'}
    assert not payload['lots'] and len(events) == 1 and events[0]['reason'] == 'incomplete_synthesis_notes'


@pytest.mark.parametrize('existing,remaining,changes', [
    ('Ne pas préserver le champ', 'préserver le champ', []),
    ('Préserver Data.csv', 'Préserver data.csv', []),
    ('Préserver data.csv uniquement pour les admins', 'Préserver data.csv', []),
    ('Préserver data.csv', 'Préserver data.csv', ['exigences | modifier | M1 | Préserver Data.csv']),
    ('Autre règle', 'Préserver data.csv', ['exigences | retirer | M1 | Motif : Préserver data.csv']),
])
def test_d65_does_not_discard_a_remaining_requirement_by_substring(tmp_path, existing, remaining, changes):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    method = {'text': 'Référentiel', 'items': [{'id': 'M1', 'state': 'ouvert',
              'phase': 'exigences', 'text': existing}], 'lignes': [], 'notes': []}
    fields = set(coordinator.Store.FRAMING_FIELDS) | {'proposal', 'critique', 'choices', 'coverage', 'etapes', 'method'}
    def provider(*_):
        payload = {field: [] for field in fields}
        payload.update(objective='Plan', sources=['S1'], requirements=[remaining], lots=['Lot.'],
                       acceptance=['Contrôler'], coverage=[f'1 | suite | {remaining}'], method=changes)
        return json.dumps(payload)
    fid = framing.analyze(store, pid, 'Demande', {'rev:doc.md': 'texte'}, [], provider,
                          method=method, snapshot={'revision': 'rev', 'files': {}, 'absent': []})
    result = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert f'route | ajouter | - | Reste à faire : {remaining}' in result['method']


def test_d65_exact_existing_requirement_with_source_does_not_duplicate_route(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    method = {'text': 'Référentiel', 'items': [{'id': 'M1', 'state': 'ouvert',
              'phase': 'exigences', 'text': 'Préserver data.csv [docs/spec.md]'}], 'lignes': [], 'notes': []}
    fields = set(coordinator.Store.FRAMING_FIELDS) | {'proposal', 'critique', 'choices', 'coverage', 'etapes', 'method'}
    def provider(*_):
        payload = {field: [] for field in fields}
        payload.update(objective='Plan', sources=['S1'], requirements=['Préserver data.csv'], lots=['Lot.'],
                       acceptance=['Contrôler'], coverage=['1 | suite | Préserver data.csv'])
        return json.dumps(payload)
    fid = framing.analyze(store, pid, 'Demande', {'rev:doc.md': 'texte'}, [], provider,
                          method=method, snapshot={'revision': 'rev', 'files': {}, 'absent': []})
    result = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert not result['method']


def test_d65_incomplete_survey_manifest_does_not_confirm_unchanged_draft(monkeypatch):
    service = object.__new__(_load_coordination_service(monkeypatch))
    import framing_sources
    monkeypatch.setattr(framing_sources, 'etat_sources', lambda *_: {'inchange': True})
    row = {'id': 'draft', 'payload': {'missing_sources': []}}
    service._reprise = lambda *_: ({'inventaire': {'a.md': 'oid'}, 'releve_incomplet': ['TASKS.md']}, row)
    assert service.reprise_inchangee('p', 'repo') is None


def test_d65_zero_survey_rows_still_reports_incomplete_reading():
    from method import notes_releve
    notes = notes_releve([], {}, ['TASKS.md'])
    assert any('Relevé incomplet' in note and 'TASKS.md' in note for note in notes)


def test_d65_empty_partial_survey_is_visible_to_provider_and_user(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    seen = []
    fields = set(coordinator.Store.FRAMING_FIELDS) | {'proposal', 'critique', 'choices', 'coverage', 'etapes', 'method'}
    def provider(_rules, data):
        seen.append(json.loads(data))
        payload = {field: [] for field in fields}
        payload.update(objective='Plan', acceptance=['Vérifier'], method=['route | ajouter | - | Travail'])
        return json.dumps(payload)
    fid = framing.analyze(store, pid, 'Demande', {'rev:doc.md': 'texte'}, [], provider,
                          method={'text': 'Référentiel', 'items': [], 'releve': {}, 'releve_incomplet': ['TASKS.md']},
                          snapshot={'revision': 'rev', 'files': {}, 'absent': []})
    result = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    assert seen[0]['releve_incomplet'] == ['TASKS.md']
    assert any('Relevé incomplet' in note and 'TASKS.md' in note for note in result['assumptions'])


@pytest.mark.parametrize('bad', [
    'inconnue | ajouter | R2 | Faux chantier',
    'route | modifier | M999 ; R2 | Cible inexistante',
    'route | ajouter | @x ; dans @absent ; R2 | Lien inexistant',
    'route | ajouter | R2,R999 | Identifiant inventé',
    'route | écarter | R2 | ',
])
def test_d65_invalid_releve_claim_does_not_count_as_read_and_accounted(tmp_path, bad):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    fields = set(coordinator.Store.FRAMING_FIELDS) | {'proposal', 'critique', 'choices', 'coverage', 'etapes', 'method'}
    def provider(_rules, _data):
        payload = {field: [] for field in fields}
        payload.update(objective='Plan', acceptance=['Vérifier'], method=['route | ajouter | R1 | Vrai chantier', bad])
        return json.dumps(payload)
    method = {'text': 'Référentiel', 'items': [], 'releve': {
        'R1': {'source': 'TASKS.md', 'ligne': 1, 'genre': 'item', 'texte': 'Vrai chantier'},
        'R2': {'source': 'TASKS.md', 'ligne': 2, 'genre': 'item', 'texte': 'Chantier non prouvé'},
    }}
    fid = framing.analyze(store, pid, 'Demande', {'rev:doc.md': 'texte'}, [], provider,
                          method=method, snapshot={'revision': 'rev', 'files': {}, 'absent': []})
    result = next(r['payload'] for r in store.framings(pid) if r['id'] == fid)
    notes = '\n'.join(result['assumptions'])
    assert '1 reprise' in notes and '1 oubliée' in notes
    assert 'Chantier non prouvé' in notes


def test_d65_conflicting_releve_claims_remain_unknown():
    from method import notes_releve
    releve = {'R1': {'source': 'TASKS.md', 'ligne': 1, 'genre': 'item', 'texte': 'Règle'}}
    notes = notes_releve(['route | ajouter | R1 | Règle', 'route | écarter | R1 | Déjà couvert'], releve)
    said = '\n'.join(notes)
    assert '1 oubliée' in said and 'contradictoire' in said


def test_d65_twice_excluded_same_reason_does_not_inflate_coverage():
    from method import notes_releve
    releve = {'R1': {'source': 'TASKS.md', 'ligne': 1, 'genre': 'item', 'texte': 'Règle'}}
    line = 'route | écarter | R1 | Déjà couvert'
    said = '\n'.join(notes_releve([line, line], releve))
    assert '1 écartée' in said and '0 oubliée' in said


def test_d65_incompatible_exclusion_reasons_do_not_count_as_coverage():
    from method import notes_releve
    releve = {'R1': {'source': 'TASKS.md', 'ligne': 1, 'genre': 'item', 'texte': 'Règle'}}
    said = '\n'.join(notes_releve(['route | écarter | R1 | Déjà couvert',
                                    'route | écarter | R1 | Hors périmètre'], releve))
    assert '1 oubliée' in said and 'contradictoire' in said


def _reprise_cache_service(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import framing_sources
    service = object.__new__(_load_coordination_service(monkeypatch))
    service.data_dir = tmp_path
    service._contrat = lambda: 'contract'
    rows = [
        {'id': 'decision', 'parent_id': None, 'decision': 'approved', 'payload': {}},
        {'id': 'draft', 'parent_id': None, 'decision': None, 'payload': {'missing_sources': []}},
    ]
    service.store = SimpleNamespace(framings=lambda _project: rows)
    service._ecrire_manifeste('p', {'a.md': 'oid'}, cadrage='draft')
    monkeypatch.setattr(framing_sources, 'etat_sources', lambda *_: {'inchange': True})
    return service, rows


def test_d65_approved_ref_change_invalidates_cached_reprise_even_if_documents_same(tmp_path, monkeypatch):
    service, rows = _reprise_cache_service(tmp_path, monkeypatch)
    assert service.reprise_inchangee('p', 'repo') is rows[1]
    rows.append({'id': 'new-decision', 'parent_id': None, 'decision': 'approved', 'payload': {}})
    assert service.reprise_inchangee('p', 'repo') is None


def test_d65_pending_unrelated_draft_and_own_approval_do_not_invalidate_reference(tmp_path, monkeypatch):
    service, rows = _reprise_cache_service(tmp_path, monkeypatch)
    rows.append({'id': 'unrelated', 'parent_id': None, 'decision': None, 'payload': {}})
    rows[1]['decision'] = 'approved'
    assert service.reprise_inchangee('p', 'repo') is rows[1]


@pytest.mark.parametrize('decision', [None, 'approved'])
def test_d65_manifest_of_parent_cannot_certify_unrecorded_corrected_child(tmp_path, monkeypatch, decision):
    service, rows = _reprise_cache_service(tmp_path, monkeypatch)
    rows[1]['decision'] = 'correction'
    rows.append({'id': 'child', 'parent_id': 'draft', 'decision': decision, 'payload': {'missing_sources': []}})
    assert service.reprise_inchangee('p', 'repo') is None
    service._ecrire_manifeste('p', {'a.md': 'oid'}, cadrage='child')
    assert service.reprise_inchangee('p', 'repo') is rows[2]


def test_d65_partial_reprise_does_not_ignore_changed_approved_reference(tmp_path, monkeypatch):
    import framing_sources
    import reflection
    service, rows = _reprise_cache_service(tmp_path, monkeypatch)
    rows[1].update(idea='Reprendre', gratuit='')
    service._ecrire_manifeste('p', {'a.md': 'oid'}, cadrage='draft', releve=['old'], releve_incomplet=['a.md'])
    monkeypatch.setattr(framing_sources, 'etat_sources', lambda *_: {'inchange': True, 'revision': 'rev'})
    monkeypatch.setattr(framing_sources, 'relever', lambda *_args, **_kw: {'revision': 'rev', 'elements': {}, 'laisses': ['a.md'], 'empreintes': ['old']})
    monkeypatch.setattr(reflection, 'head', lambda _: 'rev')
    service._exigences_a_lire = lambda *_: []
    assert service._reprise_partielle('p', 'repo', 'Reprendre', '', service._reprise('p'))[1]
    rows.append({'id': 'new-decision', 'parent_id': None, 'decision': 'approved', 'payload': {}})
    assert not service._reprise_partielle('p', 'repo', 'Reprendre', '', service._reprise('p'))[1]


def test_d65_legacy_manifest_without_reference_stamp_does_not_certify_unchanged(tmp_path, monkeypatch):
    service, rows = _reprise_cache_service(tmp_path, monkeypatch)
    from agents import keep
    manifest = service._lire_manifeste('p')
    manifest.pop('reference_stamp', None)
    keep(service._manifeste_path('p'), manifest)
    assert service.reprise_inchangee('p', 'repo') is None


def test_d65_service_reclassifies_statement_when_secondary_decision_retired(monkeypatch):
    from types import SimpleNamespace
    import method
    service = object.__new__(_load_coordination_service(monkeypatch))
    items = [
        {'id': 'M1', 'state': 'ouvert', 'text': 'Lire', 'history': []},
        {'id': 'M2', 'state': 'retiré', 'text': 'Écrire', 'history': []},
    ]
    element = {'cle': 'e1', 'texte': 'Lire et écrire.'}
    service.store = SimpleNamespace(framings=lambda _: [])
    service._registres = lambda *_: [('f', {'e1': {'etat': 'reprise', 'cible': 'M1', 'aussi': ['M2']}})]
    service._enonces = lambda _: [element]
    monkeypatch.setattr(method, 'reference', lambda *_: items)
    assert service._exigences_a_lire('project', 'repo') == [element]


@pytest.mark.parametrize('action, target, wording, expected', [
    ('modifier', 'M1', 'Lire autrement', True),
    ('modifier', 'M2', 'Écrire autrement', True),
    ('modifier', 'M1', 'Lire', False),
    ('terminer', 'M1', 'Lecture terminée', False),
])
def test_d65_changed_reference_wording_reclassifies_only_affected_document_attachment(monkeypatch, action, target, wording, expected):
    from types import SimpleNamespace
    import method
    service = object.__new__(_load_coordination_service(monkeypatch))
    rows = [
        {'id': 'f1', 'decision': 'approved', 'decided_at': '2026-01-01', 'payload': {'method': [
            'route | ajouter | - | Lire', 'route | ajouter | - | Écrire']}},
        {'id': 'f2', 'decision': 'approved', 'decided_at': '2026-01-02', 'payload': {}},
        # Same timestamp: stable row order still distinguishes the later decision.
        {'id': 'f3', 'decision': 'approved', 'decided_at': '2026-01-02', 'payload': {'method': [
            f'route | {action} | {target} | {wording}']}},
    ]
    element = {'cle': 'e1', 'texte': 'Lire et écrire.', 'phase': 'exigences', 'source': 'a.md', 'section': ''}
    service.store = SimpleNamespace(framings=lambda _: rows)
    service._registres = lambda *_: [('f2', {'e1': {'etat': 'reprise', 'cible': 'M1', 'aussi': ['M2']}})]
    service._enonces = lambda *_: [element]
    assert service._exigences_a_lire('project', 'repo') == ([element] if expected else [])
    covered = service._couverture('project', method.reference(rows), 'repo', True, cadrages=rows)['exigences']
    assert covered['non_lus'] == int(expected) and covered['gardes'] == int(not expected)
    # A new classification under the changed same reference is current.
    service._registres = lambda *_: [('f3', {'e1': {'etat': 'reprise', 'cible': 'M1', 'aussi': ['M2']}})]
    assert service._exigences_a_lire('project', 'repo') == []


def test_d65_pending_wording_does_not_invalidate_effective_attachment():
    import exigences
    import method
    rows = [
        {'id': 'f1', 'decision': 'approved', 'decided_at': '2026-01-01', 'payload': {
            'method': ['route | ajouter | - | Lire']}},
        {'id': 'f2', 'decision': 'approved', 'decided_at': '2026-01-02', 'payload': {}},
        {'id': 'f3', 'decision': 'approved', 'decided_at': '2026-01-03', 'payload': {
            'method': ['route | modifier | M1 | Lire autrement']}},
    ]
    element = {'cle': 'e1', 'texte': 'Lire.', 'phase': 'exigences', 'source': 'a.md', 'section': '', 'ligne': 1}
    register = [('f2', {'e1': element | {'etat': 'reprise', 'cible': 'M1'}})]
    ordre = exigences.ordre_reference(rows)
    pending = method.reference(rows, lambda f: 'à intégrer' if f == 'f3' else None)
    assert pending[0]['text'] == 'Lire'
    attached, current = exigences.attachees(register, pending, ordre=ordre)
    assert not exigences.a_lire(element, current, {'M1'})
    assert 'rattachement à confirmer' not in '\n'.join(exigences.verbatim(attached, 'Lire', 500))
    approved = method.reference(rows)
    attached, current = exigences.attachees(register, approved, ordre=ordre)
    assert exigences.a_lire(element, current, {'M1'})
    assert 'rattachement à confirmer' in '\n'.join(exigences.verbatim(attached, 'Lire', 500))


def test_d68_classification_checkpoints_survive_failed_registry_write_and_clear_on_success(tmp_path, monkeypatch):
    import agents
    service = object.__new__(_load_coordination_service(monkeypatch))
    registre = tmp_path / 'registre.json'
    lecture = tmp_path / 'lecture.json'
    lots = tmp_path / 'lecture-lots.json'
    lecture.write_text('{}', encoding='utf-8')
    lots.write_text('{}', encoding='utf-8')
    service._registre_path = lambda *_: registre
    original = agents.keep

    def fail(*_args, **_kwargs):
        raise OSError('échec enregistrement simulé')

    monkeypatch.setattr(agents, 'keep', fail)
    with pytest.raises(OSError):
        service._garder_exigences('p', 'f', {'registre': {}})
    assert lecture.exists() and lots.exists() and not registre.exists()
    monkeypatch.setattr(agents, 'keep', original)
    service._garder_exigences('p', 'f', {'registre': {}})
    assert registre.exists() and not lecture.exists() and not lots.exists()


@pytest.mark.parametrize('modified', [False, True])
@pytest.mark.parametrize('parent_approved', [False, True])
def test_d65_inherited_registry_does_not_retimestamp_original_attachment(tmp_path, monkeypatch, modified, parent_approved):
    from types import SimpleNamespace
    import agents
    import method
    service = object.__new__(_load_coordination_service(monkeypatch))
    rows = [
        {'id': 'f1', 'parent_id': None, 'decision': 'approved', 'decided_at': '2026-01-01', 'payload': {
            'method': ['route | ajouter | - | Lire']}},
        {'id': 'f2', 'parent_id': 'f1', 'decision': 'approved' if parent_approved else 'correction',
         'created_at': '2026-01-02', 'decided_at': '2026-01-02', 'payload': {}},
        {'id': 'f3', 'parent_id': 'f2', 'decision': 'approved', 'decided_at': '2026-01-03', 'payload': {
            'method': ['route | modifier | M1 | Lire autrement'] if modified else []}},
    ]
    element = {'cle': 'e1', 'texte': 'Lire.', 'phase': 'exigences', 'source': 'a.md', 'section': '', 'ligne': 1}
    service.store = SimpleNamespace(framings=lambda _: rows)
    service._registre_path = lambda _p, fid: tmp_path / (fid + '.json')
    service._registres_lus = {}
    service._enonces = lambda *_: [element]
    agents.keep(tmp_path / 'f2.json', {'e1': element | {'etat': 'reprise', 'cible': 'M1'}})
    assert service._exigences_a_lire('project', 'repo') == ([element] if modified else [])
    covered = service._couverture('project', method.reference(rows), 'repo', True, cadrages=rows)['exigences']
    assert covered['non_lus'] == int(modified)
    # A true new classification by f3 is different from inheriting its parent.
    agents.keep(tmp_path / 'f3.json', {'e1': element | {'etat': 'reprise', 'cible': 'M1'}})
    assert service._exigences_a_lire('project', 'repo') == []


def test_d65_unclassified_retained_requirements_suspend_percentage_without_claiming_unread(monkeypatch):
    cls = _load_coordination_service(monkeypatch)
    from ai_coordinator_gui.views.dashboard_view import manques_texte

    state = cls.etat_couverture({'exigences': {'non_lus': 0, 'a_classer': 2}}, 0)
    assert state == 'incomplete'
    assert cls.pourcentage_affiche(100, state) is None
    said = manques_texte({'couverture': state, 'manquent': 0, 'a_classer': 2})
    assert '2 énoncés' in said and 'à classer' in said
    assert '0 section' not in said
    assert cls.etat_couverture({'exigences': {'non_lus': 0, 'a_classer': 0}}, 0) == 'complete'


def test_d65_framing_keeps_current_words_without_stale_exception_and_cites_missing_source_as_unconfirmed(monkeypatch):
    from types import SimpleNamespace
    import local_history
    import exigences
    service = object.__new__(_load_coordination_service(monkeypatch))
    old, = exigences.enonces('A.md', '## Origine\n\nLa sécurité exige la vérification.', 'exigences')
    current, = exigences.enonces('A.md', '\n\n## Nouvelle rubrique\n\nLa sécurité exige la vérification.', 'exigences')
    gone, = exigences.enonces('B.md', 'La sauvegarde doit rester activée.', 'exigences')
    same, = exigences.enonces('C.md', 'La limite est de 30 m.', 'exigences')
    shifted, = exigences.enonces('C.md', '\n\nLa limite est de 30 m.', 'exigences')
    elements = exigences.Inventaire('rev')
    elements.extend([current, shifted])
    elements.missing.append('B.md : source courante indisponible')
    item = {'id': 'M1', 'state': 'ouvert', 'enonces': [
        old | {'etat': 'reprise', 'sauf': 'Ancienne exception'},
        gone | {'etat': 'reprise'}, same | {'etat': 'reprise'}]}
    service.runs = SimpleNamespace(runs=lambda _: [])
    service.method = lambda *_a, **_kw: {'items': [item], 'text': 'Référentiel'}
    service.lecons = lambda *_a: {'erreur': ''}
    service._bloc_lecons = lambda *_a: ''
    service.ecarts_exigences = lambda *_a, **_kw: {'illisibles': False, 'ecarts': []}
    service._enonces = lambda *_: elements
    monkeypatch.setattr(local_history, 'active', lambda _: False)
    result = service._method_for('p', 'repo', 'Vérifier la sécurité')['text']
    assert f'La sécurité exige la vérification. [A.md:{current["ligne"]}]' in result
    assert 'contexte documentaire modifié' in result and 'Ancienne exception' not in result
    assert 'La sauvegarde doit rester activée.' in result and 'dernière lecture' in result
    assert f'La limite est de 30 m. [C.md:{shifted["ligne"]}]' in result

def test_chunk_schema_constrains_exact_current_ids_without_changing_checkpoint(tmp_path):
    store = coordinator.Store(tmp_path / 'test.db')
    pid = store.add_project('Test', str(tmp_path))
    sources = {f'rev:{c}.md': c * 1500 for c in 'abc'}
    calls = []
    incomplete = True

    class Structured:
        subscription = False

        def structured(self, rules, data, schema):
            request = json.loads(data)
            if 'chunk' in request:
                allowed = list(request['sources'])
                assert schema['properties']['sources']['items']['enum'] == allowed
                assert 'sources' in rules and 'exact keys' in rules
                calls.extend(allowed)
                if incomplete and allowed == ['S2']:
                    return _chunk_reply('S2', sources=['S999'])
                return _chunk_reply(allowed[0])
            final_sources=schema['properties']['sources']
            expected=list(request['sources_index'])
            assert final_sources['items']['enum']==expected
            assert final_sources['minItems']==final_sources['maxItems']==len(expected)
            final = {field: [] for field in coordinator.Store.FRAMING_FIELDS}
            final.update(objective='Plan complet', **request['extracted'])
            return json.dumps(final)

    framing.analyze(store, pid, 'Identique', sources, [], Structured(),
                    max_input_chars=2800, chunk_sources=True)
    assert calls == ['S1', 'S2', 'S3']
    assert 'enum' not in framing.CHUNK_SCHEMA['properties']['sources']['items']
    calls.clear()
    incomplete = False
    framing.analyze(coordinator.Store(store.path), pid, 'Identique', sources, [], Structured(),
                    max_input_chars=2800, chunk_sources=True)
    assert calls == ['S2']  # only rejected lot retried; valid notes are reused
