"""Persistance locale atomique du registre de projets et préférences UI."""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from typing import Any
import uuid

from ..models import ProjectRecord


class ProjectStoreError(ValueError):
    """Erreur métier lors de l'ajout, la modification ou la suppression d'un projet."""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    """Réutilise atomic_write_json de l'exécuteur si présent, sinon écriture atomique locale."""
    try:
        from ai_coordinator.executor.state import atomic_write_json as exec_atomic_write
    except ImportError:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        fd, tmp_name = tempfile.mkstemp(
            prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(serialized)
                fh.flush()
                try:
                    os.fsync(fh.fileno())
                except OSError:
                    pass
            os.replace(tmp_path, target)
        except Exception:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise
        return
    exec_atomic_write(path, payload)


class ProjectStore:
    """Stocke les projets enregistrés, le dernier projet sélectionné et les brouillons d'intention."""

    def __init__(self, store_path: Path) -> None:
        self.store_path = Path(store_path)

    def _read_raw(self) -> tuple[dict[str, Any] | None, str | None]:
        if not self.store_path.is_file():
            return None, None
        try:
            raw = json.loads(self.store_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return (
                None,
                f"Registre de projets illisible ({self.store_path.name}) : {exc}. Liste vide chargée.",
            )
        if not isinstance(raw, dict) or not isinstance(raw.get("projects"), list):
            return None, f"Format invalide dans {self.store_path.name}. Liste vide chargée."
        return raw, None

    def _write_raw(
        self,
        records: list[ProjectRecord],
        *,
        last_selected_project_id: str | None = None,
        intent_drafts: dict[str, str] | None = None,
    ) -> None:
        payload = {
            "schema_version": "1.1",
            "updated_at": _utc_now_iso(),
            "last_selected_project_id": last_selected_project_id,
            "intent_drafts": {
                str(k): str(v) for k, v in (intent_drafts or {}).items() if str(v).strip()
            },
            "projects": [rec.to_dict() for rec in records],
        }
        _atomic_write_json(self.store_path, payload)

    def load(self) -> tuple[list[ProjectRecord], str | None]:
        raw, warn = self._read_raw()
        if raw is None:
            return [], warn
        records: list[ProjectRecord] = []
        for item in raw["projects"]:
            if not isinstance(item, dict):
                continue
            rec = ProjectRecord.from_dict(item)
            # Un ancien enregistrement n'a qu'un TOML ; un nouveau a un dossier.
            if rec.project_id and rec.name and (rec.root_path or rec.config_path):
                records.append(rec)
        return records, None

    def save(self, records: list[ProjectRecord]) -> None:
        raw, _ = self._read_raw()
        last_id = raw.get("last_selected_project_id") if isinstance(raw, dict) else None
        drafts = raw.get("intent_drafts") if isinstance(raw, dict) and isinstance(raw.get("intent_drafts"), dict) else {}
        valid_ids = {r.project_id for r in records}
        clean_last = last_id if isinstance(last_id, str) and last_id in valid_ids else None
        clean_drafts = {str(k): str(v) for k, v in drafts.items() if str(k) in valid_ids and str(v).strip()}
        self._write_raw(records, last_selected_project_id=clean_last, intent_drafts=clean_drafts)

    def get_last_selected_project_id(self) -> str | None:
        raw, _ = self._read_raw()
        if raw is None:
            return None
        val = raw.get("last_selected_project_id")
        return val if isinstance(val, str) and val.strip() else None

    def set_last_selected_project_id(self, project_id: str | None) -> None:
        records, _ = self.load()
        raw, _ = self._read_raw()
        drafts = raw.get("intent_drafts") if isinstance(raw, dict) and isinstance(raw.get("intent_drafts"), dict) else {}
        clean_id = project_id if project_id and any(r.project_id == project_id for r in records) else None
        self._write_raw(records, last_selected_project_id=clean_id, intent_drafts=drafts)

    def get_intent_draft(self, project_id: str | None) -> str:
        key = project_id or "__global__"
        raw, _ = self._read_raw()
        if raw is None:
            return ""
        drafts = raw.get("intent_drafts")
        if not isinstance(drafts, dict):
            return ""
        val = drafts.get(key)
        return str(val) if isinstance(val, str) else ""

    def save_intent_draft(self, project_id: str | None, text: str) -> None:
        key = project_id or "__global__"
        records, _ = self.load()
        raw, _ = self._read_raw()
        last_id = raw.get("last_selected_project_id") if isinstance(raw, dict) else None
        drafts = (
            {str(k): str(v) for k, v in raw["intent_drafts"].items()}
            if isinstance(raw, dict) and isinstance(raw.get("intent_drafts"), dict)
            else {}
        )
        cleaned = text.strip()
        if cleaned:
            drafts[key] = cleaned
        else:
            drafts.pop(key, None)
        self._write_raw(
            records,
            last_selected_project_id=last_id if isinstance(last_id, str) else None,
            intent_drafts=drafts,
        )

    @staticmethod
    def _normalize_location(raw_path: str) -> str:
        cleaned = (raw_path or "").strip()
        if not cleaned:
            return ""
        return os.path.normcase(str(Path(cleaned).expanduser().resolve(strict=False)))

    def _doublon(self, existing: ProjectRecord, norm_dossier: str,
                 norm_config: str) -> str | None:
        if norm_dossier and existing.root_path and \
                self._normalize_location(existing.root_path) == norm_dossier:
            return f"Ce dossier est déjà associé au projet « {existing.name} »."
        if norm_config and existing.config_path and \
                self._normalize_location(existing.config_path) == norm_config:
            return f"Ce fichier de configuration est déjà associé au projet « {existing.name} »."
        return None

    def add_project(
        self,
        *,
        name: str,
        root_path: str = "",
        config_path: str = "",
        description: str = "",
        owner: str = "",
        tags: tuple[str, ...] = (),
        git_branch: str = "",
        git_commit: str = "",
        git_remote: str = "",
    ) -> ProjectRecord:
        clean_name = name.strip()
        if not clean_name:
            raise ProjectStoreError("Le nom du projet est obligatoire.")
        dossier = str(root_path or "").strip()
        config = str(config_path or "").strip()
        if not dossier and not config:
            raise ProjectStoreError("Sélectionnez un dossier de projet.")
        norm_dossier = self._normalize_location(dossier)
        norm_config = self._normalize_location(config)
        records, _ = self.load()
        raw, _ = self._read_raw()
        drafts = raw.get("intent_drafts") if isinstance(raw, dict) and isinstance(raw.get("intent_drafts"), dict) else {}
        for existing in records:
            message = self._doublon(existing, norm_dossier, norm_config)
            if message:
                raise ProjectStoreError(message)
        now = _utc_now_iso()
        rec = ProjectRecord(
            project_id=uuid.uuid4().hex[:12],
            name=clean_name,
            config_path=str(Path(config).expanduser()) if config else "",
            description=description.strip(),
            owner=owner.strip(),
            tags=tuple(t.strip() for t in tags if t.strip()),
            root_path=str(Path(dossier).expanduser()) if dossier else "",
            git_branch=git_branch.strip(),
            git_commit=git_commit.strip(),
            git_remote=git_remote.strip(),
            created_at=now,
            updated_at=now,
        )
        records.append(rec)
        self._write_raw(records, last_selected_project_id=rec.project_id, intent_drafts=drafts)
        return rec

    def update_project(
        self,
        project_id: str,
        *,
        name: str,
        root_path: str = "",
        config_path: str = "",
        description: str = "",
        owner: str = "",
        tags: tuple[str, ...] = (),
        git_branch: str = "",
        git_commit: str = "",
        git_remote: str = "",
    ) -> ProjectRecord:
        clean_name = name.strip()
        if not clean_name:
            raise ProjectStoreError("Le nom du projet est obligatoire.")
        records, _ = self.load()
        raw, _ = self._read_raw()
        last_id = raw.get("last_selected_project_id") if isinstance(raw, dict) else None
        drafts = raw.get("intent_drafts") if isinstance(raw, dict) and isinstance(raw.get("intent_drafts"), dict) else {}
        idx: int | None = None
        for i, rec in enumerate(records):
            if rec.project_id == project_id:
                idx = i
        if idx is None:
            raise ProjectStoreError(f"Projet introuvable : {project_id}")
        old = records[idx]
        dossier = str(root_path or "").strip() or old.root_path
        config = str(config_path or "").strip() or old.config_path
        if not dossier and not config:
            raise ProjectStoreError("Sélectionnez un dossier de projet.")
        norm_dossier = self._normalize_location(dossier)
        norm_config = self._normalize_location(config)
        for rec in records:
            if rec.project_id == project_id:
                continue
            message = self._doublon(rec, norm_dossier, norm_config)
            if message:
                raise ProjectStoreError(message)
        updated = ProjectRecord(
            project_id=old.project_id,
            name=clean_name,
            config_path=str(Path(config).expanduser()) if config else "",
            description=description.strip(),
            owner=owner.strip() or old.owner,   # le responsable n'est plus édité : on le garde
            tags=tuple(t.strip() for t in tags if t.strip()),
            root_path=str(Path(dossier).expanduser()) if dossier else "",
            git_branch=git_branch.strip() or old.git_branch,
            git_commit=git_commit.strip() or old.git_commit,
            git_remote=git_remote.strip() or old.git_remote,
            created_at=old.created_at,
            updated_at=_utc_now_iso(),
        )
        records[idx] = updated
        self._write_raw(
            records,
            last_selected_project_id=last_id if isinstance(last_id, str) else None,
            intent_drafts=drafts,
        )
        return updated

    def set_coordination_id(self, project_id: str, coordination_id: str | None) -> None:
        """Retient l'identifiant du projet dans le Store de cadrage, sans copier ses données."""
        records, _ = self.load()
        raw, _ = self._read_raw()
        last_id = raw.get("last_selected_project_id") if isinstance(raw, dict) else None
        drafts = raw.get("intent_drafts") if isinstance(raw, dict) and isinstance(raw.get("intent_drafts"), dict) else {}
        found = False
        for i, rec in enumerate(records):
            if rec.project_id == project_id:
                records[i] = replace(rec, coordination_id=(coordination_id or "").strip())
                found = True
        if not found:
            raise ProjectStoreError(f"Projet introuvable : {project_id}")
        self._write_raw(records, last_selected_project_id=last_id if isinstance(last_id, str) else None,
                        intent_drafts=drafts)

    def remove_project(self, project_id: str) -> None:
        records, _ = self.load()
        raw, _ = self._read_raw()
        last_id = raw.get("last_selected_project_id") if isinstance(raw, dict) else None
        drafts = raw.get("intent_drafts") if isinstance(raw, dict) and isinstance(raw.get("intent_drafts"), dict) else {}
        remaining = [rec for rec in records if rec.project_id != project_id]
        if len(remaining) == len(records):
            raise ProjectStoreError(f"Projet introuvable : {project_id}")
        clean_drafts = {str(k): str(v) for k, v in drafts.items() if str(k) != project_id}
        new_last = last_id if isinstance(last_id, str) and last_id != project_id else (
            remaining[0].project_id if remaining else None
        )
        self._write_raw(remaining, last_selected_project_id=new_last, intent_drafts=clean_drafts)
