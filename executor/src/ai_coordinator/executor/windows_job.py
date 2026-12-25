"""Integration Windows Job Objects (stdlib ctypes) avec rattachement avant execution.

Le lancement sous Windows utilise ``CreateProcessW(..., CREATE_SUSPENDED)``,
rattache le processus au Job Object (``JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE``)
**avant** ``ResumeThread``, afin d'eliminer toute fenetre de course ou un
parent pourrait engendrer un enfant hors confinement.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
import subprocess
import time
from typing import Any, BinaryIO, Sequence

JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS = 9
PROCESS_SET_QUOTA = 0x0100
PROCESS_TERMINATE = 0x0001

CREATE_SUSPENDED = 0x00000004
CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_UNICODE_ENVIRONMENT = 0x00000400
CREATE_NO_WINDOW = 0x08000000

STARTF_USESTDHANDLES = 0x00000100
HANDLE_FLAG_INHERIT = 0x00000001
GENERIC_READ = 0x80000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
WAIT_OBJECT_0 = 0x00000000
WAIT_TIMEOUT = 0x00000102
STILL_ACTIVE = 259


class JobLaunchError(OSError):
    """Levee lorsqu'un processus ne peut pas etre confine avant son execution."""


class _IoCounters(ctypes.Structure):
    _fields_ = [
        ("ReadOperationCount", ctypes.c_uint64),
        ("WriteOperationCount", ctypes.c_uint64),
        ("OtherOperationCount", ctypes.c_uint64),
        ("ReadTransferCount", ctypes.c_uint64),
        ("WriteTransferCount", ctypes.c_uint64),
        ("OtherTransferCount", ctypes.c_uint64),
    ]


class _JobObjectBasicLimitInformation(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_int64),
        ("PerJobUserTimeLimit", ctypes.c_int64),
        ("LimitFlags", ctypes.c_uint32),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", ctypes.c_uint32),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", ctypes.c_uint32),
        ("SchedulingClass", ctypes.c_uint32),
    ]


class _JobObjectExtendedLimitInformation(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", _JobObjectBasicLimitInformation),
        ("IoInfo", _IoCounters),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


class _StartupInfoW(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_uint32),
        ("lpReserved", ctypes.c_wchar_p),
        ("lpDesktop", ctypes.c_wchar_p),
        ("lpTitle", ctypes.c_wchar_p),
        ("dwX", ctypes.c_uint32),
        ("dwY", ctypes.c_uint32),
        ("dwXSize", ctypes.c_uint32),
        ("dwYSize", ctypes.c_uint32),
        ("dwXCountChars", ctypes.c_uint32),
        ("dwYCountChars", ctypes.c_uint32),
        ("dwFillAttribute", ctypes.c_uint32),
        ("dwFlags", ctypes.c_uint32),
        ("wShowWindow", ctypes.c_uint16),
        ("cbReserved2", ctypes.c_uint16),
        ("lpReserved2", ctypes.c_void_p),
        ("hStdInput", wintypes.HANDLE),
        ("hStdOutput", wintypes.HANDLE),
        ("hStdError", wintypes.HANDLE),
    ]


class _StartupInfoExW(ctypes.Structure):
    _fields_ = [("StartupInfo", _StartupInfoW), ("lpAttributeList", ctypes.c_void_p)]


class _SecurityCapabilities(ctypes.Structure):
    _fields_ = [
        ("AppContainerSid", ctypes.c_void_p),
        ("Capabilities", ctypes.c_void_p),
        ("CapabilityCount", ctypes.c_uint32),
        ("Reserved", ctypes.c_uint32),
    ]


EXTENDED_STARTUPINFO_PRESENT = 0x00080000
_ATTRIBUTE_HANDLE_LIST = 0x00020002
_ATTRIBUTE_SECURITY_CAPABILITIES = 0x00020009
_JOB_OBJECT_BASIC_UI_RESTRICTIONS = 4
_JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 0x00000008
_CONTAINED_PROCESSES = 256


def _attributes(k32: Any, container: Any, handles: Sequence[Any]) -> tuple[Any, tuple[Any, ...]]:
    """Attribute list: AppContainer identity without any capability (no network), only these handles inherited."""
    size = ctypes.c_size_t()
    k32.InitializeProcThreadAttributeList(None, 2, 0, ctypes.byref(size))
    buffer = ctypes.create_string_buffer(size.value)
    caps = _SecurityCapabilities(container, None, 0, 0)
    inherited = (wintypes.HANDLE * len(handles))(*handles)
    done = k32.InitializeProcThreadAttributeList(buffer, 2, 0, ctypes.byref(size))
    for word, value in ((_ATTRIBUTE_SECURITY_CAPABILITIES, caps), (_ATTRIBUTE_HANDLE_LIST, inherited)):
        done = done and k32.UpdateProcThreadAttribute(
            buffer, 0, ctypes.c_size_t(word), ctypes.byref(value), ctypes.c_size_t(ctypes.sizeof(value)), None, None)
    if not done:
        raise JobLaunchError(f"Identite isolee refusee (code={_last_error_code()}).")
    return buffer, (caps, inherited)


class _ProcessInformation(ctypes.Structure):
    _fields_ = [
        ("hProcess", wintypes.HANDLE),
        ("hThread", wintypes.HANDLE),
        ("dwProcessId", ctypes.c_uint32),
        ("dwThreadId", ctypes.c_uint32),
    ]


def _last_error_code() -> int:
    getter = getattr(ctypes, "get_last_error", None)
    return int(getter()) if callable(getter) else 0


def _load_kernel32() -> Any:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        ctypes.c_uint32,
    ]
    kernel32.SetInformationJobObject.restype = wintypes.BOOL
    kernel32.OpenProcess.argtypes = [ctypes.c_uint32, wintypes.BOOL, ctypes.c_uint32]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, ctypes.c_uint32]
    kernel32.TerminateJobObject.restype = wintypes.BOOL
    kernel32.TerminateProcess.argtypes = [wintypes.HANDLE, ctypes.c_uint32]
    kernel32.TerminateProcess.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.SetHandleInformation.argtypes = [wintypes.HANDLE, ctypes.c_uint32, ctypes.c_uint32]
    kernel32.SetHandleInformation.restype = wintypes.BOOL
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        wintypes.HANDLE,
    ]
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateProcessW.argtypes = [
        wintypes.LPCWSTR,
        wintypes.LPWSTR,
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.BOOL,
        ctypes.c_uint32,
        ctypes.c_void_p,
        wintypes.LPCWSTR,
        ctypes.POINTER(_StartupInfoW),
        ctypes.POINTER(_ProcessInformation),
    ]
    kernel32.CreateProcessW.restype = wintypes.BOOL
    kernel32.ResumeThread.argtypes = [wintypes.HANDLE]
    kernel32.ResumeThread.restype = ctypes.c_uint32
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, ctypes.c_uint32]
    kernel32.WaitForSingleObject.restype = ctypes.c_uint32
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_uint32)]
    kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    kernel32.GenerateConsoleCtrlEvent.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
    kernel32.GenerateConsoleCtrlEvent.restype = wintypes.BOOL
    return kernel32


def _build_windows_env_block(env: dict[str, str]) -> ctypes.Array[ctypes.c_wchar]:
    items = sorted(env.items(), key=lambda kv: kv[0].upper())
    raw = "\x00".join(f"{k}={v}" for k, v in items) + "\x00\x00"
    return ctypes.create_unicode_buffer(raw, len(raw))


class WindowsJobObject:
    """Encapsule un Job Object Windows avec fermeture sure des handles."""

    def __init__(self, *, kernel32: Any | None = None) -> None:
        self._k32 = kernel32
        self._handle: Any = None
        self.assigned = False
        self.last_error: str | None = None

    def _ensure_kernel32(self) -> Any:
        if self._k32 is None:
            if os.name != "nt":
                raise RuntimeError("WindowsJobObject disponible uniquement sous Windows.")
            self._k32 = _load_kernel32()
        return self._k32

    def restrict(self) -> bool:
        """For a confined command: no clipboard, no foreign window, no session change, a bounded number of processes."""
        k32 = self._ensure_kernel32()
        everything = ctypes.c_uint32(0xFF)
        info = _JobObjectExtendedLimitInformation()
        info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | _JOB_OBJECT_LIMIT_ACTIVE_PROCESS
        info.BasicLimitInformation.ActiveProcessLimit = _CONTAINED_PROCESSES
        return bool(
            k32.SetInformationJobObject(self._handle, _JOB_OBJECT_BASIC_UI_RESTRICTIONS,
                                        ctypes.byref(everything), ctypes.sizeof(everything))
            and k32.SetInformationJobObject(self._handle, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS,
                                            ctypes.byref(info), ctypes.sizeof(info)))

    def create(self) -> bool:
        """Cree le Job Object et active JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE."""
        try:
            k32 = self._ensure_kernel32()
            handle = k32.CreateJobObjectW(None, None)
            if not handle:
                self.last_error = f"CreateJobObjectW a echoue (code={_last_error_code()})."
                return False

            info = _JobObjectExtendedLimitInformation()
            info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            ok = k32.SetInformationJobObject(
                handle,
                JOB_OBJECT_EXTENDED_LIMIT_INFORMATION_CLASS,
                ctypes.byref(info),
                ctypes.sizeof(info),
            )
            if not ok:
                err = _last_error_code()
                k32.CloseHandle(handle)
                self.last_error = f"SetInformationJobObject a echoue (code={err})."
                return False

            self._handle = handle
            return True
        except (OSError, RuntimeError) as exc:
            self.last_error = str(exc)
            return False

    def assign_handle(self, proc_handle: Any, pid: int = 0) -> bool:
        """Rattache directement un handle de processus (utilise avant ResumeThread)."""
        if not self._handle:
            self.last_error = "Job Object non cree."
            return False
        k32 = self._ensure_kernel32()
        ok = bool(k32.AssignProcessToJobObject(self._handle, proc_handle))
        if not ok:
            self.last_error = (
                f"AssignProcessToJobObject({pid}) a echoue (code={_last_error_code()})."
            )
            return False
        self.assigned = True
        return True

    def assign_pid(self, pid: int) -> bool:
        """Rattache un processus existant par PID au Job Object."""
        if not self._handle:
            self.last_error = "Job Object non cree."
            return False
        k32 = self._ensure_kernel32()
        proc_handle = k32.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, int(pid))
        if not proc_handle:
            self.last_error = f"OpenProcess({pid}) a echoue (code={_last_error_code()})."
            return False
        try:
            return self.assign_handle(proc_handle, pid=pid)
        finally:
            k32.CloseHandle(proc_handle)

    def adopt(self, proc: Any) -> bool:
        """Rattache un ``Popen`` cree suspendu (CREATE_SUSPENDED), puis le laisse demarrer : rien ne tourne avant."""
        handle = wintypes.HANDLE(int(proc._handle))
        if not self.assign_handle(handle, pid=proc.pid):
            return False
        if ctypes.WinDLL("ntdll").NtResumeProcess(handle) != 0:
            self.last_error = f"Reprise du processus {proc.pid} refusee."
            return False
        return True

    def terminate(self, exit_code: int = 1) -> bool:
        """Termine au niveau noyau tous les processus rattaches au Job Object."""
        if not self._handle:
            return False
        try:
            k32 = self._ensure_kernel32()
            ok = bool(k32.TerminateJobObject(self._handle, int(exit_code)))
            if not ok:
                self.last_error = f"TerminateJobObject a echoue (code={_last_error_code()})."
            return ok
        except (OSError, RuntimeError) as exc:
            self.last_error = str(exc)
            return False

    def close(self) -> None:
        """Ferme le handle du job (declenche aussi KILL_ON_JOB_CLOSE si actif)."""
        if not self._handle:
            return
        handle = self._handle
        self._handle = None
        self.assigned = False
        try:
            k32 = self._ensure_kernel32()
            k32.CloseHandle(handle)
        except (OSError, RuntimeError):
            pass

    def __enter__(self) -> WindowsJobObject:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()


class JobBoundProcess:
    """Adaptateur minimal compatible Popen pour un processus Windows lance suspendu dans un Job."""

    def __init__(
        self,
        *,
        pid: int,
        proc_handle: Any,
        stdout: BinaryIO | None,
        stderr: BinaryIO | None,
        kernel32: Any,
    ) -> None:
        self.pid = int(pid)
        self._proc_handle: Any = proc_handle
        self.stdout = stdout
        self.stderr = stderr
        self._k32 = kernel32
        self.returncode: int | None = None

    def poll(self) -> int | None:
        if self.returncode is not None:
            return self.returncode
        if not self._proc_handle:
            return self.returncode
        wait_res = int(self._k32.WaitForSingleObject(self._proc_handle, 0))
        if wait_res == WAIT_TIMEOUT:
            return None
        if wait_res == WAIT_OBJECT_0:
            code = ctypes.c_uint32(0)
            if self._k32.GetExitCodeProcess(self._proc_handle, ctypes.byref(code)):
                self.returncode = int(code.value)
            else:
                self.returncode = -1
            return self.returncode
        return None

    def send_signal(self, _sig: int) -> None:
        # CTRL_BREAK_EVENT == 1 sous Windows, cible le groupe de processus cree.
        self._k32.GenerateConsoleCtrlEvent(1, self.pid)

    def terminate(self) -> None:
        if self._proc_handle and self.poll() is None:
            self._k32.TerminateProcess(self._proc_handle, 1)

    def kill(self) -> None:
        self.terminate()

    def close_process_handle(self) -> None:
        if self._proc_handle:
            handle = self._proc_handle
            self._proc_handle = None
            try:
                self._k32.CloseHandle(handle)
            except OSError:
                pass


def spawn_in_job_suspended(
    argv: Sequence[str],
    *,
    cwd: str,
    env: dict[str, str],
    job: WindowsJobObject,
    container: Any = None,
) -> JobBoundProcess:
    """Lance un processus Windows suspendu, le rattache au Job Object puis le reprend.

    Leve ``JobLaunchError`` si le confinement ou la creation echoue; le processus
    suspendu est alors termine immediatement sans jamais executer une instruction.
    """
    if os.name != "nt":
        raise JobLaunchError("spawn_in_job_suspended disponible uniquement sous Windows.")
    import _winapi
    import msvcrt

    k32 = _load_kernel32()
    if not job._handle:
        raise JobLaunchError(job.last_error or "Job Object non initialise.")

    out_read, out_write = _winapi.CreatePipe(None, 0)
    err_read, err_write = _winapi.CreatePipe(None, 0)
    nul_handle = None
    child_handles_open = True
    pi = _ProcessInformation()
    resumed = False

    def _safe_close_win(h: Any) -> None:
        if h and h != wintypes.HANDLE(-1).value:
            try:
                k32.CloseHandle(h)
            except OSError:
                pass

    try:
        # Rend uniquement les extremites d'ecriture heritables par le processus enfant.
        k32.SetHandleInformation(out_write, HANDLE_FLAG_INHERIT, HANDLE_FLAG_INHERIT)
        k32.SetHandleInformation(err_write, HANDLE_FLAG_INHERIT, HANDLE_FLAG_INHERIT)
        k32.SetHandleInformation(out_read, HANDLE_FLAG_INHERIT, 0)
        k32.SetHandleInformation(err_read, HANDLE_FLAG_INHERIT, 0)

        nul_handle = k32.CreateFileW(
            "NUL",
            GENERIC_READ,
            FILE_SHARE_READ | FILE_SHARE_WRITE,
            None,
            OPEN_EXISTING,
            0,
            None,
        )
        if not nul_handle or nul_handle == wintypes.HANDLE(-1).value:
            raise JobLaunchError(f"Ouverture de NUL impossible (code={_last_error_code()}).")
        k32.SetHandleInformation(nul_handle, HANDLE_FLAG_INHERIT, HANDLE_FLAG_INHERIT)

        extended = _StartupInfoExW()
        si = extended.StartupInfo
        si.cb = ctypes.sizeof(si)
        si.dwFlags = STARTF_USESTDHANDLES
        si.hStdInput = nul_handle
        si.hStdOutput = out_write
        si.hStdError = err_write

        cmdline_str = subprocess.list2cmdline(list(argv))
        cmdline_buf = ctypes.create_unicode_buffer(cmdline_str)
        env_buf = _build_windows_env_block(env)
        flags = CREATE_SUSPENDED | CREATE_NEW_PROCESS_GROUP | CREATE_UNICODE_ENVIRONMENT | CREATE_NO_WINDOW
        kept = None      # must outlive the call
        if container is not None:
            if not job.restrict():
                raise JobLaunchError(f"Restrictions du processus refusees (code={_last_error_code()}).")
            attributes, kept = _attributes(k32, container, (nul_handle, out_write, err_write))
            si.cb = ctypes.sizeof(extended)
            extended.lpAttributeList = ctypes.cast(attributes, ctypes.c_void_p)
            flags |= EXTENDED_STARTUPINFO_PRESENT

        ok = k32.CreateProcessW(
            None,
            cmdline_buf,
            None,
            None,
            True,
            flags,
            ctypes.byref(env_buf),
            cwd,
            ctypes.cast(ctypes.byref(extended), ctypes.POINTER(_StartupInfoW)),
            ctypes.byref(pi),
        )
        if not ok:
            raise JobLaunchError(f"CreateProcessW a echoue (code={_last_error_code()}).")

        # Ferme immediatement les extremites enfant cote parent pour permettre EOF.
        _safe_close_win(out_write)
        _safe_close_win(err_write)
        _safe_close_win(nul_handle)
        child_handles_open = False

        # Rattachement AU JOB AVANT ResumeThread: zero fenetre d'execution non confinee.
        if not job.assign_handle(pi.hProcess, pid=int(pi.dwProcessId)):
            k32.TerminateProcess(pi.hProcess, 1)
            raise JobLaunchError(job.last_error or "Echec de AssignProcessToJobObject avant reprise.")

        resume_res = int(k32.ResumeThread(pi.hThread))
        if resume_res == 0xFFFFFFFF:
            k32.TerminateProcess(pi.hProcess, 1)
            raise JobLaunchError(f"ResumeThread a echoue (code={_last_error_code()}).")
        resumed = True
        _safe_close_win(pi.hThread)
        pi.hThread = None

        out_fd = msvcrt.open_osfhandle(out_read, os.O_RDONLY)
        out_read = 0
        err_fd = msvcrt.open_osfhandle(err_read, os.O_RDONLY)
        err_read = 0
        stdout_stream = os.fdopen(out_fd, "rb", closefd=True)
        stderr_stream = os.fdopen(err_fd, "rb", closefd=True)

        return JobBoundProcess(
            pid=int(pi.dwProcessId),
            proc_handle=pi.hProcess,
            stdout=stdout_stream,
            stderr=stderr_stream,
            kernel32=k32,
        )
    except Exception:
        if pi.hThread:
            _safe_close_win(pi.hThread)
        if pi.hProcess:
            if not resumed:
                try:
                    k32.TerminateProcess(pi.hProcess, 1)
                except OSError:
                    pass
            _safe_close_win(pi.hProcess)
        if child_handles_open:
            _safe_close_win(out_write)
            _safe_close_win(err_write)
            _safe_close_win(nul_handle)
        _safe_close_win(out_read)
        _safe_close_win(err_read)
        raise


class Awake:
    """Empeche la mise en veille automatique pendant un travail surveille, et mesure celle qui a eu lieu quand meme.

    Sur Windows, l'horloge monotone avance pendant la veille : au reveil, un outil intact paraitrait
    muet depuis des heures. L'ecran peut s'eteindre ; fermer le capot met toujours le PC en veille.
    """

    GAP_S = 30.0  # la boucle de surveillance passe plusieurs fois par seconde : un tel trou est une veille

    def __enter__(self) -> "Awake":
        self._ask(0x80000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED, pour ce seul fil
        self._last = time.monotonic()
        return self

    def __exit__(self, *_: Any) -> None:
        self._ask(0x80000000)

    def slept(self) -> float:
        """Secondes de veille depuis le dernier appel, 0 en temps normal."""
        now = time.monotonic()
        gap, self._last = now - self._last, now
        return gap if gap > self.GAP_S else 0.0

    @staticmethod
    def _ask(flags: int) -> None:
        if os.name == "nt":
            ctypes.windll.kernel32.SetThreadExecutionState(ctypes.c_uint(flags))
