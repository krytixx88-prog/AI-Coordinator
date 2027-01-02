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


def test_approved_framing_paths_supply_compact_real_contract(tmp_path):
    from orchestrator_local import _creation_python_context
    pkg = tmp_path / 'pkg'
    pkg.mkdir()
    (pkg/'passages.py').write_text('def open_wall(world, index, *, allowed=False):\n    return world\n', encoding='utf-8')
    (pkg/'fast.py').write_text('class Result:\n    path: list | None\n    pads: list\n'
        'def trace(world, start, end, *, budget=5.0) -> Result:\n    return Result()\n', encoding='utf-8')
    (pkg/'engine.py').write_text('class World:\n    boxes: list\n    ignored: str\n'
        'def check(world, p0, h0, p1, h1, *, port0=False, port1=False):\n    return True\n', encoding='utf-8')
    (tmp_path/'CONTRACT_NEW.md').write_text('API\n```python\ndef new(world, start, end, *, allowed=False): ...\n```\n',encoding='utf-8')
    raw='Use open_wall, trace and check. Implement pkg/new.py according to CONTRACT_NEW.md.'
    refs=['abcdef1:pkg/passages.py','abcdef1:pkg/fast.py','abcdef1:pkg/engine.py','abcdef1:CONTRACT_NEW.md']
    assert _creation_python_context(tmp_path,raw,create_path='pkg/new.py') == ''
    ctx=_creation_python_context(tmp_path,raw,create_path='pkg/new.py',source_refs=refs)
    assert 'def open_wall(world, index, *, allowed=False)' in ctx
    assert 'def trace(world, start, end, *, budget=5.0) -> Result' in ctx
    assert 'class Result:' in ctx and 'path: list | None' in ctx
    assert 'def check(world, p0, h0, p1, h1, *, port0=False, port1=False)' in ctx
    assert 'def new(world, start, end, *, allowed=False): ...' in ctx
    assert len(ctx) <= 1800


def test_approved_sources_reject_absolute_url_traversal_and_protected(tmp_path):
    from orchestrator_local import _creation_python_context
    (tmp_path/'secrets').mkdir()
    (tmp_path/'secrets'/'hidden.py').write_text('def check():\n    return "SECRET"\n',encoding='utf-8')
    (tmp_path/'local.py').write_text('def check():\n    return "LOCAL"\n',encoding='utf-8')
    refs=['https://example.test/local.py','../../local.py','C:/local.py','abcdef1:secrets/hidden.py',
          'abcdef1:../local.py','abcdef1:local.py.bak']
    assert _creation_python_context(tmp_path,'Use check',source_refs=refs,create_path='new.py')==''
    ctx=_creation_python_context(tmp_path,'Use check',source_refs=['abcdef1:local.py'],create_path='new.py')
    assert 'def check()' in ctx and 'LOCAL' not in ctx and 'SECRET' not in ctx


def test_approved_type_alias_retains_concrete_value(tmp_path):
    from orchestrator_local import _creation_python_context
    (tmp_path/'engine.py').write_text('Box = tuple[tuple[float,float,float], tuple[float,float,float]]\n'
        'def check(box: Box) -> bool:\n    return True\n', encoding='utf-8')
    ctx=_creation_python_context(tmp_path,'Use Box and check',create_path='new.py',source_refs=['abcdef1:engine.py'])
    assert 'Box = tuple[tuple[float, float, float], tuple[float, float, float]]' in ctx
    assert 'def check(box: Box) -> bool' in ctx


def test_existing_target_seeds_real_dependency_declarations_from_approved_sources(tmp_path):
    from orchestrator_local import _creation_python_context
    pkg=tmp_path/'pkg'
    pkg.mkdir()
    (pkg/'engine.py').write_text('Box = tuple[tuple[float,float,float], tuple[float,float,float]]\n'
        'class Port:\n    heading: float\n'
        'class Step:\n    heading: float\n'
        'def trace(box: Box, start: Port) -> list[Step]:\n    return []\n', encoding='utf-8')
    (pkg/'wrapper.py').write_text('from .engine import Box, Port, Step, trace\n'
        'def wrapper(box: Box, start: Port) -> list[Step]:\n    return trace(box,start)\n', encoding='utf-8')
    (pkg/'unapproved.py').write_text('class Port:\n    fabricated: str\n', encoding='utf-8')
    ctx=_creation_python_context(tmp_path,'Correct the direction of the existing wrapper.',create_path='pkg/wrapper.py',
        source_refs=['abcdef1:pkg/wrapper.py','abcdef1:pkg/engine.py'],limit=2600)
    assert 'Box = tuple[tuple[float, float, float], tuple[float, float, float]]' in ctx
    assert 'class Port:' in ctx and 'class Step:' in ctx and 'heading: float' in ctx
    assert 'def trace(box: Box, start: Port) -> list[Step]' in ctx
    assert 'fabricated' not in ctx and len(ctx)<=2600
    restricted=_creation_python_context(tmp_path,'Correct the direction of the existing wrapper.',create_path='pkg/wrapper.py',
        source_refs=['abcdef1:pkg/wrapper.py'],limit=2600)
    assert 'Box = tuple' not in restricted and 'class Port:' not in restricted


def test_local_patch_diagnostic_reports_exact_search_mismatch_without_writing(tmp_path):
    import json
    from orchestrator_local import _apply_local_search_replace
    target=tmp_path/'target.py'
    target.write_text('def f():\n    return 1\n',encoding='utf-8')
    original=target.read_bytes()
    text=json.dumps({'edits':[{'file':'target.py','search':'    return 2','replace':'    return 3'}],'creates':[],'no_changes':False})
    diagnostics=[]
    assert _apply_local_search_replace(tmp_path,text,allowed_paths=['target.py'],diagnostics=diagnostics)==[]
    assert diagnostics and 'target.py' in diagnostics[0] and 'introuvable' in diagnostics[0]
    assert target.read_bytes()==original


def test_multi_file_edit_context_uses_exact_named_bodies_and_new_target(tmp_path):
    from orchestrator_local import _multi_file_edit_context
    source = "import math\n\ndef _cap(v) -> float:\n    return math.degrees(math.atan2(v[1], v[0]))\n"
    (tmp_path/'engine.py').write_text(source, encoding='utf8')
    (tmp_path/'ignored.py').write_text("def _cap(v):\n    return 'OUT_OF_SCOPE'\n",encoding='utf8')
    prompt = "Use _cap in engine.py, add tests_new.py; mentions ignored.py only as unrelated."
    ctx = _multi_file_edit_context(tmp_path,prompt,('engine.py','tests_new.py'))
    anchor = "def _cap(v) -> float:\n    return math.degrees(math.atan2(v[1], v[0]))"
    assert anchor in ctx and source.count(anchor)==1
    assert 'engine.py' in ctx and 'tests_new.py' not in ctx and 'OUT_OF_SCOPE' not in ctx
    response = json.dumps({'edits':[{'file':'engine.py','search':anchor,
                              'replace':anchor+'\n\ndef new():\n    return 1'}],
                           'creates':[{'file':'tests_new.py','content':'def test_new():\n    assert True\n'}],
                           'no_changes':False})
    assert set(_apply_local_search_replace(tmp_path,response,allowed_paths=('engine.py','tests_new.py'))) == {'engine.py','tests_new.py'}


def test_multi_file_edit_context_bounded_and_each_file_gets_exact_anchor(tmp_path):
    from orchestrator_local import _multi_file_edit_context
    (tmp_path/'a.py').write_text("def long_func(x):\n"+'    x += 1\n'*200+"    return x\n",encoding='utf8')
    (tmp_path/'b.py').write_text("class Obj:\n    def short_func(self):\n        return 2\n",encoding='utf8')
    ctx = _multi_file_edit_context(tmp_path,'Use long_func and short_func',('a.py','b.py'),limit=330)
    assert 'def long_func(x):' in ctx and 'x += 1' not in ctx
    assert '    def short_func(self):\n        return 2' in ctx
    assert '### a.py' in ctx and '### b.py' in ctx and len(ctx)<=330
    assert _multi_file_edit_context(tmp_path,'Use long_func',('a.py','b.py'),limit=10)==''


def test_multi_file_edit_context_rejects_protected_data_links_and_known_credentials(tmp_path,monkeypatch):
    from orchestrator_local import _multi_file_edit_context
    from orchestrator import through_link as original
    files=['.git/a.py','secrets/a.py','private/a.py','tests/data/jeu/a.py','credentials.py','root.py','outside.py']
    for name in files:
        file=tmp_path/name
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_text('def check():\n    return "DO_NOT_DISCLOSE"\n',encoding='utf8')
    (tmp_path/'root.py').write_text("key = 'sk-"+"a"*32+"'\ndef check():\n    return 'known token elsewhere'\n",encoding='utf8')
    monkeypatch.setattr('orchestrator.through_link',lambda root,name:name=='outside.py' or original(root,name))
    ctx=_multi_file_edit_context(tmp_path,'Use check',(*files,'../escape.py','C:/escape.py','NUL.py','no.py'))
    assert ctx==''


def test_multi_file_edit_context_budget_estimate_includes_anchors_preserves_core(tmp_path):
    from types import SimpleNamespace
    from agents import WRITE
    from orchestrator_local import _multi_file_edit_context, _prepare_local_prompt_for_model
    (tmp_path/'a.py').write_text('def check(x):\n    return x + 1\n',encoding='utf8')
    prompt='Rules exact.\n\n--- DONNÉES ---\n'+json.dumps({'demande':'Use check.','cadrage':{'decisions':['Exact.']}})
    ctx=_multi_file_edit_context(tmp_path,prompt,('a.py','new.py'))
    seen=[]
    writer=SimpleNamespace(write_prompt_limit=lambda p,s:seen.append(p) or len(prompt)+len(ctx))
    sent=_prepare_local_prompt_for_model(writer,WRITE,tmp_path,prompt,{},source_context=ctx)
    assert sent==prompt+ctx and seen==[sent]
    writer.write_prompt_limit=lambda p,s:len(ctx)-1
    with pytest.raises(AgentError,match='Budget'):
        _prepare_local_prompt_for_model(writer,WRITE,tmp_path,prompt,{},source_context=ctx)
