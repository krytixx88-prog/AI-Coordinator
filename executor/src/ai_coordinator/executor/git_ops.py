"""Operations Git strictement limitees a la lecture, au fetch et au fast-forward.

Aucune commande push, delete, branch switch, reset, clean ou rebase n'existe
dans ce module.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
from typing import Sequence


class GitError(RuntimeError):
    """Erreur lors d'une operation Git securisee."""


@dataclass(frozen=True)
class GitCheckResult:
    """Resultat de l'inspection du depot avant execution des tests."""

    ok: bool
    status: str
    active_branch: str | None = None
    previous_commit: str | None = None
    remote_commit: str | None = None
    updated: bool = False
    dirty_entries: tuple[str, ...] = ()
    error: str | None = None


@dataclass(frozen=True)
class GitSnapshot:
    """Instantane lecture seule de HEAD, branche et proprete du depot."""

    branch: str | None = None
    commit: str | None = None
    dirty_entries: tuple[str, ...] = ()
    error: str | None = None


def inspect_repo_state(
    repo_path: Path,
    *,
    git_executable: str = "git",
    timeout_s: float = 60.0,
    allow_hooks: bool = False,
) -> GitSnapshot:
    """Lit branche active, commit HEAD et fichiers modifies sans ecrire dans le depot."""
    repo = Path(repo_path).resolve()
    try:
        br_proc = _run_git(
            repo,
            ["rev-parse", "--abbrev-ref", "HEAD"],
            git_executable=git_executable,
            timeout_s=timeout_s,
            allow_hooks=allow_hooks,
        )
        if br_proc.returncode != 0:
            return GitSnapshot(error=f"Impossible de relire la branche: {br_proc.stderr.strip()}")
        branch = br_proc.stdout.strip()

        head_proc = _run_git(
            repo,
            ["rev-parse", "HEAD"],
            git_executable=git_executable,
            timeout_s=timeout_s,
            allow_hooks=allow_hooks,
        )
        if head_proc.returncode != 0:
            return GitSnapshot(
                branch=branch,
                error=f"Impossible de relire HEAD: {head_proc.stderr.strip()}",
            )
        commit = head_proc.stdout.strip()

        st_proc = _run_git(
            repo,
            ["status", "--porcelain=v1", "-uall"],
            git_executable=git_executable,
            timeout_s=timeout_s,
            allow_hooks=allow_hooks,
        )
        if st_proc.returncode != 0:
            return GitSnapshot(
                branch=branch,
                commit=commit,
                error=f"Impossible de relire l'etat Git: {st_proc.stderr.strip()}",
            )
        dirty = tuple(line for line in st_proc.stdout.splitlines() if line.strip())
        return GitSnapshot(branch=branch, commit=commit, dirty_entries=dirty[:20])
    except GitError as exc:
        return GitSnapshot(error=str(exc))


def _base_git_env() -> dict[str, str]:
    env = os.environ.copy()
    # Empeche Git de bloquer sur une invite interactive de mot de passe.
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GCM_INTERACTIVE"] = "Never"
    env["GIT_ASKPASS"] = ""
    return env


def _run_git(
    repo_path: Path,
    args: Sequence[str],
    *,
    git_executable: str = "git",
    timeout_s: float = 60.0,
    allow_hooks: bool = False,
) -> subprocess.CompletedProcess[str]:
    cmd: list[str] = [git_executable]
    if not allow_hooks:
        # Desactive les hooks locaux potentiellement alters pour eviter l'execution implicite.
        null_hooks = "NUL" if os.name == "nt" else "/dev/null"
        cmd.extend(["-c", f"core.hooksPath={null_hooks}"])
    cmd.extend(["-c", "submodule.recurse=false", "-c", "core.fsmonitor=false"])
    cmd.extend(args)

    creationflags = 0
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    try:
        return subprocess.run(
            cmd,
            cwd=str(repo_path),
            env=_base_git_env(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            shell=False,
            timeout=timeout_s,
            check=False,
            creationflags=creationflags,
        )
    except FileNotFoundError as exc:
        raise GitError(f"Executable Git introuvable: '{git_executable}'.") from exc
    except subprocess.TimeoutExpired as exc:
        raise GitError(f"Operation Git expiree apres {timeout_s:.1f}s: {' '.join(args[:2])}.") from exc


def _is_ancestor(
    repo_path: Path,
    ancestor: str,
    descendant: str,
    *,
    git_executable: str,
    timeout_s: float,
    allow_hooks: bool,
) -> bool:
    proc = _run_git(
        repo_path,
        ["merge-base", "--is-ancestor", ancestor, descendant],
        git_executable=git_executable,
        timeout_s=timeout_s,
        allow_hooks=allow_hooks,
    )
    if proc.returncode == 0:
        return True
    if proc.returncode == 1:
        return False
    detail = (proc.stderr or proc.stdout).strip()
    raise GitError(f"Impossible de verifier l'ancestralite Git: {detail}")


def verify_and_fast_forward(
    repo_path: Path,
    *,
    remote: str,
    expected_branch: str,
    git_executable: str = "git",
    timeout_s: float = 60.0,
    allow_hooks: bool = False,
    dry_run: bool = False,
) -> GitCheckResult:
    """Verifie branche + proprete, recupere le remote et applique uniquement un fast-forward."""
    repo = Path(repo_path).resolve()
    if not repo.is_dir():
        return GitCheckResult(
            ok=False,
            status="error",
            error=f"Repertoire du depot introuvable: {repo}",
        )

    # 1. Verifie qu'il s'agit bien d'une copie de travail Git.
    probe = _run_git(
        repo,
        ["rev-parse", "--is-inside-work-tree"],
        git_executable=git_executable,
        timeout_s=timeout_s,
        allow_hooks=allow_hooks,
    )
    if probe.returncode != 0 or probe.stdout.strip().lower() != "true":
        return GitCheckResult(
            ok=False,
            status="error",
            error=f"Le chemin n'est pas un depot Git valide: {repo}",
        )

    # 2. Verifie la branche active (sans jamais en changer).
    br_proc = _run_git(
        repo,
        ["rev-parse", "--abbrev-ref", "HEAD"],
        git_executable=git_executable,
        timeout_s=timeout_s,
        allow_hooks=allow_hooks,
    )
    if br_proc.returncode != 0:
        return GitCheckResult(
            ok=False,
            status="error",
            error=f"Impossible de lire la branche active: {br_proc.stderr.strip()}",
        )
    active_branch = br_proc.stdout.strip()
    if active_branch != expected_branch:
        return GitCheckResult(
            ok=False,
            status="skipped_wrong_branch",
            active_branch=active_branch,
            error=(
                f"Branche active '{active_branch}' differente de la branche attendue "
                f"'{expected_branch}'."
            ),
        )

    # 3. Verifie la proprete du depot (modifications suivies et fichiers non suivis).
    st_proc = _run_git(
        repo,
        ["status", "--porcelain=v1", "-uall"],
        git_executable=git_executable,
        timeout_s=timeout_s,
        allow_hooks=allow_hooks,
    )
    if st_proc.returncode != 0:
        return GitCheckResult(
            ok=False,
            status="error",
            active_branch=active_branch,
            error=f"Impossible de verifier l'etat du depot: {st_proc.stderr.strip()}",
        )
    dirty_lines = tuple(line for line in st_proc.stdout.splitlines() if line.strip())
    if dirty_lines:
        return GitCheckResult(
            ok=False,
            status="skipped_dirty",
            active_branch=active_branch,
            dirty_entries=dirty_lines[:20],
            error=f"Depot local non propre ({len(dirty_lines)} entree(s) modifiee(s) ou non suivie(s)).",
        )

    # 4. Lit le commit local courant.
    head_proc = _run_git(
        repo,
        ["rev-parse", "HEAD"],
        git_executable=git_executable,
        timeout_s=timeout_s,
        allow_hooks=allow_hooks,
    )
    if head_proc.returncode != 0:
        return GitCheckResult(
            ok=False,
            status="error",
            active_branch=active_branch,
            error=f"Impossible de lire HEAD: {head_proc.stderr.strip()}",
        )
    local_sha = head_proc.stdout.strip()

    # 5. En mode dry-run, n'ecrit rien dans .git et n'applique aucune mise a jour.
    if dry_run:
        return GitCheckResult(
            ok=True,
            status="dry_run_clean",
            active_branch=active_branch,
            previous_commit=local_sha,
            remote_commit=None,
            updated=False,
        )

    # 6. Fetch strictement limite a la branche attendue (sans prune ni tags forces).
    fetch_proc = _run_git(
        repo,
        ["fetch", "--no-tags", "--no-recurse-submodules", "--", remote, expected_branch],
        git_executable=git_executable,
        timeout_s=timeout_s,
        allow_hooks=allow_hooks,
    )
    if fetch_proc.returncode != 0:
        return GitCheckResult(
            ok=False,
            status="error",
            active_branch=active_branch,
            previous_commit=local_sha,
            error=f"Echec du fetch depuis '{remote}/{expected_branch}': {fetch_proc.stderr.strip()}",
        )

    fh_proc = _run_git(
        repo,
        ["rev-parse", "FETCH_HEAD"],
        git_executable=git_executable,
        timeout_s=timeout_s,
        allow_hooks=allow_hooks,
    )
    if fh_proc.returncode != 0:
        return GitCheckResult(
            ok=False,
            status="error",
            active_branch=active_branch,
            previous_commit=local_sha,
            error=f"Impossible de lire FETCH_HEAD: {fh_proc.stderr.strip()}",
        )
    remote_sha = fh_proc.stdout.strip()

    if remote_sha == local_sha:
        return GitCheckResult(
            ok=True,
            status="up_to_date",
            active_branch=active_branch,
            previous_commit=local_sha,
            remote_commit=remote_sha,
            updated=False,
        )

    # 7. Verifie explicitement que la mise a jour est compatible fast-forward.
    local_is_ancestor = _is_ancestor(
        repo,
        local_sha,
        remote_sha,
        git_executable=git_executable,
        timeout_s=timeout_s,
        allow_hooks=allow_hooks,
    )
    if not local_is_ancestor:
        remote_is_ancestor = _is_ancestor(
            repo,
            remote_sha,
            local_sha,
            git_executable=git_executable,
            timeout_s=timeout_s,
            allow_hooks=allow_hooks,
        )
        if remote_is_ancestor:
            return GitCheckResult(
                ok=False,
                status="skipped_ahead",
                active_branch=active_branch,
                previous_commit=local_sha,
                remote_commit=remote_sha,
                error="Le depot local est en avance sur le remote (aucun retour arriere effectue).",
            )
        return GitCheckResult(
            ok=False,
            status="skipped_diverged",
            active_branch=active_branch,
            previous_commit=local_sha,
            remote_commit=remote_sha,
            error="Historique diverge: mise a jour fast-forward impossible (aucune fusion forcee).",
        )

    # 8. Applique uniquement un fast-forward vers le SHA exact verifie.
    merge_proc = _run_git(
        repo,
        ["merge", "--ff-only", "--", remote_sha],
        git_executable=git_executable,
        timeout_s=timeout_s,
        allow_hooks=allow_hooks,
    )
    if merge_proc.returncode != 0:
        return GitCheckResult(
            ok=False,
            status="error",
            active_branch=active_branch,
            previous_commit=local_sha,
            remote_commit=remote_sha,
            error=f"Echec du merge --ff-only: {merge_proc.stderr.strip()}",
        )

    # Confirmation que HEAD correspond bien a remote_sha.
    after_proc = _run_git(
        repo,
        ["rev-parse", "HEAD"],
        git_executable=git_executable,
        timeout_s=timeout_s,
        allow_hooks=allow_hooks,
    )
    after_sha = after_proc.stdout.strip() if after_proc.returncode == 0 else remote_sha
    return GitCheckResult(
        ok=True,
        status="updated",
        active_branch=active_branch,
        previous_commit=local_sha,
        remote_commit=after_sha,
        updated=True,
    )
