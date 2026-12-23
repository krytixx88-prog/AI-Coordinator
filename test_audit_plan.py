import subprocess
import tempfile
import unittest
from pathlib import Path
from audit_plan import build_plan, iter_batches

class PlanTests(unittest.TestCase):
    def test_real_git_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def git(*args):
                return subprocess.check_output(['git', '-C', folder, *args])
            git('init')
            git('config', 'user.name', 'Audit test')
            git('config', 'user.email', 'audit@example.invalid')
            original = 'é🙂\n'*50
            (root/'README.md').write_bytes(original.encode())
            (root/'main.py').write_bytes(b'pass')
            (root/'image.bin').write_bytes(b'\x00')
            git('add', '--', 'README.md', 'main.py', 'image.bin')
            git('commit', '-m', 'fixture')
            plan = build_plan(root)
            self.assertEqual([x.source.path for x in plan.selected], ['README.md'])
            self.assertEqual([x.source.path for x in plan.deferred], ['main.py'])
            self.assertEqual([x.source.path for x in plan.excluded], ['image.bin'])
            (root/'README.md').write_bytes(b'new revision')
            git('add', '--', 'README.md')
            git('commit', '-m', 'second fixture')
            self.assertNotEqual(plan.revision, git('rev-parse', 'HEAD').decode().strip())
            batches = list(iter_batches(root, plan, max_bytes=32))
            self.assertEqual(''.join(s.text for b in batches for s in b), original)
            self.assertTrue(all(sum(s.end-s.start for s in b)<=32 for b in batches))
            self.assertEqual((root/'README.md').read_bytes(), b'new revision')
            code_plan = build_plan(root, roles={'implementation'})
            self.assertEqual([x.source.path for x in code_plan.selected], ['main.py'])
            self.assertEqual(len(code_plan.selected)+len(code_plan.deferred)+len(code_plan.excluded), 3)
            with self.assertRaises(ValueError):
                build_plan(root, roles={'unknown'})
            with self.assertRaises(ValueError):
                list(iter_batches(root, plan, max_bytes=0))
