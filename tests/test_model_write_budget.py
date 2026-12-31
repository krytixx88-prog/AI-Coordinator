"""The local writer may consume its real measured budget, without dropping its contract."""
import json
from types import SimpleNamespace
import pytest
from agents import OllamaAgent, READ, WRITE, AgentError
from ai_provider import estimate_tokens
from orchestrator_local import _compact_prompt_for_local, _prepare_local_prompt_for_model

HW={'cpu_threads':8,'ram_gb':16.0,'gpu_vram_gb':8.0,'gpu_vram_free_gb':6.5}

def prompt():
    return "Règles exactes.\n\n--- DONNÉES ---\n"+json.dumps({'demande':'x'*11150,'cadrage':{'decisions':['Ne rien modifier ailleurs.']}},ensure_ascii=False)


def test_9b_long_contract_fits_when_adaptive_plan_allows_it(tmp_path, monkeypatch):
    agent=OllamaAgent('qwen3.5:9b');monkeypatch.setattr(agent,'_hardware_profile',lambda:HW)
    text=prompt();schema={'type':'object','properties':{'edits':{'type':'array'}}}
    with pytest.raises(AgentError,match='essentielles'):_compact_prompt_for_local(tmp_path,text,11000)
    plan=agent._context_plan(agent.model,HW,WRITE,prompt_tokens=estimate_tokens(agent.JSON_SYSTEM_RULES)+estimate_tokens(text),schema_tokens=estimate_tokens(json.dumps(schema,ensure_ascii=False)))
    assert plan['num_ctx']==12288 and plan['num_ctx']<=plan['max_num_ctx']
    assert agent.write_prompt_limit(text,schema)==plan['max_input_chars']-len(agent.JSON_SYSTEM_RULES)
    assert _prepare_local_prompt_for_model(agent,WRITE,tmp_path,text,schema)==text


@pytest.mark.parametrize('model,hardware',[('qwen3.5:9b',{**HW,'gpu_vram_free_gb':0.5}),('qwen2.5-coder:7b',HW)])
def test_real_hardware_cap_is_never_bypassed(tmp_path,monkeypatch,model,hardware):
    agent=OllamaAgent(model);monkeypatch.setattr(agent,'_hardware_profile',lambda:hardware)
    text=prompt();schema={'type':'object'}
    assert agent.write_prompt_limit(text,schema)<len(text)
    with pytest.raises(AgentError,match='essentielles'):_prepare_local_prompt_for_model(agent,WRITE,tmp_path,text,schema)


def test_unknown_budget_is_not_a_licence_to_expand(tmp_path):
    text=prompt()
    with pytest.raises(AgentError,match='essentielles'):_prepare_local_prompt_for_model(SimpleNamespace(),WRITE,tmp_path,text,None)
    bad=SimpleNamespace(write_prompt_limit=lambda p,s:None)
    with pytest.raises(AgentError,match='indisponible'):_prepare_local_prompt_for_model(bad,WRITE,tmp_path,text,None)


def test_read_policy_unchanged_and_writer_under_budget_unmodified(tmp_path):
    text=prompt();agent=SimpleNamespace(write_prompt_limit=lambda p,s:19000)
    with pytest.raises(AgentError,match='essentielles'):_prepare_local_prompt_for_model(agent,READ,tmp_path,text,None)
    assert _prepare_local_prompt_for_model(agent,WRITE,tmp_path,text,None)==text
