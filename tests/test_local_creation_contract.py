"""A local model must not be invited to edit a file known absent."""
import json
import pytest
from agents import AgentError
from orchestrator_local import (_single_new_local_file, _local_creation_schema,
    _validate_local_creation, _local_write_prompt, _apply_local_search_replace)


def test_creation_only_schema_and_application(tmp_path):
    (tmp_path / "pkg").mkdir()
    path = "pkg/new.py"
    assert _single_new_local_file(tmp_path, (path,)) == path
    schema = _local_creation_schema(path)
    assert schema["required"] == ["creates"]
    assert schema["properties"]["creates"]["items"]["properties"]["file"]["enum"] == [path]
    assert set(schema["properties"]) == {"creates"}
    contract = _local_write_prompt("User requirement unchanged", create_path=path)
    assert contract.endswith("User requirement unchanged") and path in contract
    reply = json.dumps({"creates": [{"file": path, "content": "x = 42\n"}]})
    _validate_local_creation(reply, path)
    assert _apply_local_search_replace(tmp_path, reply, allowed_paths=(path,)) == [path]
    assert (tmp_path / path).read_text() == "x = 42\n"
    assert _single_new_local_file(tmp_path, (path,)) is None


@pytest.mark.parametrize("scope", [(), ("a.py","b.py"), ("../bad.py",), ("NUL.py",),
    ("unknown/new.py",), (".git/config.py",), ("other.txt",), ("C:/bad.py",)])
def test_no_profile_change_for_unbounded_scope(tmp_path, scope):
    assert _single_new_local_file(tmp_path, scope) is None


@pytest.mark.parametrize("reply", [
    {"edits":[{"file":"new.py","search":"","replace":"x=1"}]},
    {"creates":[{"file":"other.py","content":"x=1"}]},
    {"creates":[{"file":"new.py","content":""}]},
    {"creates":[{"file":"new.py","content":"x=1"}],"edits":[]},
    {"creates":[{"file":"new.py","content":"x=1"},{"file":"other.py","content":"x=2"}]},
    {"creates":[]}, {"no_changes":True}, {"creates":[{"file":"new.py","content":42}]},
])
def test_wrong_shape_refused_not_coerced(tmp_path, reply):
    with pytest.raises(AgentError, match="Contrat de creation"):
        _validate_local_creation(json.dumps(reply), "new.py")
    assert not list(tmp_path.iterdir())


def test_duplicate_json_key_refused():
    with pytest.raises(AgentError):
        _validate_local_creation('{"creates":[],"creates":[{"file":"new.py","content":"x=1"}]}', "new.py")


def test_existing_generic_contract_unchanged():
    assert '"edits":' in _local_write_prompt("task") and '"creates":' in _local_write_prompt("task")

def test_creation_context_keeps_late_api_and_reserves_real_budget(tmp_path):
    from types import SimpleNamespace
    from agents import WRITE
    from orchestrator_local import _creation_python_context, _prepare_local_prompt_for_model
    (tmp_path / "engine.py").write_text("# filler\n"*500 +
        "from dataclasses import dataclass\n@dataclass\nclass World:\n    boxes: list\n"
        "    def unrelated(self):\n        return 'irrelevant'\n"
        "def check(world, a, b):\n    return True\n", encoding="utf-8")
    (tmp_path / "test_world.py").write_text("from package.engine import World, check\n", encoding="utf-8")
    (tmp_path / "private.py").write_text("class World: pass # NOT_REQUESTED\n", encoding="utf-8")
    prompt = "Use World and check from engine.py and test_world.py."
    ctx = _creation_python_context(tmp_path, prompt)
    assert "@dataclass\nclass World:\n    boxes: list" in ctx
    assert "def check(world, a, b):" in ctx
    assert "from package.engine import World, check" in ctx
    assert "NOT_REQUESTED" not in ctx and "irrelevant" not in ctx
    agent = SimpleNamespace(write_prompt_limit=lambda p,s: len(prompt)+len(ctx))
    assert _prepare_local_prompt_for_model(agent, WRITE, tmp_path, prompt, {}, source_context=ctx) == prompt+ctx
    agent.write_prompt_limit=lambda p,s: len(ctx)-1
    with pytest.raises(AgentError, match="Budget"):
        _prepare_local_prompt_for_model(agent, WRITE, tmp_path, prompt, {}, source_context=ctx)

def test_creation_context_excludes_cache_and_backup(tmp_path):
    from orchestrator_local import _creation_python_context
    (tmp_path / "secrets").mkdir()
    (tmp_path / "secrets" / "hidden.py").write_text("class World: pass # PRIVATE", encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "cache.py").write_text("class World: pass # CACHE", encoding="utf-8")
    (tmp_path / "backup.py").write_text("class World: pass # BACKUP", encoding="utf-8")
    assert _creation_python_context(tmp_path, "World secrets/hidden.py .venv/cache.py backup.py.bak") == ""

def test_creation_context_includes_referenced_alias_and_exact_call_shapes(tmp_path):
    from orchestrator_local import _creation_python_context
    (tmp_path / "engine.py").write_text(
        "Box = tuple[tuple[float, float, float], tuple[float, float, float]]\n"
        "Unrelated = list[str]\nclass World:\n    boxes: list[Box]\n", encoding="utf-8")
    (tmp_path / "test_open.py").write_text(
        "from package.new_file import open_wall\nfrom package.engine import World\n"
        "def test_open():\n    a = open_wall(world,0,'x',(1.,2.,3.),4.,5.,allow=True)\n"
        "    b = open_wall(world,0,'x',(1.,2.,3.),4.,5.,allow=True)\n"
        "    c = open_wall(world,0,'x',(1.,2.,3.),4.,5.)\n"
        "    other(12345)\n", encoding="utf-8")
    ctx = _creation_python_context(tmp_path, "Implement open_wall with World; engine.py test_open.py.",
                                   create_path="package/new_file.py")
    assert "Box = tuple[tuple[float, float, float]" in ctx
    assert "open_wall(world,0,'x',(1.,2.,3.),4.,5.,allow=True)" in ctx
    assert "open_wall(world,0,'x',(1.,2.,3.),4.,5.)" in ctx
    assert ctx.count("allow=True") == 1
    assert "Unrelated" not in ctx and "other(12345)" not in ctx
    restricted = _creation_python_context(tmp_path, "Implement open_wall with World; engine.py.",
                                          create_path="package/new_file.py")
    assert "allow=True" not in restricted
