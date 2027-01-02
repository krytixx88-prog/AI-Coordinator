"""Pure G3 eligibility: never execute a test, construct a proof or touch real memory."""
import hashlib
import json
import sqlite3

import pytest
from local_history import EpisodeStore, first_pass_repair_episode, skill_report

BASE, HEAD = 'a' * 40, 'b' * 40
TEST_BLOB = 'c' * 40
SOURCE, TEST = 'src/calc.py', 'tests/test_calc.py'
ARGV = ['python', '-m', 'pytest', '-q', '--import-mode=importlib', TEST]
FINGERPRINT = ['python','3.13','packages','app','git','Windows','MXC']
# A generated identifier may contain private data: only its hash may survive.
RED, OK = TEST + '::test_repair[PRIVATE_PARAMETER]', TEST + '::test_old'


@pytest.fixture
def evidence():
    proof = dict(kind='base_with_candidate_tests', base=BASE, head=HEAD, argv=list(ARGV),
                 empreinte=list(FINGERPRINT), overlay=[dict(path=TEST, blob=TEST_BLOB, sha256='d' * 64)],
                 nodes=[RED, OK], red={RED:'failed', OK:'passed'}, green={RED:'passed', OK:'passed'})
    review = dict(commit=HEAD, verdict='approved', independent=True, agent='reviewer',
                  criteria=[dict(criterion='Known criterion', status='met')], issues=[])
    results = [dict(argv=list(ARGV), empreinte=list(FINGERPRINT), code=0, status='passed',
                    output='2 passed in 0.03s', failed=[]),
               dict(tool='ruff', code=0, status='passed', output='All checks passed!')]
    run = dict(state='delivered', corrections=0, accepted=None, base_sha=BASE, head_sha=HEAD,
               base_branch='developpement', review=review,
               tests=dict(commit=HEAD, results=results, red_green_overlay=proof),
               plan=[dict(changes_files=True, files=[SOURCE,TEST])])
    steps = [dict(kind='development', state='completed', agent='dev', model='qwen-coder', level=2,
                  detail=dict(commit=HEAD, files=[SOURCE,TEST], unplanned=[])),
             dict(kind='correction', state='skipped'),
             dict(kind='review', state='completed', agent='reviewer', level=3)]
    facts = dict(integrated=True, integration_head=HEAD, integration_branch='developpement',
                 parents=[BASE], changes=[('M',SOURCE,3,2),('M',TEST,10,0)], blobs={TEST:TEST_BLOB},
                 normal_delivery=True, adopted=False, no_reserves=True, scope_allowed=True,
                 expected_criteria=['Known criterion'])
    return run, steps, facts


def test_eligible_first_pass_is_pure_and_uses_existing_idempotent_store(evidence, tmp_path, monkeypatch):
    run, steps, facts = evidence
    home = tmp_path / 'unused-history'
    monkeypatch.setattr('local_history.HOME', home)
    path = tmp_path / 'explicit-test.sqlite'
    with monkeypatch.context() as pure:
        pure.setattr(sqlite3, 'connect', lambda *args, **kwargs: pytest.fail('pure check opened a database'))
        episode = first_pass_repair_episode(run, steps, **facts)
    digest = hashlib.sha256(json.dumps([RED]).encode()).hexdigest()
    assert episode == (SOURCE, 'R\u00e9gression pytest ' + digest, 'Avant ' + BASE, 'Correction Git ' + HEAD, 'qwen-coder')
    assert not home.exists() and not path.exists()
    store = EpisodeStore(path)
    assert store.record_validated_fix(*episode, once=True) == store.record_validated_fix(*episode, once=True)
    assert skill_report(path)['episodes'] == 1
    with sqlite3.connect(path) as db:
        row = db.execute('select target_relpath,error_signature,anti_pattern,validated_fix,model_id from validated_episodes').fetchone()
    assert row == episode and 'PRIVATE_PARAMETER' not in str(row)


@pytest.mark.parametrize('delta', [
    {'integrated':False}, {'integration_head':'e'*40}, {'integration_branch':'autre'},
    {'parents':[BASE,'e'*40]}, {'parents':['e'*40]}, {'normal_delivery':False},
    {'adopted':True}, {'no_reserves':False}, {'scope_allowed':False},
    {'expected_criteria':['Known criterion','Omitted criterion']}, {'expected_criteria':['Other criterion']},
    {'blobs':{TEST:'e'*40}},
    {'changes':[('M',SOURCE,3,2),('M',TEST,10,0),('M','src/other.py',1,0)]},
    {'changes':[('A',SOURCE,3,2),('M',TEST,10,0)]},
    {'changes':[('M','src/security/guard.py',3,2),('M',TEST,10,0)]},
    {'changes':[('M','conftest.py',3,2),('M',TEST,10,0)]},
    {'changes':[('M','../calc.py',3,2),('M',TEST,10,0)]},
])
def test_no_episode_without_actual_integration_and_scope(evidence, delta):
    run, steps, facts = evidence
    assert first_pass_repair_episode(run, steps, **(facts | delta)) is None


@pytest.mark.parametrize('case', [
    'state','corrections','accepted','review_stale','review_self','review_level','review_bounded',
    'criteria','criteria_empty','criteria_wrong','criteria_unmatched','criteria_duplicates','blocking','test_stale','not_green','normal_rights','normal_skipped','normal_contradictory',
    'normal_partial','normal_reused','normal_fingerprint','normal_argv','normal_count','overlay_missing',
    'overlay_kind','overlay_base','overlay_head','overlay_red_empty','overlay_green_fail','overlay_nodes_duplicate',
    'overlay_nodes_missing','overlay_outside','overlay_unmeasured','overlay_hash','overlay_blob','overlay_command',
    'overlay_fingerprint','second_dev','correction_completed','split_author','step_stale','step_unplanned',
    'plan_extra','bad_model','step_skipped','review_step_missing','review_step_mismatch',
    'review_step_standard','review_step_economy','review_step_suspended','review_step_duplicate',
])
def test_refuses_unproven_or_ambiguous_evidence(evidence, case):
    run, steps, facts = evidence
    proof, normal = run['tests']['red_green_overlay'], run['tests']['results'][0]
    changes = {
        'state':lambda:run.update(state='attention'), 'corrections':lambda:run.update(corrections=1),
        'accepted':lambda:run.update(accepted={'commit':HEAD,'reserves':['reserve']}),
        'review_stale':lambda:run['review'].update(commit=BASE),
        'review_self':lambda:run['review'].update(agent='dev'),
        'review_level':lambda:run['review'].update(independent=False),
        'review_bounded':lambda:run['review'].update(bounded_independent=True),
        'criteria':lambda:run['review']['criteria'][0].update(status='unverified'),
        'criteria_empty':lambda:run['review'].update(criteria=[]),
        'criteria_wrong':lambda:run['review']['criteria'][0].update(criterion='Wrong criterion'),
        'criteria_unmatched':lambda:run['review'].update(criteria_unmatched=[{'criterion':'Unknown'}]),
        'criteria_duplicates':lambda:run['review'].update(criteria_duplicates=[{'criterion':'Known criterion'}]),
        'blocking':lambda:run['review'].update(issues=[{'severity':'blocking'}]),
        'test_stale':lambda:run['tests'].update(commit=BASE),
        'not_green':lambda:normal.update(status='failed',code=1),
        'normal_rights':lambda:normal.update(droits=True),
        'normal_skipped':lambda:normal.update(output='1 passed, 1 skipped in 0.03s'),
        'normal_contradictory':lambda:normal.update(output='2 passed, 1 failed in 0.03s'),
        'normal_partial':lambda:normal.update(partial=True),
        'normal_reused':lambda:normal.update(reused=True),
        'normal_fingerprint':lambda:normal['empreinte'].__setitem__(0,'other'),
        'normal_argv':lambda:normal['argv'].append('-v'),
        'normal_count':lambda:normal.update(output='1 passed in 0.03s'),
        'overlay_missing':lambda:run['tests'].pop('red_green_overlay'),
        'overlay_kind':lambda:proof.update(kind='baseline'),
        'overlay_base':lambda:proof.update(base='e'*40),
        'overlay_head':lambda:proof.update(head=BASE),
        'overlay_red_empty':lambda:proof['red'].update({RED:'passed'}),
        'overlay_green_fail':lambda:proof['green'].update({RED:'failed'}),
        'overlay_nodes_duplicate':lambda:proof['nodes'].append(RED),
        'overlay_nodes_missing':lambda:proof['red'].pop(RED),
        'overlay_outside':lambda:proof['overlay'][0].update(path='../test_calc.py'),
        'overlay_unmeasured':lambda:proof['nodes'].__setitem__(1,'outside.py::test_old'),
        'overlay_hash':lambda:proof['overlay'][0].update(sha256='not-a-hash'),
        'overlay_blob':lambda:proof['overlay'][0].update(blob='e'*40),
        'overlay_command':lambda:proof['argv'].append('--collect-only'),
        'overlay_fingerprint':lambda:proof['empreinte'].__setitem__(1,None),
        'second_dev':lambda:steps.append(dict(steps[0])),
        'correction_completed':lambda:steps[1].update(state='completed'),
        'split_author':lambda:steps[0]['detail'].update(auteurs=[['dev','qwen-coder',2],['other','model',2]]),
        'step_stale':lambda:steps[0]['detail'].update(commit=BASE),
        'step_unplanned':lambda:steps[0]['detail'].update(unplanned=[SOURCE]),
        'plan_extra':lambda:run['plan'][0]['files'].append('src/other.py'),
        'bad_model':lambda:steps[0].update(model='PRIVATE\nPARAMETER'),
        'step_skipped':lambda:steps[0].update(state='skipped'),
        'review_step_missing':lambda:steps.pop(2),
        'review_step_mismatch':lambda:steps[2].update(agent='other'),
        'review_step_standard':lambda:steps[2].update(level=2),
        'review_step_economy':lambda:steps[2].update(level=1),
        'review_step_suspended':lambda:steps[2].update(state='suspended'),
        'review_step_duplicate':lambda:steps.append(dict(steps[2])),
    }
    changes[case]()
    assert first_pass_repair_episode(run, steps, **facts) is None
