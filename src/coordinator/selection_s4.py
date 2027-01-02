"""Pure S4 impact selection. Shared by application and stdlib-only CI planning."""
from __future__ import annotations

import ast
import os
import re
import warnings
from collections import Counter, deque
from pathlib import Path, PurePosixPath, PureWindowsPath


# What a change may break everywhere: the whole suite, whatever else changed with it.
PYTEST_CONFIG = ('pytest.toml', '.pytest.toml', 'pytest.ini', '.pytest.ini', 'pyproject.toml', 'tox.ini', 'setup.cfg')
DEFAULT_TEST_FILES = ('test_*.py', '*_test.py')
TEST_CONFIG = (*PYTEST_CONFIG, 'conftest.py', 'setup.py', 'noxfile.py',
               'pipfile', 'pipfile.lock', 'poetry.lock', 'uv.lock', '.coveragerc')
PROTECTION = re.compile(r'secur|sécur|secret|protect|guard|sandbox|enclos|allowlist|permission|access[_-]?control|auth(?!or)|authori[sz]|redact|gitleaks|bandit', re.I)
DOCUMENTATION = ('.md', '.rst', '.txt', '.adoc')
DOC_NAMES = ('readme', 'license', 'licence', 'authors', 'changelog', 'notice', 'copying', 'contributing')
UNVISITED = ('__pycache__', 'node_modules', 'venv', 'site-packages')
READ_LIMIT = 4_000_000       # beyond, a Python file is not read: its imports stay unknown, never taken as none


def _is_test(rel, patterns=None):
    path = PurePosixPath(rel)
    if patterns is None:
        patterns = DEFAULT_TEST_FILES
    return rel.endswith('.py') and any(path.match(pattern) for pattern in patterns)


def _pytest_config(name, text):
    """None means pytest should keep looking for a configuration file."""
    import configparser
    import shlex

    if name.endswith('.toml'):
        import tomllib
        data = tomllib.loads(text)
        if name == 'pyproject.toml':
            data = data.get('tool', {})
            if 'pytest' not in data:
                return None
        section = data.get('pytest', {})
        options = section.get('ini_options', section)
    else:
        config = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            config.read_string(text)
        except configparser.Error as exc:
            raise ValueError(name) from exc
        section = 'tool:pytest' if name == 'setup.cfg' else 'pytest'
        if section not in config and name not in ('pytest.ini', '.pytest.ini'):
            return None
        options = config[section] if section in config else {}

    def values(key, default):
        if key not in options:
            return default
        items = options[key]
        if isinstance(items, str):
            items = shlex.split(items)
        if not isinstance(items, list) or not all(isinstance(p, str) and p for p in items):
            raise ValueError(name)
        return tuple(items)

    patterns = values('python_files', DEFAULT_TEST_FILES)
    if not all(PurePosixPath(p).parts for p in patterns):
        raise ValueError(name)
    return patterns, values('pythonpath', ())


def _names_any(text, words):
    """A dotted name or path must start here, not at the tail of another module or path."""
    # In f"{root}/docs/guide.md", only docs/guide.md starts after the expression.
    text = text.replace('\\\\', '/').replace('\\', '/').replace('}/', '} ')
    return any(re.search(rf'(?<![\w./-])(?:\./)?{re.escape(word)}(?!\w)', text) for word in words)


def _names_file(text, rel, reader):
    """An explicit reference can be rooted at the project or relative to the reader."""
    import posixpath

    name = posixpath.basename(rel)
    if name not in text:
        return False
    relative = posixpath.relpath('/' + rel, '/' + posixpath.dirname(reader))
    return _names_any(text, {rel, relative, name})


def _relative(root, entry):
    """A changed file as a clean project path; None when it cannot be one: empty, outside the project."""
    text = entry.strip().replace('\\', '/')
    if not text or '\0' in text:
        return None
    if PurePosixPath(text).is_absolute() or PureWindowsPath(text).drive:
        try:
            text = Path(text).resolve().relative_to(Path(root).resolve()).as_posix()
        except (ValueError, OSError, RuntimeError):
            return None
    parts = [p for p in text.split('/') if p not in ('', '.')]
    return '/'.join(parts) if parts and '..' not in parts else None


def _dependency_file(path):
    doc = path.suffix.lower() in DOCUMENTATION or path.stem.lower() in DOC_NAMES
    return (path.name.lower().startswith(('requirements', 'constraints'))
            or (not doc or path.suffix.lower() == '.txt')
            and any(part.lower() in ('requirements', 'constraints') for part in path.parts[:-1]))


def _included_dependencies(paths, read, unread):
    """Follow local pip inclusions relative to each manifest, without revisiting cycles."""
    import posixpath

    pending = [rel for rel in paths if _dependency_file(PurePosixPath(rel))]
    seen = set()
    while pending:
        rel = pending.pop()
        if rel in seen:
            continue
        seen.add(rel)
        try:
            manifest = read(paths[rel], 'utf-8-sig')
        except (OSError, RuntimeError):
            unread.append(rel)
            continue
        for line in manifest.splitlines():
            match = re.match(r'^\s*(?:-[rc]\s*|--(?:requirement|constraint)(?:\s+|=))(.+)', line)
            if match:
                name = re.split(r'\s+#', match[1], maxsplit=1)[0].strip().strip('"\'').replace('\\', '/')
                target = posixpath.normpath(posixpath.join(posixpath.dirname(rel), name))
                if target in paths:
                    pending.append(target)
    return seen


def _read_project(root, changed):
    """Read the root pytest naming rules, Python sources and changed paths without running project code."""
    base = Path(root).resolve()
    texts, unread = {}, []

    def inside(path):
        return path == base or base in path.parents

    def read(path, encoding='utf-8', errors='replace'):
        if not inside(path.resolve()) or not path.is_file() or path.stat().st_size > READ_LIMIT:
            raise OSError(str(path))
        return path.read_text(encoding=encoding, errors=errors)

    def failed(error):
        try:
            unread.append(Path(error.filename).resolve().relative_to(base).as_posix())
        except (TypeError, ValueError, OSError, RuntimeError):
            unread.append('.')

    if not base.is_dir():
        unread.append('.')
    patterns, pythonpath = None, []
    for name in PYTEST_CONFIG:
        path = base / name
        try:
            if not path.exists() and not path.is_symlink():
                continue
            config = _pytest_config(name, read(path, 'utf-8-sig', 'strict'))
            if config is not None:
                patterns, paths = config
                for entry in paths:
                    folder = Path(os.path.normpath(base / entry.replace('\\', '/')))
                    if inside(folder):
                        pythonpath.append('/'.join(folder.relative_to(base).parts))
                break
        except (OSError, RuntimeError, ValueError, ImportError, AttributeError, TypeError):
            unread.append(name)
            break
    paths = {}
    for top, dirs, names in os.walk(base, onerror=failed):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d not in UNVISITED)
        for name in sorted(names):
            path = Path(top, name)
            rel = path.relative_to(base).as_posix()
            paths[rel] = path
            if not name.endswith('.py'):
                continue
            try:
                texts[rel] = read(path)
            except (OSError, RuntimeError):
                unread.append(rel)
    states = {}
    for rel in changed:
        path = base / rel
        try:
            if not inside(path.resolve()):
                states[rel] = 'hors'
            elif path.is_file():
                states[rel] = 'fichier'
            else:
                states[rel] = 'autre' if path.exists() or path.is_symlink() else 'absent'
        except (OSError, RuntimeError):
            states[rel] = 'autre'
    dependencies = _included_dependencies(paths, read, unread) if changed else set()
    return {'texts': texts, 'unread': sorted(set(unread)), 'states': states, 'patterns': patterns,
            'pythonpath': pythonpath, 'dependencies': dependencies}


def _imports(text, bindings=None):
    """(level, module, names) of every import, even inside a function or a try; read, never run."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            tree = ast.parse(text)
    except (SyntaxError, ValueError):       # unreadable for Python: its import lines still say what it uses
        found = []
        for m in re.finditer(r'^[ \t]*from[ \t]+(\.*)([\w.]*)[ \t]+import[ \t]+\(?([\w \t,]+)|^[ \t]*import[ \t]+([\w. \t,]+)', text, re.M):
            if m.group(4):
                found += [(0, n.split()[0], ()) for n in m.group(4).split(',') if n.split()]
            else:
                found.append((len(m.group(1)), m.group(2), tuple(n.split()[0] for n in m.group(3).split(',') if n.split())))
        return found
    loaders = {'import_module'}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if not node.level and node.module == 'importlib':
                loaders.update(a.asname or a.name for a in node.names if a.name == 'import_module')
            if bindings is not None:
                bindings.update(a.name for a in node.names)
        if bindings is not None and isinstance(node, (ast.Import, ast.ImportFrom)):
            bindings.update(a.asname for a in node.names if a.asname)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [(0, alias.name, ()) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            found.append((node.level, node.module or '', tuple(a.name for a in node.names if a.name != '*')))
        elif (isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant)
              and isinstance(node.args[0].value, str)):
            function = getattr(node.func, 'attr', getattr(node.func, 'id', ''))
            if function not in ('import_module', '__import__') and not (isinstance(node.func, ast.Name) and function in loaders):
                continue
            module = node.args[0].value
            level = 0
            if module.startswith('.') and function in loaders:
                package = node.args[1] if len(node.args) > 1 else next(
                    (kw.value for kw in node.keywords if kw.arg == 'package'), None)
                if isinstance(package, ast.Constant) and isinstance(package.value, str):
                    from importlib.util import resolve_name
                    try:
                        module = resolve_name(module, package.value)
                    except ImportError:
                        continue
                elif isinstance(package, ast.Name) and package.id == '__package__':
                    level = len(module) - len(module.lstrip('.'))
                    module = module[level:]
            found.append((level, module, ()))
    return found


def _without_imported_names(text, bindings):
    """Leave filenames, comments and quoted module names intact. Imports already have resolved edges."""
    import io
    import tokenize

    lines = io.StringIO(text).readlines()
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.NAME and token.string in bindings:
                row, col = token.start
                line = lines[row - 1]
                lines[row - 1] = line[:col] + ' ' * len(token.string) + line[token.end[1]:]
    except (tokenize.TokenError, IndentationError):
        return text
    return ''.join(lines)


def _resolve(files, stem):
    """'a/b/c': the file it is, with the package files run on the way; [] when it is not in the project."""
    for candidate in (stem + '.py', stem + '/__init__.py'):
        if candidate in files:
            parts = stem.split('/')
            return [candidate] + [p for p in ('/'.join(parts[:i]) + '/__init__.py' for i in range(1, len(parts))) if p in files]
    return []


def _top(files, rel):
    """The folder Python starts from for this file: the first one up that is not a package."""
    top = list(PurePosixPath(rel).parent.parts)
    while top and '/'.join(top + ['__init__.py']) in files:
        top.pop()
    return '/'.join(top)


def _targets(files, rel, imports, pythonpath=()):
    """Project files this one imports: relative imports within its package, the others as Python would find them,
    including pytest's configured import roots in their declared order."""
    own = PurePosixPath(rel).parent.parts
    bases = list(dict.fromkeys([*pythonpath, _top(files, rel), '', 'src']))
    found = set()
    for level, module, names in imports:
        if level and level - 1 > len(own):
            continue
        places = ['/'.join(own[:len(own) - level + 1])] if level else bases
        for place in places:
            stem = '/'.join(p for p in (place, module.replace('.', '/')) if p)
            hits = [h for name in names for h in _resolve(files, f'{stem}/{name}' if stem else name)]
            whole = _resolve(files, stem) if stem else []
            if hits or whole:
                found.update(hits, whole)
                break
    found.discard(rel)
    return found


def _reach(users, starts):
    """Distance from the changed files to everything that uses them, imports followed back; cycles end it."""
    distance, queue = dict.fromkeys(starts, 0), deque(sorted(starts))
    while queue:
        node = queue.popleft()
        for user in sorted(users.get(node, ())):
            if user not in distance:
                distance[user] = distance[node] + 1
                queue.append(user)
    return distance


def _nearby_limit(total):
    """How many test files still count as « related » in a suite of this size; None: small enough to run them all."""
    return min(25, total // 4) if total >= 10 else None


def _count(n):
    return f'{n} fichier{"s" if n > 1 else ""} de test'


def _decide(project, changed, renamed=(), jalon=False, unknown=False):
    """The decision alone, from what was read: no reading, no writing, no command."""
    texts = project['texts'].copy()
    files = set(texts)
    patterns = project.get('patterns')
    tests = sorted(f for f in files if _is_test(f, patterns))

    def whole(why, more=0):
        tail = f', et {more} autre{"s" if more > 1 else ""} risque{"s" if more > 1 else ""} critique{"s" if more > 1 else ""}' if more else ''
        return {'portee': 'entiere', 'tests': tests, 'raison': f'Suite entière : {why}{tail}.'}

    if jalon:
        return whole('un jalon exige la suite complète')
    if unknown:
        return whole('la liste des fichiers modifiés est inconnue ou contient un chemin hors du projet')
    if not changed:
        return whole('aucun fichier prévu, impact inconnu')
    users = {f: set() for f in files}
    changed_stems = {PurePosixPath(rel).stem for rel in changed}
    for f in sorted(files):
        bindings = set() if _is_test(f, patterns) else None
        imports = _imports(texts[f], bindings)
        for target in _targets(files, f, imports, project.get('pythonpath', ())):
            users[target].add(f)
        if bindings and not bindings.isdisjoint(changed_stems):
            texts[f] = _without_imported_names(texts[f], bindings & changed_stems)
    for f in files:          # what a conftest.py imports reaches every test of its folder
        if PurePosixPath(f).name == 'conftest.py':
            folder = str(PurePosixPath(f).parent)
            users[f].update(t for t in tests if folder == '.' or t.startswith(folder + '/'))
    stems = Counter(PurePosixPath(f).stem for f in files)
    names = Counter(PurePosixPath(f).name for f in files)

    def words(rel):
        """How a test names a file: its path, its dotted name, its own name only when no other file has it."""
        path, found = PurePosixPath(rel), {rel}
        for base in dict.fromkeys([_top(files, rel), '', 'src']):
            if not base or rel.startswith(base + '/'):
                dotted = rel[len(base) + 1 if base else 0:].removesuffix('.py').removesuffix('/__init__').replace('/', '.')
                if '.' in dotted:
                    found.add(dotted)
        if path.name != '__init__.py' and names[path.name] == 1:
            found.add(path.name)
        if path.stem != '__init__' and stems[path.stem] == 1 and len(path.stem) > 3:
            found.add(path.stem)
        return found

    causes, retained, direct = [(4, f'{old} a été renommé') for old in renamed], set(), set()
    for rel in changed:
        state, path = project['states'].get(rel, 'autre'), PurePosixPath(rel)
        doc = path.suffix.lower() in DOCUMENTATION or path.stem.lower() in DOC_NAMES
        if state == 'hors':
            causes.append((1, f'{rel} sort du projet'))
        elif path.name.lower() in TEST_CONFIG or _dependency_file(path) or rel in project.get('dependencies', ()):
            causes.append((2, f'{rel} configure les tests ou les dépendances'))
        elif not doc and rel not in tests and PROTECTION.search(rel):
            causes.append((3, f'{rel} touche aux protections ou à la sécurité'))
        elif state == 'absent':
            causes.append((4, f'{rel} a été supprimé ou renommé'))
        elif state != 'fichier':
            causes.append((5, f'{rel} n’est pas un fichier lisible du projet'))
        else:
            # A file that is not Python counts through the code that reads it; a documentation nothing reads, not at all.
            starts = {rel} if rel.endswith('.py') else {f for f in sorted(files) if _names_file(texts[f], rel, f)}
            if not starts:
                if not doc:
                    causes.append((7, f'aucun test ne couvre {rel}, qu’aucun code Python ne lit'))
                continue
            distance = _reach(users, starts)
            found = distance.keys() & tests
            named = {t for t in tests if any(_names_any(texts[t], words(s)) for s in starts)}
            if not found | named:
                causes.append((7, f'aucun test ne couvre {rel}'))
                continue
            retained |= found | named
            direct |= named | {t for t in found if distance[t] <= 1}
    if project['unread']:
        causes.append((6, f'{project["unread"][0]} n’a pas pu être lu : ses dépendances restent inconnues'))
    if causes:
        causes.sort()
        return whole(causes[0][1], len(causes) - 1)
    if not retained:
        return {'portee': 'liees', 'tests': [], 'raison': 'Aucun test à lancer : seule une documentation que rien ne lit a changé.'}
    far, limit = retained - direct, _nearby_limit(len(tests))
    if far and direct and limit is not None and len(retained) > limit:
        # A central module reaches nearly every test: the milestones and critical changes above run them all.
        return {'portee': 'liees', 'tests': sorted(direct), 'raison':
                f'Tests liés : {_count(len(direct))} couvrant directement les fichiers modifiés. {len(far)} atteints seulement par '
                'des imports indirects, laissés à la suite entière des jalons et des changements critiques.'}
    if far:
        return {'portee': 'elargie', 'tests': sorted(retained), 'raison':
                f'Portée élargie : {_count(len(retained))} couvrant les fichiers modifiés, dont {len(far)} par des imports indirects.'}
    return {'portee': 'liees', 'tests': sorted(retained), 'raison':
            f'Tests liés : {_count(len(retained))} couvrant directement les fichiers modifiés (import, mention ou modification).'}


def choisir_tests(root, fichiers, jalon=False):
    """The tests a change needs: {'portee': 'liees' | 'elargie' | 'entiere', 'tests': [...], 'raison': '...'}.

    The same files give the same answer. Nothing is written, run, asked, nor sent to an AI: the project is only read,
    each path checked first. When in doubt, the whole suite: a doubt is never taken for an absence of risk."""
    changed, renamed, unknown = set(), set(), fichiers is None or isinstance(fichiers, (str, bytes))
    try:
        entries = [] if unknown else list(fichiers)
    except TypeError:
        entries, unknown = [], True
    for entry in entries:
        if not isinstance(entry, str):
            unknown = True
            continue
        parts = entry.split(' -> ')       # « ancien -> nouveau », as Git says a renaming
        paths = [_relative(root, part) for part in parts]
        if len(parts) > 2 or None in paths:
            unknown = True
            continue
        changed.update(paths)
        if len(paths) == 2:
            renamed.add(paths[0])
    changed = sorted(changed)
    return _decide(_read_project(root, changed), changed, sorted(renamed), bool(jalon), unknown)
