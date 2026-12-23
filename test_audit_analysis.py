import json
import unittest

from audit_analysis import analyze_batch
from audit_segments import Segment


def _segment(path='a.md', start=0, text='texte'):
    return Segment(path, 'a'*40, start, start + len(text.encode('utf-8')), 'digest', text)


class Provider:
    """Fournisseur structuré de test : réponse imposée ou référence S1 par défaut."""

    def __init__(self, answer=None):
        self.answer = answer
        self.calls = []

    def structured(self, rules, data, schema):
        self.calls.append(json.loads(data))
        if self.answer is not None:
            return self.answer
        reference = next(iter(self.calls[-1]['sources']))
        return json.dumps({'findings': [{'text': 'constat', 'sources': [reference]}],
                           'risks': [], 'uncertainties': []})


class AnalysisTests(unittest.TestCase):
    def test_valid_response_is_bound_to_the_batch(self):
        batch = [_segment(), _segment('b.md', 10, '漢')]
        provider = Provider()
        out = analyze_batch(provider, batch)
        self.assertEqual(set(out), {'batch_id', 'analysis', 'references'})
        self.assertEqual(set(out['references']), {'S1', 'S2'})
        self.assertEqual(out['references']['S2']['start'], 10)
        self.assertEqual(out['analysis']['findings'][0]['sources'], ['S1'])
        self.assertEqual(len(provider.calls), 1)

    def test_invalid_responses_are_refused(self):
        batch = [_segment()]
        cases = [
            'not json', '[]', json.dumps({'findings': []}),
            json.dumps({'findings': [], 'risks': [], 'uncertainties': [], 'extra': []}),
            json.dumps({'findings': [{'text': 'x', 'sources': ['S9']}],
                        'risks': [], 'uncertainties': []}),
            json.dumps({'findings': [{'text': 'x', 'sources': []}],
                        'risks': [], 'uncertainties': []}),
            json.dumps({'findings': [{'text': '', 'sources': ['S1']}],
                        'risks': [], 'uncertainties': []}),
            json.dumps({'findings': [{'text': 'x', 'sources': ['S1'], 'autre': 1}],
                        'risks': [], 'uncertainties': []}),
            json.dumps({'findings': 'x', 'risks': [], 'uncertainties': []}),
        ]
        for raw in cases:
            with self.subTest(raw=raw):
                with self.assertRaises(ValueError):
                    analyze_batch(Provider(raw), batch)

    def test_response_size_is_bounded(self):
        with self.assertRaises(ValueError):
            analyze_batch(Provider('x'*24001), [_segment()])

    def test_invalid_batches_are_refused(self):
        with self.assertRaises(ValueError):
            analyze_batch(Provider(), [])
        with self.assertRaises(ValueError):
            analyze_batch(Provider(), ['pas un segment'])

    def test_a_structured_provider_is_required(self):
        with self.assertRaises(TypeError):
            analyze_batch(lambda *args: '{}', [_segment()])

    def test_serialized_budget(self):
        with self.assertRaises(ValueError):
            analyze_batch(Provider(), [_segment(text='a'*48000)])


if __name__ == '__main__':
    unittest.main()
