"""Targeted regression tests for AgentPool quota recovery and earliest-reset failover."""
from __future__ import annotations

import sys
import threading
import time
import types

import pytest


def _load_agents(monkeypatch):
    """Import agents module; stub Windows-only mxc/relay only when absent on Linux."""
    try:
        import agents  # noqa: F401
        return agents
    except ImportError:
        mxc = types.ModuleType('mxc')
        mxc.enabled = lambda: False
        mxc.available = lambda: False
        mxc.folder = lambda: None
        monkeypatch.setitem(sys.modules, 'mxc', mxc)
        import agents
        return agents


class _FakeAgent:
    def __init__(self, agent_id, label, state_seq, *, advanced=True, subscription=True, can_write=True):
        self.id = agent_id
        self.label = label
        self.key = f'{agent_id}/default'
        self.advanced = advanced
        self.subscription = subscription
        self.can_write = can_write
        self.local = False
        self.models = ()
        self.blind = False
        self._seq = list(state_seq)
        self.calls = 0

    def status(self):
        self.calls += 1
        return self._seq.pop(0) if len(self._seq) > 1 else self._seq[0]

    def levels(self):
        return (2,) if self.advanced else (0,)


def _make_pool(agents_mod, tmp_path, agents_map, *, coordinator='claude'):
    pool = object.__new__(agents_mod.AgentPool)
    pool.path = tmp_path / 'agents.json'
    pool.agents = agents_map
    pool._lock = threading.Lock()
    pool._cache = {}
    pool.TTL_S = 60
    pool.settings = lambda: {
        'coordinator': coordinator,
        'enabled': {aid: True for aid in agents_map},
    }
    pool._au_seuil = lambda _aid, st: st
    return pool


def test_status_cache_expires_at_reset_at(monkeypatch, tmp_path):
    agents_mod = _load_agents(monkeypatch)
    now = time.time()
    agent = _FakeAgent('codex', 'Codex', [
        agents_mod.AgentStatus('quota', 'Épuisé', reset_at=now + 0.15),
        agents_mod.AgentStatus('ready', 'Prêt'),
    ])
    pool = _make_pool(agents_mod, tmp_path, {'codex': agent}, coordinator='codex')

    first = pool.status('codex')
    assert first.state == 'quota'
    assert agent.calls == 1

    # Before reset_at: still cached
    second = pool.status('codex')
    assert second.state == 'quota'
    assert agent.calls == 1

    # Right after reset_at (well before TTL_S=60): cache must have expired and re-probed
    time.sleep(0.25)
    third = pool.status('codex')
    assert third.state == 'ready'
    assert agent.calls == 2


def test_coordinator_reports_earliest_reset_across_advanced_agents(monkeypatch, tmp_path):
    agents_mod = _load_agents(monkeypatch)
    now = time.time()
    claude = _FakeAgent('claude', 'Claude', [
        agents_mod.AgentStatus('quota', 'Épuisé 4h', reset_at=now + 14400),
    ])
    codex = _FakeAgent('codex', 'Codex', [
        agents_mod.AgentStatus('quota', 'Épuisé 15m', reset_at=now + 900),
    ])
    pool = _make_pool(agents_mod, tmp_path, {'claude': claude, 'codex': codex}, coordinator='claude')

    with pytest.raises(agents_mod.AgentError) as exc_info:
        pool.coordinator()

    assert exc_info.value.kind == 'quota'
    assert exc_info.value.reset_at == pytest.approx(now + 900, abs=1.0)
