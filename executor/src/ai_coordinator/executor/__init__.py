"""Executeur local automatise pour Windows, reutilisable dans AI Coordinator."""

from .config import CommandSpec, ConfigError, ExecutorConfig, config_from_dict, load_config
from .engine import ExecutionOutcome, LocalExecutor
from .git_ops import GitCheckResult, GitError, GitSnapshot, inspect_repo_state, verify_and_fast_forward
from .lock import ExecutorLock, LockError, is_locked, read_lock_info
from .report import redact_secrets, tail_utf8, write_report
from .runner import CommandResult, run_allowlisted_command
from .state import ExecutorState, StateStore, atomic_write_json

__all__ = [
    "CommandResult",
    "CommandSpec",
    "ConfigError",
    "ExecutionOutcome",
    "ExecutorConfig",
    "ExecutorLock",
    "ExecutorState",
    "GitCheckResult",
    "GitError",
    "GitSnapshot",
    "LocalExecutor",
    "LockError",
    "StateStore",
    "atomic_write_json",
    "config_from_dict",
    "inspect_repo_state",
    "is_locked",
    "load_config",
    "read_lock_info",
    "redact_secrets",
    "run_allowlisted_command",
    "tail_utf8",
    "verify_and_fast_forward",
    "write_report",
]
