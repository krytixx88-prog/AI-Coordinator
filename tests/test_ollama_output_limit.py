"""Local structured replies that hit the output cap must not be accepted."""
import json
import re

import pytest

import agents
import exigences
import reflection
from agents import AgentError, AgentPool, READ


class BatchAgent(agents.Agent):
    id, label = 'ollama', 'Local simulated'
    local = True
    subscription = False
    can_write = False
    models = (agents.Model('qwen3:8b', agents.STANDARD, '', '', '', ''),)

    def __init__(self):
        self.calls = []

    def status(self):
        return agents.AgentStatus('ready', 'ok')

    def context_budget(self, mode=READ):
        return {'max_input_chars': 100000, 'num_ctx': 8192, 'num_predict': 1600}

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        data = json.loads(prompt.rsplit('--- DONN\u00c9ES ---\n', 1)[1])
        ids = re.findall(r'(?m)^R\d+(?=\s)', data['enonces'])
        self.calls.append(ids)
        content = {'elements': [{'ref': '@x1', 'phase': 'exigences', 'texte': 'Exigences groupées', 'ids': ', '.join(ids)}],
                   'rattachees': [], 'exclues': [], 'contradictions': []}
        cut = len(ids) > 3
        text = json.dumps(content, ensure_ascii=False)
        if cut:
            # The first nested object parses, but the outer object was cut.
            text = text.split('], "rattachees"', 1)[0]
        return text, None, 0.0, {'model': 'qwen3:8b', 'input_tokens': 100, 'output_tokens': 1600 if cut else 40,
                                 'done_reason': 'length' if cut else 'stop', 'truncated': cut}


def test_structured_truncated_reply_is_typed_before_extracting_nested_object(tmp_path):
    agent = BatchAgent()
    prompt = 'Rules\n\n--- DONN\u00c9ES ---\n' + json.dumps({'enonces': '\n'.join(f'R{i} requirement' for i in range(1, 5))})
    with pytest.raises(AgentError) as caught:
        agent.run(prompt, cwd=tmp_path, mode=READ, schema=exigences.SCHEMA)
    assert caught.value.kind == 'output_limit'
    assert caught.value.answer_measure['cost'] == 0.0
    assert caught.value.answer_measure['usage']['output_tokens'] == 1600
    assert caught.value.answer_measure['usage']['truncated'] is True
    assert caught.value.answer_length > 0


def test_classifier_splits_only_truncated_local_lot_and_preserves_every_id(tmp_path):
    agent = BatchAgent()
    pool = AgentPool(tmp_path / 'agents.json', [agent]); pool.set_enabled('ollama', True); pool.set_coordinator('ollama')
    checkpoint = tmp_path / 'lecture-lots.json'; measures = []
    data = json.dumps({'enonces': '\n'.join(f'R{i} ' + 'x'*190 for i in range(1, 7))})
    classify = reflection.classer(pool, gratuit='exigence', measures=measures, checkpoint=checkpoint)
    result = classify('Rules', data, exigences.SCHEMA, False)
    assert 2 < len(agent.calls) <= 4
    assert agent.calls[0] == [f'R{i}' for i in range(1, 7)]
    assert [i for row in agent.calls[1:] for i in row] == agent.calls[0]
    assert [i for e in result['elements'] for i in e['ids'].split(', ')] == agent.calls[0]
    assert len({e['ref'] for e in result['elements']}) == len(agent.calls)-1
    assert len(measures) == len(agent.calls) and measures[0]['cost'] == 0.0
    assert measures[0]['usage']['truncated'] is True
    before = len(agent.calls)
    assert classify('Rules', data, exigences.SCHEMA, False) == result
    assert len(agent.calls) == before


def test_even_complete_json_is_not_accepted_when_provider_reports_truncation(tmp_path):
    class CompleteButCut(BatchAgent):
        def _run(self, *args, **kwargs):
            return '{"ok": true}', {'ok': True}, 0.0, {'done_reason': 'length', 'truncated': True}
    schema = {'type': 'object', 'required': ['ok'], 'properties': {'ok': {'type': 'boolean'}}}
    with pytest.raises(AgentError) as caught:
        CompleteButCut().run('test', cwd=tmp_path, schema=schema)
    assert caught.value.kind == 'output_limit'


def test_unmeasured_output_failure_does_not_trigger_split(tmp_path):
    class UnmeasuredFailure(BatchAgent):
        def _run(self, *args, **kwargs):
            self.calls.append(1)
            raise AgentError('output_limit', 'unrelated process output cap')
    agent = UnmeasuredFailure()
    pool = AgentPool(tmp_path/'agents.json', [agent]); pool.set_enabled('ollama', True); pool.set_coordinator('ollama')
    data = json.dumps({'enonces': '\n'.join(f'R{i} ' + 'x'*190 for i in range(1, 7))})
    with pytest.raises(AgentError):
        reflection.classer(pool, gratuit='exigence', checkpoint=tmp_path/'lots.json')('Rules', data, exigences.SCHEMA, False)
    assert len(agent.calls) == 1