"""Adaptateur mince reutilisant directement ai_coordinator.executor (aucune reimplementation)."""

from __future__ import annotations

import json
from pathlib import Path
import threading
from typing import Any

from ..models import (
    ConfigValidationResult,
    ExecutorActionResult,
    ProjectLiveSnapshot,
    ProjectRecord,
    ReportSummary,
)


def _import_executor() -> Any:
    try:
        from ai_coordinator import executor as exec_mod
    except ImportError as exc:
        raise RuntimeError(
            "Le module ai_coordinator.executor est introuvable dans PYTHONPATH. "
            "Ajoutez le dossier src/ d'ai-coordinator-executor a PYTHONPATH."
        ) from exc
    return exec_mod


class ExecutorAdapter:
    """Pont exclusif entre la couche GUI et le moteur existant ai_coordinator.executor."""

    def __init__(self, *, max_reports: int = 50) -> None:
        self.max_reports = max_reports

    def is_available(self) -> bool:
        try:
            _import_executor()
            return True
        except RuntimeError:
            return False

    def validate_config(self, config_path: str | Path) -> ConfigValidationResult:
        if not str(config_path).strip():
            return ConfigValidationResult(
                valid=False,
                config_path="",
                error="Aucune configuration TOML fournie.",
            )
        target = Path(config_path)
        try:
            exec_mod = _import_executor()
        except RuntimeError as exc:
            return ConfigValidationResult(
                valid=False,
                config_path=str(target),
                error=str(exc),
            )

        if not target.is_file():
            return ConfigValidationResult(
                valid=False,
                config_path=str(target),
                error=f"Fichier de configuration introuvable: {target}",
            )
        try:
            cfg = exec_mod.load_config(target)
        except exec_mod.ConfigError as exc:
            # Un TOML sans aucune clé de l'exécuteur (pyproject.toml…) est une
            # configuration du projet : on le signale sans effacer le chemin.
            est_projet = False
            try:
                import tomllib
                from dataclasses import fields

                brut = tomllib.loads(target.read_text(encoding="utf-8"))
                cles = {f.name for f in fields(exec_mod.ExecutorConfig)} | {"commands"}
                est_projet = isinstance(brut, dict) and not (set(brut) & cles)
            except Exception:
                est_projet = False
            return ConfigValidationResult(
                valid=False,
                config_path=str(target),
                error=("Configuration du projet, non utilisée par l'exécuteur AI Coordinator."
                       if est_projet else str(exc)),
                est_config_projet=est_projet,
            )
        except Exception as exc:
            return ConfigValidationResult(
                valid=False,
                config_path=str(target),
                error=f"Erreur lors du chargement: {type(exc).__name__}: {exc}",
            )

        return ConfigValidationResult(
            valid=True,
            config_path=str(cfg.config_path or target),
            repo_path=str(cfg.repo_path),
            remote=cfg.remote,
            branch=cfg.branch,
            state_dir=str(cfg.state_dir),
            reports_dir=str(cfg.reports_dir),
            command_ids=tuple(spec.id for spec in cfg.commands),
            commands_fingerprint=cfg.commands_fingerprint(),
            allowed_repos_count=len(cfg.allowed_repos),
            poll_interval_s=cfg.poll_interval_s,
            isolated_from_repo=not cfg.allow_config_inside_repo,
        )

    def inspect_project(self, project: ProjectRecord) -> ProjectLiveSnapshot:
        validation = self.validate_config(project.config_path)
        if not validation.valid:
            return ProjectLiveSnapshot(project=project, validation=validation)

        exec_mod = _import_executor()
        cfg = exec_mod.load_config(project.config_path)

        git_snap = exec_mod.inspect_repo_state(
            cfg.repo_path,
            git_executable=cfg.git_executable,
            timeout_s=cfg.git_timeout_s,
            allow_hooks=cfg.allow_hooks,
        )

        state_store = exec_mod.StateStore(cfg.state_dir / "state.json")
        state, state_warning = state_store.load()

        lock_path = cfg.state_dir / "executor.lock"
        locked = bool(exec_mod.is_locked(lock_path))
        lock_info = exec_mod.read_lock_info(lock_path) if locked else None

        in_progress = state.in_progress
        cleanup_failed = bool(isinstance(in_progress, dict) and in_progress.get("cleanup_failed"))
        cleanup_unconfirmed = bool(
            isinstance(in_progress, dict) and in_progress.get("cleanup_confirmed") is not True
        )
        suspended = bool(in_progress is not None and (cleanup_failed or cleanup_unconfirmed))

        reports = self.list_reports(cfg.reports_dir)
        last_duration: float | None = None
        if reports:
            last_duration = reports[0].duration_s

        last_status = state.last_status or (reports[0].status if reports else "unknown")

        return ProjectLiveSnapshot(
            project=project,
            validation=validation,
            git_branch=git_snap.branch,
            git_commit=git_snap.commit,
            git_dirty_entries=tuple(git_snap.dirty_entries),
            git_error=git_snap.error,
            last_status=last_status,
            last_tested_commit=state.last_tested_commit,
            last_finished_at=state.last_finished_at,
            last_duration_s=last_duration,
            last_report_path=state.last_report_path,
            in_progress=dict(in_progress) if isinstance(in_progress, dict) else None,
            cleanup_failed=cleanup_failed,
            cleanup_unconfirmed=cleanup_unconfirmed,
            suspended=suspended,
            locked=locked,
            lock_info=dict(lock_info) if isinstance(lock_info, dict) else None,
            state_warning=state_warning,
            report_count=len(reports),
        )

    def list_reports(self, reports_dir: str | Path | None) -> tuple[ReportSummary, ...]:
        if not reports_dir:
            return ()
        directory = Path(reports_dir)
        if not directory.is_dir():
            return ()

        summaries: list[ReportSummary] = []
        json_files = sorted(
            (p for p in directory.glob("*.json") if p.name != "latest.json"),
            key=lambda p: p.name,
            reverse=True,
        )
        for path in json_files[: self.max_reports]:
            summary = self._parse_report_summary(path, is_latest=False)
            if summary is not None:
                summaries.append(summary)

        latest_path = directory / "latest.json"
        if not summaries and latest_path.is_file():
            latest = self._parse_report_summary(latest_path, is_latest=True)
            if latest is not None:
                summaries.append(latest)

        return tuple(summaries)

    def read_report(self, report_path: str | Path) -> dict[str, Any]:
        target = Path(report_path)
        raw = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"Format de rapport invalide: {target}")
        return raw

    def _parse_report_summary(self, path: Path, *, is_latest: bool) -> ReportSummary | None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        if not isinstance(data, dict):
            return None
        commands = data.get("commands") if isinstance(data.get("commands"), list) else []
        errors = data.get("errors") if isinstance(data.get("errors"), list) else []
        warnings = data.get("warnings") if isinstance(data.get("warnings"), list) else []
        duration_raw = data.get("duration_s", 0.0)
        try:
            duration_s = float(duration_raw)
        except (TypeError, ValueError):
            duration_s = 0.0
        return ReportSummary(
            path=str(path),
            filename=path.name,
            run_id=str(data.get("run_id", "")),
            mode=str(data.get("mode", "manual")),
            status=str(data.get("status", "unknown")),
            started_at=data.get("started_at") if isinstance(data.get("started_at"), str) else None,
            finished_at=(
                data.get("finished_at") if isinstance(data.get("finished_at"), str) else None
            ),
            duration_s=duration_s,
            tested_commit=(
                data.get("tested_commit") if isinstance(data.get("tested_commit"), str) else None
            ),
            active_branch=(
                data.get("active_branch") if isinstance(data.get("active_branch"), str) else None
            ),
            confinement_ok=bool(data.get("confinement_ok", True)),
            cleanup_ok=bool(data.get("cleanup_ok", True)),
            concurrent_change_detected=bool(data.get("concurrent_change_detected", False)),
            repo_dirty_after_tests=bool(data.get("repo_dirty_after_tests", False)),
            command_count=len(commands),
            error_count=len(errors),
            warning_count=len(warnings),
            is_latest=is_latest,
        )

    def run_action(
        self,
        config_path: str | Path,
        *,
        action: str,
        stop_event: threading.Event | None = None,
    ) -> ExecutorActionResult:
        """Execute une action explicite en deleguant integralement a LocalExecutor."""
        if action not in {"dry_run", "run_once", "force_resume"}:
            return ExecutorActionResult(
                ok=False,
                action=action,
                status="error",
                exit_code=1,
                message=f"Action non reconnue: {action}",
                errors=(f"Action non autorisee: {action}",),
            )
        try:
            exec_mod = _import_executor()
            cfg = exec_mod.load_config(config_path)
            executor = exec_mod.LocalExecutor(cfg, stop_event=stop_event)
            if action == "dry_run":
                outcome = executor.run_once(mode="manual", dry_run=True, force=False)
            elif action == "force_resume":
                outcome = executor.run_once(mode="manual", dry_run=False, force=True)
            else:
                outcome = executor.run_once(mode="manual", dry_run=False, force=False)
        except Exception as exc:
            return ExecutorActionResult(
                ok=False,
                action=action,
                status="error",
                exit_code=1,
                message=f"Echec lors de l'appel a l'executeur: {type(exc).__name__}: {exc}",
                errors=(str(exc),),
            )

        report = outcome.report if isinstance(outcome.report, dict) else {}
        errors = tuple(str(e) for e in report.get("errors", []))
        warnings = tuple(str(w) for w in report.get("warnings", []))
        ok = outcome.exit_code == 0
        summary_msg = f"Action '{action}' terminee avec le statut '{outcome.status}' (code {outcome.exit_code})."
        return ExecutorActionResult(
            ok=ok,
            action=action,
            status=outcome.status,
            exit_code=outcome.exit_code,
            message=summary_msg,
            report_path=str(outcome.report_path) if outcome.report_path else None,
            report=report,
            errors=errors,
            warnings=warnings,
        )

    def redact(self, text: str) -> str:
        try:
            exec_mod = _import_executor()
        except RuntimeError:
            return text
        return str(exec_mod.redact_secrets(text))
