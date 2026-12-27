"""Unit tests for the qualification harness (run separately from the product)."""
import json

import pytest

from suite import balance, summarize, usable_times


def test_short_failures_and_skips_do_not_train_scheduler():
    summary = dict(times={'a': 12, 'b': .01}, skipped=['b'], codes={'0': 0})
    assert usable_times(summary) == {'a': 12}
    assert not usable_times(dict(summary, errors=['incomplete']))
    assert not usable_times(dict(summary, codes={'0': 1}))


def test_order_independent_of_wall_clock():
    keys = ['a', 'b', 'c', 'd', 'test_a_stop_ends_every_process']
    plan = balance(keys, 2, dict(a=2, b=4, c=3, d=1))
    assert plan == {'b': 0, 'c': 1, 'a': 1, 'd': 0, keys[-1]: -1}
    assert set(plan) == set(keys)


def record(k, phase, status='passed'):
    return dict(id=k, phase=phase, status=status, seconds=.5)


def write(out, rows):
    (out / '0.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf8')


def test_skipped_setup_and_all_phases(tmp_path):
    write(tmp_path, [record('s', 'setup', 'skipped'), record('s', 'teardown'),
                     *(record('p', phase) for phase in ('setup', 'call', 'teardown'))])
    result = summarize(tmp_path, {'s': 0, 'p': 0}, {0: 0})
    assert not result['errors'] and result['skipped'] == ['s']
    assert result['counts'] == {'passed': 1, 'skipped': 1}
    assert result['times'] == {'p': 1.5, 's': 1.0}


@pytest.mark.parametrize('bad', ['exit', 'duplicate', 'missing', 'wrong', 'failed', 'empty', 'extra'])
def test_fails_closed_even_if_there_are_passing_tests(tmp_path, bad):
    rows = [record(k, p) for k in ('a', 'b') for p in ('setup', 'call', 'teardown')]
    if bad == 'duplicate':
        rows.append(rows[1])
    if bad == 'missing':
        rows.pop()
    if bad == 'wrong':
        rows[-1]['id'] = 'a'
    if bad == 'failed':
        rows[-1]['status'] = 'failed'
    if bad == 'empty':
        rows = []
    if bad == 'extra':
        rows.append(record('c', 'call'))
    write(tmp_path, rows)
    assert summarize(tmp_path, {'a': 0, 'b': 0}, {0: int(bad == 'exit')})['errors']

