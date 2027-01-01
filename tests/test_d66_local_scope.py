"""A low-level relay must have an explicit, harmless, tested write scope."""
import json
from pathlib import Path

import pytest
from agents import ADVANCED, ECONOMY, STANDARD, WRITE, AgentError, Choice
from orchestrator import Control, Suspended
import orchestrator
from test_d66_cost_policy import Candidate
from test_orchestrator import Scripted, spec


@pytest.mark.parametrize('level,commands,lot,kind', [
    (ADVANCED, True, 'Corrige la sécurité et le paiement.', 'development'),
    (STANDARD, True, 'Corrige la sécurité et le paiement.', 'development'),
    (STANDARD, False, 'Clarifier add.', 'development'),
    (STANDARD, True, 'Clarifier add.', 'correction'),
])
def test_d66_lower_local_attempt_has_to_be_explicitly_admissible(world, monkeypatch, level, commands, lot, kind):
    from test_orchestrator import TEST
    def exhausted(*args):
        raise AgentError('quota', 'forfait épuisé')
    high = Scripted('cloud', build=exhausted)
    low = Candidate('local-low', False, local=True, advanced=False)
    chain, run_id = world(high, low, lots=(lot,), commands=(TEST,) if commands else ())
    chain.pool.set_enabled(low.id, True)
    monkeypatch.setenv('AI_COORDINATOR_LOCAL_FALLBACK', '1')
    step = next(s for s in world.runs.steps(run_id) if s['kind'] == kind)
    choices = iter([Choice(high, level, 'premier'), None])
    monkeypatch.setattr(chain.pool, 'select', lambda **_: next(choices, None))
    allowed = []
    def fallback(**options):
        allowed.append(options.get('allow_lower', True))
        return (Choice(low, ECONOMY, 'relais local'), True) if allowed[-1] and len(allowed) == 1 else (None, False)
    monkeypatch.setattr(chain.pool, 'select_with_local_fallback', fallback)
    with pytest.raises(Suspended):
        chain._ask(run_id, step, lot, world.root, Control(), mode=WRITE, level=level)
    assert allowed and not any(allowed)
    assert high.calls == ['write'] and low.called == 0


def test_local_scope_is_only_tested_ordinary_standard_writes():
    valid = spec(0, difficulty='standard', files=['calc.py'])
    assert orchestrator.bounded_local_files(valid, tested=True) == ('calc.py',)
    assert orchestrator.bounded_local_files(valid, tested=False) == ()
    assert orchestrator.bounded_local_files(valid | {'instructions': 'Migration de la base'}, tested=True) == ()
    assert orchestrator.bounded_local_files(valid | {'difficulty': 'complex'}, tested=True) == ()
    assert orchestrator.bounded_local_files(valid | {'files': []}, tested=True) == ()
    assert orchestrator.bounded_local_files(valid | {'files': ['../outside.py']}, tested=True) == ()
    assert orchestrator.bounded_local_files(valid | {'files': ['src/security/enclosure.py']}, tested=True) == ()
    assert orchestrator.bounded_local_files(valid | {'files': ['password.py']}, tested=True) == ()


def test_low_level_local_edit_outside_named_files_is_refused_and_restored(world, monkeypatch):
    from test_orchestrator import TEST
    def exhausted(*args):
        raise AgentError('quota', 'forfait épuisé')
    attempts = []
    class Local(Candidate):
        def _run(self, prompt, *args):
            attempts.append(prompt)
            before = (world.root / 'test_calc.py').read_text(encoding='utf-8')
            data = {'edits': [{'file': 'test_calc.py', 'search': before, 'replace': '# modification hors lot\n'}], 'no_changes': False}
            return json.dumps(data), data, 0.0, {}
    high = Scripted('cloud', build=exhausted)
    local = Local('local-gratuit', False, local=True, advanced=False)
    chain, run_id = world(high, local, commands=(TEST,))
    chain.pool.set_enabled(local.id, True)
    monkeypatch.setenv('AI_COORDINATOR_LOCAL_FALLBACK', '1')
    step = next(s for s in world.runs.steps(run_id) if s['kind'] == 'development')
    choices = iter([Choice(high, STANDARD, 'premier'), None])
    monkeypatch.setattr(chain.pool, 'select', lambda **_: next(choices, None))
    allowed = []
    def fallback(**options):
        allowed.append(options.get('allow_lower'))
        return (Choice(local, ECONOMY, 'relais local'), True) if len(allowed) == 1 else (None, False)
    monkeypatch.setattr(chain.pool, 'select_with_local_fallback', fallback)
    from test_orchestrator import sh
    folder = world.tmp / 'clone'
    sh(world.tmp, 'clone', '--', str(world.root), str(folder))
    base = chain._git(folder, 'rev-parse', 'HEAD').strip()
    original = (folder / 'test_calc.py').read_bytes()
    with pytest.raises(Suspended, match='hors périmètre'):
        chain._ask(run_id, step, 'Clarifier add', folder, Control(), mode=WRITE, level=STANDARD,
                   local_files=('calc.py',), reset=lambda: chain._reset(folder, base))
    assert len(attempts) == 1 and (folder / 'test_calc.py').read_bytes() == original
    assert allowed[0] is True


def test_review_preserves_initial_plan_difficulty_even_if_writer_was_lower():
    makers = [{'level': ECONOMY}]
    for difficulty, expected in [('simple', STANDARD), ('standard', ADVANCED), ('complex', ADVANCED)]:
        run = {'plan': [spec(0, difficulty=difficulty)], 'commands': [['pytest']]}
        assert orchestrator.review_level(run, makers) == expected
    assert not orchestrator.light_review({'plan': [spec(0, difficulty='complex')], 'corrections': 0,
                                         'tests': {'results': [{'status': 'passed'}]}}, makers)


def test_ordinary_tested_low_level_write_can_still_progress_inside_scope(world, monkeypatch):
    from test_orchestrator import TEST, sh
    attempts = []
    def exhausted(*args):
        raise AgentError('quota', 'forfait épuisé')
    class Local(Candidate):
        def _run(self, prompt, *args):
            attempts.append(prompt)
            data = {'edits': [{'file': 'calc.py', 'search': 'return b + a', 'replace': 'return a + b'}], 'no_changes': False}
            return json.dumps(data), data, 0.0, {}
    high = Scripted('cloud', build=exhausted)
    local = Local('local-gratuit', False, local=True, advanced=False)
    chain, run_id = world(high, local, commands=(TEST,))
    chain.pool.set_enabled(local.id, True)
    monkeypatch.setenv('AI_COORDINATOR_LOCAL_FALLBACK', '1')
    choices = iter([Choice(high, STANDARD, 'premier'), None])
    monkeypatch.setattr(chain.pool, 'select', lambda **_: next(choices, None))
    def fallback(**options):
        assert options['allow_lower'] is True
        return Choice(local, ECONOMY, 'relais local'), True
    monkeypatch.setattr(chain.pool, 'select_with_local_fallback', fallback)
    step = next(s for s in world.runs.steps(run_id) if s['kind'] == 'development')
    folder = world.tmp / 'clone'
    sh(world.tmp, 'clone', '--', str(world.root), str(folder))
    base = chain._git(folder, 'rev-parse', 'HEAD').strip()
    agent, _ = chain._ask(run_id, step, 'Clarifier add', folder, Control(), mode=WRITE, level=STANDARD,
                          local_files=('calc.py',), reset=lambda: chain._reset(folder, base))
    assert agent is local and len(attempts) == 1
    assert 'return a + b' in (folder / 'calc.py').read_text(encoding='utf-8')
    assert chain._changes(folder) == ['calc.py']
