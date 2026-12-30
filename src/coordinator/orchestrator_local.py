import ast
"""Local execution helpers: enclosure pytest adaptation, VRAM prompt compaction, deterministic SEARCH/REPLACE & JSON patch application, and continuous queue chaining."""
import json
import re
from pathlib import Path


def next_ready_queued_runs(orchestrator, project_id=None):
    """Lot N1: return queued run IDs whose dependencies are satisfied and ready to chain automatically."""
    ready = []
    for run in orchestrator.runs.runs(project_id=project_id, states=('queued',)):
        if orchestrator.held_by(run) is None:
            ready.append(run['id'])
    return ready


_NESTED_ENCLOSURE_TESTS = (
    "tests/test_enclosure.py",
    "tests/test_reliability.py",
    "tests/test_selection.py",
    "tests/test_mxc.py",
)

def _adapt_pytest_for_enclosure(folder, argv, enclosed: bool = True):
    """Automatically exclude nested-AppContainer test suites when AI Coordinator tests itself inside an enclosure."""
    if not enclosed or not argv:
        return argv
    is_self_repo = (Path(folder) / "src" / "security" / "enclosure.py").is_file()
    if not is_self_repo:
        return argv
    if not any("pytest" in str(part).lower() for part in argv):
        return argv
    adapted = list(argv)
    for test_rel in _NESTED_ENCLOSURE_TESTS:
        flag = f"--ignore={test_rel}"
        if (Path(folder) / test_rel).is_file() and flag not in adapted and test_rel not in " ".join(adapted):
            adapted.append(flag)
    return adapted


_SR_BLOCK = re.compile(
    r"(?:Fichier|File)\s*:\s*`?([^\r\n`]+)`?\s*\r?\n+"
    r"<<<<<<< SEARCH\r?\n([\s\S]*?)\r?\n=======\r?\n([\s\S]*?)\r?\n>>>>>>> REPLACE",
    re.M,
)

def _apply_local_search_replace(cwd, text: str) -> list[str]:
    """Apply local edits only to safe relative paths; empty search creates a new file."""
    from pathlib import PureWindowsPath
    import os
    if not text:
        return []
    root = Path(cwd).resolve()
    pairs = list(_SR_BLOCK.findall(text))
    if not pairs and "{" in text:
        try:
            data = json.loads(text[text.find("{"):text.rfind("}") + 1])
            edits = data.get("edits", data.get("corrections", []))
            if not isinstance(edits, list) or (data.get("no_changes") is True and edits):
                return []
            for item in edits:
                if not isinstance(item, dict):
                    return []
                f = item.get("file", item.get("fichier", item.get("path")))
                s = item.get("search", item.get("old"))
                r = item.get("replace", item.get("new"))
                if not all(isinstance(v, str) for v in (f, s, r)) or not f:
                    return []
                pairs.append((f, s, r))
        except (ValueError, AttributeError, TypeError):
            return []
    pending = {}
    for raw, search, replacement in pairs:
        rel = raw.strip().replace("\\", "/")
        parts = rel.split("/")
        low = [p.lower() for p in parts]
        if (not rel or any(not p or p in (".", "..") or p.endswith((".", " "))
                           or any(c in p for c in ':<>|?*"') or PureWindowsPath(p).is_reserved()
                           for p in parts)
                or '.git' in low or low[-1] in ('.gitmodules', '.gitattributes', '.env')
                or low[-1].startswith('.env.') or low[:2] == ['.github', 'workflows']):
            return []
        target = root.joinpath(*parts)
        if any(p.is_symlink() or getattr(os.path, 'isjunction', lambda _: False)(p)
               for p in (target, *target.parents) if p != root and root in p.parents):
            return []
        if not target.resolve().is_relative_to(root):
            return []
        if target in pending:
            content = pending[target][1]
        elif target.is_file():
            content = target.read_text(encoding='utf-8')
        elif not target.exists():
            content = None
        else:
            return []
        if not search:
            if content is not None or not replacement:
                return []
            updated = replacement
        else:
            if content is None or content.count(search) != 1:
                return []
            updated = content.replace(search, replacement, 1)
        pending[target] = (rel, updated)
    for target, (_, updated) in pending.items():
        if target.suffix.lower() == '.py':
            try:
                ast.parse(updated)
            except SyntaxError:
                return []
    touched = []
    for target, (rel, updated) in pending.items():
        if target.is_file() and target.read_text(encoding='utf-8') == updated:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(updated, encoding='utf-8')
        touched.append(rel)
    return touched


_LINE_REF = re.compile(r"([\w./\\-]+\.py):(\d+)(?:-(\d+))?")

def _compact_prompt_for_local(cwd, prompt: str, max_chars: int = 11000) -> str:
    """Keep local Ollama prompts within safe VRAM context by extracting only targeted line windows."""
    if len(prompt) <= max_chars:
        return prompt
    root = Path(cwd).resolve()
    header = prompt.split("\n\n", 2)[0]
    refs = _LINE_REF.findall(prompt)
    if not refs:
        return prompt[:max_chars] + "\n[... contexte tronqué pour tenir dans la fenêtre VRAM locale ...]"
    slices = []
    seen = set()
    for rel_raw, start_s, end_s in refs[:8]:
        rel = rel_raw.strip().lstrip("./\\")
        target = (root / rel).resolve()
        if not target.is_relative_to(root) or not target.is_file():
            continue
        s_line = max(1, int(start_s) - 20)
        e_line = int(end_s or start_s) + 20
        key = (rel, s_line // 40)
        if key in seen:
            continue
        seen.add(key)
        lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
        snippet = "\n".join(f"{idx}: {ln}" for idx, ln in enumerate(lines[s_line - 1:e_line], start=s_line))
        slices.append(f"### Extrait ciblé de {rel} (lignes {s_line}-{min(e_line, len(lines))})\n{snippet}")
    compact = header + "\n\n" + "\n\n".join(slices)
    return compact[:max_chars]

_LOCAL_EDITS_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["edits", "no_changes"],
    "properties": {
        "edits": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["file", "search", "replace"],
                "properties": {
                    "file": {"type": "string"},
                    "search": {"type": "string"},
                    "replace": {"type": "string"},
                },
            },
        },
        "no_changes": {"type": "boolean"},
    },
}


def _is_local_no_changes(text: str) -> bool:
    """Return True when a local model explicitly confirms via JSON schema that no edits are needed."""
    if not text or "{" not in text:
        return False
    try:
        data = json.loads(text[text.find("{"):text.rfind("}") + 1])
        return isinstance(data, dict) and data.get("no_changes") is True and not (data.get("edits") or [])
    except Exception:
        return False
