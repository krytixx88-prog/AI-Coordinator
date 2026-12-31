"""Découverte en lecture seule d'un dossier projet, sans lancer son code.

Le dossier est seulement lu : aucun fichier créé ou modifié, aucun dépôt Git
initialisé, aucun test lancé, aucun agent démarré. Les informations absentes
restent vides et sont signalées, jamais inventées.
"""

from __future__ import annotations

from pathlib import Path

from ..models import ProjectDiscovery

FICHIERS_INDICES = {
    "pyproject.toml": "python",
    "setup.py": "python",
    "requirements.txt": "python",
    "package.json": "node",
    "Cargo.toml": "rust",
    "go.mod": "go",
    "CMakeLists.txt": "cmake",
    "Dockerfile": "docker",
}
SUFFIXES_INDICES = {
    ".csproj": "dotnet",
    ".sln": "dotnet",
    ".uplugin": "unreal",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".py": "python",
    ".kt": "kotlin",
    ".java": "java",
    ".md": "documentation",
}
DESCRIPTION_MAX = 200
BUILD_CONFIGS = {
    "build.gradle": "gradle",
    "build.gradle.kts": "gradle",
    "settings.gradle": "gradle",
    "settings.gradle.kts": "gradle",
    "pom.xml": "maven",
}
# Seul ce nom désigne une configuration de l'exécuteur AI Coordinator ; un
# pyproject.toml ou un autres *.toml appartient au projet et ne doit jamais
# être proposé comme configuration de l'exécuteur.
CONFIGS_EXECUTEUR = ("executor.toml",)


class ProjectDiscoveryError(ValueError):
    """Dossier absent, illisible ou inutilisable pour la découverte."""


def scope_candidates(folder: str | Path) -> tuple[Path, ...]:
    """Suggest direct Git projects under an unversioned parent (metadata only).

    Never traverse junctions/symlinks, never open files, never silently widen
    the selected scope. A Git root, including a worktree, remains one project.
    """
    try:
        root = Path(folder).expanduser().resolve(strict=True)
        if not root.is_dir() or (root / ".git").exists():
            return ()
        candidates = []
        for child in root.iterdir():
            try:
                if child.is_symlink() or getattr(child, "is_junction", lambda: False)():
                    continue
                if child.is_dir() and child.resolve(strict=True).parent == root and (child / ".git").exists():
                    candidates.append(child)
            except OSError:
                continue
        return tuple(sorted(candidates, key=lambda p: p.name.casefold()))
    except OSError:
        return ()


def _local_file(path: Path, root: Path) -> bool:
    try:
        return path.is_file() and not path.is_symlink() and path.resolve(strict=True).parent == root
    except OSError:
        return False


def _lire_texte(path: Path, max_chars: int = 4000) -> str:
    try:
        with path.open(encoding="utf-8", errors="replace") as stream:
            return stream.read(max_chars)
    except OSError:
        return ""


def _description(dossier: Path) -> tuple[str, str | None]:
    for nom in ("README.md", "README.rst", "README.txt", "readme.md", "Readme.md"):
        p = dossier / nom
        if not _local_file(p, dossier):
            continue
        for ligne in _lire_texte(p).splitlines():
            texte = ligne.strip().lstrip("#").strip()
            if texte and not texte.startswith(("![", "[!", "<", "|", "---", "==")):
                return texte[:DESCRIPTION_MAX], None
        return "", "README présent mais sans description lisible"
    return "", "aucun README : description à compléter"


def _git(dossier: Path, *args: str) -> bytes:
    from project_audit import _git as git

    return git(dossier, *args)


def discover_project(dossier_brut: str | Path) -> ProjectDiscovery:
    """Découvre nom, description, étiquettes, Git et configurations d'un dossier."""
    dossier = Path(dossier_brut).expanduser()
    try:
        dossier = dossier.resolve(strict=True)
    except OSError:
        raise ProjectDiscoveryError(f"Dossier introuvable : {dossier_brut}") from None
    if not dossier.is_dir():
        raise ProjectDiscoveryError(f"Ce n'est pas un dossier : {dossier}")
    try:
        noms = {entree.name for entree in dossier.iterdir()}
    except OSError as exc:
        raise ProjectDiscoveryError(f"Dossier illisible : {exc}") from None

    avertissements: list[str] = []
    description, souci = _description(dossier)
    if souci:
        avertissements.append(souci)

    tags = {etiquette for nom, etiquette in FICHIERS_INDICES.items() if nom in noms}
    if (dossier / "tests").is_dir():
        tags.add("tests")
    if (dossier / "docs").is_dir():
        tags.add("documentation")
    if (dossier / ".git").exists():
        tags.add("git")
    tomls = tuple(str(p) for p in sorted(dossier.glob("*.toml")) if _local_file(p, dossier))
    configurations = tuple(p for p in tomls if Path(p).name in CONFIGS_EXECUTEUR)
    build_configs = tuple((dossier / name) for name in sorted(BUILD_CONFIGS)
                          if _local_file(dossier / name, dossier))
    tags.update(BUILD_CONFIGS[p.name] for p in build_configs)
    configs_projet = tuple(p for p in tomls if Path(p).name not in CONFIGS_EXECUTEUR) + tuple(map(str, build_configs))
    if tomls or build_configs:
        tags.add("configuration")

    branche = commit = distant = None
    nb_sources = 0
    langues: set[str] = set()
    tracked_names: set[str] = set()
    try:
        from project_audit import inventory

        revision, entrees = inventory(dossier)
        commit = revision
        nb_sources = len(entrees)
        for entree in entrees:
            tracked_names.add(entree.path.replace("\\", "/"))
            for suffixe, etiquette in SUFFIXES_INDICES.items():
                if entree.path.lower().endswith(suffixe):
                    langues.add(etiquette)
        branche = _git(dossier, "rev-parse", "--abbrev-ref", "HEAD").decode(
            "utf-8", "replace").strip()
        try:
            distant = _git(dossier, "remote", "get-url", "origin").decode(
                "utf-8", "replace").strip()
        except Exception:
            distant = None
    except Exception:
        avertissements.append(
            "dossier sans Git : un historique privé, hors du dossier, sera proposé à la première demande"
        )
    if branche:
        from local_history import dials, programs

        ordres = programs(dossier)
        if ordres:
            avertissements.append(
                "ce projet demande à Git de lancer des programmes (" + ", ".join(ordres[:3])
                + (f" et {len(ordres) - 3} autres" if len(ordres) > 3 else "") + "). AI Coordinator ne les lance pas ; "
                "vous pouvez ajouter le projet. S'il ne vient pas de vous, méfiez-vous avant de l'ouvrir avec un autre outil Git")
        if dials(dossier):
            avertissements.append("ce projet impose son propre programme pour joindre son dépôt distant. AI Coordinator ne "
                                  "l'utilisera que si vous demandez vous-même un envoi")
    if "gradle" in tags:
        # Gradle alone is not Android; a tracked Android manifest is stronger
        # evidence. Without Git, check only the conventional in-scope paths,
        # without following a symlink or junction to a different project.
        android = any(name == "AndroidManifest.xml" or
                      name.endswith("/src/main/AndroidManifest.xml")
                      for name in tracked_names)
        if not commit and not android:
            for relative in ("AndroidManifest.xml", "app/src/main/AndroidManifest.xml"):
                path = dossier / relative
                try:
                    if path.is_file() and path.resolve(strict=True) == path:
                        android = True
                        break
                except OSError:
                    continue
        if android:
            tags.add("android")
        if any(("/src/test/" in "/" + name or "/src/androidTest/" in "/" + name)
               and name.endswith((".java", ".kt")) for name in tracked_names):
            tags.add("tests")
        avertissements.append("Gradle détecté : contrôles Gradle/Android non qualifiés automatiquement. "
                              "Aucun test ni build n'est exécuté lors de cette lecture.")
    elif "maven" in tags:
        avertissements.append("Maven détecté : contrôles Maven non qualifiés automatiquement. "
                              "Aucun test ni build n'est exécuté lors de cette lecture.")
    tags |= langues
    return ProjectDiscovery(
        root_path=str(dossier),
        name=dossier.name,
        description=description,
        tags=tuple(sorted(tags)),
        git_branch=branche,
        git_commit=commit,
        git_remote=distant,
        config_candidates=configurations,
        project_configs=configs_projet,
        source_count=nb_sources,
        languages=tuple(sorted(langues)),
        warnings=tuple(avertissements),
        discovered=True,
    )
