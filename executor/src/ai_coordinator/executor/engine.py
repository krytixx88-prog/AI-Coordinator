"""Moteur principal de l'executeur local automatise pour AI Coordinator."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import signal
import threading
import time
from typing import Any, Callable
import uuid

from .config import ExecutorConfig
from .git_ops import GitError, inspect_repo_state, verify_and_fast_forward
from .lock import ExecutorLock, LockError, read_lock_info
from .report import build_environment_info, redact_secrets, utc_now_iso, write_report
from .runner import CommandResult, run_allowlisted_command
from .state import ExecutorState, StateStore


@dataclass(frozen=True)
class ExecutionOutcome:
    """Resume retourne par un cycle run_once()."""

    status: str
    report: dict[str, Any]
    report_path: Path | None

    @property
    def exit_code(self) -> int:
        if self.status in {
            "passed",
            "skipped_up_to_date",
            "skipped_already_tested",
            "dry_run_clean",
        }:
            return 0
        if self.status == "interrupted":
            return 130
        if self.status == "concurrent_change":
            return 4
        if self.status in {
            "skipped_wrong_branch",
            "skipped_dirty",
            "skipped_diverged",
            "skipped_ahead",
            "skipped_locked",
        }:
            return 3
        return 1


class LocalExecutor:
    """Executeur local reutilisable (manuel par defaut, surveillance sur demande explicite)."""

    def __init__(
        self,
        config: ExecutorConfig,
        *,
        stop_event: threading.Event | None = None,
        on_report: Callable[[ExecutionOutcome], None] | None = None,
    ) -> None:
        self.config = config
        self.stop_event = stop_event if stop_event is not None else threading.Event()
        self.on_report = on_report
        self.lock_path = self.config.state_dir / "executor.lock"
        self.state_store = StateStore(self.config.state_dir / "state.json")

    def request_stop(self) -> None:
        """Demande un arret propre immediat du cycle ou de la surveillance en cours."""
        self.stop_event.set()

    def _base_report(self, *, mode: str, run_id: str, started_at: str) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "run_id": run_id,
            "mode": mode,
            "started_at": started_at,
            "finished_at": None,
            "duration_s": 0.0,
            "repo_path": str(self.config.repo_path),
            "remote": self.config.remote,
            "expected_branch": self.config.branch,
            "active_branch": None,
            "previous_commit": None,
            "remote_commit": None,
            "tested_commit": None,
            "commit_before": None,
            "commit_after": None,
            "branch_after": None,
            "concurrent_change_detected": False,
            "repo_dirty_after_tests": False,
            "confinement_ok": True,
            "cleanup_ok": True,
            "updated": False,
            "commands_fingerprint": self.config.commands_fingerprint(),
            "status": "pending",
            "resumed_after_interruption": False,
            "previous_interruption": None,
            "commands": [],
            "errors": [],
            "warnings": [],
            "environment": build_environment_info(),
        }

    def _finalize(
        self,
        report: dict[str, Any],
        start_mono: float,
        *,
        status: str,
        save_report: bool = True,
    ) -> ExecutionOutcome:
        report["status"] = status
        report["finished_at"] = utc_now_iso()
        report["duration_s"] = round(time.monotonic() - start_mono, 3)
        report["errors"] = [redact_secrets(str(e)) for e in report["errors"]]
        report["warnings"] = [redact_secrets(str(w)) for w in report["warnings"]]
        report_path: Path | None = None
        if save_report:
            report_path = write_report(self.config.reports_dir, report)
        outcome = ExecutionOutcome(status=status, report=report, report_path=report_path)
        if self.on_report is not None:
            self.on_report(outcome)
        return outcome

    def run_once(
        self,
        *,
        mode: str = "manual",
        force: bool = False,
        dry_run: bool = False,
    ) -> ExecutionOutcome:
        """Execute un seul cycle complet: verrou -> Git ff-only -> deduplication -> tests -> JSON."""
        run_id = uuid.uuid4().hex
        started_at = utc_now_iso()
        start_mono = time.monotonic()
        report = self._base_report(mode=mode, run_id=run_id, started_at=started_at)

        lock = ExecutorLock(self.lock_path)
        try:
            lock.acquire()
        except LockError:
            holder = read_lock_info(self.lock_path)
            msg = "Une autre execution est deja en cours (verrou actif)."
            if holder:
                msg += f" PID={holder.get('pid')} depuis {holder.get('acquired_at')}."
            report["errors"].append(msg)
            return self._finalize(report, start_mono, status="skipped_locked", save_report=not dry_run)

        state = ExecutorState()
        run_started_commands = False
        cleanup_confirmed_for_run = False
        overall_status = "pending"
        try:
            state, warn = self.state_store.load()
            if warn:
                report["warnings"].append(warn)

            if state.in_progress is not None and not force:
                cleanup_failed = bool(state.in_progress.get("cleanup_failed"))
                cleanup_confirmed = state.in_progress.get("cleanup_confirmed") is True
                if cleanup_failed or not cleanup_confirmed:
                    report["cleanup_ok"] = False
                    report["previous_interruption"] = state.in_progress
                    if cleanup_failed:
                        report["errors"].append(
                            "Surveillance suspendue suite a un echec de nettoyage precedent. "
                            "Intervention explicite requise (verifiez processus/flux restants puis relancez avec --force)."
                        )
                    else:
                        report["errors"].append(
                            "Surveillance suspendue suite a une execution precedente interrompue "
                            "dont le nettoyage n'a pas pu etre confirme. "
                            "Intervention explicite requise (verifiez processus/flux restants puis relancez avec --force)."
                        )
                    return self._finalize(
                        report, start_mono, status="cleanup_suspended", save_report=not dry_run
                    )

            if state.in_progress is not None:
                report["resumed_after_interruption"] = True
                report["previous_interruption"] = state.in_progress
                report["warnings"].append(
                    "Execution precedente interrompue detectee: reprise automatique sur le commit courant."
                )

            try:
                git_res = verify_and_fast_forward(
                    self.config.repo_path,
                    remote=self.config.remote,
                    expected_branch=self.config.branch,
                    git_executable=self.config.git_executable,
                    timeout_s=self.config.git_timeout_s,
                    allow_hooks=self.config.allow_hooks,
                    dry_run=dry_run,
                )
            except GitError as exc:
                report["errors"].append(str(exc))
                return self._finalize(report, start_mono, status="error", save_report=not dry_run)

            report["active_branch"] = git_res.active_branch
            report["previous_commit"] = git_res.previous_commit
            report["remote_commit"] = git_res.remote_commit
            report["updated"] = git_res.updated

            if not git_res.ok:
                if git_res.error:
                    report["errors"].append(git_res.error)
                if git_res.dirty_entries:
                    report["warnings"].append(
                        "Fichiers concernes: " + ", ".join(git_res.dirty_entries)
                    )
                return self._finalize(
                    report, start_mono, status=git_res.status, save_report=not dry_run
                )

            target_commit = git_res.remote_commit or git_res.previous_commit
            report["tested_commit"] = target_commit
            report["commit_before"] = target_commit

            if dry_run:
                return self._finalize(report, start_mono, status="dry_run_clean", save_report=False)

            fingerprint = self.config.commands_fingerprint()
            if (
                not force
                and not git_res.updated
                and target_commit is not None
                and state.already_tested(target_commit, fingerprint)
            ):
                skip_status = "skipped_already_tested"
                return self._finalize(report, start_mono, status=skip_status, save_report=True)

            # Pose un marqueur d'execution en cours (nettoyage non encore confirme)
            # pour detecter tout arret brutal / coupure et bloquer la reprise automatique.
            state.in_progress = {
                "run_id": run_id,
                "commit": target_commit,
                "pid": os.getpid(),
                "started_at": started_at,
                "commands_fingerprint": fingerprint,
                "cleanup_failed": False,
                "cleanup_confirmed": False,
            }
            self.state_store.save(state)
            run_started_commands = True

            command_results: list[CommandResult] = []
            overall_status = "passed"
            for spec in self.config.commands:
                if self.stop_event.is_set():
                    overall_status = "interrupted"
                    report["errors"].append("Arret propre demande avant la commande suivante.")
                    break
                res = run_allowlisted_command(
                    spec,
                    repo_path=self.config.repo_path,
                    stop_event=self.stop_event,
                    graceful_stop_s=self.config.graceful_stop_s,
                    max_output_bytes=self.config.max_output_bytes,
                )
                command_results.append(res)
                if not res.confinement_ok:
                    report["confinement_ok"] = False
                    if res.confinement_error:
                        report["errors"].append(f"[{res.id}] {res.confinement_error}")
                if not res.cleanup_ok:
                    report["cleanup_ok"] = False
                for cw in res.cleanup_warnings:
                    report["warnings"].append(f"[{res.id}] {cw}")
                if not res.cleanup_ok:
                    report["errors"].append(
                        f"[{res.id}] Echec du nettoyage: arret des commandes suivantes "
                        "et suspension de la surveillance jusqu'a intervention explicite."
                    )
                    if res.status == "interrupted":
                        overall_status = "interrupted"
                    else:
                        overall_status = "cleanup_failed"
                    if res.error and res.error != res.confinement_error:
                        report["errors"].append(f"[{res.id}] {res.error}")
                    if isinstance(state.in_progress, dict):
                        state.in_progress["cleanup_failed"] = True
                        state.in_progress["cleanup_confirmed"] = False
                        state.in_progress["cleanup_failed_command"] = res.id
                        state.last_status = overall_status
                        self.state_store.save(state)
                    break
                if res.status == "interrupted":
                    overall_status = "interrupted"
                    if res.error:
                        report["errors"].append(f"[{res.id}] {res.error}")
                    break
                if res.status != "passed" or not res.confinement_ok:
                    overall_status = "failed"
                    if res.error and res.error != res.confinement_error:
                        report["errors"].append(f"[{res.id}] {res.error}")

            cleanup_confirmed_for_run = bool(report["cleanup_ok"])
            report["commands"] = [r.to_dict() for r in command_results]

            # Verification du commit et de la branche apres les tests pour detecter tout changement concurrent.
            if overall_status not in {"interrupted", "cleanup_failed"}:
                after_snap = inspect_repo_state(
                    self.config.repo_path,
                    git_executable=self.config.git_executable,
                    timeout_s=self.config.git_timeout_s,
                    allow_hooks=self.config.allow_hooks,
                )
                report["commit_after"] = after_snap.commit
                report["branch_after"] = after_snap.branch
                if after_snap.dirty_entries:
                    report["repo_dirty_after_tests"] = True
                    report["warnings"].append(
                        "Le depot n'est plus propre apres les tests: "
                        + ", ".join(after_snap.dirty_entries)
                    )
                if (
                    after_snap.error is not None
                    or after_snap.commit != target_commit
                    or after_snap.branch != self.config.branch
                ):
                    report["concurrent_change_detected"] = True
                    overall_status = "concurrent_change"
                    if after_snap.error is not None:
                        report["errors"].append(
                            f"Impossible de confirmer le commit apres tests: {after_snap.error}"
                        )
                    else:
                        report["errors"].append(
                            "Changement concurrent detecte pendant les tests: "
                            f"avant=({self.config.branch}, {target_commit}), "
                            f"apres=({after_snap.branch}, {after_snap.commit})."
                        )

            outcome = self._finalize(report, start_mono, status=overall_status, save_report=True)

            if (
                overall_status in {"interrupted", "concurrent_change", "cleanup_failed"}
                or not report["cleanup_ok"]
            ):
                # Ne marque pas le commit comme teste afin qu'il soit re-verifie apres intervention.
                if isinstance(state.in_progress, dict):
                    if not report["cleanup_ok"] or not cleanup_confirmed_for_run:
                        state.in_progress["cleanup_failed"] = True
                        state.in_progress["cleanup_confirmed"] = False
                    else:
                        state.in_progress["cleanup_failed"] = False
                        state.in_progress["cleanup_confirmed"] = True
                state.last_status = overall_status
                state.last_report_path = str(outcome.report_path) if outcome.report_path else None
                state.last_finished_at = report["finished_at"]
            else:
                state.in_progress = None
                state.last_tested_commit = target_commit
                state.last_tested_fingerprint = fingerprint
                state.last_status = overall_status
                state.last_report_path = str(outcome.report_path) if outcome.report_path else None
                state.last_finished_at = report["finished_at"]

            state.append_history(
                {
                    "run_id": run_id,
                    "commit": target_commit,
                    "status": overall_status,
                    "duration_s": report["duration_s"],
                    "finished_at": report["finished_at"],
                    "report_path": str(outcome.report_path) if outcome.report_path else None,
                },
                max_history=self.config.max_history,
            )
            self.state_store.save(state)
            return outcome
        except Exception as exc:
            report["errors"].append(f"Erreur inattendue: {type(exc).__name__}: {exc}")
            if (
                run_started_commands
                and isinstance(state.in_progress, dict)
                and state.in_progress.get("run_id") == run_id
                and not cleanup_confirmed_for_run
            ):
                report["cleanup_ok"] = False
                state.in_progress["cleanup_failed"] = True
                state.in_progress["cleanup_confirmed"] = False
                state.last_status = (
                    "cleanup_failed" if overall_status == "cleanup_failed" else "interrupted"
                )
                try:
                    self.state_store.save(state)
                except Exception as save_exc:
                    report["errors"].append(
                        f"Impossible de persister l'etat de securite: {type(save_exc).__name__}: {save_exc}"
                    )
            return self._finalize(report, start_mono, status="error", save_report=True)
        except BaseException:
            if (
                run_started_commands
                and isinstance(state.in_progress, dict)
                and state.in_progress.get("run_id") == run_id
                and not cleanup_confirmed_for_run
            ):
                state.in_progress["cleanup_failed"] = True
                state.in_progress["cleanup_confirmed"] = False
                state.last_status = (
                    "cleanup_failed" if overall_status == "cleanup_failed" else "interrupted"
                )
                try:
                    self.state_store.save(state)
                except Exception:
                    pass
            raise
        finally:
            lock.release()

    def watch(
        self,
        *,
        interval_s: float | None = None,
        max_cycles: int | None = None,
        force_first: bool = False,
    ) -> list[ExecutionOutcome]:
        """Surveille le depot a frequence configurable jusqu'a arret propre ou max_cycles."""
        poll_s = interval_s if interval_s is not None else self.config.poll_interval_s
        if poll_s <= 0:
            raise ValueError("L'intervalle de surveillance doit etre > 0 seconde.")

        outcomes: list[ExecutionOutcome] = []
        installed = self._install_signal_handlers()
        try:
            cycle = 0
            while not self.stop_event.is_set():
                cycle += 1
                outcome = self.run_once(mode="watch", force=(force_first and cycle == 1))
                outcomes.append(outcome)
                if len(outcomes) > self.config.max_history:
                    del outcomes[: len(outcomes) - self.config.max_history]
                if (
                    not outcome.report.get("cleanup_ok", True)
                    or outcome.status in {"cleanup_failed", "cleanup_suspended"}
                ):
                    self.request_stop()
                    break
                if max_cycles is not None and cycle >= max_cycles:
                    break
                if self.stop_event.is_set():
                    break
                self.stop_event.wait(timeout=poll_s)
        finally:
            self._restore_signal_handlers(installed)
        return outcomes

    def _install_signal_handlers(self) -> list[tuple[int, Any]]:
        if threading.current_thread() is not threading.main_thread():
            return []
        previous: list[tuple[int, Any]] = []

        def _handler(_signum: int, _frame: Any) -> None:
            self.request_stop()

        candidate_names = ("SIGINT", "SIGTERM", "SIGBREAK")
        for name in candidate_names:
            sig = getattr(signal, name, None)
            if sig is None:
                continue
            try:
                old = signal.getsignal(sig)
                signal.signal(sig, _handler)
                previous.append((sig, old))
            except (OSError, ValueError):
                continue
        return previous

    @staticmethod
    def _restore_signal_handlers(previous: list[tuple[int, Any]]) -> None:
        for sig, handler in previous:
            try:
                signal.signal(sig, handler)
            except (OSError, ValueError):
                pass
