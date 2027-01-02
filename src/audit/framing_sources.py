"""Read project evidence from committed Git objects, never execute project code.

Nothing here is specific to one project layout: candidate documents are found
by their tracked name and ordered by generic role (route and priorities first,
then governance, contracts, supporting documentation). Reading is progressive
and bounded, a manifest records exactly what was read, and a previous manifest
lets a later pass skip unchanged documents without any AI call.
"""
from __future__ import annotations

import hashlib
import json
import os
import posixpath
import re
import unicodedata
import subprocess
from functools import lru_cache
from pathlib import PurePosixPath
from urllib.parse import unquote

from local_history import prefix

TEXT_SUFFIXES = ('.md', '.rst', '.txt', '.adoc')
ASIDE = {'archives', 'archive', 'node_modules', 'vendor', 'venv', 'env', 'build',
         'dist', 'fixtures', '__pycache__'}
ARCHIVES = {'archives', 'archive'}
MIN_EXTRAIT = 500          # en dessous, on ne lit pas un document tronqué
PART_FIRST = 0.6           # le document de route/priorités peut prendre 60 %
PART_NEXT = 0.3            # les suivants 30 % chacun, pour lire aussi la feuille de route
SEGMENT_MAX = 8000

COEUR = re.compile(r'(^|/)(tasks?|todo|backlog|roadmap|status|progress|avancement|suivi)(\.[a-z]+)?$', re.I)
ETAT = re.compile(r'task|todo|backlog|roadmap|chantier|suivi|phase|programme|status|progress|avancement', re.I)
RELAIS = re.compile(r'handover|plan', re.I)
GOVERNANCE = re.compile(r'(^|/)(agents|readme|vision|architecture|decisions?|contributing)', re.I)
CONTRACT = re.compile(r'contract|contrat|cahier|spec|requirement|exigence', re.I)


def _local():
    # Same read-only boundary as the reconciliation of mission evidence, including partial clones.
    return {**os.environ, 'GIT_TERMINAL_PROMPT': '0', 'GIT_OPTIONAL_LOCKS': '0', 'GIT_NO_LAZY_FETCH': '1'}


def _git(root, *args):
    return subprocess.run(['git', *prefix(root), *args], capture_output=True,
                          env=_local(),
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                          timeout=15, check=True)


BLOBS: dict = {}            # {oid: bytes} : a content never changes under its Git id
BLOBS_MAX = 400


def blobs(root, oids):
    """Contents of several documents through one Git process instead of one each."""
    voulus = [o for o in dict.fromkeys(oids) if o not in BLOBS]
    if voulus:
        if len(BLOBS) + len(voulus) > BLOBS_MAX:
            BLOBS.clear()
            voulus = list(dict.fromkeys(oids))
        flux = subprocess.run(['git', *prefix(root), 'cat-file', '--batch'], input=('\n'.join(voulus) + '\n').encode('ascii'), env=_local(),
                              capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                              timeout=30, check=True).stdout
        debut = 0
        for oid in voulus:
            fin = flux.index(b'\n', debut)
            entete = flux[debut:fin].split()
            if len(entete) != 3 or entete[:2] != [oid.encode('ascii'), b'blob'] or not entete[2].isdigit():
                raise ValueError(f'Document illisible dans Git : {oid[:12]}')
            debut = fin + 1 + int(entete[2]) + 1
            if flux[debut - 1:debut] != b'\n':
                raise ValueError(f'Document tronqué dans Git : {oid[:12]}')
            BLOBS[oid] = flux[fin + 1:debut - 1]
    return {o: BLOBS[o] for o in oids}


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


@lru_cache(maxsize=8)
def _arbre(root, revision):
    """Files of one commit: its content never changes."""
    return _git(root, 'ls-tree', '-r', '-z', '-l', revision).stdout


def inventaire(root, *, archives=False):
    """(revision, {path: (oid, size)}) for tracked UTF-8 documents of HEAD."""
    revision = _git(root, 'rev-parse', '--verify', 'HEAD').stdout.decode('ascii').strip()
    documents = {}
    for record in _arbre(str(root), revision).split(b'\0'):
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
        if (ASIDE - ARCHIVES if archives else ASIDE) & {part.lower() for part in p.parts[:-1]}:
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
    return _etat_sources(*inventaire(root), precedents)


def _etat_sources(revision, documents, precedents):
    courants = {chemin: oid for chemin, (oid, _) in documents.items()}
    fournis = dict(precedents or {})
    connus = {k: v for k, v in fournis.items() if k in courants}
    changes = {c: oid for c, oid in courants.items() if connus.get(c) != oid}
    disparus = sorted(set(fournis) - set(courants))
    return {'revision': revision, 'courants': courants, 'changes': changes,
            'inchange': bool(fournis) and not changes and not disparus,
            'nouveaux': sorted(c for c in courants if c not in fournis),
            'disparus': disparus}


def surete_documentaire(root, revision):
    """True if sensitive, False only for a complete readable local corpus.

    An outline or prompt budget cannot establish absence of a protection.
    This is a local preflight only for a proposed downgrade in reasoning level.
    No full document is sent to a provider here.
    """
    from exigences import SURETE
    from local_history import MAX_FILE

    try:
        actuel, documents = inventaire(root)
        if actuel != revision:
            return None
        if any(SURETE.search(c) for c in documents):
            return True
        lots, lot, taille = [], [], 0
        for c in selection(documents):
            oid, n = documents[c]
            if n > MAX_FILE:
                return None
            if lot and (taille + n > MAX_FILE or len(lot) >= BLOBS_MAX // 2):
                lots.append(lot)
                lot, taille = [], 0
            lot.append((oid, n))
            taille += n
        if lot:
            lots.append(lot)
        for lot in lots:
            contenus = blobs(root, [oid for oid, _ in lot])
            for oid, n in lot:
                data = contenus[oid]
                if len(data) != n or b'\x00' in data:
                    return None
                if SURETE.search(data.decode('utf-8-sig')):
                    return True
    except (OSError, ValueError, UnicodeError, KeyError, subprocess.SubprocessError):
        return None
    return False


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


RELEVE_MAX = 52000         # characters transmitted for the whole survey
RELEVE_ENTREE = 240       # prose and headings
RELEVE_ETAT = 600         # rows and steps that follow work: their end often says what blocks
# Header of a table that follows work: its rows come before the prose of the other documents.
SUIVI = re.compile(r'\b(?:[ée]tats?|statuts?|status|state|avancement|progress|lots?|[ée]tapes?|steps?|phases?|'
                   r'jalons?|milestones?|chantiers?|t[âa]ches?|tasks?|priorit\w+)\b', re.I)
ORDRE = re.compile(r'ordre|prochain|suite|reste|reprise|priorit|à faire|todo|next|plan', re.I)
ITEM = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s*)?(.*)')
LIEN = re.compile(r'\]\(([^)\s#]*)(?:#([^)\s]+))?\)')


def ancre(titre):
    """Anchor that a Markdown viewer gives to a heading."""
    nu = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', titre).strip().lower()
    return re.sub(r'[^\w\- ]', '', nu).replace(' ', '-')


def relever_document(texte):
    """Every heading, table row, numbered step and highlighted line, with its line and section.

    A heading carries the first lines of its text; plain bullets are kept because a list
    is how most projects write what remains to be done. Nothing is interpreted.
    """
    lignes, sortie, dans_code, section, suivi, titre_courant = texte.splitlines(), [], False, (), False, ''
    contexte = ()
    for i, ligne in enumerate(lignes):
        nue = ligne.strip()
        if nue.startswith(('```', '~~~')):
            dans_code = not dans_code
            continue
        if dans_code or not nue:
            continue
        titre = re.match(r'^(#{1,6})\s+(.*?)\s*#*$', nue)
        if titre:
            niveau, titre_courant = len(titre[1]), titre[2]
            section = tuple(s for s in section if s[0] < niveau) + ((niveau, ancre(titre[2])),)
            contexte = tuple(s for s in contexte if s[0] < niveau) + ((niveau, titre[2]),)
            sortie.append({'ligne': i + 1, 'genre': 'titre', 'niveau': niveau, 'texte': titre[2],
                           'section': section, '_contexte': contexte})
            continue
        item = ITEM.match(ligne)
        etape = bool(re.match(r'^\d+[.)]\s', nue)) and bool(ORDRE.search(titre_courant))
        if nue.startswith('|'):
            cellules = [c.strip() for c in nue.strip('|').split('|')]
            suivante = lignes[i + 1].strip() if i + 1 < len(lignes) else ''
            entete = suivante.startswith('|') and not set(suivante) - set('|-: ')
            if entete:
                suivi = bool(SUIVI.search(nue))
            if entete or not set(nue) - set('|-: '):
                continue
            genre, contenu = 'ligne', ' | '.join(cellules)
        elif item and item[1]:
            genre, contenu = 'item', item[1]
        elif nue.startswith('**') or nue.endswith(':') and '**' in nue:
            genre, contenu = 'item', nue
        else:
            dernier = sortie[-1] if sortie else None
            if dernier and dernier['genre'] == 'titre' and len(dernier['texte']) < 240:
                dernier['texte'] += ' — ' + nue
            continue
        sortie.append({'ligne': i + 1, 'genre': genre, 'niveau': 0, 'texte': contenu, 'section': section,
                       '_contexte': contexte, 'suivi': etape or genre == 'ligne' and suivi})
    return sortie


def empreinte(element):
    # The complete requirements corpus keeps its existing identity. A survey
    # element carries its separately established, untruncated contextual key.
    if 'empreinte_releve' in element:
        return element['empreinte_releve']
    return hashlib.sha256((element['source'] + '\0' + element['texte']).encode()).hexdigest()[:12]


def _cle_document_releve(chemin):
    return 'releve-v4:' + hashlib.sha256(chemin.encode()).hexdigest()[:24] + ':'


def _identifier_releve(chemin, texte):
    occurrences = {}
    prefixe = _cle_document_releve(chemin)
    for element in relever_document(texte):
        contexte = element.pop('_contexte')
        cle = json.dumps([chemin, contexte, element['genre'], element.get('suivi', False),
                          element['texte']], ensure_ascii=False, separators=(',', ':'))
        occurrence = occurrences.get(cle, 0) + 1
        occurrences[cle] = occurrence
        ident = hashlib.sha256((cle + '\0' + str(occurrence)).encode()).hexdigest()[:32]
        yield {**element, 'source': chemin, 'empreinte_releve': prefixe + ident}


FONDATEURS = (('exigences', r'CAHIER|EXIGENCE|REQUIREMENT|SPEC|CONTRAT|DECISION|ARBITRAGE|FONDEMENT|FONDATION|FOUNDATION|POST[ _-]*V1(?!\d)|REFERENTIEL'),
              ('architecture', r'ARCHITECT|(^|/)ADR|SYSTEME|CONCEPTION'),
              ('vision', r'VISION|PRODUIT|PRODUCT(?!ION)|OBJECTIF'))


def _archive(chemin):
    return bool(ARCHIVES & set(chemin.lower().split('/')[:-1])) or chemin.lower().startswith(('docs/archive', 'archive'))


def documents_fondateurs(root, documents=None, *, archives=False):
    """[(path, content id, phase)] of the documents that say what the project is, must do and how it is built."""
    documents, retenus = documents if documents is not None else inventaire(root, archives=archives)[1], []
    for chemin in sorted(documents, key=lambda c: (c.count('/'), c.lower())):
        nom = ''.join(c for c in unicodedata.normalize('NFD', chemin) if not unicodedata.combining(c)).upper()
        phase = next((p for p, motif in FONDATEURS if re.search(motif, nom)), None)
        if not archives and _archive(chemin):
            continue
        if phase is not None and chemin.lower().endswith(TEXT_SUFFIXES) and not nom.startswith('TEST'):
            retenus.append((chemin, documents[chemin][0], phase))
    return retenus


def versions_documentaires(root, revision):
    """(commit, path, blob) changes reachable from this commit, including deleted and archived documents.

    Read the changes in one pass. A merge can have its own wording. No branch tip or working file
    is consulted after selecting the revision. NUL separates paths even when they contain newlines.
    """
    chemins = [f':(icase,glob)**/*{suffixe}' for suffixe in TEXT_SUFFIXES]
    flux = _git(root, 'log', '--format=%x00%H%x00', '--raw', '--root', '-m', '--full-history', '--no-abbrev',
                '--no-renames', '--no-ext-diff', '--no-textconv', '--no-show-signature', '--no-notes',
                '--no-color', '-z', revision, '--', *chemins).stdout
    if flux and not flux.endswith(b'\0'):
        raise ValueError('Historique documentaire tronqué')
    champs = iter(flux.split(b'\0'))
    commit = None
    for brut in champs:
        meta = brut.strip()
        if not meta:
            continue
        if re.fullmatch(rb'[0-9a-f]{40}(?:[0-9a-f]{24})?', meta):
            commit = meta.decode('ascii')
            continue
        if not commit or not meta.startswith(b':'):
            raise ValueError('Historique documentaire illisible')
        _, mode, _, oid, _ = meta.split()
        chemin = next(champs, b'').decode('utf-8')
        if not chemin:
            raise ValueError('Historique documentaire tronqué')
        if mode in (b'100644', b'100755') and not (ASIDE - ARCHIVES) & set(chemin.lower().split('/')[:-1]):
            yield commit, chemin, oid.decode('ascii')


def liens_absents(chemin, texte, documents):
    """Only local documentary references. Never follow a link outside the snapshot."""
    for cible, _ in LIEN.findall(texte):
        cible = unquote(cible.split('?', 1)[0])
        if ':' in cible or cible.startswith('//') or not cible.lower().endswith(TEXT_SUFFIXES):
            continue
        vise = posixpath.normpath(posixpath.join(posixpath.dirname(chemin), cible)).lstrip('/')
        if vise not in documents:
            yield f'{chemin} → {vise} : source absente'


def corpus(root, revision, documents):
    """Current documents first, then each earlier wording once. Archives are never current rules."""
    versions = {(c, oid): revision for c, (oid, _) in documents.items()}
    for commit, chemin, oid in versions_documentaires(root, revision):
        versions.setdefault((chemin, oid), commit)
    phases = {c: p for c, _, p in documents_fondateurs(root, {c: (oid, 0) for c, oid in versions}, archives=True)}
    # An exact move can leave a founding document under a name that no longer says what it is.
    deplaces = {oid: phases[c] for c, oid in versions if c in phases and c not in documents and not _archive(c)}
    for chemin, oid in versions:
        if oid in deplaces:
            phases.setdefault(chemin, deplaces[oid])
    ordre = sorted(versions, key=lambda v: (versions[v] != revision, v[0].count('/'), v[0].lower()))
    ordre = [(c, oid) for c, oid in ordre if not {'test', 'tests'} & set(c.lower().split('/')[:-1])]
    for debut in range(0, len(ordre), BLOBS_MAX):
        lot = ordre[debut:debut + BLOBS_MAX]
        contenus = blobs(root, [oid for _, oid in lot])
        for chemin, oid in lot:
            commit = versions[chemin, oid]
            actuel = commit == revision and not _archive(chemin)
            yield commit, chemin, oid, phases.get(chemin), actuel, contenus[oid]


def relever(root, precedents=None, *, max_chars=RELEVE_MAX, connus=()):
    """Survey of what the project's own documents list, without any AI: {id: element}.

    State documents first, then the sections they point at, then the other tracking
    documents they cite. Only a completed survey of the same blob and scope
    permits skipping a document; ``connus`` otherwise filters exact known lines.
    An unchanged source may contain a new linked section or unread rows.
    """
    revision, documents = inventaire(root)
    lus, connus = {}, set(connus)

    def lire(chemin):
        if chemin not in lus:
            data = blobs(root, [documents[chemin][0]])[documents[chemin][0]]
            lus[chemin] = data.decode('utf-8', 'replace') if b'\x00' not in data else ''
        return lus[chemin]

    coeur = [c for c in selection(documents) if _score(c) == 0]
    if coeur:
        blobs(root, [documents[c][0] for c in coeur][:BLOBS_MAX])
    ancres, cites, entiers = {}, [], set()
    for chemin in coeur:
        for cible, section in LIEN.findall(lire(chemin)):
            if '://' in cible:
                continue
            vise = posixpath.normpath(posixpath.join(posixpath.dirname(chemin), cible)) if cible else chemin
            if vise in documents and vise not in coeur:
                cites.append(vise)
                if section:
                    ancres.setdefault(vise, set()).add(section.lower())
                else:
                    entiers.add(vise)
    cites = list(dict.fromkeys(cites))
    suivis = [c for c in selection(documents) if _score(c) == 1 and c not in coeur]
    ordre = [*cites, *(c for c in suivis if c not in cites)]
    tout, tables = (lambda e: True), (lambda e: e.get('suivi'))
    complets = set(coeur) | set(suivis) | entiers
    connus_par_document = {}
    for ident in connus:
        if isinstance(ident, str) and ident.startswith('releve-v4:'):
            prefixe = ident.rsplit(':', 1)[0] + ':'
            connus_par_document.setdefault(prefixe, set()).add(ident)

    def marqueur(chemin, ids):
        scope = 'entier' if chemin in complets else sorted(ancres.get(chemin, ()))
        preuve = json.dumps([chemin, documents[chemin][0], scope, sorted(ids)],
                            ensure_ascii=False, separators=(',', ':'))
        return 'couverture-releve-v2:' + hashlib.sha256(preuve.encode()).hexdigest()

    candidats_docs = list(dict.fromkeys((*coeur, *ordre)))
    caches = {}
    for c in candidats_docs:
        ids = connus_par_document.get(_cle_document_releve(c), set())
        preuve = marqueur(c, ids)
        if preuve in connus:
            caches[c] = (preuve, ids)
    attendus = [c for c in candidats_docs if c not in lus and c not in caches]
    for debut in range(0, len(attendus), BLOBS_MAX // 2):      # one Git process per batch, not one per document
        lot = attendus[debut:debut + BLOBS_MAX // 2]
        contenus = blobs(root, [documents[c][0] for c in lot])
        lus.update((c, d.decode('utf-8', 'replace') if b'\x00' not in (d := contenus[documents[c][0]]) else '') for c in lot)
    passes = ([(c, tout) for c in coeur]
              + [(c, lambda e, c=c: (e['genre'] != 'item') and ancres[c] & {s[1] for s in e['section']})
                 for c in cites if c in ancres]
              + [(c, tables) for c in ordre if c in suivis or c in ancres]
              + [(c, lambda e, c=c: ancres[c] & {s[1] for s in e['section']}) for c in cites if c in ancres]
              + [(c, tout) for c in ordre if c in complets])
    trouves, vus, reste = [], set(), max_chars
    analyses, conserves, eligibles = {}, set(), {}
    for chemin, garder in passes:
        if chemin in caches:
            preuve, ids = caches[chemin]
            conserves.update(ids)
            conserves.add(preuve)
            continue
        if chemin not in analyses:
            analyses[chemin] = list(_identifier_releve(chemin, lire(chemin)))
        candidats = [e for e in analyses[chemin] if garder(e)]
        eligibles.setdefault(chemin, set()).update(empreinte(e) for e in candidats)
        conserves.update(empreinte(e) for e in candidats if empreinte(e) in connus)
        for e in candidats:
            if (chemin, e['ligne']) in vus or empreinte(e) in connus:
                continue
            integral = e['texte']
            # Display may be shortened, the evidence sent to the framing may
            # not. Only complete rows earn an identity in the active manifest.
            if len(integral) + 12 > reste:
                continue
            reste -= len(integral) + 12
            texte = ' '.join(integral.split())
            limite = RELEVE_ETAT if e.get('suivi') else RELEVE_ENTREE
            texte = texte if len(texte) <= limite else texte[:limite].rsplit(' ', 1)[0] + '…'
            vus.add((chemin, e['ligne']))
            trouves.append({**e, 'texte': texte, 'source': chemin,
                            **({'texte_integral': integral} if texte != integral else {})})
    rang = {c: n for n, c in enumerate(dict.fromkeys(c for c, _ in passes))}
    trouves.sort(key=lambda e: (rang[e['source']], e['ligne']))
    elements = {f'R{n}': e for n, e in enumerate(trouves, 1)}
    visibles = conserves | {empreinte(e) for e in elements.values()}
    laisses = [c for c in rang if c in eligibles and not eligibles[c] <= visibles]
    for c, ids in eligibles.items():
        if ids <= visibles:
            visibles.add(marqueur(c, ids))
    return {'revision': revision, 'elements': elements, 'documents': list(rang),
            'laisses': laisses, 'empreintes': sorted(visibles)}


def texte_releve(elements):
    """The survey as sent to the coordinator, grouped by document."""
    lignes, courant = [], None
    for ident, e in elements.items():
        src = e.get('source') or e.get('chemin') or e.get('document') or e.get('path') or 'document'
        if src != courant:
            courant = src
            lignes.append(f'== {courant}')
        niv = e.get('niveau', 0)
        lignes.append(f"{ident} {'#' * niv + ' ' if niv else ''}{e.get('texte_integral', e.get('texte', ''))}")
    return '\n'.join(lignes)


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


def manifeste_document(oid, morceaux):
    return {'oid': oid, 'segments': [
        {'start': m[0], 'end': m[1], 'digest': m[2]} for m in morceaux]}


TEXTE_ENTIER = 4000      # en deçà, un document est donné entier
PART_UTILE = 3000        # au-delà, ce qui touche à la demande, et la liste de ce qui reste à ouvrir au besoin


def _mots(texte):
    plat = unicodedata.normalize('NFKD', texte.lower()).encode('ascii', 'ignore').decode()
    return {m[:7] for m in re.findall(r'[a-z0-9_]{4,}', plat)}


def _compacter_python_ast(demande, texte, max_chars):
    import ast
    try:
        tree = ast.parse(texte)
    except SyntaxError:
        return None
    mots = _mots(demande)
    lignes = texte.splitlines()
    sortie = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            sortie.append('\n'.join(lignes[node.lineno - 1 : node.end_lineno]))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bloc = '\n'.join(lignes[node.lineno - 1 : node.end_lineno])
            pertinent = bool(mots & _mots(node.name + ' ' + bloc[:600]))
            if pertinent:
                sortie.append(bloc)
            else:
                doc = ast.get_docstring(node)
                sortie.append(lignes[node.lineno - 1])
                if doc:
                    sortie.append(f'    """{doc.splitlines()[0]}"""')
                sortie.append('    ...')
    compact = '\n'.join(sortie)
    if len(compact) <= max_chars:
        return compact + '\n[Extrait AST Python : symboles cibles complets, autres signatures conservees.]'
    return None


def utile_a(demande, texte, *, texte_entier=TEXTE_ENTIER, part_utile=PART_UTILE, max_titres=1200):
    """Les passages d'un long document qui touchent à la demande, dans leur ordre, et les titres des autres.

    Rien n'est écarté en silence : l'IA dispose du dossier et peut ouvrir ce qui n'est pas montré.
    """
    if len(texte) <= texte_entier:
        return texte
    blocs, titre = [], ''
    for ligne in texte.splitlines():
        if re.match(r'#{1,6} ', ligne):
            titre = ligne.strip()
            blocs.append([titre, ''])
        elif not blocs or len(blocs[-1][1]) + len(ligne) > 600:
            blocs.append([titre, ligne])
        else:
            blocs[-1][1] += '\n' + ligne
    if not blocs:
        return texte[:part_utile]
    mots, contenu = _mots(demande), [_mots(t + ' ' + c) for t, c in blocs]
    present = {m: sum(m in c for c in contenu) for m in mots}
    note = [sum(1 / present[m] for m in mots & c) for c in contenu]      # un mot rare désigne mieux qu'un mot partout
    gardes = {0}
    has_matches = any(note[n] for n in range(1, len(blocs)))
    # Under a tight local budget, cap an oversized intro block so scored matches are never starved.
    intro_cap = max(120, part_utile // 3) if (has_matches and len(blocs[0][1]) > max(120, part_utile // 2)) else len(blocs[0][1])
    place = part_utile - min(len(blocs[0][1]), intro_cap)
    for n in sorted(range(1, len(blocs)), key=lambda n: -note[n]):
        if note[n] and (len(blocs[n][1]) <= place or (len(gardes) == 1 and place > 40)):
            gardes.add(n)
            place -= min(len(blocs[n][1]), max(0, place))
    lignes, dernier = [], None
    for n in sorted(gardes):
        titre, corps = blocs[n]
        if n == 0 and len(corps) > intro_cap:
            corps = corps[:intro_cap]
        lignes += [titre] * (titre != dernier) + [corps.strip('\n')]
        dernier = titre
    montres = {blocs[n][0] for n in gardes}
    autres = list(dict.fromkeys(t[:90] for t, _ in blocs if t and t not in montres))
    extrait = '\n'.join(l for l in lignes if l)
    if len(extrait) > max(part_utile, 400):
        extrait = extrait[:max(part_utile, 400)]
    return extrait + (
        f'\n[Extrait : {len(gardes)} passages sur {len(blocs)}, choisis pour cette demande. Ouvre le fichier si une décision en dépend.'
        + (' Titres non montrés : ' + ' ; '.join(autres)[:max_titres] if autres and max_titres > 0 else '') + ']')


def selectionner_sources(demande, sources, *, max_chars, regles=('AGENTS.md', 'CLAUDE.md', 'CONTRIBUTING.md')):
    """Select and order sources by deterministic relevance within ``max_chars``.

    Returns ``(retenues, omises)`` so nothing is ever dropped silently.
    """
    if not isinstance(max_chars, int) or max_chars < 0:
        raise ValueError('Invalid source budget')
    if not sources:
        return {}, []
    mots = _mots(demande)
    chemins_mentions = {
        m.lower() for m in re.findall(
            r'[\w./-]+\.(?:py|md|rst|txt|json|toml|ya?ml|ini|ps1|js|ts|tsx|jsx)',
            demande or '', re.I)
    }

    def score(item):
        nom, texte = item
        base = nom.rsplit('/', 1)[-1].rsplit(':', 1)[-1]
        bas = nom.lower()
        mention = 1 if any(m in bas for m in chemins_mentions) else 0
        est_regle = 1 if base in regles else 0
        texte_mots = _mots(nom + ' ' + texte[:4000])
        recoup = len(mots & texte_mots)
        return (mention, est_regle, recoup, -_score(nom.split(':', 1)[-1]))

    classees = sorted(sources.items(), key=score, reverse=True)
    retenues, omises, reste = {}, [], max_chars
    part_max = max(600, int(max_chars * PART_FIRST)) if max_chars >= 1200 else max_chars
    for nom, texte in classees:
        if reste < MIN_EXTRAIT and len(texte) > reste:
            omises.append(f'{nom}: différé (budget contexte local épuisé)')
            continue
        cible = min(len(texte), part_max, reste)
        if cible <= 0:
            omises.append(f'{nom}: différé (budget contexte local épuisé)')
            continue
        if len(texte) <= cible:
            retenues[nom] = texte
            reste -= len(texte)
        else:
            compact = utile_a(demande, texte, texte_entier=cible,
                              part_utile=max(400, cible - 180), max_titres=min(180, max(0, cible // 8)))
            if len(compact) > cible:
                compact = compact[:cible]
            if not compact.strip():
                omises.append(f'{nom}: différé (budget contexte local épuisé)')
                continue
            retenues[nom] = compact
            reste -= len(compact)
            omises.append(f'{nom}: partiel ({len(compact)} sur {len(texte)} car. retenus pour budget contexte local)')
    return retenues, omises



# Only explicitly named programming sources, not a second project/document inventory.
CODE_SUFFIXES = frozenset({'.py', '.js', '.ts', '.jsx', '.tsx', '.java', '.kt', '.cs', '.rs', '.go',
                           '.c', '.cc', '.cpp', '.h', '.hpp', '.ps1', '.sh'})
_CODE_ASIDE = ASIDE | {'.git', '.github', '.local', '.venv', 'secrets', 'credentials', 'quarantaine',
                       'telemetrie', 'telemetry', 'security', 'private'}
_CODE_SECRET = re.compile(r'(?:^|[_.-])(?:secret|credentials?|password|private[_-]?key|token)(?:[_.-]|$)', re.I)


def collect_named_code_sources(root, revision, paths, *, max_chars):
    """Exact committed code expressly named by the user, outside documentary reuse.

    Give only whole safe sources or an explicit absence. A code excerpt cannot
    establish that a defect or its test has been inspected in full.
    """
    from framing import _redact_text

    if type(max_chars) is not int or not 0 <= max_chars <= 30000:
        raise ValueError('Invalid source budget')
    if not re.fullmatch(r'[0-9a-f]{40}(?:[0-9a-f]{24})?', revision):
        raise ValueError('Invalid source revision')
    requested = list(dict.fromkeys(paths))
    entries = {}
    for record in _arbre(str(root), revision).split(b'\0'):
        if not record:
            continue
        meta, raw_path = record.split(b'\t', 1)
        chemin = raw_path.decode('utf-8', 'surrogateescape')
        if chemin in requested:
            entries[chemin] = meta.decode('ascii').split()
    sources, missing, restant = {}, [], max_chars
    for chemin in requested:
        p = PurePosixPath(chemin)
        if (p.is_absolute() or str(p) != chemin or not p.parts or ':' in chemin or '\\' in chemin
                or '..' in p.parts or p.suffix.lower() not in CODE_SUFFIXES
                or set(part.lower() for part in p.parts[:-1]) & _CODE_ASIDE
                or any(part.lower().startswith('.env') or _CODE_SECRET.search(part) for part in p.parts)
                or any(0xDC80 <= ord(c) <= 0xDCFF for c in chemin)):
            missing.append(chemin + ': source explicite non admissible')
            continue
        entry = entries.get(chemin)
        if not entry or len(entry) != 4 or entry[0] not in ('100644', '100755') or entry[1] != 'blob' or not entry[3].isdigit():
            missing.append(chemin + ': source explicite indisponible dans la revision')
            continue
        oid, taille = entry[2], int(entry[3])
        if taille > restant:
            missing.append(chemin + ': source explicite hors budget (contenu non transmis)')
            continue
        try:
            data = _git(root, 'cat-file', 'blob', oid).stdout
        except (OSError, ValueError, subprocess.SubprocessError):
            missing.append(chemin + ': source explicite indisponible localement')
            continue
        try:
            texte = data.decode('utf-8')
        except UnicodeDecodeError:
            texte = ''
        if len(data) != taille or not texte.strip() or b'\0' in data:
            missing.append(chemin + ': source explicite illisible')
            continue
        if _redact_text(texte) != texte:
            missing.append(chemin + ': source explicite contenant des informations masquees')
            continue
        sources[revision + ':' + chemin] = texte
        restant -= taille
    return {'sources': sources, 'missing': missing, 'budget_reste': restant}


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
    etat = _etat_sources(revision, documents, precedents)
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
        manifeste[chemin] = manifeste_document(oid, morceaux)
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


# States a tracking table writes in full. Anything else is left to a reading that the user confirms.
STATUT = re.compile(r'^(?:[ée]tats?|statuts?|status|state|avancement)\b', re.I)
ECRITS = (('acquis', r'(?:qualifi|termin|réalis|valid)[ée]e?s?|faite?|faits|done|closed'), ('en cours', r'en cours|in progress'),
          ('à tester', r'à (?:tester|vérifier)'), ('ouvert', r'à (?:faire|réaliser)|to ?do'),
          ('bloqué', r'bloquée?s?|blocked'), ('suspendu', r'suspendue?s?|reportée?s?'))
# Beside a word that says « done », any of these makes the cell more than a state: it is not read alone.
NUANCE = re.compile(r'\b(?:partiel\w*|partly|sauf|hors|réserves?|non|pas|sans|reste\w*|attente|manqu\w*|mais|simul\w*|à \w+er)\b', re.I)
CITE = re.compile(r'^([\w./-]+\.\w+)(?::(\d+))?$')


def _rangees(texte):
    """{line number: (kind, name, state cell or None, whole line)} for table rows and check boxes."""
    lignes, sortie, tete, dans_code = texte.splitlines(), {}, None, False
    for n, ligne in enumerate(lignes, 1):
        nue = ligne.strip()
        if nue.startswith(('```', '~~~')):
            dans_code = not dans_code
        if dans_code or not nue.startswith('|'):
            tete = None
            case = None if dans_code else re.match(r'^(?:[-*+]|\d+[.)])\s+\[([ xX])\]\s+(.+)', nue)
            if case:
                sortie[n] = ('case', case[2].strip(), 'fait' if case[1] != ' ' else 'à faire', nue)
            continue
        cellules = [c.strip() for c in nue.strip('|').split('|')]
        if not set(nue) - set('|-: '):
            continue
        if tete is None:
            tete = tuple(cellules)
            continue
        colonne = next((k for k, c in enumerate(tete) if STATUT.match(c.strip('*_` '))), None)
        etat = cellules[colonne] if colonne is not None and colonne < len(cellules) else None
        sortie[n] = (tete, cellules[0].strip('*_` '), etat, nue)
    return sortie


def etat_ecrit(cellule):
    """The state a cell states by itself, or None: never a guess from a sentence."""
    nue = re.sub(r'[*_`]', '', cellule or '').strip()
    for etat, mots in ECRITS:
        if re.match(rf'(?:{mots})(?!\w)', nue, re.I):
            return None if etat == 'acquis' and NUANCE.search(nue) else etat
    return None


def relire_etats(root, citations):
    """{id: {'etat', 'dit'}} for the elements whose cited document says something else now. Git and text only, no AI.

    ``citations``: (id, text, sources, UTC date of the reading, state unknown). Each source is compared with the version of
    the project at that date; a table row is followed by its first cell, a check box by its words."""
    revision, documents = inventaire(root)
    bases, tables, trouves = {}, {}, {}

    def rangees(oid):
        if oid not in tables:
            texte = blobs(root, [oid])[oid].decode('utf-8', 'replace')
            tables[oid] = (_rangees(texte), texte.splitlines())
        return tables[oid]

    for ident, texte, sources, date, muet in citations:
        if date not in bases:
            base = _git(root, 'rev-list', '-1', f'--before={date} +0000', revision).stdout.decode('ascii').strip()
            bases[date] = {} if not base else {
                r.split(b'\t', 1)[1].decode('utf-8', 'replace'): r.split()[2].decode('ascii')
                for r in _arbre(str(root), base).split(b'\0') if r}
        lus, perimes = [], []
        for source in sources:
            cite = CITE.match(source)
            avant = cite and bases[date].get(cite[1])
            if not avant:
                continue              # nothing to compare with: nothing is concluded
            chemin, ligne = cite[1], int(cite[2] or 0)
            apres = documents.get(chemin, ('', 0))[0]
            if not ligne:
                if apres != avant:
                    perimes.append(chemin)
                continue
            vieilles, brut = rangees(avant)
            ancienne = brut[ligne - 1].strip() if 0 < ligne <= len(brut) else ''
            if not ancienne:
                continue
            nouvelles, brut = rangees(apres) if apres else ({}, [])
            change = apres != avant and ancienne not in {x.strip() for x in brut}
            if not change and not muet:
                continue
            rangee = vieilles.get(ligne)
            nom = rangee and rangee[1]
            suivies = [(n, r) for n, r in nouvelles.items() if rangee and r[0] == rangee[0] and r[1] == nom]
            # The row must be about this element: a line that moved could otherwise lend it another one's state.
            connue = nom and re.search(rf'(?<!\w){re.escape(nom)}(?!\w)', texte, re.I)
            etat = etat_ecrit(suivies[0][1][2]) if connue and len(suivies) == 1 else None
            if etat:
                lus.append((etat, f'{chemin}:{suivies[0][0]}', ' '.join(re.sub(r'[*_`]', '', suivies[0][1][2]).split())[:240]))
            elif change:
                perimes.append(source)
        if lus and len({e for e, _, _ in lus}) == 1 and not perimes:
            trouves[ident] = {'etat': lus[0][0], 'dit': f'{lus[0][2]} ({lus[0][1]})'}
        elif lus or perimes:
            ou = list(dict.fromkeys(perimes or [s for _, s, _ in lus]))
            trouves[ident] = {'etat': None, 'dit': 'Modifié depuis la dernière lecture, sans état écrit clairement : ' + ', '.join(ou[:5])
                              + (f' et {len(ou) - 5} autres' if len(ou) > 5 else '') + '. Le dernier état connu est gardé.'}
    return trouves
