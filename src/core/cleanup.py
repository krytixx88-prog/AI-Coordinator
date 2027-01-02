"""Reversible cleanup of what Git does not track: propose, quarantine, restore, delete.

No agent takes part. Nothing is selected by default. An element that changed since it was
listed is left alone. Files leave the project by a move on the same disk, so they come back
identical; they are deleted only by a second, separate decision.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import marshal
import os
import re
import stat
import sys
import time
from pathlib import Path, PurePosixPath
from uuid import uuid4

from orchestrator import is_link as _is_link, remove_tree
from reflection import git, head, outside

REBUILD, CHECK, PROTECTED = 'reproductible', 'à vérifier', 'protégé'
SCAN_SECONDS = 45.0
RECENT_DAYS = 30
WORTHWHILE = 5_000_000   # inside a protected folder, small unknown files are left unmentioned
SAVED_REFS = 'refs/ai-coordinator/quarantaine/'

# name: what it is and how it comes back
KNOWN = {
    '__pycache__': 'Cache de Python, recréé tout seul', '.pytest_cache': 'Cache des tests, recréé tout seul',
    '.mypy_cache': 'Cache d’analyse, recréé tout seul', '.ruff_cache': 'Cache d’analyse, recréé tout seul',
    '.tox': 'Environnements de test, recréés par tox', 'htmlcov': 'Rapport de couverture, recréé par les tests',
    '.coverage': 'Mesure de couverture, recréée par les tests',
    'node_modules': 'Bibliothèques JavaScript, à réinstaller avec npm (réseau nécessaire)',
    'deriveddatacache': 'Cache d’Unreal, recréé au prochain lancement (peut être long)',
    'intermediate': 'Fichiers de compilation d’Unreal, recréés à la compilation'}
CONFIG = re.compile(r'^(?:\.env.*|\.vscode|\.idea|\.claude|\.codex|\.kilo.*|\.cursor|\.agents?|\.config'
                    r'|.*\.(?:toml|ini|cfg|conf|ya?ml|json|local|props|user))$', re.I)
SECRET = re.compile(r'^(?:\.env.*|id_(?:rsa|ed25519|ecdsa).*|credentials?(?:\..*)?|secrets?(?:\..*)?'
                    r'|.*\.(?:pem|key|pfx|p12|kdbx))$', re.I)
MAIN_BRANCHES = {'main', 'master', 'developpement', 'develop', 'dev', 'production', 'release'}


def measure(path, deadline=None):
    """Fingerprint by names, sizes and dates; never reads a file. None when not finished."""
    path, digest, size, newest, inside = Path(path), hashlib.sha256(), 0, 0, set()

    def add(name, info):
        nonlocal size, newest
        size, newest = size + info.st_size, max(newest, info.st_mtime_ns)
        digest.update(f'{name}\0{info.st_size}\0{info.st_mtime_ns}\n'.encode('utf-8', 'surrogatepass'))

    if _is_link(path) or path.is_file():
        add('', os.lstat(path))
    else:
        def fail(error):
            raise error
        for folder, folders, names in os.walk(path, onerror=fail):
            if deadline is not None and time.monotonic() > deadline:
                return None
            folders.sort()
            where = os.path.relpath(folder, path)
            for name in list(folders):
                digest.update(f'{where}/{name}/\n'.encode('utf-8', 'surrogatepass'))
                if name == '.git':
                    inside.add('git')
                if _is_link(os.path.join(folder, name)):
                    folders.remove(name)
                    inside.add('lien')
            for name in sorted(names):
                if name == '.git':
                    inside.add('git')
                elif name == 'pyvenv.cfg':
                    inside.add('python')
                elif SECRET.match(name):
                    inside.add('secret')
                add(f'{where}/{name}', os.lstat(os.path.join(folder, name)))
    return {'size': size, 'mtime': newest / 1e9, 'fingerprint': digest.hexdigest(), 'inside': sorted(inside)}


def classify(root, name, facts, origin='non suivi'):
    """(category, probable use, risk); doubt always protects."""
    path = PurePosixPath(name.rstrip('/'))
    leaf = path.name.lower()
    if facts is None:
        return PROTECTED, 'Contenu trop volumineux pour être vérifié', 'Inconnu'
    inside = set(facts['inside'])
    if 'git' in inside or leaf == '.git':
        return PROTECTED, 'Contient un dépôt Git', 'Travail peut-être unique'
    if 'python' in inside and leaf != '.tox':
        return PROTECTED, 'Environnement Python', 'Le projet ou ses tests cesseraient de fonctionner'
    if 'lien' in inside or _is_link(Path(root) / name.rstrip('/')):
        return PROTECTED, 'Contient un lien vers un autre dossier', 'Effet hors du projet'
    if leaf in KNOWN and (leaf != 'node_modules' or (Path(root) / path.parent / 'package.json').is_file()) and (
            leaf not in ('intermediate', 'deriveddatacache') or any((Path(root) / path.parent).glob('*.u*'))):
        return REBUILD, KNOWN[leaf], 'Faible'
    if leaf.endswith(('.pyc', '.pyo')):
        return REBUILD, 'Cache de Python, recréé tout seul', 'Faible'
    if leaf.endswith('.egg-info'):
        return PROTECTED, 'Installation locale du projet', 'Le projet pourrait ne plus être reconnu par Python'
    if 'secret' in inside or SECRET.match(leaf):
        return PROTECTED, 'Peut contenir des mots de passe ou des clés', 'Perte d’accès'
    if CONFIG.match(leaf):
        return PROTECTED, 'Réglages', 'Outils ou projet mal configurés'
    if origin == 'non suivi' and time.time() - facts['mtime'] < RECENT_DAYS * 86400:
        return PROTECTED, 'Travail récent, pas encore enregistré dans Git', 'Perte d’un travail en cours'
    return CHECK, 'Usage inconnu, contenu peut-être unique', 'À vérifier par vous'


def _items(root):
    """Untracked and ignored entries, each once, relative to the project."""
    found = {}
    for extra, origin in ((('--exclude-standard',), 'non suivi'),
                          (('--ignored', '--exclude-standard'), 'ignoré par Git')):
        raw = git(root, 'ls-files', '-o', '-z', '--directory', *extra)
        for name in filter(None, raw.split('\0')):
            found.setdefault(name, origin)
    return found


def _opened(path):
    """A plain folder whose direct children can be judged one by one."""
    leaf = path.name.lower()
    return (path.is_dir() and not _is_link(path) and leaf not in KNOWN and not leaf.endswith('.egg-info')
            and not SECRET.match(leaf) and (leaf == '.local' or not CONFIG.match(leaf))
            and not any(os.path.lexists(path / name) for name in ('.git', 'pyvenv.cfg')))


def open_requests(root, seconds=30):
    """Names of branches with an open pull request; None when this cannot be known."""
    remotes = git(root, 'remote').split()
    if not remotes:
        return set()
    done, text = outside(root, 'gh', 'pr', 'list', '--state', 'open', '--limit', '500', '--json', 'headRefName', timeout=seconds)
    try:
        return {row['headRefName'] for row in json.loads(text)} if done else None
    except ValueError:
        return None


def _branches(root, requests):
    used = {line.split('refs/heads/', 1)[1] for line in git(root, 'worktree', 'list', '--porcelain').splitlines()
            if line.startswith('branch refs/heads/')}
    rows = git(root, 'for-each-ref', '--merged=HEAD', 'refs/heads',
               '--format=%(refname:short)%09%(objectname)%09%(committerdate:unix)').splitlines()
    for row in rows:
        name, sha, date = row.split('\t')
        item = {'kind': 'branche', 'name': name, 'origin': 'branche', 'size': 0, 'mtime': float(date),
                'fingerprint': sha, 'use': 'Tous ses commits sont déjà dans la version courante',
                'risk': 'Faible', 'category': REBUILD}
        if name in used:
            item.update(category=PROTECTED, use='Ouverte dans une copie de travail', risk='Travail en cours')
        elif name.lower() in MAIN_BRANCHES or name.lower().startswith('release/'):
            item.update(category=PROTECTED, use='Branche principale', risk='Perte de repère')
        elif requests is None:
            item.update(category=PROTECTED, use='Demandes de fusion impossibles à vérifier', risk='Inconnu')
        elif name in requests:
            item.update(category=PROTECTED, use='Demande de fusion ouverte', risk='Travail en cours')
        yield item


LOCAL_CACHE = 'operation_non_git'
LOCAL_LIMIT = 128             # only direct entries in root/__pycache__, no recursive traversal
LOCAL_MAX_BYTES = 2_000_000   # per cache; at most 16 MB of candidate content per scan
LOCAL_TOTAL_BYTES = 16_000_000
LOCAL_MAX_SOURCE_BYTES = 256_000


def _present(path):
    try:
        return path.lstat()
    except FileNotFoundError:
        return None


def _no_git(root):
    """No fallback on a failed Git command: an actual or ambiguous repository keeps Git's guards."""
    for folder in (root, *root.parents):
        if _present(folder / '.git') is not None:
            return False
        if _present(folder / 'HEAD') is not None and _present(folder / 'objects') is not None:
            return False     # bare or damaged repository, never a plain operation folder
    if any(os.environ.get(k) for k in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_COMMON_DIR', 'GIT_INDEX_FILE')):
        raise ValueError('Contexte Git ambigu : aucun nettoyage sans Git.')
    return True


def _reparse(info):
    return bool(getattr(info, 'st_file_attributes', 0) & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0))


def _dir_chain(path):
    """Identity (not just name), without following any link, junction or other reparse point."""
    chain = []
    for part in reversed((path, *path.parents)):
        info = part.lstat()
        if not stat.S_ISDIR(info.st_mode) or _reparse(info) or _is_link(part) or not info.st_ino:
            raise ValueError('Dossier non ordinaire ou identité illisible : aucun déplacement.')
        chain.append([str(part), info.st_dev, info.st_ino])
    return chain


def _operation_root(root, *, require_no_git=True):
    path = Path(root).absolute()
    if os.name != 'nt':
        raise ValueError('Nettoyage opérationnel non-Git réservé à Windows : aucun déplacement.')
    if not path.drive or path.drive.startswith('\\') or path == Path(path.anchor):
        raise ValueError('Choisissez un dossier local ciblé, pas un volume entier ou partagé.')
    import ctypes
    if ctypes.windll.kernel32.GetDriveTypeW(str(path.anchor)) != 3:
        raise ValueError('Le dossier doit se trouver sur un disque local fixe.')
    home = Path.home().absolute()
    if path.is_relative_to(home.parent) and not path.is_relative_to(home):
        raise ValueError('Autre profil utilisateur : aucun déplacement.')
    broad = [home / n for n in ('Desktop', 'Documents', 'Downloads', 'Pictures', 'Videos', 'Music', 'OneDrive')]
    if home.is_relative_to(path) or path in broad:
        raise ValueError('Choisissez un sous-dossier opérationnel précis, pas une bibliothèque entière.')
    if path.is_relative_to(home):
        hidden = getattr(stat, 'FILE_ATTRIBUTE_HIDDEN', 0)
        for folder in (path, *path.parents):
            if folder == home:
                break
            if folder.name.startswith('.') or getattr(folder.lstat(), 'st_file_attributes', 0) & hidden:
                raise ValueError('Répertoire de profil caché : aucun déplacement.')
    sensitive = [home / 'AppData', home / '.ai-coordinator', home / '.codex',
                 *(home / n for n in ('OneDrive', 'Dropbox', 'Google Drive')),
                 *(Path(path.anchor) / n for n in ('Windows', 'Program Files', 'Program Files (x86)',
                                                  'ProgramData', '$Recycle.Bin', 'System Volume Information', 'Recovery'))]
    sensitive.extend(Path(os.environ[k]).absolute() for k in ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial')
                     if os.environ.get(k))
    sensitive.extend(Path(os.environ[k]).absolute() for k in ('SystemRoot', 'windir', 'ProgramFiles',
                     'ProgramFiles(x86)', 'ProgramW6432', 'ProgramData', 'APPDATA', 'LOCALAPPDATA') if os.environ.get(k))
    if any(path.is_relative_to(p) or p.is_relative_to(path) for p in sensitive):
        raise ValueError('Dossier système, applicatif ou profil protégé : aucun déplacement.')
    chain = _dir_chain(path)
    if path.resolve(strict=True) != path:
        raise ValueError('Dossier redirigé : aucun déplacement.')
    if require_no_git and not _no_git(path):
        raise ValueError('Un dépôt Git existe désormais : relisez le projet.')
    return path, chain


def _regular(path):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or _reparse(info)
            or _is_link(path) or not info.st_ino):
        raise ValueError('Fichier non ordinaire, lié ou identité illisible.')
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]


def _cache_bytes(path, *, maximum=LOCAL_MAX_BYTES, minimum=16):
    identity = _regular(path)
    if identity[2] < minimum or identity[2] > maximum:
        raise ValueError('Cache hors limites de cette lecture.')
    with path.open('rb') as stream:
        info = os.fstat(stream.fileno())
        if [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns] != identity or info.st_nlink != 1:
            raise ValueError('Fichier changé pendant la lecture.')
        data = stream.read(maximum + 1)
    if len(data) != identity[2] or _regular(path) != identity:
        raise ValueError('Fichier changé pendant la lecture.')
    return identity, data


def _local_candidate(root, chain, name, *, expected_size=None):
    # No arbitrary file/folder or path traversal: just a recognised direct Python cache.
    parts = PurePosixPath(name).parts
    if len(parts) != 2 or parts[0] != '__pycache__' or '\\' in name:
        raise ValueError('Cache hors périmètre de cette opération.')
    tag = re.escape(sys.implementation.cache_tag or '')
    match = re.fullmatch(r'([A-Za-z_][A-Za-z_0-9]*)\.' + tag + r'(?:\.opt-[12])?\.pyc', parts[1])
    if not match:
        raise ValueError('Nom du cache Python non reconnu.')
    source = root / (match[1] + '.py')
    cache = root / name
    dirs = _dir_chain(cache.parent)
    if dirs[:-1] != chain or not _no_git(cache.parent):
        raise ValueError('Le dossier du cache a changé ou appartient à Git.')
    if expected_size is not None and _regular(cache)[2] != expected_size:
        raise ValueError('Taille du cache modifiée depuis la sélection.')
    source_info, source_bytes = _cache_bytes(source, maximum=LOCAL_MAX_SOURCE_BYTES, minimum=0)
    if _dir_chain(cache.parent) != dirs:
        raise ValueError('Dossier du cache modifié pendant la lecture.')
    identity, data = _cache_bytes(cache)
    if time.time() - identity[3] / 1e9 < RECENT_DAYS * 86400:
        raise ValueError('Cache récent : laissé en place.')
    # Timestamp bytecode only: magic, flags, source size and timestamp must agree.
    # Never unmarshal or execute bytecode; hash-based or ambiguous cache formats stay untouched.
    if (data[:4] != importlib.util.MAGIC_NUMBER or data[4:8] != bytes(4)
            or int.from_bytes(data[8:12], 'little') != (source_info[3] // 1_000_000_000) & 0xffffffff
            or int.from_bytes(data[12:16], 'little') != source_info[2] & 0xffffffff
            or _regular(source) != source_info or _dir_chain(cache.parent) != dirs):
        raise ValueError('Cache non prouvé reproductible par sa source.')
    # Compare with freshly compiled bytes, but never execute source or deserialize cache contents.
    # Header-only imitations and mismatched bytecode are not proven regenerable.
    optimize = int(parts[1][-5]) if parts[1].endswith(('.opt-1.pyc', '.opt-2.pyc')) else 0
    try:
        code = compile(source_bytes, str(source), 'exec', dont_inherit=True, optimize=optimize)
        expected = marshal.dumps(code)
    except (SyntaxError, ValueError, OverflowError) as exc:
        raise ValueError('Source Python non recompilable : cache conservé.') from exc
    if data[16:] != expected or _regular(source) != source_info:
        raise ValueError('Octets du cache non reproduits par la source : conservé.')
    return {'kind': 'fichier', 'name': name, 'origin': LOCAL_CACHE, 'mode': LOCAL_CACHE,
            'category': REBUILD, 'use': 'Ancien cache Python reconnu, source présente', 'risk': 'Faible, restauration possible',
            'size': identity[2], 'mtime': identity[3] / 1e9,
            'fingerprint': hashlib.sha256(data).hexdigest(), 'identity': identity, 'source': source_info,
            'source_fingerprint': hashlib.sha256(source_bytes).hexdigest(), 'dirs': dirs}


def _scan_operation(root, seconds):
    root, chain = _operation_root(root)
    folder = root / '__pycache__'
    if _present(folder) is None:
        return []
    if _dir_chain(folder)[:-1] != chain or not _no_git(folder):
        raise ValueError('Dossier de cache protégé ou appartenant à Git.')
    deadline, total, found = time.monotonic() + seconds, 0, []
    with os.scandir(folder) as entries:
        for n, entry in enumerate(entries):
            if n >= LOCAL_LIMIT or time.monotonic() >= deadline or total >= LOCAL_TOTAL_BYTES:
                break
            if not entry.name.endswith('.pyc'):
                continue
            try:
                size = _regular(Path(entry.path))[2]
                if size + LOCAL_MAX_SOURCE_BYTES > LOCAL_TOTAL_BYTES - total or size > LOCAL_MAX_BYTES:
                    continue
                total += size + LOCAL_MAX_SOURCE_BYTES
                found.append(_local_candidate(root, chain, '__pycache__/' + entry.name))
            except (OSError, ValueError):
                continue      # doubt always leaves the file alone
    return sorted(found, key=lambda row: row['name'])


def scan(root, *, requests=open_requests, seconds=SCAN_SECONDS, operation=False):
    """Read-only list of what could be cleaned, protected elements included with their reason."""
    if operation and (not root or not Path(root).is_absolute()):
        raise ValueError('Un dossier opérationnel précis est requis.')
    if operation and os.name == 'nt':
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(str(Path(root).anchor)) != 3:
            raise ValueError('Choisissez un dossier opérationnel sur un disque local fixe.')
    if operation and _no_git(Path(root).absolute()):
        return _scan_operation(root, seconds)
    root, deadline, found = Path(root).resolve(), time.monotonic() + seconds, []
    head(root)
    # Known caches first: a huge unknown folder must not use up the time they need.
    known = lambda item: PurePosixPath(item[0].rstrip('/')).name.lower() not in KNOWN
    for name, origin in sorted(_items(root).items(), key=known):
        path = root / name.rstrip('/')
        try:
            facts = measure(path, deadline)
        except OSError:
            facts = None
        category, use, risk = classify(root, name, facts, origin)
        found.append({'kind': 'fichier', 'name': name.rstrip('/'), 'origin': origin, 'category': category,
                      'use': use, 'risk': risk, 'size': facts and facts['size'],
                      'mtime': facts and facts['mtime'], 'fingerprint': facts and facts['fingerprint']})
        # One secret or one environment must not hide everything else stored beside it.
        for child in sorted(path.iterdir()) if category == PROTECTED and facts and _opened(path) else ():
            try:
                facts = measure(child, deadline)
            except OSError:
                facts = None
            inner = f'{name.rstrip("/")}/{child.name}'
            category, use, risk = classify(root, inner, facts, origin)
            if category == REBUILD or category == CHECK and facts['size'] >= WORTHWHILE:
                found.append({'kind': 'fichier', 'name': inner, 'origin': origin, 'category': category, 'use': use,
                              'risk': risk, 'size': facts['size'], 'mtime': facts['mtime'],
                              'fingerprint': facts['fingerprint']})
    found += _branches(root, requests(root))
    order = {REBUILD: 0, CHECK: 1, PROTECTED: 2}
    return sorted(found, key=lambda i: (order[i['category']], -(i['size'] or 0), i['name']))


class Quarantine:
    """Elements set aside, each with a written record made before it moves."""

    def __init__(self, home):
        self.home = Path(home)

    def _base(self, root):
        # Same disk: a move is instant, complete or refused, and never a copy.
        anchor = Path(root).resolve().anchor
        return self.home if self.home.resolve().anchor == anchor else Path(anchor) / '.ai-coordinator-quarantaine'

    def _records(self):
        return self.home / 'registre'

    def _write(self, record):
        self._records().mkdir(parents=True, exist_ok=True)
        path = self._records() / (record['id'] + '.json')
        partial = path.with_suffix('.tmp')
        partial.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(partial, path)

    def held(self, root=None):
        """What is really in quarantine; an interrupted move is settled from the disk."""
        rows = []
        for path in sorted(self._records().glob('*.json')) if self._records().is_dir() else []:
            record = json.loads(path.read_text(encoding='utf-8'))
            if record['kind'] == 'fichier' and not os.path.lexists(record['stored']):
                if record.get('mode') == LOCAL_CACHE:
                    continue  # no inference or removal of a non-Git record on an absent disk/file
                if record['state'] != 'supprimé' and os.path.lexists(Path(record['root']) / record['name']):
                    path.unlink()  # never moved, or already back
                # Otherwise the disk may only be unplugged: the record is kept.
                continue
            if record['state'] != 'supprimé' and (root is None or record['root'] == str(Path(root).resolve())):
                rows.append(record)
        return sorted(rows, key=lambda r: -r['at'])

    def isolate(self, root, items, *, requests=open_requests, operation=False):
        """Move chosen elements; returns (records, [(name, reason)]) for what was left alone."""
        if any(i.get('mode') == LOCAL_CACHE for i in items):
            if not operation or not all(i.get('mode') == LOCAL_CACHE for i in items):
                raise ValueError('Accord opérationnel non-Git absent ou sélection ambiguë.')
            return self._isolate_operation(root, items)
        root, done, left = Path(root).resolve(), [], []
        listed = _items(root)
        listed = {name.rstrip('/'): origin for name, origin in listed.items()}
        branches = {}
        if any(i['kind'] == 'branche' for i in items):
            branches = {b['name']: b for b in _branches(root, requests(root))}
        for item in items:
            try:
                if item['kind'] == 'branche':
                    done.append(self._isolate_branch(root, item, branches))
                else:
                    done.append(self._isolate_file(root, item, listed))
            except (OSError, ValueError) as exc:
                reason = 'utilisé par un autre programme' if isinstance(exc, PermissionError) else str(exc)
                left.append((item['name'], reason))
        return done, left

    def _local_storage(self, root, *, create=False):
        home = self.home.absolute()
        if home.anchor != root.anchor or home.is_relative_to(root) or root.is_relative_to(home):
            raise ValueError('Quarantaine privée hors du dossier et sur le même disque indisponible.')
        # Inspect existing ancestors before any mkdir; only our private storage may be created.
        for folder in reversed((home, *home.parents)):
            if _present(folder) is not None:
                _dir_chain(folder)
        if create:
            home.mkdir(parents=True, exist_ok=True)
            for leaf in ('registre', 'elements'):
                folder = home / leaf
                folder.mkdir(exist_ok=True)
                _dir_chain(folder)
        if _dir_chain(home)[-1][1] != _dir_chain(root)[-1][1]:
            raise ValueError('Quarantaine sur un autre disque : aucun déplacement.')
        _dir_chain(home / 'registre')
        _dir_chain(home / 'elements')
        return home

    def _local_record_proof(self, record):
        identifier = record.get('id', '')
        if not re.fullmatch(r'[a-f0-9]{32}', identifier):
            raise ValueError('Identifiant de quarantaine invalide.')
        registry = self._records().absolute()
        dirs = _dir_chain(registry)
        if dirs != record.get('registry_dirs'):
            raise ValueError('Registre de quarantaine modifié.')
        path = registry / (identifier + '.json')
        identity, raw = _cache_bytes(path, maximum=128_000, minimum=2)
        if json.loads(raw.decode('utf-8')) != record or _dir_chain(registry) != dirs:
            raise ValueError('Enregistrement de quarantaine modifié.')
        return identity, hashlib.sha256(raw).hexdigest()

    def _isolate_operation(self, root, items):
        root, chain = _operation_root(root)
        if (len(items) > LOCAL_LIMIT or any(not isinstance(i.get('size'), int) or i['size'] < 0 for i in items)
                or sum(i['size'] + LOCAL_MAX_SOURCE_BYTES for i in items) > LOCAL_TOTAL_BYTES):
            raise ValueError('Sélection hors limites de cette opération.')
        home = self._local_storage(root, create=True)
        done, left = [], []
        registry_dirs = _dir_chain(home / 'registre')
        for item in items:
            try:
                if _operation_root(root)[1] != chain or _local_candidate(root, chain, item['name'], expected_size=item['size']) != item:
                    raise ValueError('Cache ou périmètre modifié depuis l’analyse.')
                identifier = uuid4().hex
                source = root / item['name']
                stored = home / 'elements' / identifier / source.name
                stored.parent.mkdir()
                storage_dirs = _dir_chain(stored.parent)
                record = {**item, 'id': identifier, 'root': str(root), 'stored': str(stored),
                          'at': time.time(), 'state': 'isolé', 'storage_dirs': storage_dirs, 'registry_dirs': registry_dirs}
                record_path = self._records() / (identifier + '.json')
                proof = None
                try:
                    if _dir_chain(self._records().absolute()) != registry_dirs or os.path.lexists(record_path):
                        raise ValueError('Registre de quarantaine modifié ou identifiant occupé.')
                    self._write(record)
                    proof = self._local_record_proof(record)
                    if (_operation_root(root)[1] != chain or _local_candidate(root, chain, item['name'], expected_size=item['size']) != item
                            or _dir_chain(stored.parent) != storage_dirs or self._local_record_proof(record) != proof):
                        raise ValueError('Cache ou périmètre modifié avant le déplacement.')
                    os.rename(source, stored)  # Windows refuses an existing destination
                except (OSError, ValueError):
                    if proof is not None and self._local_record_proof(record) == proof:
                        record_path.unlink()
                    if _dir_chain(stored.parent) == storage_dirs:
                        stored.parent.rmdir()
                    raise
                try:
                    identity, contents = _cache_bytes(stored)
                    if (identity != record['identity'] or hashlib.sha256(contents).hexdigest() != record['fingerprint']
                            or _dir_chain(stored.parent) != storage_dirs or self._local_record_proof(record) != proof):
                        raise ValueError('Empreinte ou registre différent.')
                except (OSError, ValueError) as exc:
                    raise ValueError('Déplacement enregistré, preuve non confirmée : cache conservé en quarantaine.') from exc
                done.append(record)
            except (OSError, ValueError) as exc:
                left.append((item['name'], str(exc)))
        return done, left

    def _restore_operation(self, record):
        root, _ = _operation_root(record['root'], require_no_git=False)
        target = root / record['name']
        if (target.parent != root / '__pycache__' or not re.fullmatch(r'[a-f0-9]{32}', record['id'])
                or target.suffix != '.pyc'):
            raise ValueError('Chemin de cache inattendu : aucune restauration.')
        if _dir_chain(target.parent) != record['dirs'] or os.path.lexists(target):
            raise ValueError('Dossier modifié ou fichier déjà présent : aucune restauration ni remplacement.')
        home = self._local_storage(root)
        proof = self._local_record_proof(record)
        stored = Path(record['stored'])
        if stored != home / 'elements' / record['id'] / target.name:
            raise ValueError('Emplacement de quarantaine inattendu.')
        if _dir_chain(stored.parent) != record['storage_dirs']:
            raise ValueError('Emplacement de quarantaine modifié.')
        identity, data = _cache_bytes(stored)
        if identity != record['identity'] or hashlib.sha256(data).hexdigest() != record['fingerprint']:
            raise ValueError('Cache incomplet ou modifié : aucune restauration.')
        if (_dir_chain(target.parent) != record['dirs'] or os.path.lexists(target)
                or _dir_chain(stored.parent) != record['storage_dirs'] or _regular(stored) != identity
                or self._local_record_proof(record) != proof):
            raise ValueError('Le dossier ou le cache a changé : aucune restauration.')
        os.rename(stored, target)  # Windows refuses an existing target, including during the final race
        try:
            returned, contents = _cache_bytes(target)
            if (returned != record['identity'] or hashlib.sha256(contents).hexdigest() != record['fingerprint']
                    or _dir_chain(target.parent) != record['dirs'] or _dir_chain(stored.parent) != record['storage_dirs']
                    or self._local_record_proof(record) != proof):
                raise ValueError('Empreinte ou registre différent.')
            stored.parent.rmdir()    # never recursive, after verifying the exact directory identity
            if self._local_record_proof(record) != proof or _dir_chain(target.parent) != record['dirs']:
                raise ValueError('Registre ou dossier modifié après restauration.')
            (self._records() / (record['id'] + '.json')).unlink()
        except (OSError, ValueError) as exc:
            raise ValueError('Déplacement de restauration effectué, mais vérification finale interrompue ; preuve conservée.') from exc
        return record

    def _isolate_file(self, root, item, listed):
        source = root / item['name']
        parent = str(PurePosixPath(item['name']).parent)
        if item['name'] not in listed and parent in listed and _opened(root / parent):
            listed = {**listed, item['name']: listed[parent]}
        if item['name'] not in listed or not source.resolve().is_relative_to(root) or source.resolve() == root:
            raise ValueError('absent, ou désormais suivi par Git')
        facts = measure(source, time.monotonic() + SCAN_SECONDS)
        if facts is None or facts['fingerprint'] != item['fingerprint']:
            raise ValueError('modifié depuis l’analyse')
        if classify(root, item['name'], facts, listed[item['name']])[0] == PROTECTED:
            raise ValueError('protégé')
        identifier = uuid4().hex
        stored = self._base(root) / 'elements' / identifier / source.name
        stored.parent.mkdir(parents=True)
        record = {'id': identifier, 'kind': 'fichier', 'root': str(root), 'name': item['name'],
                  'stored': str(stored), 'fingerprint': facts['fingerprint'], 'size': facts['size'],
                  'at': time.time(), 'state': 'isolé'}
        self._write(record)
        try:
            os.rename(source, stored)
        except OSError:
            (self._records() / (identifier + '.json')).unlink()
            stored.parent.rmdir()
            raise
        return record

    def _isolate_branch(self, root, item, branches):
        now = branches.get(item['name'])
        if now is None or now['fingerprint'] != item['fingerprint']:
            raise ValueError('modifiée depuis l’analyse')
        if now['category'] == PROTECTED:
            raise ValueError(now['use'])
        identifier = uuid4().hex
        record = {'id': identifier, 'kind': 'branche', 'root': str(root), 'name': item['name'],
                  'stored': SAVED_REFS + identifier, 'fingerprint': item['fingerprint'], 'size': 0,
                  'at': time.time(), 'state': 'isolé'}
        git(root, 'update-ref', record['stored'], item['fingerprint'])
        self._write(record)
        try:
            # Refused by Git if the branch moved in the meantime.
            git(root, 'update-ref', '-d', 'refs/heads/' + item['name'], item['fingerprint'])
        except ValueError:
            (self._records() / (identifier + '.json')).unlink()
            git(root, 'update-ref', '-d', record['stored'], item['fingerprint'])
            raise
        return record

    def _record(self, identifier):
        if not isinstance(identifier, str) or not re.fullmatch(r'[a-f0-9]{32}', identifier):
            raise ValueError('Identifiant de quarantaine invalide.')
        record = next((r for r in self.held() if r['id'] == identifier), None)
        if record is None:
            raise ValueError('Élément absent de la quarantaine.')
        return record

    def restore(self, identifier):
        record = self._record(identifier)
        if record.get('mode') == LOCAL_CACHE:
            return self._restore_operation(record)
        root = Path(record['root'])
        if record['kind'] == 'branche':
            git(root, 'update-ref', 'refs/heads/' + record['name'], record['fingerprint'], '0' * 40)
            git(root, 'update-ref', '-d', record['stored'], record['fingerprint'])
        else:
            target, stored = root / record['name'], Path(record['stored'])
            if os.path.lexists(target):
                raise ValueError(f'« {record["name"]} » existe de nouveau dans le projet : rien n’a été remplacé.')
            facts = measure(stored)
            if facts['fingerprint'] != record['fingerprint']:
                raise ValueError(f'Contenu incomplet ou modifié depuis la mise en quarantaine : rien n’a été '
                                 f'restauré. Ce qui reste se trouve dans {stored}.')
            target.parent.mkdir(parents=True, exist_ok=True)
            os.rename(stored, target)
            stored.parent.rmdir()
        (self._records() / (identifier + '.json')).unlink()
        return record

    def delete(self, identifier):
        """Second decision: this is the only place where anything is destroyed."""
        record = self._record(identifier)
        if record.get('mode') == LOCAL_CACHE:
            raise ValueError('Suppression définitive interdite pour un cache d’opération sans Git. Restauration possible.')
        if record['kind'] == 'branche':
            git(Path(record['root']), 'update-ref', '-d', record['stored'], record['fingerprint'])
        else:
            stored = Path(record['stored'])
            area = self._base(record['root']) / 'elements'
            if stored.parent != area / identifier:
                raise ValueError('Emplacement de quarantaine inattendu.')
            try:
                remove_tree(stored.parent)
            except OSError:
                pass  # said just below
            if stored.parent.exists():
                raise ValueError('Suppression incomplète : un fichier est encore utilisé. Réessayez plus tard.')
        record.update(state='supprimé', deleted_at=time.time())
        self._write(record)
        return record
