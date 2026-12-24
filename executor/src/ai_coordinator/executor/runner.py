"""Execution securisee des commandes de test autorisees (sans shell, confinement avant exec)."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import threading
import time
from typing import Any

from .config import CommandSpec, FORBIDDEN_EXECUTABLES
from .report import redact_secrets
from .windows_job import Awake, JobLaunchError, WindowsJobObject, spawn_in_job_suspended

# Variables d'environnement systeme minimales necessaires a Python/Windows/POSIX.
_BASE_ENV_KEYS = (
    "PATH",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "PATHEXT",
    "TEMP",
    "TMP",
    "TMPDIR",
    "HOME",
    "USERPROFILE",
    "HOMEDRIVE",
    "HOMEPATH",
    "LOCALAPPDATA",
    "APPDATA",
    "LANG",
    "LC_ALL",
    "PYTHONPATH",
    "VIRTUAL_ENV",
    "PYTHONIOENCODING",
)

_READ_CHUNK_BYTES = 4096
_DEFAULT_STREAM_JOIN_S = 2.0


class _BoundedTailBuffer:
    """Tampon circulaire en octets garantissant une empreinte memoire bornee."""

    def __init__(self, max_bytes: int) -> None:
        self.max_bytes = max(256, int(max_bytes))
        self._buf = bytearray()
        self.total_bytes = 0
        self.truncated = False

    def append(self, chunk: bytes) -> None:
        if not chunk:
            return
        self.total_bytes += len(chunk)
        if len(chunk) >= self.max_bytes:
            self._buf = bytearray(chunk[-self.max_bytes :])
            self.truncated = self.total_bytes > self.max_bytes
            return
        self._buf.extend(chunk)
        overflow = len(self._buf) - self.max_bytes
        if overflow > 0:
            del self._buf[:overflow]
            self.truncated = True

    def render(self) -> str:
        text = self._buf.decode("utf-8", errors="ignore" if self.truncated else "replace")
        text = redact_secrets(text)
        encoded = text.encode("utf-8", errors="replace")
        if len(encoded) > self.max_bytes:
            text = encoded[-self.max_bytes :].decode("utf-8", errors="ignore")
            self.truncated = True
        if self.truncated:
            return f"...[tronque: {self.total_bytes} octets recus, fin conservee ({self.max_bytes} max)]...\n{text}"
        return text


@dataclass(frozen=True)
class CommandResult:
    """Resultat structure d'une commande de test."""

    id: str
    argv: tuple[str, ...]
    cwd: str
    returncode: int | None
    duration_s: float
    status: str  # "passed" | "failed" | "timeout" | "interrupted" | "error"
    timed_out: bool
    stdout_tail: str
    stderr_tail: str
    error: str | None = None
    stdout_truncated: bool = False
    stderr_truncated: bool = False
    stdout_bytes: int = 0
    stderr_bytes: int = 0
    confinement_ok: bool = True
    confinement_error: str | None = None
    cleanup_ok: bool = True
    cleanup_warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "argv": list(self.argv),
            "cwd": self.cwd,
            "returncode": self.returncode,
            "duration_s": round(self.duration_s, 3),
            "status": self.status,
            "timed_out": self.timed_out,
            "stdout_tail": self.stdout_tail,
            "stderr_tail": self.stderr_tail,
            "stdout_truncated": self.stdout_truncated,
            "stderr_truncated": self.stderr_truncated,
            "stdout_bytes": self.stdout_bytes,
            "stderr_bytes": self.stderr_bytes,
            "confinement_ok": self.confinement_ok,
            "confinement_error": self.confinement_error,
            "cleanup_ok": self.cleanup_ok,
            "cleanup_warnings": list(self.cleanup_warnings),
            "error": self.error,
        }


def _build_env(spec: CommandSpec) -> dict[str, str]:
    env: dict[str, str] = {}
    for key in _BASE_ENV_KEYS:
        val = os.environ.get(key)
        if val is not None:
            env[key] = val
    for key in spec.env_allowlist:
        val = os.environ.get(key)
        if val is not None:
            env[key] = val
    env.update(spec.env_extra)
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("PYTHONDONTWRITEBYTECODE", "1")
    return env


def _windows_taskkill_exe() -> str:
    sys_root = os.environ.get("SYSTEMROOT") or os.environ.get("WINDIR")
    if sys_root:
        candidate = Path(sys_root) / "System32" / "taskkill.exe"
        if candidate.is_file():
            return str(candidate)
    return "taskkill.exe"


def _kill_windows_tree(pid: int) -> bool:
    """Tue le processus parent et tous ses enfants sous Windows via taskkill /T /F."""
    exe = _windows_taskkill_exe()
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        res = subprocess.run(
            [exe, "/PID", str(int(pid)), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            shell=False,
            timeout=10.0,
            check=False,
            creationflags=creationflags,
        )
        return res.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _is_windows() -> bool:
    return os.name == "nt"


def _terminate_windows_descendants(pid: int, job: WindowsJobObject | None) -> tuple[bool, list[str]]:
    """Termine les descendants Windows via Job Object (prioritaire) puis repli taskkill /T /F."""
    warnings: list[str] = []
    if job is not None and job.assigned:
        if job.terminate(1):
            return True, warnings
        warnings.append(
            f"TerminateJobObject a echoue ({job.last_error or 'raison inconnue'}); repli sur taskkill /T /F."
        )
    elif job is not None:
        warnings.append(
            f"Job Object non rattache ({job.last_error or 'raison inconnue'}); utilisation du repli taskkill /T /F."
        )

    if _kill_windows_tree(pid):
        return True, warnings
    warnings.append(f"Echec de taskkill /PID {pid} /T /F lors du nettoyage de l'arbre de processus.")
    return False, warnings


def _terminate_process(
    proc: Any,
    graceful_stop_s: float,
    *,
    job: WindowsJobObject | None = None,
) -> tuple[bool, list[str]]:
    if proc.poll() is not None:
        if _is_windows():
            return _terminate_windows_descendants(proc.pid, job)
        return True, []

    try:
        if _is_windows():
            try:
                proc.send_signal(getattr(signal, "CTRL_BREAK_EVENT", 1))
            except (OSError, ValueError, AttributeError):
                pass
        else:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
            except OSError:
                proc.terminate()
    except OSError as exc:
        return False, [f"Echec de l'envoi du signal d'arret a PID {proc.pid}: {exc}"]

    deadline = time.monotonic() + graceful_stop_s
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            if _is_windows():
                return _terminate_windows_descendants(proc.pid, job)
            return True, []
        time.sleep(0.05)

    try:
        if _is_windows():
            ok, warnings = _terminate_windows_descendants(proc.pid, job)
            if not ok and proc.poll() is None:
                proc.kill()
            return ok, warnings
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            return True, []
        except OSError as exc:
            try:
                proc.kill()
            except OSError:
                return False, [f"Echec du SIGKILL sur le groupe {proc.pid}: {exc}"]
        return True, []
    except OSError as exc:
        return False, [f"Echec de la terminaison forcee de PID {proc.pid}: {exc}"]


_WIN_FILE_ATTRIBUTE_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
_TRUSTED_POSIX_PYTHON_DIRS = (
    Path("/usr/bin"),
    Path("/usr/local/bin"),
    Path("/opt/homebrew/bin"),
)


def _is_reparse_point(path: Path) -> bool:
    """Detecte un lien symbolique ou une jonction / point de reanalyse NTFS."""
    try:
        if path.is_symlink():
            return True
    except OSError:
        return False
    is_junction = getattr(path, "is_junction", None)
    if callable(is_junction):
        try:
            if is_junction():
                return True
        except OSError:
            pass
    try:
        st = os.lstat(path)
    except OSError:
        return False
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(attrs & _WIN_FILE_ATTRIBUTE_REPARSE_POINT)


def _is_subpath_norm(candidate: Path, parent: Path) -> bool:
    cand_norm = Path(os.path.normcase(str(candidate)))
    parent_norm = Path(os.path.normcase(str(parent)))
    try:
        cand_norm.relative_to(parent_norm)
        return True
    except ValueError:
        return False


def _is_legitimate_posix_venv_python(candidate: Path) -> bool:
    """Autorise uniquement le lien symbolique Python d'un vrai venv POSIX vers une cible de confiance."""
    if _is_windows():
        return False
    if candidate.parent.name != "bin" or not candidate.name.startswith("python"):
        return False
    pyvenv_cfg = candidate.parent.parent / "pyvenv.cfg"
    try:
        if not pyvenv_cfg.is_file() or _is_reparse_point(pyvenv_cfg):
            return False
        target = candidate.resolve(strict=True)
    except OSError:
        return False

    if not target.is_file():
        return False
    target_name = target.name.lower()
    if target_name in FORBIDDEN_EXECUTABLES or not target_name.startswith("python"):
        return False

    trusted_files: set[Path] = set()
    for ref in (sys.executable, getattr(sys, "_base_executable", "")):
        if ref:
            try:
                trusted_files.add(Path(ref).resolve())
            except OSError:
                pass
    if target in trusted_files:
        return True

    trusted_roots: list[Path] = list(_TRUSTED_POSIX_PYTHON_DIRS)
    if sys.base_prefix:
        trusted_roots.append(Path(sys.base_prefix))
    for root in trusted_roots:
        try:
            root_res = root.resolve()
        except OSError:
            continue
        if _is_subpath_norm(target, root_res):
            return True
    return False


def _cleanup_orphan_children(
    proc: Any,
    graceful_stop_s: float,
    *,
    job: WindowsJobObject | None = None,
) -> tuple[bool, list[str]]:
    """Nettoie d'eventuels enfants restants meme lorsque le processus parent termine prematurement."""
    if _is_windows():
        return _terminate_windows_descendants(proc.pid, job)

    try:
        os.killpg(proc.pid, 0)
    except ProcessLookupError:
        return True, []
    except PermissionError as exc:
        return False, [f"Groupe de processus {proc.pid} inaccessible lors du nettoyage: {exc}"]
    except OSError as exc:
        return False, [f"Verification du groupe de processus {proc.pid} impossible: {exc}"]

    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        return True, []
    except OSError as exc:
        return False, [f"SIGTERM impossible sur le groupe orphelin {proc.pid}: {exc}"]

    deadline = time.monotonic() + min(max(graceful_stop_s, 0.05), 0.5)
    while time.monotonic() < deadline:
        try:
            os.killpg(proc.pid, 0)
        except ProcessLookupError:
            return True, []
        except OSError:
            return True, []
        time.sleep(0.02)

    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        return True, []
    except OSError as exc:
        return False, [f"SIGKILL impossible sur le groupe orphelin {proc.pid}: {exc}"]

    time.sleep(0.05)
    try:
        os.killpg(proc.pid, 0)
    except ProcessLookupError:
        return True, []
    except OSError:
        return True, []
    return False, [f"Des processus semblent encore actifs dans le groupe {proc.pid} apres SIGKILL."]


def _resolve_argv(spec: CommandSpec, cwd_path: Path, repo_path: Path) -> list[str]:
    argv = list(spec.argv)
    exe = argv[0]
    if ("/" in exe or "\\" in exe) and not Path(exe).is_absolute():
        norm_exe = exe.replace("\\", os.sep).replace("/", os.sep)
        candidate = Path(os.path.abspath(str(cwd_path / norm_exe)))
        repo_abs = Path(os.path.abspath(str(repo_path)))
        if not _is_subpath_norm(candidate, repo_abs):
            raise OSError(f"Executable relatif hors du depot surveille: '{exe}'.")

        repo_resolved = repo_abs.resolve()
        ancestors: list[Path] = []
        cur = candidate.parent
        while _is_subpath_norm(cur, repo_abs):
            ancestors.append(cur)
            if os.path.normcase(str(cur)) == os.path.normcase(str(repo_abs)):
                break
            if cur.parent == cur:
                break
            cur = cur.parent

        for ancestor in ancestors:
            if ancestor == repo_abs:
                continue
            if _is_reparse_point(ancestor):
                raise OSError(
                    f"Securite: dossier lien symbolique ou jonction refuse dans le chemin de '{exe}': {ancestor}."
                )

        if not _is_subpath_norm(candidate.parent.resolve(), repo_resolved):
            raise OSError(f"Securite: le repertoire parent de '{exe}' pointe hors du depot surveille.")

        if _is_reparse_point(candidate):
            if _is_windows() or not _is_legitimate_posix_venv_python(candidate):
                raise OSError(
                    f"Securite: executable lien symbolique ou point de reanalyse refuse: '{exe}'."
                )
        else:
            if not _is_subpath_norm(candidate.resolve(), repo_resolved):
                raise OSError(f"Executable relatif hors du depot surveille apres resolution: '{exe}'.")

        argv[0] = str(candidate)
    return argv


def _drain_stream(stream: Any, bucket: _BoundedTailBuffer, on_output: Any = None) -> None:
    if stream is None:
        return

    def keep(chunk: bytes) -> None:
        bucket.append(chunk)
        if on_output is not None:
            try:
                on_output(chunk)
            except Exception:
                pass  # un observateur ne doit jamais arreter la commande

    # Lit via os.read(fd) quand disponible pour eviter le verrou interne de BufferedReader.
    fd: int | None = None
    try:
        raw_fd = stream.fileno()
        if isinstance(raw_fd, int) and raw_fd >= 0:
            fd = raw_fd
    except Exception:
        fd = None

    try:
        if fd is not None:
            while True:
                chunk = os.read(fd, _READ_CHUNK_BYTES)
                if not chunk:
                    break
                keep(chunk)
        else:
            while True:
                chunk = stream.read(_READ_CHUNK_BYTES)
                if not chunk:
                    break
                if isinstance(chunk, str):
                    chunk = chunk.encode("utf-8", errors="replace")
                keep(chunk)
    except Exception:
        pass


def _close_streams_nonblocking(
    pairs: list[tuple[str, Any, threading.Thread]],
    timeout_s: float,
) -> tuple[bool, list[str]]:
    """Ferme les flux sans jamais bloquer si un descendant tient encore le pipe ouvert."""
    ok = True
    warnings: list[str] = []
    for name, stream, thread in pairs:
        if stream is None:
            continue
        thread.join(timeout=timeout_s)
        if thread.is_alive():
            ok = False
            warnings.append(
                f"Flux {name} encore ouvert apres {timeout_s:.1f}s (descendant survivant probable); "
                "fermeture ignoree pour eviter un blocage."
            )
            continue
        try:
            stream.close()
        except OSError as exc:
            ok = False
            warnings.append(f"Echec de fermeture du flux {name}: {exc}")
    return ok, warnings


def run_allowlisted_command(
    spec: CommandSpec,
    *,
    repo_path: Path,
    stop_event: threading.Event,
    graceful_stop_s: float = 5.0,
    max_output_bytes: int = 8192,
    stream_join_timeout_s: float = _DEFAULT_STREAM_JOIN_S,
    on_output: Any = None,
    container: Any = None,
) -> CommandResult:
    """Execute une commande de test validee avec memoire bornee, confinement pre-exec et arret non bloquant."""
    cwd_path = spec.resolved_cwd(repo_path)
    start = time.monotonic()

    if stop_event.is_set():
        return CommandResult(
            id=spec.id,
            argv=spec.argv,
            cwd=spec.cwd,
            returncode=None,
            duration_s=0.0,
            status="interrupted",
            timed_out=False,
            stdout_tail="",
            stderr_tail="",
            error="Arret demande avant le lancement de la commande.",
        )

    try:
        resolved_argv = _resolve_argv(spec, cwd_path, repo_path)
    except OSError as exc:
        return CommandResult(
            id=spec.id,
            argv=spec.argv,
            cwd=spec.cwd,
            returncode=None,
            duration_s=time.monotonic() - start,
            status="error",
            timed_out=False,
            stdout_tail="",
            stderr_tail="",
            error=f"Impossible de lancer la commande '{spec.id}': {exc}",
        )

    env = _build_env(spec)
    job: WindowsJobObject | None = None
    proc: Any = None

    if _is_windows():
        candidate_job = WindowsJobObject()
        if not candidate_job.create():
            msg = f"Confinement Job Object impossible: {candidate_job.last_error or 'erreur inconnue'}."
            return CommandResult(
                id=spec.id,
                argv=spec.argv,
                cwd=spec.cwd,
                returncode=None,
                duration_s=time.monotonic() - start,
                status="error",
                timed_out=False,
                stdout_tail="",
                stderr_tail="",
                confinement_ok=False,
                confinement_error=msg,
                error=msg,
            )
        job = candidate_job
        try:
            proc = spawn_in_job_suspended(
                resolved_argv,
                cwd=str(cwd_path),
                env=env,
                job=job,
                **({"container": container} if container is not None else {}),
            )
        except JobLaunchError as exc:
            job.close()
            msg = f"Confinement pre-execution impossible: {exc}"
            return CommandResult(
                id=spec.id,
                argv=spec.argv,
                cwd=spec.cwd,
                returncode=None,
                duration_s=time.monotonic() - start,
                status="error",
                timed_out=False,
                stdout_tail="",
                stderr_tail="",
                confinement_ok=False,
                confinement_error=msg,
                error=msg,
            )
    else:
        try:
            proc = subprocess.Popen(
                resolved_argv,
                cwd=str(cwd_path),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                shell=False,
                start_new_session=True,
            )
        except OSError as exc:
            return CommandResult(
                id=spec.id,
                argv=spec.argv,
                cwd=spec.cwd,
                returncode=None,
                duration_s=time.monotonic() - start,
                status="error",
                timed_out=False,
                stdout_tail="",
                stderr_tail="",
                error=f"Impossible de lancer la commande '{spec.id}': {exc}",
            )

    timed_out = False
    interrupted = False
    cleanup_ok = True
    cleanup_warnings: list[str] = []

    stdout_buf = _BoundedTailBuffer(max_output_bytes)
    stderr_buf = _BoundedTailBuffer(max_output_bytes)

    t_out = threading.Thread(target=_drain_stream, args=(proc.stdout, stdout_buf, on_output), daemon=True)
    t_err = threading.Thread(target=_drain_stream, args=(proc.stderr, stderr_buf, on_output), daemon=True)
    t_out.start()
    t_err.start()

    awake = Awake()
    try:
        awake.__enter__()
        deadline = start + spec.timeout_s
        while proc.poll() is None:
            deadline += awake.slept()
            if stop_event.is_set():
                interrupted = True
                ok, warns = _terminate_process(proc, graceful_stop_s, job=job)
                cleanup_ok = cleanup_ok and ok
                cleanup_warnings.extend(warns)
                break
            if time.monotonic() >= deadline:
                timed_out = True
                ok, warns = _terminate_process(proc, graceful_stop_s, job=job)
                cleanup_ok = cleanup_ok and ok
                cleanup_warnings.extend(warns)
                break
            stop_event.wait(timeout=0.05)

        if not interrupted and not timed_out:
            ok, warns = _cleanup_orphan_children(proc, graceful_stop_s, job=job)
            cleanup_ok = cleanup_ok and ok
            cleanup_warnings.extend(warns)
    finally:
        awake.__exit__()
        if job is not None:
            job.close()
        close_handle = getattr(proc, "close_process_handle", None)
        if callable(close_handle):
            close_handle()

    streams_ok, stream_warns = _close_streams_nonblocking(
        [("stdout", proc.stdout, t_out), ("stderr", proc.stderr, t_err)],
        timeout_s=stream_join_timeout_s,
    )
    cleanup_ok = cleanup_ok and streams_ok
    cleanup_warnings.extend(stream_warns)

    duration = time.monotonic() - start
    rc = proc.returncode
    stdout_text = stdout_buf.render()
    stderr_text = stderr_buf.render()

    if interrupted:
        return CommandResult(
            id=spec.id,
            argv=spec.argv,
            cwd=spec.cwd,
            returncode=rc,
            duration_s=duration,
            status="interrupted",
            timed_out=False,
            stdout_tail=stdout_text,
            stderr_tail=stderr_text,
            error="Execution interrompue proprement sur signal d'arret.",
            stdout_truncated=stdout_buf.truncated,
            stderr_truncated=stderr_buf.truncated,
            stdout_bytes=stdout_buf.total_bytes,
            stderr_bytes=stderr_buf.total_bytes,
            cleanup_ok=cleanup_ok,
            cleanup_warnings=tuple(cleanup_warnings),
        )
    if timed_out:
        return CommandResult(
            id=spec.id,
            argv=spec.argv,
            cwd=spec.cwd,
            returncode=rc,
            duration_s=duration,
            status="timeout",
            timed_out=True,
            stdout_tail=stdout_text,
            stderr_tail=stderr_text,
            error=f"Delai maximal depasse ({spec.timeout_s:.1f}s).",
            stdout_truncated=stdout_buf.truncated,
            stderr_truncated=stderr_buf.truncated,
            stdout_bytes=stdout_buf.total_bytes,
            stderr_bytes=stderr_buf.total_bytes,
            cleanup_ok=cleanup_ok,
            cleanup_warnings=tuple(cleanup_warnings),
        )
    status = "passed" if rc == 0 else "failed"
    return CommandResult(
        id=spec.id,
        argv=spec.argv,
        cwd=spec.cwd,
        returncode=rc,
        duration_s=duration,
        status=status,
        timed_out=False,
        stdout_tail=stdout_text,
        stderr_tail=stderr_text,
        error=None if rc == 0 else f"Code de sortie non nul: {rc}",
        stdout_truncated=stdout_buf.truncated,
        stderr_truncated=stderr_buf.truncated,
        stdout_bytes=stdout_buf.total_bytes,
        stderr_bytes=stderr_buf.total_bytes,
        cleanup_ok=cleanup_ok,
        cleanup_warnings=tuple(cleanup_warnings),
    )
