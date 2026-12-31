import json
import os
from pathlib import Path

import pytest

from audit_runner import run_contract_heal
from orchestrator_local import _apply_local_search_replace


def patch(old, new):
    return f"<<<<<<< SEARCH\nx = {old}\n=======\nx = {new}\n>>>>>>> REPLACE"


def heal(path, replies, verify):
    stream = iter(replies)
    return run_contract_heal(path.parent, path.name, lambda *_: next(stream),
                             contract_prompt="Fix", verify_fn=verify, max_attempts=2)


@pytest.mark.parametrize("reason", ["cycle", "provider", "verify", "invalid", "budget"])
def test_failed_attempt_restores_bytes(tmp_path, reason):
    path = tmp_path / "demo.py"
    original = b"x = 0\r\n# end"
    path.write_bytes(original)

    def verify(p):
        if reason == "verify":
            raise RuntimeError("interrupted")
        return ("false" if reason == "invalid" else False), "failed"

    replies = [patch(0, 1)]
    if reason in ("provider", "verify"):
        with pytest.raises(StopIteration if reason == "provider" else RuntimeError):
            heal(path, replies, verify)
    else:
        result = heal(path, replies + [patch(1, 0 if reason == "cycle" else 2)], verify)
        assert not result["verified"]
        if reason == "cycle":
            assert result["status"] == "oscillation_stopped"
    assert path.read_bytes() == original


def test_changed_during_verification(tmp_path):
    path = tmp_path / "demo.py"
    path.write_bytes(b"x = 0")

    def verify(p):
        p.write_bytes(b"x = 9")
        return True, "ok"

    assert not heal(path, [patch(0, 1)], verify)["verified"]
    assert path.read_bytes() == b"x = 9"


@pytest.mark.parametrize("extra", [{}, {"replace": None}, {"replace": 0}])
def test_incomplete_json_never_deletes(tmp_path, extra):
    path = tmp_path / "demo.py"
    path.write_bytes(b"x = 0")
    edit = {"file": path.name, "search": "x = 0", **extra}
    assert _apply_local_search_replace(tmp_path, json.dumps({"edits": [edit]})) == []
    assert path.read_bytes() == b"x = 0"


def test_explicit_delete(tmp_path):
    path = tmp_path / "demo.py"
    path.write_bytes(b"x = 0")
    edit = {"file": path.name, "search": "x = 0", "replace": ""}
    assert _apply_local_search_replace(tmp_path, json.dumps({"edits": [edit]})) == [path.name]
    assert path.read_bytes() == b""


def test_mixed_batch_rejected_before_writing(tmp_path):
    path = tmp_path / "demo.py"
    path.write_bytes(b"x = 0")
    edit = {"path": path.name, "old": "x = 0"}
    batch = {"corrections": [{**edit, "new": "x = 1"}, edit]}
    assert not _apply_local_search_replace(tmp_path, json.dumps(batch))
    assert path.read_bytes() == b"x = 0"


def test_retry_keeps_bom_and_crlf(tmp_path):
    path = tmp_path / "demo.py"
    path.write_bytes(b"\xef\xbb\xbfx = 0\r\n")
    expected = b"\xef\xbb\xbfx = 2\r\n"
    result = heal(path, [patch(0, 1), patch(1, 2)], lambda p: (p.read_bytes() == expected, "proof"))
    assert result["verified"]
    assert path.read_bytes() == expected


@pytest.mark.parametrize("file,search,new", [
    ("b.py", "x", "bad ("), ("b.py", "missing", "z"), ("../b.py", "x", "z"),
    ("/b.py", "x", "z"), ("b.py", "1", "2"), (".git/config", "x", "z"),
])
def test_bad_second_edit_leaves_both_files_intact(tmp_path, file, search, new):
    a, b = tmp_path / "a.py", tmp_path / "b.py"
    a.write_bytes(b"x = 1")
    b.write_bytes(b"x = 1 + 1")
    edits = [{"file": "a.py", "old": "x", "new": "y"}, {"file": file, "old": search, "new": new}]
    assert not _apply_local_search_replace(tmp_path, json.dumps({"edits": edits}))
    assert a.read_bytes() == b"x = 1" and b.read_bytes() == b"x = 1 + 1"


def test_chained_edits_preserve_encoding(tmp_path):
    a = tmp_path / "a.py"
    a.write_bytes(b"\xef\xbb\xbfx = 1\r\n")
    edits = [{"file": "a.py", "old": x, "new": y} for x, y in [("x", "y"), ("y", "z")]]
    assert _apply_local_search_replace(tmp_path, json.dumps({"edits": edits})) == ["a.py"]
    assert a.read_bytes() == b"\xef\xbb\xbfz = 1\r\n"


def test_second_write_failure_restores_first(tmp_path, monkeypatch):
    a, b = tmp_path / "a.py", tmp_path / "b.py"
    a.write_bytes(b"x")
    b.write_bytes(b"x")
    replace = os.replace

    def fail(source, target):
        if target == b:
            raise OSError("locked")
        return replace(source, target)

    monkeypatch.setattr(os, "replace", fail)
    edits = [{"file": f.name, "old": "x", "new": "y"} for f in (a, b)]
    with pytest.raises(OSError):
        _apply_local_search_replace(tmp_path, json.dumps({"edits": edits}))
    assert a.read_bytes() == b.read_bytes() == b"x"


@pytest.mark.parametrize("source,reply", [
    ("x = 0\nx = 0", patch(0, 1)),
    ("x = 0", patch(0, 1) + "\n<<<<<<< SEARCH\nx = 1\n=======\nx = 2"),
    ("x = 0", patch(0, 1) + "\n<<<<<<< SEARCH\nx = 1"),
])
def test_ambiguous_or_incomplete_patch_never_reaches_verification(tmp_path, source, reply):
    path = tmp_path / "demo.py"
    path.write_bytes(source.encode())
    result = heal(path, [reply, reply], lambda p: pytest.fail("invalid patch"))
    assert not result["verified"] and path.read_bytes() == source.encode()

@pytest.mark.parametrize("kind", ["lot", "heal"])
def test_partial_stage_write_never_truncates_target(tmp_path, monkeypatch, kind):
    a, b = tmp_path / "a.py", tmp_path / "b.py"
    a.write_bytes(b"x = 1")
    b.write_bytes(b"x = 0")
    original = Path.write_bytes

    def partial(path, data):
        if data == b"y = 0":
            original(path, data[:2])
            raise OSError("partial write")
        return original(path, data)

    monkeypatch.setattr(Path, "write_bytes", partial)
    with pytest.raises(OSError):
        if kind == "lot":
            _apply_local_search_replace(tmp_path, json.dumps({"edits": [
                {"file": f.name, "old": "x", "new": "y"} for f in (a, b)]}))
        else:
            run_contract_heal(tmp_path, b.name, lambda *_: "<<<<<<< SEARCH\nx\n=======\ny\n>>>>>>> REPLACE",
                              contract_prompt="Fix", verify_fn=lambda p: pytest.fail("no proof after write error"))
    assert a.read_bytes() == b"x = 1" and b.read_bytes() == b"x = 0"
    assert not list(tmp_path.glob(".aic-edit-*"))

@pytest.mark.parametrize("kind", ["lot", "heal"])
def test_interruption_after_atomic_rename_restores_original(tmp_path, monkeypatch, kind):
    target = tmp_path / "demo.py"
    target.write_bytes(b"x = 0")
    original = os.replace

    def interrupt(source, destination):
        original(source, destination)
        if destination == target and target.read_bytes() == b"y = 0":
            raise KeyboardInterrupt

    monkeypatch.setattr(os, "replace", interrupt)
    with pytest.raises(KeyboardInterrupt):
        if kind == "lot":
            _apply_local_search_replace(tmp_path, json.dumps({"edits": [
                {"file": target.name, "old": "x", "new": "y"}]}))
        else:
            run_contract_heal(tmp_path, target.name,
                lambda *_: "<<<<<<< SEARCH\nx\n=======\ny\n>>>>>>> REPLACE",
                contract_prompt="Fix", verify_fn=lambda p: pytest.fail("no proof after interruption"))
    assert target.read_bytes() == b"x = 0"


@pytest.mark.parametrize('name', ['.env', '.ENV.production', '.gitmodules', '.gitattributes', '.github/workflows/test.yml'])
def test_local_patch_batch_rejects_protected_paths_before_any_write(tmp_path, name):
    good, protected = tmp_path / 'demo.py', tmp_path / name
    protected.parent.mkdir(parents=True, exist_ok=True)
    good.write_bytes(b'x = 0')
    protected.write_bytes(b'x = 0')
    edits = [{'file': rel, 'search': 'x = 0', 'replace': 'x = 1'} for rel in (good.name, name)]
    assert not _apply_local_search_replace(tmp_path, json.dumps({'edits': edits}))
    assert good.read_bytes() == protected.read_bytes() == b'x = 0'


@pytest.mark.parametrize('name', ['.env', '.git/config', '.github/workflows/test.yml', 'MXC.PY', '.gitattributes'])
def test_contract_heal_rejects_protected_paths_without_asking_provider(tmp_path, name):
    protected = tmp_path / name
    protected.parent.mkdir(parents=True, exist_ok=True)
    protected.write_bytes(b'x = 0')
    with pytest.raises(PermissionError):
        run_contract_heal(tmp_path, name, lambda *_: pytest.fail('must not disclose protected content'),
                          contract_prompt='Fix', verify_fn=lambda *_: pytest.fail('must not verify protected file'))
    assert protected.read_bytes() == b'x = 0'


@pytest.mark.parametrize('kind', ['lot', 'heal'])
def test_local_corrections_never_follow_a_link_to_another_file(tmp_path, monkeypatch, kind):
    import orchestrator
    a = tmp_path / 'alias.py'
    a.write_bytes(b'x = 0')
    original = orchestrator.through_link
    monkeypatch.setattr(orchestrator, 'through_link', lambda root, name: name == a.name or original(root, name))
    if kind == 'lot':
        assert not _apply_local_search_replace(tmp_path, json.dumps({'edits': [
            {'file': a.name, 'search': 'x = 0', 'replace': 'x = 1'}]}))
    else:
        with pytest.raises((ValueError, PermissionError)):
            run_contract_heal(tmp_path, a.name, lambda *_: pytest.fail('do not read alias'),
                              contract_prompt='Fix', verify_fn=lambda *_: pytest.fail('do not write alias'))
    assert a.read_bytes() == b'x = 0'


@pytest.mark.parametrize('relative', ['absolute', 'traversal'])
def test_contract_heal_only_accepts_a_clean_relative_path(tmp_path, relative):
    a = tmp_path / 'a.py'
    a.write_bytes(b'x = 0')
    (tmp_path / 'sub').mkdir()
    name = str(a) if relative == 'absolute' else 'sub/../a.py'
    with pytest.raises(ValueError):
        run_contract_heal(tmp_path, name, lambda *_: pytest.fail('never disclose an invalid target'),
                          contract_prompt='Fix', verify_fn=lambda *_: pytest.fail('never write an invalid target'))
    assert a.read_bytes() == b'x = 0'


def test_contract_heal_rechecks_path_after_model_reply(tmp_path, monkeypatch):
    import orchestrator
    a = tmp_path / 'demo.py'
    a.write_bytes(b'x = 0')
    changed = False
    original = orchestrator.through_link
    monkeypatch.setattr(orchestrator, 'through_link', lambda root, name: changed or original(root, name))
    def provider(*_):
        nonlocal changed
        changed = True
        return patch(0, 1)
    result = run_contract_heal(tmp_path, a.name, provider, contract_prompt='Fix',
                               verify_fn=lambda *_: pytest.fail('link appeared during provider call'))
    assert result['status'] == 'target_changed' and not result['verified'] and a.read_bytes() == b'x = 0'


def test_local_patch_rechecks_each_path_before_write_and_restores_earlier_writes(tmp_path, monkeypatch):
    import orchestrator
    import orchestrator_local
    from atomic_edit import TargetChanged
    a, b = tmp_path / 'a.py', tmp_path / 'b.py'
    a.write_bytes(b'x = 0')
    b.write_bytes(b'x = 0')
    changed = False
    original = orchestrator.through_link
    monkeypatch.setattr(orchestrator, 'through_link', lambda root, name: (changed and name == b.name) or original(root, name))
    replace = orchestrator_local.replace_bytes
    def change_after_first(target, before, after):
        nonlocal changed
        replace(target, before, after)
        if target == a:
            changed = True
    monkeypatch.setattr(orchestrator_local, 'replace_bytes', change_after_first)
    edits = [{'file': f.name, 'search': 'x = 0', 'replace': 'x = 1'} for f in (a, b)]
    with pytest.raises(TargetChanged):
        _apply_local_search_replace(tmp_path, json.dumps({'edits': edits}))
    assert a.read_bytes() == b.read_bytes() == b'x = 0'


@pytest.mark.parametrize('reply', [
    '{"edits":[{"file":"a.py","search":"x","replace":"y"}],"no_changes":true}',
    '{"corrections":[{"file":"a.py","old":"x","new":"y"}],"no_changes":true}',
    '{"edits":[{"file":"a.py","search":"x","replace":"y"}],"no_changes":"false"}',
    '{"edits":[{"file":"a.py","path":"b.py","search":"x","replace":"y"}]}',
    '{"edits":[{"file":"a.py","search":"x","old":"z","replace":"y"}]}',
    '{"edits":[{"file":"a.py","search":"x","replace":"y","new":"z"}]}',
    '{"edits":[{"file":"a.py","file":"b.py","search":"x","replace":"y"}]}',
    '{"edits":[{"file":"a.py","search":"x","replace":"z","replace":"y"}]}',
    '{"edits":[],"corrections":[{"file":"a.py","old":"x","new":"y"}]}',
])
def test_local_patch_rejects_contradictory_json_as_one_batch(tmp_path, reply):
    a, b = tmp_path / 'a.py', tmp_path / 'b.py'
    a.write_bytes(b'x = 0')
    b.write_bytes(b'x = 0')
    assert not _apply_local_search_replace(tmp_path, reply)
    assert a.read_bytes() == b.read_bytes() == b'x = 0'


def test_local_no_changes_never_accepts_an_alias_hiding_edits():
    from orchestrator_local import _is_local_no_changes
    assert not _is_local_no_changes('{"no_changes":true,"corrections":[{"file":"a.py","old":"x","new":"y"}]}')
    assert _is_local_no_changes('{"no_changes":true,"edits":[]}')


def test_local_patch_legacy_aliases_still_work(tmp_path):
    a = tmp_path / 'a.py'
    a.write_bytes(b'x = 0')
    assert _apply_local_search_replace(tmp_path, '{"corrections":[{"fichier":"a.py","old":"x","new":"y"}]}') == ['a.py']
    assert a.read_bytes() == b'y = 0'


@pytest.mark.parametrize('kind', ['aliases', 'duplicate', 'no_changes'])
def test_contract_heal_refuses_ambiguous_json_without_verification(tmp_path, kind):
    a = tmp_path / 'a.py'
    a.write_bytes(b'x = 0')
    if kind == 'aliases':
        reply = json.dumps({'patch': patch(0, 1), 'content': patch(0, 2)})
    elif kind == 'duplicate':
        reply = '{"patch":' + json.dumps(patch(0, 1)) + ',"patch":' + json.dumps(patch(0, 2)) + '}'
    else:
        reply = json.dumps({'patch': patch(0, 1), 'no_changes': True})
    result = heal(a, [reply, reply], lambda *_: pytest.fail('ambiguous proposal must never be applied'))
    assert not result['verified'] and a.read_bytes() == b'x = 0'


def test_contract_heal_accepts_legacy_content_field(tmp_path):
    a = tmp_path / 'a.py'
    a.write_bytes(b'x = 0')
    result = heal(a, [json.dumps({'content': patch(0, 1)})], lambda p: (p.read_bytes() == b'x = 1', 'proof'))
    assert result['verified'] and a.read_bytes() == b'x = 1'


def test_local_patch_does_not_extract_one_object_from_a_json_array(tmp_path):
    a = tmp_path / 'a.py'
    a.write_bytes(b'x = 0')
    reply = '[{"edits":[{"file":"a.py","search":"x","replace":"y"}]}]'
    assert not _apply_local_search_replace(tmp_path, reply)
    assert a.read_bytes() == b'x = 0'


@pytest.mark.parametrize('kind', ['lot', 'heal'])
def test_invalid_json_wrapper_cannot_be_treated_as_a_raw_patch(tmp_path, kind):
    a = tmp_path / 'a.py'
    a.write_bytes(b'x = 0')
    reply = '{ "incomplete": "\nFichier: a.py\n' + patch(0, 1)
    if kind == 'lot':
        assert not _apply_local_search_replace(tmp_path, reply)
    else:
        result = heal(a, [reply, reply], lambda *_: pytest.fail('malformed structured reply'))
        assert not result['verified']
    assert a.read_bytes() == b'x = 0'


def test_valid_fenced_json_still_works_for_both_formats(tmp_path):
    a = tmp_path / 'a.py'
    a.write_bytes(b'x = 0')
    reply = '```json\n' + json.dumps({'edits': [{'file': a.name, 'search': 'x', 'replace': 'y'}]}) + '\n```'
    assert _apply_local_search_replace(tmp_path, reply) == ['a.py']
    a.write_bytes(b'x = 0')
    reply = '```json\n' + json.dumps({'patch': patch(0, 1)}) + '\n```'
    result = heal(a, [reply], lambda p: (p.read_bytes() == b'x = 1', 'proof'))
    assert result['verified']


def test_repeated_invalid_patch_stops_before_spending_the_entire_budget(tmp_path):
    a = tmp_path / 'a.py'
    a.write_bytes(b'x = 0')
    calls, outcomes = [], []
    from types import SimpleNamespace
    router = SimpleNamespace(record_outcome=lambda model, role, success: outcomes.append((model, role, success)))
    def provider(*args):
        calls.append(args)
        return patch(9, 1)
    provider.model = 'local-test'
    result = run_contract_heal(tmp_path, a.name, provider, contract_prompt='Fix', max_attempts=7,
                               verify_fn=lambda *_: pytest.fail('invalid patch should never run'), bandit_router=router)
    assert not result['verified'] and result['status'] == 'oscillation_stopped' and len(calls) == 2
    assert outcomes == [('local-test', 'correction', False)] and a.read_bytes() == b'x = 0'


def test_valid_patch_cycle_reports_one_failed_model_outcome(tmp_path):
    from types import SimpleNamespace
    a = tmp_path / 'a.py'
    a.write_bytes(b'x = 0')
    replies, outcomes = iter([patch(0, 1), patch(1, 0)]), []
    def provider(*_):
        return next(replies)
    provider.model = 'local-test'
    router = SimpleNamespace(record_outcome=lambda model, role, success: outcomes.append((model, role, success)))
    result = run_contract_heal(tmp_path, a.name, provider, contract_prompt='Fix',
                               verify_fn=lambda *_: (False, 'failed'), bandit_router=router)
    assert result['status'] == 'oscillation_stopped' and not result['verified']
    assert outcomes == [('local-test', 'correction', False)] and a.read_bytes() == b'x = 0'


def test_a_different_patch_after_one_invalid_reply_can_still_succeed(tmp_path):
    from types import SimpleNamespace
    a = tmp_path / 'a.py'
    a.write_bytes(b'x = 0')
    replies, outcomes = iter([patch(9, 1), patch(0, 1)]), []
    def provider(*_):
        return next(replies)
    provider.model = 'local-test'
    router = SimpleNamespace(record_outcome=lambda model, role, success: outcomes.append((model, role, success)))
    result = run_contract_heal(tmp_path, a.name, provider, contract_prompt='Fix',
                               verify_fn=lambda p: (p.read_bytes() == b'x = 1', 'proof'), bandit_router=router)
    assert result['verified'] and result['attempts'] == 2 and outcomes == [('local-test', 'correction', True)]



def test_local_create_and_edit_in_one_validated_batch(tmp_path):
    existing = tmp_path / "existing.py"
    existing.write_text("x = 0", encoding="utf-8")
    result = _apply_local_search_replace(tmp_path, json.dumps({
        "edits": [{"file": "existing.py", "search": "x = 0", "replace": "x = 1"}],
        "creates": [{"file": "new_folder/module.py", "content": "def double(x):\n    return x * 2\n"}],
        "no_changes": False}))
    assert result == ["existing.py", "new_folder/module.py"]
    assert existing.read_text(encoding="utf-8") == "x = 1"
    assert (tmp_path / "new_folder/module.py").read_text(encoding="utf-8").endswith("return x * 2\n")


@pytest.mark.parametrize("name,content", [("existing.py", "x = 1"), ("../escape.py", "x = 1"),
    (".git/config", "x=1"), (".env", "SECRET=x"), (".github/workflows/ci.yml", "x"),
    ("NUL.py", "x=1"), ("new.py", "def invalid("), ("existing.py/nested.py", "x=1")])
def test_invalid_creation_does_not_apply_other_edits(tmp_path, name, content):
    existing = tmp_path / "existing.py"
    existing.write_text("x = 0", encoding="utf-8")
    result = _apply_local_search_replace(tmp_path, json.dumps({
        "edits": [{"file": "existing.py", "search": "x = 0", "replace": "x = 1"}],
        "creates": [{"file": name, "content": content}], "no_changes": False}))
    assert not result and existing.read_text(encoding="utf-8") == "x = 0"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["existing.py"]


def test_create_with_no_changes_or_duplicate_targets_is_refused(tmp_path):
    item = {"file": "new.py", "content": "x=1"}
    for batch in ({"creates": [item], "no_changes": True}, {"creates": [item,item], "no_changes": False},
                  {"creates": [item, {"file": "new.py/nested.py", "content": "x=2"}]}):
        assert not _apply_local_search_replace(tmp_path, json.dumps(batch))
        assert not list(tmp_path.iterdir())


def test_create_outside_local_relay_scope_is_refused_before_any_write(tmp_path):
    from agents import AgentError
    existing = tmp_path / "existing.py"
    existing.write_text("x=0", encoding="utf-8")
    batch = {"edits": [{"file": "existing.py", "search": "x=0", "replace": "x=1"}],
             "creates": [{"file": "outside.py", "content": "x=2"}]}
    with pytest.raises(AgentError, match="hors périmètre"):
        _apply_local_search_replace(tmp_path, json.dumps(batch), allowed_paths=("existing.py",))
    assert existing.read_text(encoding="utf-8") == "x=0"
    assert not (tmp_path / "outside.py").exists()


def test_local_creation_interruption_rolls_back_edits_and_empty_directories(tmp_path, monkeypatch):
    existing = tmp_path / "existing.py"
    existing.write_text("x=0", encoding="utf-8")
    link = os.link
    def interrupted(source, dest):
        link(source, dest)
        raise OSError("after publication")
    monkeypatch.setattr(os, "link", interrupted)
    batch = {"edits": [{"file": "existing.py", "search": "x=0", "replace": "x=1"}],
             "creates": [{"file": "new/nested.py", "content": "x=2"}]}
    with pytest.raises(OSError):
        _apply_local_search_replace(tmp_path, json.dumps(batch))
    assert existing.read_text(encoding="utf-8") == "x=0"
    assert not (tmp_path / "new").exists()


def test_create_does_not_overwrite_foreign_file_after_race(tmp_path, monkeypatch):
    import orchestrator_local
    from atomic_edit import TargetChanged
    existing = tmp_path / "existing.py"
    existing.write_text("x=0", encoding="utf-8")
    def race(target, data):
        target.write_text("x=9", encoding="utf-8")
        raise TargetChanged("another writer")
    monkeypatch.setattr(orchestrator_local, "create_bytes", race)
    batch = {"edits": [{"file": "existing.py", "search": "x=0", "replace": "x=1"}],
             "creates": [{"file": "new.py", "content": "x=2"}]}
    with pytest.raises(TargetChanged):
        _apply_local_search_replace(tmp_path, json.dumps(batch))
    assert existing.read_text(encoding="utf-8") == "x=0"
    assert (tmp_path / "new.py").read_text(encoding="utf-8") == "x=9"



def test_python_format_spacing_equivalence_is_unique_and_keeps_tokens(tmp_path):
    path = tmp_path / "calc.py"
    path.write_text("def add(a,b):\n    return a-b\n", encoding="utf-8")
    edit = {"file": "calc.py", "search": "def add(a, b):\n    return a - b", "replace": "def add(a, b):\n    return a + b"}
    assert _apply_local_search_replace(tmp_path, json.dumps({"edits": [edit]})) == ["calc.py"]
    assert path.read_text(encoding="utf-8") == "def add(a, b):\n    return a + b\n"
    path.write_text("def add(a,b):\n    return a*b\n", encoding="utf-8")
    assert not _apply_local_search_replace(tmp_path, json.dumps({"edits": [edit]}))
    assert "a*b" in path.read_text(encoding="utf-8")
    path.write_text("x = a-b\ny = a-b\nx = a-b\n", encoding="utf-8")
    ambiguous = {"file": "calc.py", "search": "x = a - b", "replace": "x = a + b"}
    assert not _apply_local_search_replace(tmp_path, json.dumps({"edits": [ambiguous]}))


def test_python_format_match_does_not_change_literal_or_comment(tmp_path):
    path = tmp_path / "calc.py"
    path.write_text('x = "a+b" # actual\n', encoding="utf-8")
    for wrong in ('x = "a + b" # actual', 'x = "a+b" # other'):
        edit = {"file": "calc.py", "search": wrong, "replace": 'x = "new"'}
        assert not _apply_local_search_replace(tmp_path, json.dumps({"edits": [edit]}))
    assert path.read_text(encoding="utf-8") == 'x = "a+b" # actual\n'


def test_python_flattened_single_return_repairs_only_original_return(tmp_path):
    path = tmp_path / "triple.py"
    original = b"def triple(x):\r\n    return x * 2\r\n\r\n# untouched\r\n"
    path.write_bytes(original)
    reply = {"edits": [{"file": "triple.py", "search": "def triple(x): return x * 2",
                         "replace": "def triple(x): return 3 * x"}], "no_changes": False, "creates": []}
    assert _apply_local_search_replace(tmp_path, json.dumps(reply)) == ["triple.py"]
    assert path.read_bytes() == original.replace(b"return x * 2", b"return 3 * x")


@pytest.mark.parametrize("original,search,replacement", [
    ("def triple(x):\n    return x * 2\n\ndef triple(x):\n    return x * 2\n",
     "def triple(x): return x * 2", "def triple(x): return 3 * x"),
    ("def triple(x):\n    return x * 2 # preserve\n",
     "def triple(x): return x * 2", "def triple(x): return 3 * x"),
    ("def triple(x):\n    x += 1\n    return x * 2\n",
     "def triple(x): return x * 2", "def triple(x): return 3 * x"),
    ("class A:\n    def triple(x):\n        return x * 2\n",
     "def triple(x): return x * 2", "def triple(x): return 3 * x"),
    ("@decorator\ndef triple(x):\n    return x * 2\n",
     "def triple(x): return x * 2", "def triple(x): return 3 * x"),
    ("def triple(x):\n    return x * 2\n",
     "def triple(x): return x * 2", "def triple(y): return 3 * y"),
    ("def triple(x):\n    return x * 2\n",
     "def triple(x): return x * 9", "def triple(x): return 3 * x"),
    ("def triple(x):\n    return x * 2\n",
     "def triple(x): return x * 2", "def triple(x): return 3 * x; print(x)"),
    ("def triple(x):\n    return x * 2\n",
     "def triple(x): return x * 2", "def triple(x): return 3 *"),
    ("def triple(x):\n    return 'a b'\n",
     "def triple(x): return 'ab'", "def triple(x): return 'c'"),
    ("class A:\n    def triple(x):\n        return x * 2\n\ndef triple(x):\n    return x * 2\n",
     "def triple(x): return x * 2", "def triple(x): return 3 * x"),
])
def test_flattened_python_fallback_refuses_ambiguous_or_different_code(tmp_path, original, search, replacement):
    path = tmp_path / "triple.py"
    path.write_text(original, encoding="utf-8")
    before = path.read_bytes()
    reply = {"edits": [{"file": "triple.py", "search": search, "replace": replacement}], "no_changes": False}
    assert not _apply_local_search_replace(tmp_path, json.dumps(reply))
    assert path.read_bytes() == before

def test_flattened_python_uses_physical_lines_not_unicode_in_literals(tmp_path):
    path = tmp_path / "triple.py"
    source = 'label = "x' + chr(0x2028) + 'y"\ndef triple(x):\n    return x * 2\n'
    path.write_text(source, encoding="utf-8")
    reply = {"edits": [{"file": "triple.py", "search": "def triple(x): return x * 2",
                         "replace": "def triple(x): return 3 * x"}]}
    assert _apply_local_search_replace(tmp_path, json.dumps(reply)) == ["triple.py"]
    assert path.read_text(encoding="utf-8") == source.replace("return x * 2", "return 3 * x")
