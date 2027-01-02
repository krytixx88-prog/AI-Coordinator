"""Anticipate independent control without lowering the approved scope or cost."""
from types import SimpleNamespace

import pytest
from agents import ADVANCED, ECONOMY, STANDARD, WRITE, Agent, AgentError, AgentPool, AgentStatus, Model
from orchestrator import Control, Orchestrator


class Selected(Exception):
    """Stop just before the real adapter could be called, after selection."""


def adapter(name, levels, *, local=False, subscription=False, ready=True):
    agent = Agent()
    agent.id = agent.label = name
    agent.local, agent.subscription = local, subscription
    agent.models = tuple(Model(f'{name}-{n}', n, 'medium', 'medium', '', '') for n in levels)
    agent.model = agent.models[0].name
    agent.status = lambda: AgentStatus('ready' if ready else 'quota', 'observed')
    return agent


def author(name, level=ECONOMY, **more):
    return {'kind': 'development', 'agent': name, 'model': name, 'level': level, **more}


def choose(*, agents=None, authors=(), voeu='exigence', level=ECONOMY, kind='development',
           difficulty='simple', lots=1, tested=True, failures=(), read_failures=(), avoid=(), prefer='', probe_error=False):
    local = adapter('local', [ECONOMY, STANDARD], local=True)
    free = adapter('free', [ECONOMY])
    paid = adapter('paid', [ADVANCED], subscription=True)
    pool = AgentPool('unused.json', agents if agents is not None else [local, free, paid])
    pool.settings = lambda: {'enabled': dict.fromkeys(pool.agents, True), 'coordinator': None}
    probes = []

    def status(ident, **kw):
        assert not kw.get('refresh')
        probes.append(ident)
        return pool.agents[ident].status()

    pool.status = status
    pool.observed = lambda *a, **k: {}
    pool.failing = lambda key, **kw: (pool.STREAK if key.partition('/')[0] in
             (failures if kw.get('write') else read_failures) else 0)
    select = pool.select

    def checked_select(**kw):
        if probe_error and not kw.get('write') and kw.get('strict_level'):
            raise AgentError('unavailable', 'probe unavailable')
        return select(**kw)

    pool.select = checked_select
    spec = {'difficulty': difficulty, 'changes_files': True, 'title': 'Format rapport',
            'instructions': 'Affichage decimal'}
    run = {'plan': [spec] * lots, 'commands': ['python -m pytest'] if tested else []}
    step = {'id': 'step', 'title': 'Format rapport', 'kind': kind, 'partial': None}
    chain = object.__new__(Orchestrator)
    chain.pool = pool
    selected = {}

    def update_step(_, **data):
        selected.update(data)
        raise Selected

    chain.runs = SimpleNamespace(run=lambda _: run, steps=lambda _: list(authors), update_step=update_step)
    chain._voeu = lambda _: (voeu, STANDARD)
    chain._wish = lambda _: 'Affichage decimal'
    chain._step_by_id = lambda *_: step
    with pytest.raises(Selected):
        chain._ask('synthetic', step, 'test', None, Control(), mode=WRITE, level=level,
                   avoid=avoid, prefer=prefer)
    return selected, probes


def test_first_writer_keeps_the_only_independent_standard_reviewer():
    chosen, probes = choose()
    assert (chosen['agent'], chosen['level']) == ('free', ECONOMY)
    assert 'local' in probes and 'paid' not in probes
    assert 'contr' in chosen['reason'].casefold()


def test_normal_writer_unchanged_when_independent_review_is_already_possible():
    local = adapter('local', [ECONOMY, STANDARD], local=True)
    peer = adapter('peer', [ECONOMY, STANDARD])
    chosen, _ = choose(agents=[local, peer])
    assert chosen['agent'] == 'local'
    assert 'contr' not in chosen['reason'].casefold()


@pytest.mark.parametrize('case', ['unavailable', 'wrong_level', 'repeat_failures', 'no_alternative'])
def test_no_viable_alternative_keeps_original_choice(case):
    local = adapter('local', [ECONOMY, STANDARD], local=True)
    agents = [local] if case == 'no_alternative' else [local, adapter('free',
              [STANDARD] if case == 'wrong_level' else [ECONOMY], ready=case != 'unavailable')]
    chosen, _ = choose(agents=agents, failures=('free',) if case == 'repeat_failures' else ())
    assert chosen['agent'] == 'local'


def test_prior_authors_are_excluded_even_if_not_the_last_writer():
    chosen, _ = choose(authors=[author('free', detail={'auteurs': [('local', 'local-1', ECONOMY)]})],
                       kind='correction', prefer='local')
    assert chosen['agent'] == 'local'  # no independent reviewer could be preserved


def test_same_lot_repair_prefers_existing_author_to_keep_reviewer():
    chosen, _ = choose(authors=[author('free')], kind='correction', prefer='local')
    assert chosen['agent'] == 'free'


@pytest.mark.parametrize('kwargs', [{'voeu': 'preference'}, {'lots': 2}, {'difficulty': 'standard'}, {'tested': False}])
def test_outside_bounded_strict_scope_normal_selection_is_unchanged(kwargs):
    chosen, _ = choose(**kwargs)
    assert chosen['agent'] == 'local'


def test_reviewer_repeated_read_failures_are_not_a_viable_alternative():
    chosen, _ = choose(read_failures=('local',))
    assert chosen['agent'] == 'local'


def test_correction_never_lowers_the_requested_level_to_save_a_reviewer():
    chosen, probes = choose(authors=[author('free')], kind='correction', level=STANDARD)
    assert (chosen['agent'], chosen['level']) == ('local', STANDARD)
    assert 'paid' not in probes


def test_prior_effective_standard_author_requires_advanced_review_even_with_simple_plan():
    chosen, probes = choose(authors=[author('free', STANDARD)], kind='correction', prefer='local')
    assert chosen['agent'] == 'local'
    assert 'paid' not in probes


def test_failed_speculative_probe_does_not_suspend_a_usable_writer():
    chosen, _ = choose(probe_error=True)
    assert chosen['agent'] == 'local'
