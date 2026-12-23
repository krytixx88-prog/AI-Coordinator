import json
import tempfile
import subprocess
import sqlite3
from contextlib import closing
import unittest
from pathlib import Path
from audit_runner import run_audit

class Provider:
    def __init__(self, fail=False):
        self.calls = 0
        self.fail = fail
    def structured(self, rules, data, schema):
        self.calls += 1
        return json.dumps({'findings':[{'text':'Test finding',
            'sources':['S999' if self.fail else 'S1']}],
            'risks':[], 'uncertainties':[]})

class RunnerTests(unittest.TestCase):
    def test_resume_and_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)/'repo'
            root.mkdir()
            def git(*args):
                subprocess.check_output(['git','-C',str(root),*args])
            git('init')
            git('config','user.name','Test')
            git('config','user.email','test@example.invalid')
            (root/'README.md').write_bytes(b'a'*100)
            git('add','--','README.md')
            git('commit','-m','fixture')
            db = Path(folder)/'audit.sqlite'
            def run(provider, calls=1):
                return run_audit(root,db,provider,model_id='test',
                                 max_calls=calls,max_bytes=40)
            bad = Provider(True)
            result = run(bad)
            self.assertEqual(result['status'],'error')
            self.assertEqual(result['completed'],0)
            with closing(sqlite3.connect(db)) as conn:
                self.assertEqual(conn.execute('SELECT error_type FROM audit_errors').fetchall(),
                                 [('ValueError',)])
            good = Provider()
            first = run(good)
            self.assertEqual(first['completed'],1)
            self.assertEqual(first['status'],'paused')
            last = run(good,10)
            self.assertEqual(last['status'],'complete')
            self.assertEqual(last['completed'],3)
            self.assertEqual(good.calls,3)
            self.assertEqual(run(good)['calls'],0)
            self.assertEqual(good.calls,3)
            self.assertEqual(first['run_id'],last['run_id'])
            self.assertEqual((root/'README.md').read_bytes(),b'a'*100)

