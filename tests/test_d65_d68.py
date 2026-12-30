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
