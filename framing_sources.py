"""Read project evidence from committed Git objects, never execute project code.

Nothing here is specific to one project layout: candidate documents are found
by their tracked name and ordered by generic role (route and priorities first,
then governance, contracts, supporting documentation). Reading is progressive
and bounded, a manifest records exactly what was read, and a previous manifest
lets a later pass skip unchanged documents without any AI call.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import PurePosixPath

from local_history import prefix

TEXT_SUFFIXES = ('.md', '.rst', '.txt', '.adoc')
ASIDE = {'archives', 'archive', 'node_modules', 'vendor', 'venv', 'env', 'build',
         'dist', 'fixtures', '__pycache__'}
MIN_EXTRAIT = 500          # en dessous, on ne lit pas un document tronqué
PART_FIRST = 0.6           # le document de route/priorités peut prendre 60 %
PART_NEXT = 0.3            # les suivants 30 % chacun, pour lire aussi la feuille de route
SEGMENT_MAX = 8000

COEUR = re.compile(r'(^|/)(tasks?|todo|backlog|roadmap|status|progress|avancement|suivi)(\.[a-z]+)?$', re.I)
ETAT = re.compile(r'task|todo|backlog|roadmap|chantier|suivi|phase|programme|status|progress|avancement', re.I)
RELAIS = re.compile(r'handover|plan', re.I)
GOVERNANCE = re.compile(r'(^|/)(agents|readme|vision|architecture|decisions?|contributing)', re.I)
CONTRACT = re.compile(r'contract|contrat|cahier|spec|requirement|exigence', re.I)


def _git(root, *args):
    return subprocess.run(['git', *prefix(root), *args], capture_output=True,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                          timeout=15, check=True)


def _score(chemin):
    """Generic role order, independent of one project's document layout.

    State and tracking documents come first (they hold chantiers and
    priorities), then relay plans, governance, contracts and the rest.
    """
    if COEUR.search(chemin):
        return 0          # état et priorités du projet entier
    if ETAT.search(chemin):
        return 1          # chantiers et documents de suivi
    if RELAIS.search(PurePosixPath(chemin).name):
        return 2
    if GOVERNANCE.search(chemin):
        return 3
    if CONTRACT.search(chemin):
        return 4
    return 5


def inventaire(root):
    """(revision, {path: (oid, size)}) for tracked UTF-8 documents of HEAD."""
    revision = _git(root, 'rev-parse', '--verify', 'HEAD').stdout.decode('ascii').strip()
    documents = {}
    for record in _git(root, 'ls-tree', '-r', '-z', '-l', revision).stdout.split(b'\0'):
        if not record:
            continue
        meta, raw_path = record.split(b'\t', 1)
        mode, kind, oid, size = meta.decode('ascii').split()
        if mode not in ('100644', '100755') or kind != 'blob':
            continue
        chemin = raw_path.decode('utf-8', 'surrogateescape')
        p = PurePosixPath(chemin)
        if p.suffix.lower() not in TEXT_SUFFIXES:
            continue
        if ASIDE & {part.lower() for part in p.parts[:-1]}:
            continue
        if any(0xDC80 <= ord(c) <= 0xDCFF for c in chemin):
            continue
        documents[chemin] = (oid, 0 if size == b'-' else int(size))
    return revision, documents


def selection(documents):
    """Documents in reading order, independent of the project's own layout."""
    return sorted(documents, key=lambda c: (_score(c), c.count('/'), c.lower()))


def etat_sources(root, precedents=None):
    """What changed since a previous manifest, without reading any blob content."""
    revision, documents = inventaire(root)
    courants = {chemin: oid for chemin, (oid, _) in documents.items()}
    fournis = dict(precedents or {})
    connus = {k: v for k, v in fournis.items() if k in courants}
    changes = {c: oid for c, oid in courants.items() if connus.get(c) != oid}
    disparus = sorted(set(fournis) - set(courants))
    return {'revision': revision, 'courants': courants, 'changes': changes,
            'inchange': bool(fournis) and not changes and not disparus,
            'nouveaux': sorted(c for c in courants if c not in fournis),
            'disparus': disparus}


def extraire_structure(texte, *, max_chars=6000):
    """Deterministic outline of what a document already states structurally.

    Headings, table rows and list items, with their line number for
    traceability, code fences ignored. No AI and no project-specific rule:
    the same text always gives the same outline, bounded by ``max_chars``.
    """
    lignes = texte.splitlines()
    sortie, total, dans_code, i = [], 0, False, 0

    def garder(entree):
        nonlocal total
        if total + len(entree) + 1 > max_chars:
            if total + 1 <= max_chars:
                sortie.append('…')
            return False
        sortie.append(entree)
        total += len(entree) + 1
        return True

    while i < len(lignes):
        nue = lignes[i].strip()
        if nue.startswith('```'):
            dans_code = not dans_code
            i += 1
            continue
        if dans_code or not nue:
            i += 1
            continue
        if nue.startswith('#'):
            niveau = len(nue) - len(nue.lstrip('#'))
            if not garder(f"[H{niveau}] {nue[niveau:].strip()} (ligne {i + 1})"):
                break
        elif nue.startswith('|'):
            if not garder(f"[tableau] (ligne {i + 1})"):
                break
            while i < len(lignes) and lignes[i].strip().startswith('|'):
                cellules = ' | '.join(c.strip() for c in lignes[i].strip().strip('|').split('|'))
                if cellules and set(cellules) - set('-:| '):
                    if not garder(f"  {cellules}"):
                        return '\n'.join(sortie)
                i += 1
            continue
        elif re.match(r'^([-*]|\d+[.)])\s+', nue):
            if not garder(f"[item] {nue} (ligne {i + 1})"):
                break
        i += 1
    return '\n'.join(sortie)


def _tronquer_utf8(data: bytes) -> bytes:
    """Longest prefix that is valid UTF-8 (an incomplete last character is cut)."""
    while data:
        try:
            data.decode('utf-8')
            return data
        except UnicodeDecodeError as exc:
            data = data[:exc.start]
    return data


def _decouper(data: bytes, max_seg: int = SEGMENT_MAX):
    """Segments aligned on UTF-8 boundaries, with their digest."""
    out, offset = [], 0
    while offset < len(data):
        end = min(offset + max_seg, len(data))
        while end < len(data) and data[end] & 0xC0 == 0x80:
            end += 1
        chunk = data[offset:end]
        out.append((offset, end, hashlib.sha256(chunk).hexdigest(),
                    chunk.decode('utf-8')))
        offset = end
    return out


def collect_project(root, *, max_chars=30000, paths=None, precedents=None):
    """Bounded, progressive collection with a manifest and optional reuse.

    ``paths=None`` selects documents generically. Documents whose object id is
    in ``precedents`` are skipped. Returns sources, explicit missing reasons,
    the manifest of what was read and whether nothing changed at all.
    """
    if not isinstance(max_chars, int) or not 1 <= max_chars <= 30000:
        raise ValueError('Invalid source budget')
    revision, documents = inventaire(root)
    ordre = list(dict.fromkeys(paths)) if paths is not None else selection(documents)
    etat = etat_sources(root, precedents)
    restant = max_chars
    sources, missing, manifeste, reutilises = {}, [], {}, []
    structure, reste_structure = [], 8000
    rang_lu = 0
    for chemin in ordre:
        if not isinstance(chemin, str) or not chemin or '\\' in chemin or ':' in chemin:
            raise ValueError('Invalid source path')
        p = PurePosixPath(chemin)
        if p.is_absolute() or '..' in p.parts or str(p) != chemin:
            raise ValueError('Invalid source path')
        if chemin not in documents:
            missing.append(chemin + ': unavailable in snapshot')
            continue
        oid, taille = documents[chemin]
        if precedents is not None and precedents.get(chemin) == oid:
            reutilises.append(chemin)
            continue
        if taille == 0:
            missing.append(chemin + ': empty or binary')
            continue
        if taille > restant and restant < MIN_EXTRAIT:
            # Un extrait trop court n'apprend rien ; un document entier qui
            # tient dans le reste est toujours lu.
            missing.append(chemin + ': source budget exceeded')
            continue
        data = _git(root, 'cat-file', 'blob', oid).stdout
        if b'\x00' in data:
            missing.append(chemin + ': empty or binary')
            continue
        try:
            data.decode('utf-8')
        except UnicodeDecodeError:
            missing.append(chemin + ': not UTF-8 text')
            continue
        plafond = max(2000, int(max_chars * (PART_FIRST if rang_lu == 0 else PART_NEXT)))
        budget = int(min(len(data), plafond, restant))
        part = _tronquer_utf8(data[:budget])
        rang_lu += 1
        morceaux = _decouper(part)
        texte_lu = ''.join(m[3] for m in morceaux)
        sources[revision + ':' + chemin] = texte_lu
        manifeste[chemin] = {'oid': oid, 'segments': [
            {'start': m[0], 'end': m[1], 'digest': m[2]} for m in morceaux]}
        if reste_structure > 0:
            extrait = extraire_structure(texte_lu, max_chars=min(2000, reste_structure))
            if extrait:
                structure.append(f"## {chemin}\n{extrait}")
                reste_structure -= len(extrait) + len(chemin) + 4
        restant -= len(part)
        if len(part) < len(data):
            missing.append(f'{chemin}: partiel ({len(part)} sur {len(data)} octets lus)')
    return {'revision': revision, 'sources': sources, 'missing': missing,
            'manifeste': manifeste, 'reutilises': reutilises,
            'structure': '\n'.join(structure)[:8000],
            'inchange': etat['inchange'] and not manifeste,
            'etat': etat, 'budget_reste': restant}


def collect_sources(root, paths=None, *, max_chars=30000):
    """Return (sources, missing) for one immutable local HEAD snapshot."""
    data = collect_project(root, max_chars=max_chars, paths=paths)
    return data['sources'], data['missing']
