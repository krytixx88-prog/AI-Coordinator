"""Chargement et validation stricte de la configuration locale de l'executeur.

La configuration doit resider **hors** du depot surveille afin qu'un commit
recupere depuis GitHub ne puisse jamais modifier la liste des commandes
autorisees.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import tomllib
from typing import Any

# Interpretes de shell refuses par defaut pour eviter toute execution indirecte.
FORBIDDEN_EXECUTABLES = frozenset(
    {
        "cmd",
        "cmd.exe",
        "powershell",
        "powershell.exe",
        "pwsh",
        "pwsh.exe",
        "bash",
        "bash.exe",
        "sh",
        "sh.exe",
        "zsh",
        "fish",
        "wsl",
        "wsl.exe",
        "wscript",
        "wscript.exe",
        "cscript",
        "cscript.exe",
        "mshta",
        "mshta.exe",
    }
)

_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_SAFE_REMOTE_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_SAFE_BRANCH_RE = re.compile(r"^[A-Za-z0-9._/-]+$")


class ConfigError(ValueError):
    """Erreur de validation de la configuration locale."""


EXECUTOR_PACKAGE_DIR = Path(__file__).resolve().parent


def _norm_path(path: Path) -> Path:
    return Path(os.path.normcase(str(path.resolve())))


def _is_subpath(candidate: Path, parent: Path) -> bool:
    try:
        _norm_path(candidate).relative_to(_norm_path(parent))
        return True
    except ValueError:
        return False


def _same_path(a: Path, b: Path) -> bool:
    return _norm_path(a) == _norm_path(b)


def _validate_executable(argv: list[str], cmd_id: str) -> None:
    exe = argv[0].strip()
    if not exe:
        raise ConfigError(f"Commande '{cmd_id}': executable vide.")
    basename = Path(exe).name.lower()
    if basename in FORBIDDEN_EXECUTABLES:
        raise ConfigError(
            f"Commande '{cmd_id}': l'interprete '{exe}' est interdit par securite "
            "(declarez directement l'executable et ses arguments en liste)."
        )
    if any(tok in exe for tok in ("\x00", "\n", "\r")):
        raise ConfigError(f"Commande '{cmd_id}': caractere de controle interdit dans l'executable.")


@dataclass(frozen=True)
class CommandSpec:
    """Commande de test explicitement autorisee (toujours sans shell)."""

    id: str
    argv: tuple[str, ...]
    cwd: str = "."
    timeout_s: float = 300.0
    env_allowlist: tuple[str, ...] = ()
    env_extra: tuple[tuple[str, str], ...] = ()  # fixees par l'appelant, jamais lues du TOML

    def resolved_cwd(self, repo_path: Path) -> Path:
        """Resout le repertoire de travail et garantit qu'il reste dans repo_path."""
        rel = Path(self.cwd)
        if rel.is_absolute():
            raise ConfigError(
                f"Commande '{self.id}': 'cwd' doit etre relatif au depot ('{self.cwd}' refuse)."
            )
        base = repo_path.resolve()
        target = (base / rel).resolve()
        if not _is_subpath(target, base):
            raise ConfigError(
                f"Commande '{self.id}': 'cwd' sort du depot surveille ('{self.cwd}')."
            )
        return target


@dataclass(frozen=True)
class ExecutorConfig:
    """Configuration validee et immuable d'une instance LocalExecutor."""

    repo_path: Path
    state_dir: Path
    reports_dir: Path
    allowed_repos: tuple[Path, ...] = field(default_factory=tuple)
    remote: str = "origin"
    branch: str = "developpement"
    poll_interval_s: float = 60.0
    command_timeout_s: float = 300.0
    git_timeout_s: float = 60.0
    graceful_stop_s: float = 5.0
    max_output_bytes: int = 8192
    max_history: int = 50
    git_executable: str = "git"
    allow_hooks: bool = False
    commands: tuple[CommandSpec, ...] = field(default_factory=tuple)
    config_path: Path | None = None
    allow_config_inside_repo: bool = False

    def commands_fingerprint(self) -> str:
        """Empreinte deterministe des parametres influencant le resultat des tests."""
        payload = {
            "branch": self.branch,
            "remote": self.remote,
            "commands": [
                {
                    "id": c.id,
                    "argv": list(c.argv),
                    "cwd": c.cwd,
                    "timeout_s": c.timeout_s,
                    "env_allowlist": list(c.env_allowlist),
                }
                for c in self.commands
            ],
        }
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()


def _parse_bool(raw: Any, key: str, default: bool) -> bool:
    if raw is None:
        return default
    if not isinstance(raw, bool):
        raise ConfigError(f"Champ '{key}': booleen attendu.")
    return raw


def _parse_positive_float(raw: Any, key: str, default: float, *, minimum: float = 0.0) -> float:
    if raw is None:
        return default
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ConfigError(f"Champ '{key}': nombre attendu.")
    val = float(raw)
    if val <= minimum:
        raise ConfigError(f"Champ '{key}': doit etre > {minimum} (recu {val}).")
    return val


def _parse_positive_int(raw: Any, key: str, default: int, *, minimum: int = 1) -> int:
    if raw is None:
        return default
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ConfigError(f"Champ '{key}': entier attendu.")
    if raw < minimum:
        raise ConfigError(f"Champ '{key}': doit etre >= {minimum} (recu {raw}).")
    return raw


def _resolve_dir(raw: Any, key: str, base_dir: Path, default_name: str) -> Path:
    if raw is None:
        return (base_dir / default_name).resolve()
    if not isinstance(raw, str) or not raw.strip():
        raise ConfigError(f"Champ '{key}': chemin non vide attendu.")
    p = Path(raw).expanduser()
    if not p.is_absolute():
        p = base_dir / p
    return p.resolve()


def _parse_commands(raw_commands: Any, default_timeout_s: float) -> tuple[CommandSpec, ...]:
    if not isinstance(raw_commands, list) or not raw_commands:
        raise ConfigError(
            "Champ 'commands': au moins une commande de test explicitement autorisee est requise."
        )
    seen_ids: set[str] = set()
    specs: list[CommandSpec] = []
    for idx, entry in enumerate(raw_commands):
        if not isinstance(entry, dict):
            raise ConfigError(f"commands[{idx}]: objet/table attendu.")
        cmd_id = entry.get("id")
        if not isinstance(cmd_id, str) or not _SAFE_NAME_RE.match(cmd_id):
            raise ConfigError(
                f"commands[{idx}].id: identifiant invalide (attendu [A-Za-z0-9._-]+)."
            )
        if cmd_id in seen_ids:
            raise ConfigError(f"commands[{idx}].id: identifiant duplique '{cmd_id}'.")
        seen_ids.add(cmd_id)

        argv = entry.get("argv")
        if (
            not isinstance(argv, list)
            or not argv
            or not all(isinstance(part, str) and "\x00" not in part for part in argv)
        ):
            raise ConfigError(
                f"Commande '{cmd_id}': 'argv' doit etre une liste non vide de chaines "
                "(aucune chaine shell brute)."
            )
        _validate_executable(argv, cmd_id)

        cwd = entry.get("cwd", ".")
        if not isinstance(cwd, str) or not cwd.strip():
            raise ConfigError(f"Commande '{cmd_id}': 'cwd' invalide.")

        timeout_s = _parse_positive_float(
            entry.get("timeout_s"), f"commands[{idx}].timeout_s", default_timeout_s
        )

        env_allow = entry.get("env_allowlist", [])
        if not isinstance(env_allow, list) or not all(
            isinstance(k, str) and k.strip() for k in env_allow
        ):
            raise ConfigError(
                f"Commande '{cmd_id}': 'env_allowlist' doit etre une liste de noms de variables."
            )

        specs.append(
            CommandSpec(
                id=cmd_id,
                argv=tuple(argv),
                cwd=cwd,
                timeout_s=timeout_s,
                env_allowlist=tuple(env_allow),
            )
        )
    return tuple(specs)


def config_from_dict(
    data: dict[str, Any],
    *,
    base_dir: Path,
    config_path: Path | None = None,
    allow_config_inside_repo: bool = False,
) -> ExecutorConfig:
    """Construit et valide un ExecutorConfig a partir d'un dictionnaire."""
    if not isinstance(data, dict):
        raise ConfigError("La configuration racine doit etre un objet/table.")

    # Refuse les cles inconnues a la racine pour eviter les fautes de frappe silencieuses.
    allowed_keys = {
        "repo_path",
        "allowed_repos",
        "state_dir",
        "reports_dir",
        "remote",
        "branch",
        "poll_interval_s",
        "command_timeout_s",
        "git_timeout_s",
        "graceful_stop_s",
        "max_output_bytes",
        "max_history",
        "git_executable",
        "allow_hooks",
        "commands",
    }
    unknown = sorted(set(data.keys()) - allowed_keys)
    if unknown:
        raise ConfigError(f"Cles de configuration inconnues: {', '.join(unknown)}.")

    raw_repo = data.get("repo_path")
    if not isinstance(raw_repo, str) or not raw_repo.strip():
        raise ConfigError("Champ 'repo_path' obligatoire.")
    repo_path = Path(raw_repo).expanduser()
    if not repo_path.is_absolute():
        repo_path = base_dir / repo_path
    repo_path = repo_path.resolve()

    raw_allowed_repos = data.get("allowed_repos")
    if not isinstance(raw_allowed_repos, list) or not raw_allowed_repos:
        raise ConfigError(
            "Securite: champ 'allowed_repos' obligatoire (liste non vide de depots "
            "explicitement autorises pour l'execution locale de code distant)."
        )
    allowed_repos_list: list[Path] = []
    for idx, entry in enumerate(raw_allowed_repos):
        if not isinstance(entry, str) or not entry.strip():
            raise ConfigError(f"allowed_repos[{idx}]: chemin non vide attendu.")
        p = Path(entry).expanduser()
        if not p.is_absolute():
            p = base_dir / p
        allowed_repos_list.append(p.resolve())
    allowed_repos = tuple(allowed_repos_list)

    if not any(_same_path(repo_path, allowed) for allowed in allowed_repos):
        raise ConfigError(
            f"Securite: le depot '{repo_path}' ne figure pas dans 'allowed_repos'. "
            "Ajoutez-le explicitement apres revue des risques d'execution de code distant."
        )

    if not allow_config_inside_repo:
        if _is_subpath(EXECUTOR_PACKAGE_DIR, repo_path):
            raise ConfigError(
                "Securite: le code de l'executeur ne doit pas resider dans le depot surveille "
                "(risque d'automodification lors d'un fast-forward). Installez l'executeur "
                "dans un dossier separe."
            )
        if config_path is not None and _is_subpath(config_path.resolve(), repo_path):
            raise ConfigError(
                "Securite: le fichier de configuration ne doit pas se trouver dans le depot "
                "surveille (un commit GitHub pourrait sinon alterer les commandes autorisees)."
            )

    state_dir = _resolve_dir(data.get("state_dir"), "state_dir", base_dir, ".ai-coordinator-state")
    reports_dir = _resolve_dir(
        data.get("reports_dir"), "reports_dir", base_dir, ".ai-coordinator-reports"
    )
    if not allow_config_inside_repo:
        if _is_subpath(state_dir, repo_path):
            raise ConfigError(
                "Securite: 'state_dir' doit se trouver hors du depot surveille "
                "(risque d'alteration de l'etat/verrou par les commits ou les tests)."
            )
        if _is_subpath(reports_dir, repo_path):
            raise ConfigError(
                "Securite: 'reports_dir' doit se trouver hors du depot surveille "
                "(risque d'ecrasement des rapports ou de pollution du statut Git)."
            )

    remote = data.get("remote", "origin")
    if not isinstance(remote, str) or not _SAFE_REMOTE_RE.match(remote):
        raise ConfigError(f"Champ 'remote' invalide: {remote!r}.")

    branch = data.get("branch", "developpement")
    if (
        not isinstance(branch, str)
        or not branch
        or branch.startswith("-")
        or ".." in branch
        or branch.endswith("/")
        or not _SAFE_BRANCH_RE.match(branch)
    ):
        raise ConfigError(f"Champ 'branch' invalide: {branch!r}.")

    poll_interval_s = _parse_positive_float(data.get("poll_interval_s"), "poll_interval_s", 60.0)
    command_timeout_s = _parse_positive_float(
        data.get("command_timeout_s"), "command_timeout_s", 300.0
    )
    git_timeout_s = _parse_positive_float(data.get("git_timeout_s"), "git_timeout_s", 60.0)
    graceful_stop_s = _parse_positive_float(data.get("graceful_stop_s"), "graceful_stop_s", 5.0)
    max_output_bytes = _parse_positive_int(
        data.get("max_output_bytes"), "max_output_bytes", 8192, minimum=256
    )
    max_history = _parse_positive_int(data.get("max_history"), "max_history", 50, minimum=1)

    git_executable = data.get("git_executable", "git")
    if not isinstance(git_executable, str) or not git_executable.strip():
        raise ConfigError("Champ 'git_executable' invalide.")

    allow_hooks = _parse_bool(data.get("allow_hooks"), "allow_hooks", False)
    commands = _parse_commands(data.get("commands"), command_timeout_s)

    # Valide immediatement les chemins relatifs de cwd pour chaque commande.
    for cmd in commands:
        cmd.resolved_cwd(repo_path)

    return ExecutorConfig(
        repo_path=repo_path,
        state_dir=state_dir,
        reports_dir=reports_dir,
        allowed_repos=allowed_repos,
        remote=remote,
        branch=branch,
        poll_interval_s=poll_interval_s,
        command_timeout_s=command_timeout_s,
        git_timeout_s=git_timeout_s,
        graceful_stop_s=graceful_stop_s,
        max_output_bytes=max_output_bytes,
        max_history=max_history,
        git_executable=git_executable.strip(),
        allow_hooks=allow_hooks,
        commands=commands,
        config_path=config_path.resolve() if config_path is not None else None,
        allow_config_inside_repo=allow_config_inside_repo,
    )


def load_config(path: str | Path, *, allow_config_inside_repo: bool = False) -> ExecutorConfig:
    """Charge un fichier de configuration local TOML (recommande) ou JSON."""
    cfg_path = Path(path).expanduser().resolve()
    if not cfg_path.is_file():
        raise ConfigError(f"Fichier de configuration introuvable: {cfg_path}")

    raw_bytes = cfg_path.read_bytes()
    suffix = cfg_path.suffix.lower()
    try:
        if suffix == ".toml":
            data = tomllib.loads(raw_bytes.decode("utf-8"))
        elif suffix == ".json":
            data = json.loads(raw_bytes.decode("utf-8"))
        else:
            raise ConfigError(
                f"Format de configuration non supporte: '{suffix}' (utilisez .toml ou .json)."
            )
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, json.JSONDecodeError) as exc:
        raise ConfigError(f"Configuration invalide ({cfg_path.name}): {exc}") from exc

    return config_from_dict(
        data,
        base_dir=cfg_path.parent,
        config_path=cfg_path,
        allow_config_inside_repo=allow_config_inside_repo,
    )
