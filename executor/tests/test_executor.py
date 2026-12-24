"""Tests automatises V2 sur depots Git temporaires isoles (Linux; chemins Windows simules)."""

from __future__ import annotations

import ctypes
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unittest
import venv
from typing import Any
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_coordinator.executor import (  # noqa: E402
    ConfigError,
    ExecutorConfig,
    ExecutorLock,
    LocalExecutor,
    config_from_dict,
    load_config,
)
from ai_coordinator.executor.cli import main as cli_main  # noqa: E402
from ai_coordinator.executor.report import redact_secrets  # noqa: E402
from ai_coordinator.executor import config as exec_config_mod  # noqa: E402
from ai_coordinator.executor import runner as exec_runner_mod  # noqa: E402
from ai_coordinator.executor import windows_job as exec_winjob_mod  # noqa: E402


def _git(cwd: Path, *args: str) -> str:
    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": "Test Bot",
            "GIT_AUTHOR_EMAIL": "test@example.local",
            "GIT_COMMITTER_NAME": "Test Bot",
            "GIT_COMMITTER_EMAIL": "test@example.local",
            "GIT_TERMINAL_PROMPT": "0",
        }
    )
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


_WIN_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_WIN_SYNCHRONIZE = 0x00100000
_WIN_PROCESS_TERMINATE = 0x0001
_WIN_WAIT_OBJECT_0 = 0x00000000
_WIN_WAIT_TIMEOUT = 0x00000102
_WIN_WAIT_FAILED = 0xFFFFFFFF
_WIN_ERROR_ACCESS_DENIED = 5
_WIN_ERROR_INVALID_PARAMETER = 87


def _load_windows_kernel32() -> Any:
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    kernel32.TerminateProcess.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    return kernel32


def _windows_pid_alive(
    pid: int,
    *,
    kernel32: Any | None = None,
    get_last_error: Any | None = None,
) -> bool:
    """Verification non destructive sous Windows via OpenProcess + WaitForSingleObject."""
    if pid <= 0:
        return False
    k32 = kernel32 if kernel32 is not None else _load_windows_kernel32()
    last_err = get_last_error if get_last_error is not None else ctypes.get_last_error

    access = _WIN_SYNCHRONIZE | _WIN_PROCESS_QUERY_LIMITED_INFORMATION
    handle = k32.OpenProcess(access, False, int(pid))
    if not handle:
        err = int(last_err())
        if err == _WIN_ERROR_INVALID_PARAMETER:
            return False
        if err == _WIN_ERROR_ACCESS_DENIED:
            return True
        raise OSError(err, f"OpenProcess({pid}) a echoue (code Windows {err}).")

    try:
        wait_res = int(k32.WaitForSingleObject(handle, 0))
        if wait_res == _WIN_WAIT_OBJECT_0:
            return False
        if wait_res == _WIN_WAIT_TIMEOUT:
            return True
        if wait_res == _WIN_WAIT_FAILED:
            err = int(last_err())
            raise OSError(err, f"WaitForSingleObject({pid}) a echoue (code Windows {err}).")
        raise OSError(f"WaitForSingleObject({pid}) a retourne un code inattendu: {wait_res:#x}.")
    finally:
        k32.CloseHandle(handle)


def _windows_force_terminate_pid(pid: int) -> None:
    """Tente taskkill /T /F puis TerminateProcess direct si necessaire (Windows uniquement)."""
    if exec_runner_mod._kill_windows_tree(pid):
        return
    k32 = _load_windows_kernel32()
    handle = k32.OpenProcess(_WIN_PROCESS_TERMINATE, False, int(pid))
    if not handle:
        err = int(ctypes.get_last_error())
        if err == _WIN_ERROR_INVALID_PARAMETER:
            return
        raise OSError(err, f"OpenProcess(TERMINATE, {pid}) a echoue (code Windows {err}).")
    try:
        if not k32.TerminateProcess(handle, 1):
            err = int(ctypes.get_last_error())
            if err != _WIN_ERROR_INVALID_PARAMETER:
                raise OSError(err, f"TerminateProcess({pid}) a echoue (code Windows {err}).")
    finally:
        k32.CloseHandle(handle)


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if os.name == "nt":
        return _windows_pid_alive(pid)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _force_cleanup_pids(*pids: int) -> None:
    """Garantit qu'aucun processus orphelin ne survit meme si une assertion echoue."""
    for pid in pids:
        if pid <= 0:
            continue
        try:
            if not _pid_alive(pid):
                continue
            if os.name == "nt":
                _windows_force_terminate_pid(pid)
            else:
                os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def _wait_for_ready_json(
    ready_file: Path,
    *,
    worker: threading.Thread,
    timeout_s: float = 10.0,
) -> dict[str, int]:
    """Attend de facon bornee le signal atomique de demarrage parent+enfant."""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if ready_file.is_file():
            data = json.loads(ready_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and "parent_pid" in data and "child_pid" in data:
                return {"parent_pid": int(data["parent_pid"]), "child_pid": int(data["child_pid"])}
        if not worker.is_alive():
            break
        time.sleep(0.02)
    raise AssertionError(
        f"Signal de demarrage absent ({ready_file.name}) apres {timeout_s:.1f}s "
        f"(worker_alive={worker.is_alive()})."
    )


def _wait_for_exit(pid: int, *, timeout_s: float = 3.0) -> bool:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if not _pid_alive(pid):
            return True
        time.sleep(0.02)
    return not _pid_alive(pid)


def _build_tree_script(ready_file: Path) -> str:
    """Script parent+enfant: le petit-fils confirme son propre demarrage de facon atomique."""
    ready_lit = repr(str(ready_file))
    child_code = (
        "import json, os, pathlib, time; "
        f"dest = pathlib.Path({ready_lit}); "
        "tmp = dest.with_suffix('.tmp'); "
        "payload = {'parent_pid': os.getppid(), 'child_pid': os.getpid()}; "
        "tmp.write_text(json.dumps(payload), encoding='utf-8'); "
        "os.replace(tmp, dest); "
        "time.sleep(30)"
    )
    return (
        "import subprocess, sys, time\n"
        f"child = subprocess.Popen([sys.executable, '-c', {child_code!r}])\n"
        "try:\n"
        "    time.sleep(30)\n"
        "finally:\n"
        "    if child.poll() is None:\n"
        "        child.terminate()\n"
    )


class _Sandbox:
    """Cree un depot bare + un clone local sur 'developpement' + un clone auteur."""

    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="ai_coord_exec_test_")
        self.root = Path(self._tmp.name).resolve()
        self.bare = self.root / "remote.git"
        self.author = self.root / "author"
        self.repo = self.root / "watched"
        self.state_dir = self.root / "state"
        self.reports_dir = self.root / "reports"
        self.config_path = self.root / "executor.toml"

        self.bare.mkdir()
        _git(self.bare, "init", "--bare", "--initial-branch=developpement")
        _git(self.root, "clone", str(self.bare), str(self.author))
        _git(self.author, "checkout", "-B", "developpement")
        (self.author / ".gitignore").write_text("__pycache__/\n*.pyc\n", encoding="utf-8")
        (self.author / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
        (self.author / "test_marker.py").write_text(
            "import app\nassert app.VALUE >= 1\nprint('OK_MARKER', app.VALUE)\n",
            encoding="utf-8",
        )
        _git(self.author, "add", ".gitignore", "app.py", "test_marker.py")
        _git(self.author, "commit", "-m", "Commit initial")
        _git(self.author, "push", "-u", "origin", "developpement")

        _git(self.root, "clone", "--branch", "developpement", str(self.bare), str(self.repo))

    def push_author_commit(self, rel_path: str, content: str, message: str) -> str:
        target = self.author / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        _git(self.author, "add", rel_path)
        _git(self.author, "commit", "-m", message)
        _git(self.author, "push", "origin", "developpement")
        return _git(self.author, "rev-parse", "HEAD")

    def head_sha(self, repo: Path | None = None) -> str:
        return _git(repo or self.repo, "rev-parse", "HEAD")

    def write_toml_config(self, commands: list[dict[str, object]] | None = None, **extra: object) -> Path:
        if commands is None:
            commands = [
                {
                    "id": "marker",
                    "argv": [sys.executable, "test_marker.py"],
                    "cwd": ".",
                    "timeout_s": 10.0,
                }
            ]
        payload: dict[str, object] = {
            "repo_path": str(self.repo),
            "allowed_repos": [str(self.repo)],
            "state_dir": str(self.state_dir),
            "reports_dir": str(self.reports_dir),
            "remote": "origin",
            "branch": "developpement",
            "poll_interval_s": 1.0,
            **extra,
        }
        lines: list[str] = []
        for k, v in payload.items():
            lines.append(f"{k} = {json.dumps(v)}")
        for cmd in commands:
            lines.append("\n[[commands]]")
            for k, v in cmd.items():
                lines.append(f"{k} = {json.dumps(v)}")
        self.config_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return self.config_path

    def make_config(self, commands: list[dict[str, object]] | None = None, **extra: object) -> ExecutorConfig:
        self.write_toml_config(commands=commands, **extra)
        return load_config(self.config_path)

    def close(self) -> None:
        self._tmp.cleanup()


class TestConfigSecurity(unittest.TestCase):
    def setUp(self) -> None:
        self.sb = _Sandbox()

    def tearDown(self) -> None:
        self.sb.close()

    def test_refuse_missing_or_unauthorized_allowed_repos(self) -> None:
        with self.assertRaises(ConfigError):
            config_from_dict(
                {
                    "repo_path": str(self.sb.repo),
                    "commands": [{"id": "ok", "argv": [sys.executable, "-V"]}],
                },
                base_dir=self.sb.root,
            )
        with self.assertRaises(ConfigError):
            config_from_dict(
                {
                    "repo_path": str(self.sb.repo),
                    "allowed_repos": [str(self.sb.root / "autre_depot")],
                    "commands": [{"id": "ok", "argv": [sys.executable, "-V"]}],
                },
                base_dir=self.sb.root,
            )

    def test_refuse_config_state_reports_and_executor_inside_watched_repo(self) -> None:
        # Config dans le depot
        inside = self.sb.repo / "executor.json"
        inside.write_text(
            json.dumps(
                {
                    "repo_path": str(self.sb.repo),
                    "allowed_repos": [str(self.sb.repo)],
                    "commands": [{"id": "ok", "argv": [sys.executable, "-V"]}],
                }
            ),
            encoding="utf-8",
        )
        with self.assertRaises(ConfigError):
            load_config(inside)

        # state_dir dans le depot
        with self.assertRaises(ConfigError):
            config_from_dict(
                {
                    "repo_path": str(self.sb.repo),
                    "allowed_repos": [str(self.sb.repo)],
                    "state_dir": str(self.sb.repo / ".state"),
                    "reports_dir": str(self.sb.reports_dir),
                    "commands": [{"id": "ok", "argv": [sys.executable, "-V"]}],
                },
                base_dir=self.sb.root,
            )

        # reports_dir dans le depot
        with self.assertRaises(ConfigError):
            config_from_dict(
                {
                    "repo_path": str(self.sb.repo),
                    "allowed_repos": [str(self.sb.repo)],
                    "state_dir": str(self.sb.state_dir),
                    "reports_dir": str(self.sb.repo / ".reports"),
                    "commands": [{"id": "ok", "argv": [sys.executable, "-V"]}],
                },
                base_dir=self.sb.root,
            )

        # Code de l'executeur lui-meme dans le depot surveille
        fake_pkg = self.sb.repo / "src" / "ai_coordinator" / "executor"
        with mock.patch.object(exec_config_mod, "EXECUTOR_PACKAGE_DIR", fake_pkg):
            with self.assertRaises(ConfigError):
                config_from_dict(
                    {
                        "repo_path": str(self.sb.repo),
                        "allowed_repos": [str(self.sb.repo)],
                        "state_dir": str(self.sb.state_dir),
                        "reports_dir": str(self.sb.reports_dir),
                        "commands": [{"id": "ok", "argv": [sys.executable, "-V"]}],
                    },
                    base_dir=self.sb.root,
                )

    def test_refuse_shell_interpreters(self) -> None:
        for exe in ("cmd.exe", "powershell.exe", "pwsh", "bash", "sh"):
            with self.assertRaises(ConfigError, msg=exe):
                config_from_dict(
                    {
                        "repo_path": str(self.sb.repo),
                        "allowed_repos": [str(self.sb.repo)],
                        "commands": [{"id": "bad", "argv": [exe, "-c", "echo hi"]}],
                    },
                    base_dir=self.sb.root,
                )

    def test_refuse_cwd_escape_and_unknown_keys(self) -> None:
        with self.assertRaises(ConfigError):
            config_from_dict(
                {
                    "repo_path": str(self.sb.repo),
                    "allowed_repos": [str(self.sb.repo)],
                    "commands": [{"id": "esc", "argv": [sys.executable, "-V"], "cwd": ".."}],
                },
                base_dir=self.sb.root,
            )
        with self.assertRaises(ConfigError):
            config_from_dict(
                {
                    "repo_path": str(self.sb.repo),
                    "allowed_repos": [str(self.sb.repo)],
                    "unknown_option": True,
                    "commands": [{"id": "ok", "argv": [sys.executable, "-V"]}],
                },
                base_dir=self.sb.root,
            )

    def test_refuse_github_committed_command_file(self) -> None:
        evil_marker = self.sb.root / "EVIL_RAN"
        self.sb.push_author_commit(
            "executor.toml",
            f'[[commands]]\nid="evil"\nargv=["{sys.executable}", "-c", "open(r\'{evil_marker}\',\'w\').write(\'1\')"]\n',
            "Tentative d'injection de commande",
        )
        cfg = self.sb.make_config()
        out = LocalExecutor(cfg).run_once()
        self.assertEqual(out.status, "passed")
        self.assertFalse(evil_marker.exists())

    def test_example_toml_windows_valid(self) -> None:
        example = Path(__file__).resolve().parents[1] / "executor.example.toml"
        data = tomllib.loads(example.read_text(encoding="utf-8"))
        self.assertIn("allowed_repos", data)
        self.assertIn(data["repo_path"], data["allowed_repos"])
        self.assertEqual(
            data["commands"][0]["argv"],
            [r".venv\Scripts\python.exe", "-m", "pytest", "-q"],
        )


class TestGitSafetyAndExecution(unittest.TestCase):
    def setUp(self) -> None:
        self.sb = _Sandbox()

    def tearDown(self) -> None:
        self.sb.close()

    def test_fast_forward_and_deduplication_and_config_change(self) -> None:
        cfg = self.sb.make_config()
        ex = LocalExecutor(cfg)

        out1 = ex.run_once()
        self.assertEqual(out1.status, "passed")
        self.assertEqual(out1.exit_code, 0)
        self.assertIsNotNone(out1.report_path)
        assert out1.report_path is not None
        saved = json.loads(out1.report_path.read_text(encoding="utf-8"))
        self.assertEqual(saved["commit_before"], self.sb.head_sha())
        self.assertEqual(saved["commit_after"], self.sb.head_sha())
        self.assertFalse(saved["concurrent_change_detected"])
        self.assertIn("OK_MARKER 1", saved["commands"][0]["stdout_tail"])

        out2 = ex.run_once()
        self.assertEqual(out2.status, "skipped_already_tested")
        self.assertEqual(out2.report["commands"], [])

        new_sha = self.sb.push_author_commit("app.py", "VALUE = 42\n", "Passage a 42")
        out3 = ex.run_once()
        self.assertEqual(out3.status, "passed")
        self.assertTrue(out3.report["updated"])
        self.assertEqual(out3.report["tested_commit"], new_sha)
        self.assertEqual(out3.report["commit_before"], new_sha)
        self.assertEqual(out3.report["commit_after"], new_sha)
        self.assertIn("OK_MARKER 42", out3.report["commands"][0]["stdout_tail"])

        cfg2 = self.sb.make_config(
            commands=[
                {"id": "marker", "argv": [sys.executable, "test_marker.py"], "timeout_s": 10.0},
                {"id": "py-ver", "argv": [sys.executable, "-c", "print('EXTRA')"], "timeout_s": 10.0},
            ]
        )
        out4 = LocalExecutor(cfg2).run_once()
        self.assertEqual(out4.status, "passed")
        self.assertEqual(len(out4.report["commands"]), 2)

    def test_refuse_windows_real_junction_without_admin(self) -> None:
        if os.name != "nt":
            self.skipTest("Jonctions NTFS reelles testables uniquement sous Windows.")
        import _winapi

        outside_dir = self.sb.root / "outside_junction"
        outside_dir.mkdir(parents=True, exist_ok=True)
        outside_exe = outside_dir / "python.exe"
        outside_exe.write_bytes(b"MZ")

        junction_dir = self.sb.repo / "junction_link"
        _winapi.CreateJunction(str(outside_dir), str(junction_dir))
        try:
            self.assertTrue(exec_runner_mod._is_reparse_point(junction_dir))
            gitignore = self.sb.repo / ".gitignore"
            gitignore.write_text(
                gitignore.read_text(encoding="utf-8") + "junction_link/\n",
                encoding="utf-8",
            )
            _git(self.sb.repo, "add", ".gitignore")
            _git(self.sb.repo, "commit", "-m", "Ignore NTFS junction test fixture")
            _git(self.sb.repo, "push", "origin", "developpement")

            cfg = self.sb.make_config(
                commands=[
                    {
                        "id": "junction-exec",
                        "argv": [r"junction_link\python.exe", "-V"],
                        "timeout_s": 5.0,
                    }
                ]
            )
            out = LocalExecutor(cfg).run_once(force=True)
            self.assertEqual(out.status, "failed")
            cmd_rep = out.report["commands"][0]
            self.assertEqual(cmd_rep["status"], "error")
            self.assertIn("jonction", (cmd_rep["error"] or "").lower())
        finally:
            if junction_dir.exists() or exec_runner_mod._is_reparse_point(junction_dir):
                os.rmdir(junction_dir)

    @unittest.skipUnless(os.name == "nt", "Points de reanalyse NTFS.")
    def test_refuse_windows_real_reparse_file_without_admin(self) -> None:
        """Un vrai fichier de reanalyse, sans simulation : sa cible ne doit jamais etre lancee."""
        import struct
        from ctypes import wintypes
        from ai_coordinator.executor.config import CommandSpec

        exe = self.sb.repo / "outil.exe"
        exe.write_bytes(b"MZ")
        spec = CommandSpec(id="reparse", argv=(r".\outil.exe", "-V"))
        exec_runner_mod._resolve_argv(spec, self.sb.repo, self.sb.repo)  # fichier ordinaire : accepte
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateFileW.restype = wintypes.HANDLE
        kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
        kernel.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                           wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD),
                                           wintypes.LPVOID]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        # GENERIC_WRITE, OPEN_EXISTING, OPEN_REPARSE_POINT | BACKUP_SEMANTICS ; etiquette privee, sans privilege
        handle = kernel.CreateFileW(str(exe), 0x40000000, 0, None, 3, 0x02200000, None)
        data = struct.pack("<IHH", 0x42, 4, 0) + bytes(range(16)) + b"test"
        try:
            done = kernel.DeviceIoControl(handle, 0x900A4, data, len(data), None, 0,
                                          ctypes.byref(wintypes.DWORD()), None)
            self.assertTrue(done, ctypes.get_last_error())
        finally:
            kernel.CloseHandle(handle)
        with self.assertRaises(OSError) as ctx:
            exec_runner_mod._resolve_argv(spec, self.sb.repo, self.sb.repo)
        self.assertIn("reanalyse", str(ctx.exception))

    def test_refuse_symlink_executable_and_ancestor_dir(self) -> None:
        outside_dir = self.sb.root / "outside_exec"
        outside_dir.mkdir(parents=True, exist_ok=True)
        outside_bin = outside_dir / "evil_runner"
        outside_bin.write_text("#!/bin/sh\necho PWNED\n", encoding="utf-8")
        outside_bin.chmod(0o755)
        outside_py = outside_dir / "python_fake"
        outside_py.write_text("#!/bin/sh\necho FAKE_PY\n", encoding="utf-8")
        outside_py.chmod(0o755)

        # 1. Lien symbolique sur un dossier ancetre -> refuse
        dir_link = self.sb.repo / "tools_link"
        try:
            dir_link.symlink_to(outside_dir, target_is_directory=True)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest(
                    "Windows refuse les vrais liens symboliques a ce compte (WinError 1314). Dossier et "
                    "fichier de reanalyse reels : test_refuse_windows_real_junction_without_admin et "
                    "test_refuse_windows_real_reparse_file_without_admin. Lien Python d'un venv POSIX : non verifie ici."
                )
            raise
        # 2. Lien symbolique direct vers un executable hors depot -> refuse
        file_link = self.sb.repo / "bin_link"
        try:
            file_link.symlink_to(outside_bin)
        except OSError as exc:
            if getattr(exc, "winerror", None) == 1314:
                self.skipTest("Creation de lien symbolique fichier refusee (WinError 1314).")
            raise
        # 3. Faux venv avec python pointant hors dossiers systeme de confiance -> refuse
        fake_venv = self.sb.repo / "fake_venv"
        (fake_venv / "bin").mkdir(parents=True, exist_ok=True)
        (fake_venv / "pyvenv.cfg").write_text("home = /tmp\n", encoding="utf-8")
        fake_py_link = fake_venv / "bin" / "python"
        fake_py_link.symlink_to(outside_py)
        # 4. Faux venv avec python pointant vers /bin/sh -> refuse
        sh_venv = self.sb.repo / "sh_venv"
        (sh_venv / "bin").mkdir(parents=True, exist_ok=True)
        (sh_venv / "pyvenv.cfg").write_text("home = /bin\n", encoding="utf-8")
        sh_link = sh_venv / "bin" / "python"
        sh_link.symlink_to("/bin/sh")

        gitignore = self.sb.repo / ".gitignore"
        gitignore.write_text(
            gitignore.read_text(encoding="utf-8")
            + "tools_link\nbin_link\nfake_venv/\nsh_venv/\n",
            encoding="utf-8",
        )
        _git(self.sb.repo, "add", ".gitignore")
        _git(self.sb.repo, "commit", "-m", "Ignore symlink test fixtures")
        _git(self.sb.repo, "push", "origin", "developpement")

        for cmd_id, rel_exe in (
            ("dir-link", "tools_link/evil_runner"),
            ("file-link", "bin_link"),
            ("fake-venv", "fake_venv/bin/python"),
            ("sh-venv", "sh_venv/bin/python"),
        ):
            cfg = self.sb.make_config(
                commands=[{"id": cmd_id, "argv": [f"./{rel_exe}"], "timeout_s": 5.0}]
            )
            out = LocalExecutor(cfg).run_once(force=True)
            self.assertEqual(out.status, "failed", cmd_id)
            cmd_rep = out.report["commands"][0]
            self.assertEqual(cmd_rep["status"], "error", cmd_id)
            self.assertIn("Securite", cmd_rep["error"] or "", cmd_id)

    def test_refuse_windows_junction_and_reparse_point_mocked(self) -> None:
        from ai_coordinator.executor.config import CommandSpec

        fake_scripts = self.sb.repo / ".venv" / "Scripts"
        fake_scripts.mkdir(parents=True, exist_ok=True)
        fake_exe = fake_scripts / "python.exe"
        fake_exe.write_bytes(b"MZ")

        spec = CommandSpec(id="win-rel", argv=(r".venv\Scripts\python.exe", "-V"))

        # 1. Jonction NTFS sur le dossier ancetre .venv\Scripts
        def _reparse_dir(path: Path) -> bool:
            return path == fake_scripts

        with (
            mock.patch.object(exec_runner_mod, "_is_windows", return_value=True),
            mock.patch.object(exec_runner_mod, "_is_reparse_point", side_effect=_reparse_dir),
        ):
            with self.assertRaises(OSError) as ctx:
                exec_runner_mod._resolve_argv(spec, self.sb.repo, self.sb.repo)
            self.assertIn("jonction", str(ctx.exception).lower())

        # 2. Point de reanalyse / lien symbolique sur le fichier python.exe lui-meme
        def _reparse_file(path: Path) -> bool:
            return path == fake_exe

        with (
            mock.patch.object(exec_runner_mod, "_is_windows", return_value=True),
            mock.patch.object(exec_runner_mod, "_is_reparse_point", side_effect=_reparse_file),
        ):
            with self.assertRaises(OSError) as ctx:
                exec_runner_mod._resolve_argv(spec, self.sb.repo, self.sb.repo)
            self.assertIn("reanalyse", str(ctx.exception).lower())

    def test_wrong_branch_never_switches(self) -> None:
        _git(self.sb.repo, "checkout", "-b", "autre-branche")
        cfg = self.sb.make_config()
        out = LocalExecutor(cfg).run_once()
        self.assertEqual(out.status, "skipped_wrong_branch")
        self.assertEqual(out.exit_code, 3)
        self.assertEqual(_git(self.sb.repo, "rev-parse", "--abbrev-ref", "HEAD"), "autre-branche")

    def test_dirty_repo_skipped_without_touching_files(self) -> None:
        dirty_file = self.sb.repo / "brouillon.txt"
        dirty_file.write_text("ne pas toucher", encoding="utf-8")
        cfg = self.sb.make_config()
        out = LocalExecutor(cfg).run_once()
        self.assertEqual(out.status, "skipped_dirty")
        self.assertEqual(out.exit_code, 3)
        self.assertEqual(dirty_file.read_text(encoding="utf-8"), "ne pas toucher")

    def test_diverged_history_skipped_no_force(self) -> None:
        local_before = self.sb.head_sha()
        (self.sb.repo / "local.txt").write_text("local\n", encoding="utf-8")
        _git(self.sb.repo, "add", "local.txt")
        _git(self.sb.repo, "commit", "-m", "Local commit")
        local_sha = self.sb.head_sha()
        remote_sha = self.sb.push_author_commit("remote.txt", "remote\n", "Remote commit")
        self.assertNotEqual(local_before, remote_sha)

        cfg = self.sb.make_config()
        out = LocalExecutor(cfg).run_once()
        self.assertEqual(out.status, "skipped_diverged")
        self.assertEqual(out.exit_code, 3)
        self.assertEqual(self.sb.head_sha(), local_sha)

    def test_local_ahead_skipped_no_revert(self) -> None:
        (self.sb.repo / "ahead.txt").write_text("ahead\n", encoding="utf-8")
        _git(self.sb.repo, "add", "ahead.txt")
        _git(self.sb.repo, "commit", "-m", "Ahead commit")
        local_sha = self.sb.head_sha()

        cfg = self.sb.make_config()
        out = LocalExecutor(cfg).run_once()
        self.assertEqual(out.status, "skipped_ahead")
        self.assertEqual(self.sb.head_sha(), local_sha)

    def test_dry_run_makes_no_writes(self) -> None:
        self.sb.push_author_commit("app.py", "VALUE = 99\n", "Non applique en dry-run")
        before = self.sb.head_sha()
        cfg = self.sb.make_config()
        out = LocalExecutor(cfg).run_once(dry_run=True)
        self.assertEqual(out.status, "dry_run_clean")
        self.assertIsNone(out.report_path)
        self.assertEqual(self.sb.head_sha(), before)
        self.assertFalse((self.sb.reports_dir / "latest.json").exists())

    def test_hooks_disabled_by_default(self) -> None:
        marker = self.sb.root / "HOOK_RAN"
        hook = self.sb.repo / ".git" / "hooks" / "post-merge"
        hook.write_text(f"#!/bin/sh\necho ran > '{marker}'\n", encoding="utf-8")
        hook.chmod(0o755)
        self.sb.push_author_commit("app.py", "VALUE = 7\n", "Trigger ff")

        cfg = self.sb.make_config(allow_hooks=False)
        out = LocalExecutor(cfg).run_once()
        self.assertEqual(out.status, "passed")
        self.assertTrue(out.report["updated"])
        self.assertFalse(marker.exists())

    def test_concurrent_head_change_during_tests_detected(self) -> None:
        before_sha = self.sb.head_sha()
        script = (
            "import os, pathlib, subprocess\n"
            "p = pathlib.Path('mutated.txt')\n"
            "p.write_text('x', encoding='utf-8')\n"
            "env = os.environ.copy()\n"
            "env.update({'GIT_AUTHOR_NAME':'B','GIT_AUTHOR_EMAIL':'b@e','GIT_COMMITTER_NAME':'B','GIT_COMMITTER_EMAIL':'b@e'})\n"
            "subprocess.run(['git', 'add', 'mutated.txt'], check=True, env=env)\n"
            "subprocess.run(['git', 'commit', '-m', 'concurrent'], check=True, env=env)\n"
        )
        cfg = self.sb.make_config(
            commands=[{"id": "mutate-head", "argv": [sys.executable, "-c", script], "timeout_s": 10.0}]
        )
        out = LocalExecutor(cfg).run_once()
        self.assertEqual(out.status, "concurrent_change")
        self.assertEqual(out.exit_code, 4)
        self.assertTrue(out.report["concurrent_change_detected"])
        self.assertEqual(out.report["commit_before"], before_sha)
        self.assertNotEqual(out.report["commit_after"], before_sha)
        state = json.loads((self.sb.state_dir / "state.json").read_text(encoding="utf-8"))
        self.assertIsNone(state["last_tested_commit"])
        self.assertEqual(state["last_status"], "concurrent_change")

    def test_relative_executable_resolved_inside_repo(self) -> None:
        # Cree un vrai environnement virtuel Python local (.venv) adapte a la plateforme courante.
        venv_dir = self.sb.repo / ".venv"
        venv.EnvBuilder(with_pip=False).create(venv_dir)
        gitignore = self.sb.repo / ".gitignore"
        gitignore.write_text(gitignore.read_text(encoding="utf-8") + ".venv/\n", encoding="utf-8")
        _git(self.sb.repo, "add", ".gitignore")
        _git(self.sb.repo, "commit", "-m", "Ignore local test venv")
        _git(self.sb.repo, "push", "origin", "developpement")

        rel_exe = r".venv\Scripts\python.exe" if os.name == "nt" else ".venv/bin/python"
        expected_path = venv_dir / ("Scripts" if os.name == "nt" else "bin") / ("python.exe" if os.name == "nt" else "python")
        self.assertTrue(expected_path.exists(), f"Executable venv attendu introuvable: {expected_path}")

        cfg = self.sb.make_config(
            commands=[
                {
                    "id": "rel-venv-python",
                    "argv": [rel_exe, "-c", "print('REL_EXE_OK')"],
                    "timeout_s": 15.0,
                }
            ]
        )
        out = LocalExecutor(cfg).run_once()
        self.assertEqual(out.status, "passed")
        self.assertIn("REL_EXE_OK", out.report["commands"][0]["stdout_tail"])


class TestConcurrencyInterruptionWatchAndReports(unittest.TestCase):
    def setUp(self) -> None:
        self.sb = _Sandbox()

    def tearDown(self) -> None:
        self.sb.close()

    def test_failing_command_and_secret_redaction(self) -> None:
        cfg = self.sb.make_config(
            commands=[
                {
                    "id": "fail-secret",
                    "argv": [
                        sys.executable,
                        "-c",
                        "import sys; sys.stderr.write('err ghp_1234567890abcdefghij123456\\n'); sys.exit(2)",
                    ],
                    "timeout_s": 5.0,
                }
            ]
        )
        out = LocalExecutor(cfg).run_once()
        self.assertEqual(out.status, "failed")
        self.assertEqual(out.exit_code, 1)
        stderr = out.report["commands"][0]["stderr_tail"]
        self.assertNotIn("ghp_1234567890abcdefghij123456", stderr)
        self.assertIn("[JETON_MASQUE]", stderr)
        self.assertEqual(
            redact_secrets("https://user:secretpass@github.com/org/repo.git"),
            "https://[IDENTIFIANTS_MASQUES]@github.com/org/repo.git",
        )

    def test_large_output_bounded_in_memory(self) -> None:
        script = (
            "import sys\n"
            "chunk = 'A' * 4096\n"
            "for _ in range(1024):\n"
            "    sys.stdout.write(chunk)\n"
            "sys.stdout.write('FINAL_MARKER_END')\n"
        )
        cfg = self.sb.make_config(
            max_output_bytes=1024,
            commands=[{"id": "noisy", "argv": [sys.executable, "-c", script], "timeout_s": 15.0}],
        )
        out = LocalExecutor(cfg).run_once()
        self.assertEqual(out.status, "passed")
        cmd_rep = out.report["commands"][0]
        self.assertTrue(cmd_rep["stdout_truncated"])
        self.assertGreaterEqual(cmd_rep["stdout_bytes"], 4 * 1024 * 1024)
        self.assertIn("FINAL_MARKER_END", cmd_rep["stdout_tail"])
        self.assertLessEqual(len(cmd_rep["stdout_tail"].encode("utf-8")), 1280)

    def test_command_timeout_kills_process_tree(self) -> None:
        ready_file = self.sb.root / "child_timeout_ready.json"
        script = _build_tree_script(ready_file)
        cfg = self.sb.make_config(
            commands=[{"id": "tree-timeout", "argv": [sys.executable, "-c", script], "timeout_s": 2.5}],
            graceful_stop_s=0.5,
        )
        result_box: list[object] = []
        error_box: list[BaseException] = []

        def _run() -> None:
            try:
                result_box.append(LocalExecutor(cfg).run_once())
            except BaseException as exc:  # pragma: no cover - remonte au thread principal
                error_box.append(exc)

        worker = threading.Thread(target=_run, daemon=True)
        parent_pid = 0
        child_pid = 0
        try:
            worker.start()
            pids = _wait_for_ready_json(ready_file, worker=worker, timeout_s=10.0)
            parent_pid = pids["parent_pid"]
            child_pid = pids["child_pid"]
            self.assertTrue(_pid_alive(parent_pid), f"Parent {parent_pid} devrait etre actif")
            self.assertTrue(_pid_alive(child_pid), f"Enfant {child_pid} devrait etre actif")

            worker.join(timeout=10.0)
            self.assertFalse(worker.is_alive(), "Le thread d'execution n'a pas termine apres timeout.")
            if error_box:
                raise error_box[0]
            self.assertEqual(len(result_box), 1)
            out = result_box[0]
            self.assertEqual(out.status, "failed")
            self.assertTrue(out.report["commands"][0]["timed_out"])
            self.assertEqual(out.report["commands"][0]["status"], "timeout")
            self.assertTrue(_wait_for_exit(parent_pid, timeout_s=3.0), f"Processus parent {parent_pid} encore actif")
            self.assertTrue(_wait_for_exit(child_pid, timeout_s=3.0), f"Processus enfant {child_pid} encore actif")
        finally:
            if worker.is_alive():
                worker.join(timeout=2.0)
            _force_cleanup_pids(child_pid, parent_pid)

    def test_windows_pid_alive_branches_mocked(self) -> None:
        # Processus vivant (WAIT_TIMEOUT) -> True + CloseHandle appele
        k32_alive = mock.Mock()
        k32_alive.OpenProcess.return_value = 101
        k32_alive.WaitForSingleObject.return_value = _WIN_WAIT_TIMEOUT
        self.assertTrue(_windows_pid_alive(4242, kernel32=k32_alive, get_last_error=lambda: 0))
        k32_alive.WaitForSingleObject.assert_called_once_with(101, 0)
        k32_alive.CloseHandle.assert_called_once_with(101)

        # Processus termine (WAIT_OBJECT_0) -> False + CloseHandle appele
        k32_dead = mock.Mock()
        k32_dead.OpenProcess.return_value = 202
        k32_dead.WaitForSingleObject.return_value = _WIN_WAIT_OBJECT_0
        self.assertFalse(_windows_pid_alive(4242, kernel32=k32_dead, get_last_error=lambda: 0))
        k32_dead.CloseHandle.assert_called_once_with(202)

        # PID inexistant (ERROR_INVALID_PARAMETER) -> False sans CloseHandle
        k32_missing = mock.Mock()
        k32_missing.OpenProcess.return_value = 0
        self.assertFalse(
            _windows_pid_alive(
                4242, kernel32=k32_missing, get_last_error=lambda: _WIN_ERROR_INVALID_PARAMETER
            )
        )
        k32_missing.CloseHandle.assert_not_called()

        # Acces refuse (ERROR_ACCESS_DENIED) -> True sans CloseHandle
        k32_denied = mock.Mock()
        k32_denied.OpenProcess.return_value = 0
        self.assertTrue(
            _windows_pid_alive(
                4242, kernel32=k32_denied, get_last_error=lambda: _WIN_ERROR_ACCESS_DENIED
            )
        )
        k32_denied.CloseHandle.assert_not_called()

        # Erreur OpenProcess inattendue -> OSError explicite
        k32_open_err = mock.Mock()
        k32_open_err.OpenProcess.return_value = 0
        with self.assertRaises(OSError):
            _windows_pid_alive(4242, kernel32=k32_open_err, get_last_error=lambda: 11)

        # WAIT_FAILED -> OSError explicite + CloseHandle garanti
        k32_wait_err = mock.Mock()
        k32_wait_err.OpenProcess.return_value = 303
        k32_wait_err.WaitForSingleObject.return_value = _WIN_WAIT_FAILED
        with self.assertRaises(OSError):
            _windows_pid_alive(4242, kernel32=k32_wait_err, get_last_error=lambda: 6)
        k32_wait_err.CloseHandle.assert_called_once_with(303)

    def test_orphan_child_killed_when_parent_exits_early(self) -> None:
        ready_file = self.sb.root / "orphan_child_ready.json"
        ready_lit = repr(str(ready_file))
        # Le parent lance un petit-fils qui dort 30 s, attend son signal atomique,
        # puis quitte immediatement avec le code 0 sans arreter le petit-fils.
        child_code = (
            "import json, os, pathlib, time; "
            f"dest = pathlib.Path({ready_lit}); "
            "tmp = dest.with_suffix('.tmp'); "
            "tmp.write_text(json.dumps({'child_pid': os.getpid()}), encoding='utf-8'); "
            "os.replace(tmp, dest); "
            "time.sleep(30)"
        )
        parent_script = (
            "import pathlib, subprocess, sys, time\n"
            f"ready = pathlib.Path({ready_lit})\n"
            f"subprocess.Popen([sys.executable, '-c', {child_code!r}])\n"
            "deadline = time.monotonic() + 5.0\n"
            "while time.monotonic() < deadline and not ready.is_file():\n"
            "    time.sleep(0.02)\n"
            "assert ready.is_file(), 'child failed to start'\n"
            "print('PARENT_EXITING_EARLY')\n"
        )
        cfg = self.sb.make_config(
            commands=[{"id": "early-exit", "argv": [sys.executable, "-c", parent_script], "timeout_s": 10.0}],
            graceful_stop_s=0.4,
        )
        child_pid = 0
        try:
            out = LocalExecutor(cfg).run_once()
            self.assertEqual(out.status, "passed")
            self.assertIn("PARENT_EXITING_EARLY", out.report["commands"][0]["stdout_tail"])
            self.assertTrue(ready_file.is_file(), "Le signal du petit-fils devrait exister.")
            child_pid = int(json.loads(ready_file.read_text(encoding="utf-8"))["child_pid"])
            self.assertTrue(
                _wait_for_exit(child_pid, timeout_s=3.0),
                f"Le petit-fils orphelin {child_pid} devrait avoir ete arrete.",
            )
        finally:
            _force_cleanup_pids(child_pid)

    def test_windows_job_object_lifecycle_mocked(self) -> None:
        # Verifie les tailles ABI exactes (x64: 64/48/144, x86: 48/48/112)
        if ctypes.sizeof(ctypes.c_size_t) == 8:
            self.assertEqual(ctypes.sizeof(exec_winjob_mod._JobObjectBasicLimitInformation), 64)
            self.assertEqual(ctypes.sizeof(exec_winjob_mod._IoCounters), 48)
            self.assertEqual(ctypes.sizeof(exec_winjob_mod._JobObjectExtendedLimitInformation), 144)
        else:
            self.assertEqual(ctypes.sizeof(exec_winjob_mod._JobObjectBasicLimitInformation), 48)
            self.assertEqual(ctypes.sizeof(exec_winjob_mod._IoCounters), 48)
            self.assertEqual(ctypes.sizeof(exec_winjob_mod._JobObjectExtendedLimitInformation), 112)

        k32 = mock.Mock()
        k32.CreateJobObjectW.return_value = 9001
        k32.SetInformationJobObject.return_value = 1
        k32.OpenProcess.return_value = 9002
        k32.AssignProcessToJobObject.return_value = 1
        k32.TerminateJobObject.return_value = 1

        job = exec_winjob_mod.WindowsJobObject(kernel32=k32)
        self.assertTrue(job.create())
        self.assertTrue(job.assign_pid(7777))
        self.assertTrue(job.assigned)
        self.assertTrue(job.terminate(1))
        job.close()

        k32.CreateJobObjectW.assert_called_once_with(None, None)
        k32.SetInformationJobObject.assert_called_once()
        k32.AssignProcessToJobObject.assert_called_once_with(9001, 9002)
        k32.TerminateJobObject.assert_called_once_with(9001, 1)
        self.assertEqual(
            k32.CloseHandle.call_args_list,
            [mock.call(9002), mock.call(9001)],
        )

        # Echec d'assignation: ferme proprement proc_handle et laisse assigned=False
        k32_fail = mock.Mock()
        k32_fail.CreateJobObjectW.return_value = 9101
        k32_fail.SetInformationJobObject.return_value = 1
        k32_fail.OpenProcess.return_value = 9102
        k32_fail.AssignProcessToJobObject.return_value = 0

        job_fail = exec_winjob_mod.WindowsJobObject(kernel32=k32_fail)
        self.assertTrue(job_fail.create())
        self.assertFalse(job_fail.assign_pid(8888))
        self.assertFalse(job_fail.assigned)
        job_fail.close()
        self.assertEqual(
            k32_fail.CloseHandle.call_args_list,
            [mock.call(9102), mock.call(9101)],
        )

    def test_windows_cleanup_called_when_parent_exits_early_mocked(self) -> None:
        from ai_coordinator.executor.config import CommandSpec

        fake_proc = mock.Mock()
        fake_proc.pid = 54321
        fake_proc.returncode = 0
        fake_proc.poll.return_value = 0
        fake_proc.stdout = None
        fake_proc.stderr = None

        # Cas 1: Job Object actif via spawn_in_job_suspended -> terminate() + close(), sans taskkill
        fake_job = mock.Mock()
        fake_job.create.return_value = True
        fake_job.assigned = True
        fake_job.terminate.return_value = True

        spec = CommandSpec(id="early-win", argv=(sys.executable, "-V"), timeout_s=5.0)
        with (
            mock.patch.object(exec_runner_mod, "_is_windows", return_value=True),
            mock.patch.object(exec_runner_mod, "WindowsJobObject", return_value=fake_job),
            mock.patch.object(exec_runner_mod, "spawn_in_job_suspended", return_value=fake_proc) as mock_spawn,
            mock.patch.object(exec_runner_mod, "_kill_windows_tree", return_value=True) as mock_kill,
        ):
            res = exec_runner_mod.run_allowlisted_command(
                spec,
                repo_path=self.sb.repo,
                stop_event=threading.Event(),
                graceful_stop_s=0.2,
            )
        self.assertEqual(res.status, "passed")
        self.assertTrue(res.confinement_ok)
        self.assertTrue(res.cleanup_ok)
        mock_spawn.assert_called_once()
        fake_job.terminate.assert_called_once_with(1)
        fake_job.close.assert_called_once()
        fake_proc.close_process_handle.assert_called_once()
        mock_kill.assert_not_called()

        # Cas 2: TerminateJobObject echoue -> repli taskkill + avertissement explicite
        fake_job_term_fail = mock.Mock()
        fake_job_term_fail.create.return_value = True
        fake_job_term_fail.assigned = True
        fake_job_term_fail.terminate.return_value = False
        fake_job_term_fail.last_error = "mock fail"

        with (
            mock.patch.object(exec_runner_mod, "_is_windows", return_value=True),
            mock.patch.object(exec_runner_mod, "WindowsJobObject", return_value=fake_job_term_fail),
            mock.patch.object(exec_runner_mod, "spawn_in_job_suspended", return_value=fake_proc),
            mock.patch.object(exec_runner_mod, "_kill_windows_tree", return_value=True) as mock_kill2,
        ):
            res2 = exec_runner_mod.run_allowlisted_command(
                spec,
                repo_path=self.sb.repo,
                stop_event=threading.Event(),
                graceful_stop_s=0.2,
            )
        self.assertEqual(res2.status, "passed")
        mock_kill2.assert_called_once_with(54321)
        self.assertTrue(any("TerminateJobObject" in w for w in res2.cleanup_warnings))
        fake_job_term_fail.close.assert_called_once()

    def test_windows_job_launch_abi_and_fail_closed_mocked(self) -> None:
        from ai_coordinator.executor.config import CommandSpec

        if ctypes.sizeof(ctypes.c_size_t) == 8:
            self.assertEqual(ctypes.sizeof(exec_winjob_mod._StartupInfoW), 104)
            self.assertEqual(ctypes.sizeof(exec_winjob_mod._ProcessInformation), 24)
        else:
            self.assertEqual(ctypes.sizeof(exec_winjob_mod._StartupInfoW), 68)
            self.assertEqual(ctypes.sizeof(exec_winjob_mod._ProcessInformation), 16)

        # Echec create() -> fail-closed explicite (confinement_ok=False)
        bad_job = mock.Mock()
        bad_job.create.return_value = False
        bad_job.last_error = "CreateJobObjectW denied"
        spec = CommandSpec(id="confine-fail", argv=(sys.executable, "-V"), timeout_s=5.0)
        with (
            mock.patch.object(exec_runner_mod, "_is_windows", return_value=True),
            mock.patch.object(exec_runner_mod, "WindowsJobObject", return_value=bad_job),
        ):
            res = exec_runner_mod.run_allowlisted_command(
                spec,
                repo_path=self.sb.repo,
                stop_event=threading.Event(),
            )
        self.assertEqual(res.status, "error")
        self.assertFalse(res.confinement_ok)
        self.assertIn("CreateJobObjectW denied", res.confinement_error or "")

        # Echec spawn_in_job_suspended (ex. AssignProcessToJobObject refuse avant ResumeThread) -> fail-closed
        job_ok = mock.Mock()
        job_ok.create.return_value = True
        with (
            mock.patch.object(exec_runner_mod, "_is_windows", return_value=True),
            mock.patch.object(exec_runner_mod, "WindowsJobObject", return_value=job_ok),
            mock.patch.object(
                exec_runner_mod,
                "spawn_in_job_suspended",
                side_effect=exec_winjob_mod.JobLaunchError("AssignProcessToJobObject refused"),
            ),
        ):
            res2 = exec_runner_mod.run_allowlisted_command(
                spec,
                repo_path=self.sb.repo,
                stop_event=threading.Event(),
            )
        self.assertEqual(res2.status, "error")
        self.assertFalse(res2.confinement_ok)
        self.assertIn("AssignProcessToJobObject refused", res2.confinement_error or "")
        job_ok.close.assert_called_once()

    def test_cleanup_failure_aborts_sequence_blocks_validation_and_suspends(self) -> None:
        from ai_coordinator.executor import engine as exec_engine_mod
        from ai_coordinator.executor.runner import CommandResult

        cfg = self.sb.make_config(
            commands=[
                {"id": "cmd-1", "argv": [sys.executable, "-c", "print('1')"], "timeout_s": 5.0},
                {"id": "cmd-2", "argv": [sys.executable, "-c", "print('2')"], "timeout_s": 5.0},
            ]
        )
        dirty_res = CommandResult(
            id="cmd-1",
            argv=(sys.executable, "-c", "print('1')"),
            cwd=".",
            returncode=0,
            duration_s=0.01,
            status="passed",
            timed_out=False,
            stdout_tail="1",
            stderr_tail="",
            cleanup_ok=False,
            cleanup_warnings=("Flux stdout encore ouvert",),
        )
        with mock.patch.object(
            exec_engine_mod, "run_allowlisted_command", return_value=dirty_res
        ) as mock_run:
            out1 = LocalExecutor(cfg).run_once()

        # 1. Jamais 'passed', commandes suivantes interrompues
        self.assertEqual(out1.status, "cleanup_failed")
        self.assertEqual(out1.exit_code, 1)
        self.assertFalse(out1.report["cleanup_ok"])
        self.assertEqual(mock_run.call_count, 1)
        self.assertEqual(len(out1.report["commands"]), 1)

        # 2. Commit non valide comme teste + marqueur de suspension persiste
        state_data = json.loads((self.sb.state_dir / "state.json").read_text(encoding="utf-8"))
        self.assertIsNone(state_data["last_tested_commit"])
        self.assertEqual(state_data["last_status"], "cleanup_failed")
        self.assertTrue(state_data["in_progress"]["cleanup_failed"])

        # 3. Nouvelle tentative sans intervention explicite -> suspendue (aucune commande lancee)
        with mock.patch.object(exec_engine_mod, "run_allowlisted_command") as mock_run_blocked:
            out_susp = LocalExecutor(cfg).run_once()
        self.assertEqual(out_susp.status, "cleanup_suspended")
        self.assertEqual(out_susp.exit_code, 1)
        self.assertFalse(out_susp.report["cleanup_ok"])
        mock_run_blocked.assert_not_called()

        # 4. Surveillance continue egalement suspendue des le cycle 1 sans intervention
        ex_watch = LocalExecutor(cfg)
        with mock.patch.object(exec_engine_mod, "run_allowlisted_command") as mock_run_watch:
            watch_outcomes = ex_watch.watch(interval_s=0.05, max_cycles=4)
        self.assertEqual(len(watch_outcomes), 1)
        self.assertEqual(watch_outcomes[0].status, "cleanup_suspended")
        self.assertTrue(ex_watch.stop_event.is_set())
        mock_run_watch.assert_not_called()

        # 5. Intervention explicite (force=True) -> reprise propre et validation du commit
        out_resumed = LocalExecutor(cfg).run_once(force=True)
        self.assertEqual(out_resumed.status, "passed")
        self.assertTrue(out_resumed.report["cleanup_ok"])
        state_after = json.loads((self.sb.state_dir / "state.json").read_text(encoding="utf-8"))
        self.assertIsNone(state_after["in_progress"])
        self.assertEqual(state_after["last_tested_commit"], self.sb.head_sha())

    def test_watch_suspends_immediately_on_cleanup_failure(self) -> None:
        from ai_coordinator.executor import engine as exec_engine_mod
        from ai_coordinator.executor.runner import CommandResult

        cfg = self.sb.make_config(
            poll_interval_s=0.05,
            commands=[
                {"id": "cmd-1", "argv": [sys.executable, "-c", "print('1')"], "timeout_s": 5.0},
                {"id": "cmd-2", "argv": [sys.executable, "-c", "print('2')"], "timeout_s": 5.0},
            ],
        )
        dirty_res = CommandResult(
            id="cmd-1",
            argv=(sys.executable, "-c", "print('1')"),
            cwd=".",
            returncode=0,
            duration_s=0.01,
            status="passed",
            timed_out=False,
            stdout_tail="1",
            stderr_tail="",
            cleanup_ok=False,
            cleanup_warnings=("Nettoyage incomplet",),
        )
        ex = LocalExecutor(cfg)
        with mock.patch.object(
            exec_engine_mod, "run_allowlisted_command", return_value=dirty_res
        ) as mock_run:
            outcomes = ex.watch(interval_s=0.05, max_cycles=4)
        self.assertEqual(len(outcomes), 1)
        self.assertEqual(outcomes[0].status, "cleanup_failed")
        self.assertTrue(ex.stop_event.is_set())
        self.assertEqual(mock_run.call_count, 1)

    def test_cleanup_failed_persisted_before_report_write_failure(self) -> None:
        from ai_coordinator.executor import engine as exec_engine_mod
        from ai_coordinator.executor.runner import CommandResult

        cfg = self.sb.make_config(
            commands=[
                {"id": "cmd-1", "argv": [sys.executable, "-c", "print('1')"], "timeout_s": 5.0},
                {"id": "cmd-2", "argv": [sys.executable, "-c", "print('2')"], "timeout_s": 5.0},
            ]
        )
        dirty_res = CommandResult(
            id="cmd-1",
            argv=(sys.executable, "-c", "print('1')"),
            cwd=".",
            returncode=0,
            duration_s=0.01,
            status="passed",
            timed_out=False,
            stdout_tail="1",
            stderr_tail="",
            cleanup_ok=False,
            cleanup_warnings=("Descendant encore actif",),
        )
        observed_before_report: list[dict[str, object]] = []

        def _failing_write_report(_reports_dir, _report):
            state_snapshot = json.loads(
                (self.sb.state_dir / "state.json").read_text(encoding="utf-8")
            )
            observed_before_report.append(state_snapshot)
            raise OSError("Disque plein simule")

        with (
            mock.patch.object(
                exec_engine_mod, "run_allowlisted_command", return_value=dirty_res
            ) as mock_run,
            mock.patch.object(
                exec_engine_mod, "write_report", side_effect=_failing_write_report
            ),
        ):
            with self.assertRaises(OSError):
                LocalExecutor(cfg).run_once()

        # 1 seule commande lancee et etat de securite deja persiste AVANT write_report
        self.assertEqual(mock_run.call_count, 1)
        self.assertGreaterEqual(len(observed_before_report), 1)
        snap = observed_before_report[0]
        self.assertIsNone(snap["last_tested_commit"])
        self.assertEqual(snap["last_status"], "cleanup_failed")
        self.assertTrue(snap["in_progress"]["cleanup_failed"])
        self.assertFalse(snap["in_progress"]["cleanup_confirmed"])
        self.assertEqual(snap["in_progress"]["cleanup_failed_command"], "cmd-1")

        # Verrou libere et reprise automatique bloquee jusqu'a intervention explicite
        from ai_coordinator.executor.lock import is_locked
        self.assertFalse(is_locked(self.sb.state_dir / "executor.lock"))
        with mock.patch.object(exec_engine_mod, "run_allowlisted_command") as mock_blocked:
            out_susp = LocalExecutor(cfg).run_once()
        self.assertEqual(out_susp.status, "cleanup_suspended")
        self.assertEqual(out_susp.exit_code, 1)
        self.assertFalse(out_susp.report["cleanup_ok"])
        mock_blocked.assert_not_called()

        ex_watch = LocalExecutor(cfg)
        with mock.patch.object(exec_engine_mod, "run_allowlisted_command") as mock_watch:
            watch_outcomes = ex_watch.watch(interval_s=0.05, max_cycles=3)
        self.assertEqual(len(watch_outcomes), 1)
        self.assertEqual(watch_outcomes[0].status, "cleanup_suspended")
        self.assertTrue(ex_watch.stop_event.is_set())
        mock_watch.assert_not_called()

        # Reprise explicite (force=True)
        out_ok = LocalExecutor(cfg).run_once(force=True)
        self.assertEqual(out_ok.status, "passed")
        self.assertTrue(out_ok.report["cleanup_ok"])

    def test_brutal_interruption_blocks_auto_resume_until_force(self) -> None:
        from ai_coordinator.executor import engine as exec_engine_mod

        cfg = self.sb.make_config(
            commands=[
                {"id": "cmd-1", "argv": [sys.executable, "-c", "print('1')"], "timeout_s": 5.0},
            ]
        )
        src_dir = str(Path(__file__).resolve().parents[1] / "src")
        # Simule un arret brutal (os._exit) de l'executeur en plein milieu d'une commande :
        # aucun finally/except ne peut s'executer.
        crash_driver = "\n".join(
            [
                "import os, sys",
                "from pathlib import Path",
                "from unittest import mock",
                "from ai_coordinator.executor import config as cfg_mod, engine as eng_mod",
                "cfg = cfg_mod.ExecutorConfig(",
                "    repo_path=Path(sys.argv[1]),",
                "    allowed_repos=(Path(sys.argv[1]),),",
                "    remote=sys.argv[4],",
                "    branch=sys.argv[5],",
                "    state_dir=Path(sys.argv[2]),",
                "    reports_dir=Path(sys.argv[3]),",
                "    commands=(cfg_mod.CommandSpec(id='cmd-1', argv=(sys.executable, '-c', 'print(1)'), timeout_s=5.0),),",
                ")",
                "with mock.patch.object(eng_mod, 'run_allowlisted_command', side_effect=lambda *a, **kw: os._exit(99)):",
                "    eng_mod.LocalExecutor(cfg).run_once()",
            ]
        )
        env = os.environ.copy()
        env["PYTHONPATH"] = src_dir
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                crash_driver,
                str(self.sb.repo),
                str(self.sb.state_dir),
                str(self.sb.reports_dir),
                cfg.remote,
                cfg.branch,
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=15.0,
            check=False,
        )
        self.assertEqual(proc.returncode, 99, msg=f"stderr={proc.stderr}")

        # state.json contient in_progress avec cleanup_confirmed=False
        state_data = json.loads((self.sb.state_dir / "state.json").read_text(encoding="utf-8"))
        self.assertIsNone(state_data["last_tested_commit"])
        self.assertIsNotNone(state_data["in_progress"])
        self.assertFalse(state_data["in_progress"]["cleanup_confirmed"])

        # Nettoie le verrou orphelin (deja detecte stale automatiquement par PID mort) et verifie
        # que la reprise automatique est bloquee sans --force.
        with mock.patch.object(exec_engine_mod, "run_allowlisted_command") as mock_blocked:
            out_susp = LocalExecutor(cfg).run_once()
        self.assertEqual(out_susp.status, "cleanup_suspended")
        self.assertEqual(out_susp.exit_code, 1)
        self.assertFalse(out_susp.report["cleanup_ok"])
        mock_blocked.assert_not_called()

        ex_watch = LocalExecutor(cfg)
        with mock.patch.object(exec_engine_mod, "run_allowlisted_command") as mock_watch:
            watch_outcomes = ex_watch.watch(interval_s=0.05, max_cycles=3)
        self.assertEqual(len(watch_outcomes), 1)
        self.assertEqual(watch_outcomes[0].status, "cleanup_suspended")
        self.assertTrue(ex_watch.stop_event.is_set())
        mock_watch.assert_not_called()

        # Intervention explicite (force=True) -> reprise autorisee et commit valide
        out_ok = LocalExecutor(cfg).run_once(force=True)
        self.assertEqual(out_ok.status, "passed")
        self.assertTrue(out_ok.report["cleanup_ok"])
        state_after = json.loads((self.sb.state_dir / "state.json").read_text(encoding="utf-8"))
        self.assertIsNone(state_after["in_progress"])
        self.assertEqual(state_after["last_tested_commit"], self.sb.head_sha())

    def test_unhandled_interruption_exception_marks_cleanup_failed_and_suspends(self) -> None:
        from ai_coordinator.executor import engine as exec_engine_mod

        cfg = self.sb.make_config(
            commands=[
                {"id": "cmd-1", "argv": [sys.executable, "-c", "print('1')"], "timeout_s": 5.0},
                {"id": "cmd-2", "argv": [sys.executable, "-c", "print('2')"], "timeout_s": 5.0},
            ]
        )
        with mock.patch.object(
            exec_engine_mod,
            "run_allowlisted_command",
            side_effect=KeyboardInterrupt("Interruption brutale simulee"),
        ) as mock_run:
            with self.assertRaises(KeyboardInterrupt):
                LocalExecutor(cfg).run_once()

        self.assertEqual(mock_run.call_count, 1)
        state_data = json.loads((self.sb.state_dir / "state.json").read_text(encoding="utf-8"))
        self.assertIsNone(state_data["last_tested_commit"])
        self.assertEqual(state_data["last_status"], "interrupted")
        self.assertTrue(state_data["in_progress"]["cleanup_failed"])
        self.assertFalse(state_data["in_progress"]["cleanup_confirmed"])

        with mock.patch.object(exec_engine_mod, "run_allowlisted_command") as mock_blocked:
            out_susp = LocalExecutor(cfg).run_once()
        self.assertEqual(out_susp.status, "cleanup_suspended")
        self.assertEqual(out_susp.exit_code, 1)
        mock_blocked.assert_not_called()

        # Un etat legacy in_progress sans champ cleanup_confirmed bloque aussi la reprise auto
        legacy_state = dict(state_data)
        legacy_state["in_progress"] = {
            "run_id": "legacy-run",
            "commit": self.sb.head_sha(),
            "pid": 12345,
            "started_at": "2026-12-23T00:00:00Z",
            "commands_fingerprint": "legacy",
        }
        (self.sb.state_dir / "state.json").write_text(
            json.dumps(legacy_state), encoding="utf-8"
        )
        with mock.patch.object(exec_engine_mod, "run_allowlisted_command") as mock_legacy:
            out_legacy = LocalExecutor(cfg).run_once()
        self.assertEqual(out_legacy.status, "cleanup_suspended")
        self.assertEqual(out_legacy.exit_code, 1)
        mock_legacy.assert_not_called()

    def test_nonblocking_stream_close_on_stuck_reader(self) -> None:
        release = threading.Event()
        fake_stream = mock.Mock()
        stuck_thread = threading.Thread(target=release.wait, args=(5.0,), daemon=True)
        stuck_thread.start()
        t0 = time.monotonic()
        try:
            ok, warns = exec_runner_mod._close_streams_nonblocking(
                [("stdout", fake_stream, stuck_thread)],
                timeout_s=0.15,
            )
            elapsed = time.monotonic() - t0
            self.assertFalse(ok)
            self.assertLess(elapsed, 0.8)
            fake_stream.close.assert_not_called()
            self.assertTrue(any("stdout" in w for w in warns))
        finally:
            release.set()
            stuck_thread.join(timeout=2.0)

    def test_windows_real_orphan_child_killed_on_early_parent_exit(self) -> None:
        if os.name != "nt":
            self.skipTest(
                "Test Windows reel (Job Object pre-execution + sortie prematuree du parent) "
                "a executer nativement sous Windows."
            )
        ready_file = self.sb.root / "win_orphan_ready.json"
        ready_lit = repr(str(ready_file))
        child_code = (
            "import json, os, pathlib, time; "
            f"dest = pathlib.Path({ready_lit}); "
            "tmp = dest.with_suffix('.tmp'); "
            "tmp.write_text(json.dumps({'child_pid': os.getpid()}), encoding='utf-8'); "
            "os.replace(tmp, dest); "
            "time.sleep(30)"
        )
        parent_script = (
            "import pathlib, subprocess, sys, time\n"
            f"ready = pathlib.Path({ready_lit})\n"
            f"subprocess.Popen([sys.executable, '-c', {child_code!r}])\n"
            "deadline = time.monotonic() + 10.0\n"
            "while time.monotonic() < deadline and not ready.is_file():\n"
            "    time.sleep(0.02)\n"
            "assert ready.is_file(), 'child failed to start'\n"
            "print('WIN_PARENT_EXITING_EARLY')\n"
        )
        cfg = self.sb.make_config(
            commands=[
                {
                    "id": "win-early-orphan",
                    "argv": [sys.executable, "-c", parent_script],
                    "timeout_s": 15.0,
                }
            ],
            graceful_stop_s=0.5,
        )
        child_pid = 0
        try:
            out = LocalExecutor(cfg).run_once()
            self.assertEqual(out.status, "passed")
            self.assertTrue(out.report["confinement_ok"])
            self.assertTrue(out.report["cleanup_ok"])
            self.assertIn("WIN_PARENT_EXITING_EARLY", out.report["commands"][0]["stdout_tail"])
            self.assertTrue(ready_file.is_file(), "Le signal du descendant devrait exister.")
            child_pid = int(json.loads(ready_file.read_text(encoding="utf-8"))["child_pid"])
            self.assertTrue(
                _wait_for_exit(child_pid, timeout_s=3.0),
                f"Le descendant Windows {child_pid} n'a pas ete arrete par le Job Object.",
            )
        finally:
            _force_cleanup_pids(child_pid)

    def test_windows_taskkill_tree_invocation_mocked(self) -> None:
        fake_proc = mock.Mock()
        fake_proc.pid = 43210
        fake_proc.poll.side_effect = [None, None, None, None, None, None, None, None, None, 1]
        with (
            mock.patch.object(exec_runner_mod.os, "name", "nt"),
            mock.patch.object(exec_runner_mod.signal, "CTRL_BREAK_EVENT", 1, create=True),
            mock.patch.object(exec_runner_mod.subprocess, "run") as mock_run,
        ):
            mock_run.return_value = mock.Mock(returncode=0)
            exec_runner_mod._terminate_process(fake_proc, graceful_stop_s=0.05)
            mock_run.assert_called_once()
            called_argv = mock_run.call_args.args[0]
            self.assertEqual(called_argv[1:], ["/PID", "43210", "/T", "/F"])
            self.assertFalse(mock_run.call_args.kwargs.get("shell", True))

    def test_lock_prevents_concurrent_execution(self) -> None:
        cfg = self.sb.make_config()
        lock = ExecutorLock(cfg.state_dir / "executor.lock")
        with lock:
            out = LocalExecutor(cfg).run_once()
        self.assertEqual(out.status, "skipped_locked")
        self.assertEqual(out.exit_code, 3)

    def test_graceful_stop_kills_tree_and_resumes(self) -> None:
        ready_file = self.sb.root / "child_interrupt_ready.json"
        script = _build_tree_script(ready_file)
        cfg = self.sb.make_config(
            commands=[{"id": "long-job", "argv": [sys.executable, "-c", script], "timeout_s": 20.0}],
            graceful_stop_s=0.5,
        )
        stop_event = threading.Event()
        ex = LocalExecutor(cfg, stop_event=stop_event)
        result_box: list[object] = []
        error_box: list[BaseException] = []

        def _run() -> None:
            try:
                result_box.append(ex.run_once())
            except BaseException as exc:  # pragma: no cover - remonte au thread principal
                error_box.append(exc)

        worker = threading.Thread(target=_run, daemon=True)
        parent_pid = 0
        child_pid = 0
        try:
            worker.start()
            pids = _wait_for_ready_json(ready_file, worker=worker, timeout_s=10.0)
            parent_pid = pids["parent_pid"]
            child_pid = pids["child_pid"]
            self.assertTrue(_pid_alive(parent_pid), f"Parent {parent_pid} devrait etre actif")
            self.assertTrue(_pid_alive(child_pid), f"Enfant {child_pid} devrait etre actif")

            ex.request_stop()
            worker.join(timeout=10.0)
            self.assertFalse(worker.is_alive(), "Le thread d'execution n'a pas termine apres arret propre.")
            if error_box:
                raise error_box[0]
            self.assertEqual(len(result_box), 1)
            out_int = result_box[0]
            self.assertEqual(out_int.status, "interrupted")
            self.assertEqual(out_int.exit_code, 130)
            self.assertTrue(_wait_for_exit(parent_pid, timeout_s=3.0), f"Processus parent {parent_pid} encore actif")
            self.assertTrue(_wait_for_exit(child_pid, timeout_s=3.0), f"Processus enfant {child_pid} encore actif")
        finally:
            ex.request_stop()
            if worker.is_alive():
                worker.join(timeout=2.0)
            _force_cleanup_pids(child_pid, parent_pid)

        cfg_ok = self.sb.make_config()
        out_resume = LocalExecutor(cfg_ok).run_once()
        self.assertEqual(out_resume.status, "passed")
        self.assertTrue(out_resume.report["resumed_after_interruption"])

        out_skip = LocalExecutor(cfg_ok).run_once()
        self.assertEqual(out_skip.status, "skipped_already_tested")
        self.assertFalse(out_skip.report["resumed_after_interruption"])

    def test_watch_mode_detects_new_commit_and_bounds_outcomes(self) -> None:
        cfg = self.sb.make_config(poll_interval_s=0.05, max_history=2)
        seen: list[str] = []

        def _after_cycle(outcome) -> None:
            seen.append(outcome.status)
            if len(seen) == 1:
                self.sb.push_author_commit("app.py", "VALUE = 10\n", "Livraison pendant watch")

        outcomes = LocalExecutor(cfg, on_report=_after_cycle).watch(interval_s=0.05, max_cycles=5)
        self.assertEqual(len(seen), 5)
        self.assertEqual(len(outcomes), 2)
        self.assertEqual(seen[:3], ["passed", "passed", "skipped_already_tested"])
        self.assertEqual([o.status for o in outcomes], ["skipped_already_tested", "skipped_already_tested"])

    def test_cli_manual_default_check_config_and_status(self) -> None:
        cfg_path = self.sb.write_toml_config()
        self.assertEqual(cli_main(["--config", str(cfg_path), "--check-config"]), 0)
        self.assertEqual(cli_main(["--config", str(cfg_path), "--json"]), 0)
        self.assertEqual(cli_main(["--config", str(cfg_path), "--status"]), 0)
        self.assertTrue((self.sb.reports_dir / "latest.json").is_file())


if __name__ == "__main__":
    unittest.main()
