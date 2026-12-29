import subprocess
import tempfile
import unittest
from pathlib import Path
from project_audit import inventory, plan_batches, Source

class AuditTests(unittest.TestCase):
    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def git(*args):
                return subprocess.check_output(['git', '-C', folder, *args])
            git('init')
            git('config', 'user.name', 'Audit test')
            git('config', 'user.email', 'audit@example.invalid')
            (root / 'README.md').write_bytes(b'original')
            (root / 'asset.bin').write_bytes(b'\x00')
            (root / 'tests').mkdir()
            (root / 'tests' / 'test_x.py').write_bytes(b'pass')
            git('add', '--', 'README.md', 'asset.bin', 'tests/test_x.py')
            git('commit', '-m', 'fixture')
            (root / 'README.md').write_bytes(b'changed working copy')
            (root / 'untracked.py').write_bytes(b'pass')
            before = git('status', '--porcelain')
            revision, entries = inventory(root)
            self.assertEqual(revision, git('rev-parse', 'HEAD').decode().strip())
            by_path = {e.path: e for e in entries}
            self.assertEqual(set(by_path), {'README.md', 'asset.bin', 'tests/test_x.py'})
            self.assertEqual(by_path['README.md'].size, 8)
            self.assertEqual(by_path['tests/test_x.py'].category, 'tests')
            self.assertEqual(by_path['asset.bin'].exclusion, 'unsupported_format')
            self.assertEqual(before, git('status', '--porcelain'))

    def test_batches(self):
        entries = [Source('b.py', 'b', 6, 'code'),
                   Source('a.md', 'a', 5, 'documentation'),
                   Source('large.py', 'c', 11, 'code'),
                   Source('asset.bin', 'd', 1, 'resources', 'unsupported_format')]
        batches, excluded = plan_batches(entries, max_bytes=10)
        self.assertEqual([[e.path for e in b] for b in batches], [['a.md'], ['b.py']])
        self.assertEqual(dict(excluded), {'large.py': 'oversized', 'asset.bin': 'unsupported_format'})
        self.assertEqual((batches, excluded), plan_batches(reversed(entries), max_bytes=10))

    def test_snapshot_marks_non_regular_entries(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def git(*args):
                return subprocess.check_output(['git', '-C', folder, *args])
            git('init')
            git('config', 'user.name', 'Audit test')
            git('config', 'user.email', 'audit@example.invalid')
            (root / 'README.md').write_bytes(b'content')
            git('add', '--', 'README.md')
            git('commit', '-m', 'fixture')
            oid = git('rev-parse', 'HEAD').decode().strip()
            blob = git('rev-parse', 'HEAD:README.md').decode().strip()
            git('update-index', '--add', '--cacheinfo', f'160000,{oid},sub')
            git('update-index', '--add', '--cacheinfo', f'120000,{blob},link')
            git('commit', '-m', 'special entries')
            _, entries = inventory(root)
            par_path = {e.path: e for e in entries}
            self.assertEqual(par_path['sub'].exclusion, 'non_regular_blob')
            self.assertEqual(par_path['link'].exclusion, 'non_regular_blob')

    def test_batches_refuse_invalid_entries(self):
        for entry in (Source('a', 'b', -1, 'code'), Source('a', 'b', 1, 'inconnu'),
                      Source('a', 'b', '1', 'code'), Source('a', 'b', True, 'code')):
            with self.assertRaises(ValueError):
                plan_batches([entry])

    def test_budget(self):
        for value in (0, -1, 30001, True, 1.5):
            with self.assertRaises(ValueError):
                plan_batches([], max_bytes=value)
        self.assertEqual(plan_batches([]), ((), ()))
