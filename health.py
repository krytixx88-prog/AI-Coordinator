"""Read-only health report of a project: storage, duplicates, cleanup, archiving, documents, Git.

Nothing here writes, moves, compresses or deletes, and no AI takes part. What may be cleaned is
judged by cleanup.py, which also keeps the only quarantine; tracked files come from project_audit.py.
This module measures, cross-checks and says how sure it is. Not connected to the application yet.

    python health.py <folder> [--quick] [--json report.json]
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

from cleanup import CHECK, KNOWN, PROTECTED, REBUILD, SECRET, WORTHWHILE, _opened, classify, measure, scan
from local_history import prefix
from orchestrator import is_link

# States: no global score. 'partiel' and 'non vérifié' are never shown as a success.
FINE, ADVICE, CRITICAL, UNKNOWN, PARTIAL, NONE = ('conforme', 'entretien conseillé', 'anomalie critique', 'non vérifié',
                                                'partiel', 'sans objet')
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
    """(path, stat) -> (bytes really taken on the disk, links to the same content). The content is never opened."""
    if os.name != 'nt':
        return lambda path, info: (info.st_blocks * 512, info.st_nlink)
    import ctypes
    from ctypes import wintypes

    class Standard(ctypes.Structure):
        _fields_ = [('allocated', ctypes.c_longlong), ('end', ctypes.c_longlong), ('links', wintypes.DWORD),
                    ('pending', ctypes.c_ubyte), ('directory', ctypes.c_ubyte)]
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.GetFileInformationByHandleEx.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    invalid = ctypes.c_void_p(-1).value

    def ask(path, info):
        full = str(path)
        full = full if full.startswith('\\\\') else '\\\\?\\' + full
        # No access asked for (0): only the description of the file; everything stays shared with the other programs.
        handle = kernel.CreateFileW(full, 0, 7, None, 3, 0x02200000, None)
        if handle in (None, invalid):
            return None, 1
        try:
            found = Standard()
            done = kernel.GetFileInformationByHandleEx(handle, 1, ctypes.byref(found), ctypes.sizeof(found))
            return (found.allocated, found.links) if done else (None, 1)
        finally:
            kernel.CloseHandle(handle)
    return ask


def _rounded(path, info):
    """Quick estimate, without opening anything: whole blocks of 4 KB, very small files being kept in the disk's own table."""
    return (0 if info.st_size < 700 else -(-info.st_size // 4096) * 4096), 1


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


def survey(root, tracked, budget, note, exact=True):
    """Every file once: name, sizes, date, area. Links are counted, never followed."""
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
                try:
                    if is_link(entry.path):
                        links.append(name)
                    elif entry.is_dir(follow_symlinks=False):
                        todo.append((Path(entry.path), name + '/'))
                    elif entry.is_file(follow_symlinks=False):
                        info = entry.stat(follow_symlinks=False) if os.name == 'nt' else os.lstat(entry.path)
                        taken, count = ask(entry.path, info)
                        files.append({'name': name, 'size': info.st_size, 'taken': taken, 'links': count, 'mtime': info.st_mtime})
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


def _sum(files):
    known = [f['taken'] for f in files if f['taken'] is not None]
    return {'fichiers': len(files), 'taille': sum(f['size'] for f in files),
            'occupe': sum(known) if len(known) == len(files) else None}


def _taken(files):
    """Space given back by removing these files: none for a content that keeps another name elsewhere."""
    return sum(0 if f['links'] > 1 else f['size'] if f['taken'] is None else f['taken'] for f in files)


# ------------------------------------------------------------ duplicates

def _digest(path, whole=True):
    digest = hashlib.sha256()
    with open(path, 'rb') as f:
        while block := f.read(1 << 20 if whole else 65536):
            digest.update(block)
            if not whole:
                break
    return digest.digest()


def twins(root, files, budget, note):
    """Groups of identical files, compared by full content. Names that may hold a secret are never opened."""
    sizes, groups, read = defaultdict(list), [], 0
    for f in files:
        if f['area'] == GIT or f['size'] < MIN_TWIN or f['links'] > 1:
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
                        found[_digest(Path(root) / f['name'], whole)].append(f)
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
        if (ALONE.match(path.name) or any(p.startswith('.') for p in path.parts[:-1]) or path.suffix.lower() in ('.cmd', '.bat')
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
    """Output of a reading Git command (or only its length); None when refused. Never waits for an input, stops with the budget."""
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
    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    while reader.is_alive():
        reader.join(.05)
        if time.monotonic() > end or budget.stop is not None and budget.stop.is_set():
            run.kill()
            break
    reader.join(5)
    code = run.wait()
    run.stdout.close()
    budget.check()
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
        budget.check()
        facts['liens internes'] = ask('fsck', '--connectivity-only', '--no-dangling', '--no-progress') is not None
        budget.check()
        facts['regroupement'] = _repack(root, files, budget)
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
    return {'avant': before, 'partagé': sum(f['taken'] for f in stored.values() if f['links'] > 1), 'après': after, 'gain': max(0, before - after), 'espace temporaire': after,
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
    pattern = re.escape(leaf) + (r'|(?<![\w.])' + re.escape(version[0]) + r'(?![\w])' if version else '')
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
                facts = measure(Path(root) / top, budget.end)
                category, use, risk = classify(root, top, facts)
                found.append({'kind': 'fichier', 'name': top, 'category': category, 'use': use, 'risk': risk, 'mtime': facts and facts['mtime']})
    else:
        found = scan(root, requests=requests, seconds=min(budget.left(), 45.0))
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
                   'taille': sum(f['size'] for f in group), 'gain': _taken(group), 'cité par': [], 'confiance': PROVEN}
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


def signature(root):
    """Cheap mark of what a report was made from; None when it cannot be read."""
    root = Path(root)
    dot = root / '.git'
    try:
        marks = [(n, os.stat(dot / n).st_mtime_ns) for n in ('index', 'HEAD', 'logs/HEAD') if (dot / n).exists()] if dot.is_dir() else []
        marks += sorted((e.name, e.stat(follow_symlinks=False).st_mtime_ns) for e in os.scandir(root) if e.name != '.git')
    except OSError:
        return None
    return hashlib.sha256(repr(marks).encode('utf-8', 'surrogatepass')).hexdigest()[:16]


def stale(report, root, now=None):
    """Why this report no longer describes the project, or ''."""
    if signature(root) != report['signature']:
        return 'le projet a changé depuis'
    days = ((now or time.time()) - report['le']) / 86400
    return f'analyse vieille de {days:.0f} jours' if days > STALE_DAYS else ''


def _finding(subject, state, text, proof=(), sure=PROVEN, action=''):
    return {'sujet': subject, 'etat': state, 'texte': text, 'preuves': list(proof)[:20], 'confiance': sure, 'action': action}


def report(root, *, deep=True, seconds=None, stop=None, requests=lambda root: None):
    """Everything measured here, JSON-ready. ``requests`` may ask GitHub which branches are in use; by default nothing does."""
    from method import plural
    from workspace import size_text

    root, began, cpu = Path(root).resolve(), time.monotonic(), time.process_time()
    if not root.is_dir():
        raise ValueError(f'Dossier introuvable : {root}')
    budget = Budget(seconds or (DEEP_S if deep else QUICK_S), stop)
    note = {'limites': [], 'illisibles': [], 'non lus': [], 'secrets': 0, 'liens': [], 'octets lus': 0}
    mark, tracked = signature(root), None
    try:
        listed = _run(root, budget, 'ls-files', '-z')
        versioned = listed is not None and _run(root, budget, 'rev-parse', '--verify', 'HEAD') is not None
    except Halt as exc:
        note['limites'].append(f'Git : {exc}.')
        versioned = False
    if versioned:
        tracked = set(filter(None, listed.split('\0')))
    own = (root / '.git').exists()
    files = survey(root, tracked, budget, note, deep)
    names = sorted(tracked if tracked is not None else (f['name'] for f in files if f['area'] == TRACKED))
    names = [n for n in names if (root / n).is_file()]
    out = {'version': 1, 'projet': str(root), 'le': time.time(), 'signature': mark, 'profond': deep, 'git': own,
           'zones': {a: _sum([f for f in files if f['area'] == a]) for a in AREAS}, 'total': _sum(files),
           'gros fichiers': [{k: f[k] for k in ('name', 'size', 'area')} for f in sorted(files, key=lambda f: -f['size'])[:10]],
           'éléments': [], 'branches': [], 'doublons': [], 'dépôt': None, 'documents': None, 'obsolètes': None}
    texts, done = {}, set()

    def step(name, work):
        try:
            budget.check()
            work()
            done.add(name)
        except Halt as exc:
            note['limites'].append(f'{name} : {exc}.')
        except (OSError, ValueError, RuntimeError) as exc:
            note['limites'].append(f'{name} : lecture impossible ({exc}).')

    def read():
        texts.update(_texts(root, names if deep else [n for n in names if n.lower().endswith(('.md', '.rst', '.txt'))], budget, note))

    def judge():
        out['éléments'], out['branches'] = _candidates(root, files, tracked, texts, deep, budget, note, requests)

    def papers():
        broken, gone = documents(root, names, texts)
        out['documents'] = {'nombre': sum(n.lower().endswith(('.md', '.rst')) for n in names), 'liens cassés': broken, 'à vérifier': gone}

    def idle():
        silent, tested = unused(names, texts)
        out['obsolètes'] = {'jamais nommés': silent, 'nommés par leurs seuls tests': tested}

    def same():
        out['doublons'] = twins(root, files, budget, note)

    def history():
        out['dépôt'] = repository(root, files, deep, budget, note)
    step('Textes', read)
    step('Documentation', papers)
    step('Éléments locaux', judge)
    if own:
        step('Git', history)
    if deep:
        step('Usages', idle)
        step('Doublons', same)
    out['gains'] = _gains(out, files, done)
    out['espace libre'] = shutil.disk_usage(root).free
    out['constats'] = _findings(out, note, done, own, versioned, tracked, plural, size_text)
    if signature(root) != mark:
        note['limites'].append('Le projet a changé pendant l’analyse : à relancer.')
    out['limites'] = {'messages': note['limites'], 'illisibles': note['illisibles'][:50], 'textes trop gros': note['non lus'][:50],
                      'fichiers sensibles non ouverts': note['secrets'], 'liens non suivis': note['liens'][:50]}
    out['complet'] = not (note['limites'] or note['illisibles'])
    out['coût'] = {'duree_s': round(time.monotonic() - began, 2), 'processeur_s': round(time.process_time() - cpu, 2), 'octets lus': note['octets lus']}
    return out


def _gains(out, files, done):
    """Each file counts once: first cleanup, then duplicates, then compression. Nothing here is a promise."""
    sure = [e for e in out['éléments'] if e['avis'] == REBUILD]
    maybe = [e for e in out['éléments'] if e['avis'] == CHECK]
    gone = {f['name'] for e in out['éléments'] for f in _under(files, e['nom'])}
    by_name, copies, inside = {f['name']: f for f in files}, 0, 0
    loose = {f['name'] for e in maybe if not e['cité par'] for f in _under(files, e['nom'])}
    for group in out['doublons']:
        free = [n for n in group['noms'] if n not in gone and by_name[n]['area'] in (BUILD, SAVED, OTHER)]
        spare = free if len(free) < len(group['noms']) else free[1:]
        copies += _taken([by_name[n] for n in spare])
        held = [n for n in group['noms'] if n in loose]
        inside += _taken([by_name[n] for n in (held if len(held) < len(group['noms']) else held[1:])])
    pack = (out['dépôt'] or {}).get('regroupement') or {}
    unnamed = [e for e in maybe if not e['cité par']]
    found = {'nettoyage sans risque': sum(e['gain'] for e in sure),
            'protégés par prudence, mais recréables': sum(e['gain'] for e in out['éléments'] if e['avis'] == PROTECTED and 'recréé' in e['usage']),
            'à confirmer, usage inconnu': sum(e['gain'] for e in unnamed),
            'dont copies vérifiées': inside,        # already in the line above, but better proven
            'nommés dans les documents, à garder': sum(e['gain'] for e in maybe if e['cité par']),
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
    short = bool(note['limites'] or note['illisibles'])
    # Storage
    free, sure = out['espace libre'], gains['nettoyage sans risque']
    total = out['total']['occupe'] if out['total']['occupe'] is not None else out['total']['taille']
    heavy = (sure or 0) >= max(WORTHWHILE, total * .02)
    text = f"{size_text(total)} sur le disque" + (', éléments locaux non examinés' if sure is None else f", dont {size_text(sure)} à nettoyer sans risque" if heavy else ', rien d’utile à nettoyer sans risque')
    if (gains['à confirmer, usage inconnu'] or 0) >= WORTHWHILE:
        text += f" ; {size_text(gains['à confirmer, usage inconnu'])} d’usage inconnu, à voir"
        if gains['dont copies vérifiées']:
            text += f", dont {size_text(gains['dont copies vérifiées'])} de copies identiques"
    large = (gains['à confirmer, usage inconnu'] or 0) >= max(100_000_000, total * .1)
    state = CRITICAL if free < LOW_DISK else ADVICE if heavy or large else FINE
    if 'Éléments locaux' not in done:
        state = CRITICAL if state == CRITICAL else UNKNOWN
    elif short and state == FINE:
        state = PARTIAL
    rows.append(_finding('Stockage', state, (f'Il ne reste que {size_text(free)} sur ce disque. ' if free < LOW_DISK else '') + text,
                         [f"{e['nom']} : {size_text(e['gain'])}, {e['usage']}" for e in out['éléments'] if e['avis'] != PROTECTED]
                         + [' = '.join(g['noms'][:4]) + f" : {size_text(g['taille'])} chacun" for g in out['doublons'] if not g['suivis'] and g['taille'] >= WORTHWHILE],
                         ESTIMATED, 'nettoyage local' if own or versioned else ''))
    # Documentation
    papers = out['documents']
    if papers is None:
        rows.append(_finding('Documentation', UNKNOWN, 'Non lue dans le temps prévu'))
    elif not papers['nombre']:
        rows.append(_finding('Documentation', NONE, 'Aucun document texte à contrôler'))
    else:
        bad = papers['liens cassés']
        rows.append(_finding('Documentation', ADVICE if bad else PARTIAL if note['non lus'] else FINE,
                             f"{plural(papers['nombre'], 'document')}, " + (f"{plural(len(bad), 'lien')} cassé{'s' if len(bad) > 1 else ''}" if bad else 'aucun lien cassé')
                             + (f" ; {plural(len(papers['à vérifier']), 'mention')} à vérifier" if papers['à vérifier'] else ''),
                             [f'{n} → {l} : {why}' for n, l, why in [*bad, *papers['à vérifier']]], PROVEN, 'documentation'))
    # Files
    if out['profond']:
        idle, same = out['obsolètes'], out['doublons']
        if idle is None or 'Doublons' not in done:
            rows.append(_finding('Fichiers', UNKNOWN, 'Usages et doublons non vérifiés dans le temps prévu'))
        else:
            mine = [g for g in same if g['suivis'] > 1]
            count = len(idle['jamais nommés']) + len(idle['nommés par leurs seuls tests'])
            text = ' ; '.join(filter(None, (f"{plural(count, 'fichier')} dont l’usage n’est pas démontré" if count else '',
                                            f"{plural(len(mine), 'groupe')} de fichiers identiques dans le projet" if mine else '')))
            rows.append(_finding('Fichiers', ADVICE if text else PARTIAL if short else FINE, text or 'Ni doublon ni fichier sans usage repéré',
                                 [*(f'{n} : jamais nommé ailleurs' for n in idle['jamais nommés']),
                                  *(f'{n} : nommé seulement par ses tests' for n in idle['nommés par leurs seuls tests']),
                                  *(' = '.join(g['noms'][:4]) for g in mine)], SUSPECTED if count else PROVEN, 'nettoyage' if tracked is not None else ''))
    # Git: its absence is never a fault
    facts = out['dépôt']
    if not own:
        rows.append(_finding('Git', NONE, 'Projet sans Git : rien à lui reprocher'))
    elif facts is None or not facts['lisible']:
        rows.append(_finding('Git', CRITICAL if facts is not None and versioned else UNKNOWN, 'Dépôt illisible ou sans version enregistrée', action='depot'))
    else:
        hidden = sorted(n for n in tracked if SECRET.match(PurePosixPath(n).name) and not EXAMPLE.search(n))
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
                             PROVEN, 'depot'))
    return rows


def summary(found, root=None):
    """(short note, tone, rows) for a folded line of the Project page; rows have the shape of workspace.foundations."""
    from datetime import datetime

    old = stale(found, root) if root else ''
    states = [r['etat'] for r in found['constats']]
    count = {s: states.count(s) for s in (CRITICAL, ADVICE, PARTIAL, UNKNOWN)}
    said = [f"{count[CRITICAL]} anomalie{'s' if count[CRITICAL] > 1 else ''} critique{'s' if count[CRITICAL] > 1 else ''}" if count[CRITICAL] else '',
            f"{count[ADVICE]} point{'s' if count[ADVICE] > 1 else ''} à entretenir" if count[ADVICE] else '',
            'analyse incomplète' if count[PARTIAL] or count[UNKNOWN] or not found['complet'] else '', 'à actualiser' if old else '']
    tone = 'ecart' if count[CRITICAL] else 'manque' if any(said) else 'ok'
    shown = {FINE: 'ok', NONE: 'info', CRITICAL: 'ecart'}
    rows = [(r['sujet'], shown.get(r['etat'], 'info'), f"{r['etat'].capitalize()}. {r['texte']}" + (' (à confirmer)' if r['confiance'] == SUSPECTED else ''))
            for r in found['constats']]
    when = datetime.fromtimestamp(found['le']).strftime('%d/%m/%Y à %H:%M')
    limits = found['limites']
    held = len(limits['illisibles']) + len(limits['messages'])
    rows.append(('Analyse', 'info', f"{'Complète' if found['profond'] else 'Rapide'}, le {when}" + (f' : {old}' if old else '')
                 + (f". {held} lecture{'s' if held > 1 else ''} impossible{'s' if held > 1 else ''} ou écourtée{'s' if held > 1 else ''}" if held else '')))
    return ', '.join(filter(None, said)) or 'rien à signaler sur ce qui a été vérifié', tone, rows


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
