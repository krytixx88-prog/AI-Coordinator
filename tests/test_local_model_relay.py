"""A failed dynamically installed model does not exclude qualified peers."""
import json
from types import SimpleNamespace
import pytest
from agents import OllamaAgent, AgentPool, AgentError, STANDARD, ADVANCED, WRITE
from orchestrator import BUILD_RULES, LOCAL_BUILD_RULES
from orchestrator_local import _local_write_prompt, _prepare_local_prompt_for_model

A='qwen3.5:9b'; B='qwen2.5-coder:7b'; C='unverified:7b'

def pool(tmp_path,monkeypatch,offers=(A,B,C),verified=(A,B)):
    agent=OllamaAgent(A);assert not agent.models
    monkeypatch.setattr(agent,'offers',lambda:list(offers))
    monkeypatch.setattr(agent,'verified_bounded_writers',lambda names:{n:'verified' for n in names} if all(n in verified for n in names) else {})
    p=AgentPool(tmp_path/'agents.json',[agent]);p.set_enabled(agent.id,True)
    return p,agent


def test_model_specific_relay_preserves_initial_model_and_uses_qualified_peer(tmp_path,monkeypatch):
    p,a=pool(tmp_path,monkeypatch)
    assert p.select(level=STANDARD,write=True,gratuit='exigence').agent.model==A
    chosen=p.select(level=STANDARD,write=True,gratuit='exigence',exclude=(a.key,))
    assert chosen.agent.model==B and chosen.level==STANDARD
    assert p.select(level=STANDARD,write=True,gratuit='exigence',exclude=(a.key,chosen.agent.key)) is None
    assert p.select(level=STANDARD,write=True,gratuit='exigence',exclude=(a.id,)) is None
    assert p.select(level=ADVANCED,write=True,gratuit='exigence',strict_level=True,exclude=(a.key,)) is None


def test_no_relay_to_unqualified_model_or_read(tmp_path,monkeypatch):
    p,a=pool(tmp_path,monkeypatch,offers=(A,C),verified=(A,))
    assert p.select(level=STANDARD,write=True,gratuit='exigence',exclude=(a.key,)) is None
    assert p.select(level=STANDARD,write=False,gratuit='exigence',exclude=(a.key,)) is None


def test_restart_prefers_peer_after_observed_failure_streak(tmp_path,monkeypatch):
    p,a=pool(tmp_path,monkeypatch)
    for i in range(p.STREAK):p.record(a.key,write=True,error=AgentError('invalid','format'),attempt=('r',4,i+1))
    assert p.select(level=STANDARD,write=True,gratuit='exigence').agent.model==B


def test_short_fixed_prose_retains_identical_data_and_respects_budget(tmp_path):
    assert len(LOCAL_BUILD_RULES)<len(BUILD_RULES)
    data={'demande':'a'*8200,'cadrage':{'decisions':['Exacte décision.'],'requirements':['Préserver tests.']},'etape':{'files':['a.py']}}
    tail='\n\n--- DONNÉES ---\n'+json.dumps(data,ensure_ascii=False)
    agent=SimpleNamespace(write_prompt_limit=lambda p,s:10500)
    full=_local_write_prompt(BUILD_RULES+tail)
    with pytest.raises(AgentError,match='essentielles'):_prepare_local_prompt_for_model(agent,WRITE,tmp_path,full,{})
    concise=_prepare_local_prompt_for_model(agent,WRITE,tmp_path,_local_write_prompt(LOCAL_BUILD_RULES+tail),{})
    actual,_=json.JSONDecoder().raw_decode(concise.split('\n\n--- DONNÉES ---\n',1)[1])
    assert actual==data and len(concise)<=10500
