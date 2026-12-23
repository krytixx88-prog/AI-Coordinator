"""Interface en ligne de commande de l'executeur local (manuel par defaut)."""

from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
from typing import Sequence

from .config import ConfigError, load_config
from .engine import ExecutionOutcome, LocalExecutor
from .lock import is_locked, read_lock_info
from .state import StateStore


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m ai_coordinator.executor",
        description=(
            "Executeur local automatise pour Windows (manuel par defaut, "
            "surveillance continue uniquement avec --watch)."
        ),
    )
    parser.add_argument(
        "--config",
        required=True,
        help="Chemin du fichier de configuration local (.toml ou .json), hors depot surveille.",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Active explicitement la surveillance continue de la branche distante.",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=None,
        help="Frequence de verification en secondes en mode --watch (defaut: config).",
    )
    parser.add_argument(
        "--max-cycles",
        type=int,
        default=None,
        help="Nombre maximal de cycles en mode --watch (optionnel, utile pour tests).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-execute les tests meme si le commit a deja ete teste (respecte toujours Git/verrou).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Verifie branche et proprete sans fetch, sans merge et sans lancer de tests.",
    )
    parser.add_argument(
        "--check-config",
        action="store_true",
        help="Valide strictement la configuration locale puis quitte.",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Affiche l'etat persiste et l'etat du verrou en lecture seule.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Affiche le resume sur stdout au format JSON.",
    )
    return parser


def _print_outcome(outcome: ExecutionOutcome, *, as_json: bool) -> None:
    if as_json:
        payload = {
            "status": outcome.status,
            "tested_commit": outcome.report.get("tested_commit"),
            "updated": outcome.report.get("updated"),
            "duration_s": outcome.report.get("duration_s"),
            "report_path": str(outcome.report_path) if outcome.report_path else None,
            "errors": outcome.report.get("errors", []),
        }
        print(json.dumps(payload, ensure_ascii=False))
        return

    commit = outcome.report.get("tested_commit") or outcome.report.get("previous_commit") or "-"
    short_sha = commit[:12] if isinstance(commit, str) else "-"
    print(
        f"[{outcome.status}] commit={short_sha} duree={outcome.report.get('duration_s', 0):.2f}s"
    )
    if outcome.report_path is not None:
        print(f"Rapport: {outcome.report_path}")
    for err in outcome.report.get("errors", []):
        print(f"Erreur: {err}", file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(f"Configuration invalide: {exc}", file=sys.stderr)
        return 2

    if args.check_config:
        summary = {
            "status": "valid",
            "repo_path": str(config.repo_path),
            "allowed_repos": [str(p) for p in config.allowed_repos],
            "remote": config.remote,
            "branch": config.branch,
            "poll_interval_s": config.poll_interval_s,
            "commands": [c.id for c in config.commands],
            "commands_fingerprint": config.commands_fingerprint(),
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0

    if args.status:
        lock_path = config.state_dir / "executor.lock"
        state, warn = StateStore(config.state_dir / "state.json").load()
        payload = {
            "locked": is_locked(lock_path),
            "lock_info": read_lock_info(lock_path),
            "state": state.to_dict(),
            "warning": warn,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    if args.interval is not None and args.interval <= 0:
        print("L'option --interval doit etre > 0.", file=sys.stderr)
        return 2
    if args.max_cycles is not None and args.max_cycles < 1:
        print("L'option --max-cycles doit etre >= 1.", file=sys.stderr)
        return 2

    stop_event = threading.Event()
    executor = LocalExecutor(
        config,
        stop_event=stop_event,
        on_report=lambda out: _print_outcome(out, as_json=args.json),
    )

    if args.watch:
        if args.dry_run:
            print("L'option --dry-run n'est pas compatible avec --watch.", file=sys.stderr)
            return 2
        outcomes = executor.watch(
            interval_s=args.interval,
            max_cycles=args.max_cycles,
            force_first=args.force,
        )
        if not outcomes:
            return 130
        if any(o.status == "interrupted" for o in outcomes):
            return 130
        return outcomes[-1].exit_code

    # Mode manuel par defaut: installe les signaux pour un arret propre.
    previous: list[tuple[int, object]] = []
    if threading.current_thread() is threading.main_thread():
        for name in ("SIGINT", "SIGTERM", "SIGBREAK"):
            sig = getattr(signal, name, None)
            if sig is None:
                continue
            try:
                old = signal.getsignal(sig)
                signal.signal(sig, lambda _s, _f: executor.request_stop())
                previous.append((sig, old))
            except (OSError, ValueError):
                continue
    try:
        outcome = executor.run_once(mode="manual", force=args.force, dry_run=args.dry_run)
    finally:
        for sig, old in previous:
            try:
                signal.signal(sig, old)
            except (OSError, ValueError):
                pass
    return outcome.exit_code
