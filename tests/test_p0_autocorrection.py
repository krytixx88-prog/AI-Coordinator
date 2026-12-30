import json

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
    write = type(a).write_bytes

    def fail(path, data):
        if path == b:
            raise OSError("locked")
        return write(path, data)

    monkeypatch.setattr(type(a), "write_bytes", fail)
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
