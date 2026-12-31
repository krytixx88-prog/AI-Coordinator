"""Read-only health report of a project: storage, duplicates, cleanup, archiving, documents, Git.

Nothing here writes, moves, compresses or deletes, and no AI takes part. What may be cleaned is
judged by cleanup.py, which also keeps the only quarantine; tracked files come from project_audit.py.
This module measures, cross-checks and says how sure it is. Not connected to the application yet.

    python src/security/health.py <folder> [--quick] [--json report.json]
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import zlib
from collections import defaultdict
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

# Exécution directe depuis les sources, sans dépendre d'un .pth installé.
if __name__ == '__main__' and not getattr(sys, 'frozen', False):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ai_coordinator_paths import activate
    activate()

from cleanup import CHECK, KNOWN, PROTECTED, REBUILD, SECRET, WORTHWHILE, _opened, classify, measure, scan
from local_history import prefix
from orchestrator import is_link

# States: no global score. 'partiel' and 'non vérifié' are never shown as a success.
# 'conforme' needs every check of its subject; 'périmé' is said when the report is shown, never stored.
FINE, ADVICE, CRITICAL, UNKNOWN, PARTIAL, NONE, STALE = ('conforme', 'entretien conseillé', 'anomalie critique', 'non vérifié',
                                                       'partiel', 'sans objet', 'périmé')
PROVEN, ESTIMATED, SUSPECTED = 'prouvé', 'estimé', 'suspicion'
QUICK_S, DEEP_S = 10.0, 120.0
STALE_DAYS = 7
MIN_TWIN = 1_000             # smaller duplicates cost more to discuss than they free
TEXT_FILE, TEXT_TOTAL = 2_000_000, 60_000_000
SAMPLE, SAMPLES = 256_000, 12
LOW_DISK = 2_000_000_000
GIT_S = 30.0                 # no single Git command may use up the time of the others
LOOSE = 6700                 # Git's own threshold before it repacks by itself
AREAS = ('fichiers du projet', 'historique Git', 'dépendances installées', 'caches', 'fabrication et livrables',
         'sauvegardes et archives', 'autres fichiers locaux')
TRACKED, GIT, DEPS, CACHE, BUILD, SAVED, OTHER = AREAS
BUILDS = {'build', 'dist', 'out', 'target', 'binaries', 'release', 'debug', 'obj'}
KEPT = re.compile(r'(?:^|[._ -])(?:backups?|sauvegardes?|archives?|old|bak)(?:$|[._ -])|\.(?:bak|old|zip|7z|rar|tar|gz|tgz)$', re.I)
PACKED = {'.zip', '.7z', '.rar', '.gz', '.tgz', '.xz', '.png', '.jpg', '.jpeg', '.webp', '.mp3', '.mp4', '.ogg', '.pyz', '.whl',
          '.docx', '.xlsx', '.xlsm', '.pptx', '.pdf'}
# A file that only its own tool writes proves what the folder is.
WORKSHOPS = {'Analysis-00.toc': 'Dossier de travail de PyInstaller, recréé à la fabrication',
             'base_library.zip': 'Programme assemblé par PyInstaller, recréé à la fabrication',
             'CMakeCache.txt': 'Dossier de travail de CMake, recréé à la compilation'}
TEXTS = {'.md', '.rst', '.txt', '.py', '.js', '.ts', '.tsx', '.jsx', '.mjs', '.json', '.toml', '.yaml', '.yml', '.ini', '.cfg', '.cmd',
         '.bat', '.ps1', '.sh', '.spec', '.iss', '.cpp', '.h', '.hpp', '.c', '.cs', '.java', '.kt', '.go', '.rs', '.html', '.css',
         '.xml', '.vue', '.bas', '.cls', '.frm', '.uplugin', '.uproject', '.cmake', '.sql'}
CODES = {'.py', '.js', '.ts', '.tsx', '.jsx', '.mjs', '.cpp', '.c', '.cs', '.java', '.kt', '.go', '.rs', '.ps1', '.sh', '.bas', '.cls'}
# Found by a tool or a person without ever being named.
ALONE = re.compile(r'^(?:readme|agents|claude|license|licence|contributing|changelog|security|tasks|third_party|__init__|__main__|conftest'
                   r'|index|main|setup|\.).*|^test_.*|.*[._]test\..*|.*\.spec\..*', re.I)
EXAMPLE = re.compile(r'example|sample|template|exemple|modele', re.I)


class Halt(Exception):
    """Time spent or stop asked: what is already measured is kept and said to be partial."""


class Budget:
    def __init__(self, seconds, stop=None):
        self.end, self.stop = time.monotonic() + seconds, stop

    def check(self):
        if self.stop is not None and self.stop.is_set():
            raise Halt('arrêt demandé')
        if time.monotonic() > self.end:
            raise Halt('temps prévu écoulé')

    def left(self):
        return max(0.1, self.end - time.monotonic())


# ------------------------------------------------------------------ disk

def _allocator():
    """(path, stat) -> (bytes really taken on the disk, names of the same content, its identity when several). Never reads the content."""
    if os.name != 'nt':
        return lambda path, info: (info.st_blocks * 512, info.st_nlink, (info.st_dev, info.st_ino) if info.st_nlink > 1 else None)
    import ctypes
    from ctypes import wintypes

    class Standard(ctypes.Structure):
        _fields_ = [('allocated', ctypes.c_longlong), ('end', ctypes.c_longlong), ('links', wintypes.DWORD),
                    ('pending', ctypes.c_ubyte), ('directory', ctypes.c_ubyte)]
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.GetFileInformationByHandleEx.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.GetFileInformationByHandle.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    invalid = ctypes.c_void_p(-1).value

    def ask(path, info):
        full = str(path)
        full = full if full.startswith('\\\\') else '\\\\?\\' + full
        # No access asked for (0): only the description of the file; everything stays shared with the other programs.
        handle = kernel.CreateFileW(full, 0, 7, None, 3, 0x02200000, None)
        if handle in (None, invalid):
            return None, 1, None
        try:
            found = Standard()
            done = kernel.GetFileInformationByHandleEx(handle, 1, ctypes.byref(found), ctypes.sizeof(found))
            if not done or found.links < 2:
                return (found.allocated if done else None), 1, None
            facts = (wintypes.DWORD * 13)()     # BY_HANDLE_FILE_INFORMATION: volume at 7, file number at 11 and 12
            known = kernel.GetFileInformationByHandle(handle, facts)
            return found.allocated, found.links, (facts[7], facts[11], facts[12]) if known else None
        finally:
            kernel.CloseHandle(handle)
    return ask


def _rounded(path, info):
    """Quick estimate, without opening anything: whole blocks of 4 KB, very small files being kept in the disk's own table."""
    return (0 if info.st_size < 700 else -(-info.st_size // 4096) * 4096), 1, None


def _area(name, tracked, folders):
    """Where a file belongs; tracked files win over any folder name."""
    if tracked is not None and name in tracked:
        return TRACKED
    parts = [p.lower() for p in PurePosixPath(name).parts]
    if '.git' in parts:
        return GIT
    if any(name.startswith(f + '/') for f in folders):
        return DEPS
    if 'node_modules' in parts[:-1]:
        return DEPS
    if any(p in KNOWN for p in parts) or name.lower().endswith(('.pyc', '.pyo')):
        return CACHE
    if any(KEPT.search(p) for p in parts):
        return SAVED
    if any(p in BUILDS for p in parts[:-1]):
        return BUILD
    return OTHER if tracked is not None else TRACKED


def survey(root, tracked, budget, note, exact=True, skip=lambda name: False):
    """Every file once: name, sizes, date, area. Links to another place are counted, never followed."""
    ask = _allocator() if exact else _rounded
    files, environments, links, todo = [], [], [], [(Path(root), '')]
    seen = 0
    try:
        while todo:
            budget.check()
            folder, where = todo.pop()
            try:
                entries = list(os.scandir(folder))
            except OSError as exc:
                note['illisibles'].append(f'{where or "."} ({type(exc).__name__})')
                continue
            if any(e.name == 'pyvenv.cfg' for e in entries):
                environments.append(where.rstrip('/'))
            for entry in entries:
                name = where + entry.name
                if skip(name):
                    continue
                try:
                    if is_link(entry.path):
                        links.append(name)
                    elif entry.is_dir(follow_symlinks=False):
                        todo.append((Path(entry.path), name + '/'))
                    elif entry.is_file(follow_symlinks=False):
                        info = entry.stat(follow_symlinks=False) if os.name == 'nt' else os.lstat(entry.path)
                        taken, count, same = ask(entry.path, info)
                        files.append({'name': name, 'size': info.st_size, 'taken': taken, 'links': count, 'id': same, 'mtime': info.st_mtime_ns})
                except OSError as exc:
                    note['illisibles'].append(f'{name} ({type(exc).__name__})')
                seen += 1
                if seen % 200 == 0:
                    budget.check()
    except Halt as exc:
        note['limites'].append(f'Inventaire incomplet : {exc}, {len(files)} fichiers lus.')
    for f in files:
        f['area'] = _area(f['name'], tracked, environments)
    note['liens'] = links
    return files


def _once(files):
    """The same files, a content with several names being kept once: the disk holds it once."""
    seen = set()
    return [f for f in files if f['id'] is None or not (f['id'] in seen or seen.add(f['id']))]


def _sum(files):
    alone = _once(files)
    known = [f['taken'] for f in alone if f['taken'] is not None]
    return {'fichiers': len(files), 'taille': sum(f['size'] for f in files),
            'occupe': sum(known) if len(known) == len(alone) else None}


def _taken(files):
    """Space given back by removing these files: a content is freed with its last name, and only once."""
    names = defaultdict(int)
    for f in files:
        names[f['id']] += 1
    return sum(f['size'] if f['taken'] is None else f['taken'] for f in _once(files)
               if f['links'] == 1 or f['id'] is not None and names[f['id']] >= f['links'])


# ------------------------------------------------------------ duplicates

def _digest(path, budget, whole=True):
    digest = hashlib.sha256()
    with open(path, 'rb') as f:
        while block := f.read(1 << 20 if whole else 65536):
            budget.check()      # a file of several GB must not outlast a stop
            digest.update(block)
            if not whole:
                break
    return digest.digest()


def twins(root, files, budget, note):
    """Groups of identical files, compared by full content. Names that may hold a secret are never opened."""
    sizes, groups, read = defaultdict(list), [], 0
    for f in _once(files):
        if f['area'] == GIT or f['size'] < MIN_TWIN:
            continue
        if SECRET.match(PurePosixPath(f['name']).name):
            note['secrets'] += 1
            continue
        sizes[f['size']].append(f)
    try:
        # Largest first: if time runs out, what matters most has been compared.
        for size in sorted((s for s, same in sizes.items() if len(same) > 1), reverse=True):
            for whole in (False, True):
                found = defaultdict(list)
                for f in sizes[size]:
                    budget.check()
                    try:
                        found[_digest(Path(root) / f['name'], budget, whole)].append(f)
                        read += size if whole else min(size, 65536)
                    except OSError as exc:
                        note['illisibles'].append(f"{f['name']} ({type(exc).__name__})")
                sizes[size] = [f for same in found.values() if len(same) > 1 for f in same]
                if size <= 65536:
                    break
            groups += [same for same in found.values() if len(same) > 1]
    except Halt as exc:
        note['limites'].append(f'Recherche de doublons incomplète : {exc}.')
    note['octets lus'] += read
    return [{'taille': g[0]['size'], 'noms': sorted(f['name'] for f in g), 'zones': sorted({f['area'] for f in g}),
             'suivis': sum(f['area'] == TRACKED for f in g)} for g in groups]


# ----------------------------------------------------------- references

def _texts(root, names, budget, note):
    found, total = {}, 0
    for name in names:
        leaf = PurePosixPath(name)
        if leaf.suffix.lower() not in TEXTS or SECRET.match(leaf.name):
            continue
        budget.check()
        try:
            path = Path(root) / name
            size = path.stat().st_size
            if size > TEXT_FILE or total + size > TEXT_TOTAL or is_link(path):
                note['non lus'].append(name)
                continue
            found[name] = path.read_text(encoding='utf-8', errors='replace')
            total += size
        except OSError as exc:
            note['illisibles'].append(f'{name} ({type(exc).__name__})')
    note['octets lus'] += total
    return found


def _is_test(name):
    return bool(re.search(r'(^|/)tests?/|(^|/)test_|[._]test\.|\.spec\.', name))


# Used through the names they declare, not through the name of the file: silence proves nothing there.
BY_SYMBOL = {'.kt', '.kts', '.java', '.scala', '.swift', '.go', '.cs', '.fs', '.vb'}


def unused(names, texts):
    """Tracked files nobody names, and code named only by its own tests. A suspicion, never a proof."""
    words, silent, tested = defaultdict(set), [], []
    for name, text in texts.items():
        for word in set(re.findall(r'[\w-]+(?:\.[\w-]+)*', text)):
            words[word].add(name)
            for part in word.split('.'):
                words[part].add(name)
    for name in names:
        path = PurePosixPath(name)
        # Started by hand, by its own tool, or by whoever opens it.
        if (path.suffix.lower() in BY_SYMBOL or ALONE.match(path.name) or any(p.startswith('.') for p in path.parts[:-1]) or path.suffix.lower() in ('.cmd', '.bat')
                or re.search(r'^if __name__ == ', texts.get(name, ''), re.M)):
            continue
        users = (words.get(path.name, set()) | words.get(path.stem, set())) - {name}
        if not users:
            silent.append(name)
        elif path.suffix.lower() in CODES and not _is_test(name):
            code = {u for u in users if PurePosixPath(u).suffix.lower() not in ('.md', '.rst', '.txt')}
            if code and all(_is_test(u) for u in code):
                tested.append(name)
    return silent, tested


# ------------------------------------------------------------ documents

_FENCE = re.compile(r'^(```|~~~).*?^\1', re.M | re.S)


def _anchors(text):
    found, seen = set(), defaultdict(int)
    for title in re.findall(r'^#{1,6} +(.+?)\s*#*$', _FENCE.sub('', text), re.M):
        plain = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', title).replace('`', '').replace('*', '')
        slug = re.sub(r'[^\w\- ]', '', plain.strip().lower()).replace(' ', '-')
        found.add(slug + (f'-{seen[slug]}' if seen[slug] else ''))
        seen[slug] += 1
    return found | set(re.findall(r'<a\s+(?:id|name)=["\']([^"\']+)', text))


def documents(root, names, texts):
    """(links that lead nowhere: proven, quoted project files that are gone: suspicion)."""
    root, broken, gone = Path(root).resolve(), [], []
    known, anchors = set(names), {}
    tails = {'/'.join(n.split('/')[i:]) for n in names for i in range(n.count('/') + 1)}
    tops = {n.split('/')[0] for n in names if '/' in n}
    for name, text in texts.items():
        if not name.lower().endswith('.md'):
            continue
        plain = re.sub(r'`[^`\n]*`', '', _FENCE.sub('', text))
        for link in re.findall(r'\]\(<?([^)>\s]+)>?(?:\s+"[^"]*")?\)', plain):
            if re.match(r'[a-z][a-z0-9+.-]+:|//', link, re.I):
                continue
            place, _, anchor = unquote(link).partition('#')
            target = (root / name).parent / place if place else root / name
            try:
                target = target.resolve()
                inside = target.is_relative_to(root)
                there = target.exists() if inside else None
            except (OSError, ValueError):
                inside = there = False
            if not inside:
                gone.append((name, link, 'mène hors du projet, non vérifié'))
            elif not there:
                broken.append((name, link, 'fichier absent'))
            elif anchor and target.suffix.lower() == '.md':
                key = target.relative_to(root).as_posix()
                if key in texts:
                    if key not in anchors:
                        anchors[key] = _anchors(texts[key])
                    if anchor.lower() not in anchors[key]:
                        broken.append((name, link, 'titre absent'))
        for quoted in sorted(set(re.findall(r'`([\w.\-/]+/[\w.\-]+\.\w{1,6})`', text))):
            if quoted.split('/')[0] in tops and quoted not in known and quoted not in tails and not (root / quoted).exists():
                gone.append((name, quoted, 'fichier cité, absent du projet'))
    return broken, gone


# ------------------------------------------------------------------ Git

def _run(root, budget, *args, size=False):
    """Output of a reading Git command (or only its length); None when Git refuses. Too long is not a refusal: Halt says it."""
    budget.check()
    end = min(budget.end, time.monotonic() + GIT_S)
    try:
        run = subprocess.Popen(['git', *prefix(root), '--no-optional-locks', *args], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, ValueError):
        return None
    got, total = [], [0]

    def drain():
        while block := run.stdout.read(1 << 16):
            total[0] += len(block)
            if not size:
                got.append(block)
    reader, late = threading.Thread(target=drain, daemon=True), False
    reader.start()
    while reader.is_alive():
        reader.join(.05)
        if time.monotonic() > end or budget.stop is not None and budget.stop.is_set():
            late = True
            run.kill()
            break
    reader.join(5)
    code = run.wait()
    run.stdout.close()
    budget.check()
    if late:
        raise Halt(f'« git {args[0]} » trop long')
    if code:
        return None
    return total[0] if size else b''.join(got).decode('utf-8', 'replace').strip()


def repository(root, files, deep, budget, note):
    """Local state only: nothing is fetched, repacked or refreshed."""
    ask = lambda *args: _run(root, budget, *args)
    counts = dict(line.split(': ', 1) for line in (ask('count-objects', '-v') or '').splitlines() if ': ' in line)
    status = ask('status', '--porcelain=v2', '--branch', '--untracked-files=all')
    facts = {'lisible': status is not None and ask('rev-parse', '--verify', 'HEAD') is not None,
             'objets isolés': int(counts.get('count', 0)), 'paquets': int(counts.get('packs', 0)),
             'corrompus': int(counts.get('garbage', 0))}
    lines = (status or '').splitlines()
    facts['modifiés'] = sum(l[:2] in ('1 ', '2 ') for l in lines)
    facts['en conflit'] = [l.split(' ', 10)[-1] for l in lines if l.startswith('u ')]
    facts['non suivis'] = sum(l.startswith('? ') for l in lines)
    track = next((re.findall(r'[-+](\d+)', l) for l in lines if l.startswith('# branch.ab')), None)
    facts['à envoyer'], facts['à récupérer'] = map(int, track) if track else (None, None)
    facts['mis de côté'] = len((ask('stash', 'list') or '').splitlines())
    trees = (ask('worktree', 'list', '--porcelain') or '').split('\n\n')
    facts['copies de travail'] = [t.splitlines()[0].removeprefix('worktree ') for t in trees[1:] if t.strip()]
    facts['copies disparues'] = [p for p in facts['copies de travail'] if not Path(p).exists()]
    if deep and facts['lisible']:
        for name, work in (('liens internes', lambda: ask('fsck', '--connectivity-only', '--no-dangling', '--no-progress') is not None),
                           ('regroupement', lambda: _repack(root, files, budget))):
            try:
                facts[name] = work()
            except Halt as exc:
                budget.check()
                if name == 'regroupement':
                    facts[name] = None      # the rest of the state stays known
                note['limites'].append(f'Git, {name} : {exc}.')
    return facts


def _repack(root, files, budget):
    """Exact size of the pack Git would write, produced in memory and thrown away. Unreachable objects are left out of the gain."""
    ask = lambda *args, **more: _run(root, budget, *args, **more)
    if ask('config', '--get-regexp', r'^(extensions\.partialclone|remote\..*\.promisor)$') or not (Path(root) / '.git').is_dir():
        return None     # objects live elsewhere: counting them could download them
    began = time.monotonic()
    stored = {f['name']: f for f in files if f['area'] == GIT and f['name'].startswith('.git/objects/')}
    if not stored or any(f['taken'] is None for f in stored.values()) or sum(f['size'] for f in stored.values()) > 500_000_000:
        return None
    listed = ask('rev-list', '--objects', '--no-object-names', '--all', '--reflog', '--indexed-objects')
    if listed is None:
        return None
    reached = set(listed.split())
    loose = {m[1] + m[2]: f for n, f in stored.items() if (m := re.fullmatch(r'\.git/objects/([0-9a-f]{2})/([0-9a-f]{38,62})', n))}
    kept = [f for oid, f in loose.items() if oid not in reached]
    packs = [f for n, f in stored.items() if n.startswith('.git/objects/pack/')]
    pack = ask('pack-objects', '--all', '--reflog', '--indexed-objects', '--stdout', '-q', '--threads=2', size=True)
    if pack is None:
        return None
    after = pack + 1100 + 32 * len(reached)             # and its index
    before = _taken([*packs, *(f for oid, f in loose.items() if oid in reached)])
    return {'avant': before, 'partagé': _sum([*stored.values()])['occupe'] - _taken([*stored.values()]), 'après': after, 'gain': max(0, before - after), 'espace temporaire': after,
            'objets sans usage laissés': len(kept), 'duree_s': round(time.monotonic() - began, 1)}


# ------------------------------------------------------ archive, compress

def compressible(root, files, budget, note):
    """Share left after lossless compression, from samples read across the files and compressed in memory."""
    files = [f for f in files if not SECRET.match(PurePosixPath(f['name']).name)]
    total, before, after = sum(f['size'] for f in files), 0, 0
    if not total:
        return 1.0
    step = total / SAMPLES
    marks, passed = [step * (i + .5) for i in range(SAMPLES)], 0
    for f in files:
        here = [m for m in marks if passed <= m < passed + f['size']]
        passed += f['size']
        for mark in here[:1] if f['size'] <= SAMPLE else here:
            budget.check()
            try:
                with open(Path(root) / f['name'], 'rb') as source:
                    source.seek(max(0, min(int(mark - (passed - f['size'])), f['size'] - SAMPLE)))
                    block = source.read(SAMPLE)
            except OSError as exc:
                note['illisibles'].append(f"{f['name']} ({type(exc).__name__})")
                continue
            before, after = before + len(block), after + min(len(block), len(zlib.compress(block, 6)))
    note['octets lus'] += before
    return round(after / before, 2) if before else 1.0


# ---------------------------------------------------------------- report

def _cited(name, texts):
    """Documents that name this file, or the version it carries."""
    leaf = PurePosixPath(name).name
    version = re.search(r'\d+\.\d+\.\d+(?:[a-z]+\d+)?', leaf)
    # An ordinary word is not a name: a folder called « Installed » is cited by its path.
    said = re.escape(leaf) if re.search(r'[.\d]', leaf) else re.escape(name).replace('/', r'[\\/]+')
    pattern = rf'(?<![\w-]){said}(?![\w-])' + (r'|(?<![\w.])' + re.escape(version[0]) + r'(?![\w])' if version else '')
    return [n for n, text in texts.items() if re.search(pattern, text)]


def _under(files, name):
    return [f for f in files if f['name'] == name or f['name'].startswith(name + '/')]


def _candidates(root, files, tracked, texts, deep, budget, note, requests):
    """Elements judged by cleanup.py, then detailed one level down where a large folder mixes different things."""
    if tracked is None:
        found, taken = [], set()
        for f in files:
            parts = PurePosixPath(f['name']).parts
            top = next(('/'.join(parts[:i + 1]) for i, p in enumerate(parts) if p.lower() in KNOWN), None)
            if top and top not in taken:
                taken.add(top)
                facts = _aside(lambda: measure(Path(root) / top, budget.end), budget)
                category, use, risk = classify(root, top, facts)
                found.append({'kind': 'fichier', 'name': top, 'category': category, 'use': use, 'risk': risk, 'mtime': facts and facts['mtime']})
    else:
        found = _aside(lambda: scan(root, requests=requests, seconds=min(budget.left(), 45.0)), budget)
        note['trop gros'] = [i['name'] for i in found if i['kind'] == 'fichier' and i['size'] is None]
    rows, covered = [], []
    for item in found:
        if item['kind'] != 'fichier' or any(item['name'].startswith(c + '/') for c in covered):
            continue
        # What was already judged on its own, one level down, is not counted again with its folder.
        inside = [f for f in _under(files, item['name']) if not any(f['name'] == c or f['name'].startswith(c + '/') for c in covered)]
        parts = [(item, inside)]
        if item['category'] == CHECK and len({PurePosixPath(f['name']).relative_to(item['name']).parts[:1] for f in inside}) > 1:
            groups = defaultdict(list)
            for f in inside:
                groups[item['name'] + '/' + PurePosixPath(f['name']).relative_to(item['name']).parts[0]].append(f)
            parts = [({**item, 'name': n}, g) for n, g in groups.items()]
        elif item['category'] == PROTECTED and _opened(Path(root) / item['name']):
            groups = defaultdict(list)      # which part is large, and why the whole is kept
            for f in inside:
                groups[item['name'] + '/' + PurePosixPath(f['name']).relative_to(item['name']).parts[0]].append(f)
            parts = [({**item, 'name': n}, g) for n, g in groups.items() if sum(f['size'] for f in g) >= WORTHWHILE]
            large = {f['name'] for _, g in parts for f in g}
            parts.append((item, [f for f in inside if f['name'] not in large]))
        covered.append(item['name'])
        for part, group in parts:
            row = {'nom': part['name'], 'avis': part['category'], 'usage': part['use'], 'risque': part['risk'], 'fichiers': len(group),
                   'taille': sum(f['size'] for f in group), 'gain': _taken(group), 'cité par': [], 'confiance': PROVEN, '_fichiers': group}
            if part['category'] == PROTECTED:
                doubt = [f['name'] for f in group if SECRET.match(PurePosixPath(f['name']).name)]
                if doubt:
                    row['écarté à cause de'] = doubt[:5]
            workshop = next((WORKSHOPS[PurePosixPath(f['name']).name] for f in group if PurePosixPath(f['name']).name in WORKSHOPS), None)
            if part['category'] == PROTECTED and workshop:
                row['usage'] += '. ' + workshop
            elif part['category'] == CHECK:
                row['cité par'] = _cited(part['name'], texts)[:5]
                if workshop:
                    row.update(avis=REBUILD, usage=workshop, risque='Faible', confiance=ESTIMATED)
                elif row['cité par']:
                    row.update(usage='Nommé, ou sa version, dans les documents du projet : sans doute à garder', confiance=SUSPECTED)
                else:
                    row['confiance'] = SUSPECTED
                if deep and not workshop and row['taille'] >= WORTHWHILE:
                    row['reste après compression'] = compressible(root, group, budget, note)
            rows.append(row)
    return sorted(rows, key=lambda r: -r['gain']), [i for i in found if i['kind'] == 'branche']


def _aside(work, budget):
    """Result of a reading that knows nothing of a stop: when stopped, it is left to end alone, at most 45 s, its result unused."""
    box = {}

    def run():
        try:
            box['done'] = work()
        except Exception as exc:  # given back as it is
            box['error'] = exc
    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    while thread.is_alive():
        thread.join(.05)
        budget.check()
    if 'error' in box:
        raise box['error']
    return box['done']


def _passing(name):
    """What changes by itself while working: caches, and Git's own files, whose useful part is in ``signature``."""
    parts = name.lower().split('/')
    return any(p == '.git' or p in KNOWN for p in parts) or parts[-1].endswith(('.pyc', '.pyo'))


def _fingerprint(files):
    lines = sorted(f"{f['name']}\0{f['size']}\0{f['mtime']}" for f in files if not _passing(f['name']))
    return hashlib.sha256('\n'.join(lines).encode('utf-8', 'surrogatepass')).hexdigest()[:16]


def signature(root):
    """Mark read in a few milliseconds: versions, branches and the first level of the folder. None when it cannot be read."""
    root = Path(root)
    dot = root / '.git'
    try:
        # Not the index: Git rewrites it on a mere reading.
        watched = [*(dot / n for n in ('HEAD', 'logs/HEAD', 'packed-refs', 'MERGE_HEAD', 'config')), *sorted((dot / 'refs').rglob('*'))] if dot.is_dir() else []
        marks = [(p.relative_to(dot).as_posix(), p.stat().st_mtime_ns) for p in watched if p.is_file()]
        marks += sorted((e.name, e.is_dir() or e.stat(follow_symlinks=False).st_mtime_ns) for e in os.scandir(root) if not _passing(e.name))
    except OSError:
        return None
    return hashlib.sha256(repr(marks).encode('utf-8', 'surrogatepass')).hexdigest()[:16]


def stale(report, root, now=None, *, whole=False, stop=None):
    """Why this report no longer describes the project, or ''.

    By default a few milliseconds, blind to a change deep in the folders. ``whole`` lists every name, size and date again,
    without opening a file: to be asked for off the screen, at most every ten minutes. Nothing watches the disk."""
    if signature(root) != report['signature']:
        return 'le projet a changé depuis'
    days = ((now or time.time()) - report['le']) / 86400
    if days > STALE_DAYS:
        return f'analyse vieille de {days:.0f} jours'
    if whole:
        note = {'limites': [], 'illisibles': [], 'liens': []}
        files = survey(root, set(), Budget(QUICK_S, stop), note, False, _passing)
        if note['limites'] or report['empreinte'] is None:
            return 'changements impossibles à vérifier'
        if _fingerprint(files) != report['empreinte']:
            return 'des fichiers ont changé depuis'
    return ''


def _finding(subject, state, text, proof=(), sure=PROVEN, action='', missing=()):
    """``missing``: checks of this subject that were not done. With any of them, nothing is called fine."""
    missing = [m for m in missing if m]
    if missing:
        state = PARTIAL if state == FINE else state
        text += f". Non vérifié : {', '.join(missing)}"
    return {'non vérifié': missing, 'sujet': subject, 'etat': state, 'texte': text, 'preuves': list(proof)[:20], 'confiance': sure, 'action': action}


def report(root, *, deep=True, seconds=None, stop=None, requests=lambda root: None):
    """Everything measured here, JSON-ready. ``requests`` may ask GitHub which branches are in use; by default nothing does."""
    from method import plural
    from workspace import size_text

    root, began, cpu = Path(root).resolve(), time.monotonic(), time.process_time()
    if not root.is_dir():
        raise ValueError(f'Dossier introuvable : {root}')
    budget = Budget(seconds or (DEEP_S if deep else QUICK_S), stop)
    note = {'limites': [], 'illisibles': [], 'non lus': [], 'secrets': 0, 'liens': [], 'octets lus': 0, 'trop gros': []}
    mark, tracked = signature(root), None
    try:
        listed = _run(root, budget, 'ls-files', '-z')
        versioned = listed is not None and _run(root, budget, 'rev-parse', '--verify', 'HEAD') is not None
    except Halt as exc:
        note['limites'].append(f'Git : {exc}.')
        listed, versioned = None, False
    lost = (root / '.git').exists() and not versioned and (listed is None or bool(listed))
    if versioned:
        tracked = set(filter(None, listed.split('\0')))
    own = (root / '.git').exists()
    files = survey(root, tracked, budget, note, deep)
    whole = not note['limites']
    if lost:        # what is tracked cannot be told from what is not
        note['limites'].append('Fichiers suivis par Git impossibles à distinguer des autres.')
    names = sorted(tracked if tracked is not None else (f['name'] for f in files if f['area'] == TRACKED))
    names = [n for n in names if (root / n).is_file()]
    out = {'version': 1, 'projet': str(root), 'le': time.time(), 'signature': mark, 'empreinte': _fingerprint(files) if whole else None, 'profond': deep, 'git': own,
           'zones': {a: _sum([f for f in files if f['area'] == a]) for a in AREAS}, 'total': _sum(files),
           'gros fichiers': [{k: f[k] for k in ('name', 'size', 'area')} for f in sorted(files, key=lambda f: -f['size'])[:10]],
           'éléments': [], 'branches': [], 'doublons': [], 'dépôt': None, 'documents': None, 'obsolètes': None}
    texts, done = {}, set()

    def step(name, work):
        try:
            budget.check()
            before = len(note['limites'])
            work()
            if len(note['limites']) == before:       # what was cut short is not done
                done.add(name)
        except Halt as exc:
            note['limites'].append(f'{name} : {exc}.')
        except (OSError, ValueError, RuntimeError) as exc:
            note['limites'].append(f'{name} : lecture impossible ({exc}).')

    def read():
        texts.update(_texts(root, names if deep else [n for n in names if n.lower().endswith(('.md', '.rst', '.txt'))], budget, note))

    def judge():
        if lost:
            raise ValueError('suivi de Git illisible')
        out['éléments'], out['branches'] = _candidates(root, files, tracked, texts, deep, budget, note, requests)

    def papers():
        broken, gone = documents(root, names, texts)
        out['documents'] = {'nombre': sum(n.lower().endswith(('.md', '.rst')) for n in names), 'liens cassés': broken, 'à vérifier': gone}

    def idle():
        if lost:
            raise ValueError('suivi de Git illisible')
        silent, tested = unused(names, texts)
        out['obsolètes'] = {'jamais nommés': silent, 'nommés par leurs seuls tests': tested,
                            'non jugés': sum(PurePosixPath(n).suffix.lower() in BY_SYMBOL for n in names)}

    def same():
        out['doublons'] = twins(root, files, budget, note)

    def history():
        out['dépôt'] = repository(root, files, deep, budget, note)
    step('Textes', read)
    step('Documentation', papers)
    if own:         # quick to read: before what may use up the time
        step('Git', history)
    step('Éléments locaux', judge)
    if deep:
        step('Usages', idle)
        step('Doublons', same)
    out['gains'] = _gains(out, files, done)
    for e in out['éléments']:
        del e['_fichiers']
    out['espace libre'] = shutil.disk_usage(root).free
    out['constats'] = _findings(out, note, done, own, versioned, tracked, plural, size_text)
    if signature(root) != mark:
        note['limites'].append('Le projet a changé pendant l’analyse : à relancer.')
    out['limites'] = {'messages': note['limites'], 'illisibles': note['illisibles'][:50], 'textes trop gros': note['non lus'][:50],
                      'fichiers sensibles non ouverts': note['secrets'], 'liens non suivis': note['liens'][:50]}
    out['complet'] = deep and not (note['limites'] or note['illisibles'] or note['non lus'] or note['trop gros'])
    out['coût'] = {'duree_s': round(time.monotonic() - began, 2), 'processeur_s': round(time.process_time() - cpu, 2), 'octets lus': note['octets lus']}
    return out


def _gains(out, files, done):
    """Each file counts once: first cleanup, then duplicates, then compression. Nothing here is a promise."""
    sure = [e for e in out['éléments'] if e['avis'] == REBUILD]
    maybe = [e for e in out['éléments'] if e['avis'] == CHECK]
    gone = {f['name'] for e in out['éléments'] for f in e['_fichiers']}
    by_name, copies, inside = {f['name']: f for f in files}, 0, 0
    loose = {f['name'] for e in maybe if not e['cité par'] for f in e['_fichiers']}
    for group in out['doublons']:
        free = [n for n in group['noms'] if n not in gone and by_name[n]['area'] in (BUILD, SAVED, OTHER)]
        spare = free if len(free) < len(group['noms']) else free[1:]
        copies += _taken([by_name[n] for n in spare])
        held = [n for n in group['noms'] if n in loose]
        inside += _taken([by_name[n] for n in (held if len(held) < len(group['noms']) else held[1:])])
    pack = (out['dépôt'] or {}).get('regroupement') or {}
    unnamed = [e for e in maybe if not e['cité par']]
    # Together, not one by one: two names of a content may be in two of these elements.
    freed = lambda rows: _taken([f for e in rows for f in e['_fichiers']])
    found = {'nettoyage sans risque': freed(sure),
            'protégés par prudence, mais recréables': freed([e for e in out['éléments'] if e['avis'] == PROTECTED and 'recréé' in e['usage']]),
            'à confirmer, usage inconnu': freed(unnamed),
            'dont copies vérifiées': inside,        # already in the line above, but better proven
            'nommés dans les documents, à garder': freed([e for e in maybe if e['cité par']]),
            'doublons locaux en plus': copies,
            'compression sur ce disque': sum(int(e['taille'] * (1 - e['reste après compression'])) for e in unnamed
                                              if e.get('reste après compression', 1) <= .8),
            'entretien Git': pack.get('gain')}
    # What was not measured stays unknown: a zero would read as « nothing to gain ».
    unknown = {k for k in found if 'Éléments locaux' not in done and k != 'entretien Git'}
    unknown |= {'doublons locaux en plus', 'dont copies vérifiées'} if 'Doublons' not in done else set()
    unknown |= {'compression sur ce disque'} if not out['profond'] else set()
    return {k: None if k in unknown else v for k, v in found.items()}


def _findings(out, note, done, own, versioned, tracked, plural, size_text):
    rows, gains = [], out['gains']
    count = len(note['illisibles'])
    unread = f"{plural(count, 'élément')} illisible{'s' if count > 1 else ''}" if count else ''
    cut = 'inventaire incomplet' if any(m.startswith('Inventaire') for m in note['limites']) else ''
    is_paper = lambda name: name.split(' (')[0].lower().endswith(('.md', '.rst'))
    # Storage
    free, sure = out['espace libre'], gains['nettoyage sans risque']
    total = out['total']['occupe'] if out['total']['occupe'] is not None else out['total']['taille']
    heavy = (sure or 0) >= max(WORTHWHILE, total * .02)
    text = f"{'' if out['profond'] else 'Environ '}{size_text(total)} sur le disque" + (', éléments locaux non examinés' if sure is None else f", dont {size_text(sure)} à nettoyer sans risque" if heavy else ', rien d’utile à nettoyer sans risque')
    if (gains['à confirmer, usage inconnu'] or 0) >= WORTHWHILE:
        text += f" ; {size_text(gains['à confirmer, usage inconnu'])} d’usage inconnu, à voir"
        if gains['dont copies vérifiées']:
            text += f", dont {size_text(gains['dont copies vérifiées'])} de copies identiques"
    large = (gains['à confirmer, usage inconnu'] or 0) >= max(100_000_000, total * .1)
    state = CRITICAL if free < LOW_DISK else ADVICE if heavy or large else FINE
    if 'Éléments locaux' not in done:
        state = CRITICAL if state == CRITICAL else UNKNOWN
    rows.append(_finding('Stockage', state, (f'Il ne reste que {size_text(free)} sur ce disque. ' if free < LOW_DISK else '') + text,
                         [f"{e['nom']} : {size_text(e['gain'])}, {e['usage']}" for e in out['éléments'] if e['avis'] != PROTECTED]
                         + [' = '.join(g['noms'][:4]) + f" : {size_text(g['taille'])} chacun" for g in out['doublons'] if not g['suivis'] and g['taille'] >= WORTHWHILE],
                         ESTIMATED, 'nettoyage local' if own or versioned else '',
                         [cut, unread, f"{plural(len(note['trop gros']), 'dossier')} trop volumineux" if note['trop gros'] else '',
                          '' if 'Doublons' in done else 'doublons', '' if out['profond'] else 'place exacte']))
    # Documentation
    papers = out['documents']
    if papers is None:
        rows.append(_finding('Documentation', UNKNOWN, 'Non lue dans le temps prévu'))
    elif not papers['nombre']:
        rows.append(_finding('Documentation', NONE, 'Aucun document texte à contrôler'))
    else:
        bad = papers['liens cassés']
        rows.append(_finding('Documentation', ADVICE if bad else FINE,
                             f"{plural(papers['nombre'], 'document')}, " + (f"{plural(len(bad), 'lien')} cassé{'s' if len(bad) > 1 else ''}" if bad else 'aucun lien cassé')
                             + (f" ; {plural(len(papers['à vérifier']), 'mention')} à vérifier" if papers['à vérifier'] else ''),
                             [f'{n} → {l} : {why}' for n, l, why in [*bad, *papers['à vérifier']]], PROVEN, 'documentation',
                             [f"{plural(len(lost), 'document')} non lu{'s' if len(lost) > 1 else ''}" if (lost := [n for n in [*note['non lus'], *note['illisibles']] if is_paper(n)]) else '', cut]))
    # Files
    if not out['profond']:
        rows.append(_finding('Fichiers', UNKNOWN, 'Doublons et fichiers sans usage : seulement dans l’analyse complète'))
    else:
        idle, same = out['obsolètes'], out['doublons']
        if idle is None:
            rows.append(_finding('Fichiers', UNKNOWN, 'Usages et doublons non vérifiés'))
        else:
            mine = [g for g in same if g['suivis'] > 1]
            count = len(idle['jamais nommés']) + len(idle['nommés par leurs seuls tests'])
            text = ' ; '.join(filter(None, (f"{plural(count, 'fichier')} dont l’usage n’est pas démontré" if count else '',
                                            f"{plural(len(mine), 'groupe')} de fichiers identiques dans le projet" if mine else '')))
            rows.append(_finding('Fichiers', ADVICE if text else FINE, text or 'Ni doublon ni fichier sans usage repéré',
                                 [*(f'{n} : jamais nommé ailleurs' for n in idle['jamais nommés']),
                                  *(f'{n} : nommé seulement par ses tests' for n in idle['nommés par leurs seuls tests']),
                                  *(' = '.join(g['noms'][:4]) for g in mine)], SUSPECTED if count else PROVEN, 'nettoyage' if tracked is not None else '',
                                 ['' if 'Doublons' in done else 'doublons', f"usage de {plural(idle['non jugés'], 'fichier')} dont le langage ne passe pas par le nom" if idle['non jugés'] else '', cut, unread, f"{plural(len(note['non lus']), 'texte')} trop gros" if note['non lus'] else '']))
    # Git: its absence is never a fault
    facts = out['dépôt']
    if not own:
        rows.append(_finding('Git', NONE, 'Projet sans Git : rien à lui reprocher'))
    elif facts is None:
        rows.append(_finding('Git', UNKNOWN, 'Non lu dans le temps prévu'))
    elif not facts['lisible']:
        rows.append(_finding('Git', CRITICAL if versioned else UNKNOWN, 'Dépôt illisible ou sans version enregistrée', action='depot'))
    else:
        hidden = sorted(n for n in tracked or () if SECRET.match(PurePosixPath(n).name) and not EXAMPLE.search(n))
        worst = [*(f'{n} : en conflit' for n in facts['en conflit']), *(['Historique incomplet ou abîmé'] if facts.get('liens internes') is False else [])]
        care = [*(f'{n} : nom de fichier secret, suivi par Git' for n in hidden), *(f'{p} : copie de travail disparue' for p in facts['copies disparues'])]
        pack = facts.get('regroupement') or {}
        if facts['objets isolés'] > LOOSE or pack.get('gain', 0) >= WORTHWHILE:
            care.append(f"Historique à regrouper : {plural(facts['objets isolés'], 'objet')} isolés"
                        + (f", {size_text(pack['gain'])} à gagner" if pack else ''))
        said = [f"{plural(facts['modifiés'], 'fichier modifié')} non enregistré{'s' if facts['modifiés'] > 1 else ''}" if facts['modifiés'] else '',
                f"{plural(facts['à envoyer'], 'version')} à envoyer" if facts['à envoyer'] else '',
                f"{facts['mis de côté']} mise(s) de côté" if facts['mis de côté'] else '',
                f"{plural(len(facts['copies de travail']), 'copie')} de travail ailleurs" if facts['copies de travail'] else '']
        merged = [b for b in out['branches'] if b['category'] == REBUILD]
        said.append(f"{plural(len(merged), 'branche')} déjà intégrée{'s' if len(merged) > 1 else ''}" if merged else '')
        rows.append(_finding('Git', CRITICAL if worst else ADVICE if care else FINE,
                             ' ; '.join([*worst[:2], *care[:2], *filter(None, said)]) or 'Rien à signaler', [*worst, *care, *(f"branche {b['name']}" for b in merged)],
                             PROVEN, 'depot', ['' if 'liens internes' in facts else 'intégrité de l’historique', 'liste des fichiers suivis' if tracked is None else '',
                              'gain d’un regroupement' if out['profond'] and not pack else '']))
    return rows


def measurement_scope_complete(measure):
    """The recorded argv must cover exactly the new measurement request.

    Legacy measurements have no explicit request; their own argv are used
    to compare with the current configuration by CoordinationService.
    """
    if not isinstance(measure, dict):
        return False
    rows = measure.get("results")
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        return False
    requested = measure.get("requested_commands")
    return requested is None or (isinstance(requested, list) and bool(requested)
                                and [r.get("argv") for r in rows] == requested)


def check_finding(checks):
    """Dernière mesure enregistrée : la même preuve pour Projet et Santé, jamais un taux de conformité."""
    from orchestrator import verification_finished

    checks = checks or {}
    measure = checks.get("measure")
    if not isinstance(measure, dict) or not measure:
        return _finding("Qualité", UNKNOWN, "Aucune mesure de tests enregistrée")
    revision = measure.get("commit")
    current = bool(isinstance(revision, str) and revision and checks.get("current") is True
                   and checks.get("commit") == revision)
    if not current:
        return _finding("Qualité", STALE, "Dernière mesure sur " + (
            f"la révision {revision[:12]}, différente ou non confirmée" if isinstance(revision, str) and revision
            else "une révision non établie"), action="tests")
    if "scope_match" in checks and checks["scope_match"] is not True:
        different = checks["scope_match"] is False
        return _finding("Qualité", STALE if different else PARTIAL,
                        ("Dernière mesure sur un autre dossier du projet" if different else
                         "Dossier de la mesure non établi") + f" · révision {revision[:12]}", action="tests")
    # Revision identity alone does not establish that the currently
    # configured test commands were measured. Older records with no exact
    # argv are kept as history but cannot make the active proof green.
    if "commands_match" in checks and checks["commands_match"] is not True:
        different = checks["commands_match"] is False
        return _finding("Qualité", STALE if different else PARTIAL,
                        ("Dernière mesure avec un autre jeu de commandes" if different else
                         "Périmètre des commandes mesurées non établi") + f" · révision {revision[:12]}",
                        action="tests")
    entries = measure.get("results")
    if not isinstance(entries, list) or not entries:
        return _finding("Qualité", PARTIAL, f"Résultat non établi · révision {revision[:12]}", action="tests")
    if not measurement_scope_complete(measure):
        return _finding("Qualité", PARTIAL, f"Résultats des commandes demandées incomplets ou non concordants · révision {revision[:12]}", action="tests")
    established = [r for r in entries if isinstance(r, dict) and verification_finished(r)]
    passed = sum(r["status"] == "passed" for r in established)
    failed = [r.get("command", "Commande non renseignée") for r in established if r["status"] == "failed"]
    unknown = len(entries) - len(established)
    said = f"{passed}/{len(entries)} commandes réussies · révision {revision[:12]}"
    if failed:
        said += f" · {len(failed)} en échec"
    if unknown:
        said += f" · {unknown} résultat{'s' if unknown > 1 else ''} non établi{'s' if unknown > 1 else ''}"
    return _finding("Qualité", CRITICAL if failed else PARTIAL if unknown else FINE, said, failed,
                    action="tests" if failed or unknown else "")


def carried(known, found):
    """Structure and quality, taken from what the application already established; nothing is measured twice.

    ``known``: {'structure': CoordinationService.structure(), 'checks': CoordinationService.checks(), 'suivi': documents recorded at the last study}."""
    from method import plural

    tree, checks = (known or {}).get('structure'), (known or {}).get('checks')
    if not tree or tree['empty']:
        rows = [_finding('Structure', UNKNOWN, 'Référentiel pas encore établi')]
    else:
        gaps = [g['detail'] for g in tree['incoherences']]
        gone = {quoted for _, quoted, _ in (found['documents'] or {}).get('à vérifier', ())}
        twice = sum(any(q in g for q in gone) for g in gaps)
        text = (f"{plural(len(gaps), 'écart')} entre référentiel et projet" + (f", dont {twice} aussi dans Documentation" if twice else '')) if gaps else 'Aucun écart relevé'
        if tree['changes']:
            text += f" ; {plural(tree['changes'], 'document')} changé{'s' if tree['changes'] > 1 else ''} depuis la dernière reprise"
        rows = [_finding('Structure', ADVICE if gaps else STALE if tree['changes'] else FINE, text, gaps, action='structure' if gaps or tree['changes'] else '',
                         missing=[] if known.get('suivi') else ['changement des documents'])]
    rows.append(check_finding(checks))
    return rows


def summary(found, root=None, known=None, old=None):
    """(short note, tone, rows) for a folded line of the Project page; rows have the shape of workspace.foundations.

    ``old``: what ``stale(..., whole=True)`` answered off the screen; otherwise only the immediate check is made."""
    from datetime import datetime

    old = old or (stale(found, root) if root else '')
    ours = [{**r, 'texte': f"État relevé : {r['etat']}. {r['texte']}", 'etat': STALE, 'avant': r['etat']} if old and r['etat'] not in (NONE, UNKNOWN) else r
            for r in found['constats']]
    shared = [*carried(known, found), *ours]
    states = [r.get('avant', r['etat']) for r in shared]
    count = {s: states.count(s) for s in (CRITICAL, ADVICE, PARTIAL, UNKNOWN)}
    said = [f"{count[CRITICAL]} anomalie{'s' if count[CRITICAL] > 1 else ''} critique{'s' if count[CRITICAL] > 1 else ''}" if count[CRITICAL] else '',
            f"{count[ADVICE]} point{'s' if count[ADVICE] > 1 else ''} à entretenir" if count[ADVICE] else '',
            'périmée' if old else 'en partie périmée' if STALE in states else '',
            'en partie non vérifiée' if count[PARTIAL] or count[UNKNOWN] else '']
    tone = 'ecart' if count[CRITICAL] else 'manque' if count[ADVICE] or old or STALE in states else 'info' if any(said) else 'ok'
    shown = {FINE: 'ok', CRITICAL: 'ecart', ADVICE: 'manque'}
    rows = [(r['sujet'], shown.get(r['etat'], 'info'), f"{r['etat'].capitalize()}. {r['texte']}" + (' (à confirmer)' if r['confiance'] == SUSPECTED else ''))
            for r in shared]
    when = datetime.fromtimestamp(found['le']).strftime('%d/%m/%Y à %H:%M')
    limits = found['limites']
    held = len(limits['illisibles']) + len(limits['messages'])
    rows.append(('Analyse', 'info', f"{'Complète' if found['profond'] else 'Rapide'}, le {when}" + (f' : {old}' if old else '')
                 + (f". {held} lecture{'s' if held > 1 else ''} impossible{'s' if held > 1 else ''} ou écourtée{'s' if held > 1 else ''}" if held else '')))
    return ', '.join(filter(None, said)) or 'conforme sur les contrôles effectués', tone, rows


def project_cursors(found=None, tree=None, base=None, tools_err=""):
    from workspace import size_text
    c = {k: {"state": "neutral", "detail": d, "direct_cleanup": False, "context": ""} for k, d in (
        ("code", "Qualité et sécurité"), ("tests", "Couverture et fiabilité"), ("depot", "Branches et intégration"),
        ("documentation", "Conformité et actualité"), ("nettoyage", "Doublons et résidus"),
        ("audit", "Architecture et cohérence"), ("optimiser", "Performances et structure"), ("outils", "Solutions pertinentes"))}
    if tools_err:
        c["outils"] = {"state": "warning", "detail": "Configuration à vérifier", "direct_cleanup": False,
                       "context": f"\nConstat relevé : {tools_err}."}
    if tree:
        av = tree.get("avancement") or {}
        u = int(av.get("sections_non_citees") or 0)
        if tree.get("empty"):
            c["documentation"] = {"state": "warning", "detail": "Fondations à établir", "direct_cleanup": False,
                                  "context": "\nConstat relevé : aucune fondation n'est encore enregistrée dans Structure."}
        elif u > 0:
            c["documentation"] = {"state": "warning",
                                  "detail": f"{u} section{'s' if u > 1 else ''} non reliée{'s' if u > 1 else ''}",
                                  "direct_cleanup": False,
                                  "context": f"\nConstat relevé : {u} section{'s' if u > 1 else ''} des documents fondateurs ne sont reliées à aucun élément de Structure."}
        elif tree.get("a_classer") or tree.get("changes") or tree.get("incoherences") or tree.get("couverture") == "incomplete":
            c["documentation"] = {"state": "warning", "detail": "Référentiel à rapprocher des documents",
                                  "direct_cleanup": False, "context": ""}
        elif tree.get("couverture") == "complete":
            c["documentation"] = {"state": "ok", "detail": "Couverture documentaire établie",
                                  "direct_cleanup": False, "context": ""}
        else:
            c["documentation"] = {"state": "warning", "detail": "Couverture documentaire non mesurée",
                                  "direct_cleanup": False, "context": ""}
        # Des étapes du projet prouvées ne sont ni un audit de tout le code, ni une suite de tests exhaustive.
    if base:
        rows = base.get("rows") or []
        ecarts = [name for name, st, _ in rows if st == "ecart"]
        manques = [name for name, st, _ in rows if st == "manque"]
        if ecarts:
            c["audit"] = {"state": "alert", "detail": f"{len(ecarts)} rubrique{'s' if len(ecarts) > 1 else ''} à consolider",
                          "direct_cleanup": False,
                          "context": f"\nConstat relevé : rubriques à consolider ({', '.join(ecarts)})."}
        elif manques:
            c["audit"] = {"state": "warning", "detail": f"{len(manques)} manque{'s' if len(manques) > 1 else ''} dans les fondations",
                          "direct_cleanup": False,
                          "context": f"\nConstat relevé : éléments manquants dans les fondations ({', '.join(manques)})."}
    if found:
        by = {r["sujet"]: r for r in (found.get("constats") or [])}
        gn = found.get("gains") or {}
        sg = int(gn.get("caches", 0)) + int(gn.get("build", 0)) + int(gn.get("doublons", 0))
        st_row = by.get("Stockage") or {}
        st_state = st_row.get("etat")
        st_warn = sg >= 20 * 1024 * 1024 or st_state in ("conseil", "a_voir", "critique", ADVICE, STALE, CRITICAL)
        if st_warn:
            c["nettoyage"] = {"state": "warning", "detail": st_row.get("texte") or f"{size_text(sg)} à examiner",
                              "direct_cleanup": True, "context": ""}
        elif st_state in (FINE, "ok") and not st_row.get("non vérifié"):
            c["nettoyage"] = {"state": "ok", "detail": "Aucun résidu lourd relevé",
                              "direct_cleanup": True, "context": ""}
        else:
            c["nettoyage"] = {"state": "neutral", "detail": "Inventaire non complet" if st_row else "Doublons et résidus",
                              "direct_cleanup": False, "context": ""}
        if (gr := by.get("Git")):
            st = gr.get("etat")
            if st in ("critique", CRITICAL):
                c["depot"] = {"state": "alert", "detail": "Conflit ou dépôt à réparer", "direct_cleanup": False,
                              "context": f"\nConstat Git : {gr.get('texte', '')}"}
            elif st in ("conseil", "a_voir", ADVICE, STALE):
                c["depot"] = {"state": "warning", "detail": "Branches ou fichiers à consolider", "direct_cleanup": False,
                              "context": f"\nConstat Git : {gr.get('texte', '')}"}
            elif st in (FINE, "ok") and not gr.get("non vérifié"):
                c["depot"] = {"state": "ok", "detail": gr.get("texte") or "Aucun écart relevé",
                              "direct_cleanup": False, "context": ""}
        if (dr := by.get("Documentation")):
            st = dr.get("etat")
            if st in ("critique", CRITICAL):
                c["documentation"] = {"state": "alert", "detail": "Liens cassés ou écarts critiques", "direct_cleanup": False,
                                      "context": f"\nConstat Documentation : {dr.get('texte', '')}"}
            elif st in ("conseil", "a_voir", ADVICE, STALE):
                c["documentation"] = {"state": "warning", "detail": dr.get("texte", "Écarts ou liens à vérifier"),
                                      "direct_cleanup": False,
                                      "context": f"\nConstat Documentation : {dr.get('texte', '')}"}
            elif st in (FINE, "ok") and not dr.get("non vérifié") and c["documentation"]["state"] == "neutral":
                c["documentation"] = {"state": "ok", "detail": dr.get("texte") or "Liens contrôlés",
                                      "direct_cleanup": False, "context": ""}
        if (qr := by.get("Qualité")):
            st = qr.get("etat")
            if st in ("critique", CRITICAL):
                c["tests"] = {"state": "alert", "detail": "Tests ou contrôles en échec", "direct_cleanup": False,
                              "context": f"\nConstat Qualité : {qr.get('texte', '')}"}
            elif st in (FINE, "ok") and not qr.get("non vérifié"):
                c["tests"] = {"state": "ok", "detail": "Contrôles connus réussis", "direct_cleanup": False, "context": ""}
    # Une mesure est attachée à la révision testée, pas à l'avancement des chantiers.
    quality = (base or {}).get("qualite")
    if isinstance(quality, dict):
        state = quality.get("etat")
        c["tests"] = {
            "state": "ok" if state == FINE else "alert" if state == CRITICAL else
                     "warning" if state in (STALE, PARTIAL) else "neutral",
            "detail": ("Derniers contrôles réussis" if state == FINE else "Contrôles en échec" if state == CRITICAL else
                       "Mesure à actualiser" if state == STALE else "Preuve incomplète" if state == PARTIAL else "Couverture et fiabilité"),
            "direct_cleanup": False,
            "context": f"\nVérifications : {quality.get('texte', '')}" if state in (CRITICAL, STALE, PARTIAL) else "",
        }
    return c

def main(argv):
    import argparse

    from workspace import size_text

    parser = argparse.ArgumentParser(description='Diagnostic en lecture seule d’un projet')
    parser.add_argument('dossier')
    parser.add_argument('--quick', action='store_true', help='sans doublons, usages ni mesures de compression')
    parser.add_argument('--github', action='store_true', help='demande à GitHub les branches encore utilisées (lecture)')
    parser.add_argument('--json', help='où écrire le rapport, hors du projet')
    chosen = parser.parse_args(argv)
    if chosen.json and Path(chosen.json).resolve().is_relative_to(Path(chosen.dossier).resolve()):
        parser.error('le rapport s’écrit hors du projet étudié')
    from cleanup import open_requests

    found = report(chosen.dossier, deep=not chosen.quick, **({'requests': open_requests} if chosen.github else {}))
    for area, size in found['zones'].items():
        if size['fichiers']:
            print(f"{area:28} {size['fichiers']:7} fichiers  {size_text(size['taille']):>9}  occupé {size_text(size['occupe'])}")
    for row in found['constats']:
        print(f"\n{row['sujet']} : {row['etat']} ({row['confiance']})\n  {row['texte']}")
        for proof in row['preuves']:
            print('   -', proof)
    print('\nGains :', {k: size_text(v) for k, v in found['gains'].items()})
    print('Coût :', found['coût'], '| complet :', found['complet'], *found['limites']['messages'])
    if chosen.json:
        Path(chosen.json).write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
