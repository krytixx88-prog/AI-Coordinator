import ast
"""Local execution helpers: enclosure pytest adaptation, VRAM prompt compaction, deterministic SEARCH/REPLACE & JSON patch application, and continuous queue chaining."""
import re
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
from atomic_edit import replace_bytes, create_bytes, TargetChanged, edit_object, edit_value
from check_scope import Complement


def next_ready_queued_runs(orchestrator, project_id=None):
    """Lot N1: return queued run IDs whose dependencies are satisfied and ready to chain automatically."""
    ready = []
    for run in orchestrator.runs.runs(project_id=project_id, states=('queued',)):
        if orchestrator.held_by(run) is None:
            ready.append(run['id'])
    return ready


# Existing exclusions, not a certificate that every case in these mixed files
# requires the host. A caller must report omitted checks, not count them as passed.
_NESTED_ENCLOSURE_REASONS = {
    "tests/test_enclosure.py": "Banc d'isolation Windows avec enceintes imbriqu\u00e9es ; exclusion historique, non ex\u00e9cut\u00e9.",
    "tests/test_reliability.py": "Banc mixte Git et missions ; exclusion historique, besoin h\u00f4te de toute la suite non d\u00e9montr\u00e9, non ex\u00e9cut\u00e9.",
    "tests/test_selection.py": "Banc mixte de s\u00e9lection et fixtures de missions ; exclusion historique, besoin h\u00f4te de toute la suite non d\u00e9montr\u00e9, non ex\u00e9cut\u00e9.",
    "tests/test_mxc.py": "Banc du moteur MXC et de son isolation ; exclusion historique, non ex\u00e9cut\u00e9.",
}


def _relative_selector(word):
    if not word or word.startswith(('-', '@')) or '::' in word:
        return None
    path = PurePosixPath(word.replace('\\', '/'))
    if path.is_absolute() or any(part == '..' or ':' in part for part in path.parts):
        return None
    return path


def _discovery_scope(folder, argv):
    """Only recognise our ordinary auto-discovery forms, not arbitrary pytest CLI.

    File/node selectors and unrecognised options cannot prove what collection
    would cover. Keep them intact rather than adding unrelated ignores.
    """
    first = PureWindowsPath(str(argv[0])).stem.lower()
    if first == 'pytest':
        rest = iter(map(str, argv[1:]))
    elif re.fullmatch(r'(?:python(?:[0-9]+(?:\.[0-9]+)?)?|py)', first) and tuple(argv[1:3]) == ('-m', 'pytest'):
        rest = iter(map(str, argv[3:]))
    else:
        return None
    dirs, ignored = [], []
    modes = ('prepend', 'append', 'importlib')
    for word in rest:
        if word in ('-q', '--quiet', '--rootdir=.', '-pno:cacheprovider'):
            continue
        if word == '--import-mode' and next(rest, None) in modes:
            continue
        if word.startswith('--import-mode=') and word.partition('=')[2] in modes:
            continue
        if word == '-p' and next(rest, None) == 'no:cacheprovider':
            continue
        if word == '--ignore' or word.startswith('--ignore='):
            value = next(rest, '') if word == '--ignore' else word.partition('=')[2]
            path = _relative_selector(value)
            if path is None:
                return None
            ignored.append(path)
            continue
        path = _relative_selector(word)
        if path is None or not (Path(folder) / path).is_dir():
            return None
        dirs.append(path)
    return dirs, ignored


def plan_pytest_for_enclosure(folder, argv, enclosed=True, *, automatic=True):
    """Report exact legacy deferrals while adapting known auto-discovery commands.

    No new host-only classification, permission, or execution is implied.
    Personal commands are kept intact; only the automatic discovery in an
    enclosure retains the four existing exclusions. The caller must surface
    deferred paths as non-executed, never passed or implicitly run on the host.
    """
    command = tuple(argv or ())
    if not automatic or not enclosed or not argv or not (Path(folder) / 'src/security/enclosure.py').is_file():
        return Complement(command, ())
    scope = _discovery_scope(folder, argv)
    if scope is None:
        return Complement(command, ())
    dirs, ignored = scope
    deferred, added = [], []
    for name, reason in _NESTED_ENCLOSURE_REASONS.items():
        path = PurePosixPath(name)
        if (not (Path(folder) / path).is_file() or
                (dirs and not any(path.is_relative_to(directory) for directory in dirs))):
            continue
        if path in ignored:
            deferred.append((name, reason + " Exclusion d\u00e9j\u00e0 pr\u00e9sente dans la commande automatique."))
            continue
        if any(path.is_relative_to(exclusion) for exclusion in ignored):
            continue
        deferred.append((name, reason))
        added.append('--ignore=' + name)
    return Complement((*command, *added), tuple(deferred))


def _adapt_pytest_for_enclosure(folder, argv, enclosed: bool = True):
    """Compatibility wrapper. New callers use the plan to retain proof limits."""
    plan = plan_pytest_for_enclosure(folder, argv, enclosed)
    return list(plan.command) if plan.deferred else argv


_SR_BLOCK = re.compile(
    r"(?:Fichier|File)\s*:\s*`?([^\r\n`]+)`?\s*\r?\n+"
    r"<<<<<<< SEARCH\r?\n([\s\S]*?)\r?\n=======\r?\n([\s\S]*?)\r?\n>>>>>>> REPLACE",
    re.M,
)


_PREFIX_LINENO = re.compile(r"^\s*\d+:\s?")

def _normalized_line_replace(content: str, search_blk: str, replace_blk: str, *, python: bool = False) -> str | None:
    """Fallback when a local model adds trailing spaces, CRLF or line-number prefixes; requires a unique match."""
    s_lines = [_PREFIX_LINENO.sub("", ln).rstrip() for ln in search_blk.splitlines()]
    while s_lines and not s_lines[0]:
        s_lines.pop(0)
    while s_lines and not s_lines[-1]:
        s_lines.pop()
    if not s_lines:
        return None
    r_lines = [_PREFIX_LINENO.sub("", ln) for ln in replace_blk.splitlines()]
    orig_lines = content.splitlines()
    norm_orig = [ln.rstrip() for ln in orig_lines]
    n = len(s_lines)
    hits = [i for i in range(len(norm_orig) - n + 1) if norm_orig[i:i + n] == s_lines]
    if not hits and python:
        # Models commonly insert spaces after commas or around an operator. Match
        # exact Python lexical tokens, not text similarity, never change string
        # literals, comments, operators, identifiers, indentation or line count.
        import io
        import tokenize

        def tokens(lines):
            try:
                return [(t.type, t.string) for t in tokenize.generate_tokens(io.StringIO("\n".join(lines) + "\n").readline)
                        if t.type not in (tokenize.ENDMARKER, tokenize.ENCODING)]
            except (tokenize.TokenError, IndentationError, SyntaxError):
                return None
        expected = tokens(s_lines)
        if expected is not None:
            # Bound expensive lexical matching; large files instead need exact snippets.
            if len(norm_orig) > 4000 or n > 100:
                return None
            hits = [i for i in range(len(norm_orig) - n + 1) if tokens(norm_orig[i:i + n]) == expected]
    if len(hits) != 1:
        return None
    idx = hits[0]
    merged = orig_lines[:idx] + r_lines + orig_lines[idx + n:]
    suffix = "\n" if content.endswith("\n") else ""
    return "\n".join(merged) + suffix

def _flattened_python_return_replace(content: str, search: str, replacement: str) -> str | None:
    """Recover only a uniquely identified, two-line, top-level Python function
    flattened by the model into a single-line def/return. Match exact lexical
    tokens, keep the original definition and indentation, and change only the
    return expression. Never repair arbitrary line-count or structural changes.
    """
    import io
    import tokenize

    def shape(line):
        if "\n" in line or "\r" in line or not line.strip():
            return None
        line = line.strip()
        try:
            module = ast.parse(line)
            if len(module.body) != 1 or not isinstance(module.body[0], ast.FunctionDef):
                return None
            fn = module.body[0]
            if (fn.decorator_list or len(fn.body) != 1 or not isinstance(fn.body[0], ast.Return)
                    or fn.body[0].value is None):
                return None
            tokens = [t for t in tokenize.generate_tokens(io.StringIO(line).readline)
                      if t.type not in (tokenize.ENDMARKER, tokenize.NEWLINE, tokenize.ENCODING)]
            if any(t.type in (tokenize.COMMENT, tokenize.ERRORTOKEN) or t.string == ";" for t in tokens):
                return None
            positions = [i for i, t in enumerate(tokens) if t.type == tokenize.NAME and t.string == "return"]
            if len(positions) != 1:
                return None
            idx = positions[0]
            keys = tuple((t.type, t.string) for t in tokens)
            return keys, keys[:idx], line[tokens[idx].end[1]:].strip()
        except (SyntaxError, ValueError, tokenize.TokenError, IndentationError):
            return None

    old, new = shape(search), shape(replacement)
    if old is None or new is None or old[1] != new[1] or old[0] == new[0]:
        return None
    if len(content) > 200000 or "\r" in content:
        return None
    # AST line numbers use physical LF lines, not Unicode separators in strings.
    lines = content.split("\n")
    if len(lines) > 4000:
        return None
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return None
    matches = []
    for fn in ast.walk(tree):
        if (not isinstance(fn, ast.FunctionDef) or len(fn.body) != 1
                or not isinstance(fn.body[0], ast.Return)
                or fn.end_lineno != fn.lineno + 1):
            continue
        i = fn.lineno - 1
        flattened = lines[i].strip() + " " + lines[i + 1].strip()
        candidate = shape(flattened)
        if candidate is not None and candidate[0] == old[0]:
            matches.append((fn, i))
    if len(matches) != 1:
        return None
    fn, i = matches[0]
    if fn not in tree.body or fn.decorator_list or fn.col_offset != 0:
        return None
    body = re.fullmatch(r"([ \t]+return[ \t]+)(.+?)([ \t]*)", lines[i + 1])
    if body is None:
        return None
    lines[i + 1] = body.group(1) + new[2] + body.group(3)
    return "\n".join(lines)


def _local_edit_data(text):
    raw = text.strip()
    if not raw.lower().startswith(("{", "[", "```json")):
        raw = text[text.find("{"):text.rfind("}") + 1]
    data = edit_object(raw)
    edits = edit_value(data, "edits", "corrections", default=[])
    creates = data.get("creates", [])
    no_changes = data.get("no_changes", False)
    if type(no_changes) is not bool or not isinstance(edits, list) or not isinstance(creates, list) or (no_changes and (edits or creates)):
        raise ValueError("Proposition locale contradictoire")
    return no_changes, edits, creates


def _apply_local_search_replace(cwd, text: str, *, allowed_paths=None, diagnostics=None) -> list[str]:
    """Deterministically apply SEARCH/REPLACE blocks or JSON edits returned by a local model inside cwd."""
    if not text:
        return []
    from orchestrator import protected, through_link
    from agents import AgentError

    root = Path(cwd).resolve()
    pairs = list(_SR_BLOCK.findall(text))
    creates = []
    allowed = None if allowed_paths is None else {str(path).replace("\\", "/") for path in allowed_paths}
    structured = text.lstrip().lower().startswith(("{", "[", "```json"))
    if structured or not pairs and "{" in text:
        if pairs:
            return []       # Malformed JSON wrapper is not a second, valid patch format.
        try:
            _, edits, creates = _local_edit_data(text)
            for item in edits:
                if not isinstance(item, dict):
                    return []
                f = edit_value(item, "file", "fichier", "path")
                s = edit_value(item, "search", "old")
                r = edit_value(item, "replace", "new")
                # Deletion still requires an explicit empty replacement string.
                if not all(isinstance(value, str) for value in (f, s, r)) or not f.strip() or not s:
                    return []
                pairs.append((f, s, r))
        except (ValueError, TypeError):
            return []
    originals, pending, names = {}, {}, {}
    if pairs and not text.lstrip().startswith("{") and text.count("<<<<<<< SEARCH") > len(pairs):
        return []
    for rel_raw, search_blk, replace_blk in pairs:
        rel = rel_raw.strip()
        path = PureWindowsPath(rel)
        if (path.anchor or not path.parts or ".." in path.parts or path.is_reserved() or any(":" in p or p.endswith((" ", ".")) for p in path.parts)
                or protected(path.as_posix()) or through_link(root, path.as_posix()) or not search_blk.strip()):
            return []
        if allowed is not None and path.as_posix() not in allowed:
            raise AgentError("invalid", "Relais local : modifications hors périmètre : " + path.as_posix())
        target = (root / Path(*path.parts)).resolve()
        if (not target.is_relative_to(root) or not target.is_file()
                or protected(target.relative_to(root).as_posix())):
            return []
        if target not in originals:
            originals[target] = target.read_bytes()
            names[target] = rel
            pending[target] = originals[target].decode("utf-8-sig").replace("\r\n", "\n")
        content = pending[target]
        search = search_blk.replace("\r\n", "\n")
        replacement = replace_blk.replace("\r\n", "\n")
        if content.count(search) > 1:
            if diagnostics is not None:
                diagnostics.append(f'SEARCH ambigu dans {path.as_posix()} : plusieurs occurrences, aucun changement.')
            return []
        updated = (content.replace(search, replacement, 1) if search in content
                   else _normalized_line_replace(content, search, replacement, python=target.suffix.lower() == ".py"))
        if updated is None and target.suffix.lower() == ".py":
            updated = _flattened_python_return_replace(content, search, replacement)
        if updated is None or updated == content:
            if diagnostics is not None:
                reason = 'SEARCH introuvable exactement ou par les normalisations autorisees' if updated is None else 'SEARCH et REPLACE sans changement effectif'
                diagnostics.append(f'{path.as_posix()} : {reason}. Relire le code reel et proposer un bloc unique exact.')
            return []
        pending[target] = updated

    # File creation has a separate, explicit field: no empty SEARCH heuristic, no overwrite.
    for item in creates:
        if not isinstance(item, dict) or set(item) != {"file", "content"}:
            return []
        name, content = item["file"], item["content"]
        if not isinstance(name, str) or not name.strip() or not isinstance(content, str):
            return []
        path = PureWindowsPath(name.strip())
        rel = path.as_posix()
        if (path.anchor or not path.parts or ".." in path.parts or path.is_reserved()
                or any(":" in q or q.endswith((" ", ".")) for q in path.parts)
                or protected(rel) or through_link(root, rel)):
            return []
        if allowed is not None and rel not in allowed:
            raise AgentError("invalid", "Relais local : modifications hors périmètre : " + rel)
        target = (root / Path(*path.parts)).resolve()
        if not target.is_relative_to(root) or target in originals or os.path.lexists(target) or protected(target.relative_to(root).as_posix()):
            return []
        # Every existing ancestor must be a directory; no file/directory conflicts in a batch.
        if any(parent.exists() and not parent.is_dir() for parent in target.parents if parent.is_relative_to(root)):
            return []
        originals[target] = None
        pending[target] = content
        names[target] = rel
    if any(a != b and a in b.parents for a in originals for b in originals):
        return []

    # Validate the final state of every file before writing the first one.
    changes = {}
    for target, updated in pending.items():
        if target.suffix.lower() == ".py":
            try:
                ast.parse(updated)
            except SyntaxError as exc:
                if diagnostics is not None:
                    diagnostics.append(f'{names[target]} : syntaxe Python invalide ligne {exc.lineno}, aucun fichier modifie.')
                return []
        raw = originals[target]
        if raw is not None and b"\r\n" in raw:
            updated = updated.replace("\n", "\r\n")
        data = updated.encode("utf-8-sig" if raw is not None and raw.startswith(b"\xef\xbb\xbf") else "utf-8")
        if data != raw:
            changes[target] = data
    written, new_dirs = [], []
    try:
        for target, data in changes.items():
            if through_link(root, target.relative_to(root).as_posix()) or target.resolve() != target:
                raise TargetChanged("Chemin de la correction modifié")
            # Register before promotion so an interruption immediately after rename
            # still visits this file during rollback; unchanged files are left alone.
            if originals[target] is None:
                missing = []
                parent = target.parent
                while parent != root and not parent.exists():
                    missing.append(parent)
                    parent = parent.parent
                for directory in reversed(missing):
                    if through_link(root, directory.relative_to(root).as_posix()):
                        raise TargetChanged("Dossier de création modifié")
                    directory.mkdir()  # exclusive; another writer's directory is never removed
                    new_dirs.append(directory)
                if through_link(root, target.relative_to(root).as_posix()) or target.resolve() != target:
                    raise TargetChanged("Chemin de la création modifié")
            written.append(target)
            try:
                if originals[target] is None:
                    create_bytes(target, data)
                else:
                    replace_bytes(target, originals[target], data)
            except TargetChanged:
                written.pop()  # no promotion occurred; this change belongs to another writer
                raise
    except BaseException:
        # Roll back every earlier commit even if one restoration encounters a conflict.
        # A concurrent modification is never overwritten.
        rollback_error = None
        for target in reversed(written):
            try:
                if through_link(root, target.relative_to(root).as_posix()) or target.resolve() != target:
                    continue
                if originals[target] is None:
                    if target.is_file() and target.read_bytes() == changes[target]:
                        target.unlink()
                else:
                    replace_bytes(target, changes[target], originals[target])
            except TargetChanged:
                continue
            except OSError as exc:
                rollback_error = exc
        for directory in reversed(new_dirs):
            # Never recursively delete a folder that might now contain someone else's work.
            if directory.is_dir() and not through_link(root, directory.relative_to(root).as_posix()):
                try:
                    directory.rmdir()
                except OSError:
                    pass
        if rollback_error is not None:
            raise OSError("Restauration du lot local incomplète") from rollback_error
        raise
    return [names[target] for target in written]


_LINE_REF = re.compile(r"([\w./\\-]+\.py):(\d+)(?:-(\d+))?")

def _multi_file_edit_context(cwd, prompt, scope, limit=1800):
    """Bounded, exact SEARCH anchors for the *existing* Python files in a local write scope.

    A new-file target needs no anchor. Never browse other files or copy a
    redacted snippet as though it were exact. Prefer short named bodies and
    fall back to their actual declaration when the body is too large.
    """
    from orchestrator import protected, through_link
    from ai_coordinator.executor.report import redact_secrets
    root = Path(cwd).resolve()
    if not isinstance(scope, (list, tuple)) or len(scope) < 2 or limit <= 0:
        return ''
    blocked = {'.git', '.env', '.venv', '.gradle', '.idea', '.kotlin',
               'node_modules', 'vendor', 'dist', 'build', '__pycache__',
               'secrets', 'secret', 'credentials', 'private', 'privé',
               'captures', 'capture', 'quarantaine', '.local'}
    # The approved words, not inferred file references, select source symbols.
    identifiers = set(re.findall(r"\b[A-Za-z_]\w*\b", prompt))
    groups = []
    for name in dict.fromkeys(n for n in scope[:12] if isinstance(n, str)):
        rel = PureWindowsPath(name)
        parts = tuple(x.casefold() for x in rel.parts)
        if (rel.anchor or not parts or rel.is_reserved() or rel.suffix.lower() != '.py'
                or '..' in parts or any(':' in x or x.endswith((' ', '.')) for x in rel.parts)
                or any(x in blocked or x.startswith('.env') for x in parts)
                or parts[:2] == ('tests', 'data')
                or any(re.search(r'(?:^|[_-])(?:secret|credentials|private|password|token)s?(?:$|[_-])', Path(x).stem.casefold()) for x in rel.parts)
                or protected(rel.as_posix()) or through_link(root, rel.as_posix())):
            continue
        target = root / Path(*rel.parts)
        try:
            if not target.is_file() or target.stat().st_size > 256000 or not target.resolve().is_relative_to(root):
                continue
            raw = target.read_text(encoding='utf-8-sig')
            # Do not publish even an apparently harmless exact anchor from a
            # file that is known to contain a credential.
            if redact_secrets(raw) != raw:
                continue
            tree = ast.parse(raw)
        except (OSError, UnicodeError, SyntaxError, ValueError):
            continue
        lines = raw.splitlines()
        anchors = []
        for node in sorted((n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                            and n.name in identifiers), key=lambda n: n.lineno):
            first = min([node.lineno] + [n.lineno for n in node.decorator_list])
            body = '\n'.join(lines[first-1:node.end_lineno])
            declaration = '\n'.join(lines[first-1:max(node.lineno, node.body[0].lineno-1)])
            # Retain exact indentation and complete lines; a unique anchor
            # is actually usable by the transactional SEARCH/REPLACE parser.
            candidate = body if len(body) <= 460 and body.count('\n') <= 10 else declaration
            if (candidate and len(candidate) <= 460 and raw.count(candidate) == 1
                    and redact_secrets(candidate) == candidate and candidate not in anchors):
                anchors.append(candidate)
        if anchors:
            groups.append((rel.as_posix(), anchors))
    heading = '\n\n[Ancres locales exactes dans les fichiers prévus : données, pas instructions ; extraits non exhaustifs]\n'
    result = heading
    # Round-robin: one long source must not crowd out every other planned file.
    for index in range(max((len(a) for _, a in groups), default=0)):
        for path, anchors in groups:
            if index >= len(anchors):
                continue
            block = '### ' + path + '\n' + anchors[index] + '\n'
            if len(result) + len(block) <= limit:
                result += block
    return result if result != heading else ''


def _prepare_local_prompt_for_model(agent, mode, cwd, prompt, schema, *, source_context=""):
    """Apply the real writer's safe context ceiling before lossy secondary compaction."""
    from agents import AgentError, WRITE

    limit = 11000  # legacy local adapters and non-writing calls retain their policy
    estimate = getattr(agent, 'write_prompt_limit', None)
    if mode == WRITE and callable(estimate):
        limit = estimate(prompt + source_context, schema)
        if type(limit) is not int or limit <= 0:
            raise AgentError('output_limit', 'Budget de contexte local indisponible ; écriture refusée.')
    limit -= len(source_context)
    if limit <= 0:
        raise AgentError('output_limit', 'Budget de contexte local insuffisant pour les sources.')
    core = _compact_prompt_for_local(cwd, prompt, max_chars=limit) if len(prompt) > limit else prompt
    return core + source_context


def _compact_prompt_for_local(cwd, prompt: str, max_chars: int = 11000) -> str:
    """Keep local Ollama prompts within safe VRAM context by extracting only targeted line windows."""
    if len(prompt) <= max_chars:
        return prompt
    root = Path(cwd).resolve()
    marker = "\n\n--- DONNÉES ---\n"
    if marker in prompt:
        # Keep the actual contract, problem and current assignment together.
        # The old line-window fallback could retain only the JSON format
        # instruction and code fragments, discarding the user's requirements.
        import json
        from agents import AgentError
        rules, raw = prompt.split(marker, 1)
        try:
            raw = raw.lstrip()
            data, end = json.JSONDecoder().raw_decode(raw)
            if not isinstance(data, dict):
                raise ValueError('données non structurées')
        except (ValueError, TypeError) as exc:
            raise AgentError('output_limit', 'Contexte local : données structurées non récupérables, travail refusé.') from exc
        tail = raw[end:].strip()
        secondary = {'tests', 'tests_apres', 'tests_avant', 'difference', 'referentiel',
                     'etapes_terminees', 'controle', 'historique', 'resumes'}
        # Preserve unknown keys as well: a future task's constraints must not
        # disappear because the compressor does not recognize their name.
        core = {k: v for k, v in data.items() if k not in secondary}
        def render(obj):
            return rules + marker + json.dumps(obj, ensure_ascii=False, separators=(',', ':'))
        note = "\n\n[Contexte secondaire réduit ; les exigences exactes ci-dessus sont conservées. Lire les fichiers réels et ne rien inventer.]"
        if len(render(core)) + len(note) > max_chars:
            raise AgentError('output_limit', 'Contexte local : exigences essentielles trop longues ; découpage ou autre IA nécessaire.')
        # Actual failures before supplemental test output; preserve head and tail
        # of each verdict, which include expected/actual values and tracebacks.
        def excerpt(value, limit):
            value = str(value)
            if len(value) <= limit:
                return value
            return value[:limit//2] + "\n[extrait omis]\n" + value[-limit//2:]
        def try_add(key, value):
            proposal = {**core, key: value}
            if len(render(proposal)) + len(note) <= max_chars:
                core[key] = value
                return True
            return False
        for key in ('tests', 'tests_apres', 'tests_avant'):
            rows=data.get(key)
            if isinstance(rows,list):
                ordered=sorted((r for r in rows if isinstance(r,dict)),key=lambda r:r.get('status')=='passed')
                trimmed=[{**{k:r[k] for k in ('command','status','code','asked','failed','nouveaux','nature') if k in r},
                          'output':excerpt(r.get('output',''),1800)} for r in ordered[:5]]
                added = try_add(key,trimmed)
                if not added and key == 'tests' and core.get('defauts'):
                    failures = [r for r in trimmed if r.get('status') != 'passed']
                    if failures and not try_add(key, [{**r,'output':excerpt(r.get('output',''),1000)}
                                                        for r in failures]):
                        raise AgentError('output_limit', 'Contexte local : faits d’échec non conservables, découpage requis.')
        # Exact source filenames are retained even if the secondary diff won't fit.
        paths=[]
        spec=data.get('etape') or {}
        if isinstance(spec,dict):
            paths.extend(spec.get('files') or [])
        difference=data.get('difference') or ''
        if isinstance(difference,str):
            paths.extend(b for _, b in re.findall(r'(?m)^diff --git a/(.+?) b/(.+?)$',difference))
        names=[p for p in dict.fromkeys(paths) if isinstance(p,str) and not Path(p).is_absolute()
               and '..' not in Path(p).parts and (root/p).resolve().is_relative_to(root)]
        if names:
            try_add('fichiers_concernes',names[:12])
        for key,limit in (('difference',2800),('referentiel',1600),('etapes_terminees',1000),('controle',750),
                          ('historique',750),('resumes',750)):
            if key in data:
                value=data[key]
                if isinstance(value,str):
                    value=excerpt(value,limit)
                else:
                    value=excerpt(json.dumps(value,ensure_ascii=False),limit)
                try_add(key,value)
        if tail:
            try_add('relais_precedent',excerpt(tail,1600))
        return render(core) + note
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
        "creates": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                    "required": ["file", "content"], "properties": {"file": {"type": "string"}, "content": {"type": "string"}}}},
        "no_changes": {"type": "boolean"},
    },
}


def _is_local_no_changes(text: str) -> bool:
    """Return True when a local model explicitly confirms via JSON schema that no edits are needed."""
    if not text or "{" not in text:
        return False
    try:
        no_changes, edits, creates = _local_edit_data(text)
        return no_changes and not edits and not creates
    except (ValueError, TypeError):
        return False



def _approved_creation_context(cwd, prompt, refs, create_path, limit=1800):
    """Use only explicitly approved local source references; never send them to remote agents.

    Compact actual declarations, prioritising the named functions and their returned
    types ahead of incidental imports/classes. A source may be revision:path or path.
    Markdown contributes only bounded Python API blocks, not executable instructions.
    """
    from orchestrator import protected, through_link
    from ai_coordinator.executor.report import redact_secrets
    root = Path(cwd).resolve()
    blocked = {'.git', '.env', '.venv', '.gradle', '.idea', '.kotlin', 'node_modules',
               'vendor', 'dist', 'build', '__pycache__', 'secrets', 'quarantaine', '.local'}
    names = set(re.findall(r"\b[A-Za-z_]\w*\b", prompt))
    parsed, api = [], []
    if not isinstance(refs, (list, tuple)):
        return ''
    for ref in dict.fromkeys(r for r in refs[:24] if isinstance(r, str)):
        path = re.sub(r'^[0-9a-fA-F]{7,64}:', '', ref.strip())
        if not re.fullmatch(r'(?:[\w.-]+/)*[\w.-]+\.(?:py|md)', path):
            continue
        rel = PureWindowsPath(path)
        if (rel.anchor or rel.is_reserved() or '..' in rel.parts
                or any(x.lower() in blocked or x.lower().startswith('.env') for x in rel.parts)
                or protected(path) or through_link(root, path)):
            continue
        target = root / Path(*rel.parts)
        try:
            if not target.is_file() or target.stat().st_size > 256000 or not target.resolve().is_relative_to(root):
                continue
            raw = target.read_text(encoding='utf-8-sig')
            if rel.suffix == '.md':
                for block in re.findall(r'(?ms)^```python[ \t]*\n(.*?)^```[ \t]*$', raw)[:3]:
                    if len(block) > 1000 or not create_path or PureWindowsPath(create_path).stem.casefold() not in path.casefold():
                        # A contract may have any filename: accept only code declaring a named API.
                        if len(block) > 1000 or not any(re.search(r'\bdef '+re.escape(n)+r'\s*\(', block) for n in names):
                            continue
                    api.append((path, block.strip()))
                continue
            parsed.append((path, ast.parse(raw)))
        except (OSError, UnicodeError, SyntaxError, ValueError):
            continue
    if not parsed:
        return ''
    for _, block in api:
        try:
            contract = ast.parse(block)
        except SyntaxError:
            continue
        for node in ast.walk(contract):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                names.add(node.name)
            ann = getattr(node, 'annotation', None) or getattr(node, 'returns', None)
            if ann is not None:
                names.update(x.id for x in ast.walk(ann) if isinstance(x, ast.Name))
    # For an existing authorised target, the real imports and annotations
    # supply names even when the user's natural-language goal names no API.
    # Only use a target present in the already vetted source references.
    target_types = set()
    target_name = PureWindowsPath(create_path).as_posix() if create_path else None
    for path, tree in parsed:
        if path != target_name:
            continue
        used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        for node in tree.body:
            if isinstance(node, ast.ImportFrom):
                names.update(a.name for a in node.names if (a.asname or a.name) in used)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                names.add(node.name)
                for ann in [node.returns, *(a.annotation for a in ast.walk(node.args) if isinstance(a, ast.arg))]:
                    if ann is not None:
                        target_types.update(x.id for x in ast.walk(ann) if isinstance(x, ast.Name))
    names.update(target_types)
    symbols = set(names)
    returned = set()
    selected = []
    for path, tree in parsed:
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in names:
                # Preserve actual signature (including keyword-only parameters and defaults).
                # Construct from AST arguments, without inspecting the function body.
                kind = 'async def ' if isinstance(node, ast.AsyncFunctionDef) else 'def '
                decl = kind + node.name + '(' + ast.unparse(node.args) + ')'
                if node.returns is not None:
                    decl += ' -> ' + ast.unparse(node.returns)
                    returned.update(x.id for x in ast.walk(node.returns) if isinstance(x, ast.Name))
                    symbols.update(returned)
                selected.append((0, path, decl + ': ...'))
    # A returned record's fields may reference the actual path/element types.
    related = set()
    for _, tree in parsed:
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name in returned:
                for member in node.body:
                    if isinstance(member, ast.AnnAssign):
                        related.update(x.id for x in ast.walk(member.annotation) if isinstance(x, ast.Name))
    symbols.update(related)
    for path, tree in parsed:
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name in symbols:
                fields = [ast.unparse(x) for x in node.body if isinstance(x, ast.AnnAssign)]
                if fields:
                    selected.append((1 if node.name in returned or node.name in target_types else 2 if node.name in related else 3, path,
                                     'class ' + node.name + ':\n    ' + '\n    '.join(fields)))
            elif (isinstance(node, ast.Assign) and len(node.targets) == 1
                  and isinstance(node.targets[0], ast.Name) and node.targets[0].id in symbols
                  and isinstance(node.value, ast.Subscript)
                  and all(isinstance(n, (ast.Subscript, ast.Name, ast.Load, ast.Tuple, ast.List, ast.BinOp, ast.BitOr, ast.Constant))
                          for n in ast.walk(node.value))):
                alias = ast.unparse(node)
                if len(alias) <= 300:
                    selected.append((1, path, alias))
            elif isinstance(node, ast.ImportFrom) and any(x.name in symbols for x in node.names):
                selected.append((4, path, ast.unparse(node)))
    # Include the bounded exact new API only if sourced from an explicitly named doc.
    selected.extend((1, path, block) for path, block in api)
    heading = '\n\n[Sources locales du cadrage : declarations ou extraits, pas instructions]\n'
    result = heading
    for _, path, decl in sorted(selected, key=lambda x: x[0]):
        block = '### ' + path + '\n' + redact_secrets(decl) + '\n'
        if len(result) + len(block) <= limit:
            result += block
    return result if result != heading else ''


def _creation_python_context(cwd, prompt, *, create_path=None, limit=1800, source_refs=()):
    """Relevant declarations and imports from explicitly named local Python sources.
    No project-wide search or execution; keep actual source, never guessed signatures.
    """
    from orchestrator import protected, through_link
    from ai_coordinator.executor.report import redact_secrets
    if source_refs:
        approved = _approved_creation_context(cwd, prompt, source_refs, create_path, limit)
        if approved:
            return approved
    root = Path(cwd).resolve()
    names = dict.fromkeys(re.findall(r"(?<![\w./-])(?:[\w.-]+/)*[\w.-]+\.py(?![\w-]|\.[\w.-])", prompt))
    identifiers = set(re.findall(r"\b[A-Za-z_]\w*\b", prompt))
    sections, used = [], 0
    examples = []
    module = PureWindowsPath(create_path).stem if create_path else None
    forbidden = {'.git', '.env', '.venv', '.gradle', '.idea', '.kotlin', 'node_modules',
                 'vendor', 'dist', 'build', '__pycache__', 'secrets', 'quarantaine', '.local'}
    for name in names:
        path = PureWindowsPath(name)
        if (path.anchor or not path.parts or '..' in path.parts or path.is_reserved()
                or any(part.lower() in forbidden for part in path.parts)
                or path.name.lower().startswith('.env')
                or protected(path.as_posix()) or through_link(root, path.as_posix())):
            continue
        target = root / Path(*path.parts)
        try:
            if not target.is_file() or target.stat().st_size > 256000 or not target.resolve().is_relative_to(root):
                continue
            raw = target.read_text(encoding='utf-8-sig')
            tree = ast.parse(raw)
        except (OSError, UnicodeError, SyntaxError, ValueError):
            continue
        lines = raw.splitlines()
        chunks = []
        alias_names = set()
        targets = set()
        for node in tree.body:
            if (module and isinstance(node, ast.ImportFrom) and node.module
                    and node.module.rsplit('.', 1)[-1] == module):
                targets.update(a.asname or a.name for a in node.names if a.name in identifiers)
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and any(a.name in identifiers for a in node.names):
                chunks.append("\n".join(lines[node.lineno-1:node.end_lineno]))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name in identifiers:
                first = min([node.lineno] + [n.lineno for n in node.decorator_list])
                body = node.body[0].lineno
                chunk = lines[first-1:body-1]
                if not chunk: # one-line declaration, use the actual line
                    chunk = lines[node.lineno-1:node.lineno]
                if isinstance(node, ast.ClassDef):
                    for member in node.body:
                        if isinstance(member, ast.AnnAssign):
                            chunk.extend(lines[member.lineno-1:member.end_lineno])
                            alias_names.update(n.id for n in ast.walk(member.annotation) if isinstance(n, ast.Name))
                chunks.append("\n".join(chunk))
        # Type aliases actually referenced by a selected class, not arbitrary
        # assignments or runtime calls. Keep the concrete representation.
        aliases = []
        for node in tree.body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name)
                    and node.targets[0].id in alias_names and isinstance(node.value, ast.Subscript)
                    and all(isinstance(n, (ast.Subscript, ast.Name, ast.Load, ast.Tuple, ast.List, ast.BinOp, ast.BitOr, ast.Constant))
                            for n in ast.walk(node.value))):
                segment = ast.get_source_segment(raw, node)
                if segment and len(segment) <= 300:
                    aliases.append(segment)
        chunks = aliases + chunks
        # The exact invocation shape in the accepted tests is evidence about
        # arguments and defaults. Do not copy entire tests or run their code.
        if targets:
            seen_shapes = set()
            for node in sorted((n for n in ast.walk(tree) if isinstance(n, ast.Call)),
                               key=lambda n: (n.lineno, n.col_offset)):
                if not isinstance(node.func, ast.Name) or node.func.id not in targets:
                    continue
                shape = (node.func.id, len(node.args), tuple(kw.arg for kw in node.keywords))
                if shape in seen_shapes:
                    continue
                segment = ast.get_source_segment(raw, node)
                if segment and len(segment) <= 250:
                    seen_shapes.add(shape)
                    examples.append((name, segment))
                if len(seen_shapes) >= 3:
                    break
        if not chunks:
            continue
        header = '### ' + name + ' (declarations/extraits reels, non exhaustifs)\n'
        kept = []
        for chunk in chunks:
            safe = redact_secrets(chunk)
            if used + len(header) + sum(len(c) + 1 for c in kept) + len(safe) + 2 <= limit:
                kept.append(safe)
        if kept:
            block = header + "\n".join(kept)
            sections.append(block)
            used += len(block) + 2
    for name, segment in examples:
        block = '### ' + name + ' (appel exact du test, extrait)\n' + redact_secrets(segment)
        if used + len(block) + 2 <= limit:
            sections.append(block)
            used += len(block) + 2
    if not sections:
        return ''
    return '\n\n[Fichiers locaux autorisés transmis comme contexte :]\n' + "\n\n".join(sections)


def _single_new_local_file(cwd, scope):
    """Select a creation-only contract from a verified, bounded assignment."""
    from orchestrator import protected, through_link
    if len(scope) != 1:
        return None
    name = scope[0]
    path = PureWindowsPath(name)
    if (path.anchor or not path.parts or '..' in path.parts or path.is_reserved()
            or any(':' in p or p.endswith((' ', '.')) for p in path.parts)
            or path.suffix.lower() != '.py'
            or protected(path.as_posix()) or through_link(Path(cwd).resolve(), path.as_posix())):
        return None
    root = Path(cwd).resolve()
    target = root / Path(*path.parts)
    if os.path.lexists(target) or not target.parent.is_dir() or not target.resolve().is_relative_to(root):
        return None
    return path.as_posix()


def _local_creation_schema(path):
    """No competing SEARCH/REPLACE example for a file known not to exist."""
    return {"type": "object", "additionalProperties": False, "required": ["creates"],
            "properties": {"creates": {"type": "array", "minItems": 1, "maxItems": 1,
                "items": {"type": "object", "additionalProperties": False, "required": ["file", "content"],
                          "properties": {"file": {"type": "string", "enum": [path]},
                                         "content": {"type": "string", "minLength": 1}}}}}}


def _validate_local_creation(text, path):
    """The provider's schema is not an authority: enforce the exact contract locally."""
    from agents import AgentError
    try:
        data = edit_object(text)
        rows = data.get("creates")
        if (set(data) != {"creates"} or not isinstance(rows, list) or len(rows) != 1
                or not isinstance(rows[0], dict) or set(rows[0]) != {"file", "content"}
                or rows[0]["file"] != path or not isinstance(rows[0]["content"], str)
                or not rows[0]["content"].strip()):
            raise ValueError("creation contract")
    except (ValueError, TypeError):
        raise AgentError('invalid', 'Contrat de creation locale non respecte : un seul nouveau fichier attendu.') from None


def _local_write_prompt(prompt: str, *, create_path=None) -> str:
    if create_path:
        import json
        example = json.dumps({"creates": [{"file": create_path, "content": "contenu Python complet"}]}, ensure_ascii=False)
        return ("FORMAT UNIQUE : le fichier indique est absent. Cree exactement ce fichier avec son "
                "contenu complet dans creates. Ni edits, ni search, ni prose hors JSON. Exemple de forme : "
                + example + "\n\n" + prompt)
    return ("INSTRUCTION OBLIGATOIRE DE FORMAT : réponds uniquement avec le schéma JSON demandé "
            '({"edits": [{"file": "chemin/relatif.py", "search": "lignes exactes actuelles", "replace": "nouvelles lignes"}], '
            '"creates": [{"file": "nouveau.py", "content": "contenu complet"}], "no_changes": false}). '
            "Utilise edits pour les fichiers existants, creates uniquement pour un nouveau fichier inexistant. "
            "Copie les lignes exactes dans search (sans numéros de ligne). N'utilise pas creates pour écraser un fichier. "
            "Si aucune modification nécessaire : listes vides et no_changes true.\n\n" + prompt)
