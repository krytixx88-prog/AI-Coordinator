import json
import os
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

class EchecProvider:
    def structured(self, rules, data, schema):
        raise RuntimeError('Bearer sk-secret123456789 ' + 'x' * 500)


class RunnerTests(unittest.TestCase):
    def _depot(self, folder):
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
        return root

    def test_checkpoint_inside_project_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            root = self._depot(folder)
            for chemin in (root/'audit.sqlite', root/'sous'/'audit.sqlite'):
                with self.assertRaises(ValueError):
                    run_audit(root, chemin, Provider(), model_id='test')
            if os.name == 'nt':      # comparaison de chemins insensible à la casse
                casse = Path(str(root).upper())/'audit.sqlite'
                with self.assertRaises(ValueError):
                    run_audit(root, casse, Provider(), model_id='test')

    def test_invalid_arguments(self):
        with tempfile.TemporaryDirectory() as folder:
            root = self._depot(folder)
            for calls in (0, 101, True, 1.5):
                with self.assertRaises(ValueError):
                    run_audit(root, Path(folder)/'a.db', Provider(),
                              model_id='t', max_calls=calls)
            with self.assertRaises(ValueError):
                run_audit(root, Path(folder)/'a.db', Provider(), model_id=' ')

    def test_checkpoint_path_with_spaces(self):
        with tempfile.TemporaryDirectory() as folder:
            root = self._depot(folder)
            db = Path(folder)/'mes audits'/'audit checkpoint.sqlite'
            db.parent.mkdir()
            result = run_audit(root, db, Provider(), model_id='test',
                               max_calls=1, max_bytes=40)
            self.assertIn(result['status'], ('paused', 'complete'))

    def test_tool_scope_and_revision_are_not_confused_in_completed_cache(self):
        from audit_checkpoint import AuditCheckpoint
        with tempfile.TemporaryDirectory() as folder:
            root = self._depot(folder)
            db = Path(folder)/'audit.sqlite'
            roles = ('governance', 'contract', 'documentation')
            rev = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD']).decode().strip()
            provider = Provider()
            partial = run_audit(root, db, provider, model_id='test', focus='audit', roles=roles,
                                expected_revision=rev, max_calls=1, max_bytes=40)
            self.assertEqual(partial['status'], 'paused')
            store = AuditCheckpoint(db)
            self.assertIsNone(store.completed_for(revision=rev, project=str(root.resolve()), focus='audit', roles=roles))
            done = run_audit(root, db, provider, model_id='test', focus='audit', roles=roles,
                             expected_revision=rev, max_calls=10, max_bytes=40)
            self.assertEqual(done['status'], 'complete')
            cached = store.completed_for(revision=rev, project=str(root.resolve()), focus='audit', roles=roles)
            self.assertIsNotNone(cached)
            self.assertEqual(cached[0], done['run_id'])
            self.assertIsNone(store.completed_for(revision=rev, project=str(root.resolve()), focus='code', roles=roles))
            self.assertIsNone(store.completed_for(revision=rev, project=str(root.resolve()), focus='audit', roles=('test',)))
            self.assertIsNone(store.completed_for(revision='autre', project=str(root.resolve()), focus='audit', roles=roles))
            n = provider.calls
            with self.assertRaises(ValueError):
                run_audit(root, db, provider, model_id='test', focus='audit', roles=roles,
                          expected_revision='autre')
            self.assertEqual(provider.calls, n)

    def test_error_journal_records_step_and_bounded_diagnostic(self):
        with tempfile.TemporaryDirectory() as folder:
            root = self._depot(folder)
            db = Path(folder)/'audit.sqlite'
            result = run_audit(root, db, EchecProvider(), model_id='test',
                               max_calls=1, max_bytes=40)
            self.assertEqual(result['status'], 'error')
            with closing(sqlite3.connect(db)) as conn:
                etape, diag, type_err = conn.execute(
                    'SELECT step, diagnostic, error_type FROM audit_errors').fetchone()
        self.assertEqual((etape, type_err), ('analyse', 'RuntimeError'))
        self.assertLessEqual(len(diag), 300)
        self.assertNotIn('sk-secret', diag)
        self.assertNotIn('x' * 20, diag)             # le texte de l'exception n'est jamais lu
        self.assertEqual(diag, 'analyse : échec à l’exécution du fournisseur '
                               'ou du stockage (RuntimeError)')

    def test_unmarked_secret_and_raw_ai_response_are_never_recorded(self):
        class FuiteProvider:
            def structured(self, rules, data, schema):
                raise RuntimeError('hunter2-abcdef123456 '
                                   '{"findings": ["réponse IA brute"], "cle": "zzz"}')
        with tempfile.TemporaryDirectory() as folder:
            root = self._depot(folder)
            db = Path(folder)/'audit.sqlite'
            result = run_audit(root, db, FuiteProvider(), model_id='test',
                               max_calls=1, max_bytes=40)
            self.assertEqual(result['status'], 'error')
            with closing(sqlite3.connect(db)) as conn:
                diag = conn.execute('SELECT diagnostic FROM audit_errors').fetchone()[0]
        for fuite in ('hunter2', 'abcdef123456', 'findings', 'réponse IA brute', 'zzz'):
            self.assertNotIn(fuite, diag)
        self.assertEqual(diag, 'analyse : échec à l’exécution du fournisseur '
                               'ou du stockage (RuntimeError)')

    def test_error_journal_records_the_save_step(self):
        from unittest.mock import patch
        from audit_checkpoint import AuditCheckpoint
        with tempfile.TemporaryDirectory() as folder:
            root = self._depot(folder)
            db = Path(folder)/'audit.sqlite'
            with patch.object(AuditCheckpoint, 'save',
                              side_effect=ValueError('écriture refusée')):
                result = run_audit(root, db, Provider(), model_id='test',
                                   max_calls=1, max_bytes=40)
            self.assertEqual(result['status'], 'error')
            with closing(sqlite3.connect(db)) as conn:
                etape, diag = conn.execute(
                    'SELECT step, diagnostic FROM audit_errors').fetchone()
        self.assertEqual(etape, 'enregistrement')
        self.assertNotIn('écriture refusée', diag)    # jamais str(exc)
        self.assertEqual(diag, 'enregistrement : valeur refusée par les contrôles (ValueError)')

    def test_runner_refuses_a_locked_checkpoint(self):
        from audit_checkpoint import CheckpointLock
        with tempfile.TemporaryDirectory() as folder:
            root = self._depot(folder)
            db = Path(folder)/'audit.sqlite'
            with CheckpointLock(db):
                with self.assertRaises(RuntimeError):
                    run_audit(root, db, Provider(), model_id='test')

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



def test_run_contract_heal_protects_mxc_and_heals(tmp_path):
    import json
    import pytest
    from audit_runner import run_contract_heal

    mxc_file = tmp_path / "mxc.py"
    mxc_file.write_text("VERSION = '1.3.0'\n", encoding="utf-8")
    with pytest.raises(PermissionError):
        run_contract_heal(tmp_path, "mxc.py", lambda r, d: "{}",
                          contract_prompt="Fix", verify_fn=lambda p: (True, ""))

    app_file = tmp_path / "calc.py"
    app_file.write_text("def add(a, b):\n    return a - b\n", encoding="utf-8")

    calls = []
    def fake_provider(rules, data):
        calls.append(data)
        if len(calls) == 1:
            patch = "<<<<<<< SEARCH\n    return a - b\n=======\n    return a * b\n>>>>>>> REPLACE"
        else:
            patch = "<<<<<<< SEARCH\n    return a * b\n=======\n    return a + b\n>>>>>>> REPLACE"
        return json.dumps({"patch": patch})

    def verify_fn(path):
        ns = {}
        exec(path.read_text(encoding="utf-8"), ns)
        if ns["add"](2, 3) == 5:
            return True, "OK"
        return False, "AssertionError: 2 + 3 != 5"

    res = run_contract_heal(tmp_path, "calc.py", fake_provider,
                            contract_prompt="Corrige add", verify_fn=verify_fn, max_attempts=3)
    assert res["verified"] is True
    assert res["attempts"] == 2
    assert "return a + b" in app_file.read_text(encoding="utf-8")


def test_episodic_learning_and_ucb1_routing(tmp_path):
    import json
    from local_history import EpisodeStore
    from ressources import ModelBanditRouter
    from audit_runner import run_contract_heal

    episodes = EpisodeStore(tmp_path / "episodes.sqlite")
    router = ModelBanditRouter(tmp_path / "bandit.sqlite")

    router.record_outcome("qwen3.5:4b", "correction", success=False)
    router.record_outcome("qwen3.5:4b", "correction", success=False)
    router.record_outcome("qwen2.5-coder:7b", "correction", success=True, tokens_per_sec=57.0)
    router.record_outcome("qwen3.5:9b", "correction", success=True, tokens_per_sec=43.0)

    ranked = router.rank_models("correction", ["qwen3.5:4b", "qwen2.5-coder:7b", "qwen3.5:9b"])
    assert ranked[0] in ("qwen2.5-coder:7b", "qwen3.5:9b")
    assert ranked[-1] == "qwen3.5:4b"

    nl = chr(10)
    app_file = tmp_path / "math_ops.py"
    app_file.write_text(f"def divide(a, b):{nl}    return a / b{nl}", encoding="utf-8")

    prompts_seen = []
    class FakeProvider:
        model = "qwen2.5-coder:7b"
        def __call__(self, rules, data):
            prompts_seen.append(data)
            if len(prompts_seen) == 1:
                patch = f"<<<<<<< SEARCH{nl}    return a / b{nl}======={nl}    return a // b{nl}>>>>>>> REPLACE"
            else:
                patch = f"<<<<<<< SEARCH{nl}    return a // b{nl}======={nl}    return 0 if b == 0 else a / b{nl}>>>>>>> REPLACE"
            return json.dumps({"patch": patch})

    def verify_fn(path):
        ns = {}
        exec(path.read_text(encoding="utf-8"), ns)
        try:
            if ns["divide"](10, 0) == 0 and ns["divide"](10, 2) == 5:
                return True, "OK"
            return False, "AssertionError: mauvais resultat"
        except ZeroDivisionError:
            return False, "ZeroDivisionError: division by zero"

    res = run_contract_heal(
        tmp_path, "math_ops.py", FakeProvider(),
        contract_prompt="Gere la division par zero",
        verify_fn=verify_fn,
        episode_store=episodes,
        bandit_router=router,
        role="correction",
    )
    assert res["verified"] is True
    recalled = episodes.recall_similar_fixes("ZeroDivisionError divide")
    assert len(recalled) == 1
    assert "0 if b == 0" in recalled[0]["validated_fix"]


def test_lot1_autonomous_local_hooks(tmp_path):
    from orchestrator import _episodic_context, _record_local_learning

    proj = tmp_path / "demo_proj"
    proj.mkdir()
    assert _episodic_context(proj, "KeyError framing_id") == ""

    _record_local_learning(
        proj,
        model_id="qwen2.5-coder:7b",
        role="developpement",
        success=True,
        tokens_per_sec=57.0,
        target_relpath="src/orchestrator.py",
        error_sig="KeyError: 'framing_id'",
        anti_pattern="run['framing_id']",
        validated_fix="run.get('framing_id')",
    )
    hints = _episodic_context(proj, "KeyError framing_id")
    assert "run.get('framing_id')" in hints
    assert "src/orchestrator.py" in hints


def test_night_mode_n1_n2_n3_autonomous_chaining(tmp_path):
    from agents import ADVANCED, Agent, AgentPool, AgentStatus
    from coordinator import Store
    from orchestrator import Orchestrator, next_ready_queued_runs

    class QuotaClaude(Agent):
        id = "claude"
        label = "Claude"
        local = False
        subscription = True
        def status(self):
            return AgentStatus("quota", "Forfait épuisé", "0%")

    class ReadyLocal(Agent):
        id = "ollama"
        label = "Ollama"
        local = True
        subscription = False
        models = ()
        advanced = False
        def status(self):
            return AgentStatus("ready", "Prêt", "Sans quota")

    (tmp_path / "settings.json").write_text('{"coordinator": "claude", "enabled": {"claude": true, "ollama": true}}', encoding="utf-8")
    pool = AgentPool(tmp_path / "settings.json", agents=[QuotaClaude(), ReadyLocal()])
    # Lot N2: fallback automatique vers Ollama local quand Claude est en quota
    choice, used_fb = pool.select_with_local_fallback(level=ADVANCED, write=True)
    assert used_fb is True
    assert choice is not None
    assert choice.agent.id == "ollama"

    # Lot N3: sonde de disponibilite sans appel API
    assert pool.cloud_quota_recovered() is False

    # Lot N1: enchainement de grappe dans Store/Orchestrator
    import subprocess
    from orchestrator import RunStore

    root = tmp_path / "demo_repo"
    root.mkdir()

    def git(*args):
        return subprocess.run(
            ["git", "-C", str(root),
             "-c", "user.name=Test",
             "-c", "user.email=test@example.invalid",
             *args],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    git("init", "-b", "developpement")
    (root / "demo.py").write_text("VALUE = 1", encoding="utf-8")
    git("add", "demo.py")
    git("commit", "-m", "Initial")

    store = Store(tmp_path / "coordinator.sqlite")
    runs = RunStore(tmp_path / "runs.sqlite")
    pid = store.add_project("Demo", str(root))

    orch = Orchestrator(
        store, runs, pool, tmp_path / "work"
    )

    def prepare(title, tools=None):
        payload = {field: [] for field in Store.FRAMING_FIELDS}
        payload.update(
            objective=title,
            lots=["Modifier demo.py"],
            acceptance=["Modification valide"],
        )
        fid = store.add_framing(pid, title, payload)
        store.decide_framing(fid, "approved", "Test", "ok")
        return orch.create(fid, root, tools=tools or {})

    r1 = prepare("Mission 1")
    r2 = prepare("Mission 2", {"apres": r1})

    assert next_ready_queued_runs(orch, pid) == [r1]

    runs.update_run(r1, state="suspended")
    assert next_ready_queued_runs(orch, pid) == []

    runs.update_run(r1, state="delivered")
    assert next_ready_queued_runs(orch, pid) == [r2]


def test_auto_checks_excludes_nested_enclosure_suites_only_on_self(tmp_path):
    from orchestrator import _adapt_pytest_for_enclosure

    ext_repo = tmp_path / "pc_opt"
    ext_repo.mkdir()
    cmd = ["python", "-m", "pytest", "-q"]
    assert _adapt_pytest_for_enclosure(ext_repo, cmd, enclosed=True) == cmd

    self_repo = tmp_path / "ai_coord"
    (self_repo / "src" / "security").mkdir(parents=True)
    (self_repo / "src" / "security" / "enclosure.py").write_text("# mxc", encoding="utf-8")
    (self_repo / "tests").mkdir()
    for name in ("test_enclosure.py", "test_reliability.py", "test_selection.py", "test_mxc.py"):
        (self_repo / "tests" / name).write_text("def test_ok(): pass", encoding="utf-8")

    adapted = _adapt_pytest_for_enclosure(self_repo, cmd, enclosed=True)
    assert "--ignore=tests/test_enclosure.py" in adapted
    assert "--ignore=tests/test_reliability.py" in adapted
    assert "--ignore=tests/test_selection.py" in adapted
    assert "--ignore=tests/test_mxc.py" in adapted

    assert _adapt_pytest_for_enclosure(self_repo, cmd, enclosed=False) == cmd


def test_local_ollama_search_replace_writer(tmp_path):
    from agents import OllamaAgent
    from orchestrator import _apply_local_search_replace

    assert OllamaAgent.can_write is True
    target = tmp_path / "src" / "demo.py"
    target.parent.mkdir(parents=True)
    target.write_text("def compute(x):\n    return x + 1\n", encoding="utf-8")

    reply = (
        "Voici la correction :\n"
        "Fichier: src/demo.py\n"
        "<<<<<<< SEARCH\n"
        "    return x + 1\n"
        "=======\n"
        "    return x * 2\n"
        ">>>>>>> REPLACE\n"
    )
    patched = _apply_local_search_replace(tmp_path, reply)
    assert patched == ["src/demo.py"]
    assert "return x * 2" in target.read_text(encoding="utf-8")


def test_compact_prompt_for_local_vram(tmp_path):
    from orchestrator import _compact_prompt_for_local

    big_file = tmp_path / "src" / "huge.py"
    big_file.parent.mkdir(parents=True)
    big_file.write_text("\n".join(f"x_{i} = {i}" for i in range(1, 500)), encoding="utf-8")

    huge_prompt = "Corrige src/huge.py:250-255\n\n" + ("blabla " * 5000)
    compacted = _compact_prompt_for_local(tmp_path, huge_prompt, max_chars=4000)
    assert len(compacted) <= 4000
    assert "x_250 = 250" in compacted
