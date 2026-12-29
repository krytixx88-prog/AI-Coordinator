import os
import tempfile
import unittest
from pathlib import Path
from ai_coordinator_paths import pythonpath
from audit_checkpoint import AuditCheckpoint, batch_id
from audit_segments import Segment

class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name)/'audit.sqlite'
        self.store = AuditCheckpoint(self.path)
        self.args = dict(revision='a'*40, project='example',
                         policy={'version':1}, batch_ids=['one','two'])
        self.run = self.store.register(**self.args)

    def test_resume_after_reopen(self):
        self.store.save(self.run, 'one', {'findings':['verified']})
        reopened = AuditCheckpoint(self.path)
        manifest, results, pending = reopened.resume(self.run)
        self.assertEqual(manifest['revision'], self.args['revision'])
        self.assertEqual(results, {'one':{'findings':['verified']}})
        self.assertEqual(pending, ('two',))
        reopened.save(self.run, 'two', {'findings':[]})
        self.assertEqual(reopened.resume(self.run)[2], ())

    def test_interrupted_transaction(self):
        with self.assertRaises(KeyboardInterrupt):
            with self.store.transaction() as db:
                db.execute('INSERT INTO audit_results VALUES (?,?,?)',
                           (self.run, 'one', '{}'))
                raise KeyboardInterrupt()
        self.assertEqual(AuditCheckpoint(self.path).resume(self.run)[2],
                         ('one','two'))

    def test_integrity_after_interruption(self):
        with self.assertRaises(KeyboardInterrupt):
            with self.store.transaction() as db:
                db.execute('INSERT INTO audit_results VALUES (?,?,?)',
                           (self.run, 'one', '{}'))
                raise KeyboardInterrupt()
        reopened = AuditCheckpoint(self.path)
        with reopened.transaction() as db:
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone(), ('ok',))
            self.assertEqual(db.execute('PRAGMA foreign_key_check').fetchall(), [])
        self.assertEqual(reopened.resume(self.run)[2], ('one', 'two'))
        reopened.save(self.run, 'one', {'ok': True})
        self.assertEqual(reopened.resume(self.run)[1], {'one': {'ok': True}})

    def test_concurrent_saves_are_serialized(self):
        from concurrent.futures import ThreadPoolExecutor

        def ecrire(run, valeur):
            try:
                AuditCheckpoint(self.path).save(run, 'one', {'x': valeur})
                return 'ok'
            except ValueError:
                return 'refus'

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(list(pool.map(lambda v: ecrire(self.run, v), [1]*4)),
                             ['ok']*4)
            self.assertEqual(self.store.resume(self.run)[1], {'one': {'x': 1}})
            autre = self.store.register(**dict(self.args, revision='c'*40))
            mixed = list(pool.map(lambda v: ecrire(autre, v), [2, 3, 2, 3]))
        self.assertEqual(mixed.count('ok') + mixed.count('refus'), 4)
        self.assertIn(mixed.count('ok'), (1, 2))
        self.assertIn(self.store.resume(autre)[1]['one'], ({'x': 2}, {'x': 3}))

    def test_non_json_result_is_refused(self):
        with self.assertRaises(ValueError):
            self.store.save(self.run, 'one', {1, 2})
        self.assertEqual(self.store.resume(self.run)[1], {})

    def test_immutable_and_idempotent(self):
        self.assertEqual(self.run, self.store.register(**self.args))
        self.store.save(self.run, 'one', {'ok':True})
        self.store.save(self.run, 'one', {'ok':True})
        with self.assertRaises(ValueError):
            self.store.save(self.run, 'one', {'ok':False})
        with self.assertRaises(ValueError):
            self.store.save(self.run, 'unknown', {})
        with self.assertRaises(ValueError):
            self.store.save(self.run, 'two', 'x'*100001)
        self.assertEqual(self.store.resume(self.run)[1], {'one':{'ok':True}})

    def test_isolation(self):
        other = self.store.register(**dict(self.args, revision='b'*40))
        self.assertNotEqual(other, self.run)
        self.store.save(self.run, 'one', {})
        self.assertEqual(self.store.resume(other)[1], {})
        with self.assertRaises(ValueError):
            self.store.resume('unknown')
        with self.assertRaises(ValueError):
            self.store.register(**dict(self.args, batch_ids=['one','one']))

    def test_checkpoint_lock_is_exclusive_and_released(self):
        from audit_checkpoint import CheckpointLock
        with CheckpointLock(self.path):
            with self.assertRaises(RuntimeError):
                with CheckpointLock(self.path):
                    pass
        with CheckpointLock(self.path):      # libéré à la sortie
            pass

    def test_checkpoint_lock_released_after_interruption(self):
        from audit_checkpoint import CheckpointLock
        with self.assertRaises(KeyboardInterrupt):
            with CheckpointLock(self.path):
                raise KeyboardInterrupt()
        with CheckpointLock(self.path):
            pass

    def test_checkpoint_lock_released_after_brutal_kill(self):
        import json
        import subprocess
        import sys
        import time
        from audit_checkpoint import CheckpointLock
        code = ("import time\n"
                "from audit_checkpoint import CheckpointLock\n"
                f"v = CheckpointLock({json.dumps(str(self.path))})\n"
                "v.__enter__()\n"
                "print('pret', flush=True)\n"
                "time.sleep(30)\n")
        child = subprocess.Popen([sys.executable, '-c', code],
                                 cwd=str(Path(__file__).resolve().parents[1]),
                                 env={**os.environ, 'PYTHONPATH': pythonpath()},
                                 stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(child.stdout.readline().strip(), 'pret')
            with self.assertRaises(RuntimeError):
                with CheckpointLock(self.path):
                    pass
        finally:
            child.kill()
            child.wait()
        for _ in range(50):                  # le système libère le verrou à la mort du processus
            try:
                with CheckpointLock(self.path):
                    return
            except RuntimeError:
                time.sleep(0.1)
        self.fail('verrou non libéré après arrêt brutal')

    def test_batch_identity(self):
        a = Segment('a.md','a'*40,0,1,'digest','a')
        b = Segment('b.md','b'*40,0,1,'digest','a')
        self.assertEqual(batch_id([a]), batch_id([a]))
        self.assertNotEqual(batch_id([a]), batch_id([b]))
        self.assertNotEqual(batch_id([a,b]), batch_id([b,a]))
