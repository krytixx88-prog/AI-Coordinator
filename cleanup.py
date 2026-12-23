"""Reversible cleanup of what Git does not track: propose, quarantine, restore, delete.

No agent takes part. Nothing is selected by default. An element that changed since it was
listed is left alone. Files leave the project by a move on the same disk, so they come back
identical; they are deleted only by a second, separate decision.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path, PurePosixPath
from uuid import uuid4

from orchestrator import remove_tree
from reflection import git, head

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


def _is_link(path):
    return os.path.islink(path) or os.path.isjunction(path)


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


def open_requests(root):
    """Names of branches with an open pull request; None when this cannot be known."""
    remotes = git(root, 'remote').split()
    if not remotes:
        return set()
    try:
        done = subprocess.run(['gh', 'pr', 'list', '--state', 'open', '--limit', '500', '--json', 'headRefName'],
                              cwd=root, capture_output=True, text=True, encoding='utf-8', timeout=30,
                              creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return {row['headRefName'] for row in json.loads(done.stdout)} if done.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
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


def scan(root, *, requests=open_requests, seconds=SCAN_SECONDS):
    """Read-only list of what could be cleaned, protected elements included with their reason."""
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
                if record['state'] != 'supprimé' and os.path.lexists(Path(record['root']) / record['name']):
                    path.unlink()  # never moved, or already back
                # Otherwise the disk may only be unplugged: the record is kept.
                continue
            if record['state'] != 'supprimé' and (root is None or record['root'] == str(Path(root).resolve())):
                rows.append(record)
        return sorted(rows, key=lambda r: -r['at'])

    def isolate(self, root, items, *, requests=open_requests):
        """Move chosen elements; returns (records, [(name, reason)]) for what was left alone."""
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
        record = next((r for r in self.held() if r['id'] == identifier), None)
        if record is None:
            raise ValueError('Élément absent de la quarantaine.')
        return record

    def restore(self, identifier):
        record = self._record(identifier)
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
