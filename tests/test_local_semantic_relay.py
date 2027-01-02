"""Read-only model relay qualification, using the real reflection/chunking/selection path."""
import json
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from agents import Agent, AgentPool, AgentStatus, Model, OllamaAgent, STANDARD
from framing import CHUNK_SCHEMA
from orchestrator import framed_plan, needed
import reflection


FIRST = 'qwen2.5-coder:7b'
SECOND = 'qwen3.5:9b'
DIGESTS = OllamaAgent.BOUNDED_REVIEW_DIGESTS
SHA = 'a' * 40
FILES = ('src/coordinator/rapport.py', 'tests/test_rapport.py')
IDEA = ('Corrige `src/coordinator/rapport.py` : un coût mesuré de 0,004 € est affiché 0,00 €. '
        'Dans le résumé du rapport, affiche les montants positifs sous un centime sans les ramener à zéro, '
        'comme 0,004 €. Conserve le format usuel à partir d’un centime, le coût nul et la mention séparée de '
        'part non vérifiable. Ajoute les cas .004, .01 et 0 avec/sans part inconnue à `tests/test_rapport.py`, sans autre modification.')
LOT = 'Corriger le format des petits coûts positifs et préserver les autres affichages puis tester les cas demandés.'


def framing_run(monkeypatch, *, inventory=None, full_fit=False, synth_fit=True, chunk_fit=True, partial=False,
                bad_alternate=False, remote_standard=False, policy='exigence', primary_valid=False,
                original_synth_fit=True, changed_digest=False, missing=False, long_notes=False, paid_level=STANDARD,
                withdrawn=False, unknown_context=False, fit_error=False, context_error=False):
    inventory = dict(DIGESTS if inventory is None else inventory)
    local = OllamaAgent()
    ran, calls, checks, probes, payloads, authors = [], [], [], [], [], {}

    def live_inventory():
        return {k: v for k,v in {**inventory, **({FIRST: 'f' * 64} if changed_digest and ran else {})}.items()
                if not (withdrawn and ran and k != FIRST)}

    monkeypatch.setattr(local, '_inventory', live_inventory)
    def context(self, *_):
        if self.model != FIRST:
            if context_error:
                raise OSError('context inventory unavailable')
            if unknown_context:
                return None
        return {'num_ctx': 4096, 'max_num_ctx': 8192, 'max_input_chars': 6000}

    monkeypatch.setattr(OllamaAgent, 'context_budget', context)

    def read_fit(self, prompt, schema=None):
        obj = json.loads(prompt.rsplit('--- DONN\u00c9ES ---\n', 1)[1])
        kind = 'chunk' if 'chunk' in obj else 'synthesis' if 'sources_index' in obj else 'full'
        checks.append((self.model, kind))
        if self.model == FIRST:
            return original_synth_fit if kind == 'synthesis' else False
        if fit_error:
            raise OSError('context metadata unavailable')
        return {'chunk': chunk_fit, 'synthesis': synth_fit, 'full': full_fit}[kind]

    monkeypatch.setattr(OllamaAgent, 'read_prompt_fits', read_fit)

    def adapter(ident, level, *, paid=False):
        a = Agent(); a.id = a.label = ident; a.model = ident; a.subscription = paid
        a.models = (Model(ident, level, 'medium', 'medium', '', ''),)
        a.status = lambda: AgentStatus('ready', 'offre observée')
        return a

    free = adapter('free', STANDARD if remote_standard else 1)
    paid = adapter('paid', paid_level, paid=True)
    pool = AgentPool('unused.json', [local, free, paid])
    monkeypatch.setattr(pool, 'settings', lambda: {'enabled': dict.fromkeys(pool.agents, True), 'coordinator': None})
    monkeypatch.setattr(pool, 'observed', lambda *a, **k: {})
    # If the initially selected candidate lacks a digest, keep the genuine
    # normal selection by simulating recent failures of the qualified second.
    monkeypatch.setattr(pool, 'failing', lambda key, **k: pool.STREAK if inventory.get(FIRST) is None and key.endswith(SECOND) else 0)

    def status(ident, **kw):
        assert not kw.get('refresh')
        probes.append(ident)
        return pool.agents[ident].status()

    monkeypatch.setattr(pool, 'status', status)
    refs = {SHA + ':' + name: 'def operation(): pass\n#' + c * 5000
            for name, c in zip(FILES, 'xy')}
    store = SimpleNamespace(path=Path('unused.db'), framings=lambda _: [])

    @contextmanager
    def trans():
        yield SimpleNamespace(execute=lambda *a: SimpleNamespace(fetchone=lambda: {
            'name': 'P', 'repository': 'repo', 'branch': 'developpement'}))

    def add(project, idea, payload, **kw):
        payloads.append(payload)
        return 'synthetic-id'

    store.transaction, store.add_framing = trans, add

    @contextmanager
    def snapshot(*_):
        yield Path('.'), set(FILES)

    for name, fake in {
        'head': lambda *_: SHA,
        'collect_named_code_sources': lambda *a, **k: {'sources': refs, 'missing': ['source absente'] if missing else [], 'budget_reste': 0},
        'collect_project': lambda *a, **k: {'revision': SHA, 'etat': {'revision': SHA}, 'sources': {}, 'missing': [], 'reutilises': []},
        'inventaire': lambda *_: (None, []), 'selection': lambda _: [],
        'local_state': lambda *a, **k: 'inventaire', 'snapshot': snapshot,
    }.items():
        monkeypatch.setattr(reflection, name, fake)

    def structured(provider, rules, data, schema):
        obj = json.loads(data)
        source_ids = list(obj.get('sources_index', obj.get('sources', {})))
        kind = 'chunk' if 'chunk' in obj else 'synthesis' if 'sources_index' in obj else 'full'
        model = provider.agent.model
        calls.append((model, kind, obj.get('chunk'), tuple(source_ids)))
        ran.append(True)
        provider.reported_models.append(model)
        assert provider.agent.id != 'paid'
        named = set(source_ids) & {'S1', 'S2'}
        if kind == 'chunk':
            good = (primary_valid or (partial and named == {'S1'})) if model == FIRST else not bad_alternate
            note = {k: [] for k in CHUNK_SCHEMA['required']}
            note['sources'] = source_ids
            if good:
                note['assumptions'] = [f'{s}: preuve factuelle du lot {obj["chunk"]}.' + (' preuve détaillée' * 180 if long_notes else '') for s in sorted(named)]
            return json.dumps(note)
        assert model != FIRST or primary_valid, 'un modèle rejeté ne doit pas refaire la synthèse'
        answer = {k: [] for k in schema['required']}
        known = obj.get('extracted', {})
        answer.update(known)
        answer.update(objective='Corriger le format du rapport', sources=source_ids,
                      lots=[LOT], acceptance=['Petit montant positif conservé, zéro distinct.'],
                      etapes=['1 | simple | ' + ', '.join(FILES) + ' | -'])
        if kind == 'full':
            answer['assumptions'] = ['S1', 'S2'] if bad_alternate else [f'{s}: note factuelle.' for s in sorted(named)]
        return json.dumps(answer)

    monkeypatch.setattr(reflection._AgentProvider, 'structured', structured)
    # Invalid project ID only in this in-memory fixture intentionally suppresses
    # disk checkpoints/rejection archives. The real application tests use normal IDs.
    fid, author = reflection.reflect(store, 'synthetic/readonly', '.', IDEA, pool,
                                    choix_gratuit=(IDEA, policy), author_meta=authors)
    assert fid == 'synthetic-id' and len(payloads) == 1
    return payloads[0], calls, checks, probes, author, authors


def test_semantic_reject_relays_to_distinct_available_local_model_at_same_level(monkeypatch):
    payload, calls, checks, probes, author, meta = framing_run(monkeypatch, full_fit=True)
    assert payload['lots'] == [LOT] and not payload['missing_sources']
    assert set(SHA + ':' + f for f in FILES) <= set(payload['sources'])
    plan = framed_plan(payload)
    assert len(plan) == 1 and needed(plan[0], tested=True) == 1 and tuple(plan[0]['files']) == FILES
    assert [(m, k) for m, k, *_ in calls if m != FIRST] == [(SECOND, 'full')]
    assert author == 'ollama' and meta['model'] == SECOND and meta['level'] == STANDARD
    assert 'paid' not in probes


def test_full_relay_outside_context_uses_only_rejected_chunks_then_same_model_synthesis(monkeypatch):
    payload, calls, checks, *_ = framing_run(monkeypatch, full_fit=False)
    assert payload['lots'] == [LOT] and not payload['missing_sources']
    assert (SECOND, 'full') in checks
    assert any(m == SECOND and k == 'chunk' for m, k, *_ in calls)
    assert [(m, k) for m, k, *_ in calls if k != 'chunk'] == [(SECOND, 'synthesis')]


def test_useful_notes_not_repeated_and_preserved_verbatim(monkeypatch):
    payload, calls, _, _, _, _ = framing_run(monkeypatch, partial=True)
    assert payload['lots'] == [LOT] and not payload['missing_sources']
    good = [label for m, k, label, keys in calls if m == FIRST and k == 'chunk' and set(keys) & {'S1','S2'} == {'S1'}]
    assert good
    assert not any(m == SECOND and k == 'chunk' and label in good for m,k,label,_ in calls)
    assert all(f'S1: preuve factuelle du lot {label}.' in payload['assumptions'] for label in good)


@pytest.mark.parametrize('inventory', [
    {FIRST: DIGESTS[FIRST], 'qwen2.5-coder:7b-alias': DIGESTS[FIRST]},
    {FIRST: DIGESTS[FIRST], SECOND: None},
    {FIRST: None, SECOND: DIGESTS[SECOND]},
    {FIRST: DIGESTS[FIRST], 'qwen3.5:4b': 'b' * 64},
])
def test_alternative_needs_current_distinct_known_digest_and_level(monkeypatch, inventory):
    payload, calls, _, probes, *_ = framing_run(monkeypatch, inventory=inventory)
    assert not payload['lots'] and payload['missing_sources']
    assert all(m == calls[0][0] for m, *_ in calls)
    assert 'paid' not in probes


@pytest.mark.parametrize('kwargs', [{'bad_alternate': True, 'full_fit': True},
     {'bad_alternate': True}, {'chunk_fit': False}, {'synth_fit': False}, {'changed_digest': True}, {'missing': True},
     {'withdrawn': True}, {'unknown_context': True}, {'fit_error': True}, {'context_error': True}])
def test_failed_or_unfitting_alternative_never_claims_plan(monkeypatch, kwargs):
    payload, calls, *_ = framing_run(monkeypatch, **kwargs)
    assert not payload['lots']
    alt = [(m,k) for m,k,*_ in calls if m != FIRST]
    if kwargs.get('bad_alternate'):
        assert len(alt) == 1
    if kwargs.get('chunk_fit') is False or any(kwargs.get(k) for k in ('changed_digest','missing','withdrawn','unknown_context','fit_error','context_error')):
        assert not alt
    if kwargs.get('synth_fit') is False:
        assert alt and all(k == 'chunk' for _, k in alt)


def test_existing_interprovider_relay_keeps_priority(monkeypatch):
    payload, calls, *_ = framing_run(monkeypatch, remote_standard=True)
    assert payload['lots'] == [LOT]
    assert [(m,k) for m,k,*_ in calls if m != FIRST] == [('free', 'full')]


def test_synthesis_budget_alone_does_not_activate_new_local_relay(monkeypatch):
    payload, calls, *_ = framing_run(monkeypatch, primary_valid=True, original_synth_fit=False, long_notes=True)
    assert not payload['lots'] and not any(m != FIRST for m,*_ in calls)


def test_preference_without_other_admissible_provider_keeps_previous_behavior(monkeypatch):
    payload, calls, *_ = framing_run(monkeypatch, policy='preference', paid_level=3)
    assert not payload['lots'] and all(m == FIRST for m,*_ in calls)


def test_second_failure_stops_even_with_third_local_model_available(monkeypatch):
    payload, calls, *_ = framing_run(monkeypatch, inventory={**DIGESTS, 'llama3.1:8b': 'c' * 64}, bad_alternate=True)
    assert not payload['lots']
    assert [(m,k) for m,k,*_ in calls if m != FIRST] == [(SECOND, 'chunk')]


def test_relay_cap_never_exceeded_to_force_synthesis(monkeypatch):
    import framing
    _, calls, *_ = framing_run(monkeypatch)
    first = [c for c in calls if c[0] == FIRST]
    alt_chunks = [c for c in calls if c[0] == SECOND and c[1] == 'chunk']
    assert len(first) == len(alt_chunks) and alt_chunks
    monkeypatch.setattr(framing, 'MAX_CHUNKS', len(first))
    payload, calls, *_ = framing_run(monkeypatch)
    alt = [c for c in calls if c[0] == SECOND]
    assert len(alt) == len(first) and all(c[1] == 'chunk' for c in alt)
    assert not payload['lots']
