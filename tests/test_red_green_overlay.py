"""Bounded before/after evidence without touching a project checkout."""
import hashlib
import os
from pathlib import Path
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest

from check_scope import (GitTreeEntry, plan_red_green_overlay, capture_candidate_tests,
                         apply_candidate_tests, overlay_bytes_intact, read_overlay_measure,
                         red_green_overlay_evidence, overlay_git_metadata_guard)

BASE, HEAD = 'a' * 40, 'b' * 40
TEST = 'tests/test_calc.py'
PRODUCT = 'src/calc.py'
STAMP = ['python', 1, 2, 3, 4, 'windows', 'enceinte']
ARGV = ['python', '-m', 'pytest', '-q', '--import-mode=importlib', '-p', 'no:cacheprovider', TEST]
BEFORE = b'def test_one():\n    assert True\n'
CANDIDATE = BEFORE + b'def test_two():\n    assert 1 == 2\n'
IDS = [TEST + '::test_one', TEST + '::test_two']


def oid(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data, usedforsecurity=False).hexdigest()


def fixture_plan(**changes):
    entries = {(BASE, PRODUCT): GitTreeEntry('100644', '1' * 40),
               (HEAD, PRODUCT): GitTreeEntry('100644', '2' * 40),
               (BASE, TEST): GitTreeEntry('100644', oid(BEFORE)),
               (HEAD, TEST): GitTreeEntry('100644', oid(CANDIDATE))}
    blobs = {oid(BEFORE): BEFORE, oid(CANDIDATE): CANDIDATE}
    defaults = dict(explicit=True, base=BASE, head=HEAD, after_commit=HEAD,
                    changes=[('M', PRODUCT, 4, 2), ('M', TEST, 2, 0)], fingerprint=STAMP,
                    after={'status': 'passed', 'code': 0, 'argv': ARGV,
                           'empreinte': STAMP, 'output': '2 passed in 0.02s'},
                    tree_entry=lambda sha, name: entries.get((sha, name)), read_blob=blobs.__getitem__)
    defaults.update(changes)
    return plan_red_green_overlay(**defaults)


def box(tmp_path, side, content):
    origin = tmp_path / 'reference'
    origin.mkdir(exist_ok=True)
    home = tmp_path / ('enceinte-' + side)
    copy = home / 'projet'
    (copy / 'tests').mkdir(parents=True)
    (copy / 'src').mkdir()
    (copy / PRODUCT).write_bytes(b'unchanged product witness')
    if content is not None:
        (copy / TEST).write_bytes(content)
    own = home / 'personnel'
    (own / 'temp').mkdir(parents=True)
    return SimpleNamespace(origin=origin, home=home, copy=copy, own=own, sid=object(), mxc=False)


def test_overlay_only_candidate_test_with_exact_crlf_bytes(tmp_path):
    plan = fixture_plan()
    green = box(tmp_path, 'green', CANDIDATE.replace(b'\n', b'\r\n'))
    red = box(tmp_path, 'red', BEFORE.replace(b'\n', b'\r\n'))
    material = capture_candidate_tests(plan, green, lambda _: (HEAD, True))
    apply_candidate_tests(plan, material, red, lambda _: (BASE, True))
    assert (red.copy / TEST).read_bytes() == (green.copy / TEST).read_bytes() == material[0].data
    assert (red.copy / PRODUCT).read_bytes() == b'unchanged product witness'
    assert not list(red.origin.iterdir())
    assert overlay_bytes_intact(plan, material, red)
    (red.copy / TEST).write_bytes(b'changed after the test')
    assert not overlay_bytes_intact(plan, material, red)


@pytest.mark.parametrize('bad', [
    {'explicit': False}, {'after_commit': BASE},
    {'fingerprint': STAMP[:-1] + ['mxc']},
    {'changes': [('M', PRODUCT, 4, 2), ('M', TEST, 2, 0), ('M', 'conftest.py', 1, 0)]},
    {'changes': [('M', PRODUCT, 4, 2), ('M', '../test_calc.py', 2, 0)]},
    {'changes': [('A', PRODUCT, 4, 0), ('M', TEST, 2, 0)]},
    {'changes': [('M', PRODUCT, 200, 2), ('M', TEST, 2, 0)]},
    {'read_blob': lambda _: b'wrong blob'},
    {'after': {'status':'passed','code':0,'argv':ARGV+['-k','one'],'empreinte':STAMP,'output':'2 passed in 0.02s'}},
    {'after': {'status':'passed','code':0,'argv':ARGV,'empreinte':STAMP,'output':'1 passed, 1 skipped in 0.02s'}},
    {'after': {'status':'passed','code':0,'argv':ARGV,'empreinte':STAMP,'output':'2 passed in 0.02s','partial':True}},
])
def test_plan_refuses_incomplete_or_different_scope(bad):
    with pytest.raises(ValueError):
        fixture_plan(**bad)


def test_plan_refuses_nonregular_git_object():
    def entries(sha, name):
        if name == PRODUCT:
            return GitTreeEntry('100644', '1'*40)
        return GitTreeEntry('120000' if sha == HEAD else '100644', oid(CANDIDATE))
    with pytest.raises(ValueError):
        fixture_plan(tree_entry=entries)


def test_overlay_rejects_bad_base_or_dirty_copy_without_writing(tmp_path):
    plan = fixture_plan()
    green = box(tmp_path, 'green', CANDIDATE)
    red = box(tmp_path, 'red', b'different checkout')
    material = capture_candidate_tests(plan, green, lambda _: (HEAD, True))
    for inspection in ((HEAD, True), (BASE, False), (BASE, True)):
        with pytest.raises(ValueError):
            apply_candidate_tests(plan, material, red, lambda _: inspection)
        assert (red.copy / TEST).read_bytes() == b'different checkout'


def test_overlay_refuses_non_enclosure_reference(tmp_path):
    plan = fixture_plan()
    green = box(tmp_path, 'green', CANDIDATE)
    green.origin = green.copy
    with pytest.raises(ValueError):
        capture_candidate_tests(plan, green, lambda _: (HEAD, True))


def test_overlay_new_regular_test_allowed(tmp_path):
    def entries(sha, name):
        if name == PRODUCT:
            return GitTreeEntry('100644', ('1' if sha == BASE else '2')*40)
        return GitTreeEntry('100644', oid(CANDIDATE)) if sha == HEAD else None
    plan = fixture_plan(changes=[('M', PRODUCT, 4, 2), ('A', TEST, 4, 0)],
                        tree_entry=entries, read_blob=lambda _: CANDIDATE)
    green = box(tmp_path, 'green', CANDIDATE)
    red = box(tmp_path, 'red', None)
    material = capture_candidate_tests(plan, green, lambda _: (HEAD, True))
    apply_candidate_tests(plan, material, red, lambda _: (BASE, True))
    assert (red.copy / TEST).read_bytes() == CANDIDATE


def measurement(tmp_path, side, plan, material, copy, *, tag=None, reason='assert 1 == 2', count_out='1 failed, 1 passed', changed=True, nodes=IDS, summary=None, duplicate=False):
    red = side == 'red'
    report = copy.own / 'temp' / 'replay.xml'
    xml = ET.Element('testsuite')
    for index, name in enumerate(('test_one', 'test_two')):
        node = ET.SubElement(xml, 'testcase', classname='tests.test_calc', name=name, time='0')
        if index and tag:
            ET.SubElement(node, tag, message=reason)
            if duplicate:
                duplicate_case = ET.SubElement(xml, 'testcase', classname='tests.test_calc', name=name, time='0')
                ET.SubElement(duplicate_case, tag, message=reason)
    ET.ElementTree(xml).write(report, encoding='utf-8')
    collection = {'status':'passed','code':0,'argv':[ *ARGV, '--collect-only'], 'empreinte':STAMP,
                  'output':'\n'.join(nodes) + '\n2 tests collected in 0.02s'}
    result = {'status':'failed' if red else 'passed', 'code':1 if red else 0,
              'argv':[ *ARGV, '--junitxml='+str(report)], 'empreinte':STAMP,
              'output': ((f'FAILED {IDS[1]} - {reason}' if summary is None else summary) + '\n' + count_out if red else '2 passed') + ' in 0.02s',
              'failed':[IDS[1]] if red else []}
    return read_overlay_measure(plan, copy, material, collection=collection, result=result, report=report,
                                side=side, unchanged=changed)


def test_exact_red_green_report_preserves_overlay_provenance(tmp_path):
    plan = fixture_plan()
    green = box(tmp_path, 'green', CANDIDATE)
    red = box(tmp_path, 'red', BEFORE)
    material = capture_candidate_tests(plan, green, lambda _: (HEAD, True))
    apply_candidate_tests(plan, material, red, lambda _: (BASE, True))
    g = measurement(tmp_path, 'green', plan, material, green)
    r = measurement(tmp_path, 'red', plan, material, red, tag='failure')
    proof = red_green_overlay_evidence(plan, material, green=g, red=r)
    assert proof['kind'] == 'base_with_candidate_tests' and proof['base'] == BASE and proof['head'] == HEAD
    assert proof['nodes'] == IDS and proof['green'] == dict.fromkeys(IDS, 'passed')
    assert proof['red'] == {IDS[0]:'passed', IDS[1]:'failed'}
    assert proof['overlay'][0]['sha256'] == material[0].sha256


@pytest.mark.parametrize(('tag','reason','count','changed','nodes'), [
    ('error', 'assert False', '1 error, 1 passed', True, IDS),
    ('failure', 'ModuleNotFoundError: absent', '1 failed, 1 passed', True, IDS),
    ('failure', 'assert False', '1 failed, 1 passed', False, IDS),
    ('failure', 'assert False', '1 failed, 1 passed', True, [IDS[0],TEST+'::TestCase::test_two']),
    ('failure', 'assert False', '2 failed', True, IDS),
])
def test_red_setup_import_or_incomplete_is_never_regression_proof(tmp_path, tag, reason, count, changed, nodes):
    plan = fixture_plan()
    green = box(tmp_path, 'green', CANDIDATE)
    red = box(tmp_path, 'red', BEFORE)
    material = capture_candidate_tests(plan, green, lambda _: (HEAD, True))
    apply_candidate_tests(plan, material, red, lambda _: (BASE, True))
    assert measurement(tmp_path, 'red', plan, material, red, tag=tag, reason=reason,
                       count_out=count, changed=changed, nodes=nodes) is None

def test_hard_link_to_reference_test_is_refused(tmp_path):
    plan = fixture_plan()
    green = box(tmp_path, 'green', CANDIDATE)
    red = box(tmp_path, 'red', None)
    reference = red.origin / 'original_test.py'
    reference.write_bytes(BEFORE)
    try:
        os.link(reference, red.copy / TEST)
    except OSError:
        pytest.skip('hard links unavailable in test volume')
    material = capture_candidate_tests(plan, green, lambda _: (HEAD, True))
    with pytest.raises(ValueError):
        apply_candidate_tests(plan, material, red, lambda _: (BASE, True))
    assert reference.read_bytes() == BEFORE


def test_report_outside_enclosure_is_not_read(tmp_path):
    plan = fixture_plan()
    green = box(tmp_path, 'green', CANDIDATE)
    material = capture_candidate_tests(plan, green, lambda _: (HEAD, True))
    report = green.origin / 'unrelated.xml'
    report.write_text('<testsuite/>', encoding='utf-8')
    collection = {'status':'passed','code':0,'argv':[*ARGV,'--collect-only'],'empreinte':STAMP,
                  'output':'\\n'.join(IDS)+'\\n2 tests collected in 0.02s'}
    result = {'status':'passed','code':0,'argv':[*ARGV,'--junitxml='+str(report)],'empreinte':STAMP,
              'output':'2 passed in 0.02s'}
    assert read_overlay_measure(plan, green, material, collection=collection, result=result,
                                report=report, side='green', unchanged=True) is None

def git_metadata(box):
    git = box.copy / '.git'
    (git / 'refs/heads').mkdir(parents=True)
    (git / 'objects/info').mkdir(parents=True)
    (git / 'hooks').mkdir()
    (git / 'HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
    (git / 'index').write_bytes(b'index fixture')
    (git / 'config').write_text('[core]\n repositoryformatversion = 0\n', encoding='utf-8')
    (git / 'refs/heads/main').write_text('a' * 40, encoding='utf-8')
    return git


def test_git_metadata_guard_detects_exact_content_and_files(tmp_path):
    enclosed = box(tmp_path, 'green', CANDIDATE)
    git = git_metadata(enclosed)
    first = overlay_git_metadata_guard(enclosed)
    assert first and overlay_git_metadata_guard(enclosed) == first
    (git / 'refs/heads/main').write_text('b' * 40, encoding='utf-8')
    assert overlay_git_metadata_guard(enclosed) != first
    (git / 'refs/heads/main').write_text('a' * 40, encoding='utf-8')
    assert overlay_git_metadata_guard(enclosed) == first
    (git / 'hooks/new').write_text('new content', encoding='utf-8')
    assert overlay_git_metadata_guard(enclosed) != first


@pytest.mark.parametrize('name', ['objects/info/alternates','objects/info/http-alternates','commondir','config.worktree'])
def test_git_metadata_guard_refuses_external_reference(tmp_path, name):
    enclosed = box(tmp_path, 'green', CANDIDATE)
    git = git_metadata(enclosed)
    (git / name).write_text('external', encoding='utf-8')
    assert overlay_git_metadata_guard(enclosed) is None


def test_git_metadata_guard_refuses_include_and_hardlink(tmp_path):
    enclosed = box(tmp_path, 'green', CANDIDATE)
    git = git_metadata(enclosed)
    (git / 'config').write_text('[includeIf "gitdir:foo"]\n path = outside\n', encoding='utf-8')
    assert overlay_git_metadata_guard(enclosed) is None
    (git / 'config').write_text('[core]\n repositoryformatversion = 0\n', encoding='utf-8')
    assert overlay_git_metadata_guard(enclosed)
    witness = enclosed.origin / 'outside'
    witness.write_text('external', encoding='utf-8')
    try:
        os.link(witness, git / 'hooks/external')
    except OSError:
        pytest.skip('hard links unavailable in test volume')
    assert overlay_git_metadata_guard(enclosed) is None
    assert witness.read_text() == 'external'

@pytest.mark.parametrize('suffix',['', ' - ...', ' - Ass...'])
def test_exact_summary_identity_with_truncated_reason_uses_junit(tmp_path, suffix):
    plan = fixture_plan()
    green = box(tmp_path, 'green', CANDIDATE)
    red = box(tmp_path, 'red', BEFORE)
    material = capture_candidate_tests(plan, green, lambda _: (HEAD, True))
    apply_candidate_tests(plan, material, red, lambda _: (BASE, True))
    assert measurement(tmp_path, 'red', plan, material, red, tag='failure',
                       reason='AssertionError: expected 2', summary='FAILED '+IDS[1]+suffix)


def test_wrong_summary_identity_or_reason_and_duplicate_junit_are_refused(tmp_path):
    plan = fixture_plan()
    green = box(tmp_path, 'green', CANDIDATE)
    red = box(tmp_path, 'red', BEFORE)
    material = capture_candidate_tests(plan, green, lambda _: (HEAD, True))
    apply_candidate_tests(plan, material, red, lambda _: (BASE, True))
    for summary in ('FAILED '+IDS[1][:-1]+'...', 'FAILED '+IDS[1]+' - ModuleNotFoundError: absent'):
        assert measurement(tmp_path, 'red', plan, material, red, tag='failure',
                           reason='AssertionError: expected 2', summary=summary) is None
    assert measurement(tmp_path, 'red', plan, material, red, tag='failure',
                       reason='AssertionError: expected 2', duplicate=True) is None
