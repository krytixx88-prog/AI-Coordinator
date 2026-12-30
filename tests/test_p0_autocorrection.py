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
