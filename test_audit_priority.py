import unittest
from project_audit import Source
from audit_priority import classify, prioritize

class PriorityTests(unittest.TestCase):
    def test_roles_and_order(self):
        cases = [
            ('docs/archives/ROADMAP.md', 'documentation', '', 'deferred'),
            ('docs/ROADMAP.md', 'documentation', '', 'governance'),
            ('docs/contrats/route.md', 'documentation', '', 'contract'),
            ('src/main.py', 'code', '', 'implementation'),
            ('tests/test_main.py', 'tests', '', 'test'),
            ('tests/data/telemetrie/run.json', 'tests', '', 'evidence'),
            ('assets/drone.py', 'code', '', 'asset_source'),
            ('src/catalog.json', 'code', '', 'data'),
            ('image.png', 'resources', 'unsupported_format', 'excluded'),
            ('docs/guide.md', 'documentation', '', 'documentation'),
        ]
        entries = [Source(p, 'a'*40, 100, c, e) for p,c,e,_ in cases]
        ranked = prioritize(entries)
        self.assertEqual(len(ranked), len(entries))
        self.assertEqual({r.source.path:r.role for r in ranked},
                         {p:role for p,_,_,role in cases})
        self.assertEqual(ranked, prioritize(reversed(entries)))
        self.assertEqual(ranked[0].role, 'governance')
        self.assertTrue(all(r.reason for r in ranked))
        self.assertEqual(set(entries), {r.source for r in ranked})

    def test_windows_paths_and_case(self):
        self.assertEqual(classify(Source('docs\\ROADMAP.md', 'a', 1, 'documentation')).role,
                         'governance')
        self.assertEqual(classify(Source('DOCS/ROADMAP.MD', 'a', 1, 'documentation')).role,
                         'governance')
        exclu = classify(Source('src/a.py', 'a', 1, 'code', 'unsupported_format'))
        self.assertEqual((exclu.role, exclu.priority), ('excluded', 90))

    def test_duplicates_are_all_kept(self):
        entries = [Source('b.py', 'a', 1, 'code'), Source('a.py', 'b', 1, 'code'),
                   Source('a.py', 'c', 1, 'code')]
        ranked = prioritize(entries)
        self.assertEqual(len(ranked), 3)
        self.assertEqual([r.source.path for r in ranked], ['a.py', 'a.py', 'b.py'])
