"""Persistent catalogue of public tools, in its own SQLite storage.

The coordinator store stays authoritative for projects and missions: this
catalogue keeps only ``project_id`` references, never a copy of their names or
other business data, and never opens or migrates the coordinator database.

No network access, no download and no installation happen here. A tool row is
only what a human or a later collector has written; unknown characteristics
stay NULL instead of being guessed.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

CRITERES = ('utilite', 'compatibilite', 'licence', 'cout', 'maintenance', 'securite')
STATUTS = ('candidat', 'evalue', 'valide', 'rejete')
CHAMPS = ('nom', 'url', 'categorie', 'usage', 'licence', 'version_observee',
          'version_installee', 'date_verification', 'activite',
          'compatible_windows', 'couts', 'statut', 'justification')
DOCUMENTE = Path(__file__).resolve().parents[2] / 'docs' / 'VEILLE_OUTILS.md'


def maintenant() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def url_canonique(url: str) -> str:
    """Canonical form used for de-duplication: lower scheme/host, no fragment."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError('Tool URL required')
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in ('http', 'https') or not parts.hostname:
        raise ValueError('Tool URL must be http(s)')
    if parts.username or parts.password:
        raise ValueError('Credentials are not allowed in a tool URL')
    scheme = parts.scheme.lower()
    hote = parts.hostname.lower()
    port = parts.port
    chemin = parts.path.rstrip('/')
    if hote in ('github.com', 'www.github.com'):
        # GitHub ne distingue ni la casse, ni www, ni http pour un dépôt.
        hote, scheme, port = 'github.com', 'https', None
        chemin = chemin.lower()
    defaut = 80 if scheme == 'http' else 443
    netloc = hote + (f':{port}' if port and port != defaut else '')
    return urlunsplit((scheme, netloc, chemin, parts.query, ''))


def verificateur_projets(store):
    """Read-only project-id check against the existing coordinator Store.

    The store keeps the business data; the catalogue only references its ids,
    so its ``projects`` table is queried without importing or modifying
    ``coordinator.py``.
    """
    def existe(project_id):
        db = sqlite3.connect(store.path, timeout=10)
        try:
            return db.execute('SELECT 1 FROM projects WHERE id=?',
                              (project_id,)).fetchone() is not None
        finally:
            db.close()
    return existe


def _texte(valeur, nom, obligatoire=False):
    if valeur is None and not obligatoire:
        return None
    if not isinstance(valeur, str) or not valeur.strip():
        raise ValueError(f'Invalid {nom}')
    return valeur.strip()


class Catalogue:
    """CRUD, de-duplication, project links and evaluations for public tools."""

    VERSION = 3

    def __init__(self, path):
        self.path = path
        with self.transaction() as db:
            db.execute('BEGIN IMMEDIATE')
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version > self.VERSION:
                raise ValueError('Unsupported catalogue schema version')
            db.execute("""CREATE TABLE IF NOT EXISTS tools(
                id TEXT PRIMARY KEY,
                nom TEXT NOT NULL,
                url_canonique TEXT NOT NULL UNIQUE,
                categorie TEXT,
                usage TEXT,
                licence TEXT,
                version_observee TEXT,
                version_installee TEXT,
                date_verification TEXT,
                activite TEXT,
                compatible_windows INTEGER CHECK (compatible_windows IN (0, 1) OR compatible_windows IS NULL),
                couts TEXT,
                statut TEXT NOT NULL DEFAULT 'candidat'
                    CHECK (statut IN ('candidat', 'evalue', 'valide', 'rejete')),
                justification TEXT,
                cree_le TEXT NOT NULL,
                maj_le TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS tool_projects(
                tool_id TEXT NOT NULL REFERENCES tools(id) ON DELETE CASCADE,
                project_id TEXT NOT NULL,
                PRIMARY KEY(tool_id, project_id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS evaluations(
                tool_id TEXT NOT NULL REFERENCES tools(id) ON DELETE CASCADE,
                critere TEXT NOT NULL CHECK (critere IN
                    ('utilite', 'compatibilite', 'licence', 'cout', 'maintenance', 'securite')),
                note INTEGER CHECK (note IS NULL OR note BETWEEN 1 AND 5),
                justification TEXT,
                date TEXT NOT NULL,
                PRIMARY KEY(tool_id, critere))""")
            if version < 1:
                db.execute('PRAGMA user_version=1')
            if version < 2:
                # Cache HTTP, journal des changements et historique des
                # collectes : mêmes données que le catalogue, aucun doublon.
                db.execute("""CREATE TABLE IF NOT EXISTS veille_cache(
                    url TEXT PRIMARY KEY, etag TEXT, statut INTEGER, corps TEXT,
                    fetched_at TEXT NOT NULL)""")
                db.execute("""CREATE TABLE IF NOT EXISTS veille_journal(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, tool_id TEXT,
                    champ TEXT NOT NULL, ancienne TEXT, nouvelle TEXT,
                    source_url TEXT, date TEXT NOT NULL)""")
                db.execute("""CREATE TABLE IF NOT EXISTS veille_collectes(
                    id TEXT PRIMARY KEY, date TEXT NOT NULL, resume TEXT NOT NULL)""")
                db.execute('PRAGMA user_version=2')
            if version < 3:
                # Les décisions historiques de tools restent globales ; les liens seuls ne donnent aucun droit.
                db.execute("ALTER TABLE tool_projects ADD COLUMN decision TEXT CHECK (decision IN ('candidat','valide','rejete'))")
                db.execute("ALTER TABLE tool_projects ADD COLUMN justification TEXT")
                db.execute("ALTER TABLE tool_projects ADD COLUMN date_decision TEXT")
                db.execute('PRAGMA user_version=3')

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('PRAGMA journal_mode=WAL')
            with db:
                yield db
        finally:
            db.close()

    # ------------------------------------------------------------------ tools

    def ajouter(self, nom, url, **champs):
        """Insert a tool, or complete the existing one with the same URL.

        De-duplication is by canonical URL. An existing non-empty value is
        never overwritten: verified data is not replaced by a later guess.
        """
        nom = _texte(nom, 'tool name', obligatoire=True)
        canonique = url_canonique(url)
        champs = self._valider_champs(champs)
        champs.pop('url_canonique', None)      # l'URL est déjà fixée par `canonique`
        champs.setdefault('statut', 'candidat')
        if (champs['statut'] in ('valide', 'rejete')
                and not (champs.get('justification') or '').strip()):
            raise ValueError('A justification is required for validated or rejected tools')

        def fusionner(db, ident):
            for cle, valeur in champs.items():
                if valeur is not None:
                    db.execute(f'UPDATE tools SET {cle}=COALESCE({cle}, ?) WHERE id=?',
                               (valeur, ident))
            db.execute('UPDATE tools SET maj_le=? WHERE id=?', (maintenant(), ident))
            return ident

        with self.transaction() as db:
            # Verrou d'écriture dès la lecture : deux ajouts du même outil ne
            # peuvent pas se croire tous deux absents.
            db.execute('BEGIN IMMEDIATE')
            existants = self._trouver_urls(db, canonique)
            if len(existants) > 1:
                # Ne jamais choisir ni fusionner une ligne historique en silence.
                raise ValueError('Several tools share this normalized URL: '
                                 + ', '.join(existants) + '; decide explicitly')
            if existants:
                return fusionner(db, existants[0])
            ident = str(uuid4())
            date = maintenant()
            try:
                db.execute(
                    'INSERT INTO tools(id,nom,url_canonique,categorie,usage,licence,'
                    'version_observee,version_installee,date_verification,activite,'
                    'compatible_windows,couts,statut,justification,cree_le,maj_le) '
                    'VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (ident, nom, canonique, champs.get('categorie'), champs.get('usage'),
                     champs.get('licence'), champs.get('version_observee'),
                     champs.get('version_installee'), champs.get('date_verification'),
                     champs.get('activite'), champs.get('compatible_windows'),
                     champs.get('couts'), champs['statut'], champs.get('justification'),
                     date, date))
            except sqlite3.IntegrityError:
                row = db.execute('SELECT id FROM tools WHERE url_canonique=?',
                                 (canonique,)).fetchone()
                if row is None:
                    raise
                return fusionner(db, row[0])
            return ident

    def modifier(self, tool_id, **champs):
        """Update provided fields only; unknown or invalid values are refused.

        A decision status (``valide`` or ``rejete``) must come with its own
        justification in the same call, so a new decision never reuses an old one.
        """
        champs = self._valider_champs(champs)
        if not champs:
            raise ValueError('Nothing to update')
        with self.transaction() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT statut, justification FROM tools WHERE id=?',
                             (tool_id,)).fetchone()
            if row is None:
                raise ValueError('Unknown tool')
            if ('statut' in champs and champs['statut'] in ('valide', 'rejete')
                    and not (champs.get('justification') or '').strip()):
                raise ValueError('A justification is required for validated or rejected tools')
            statut_apres = champs.get('statut', row[0])
            justification_apres = (champs['justification'] if 'justification' in champs
                                   else row[1])
            if (statut_apres in ('valide', 'rejete')
                    and not (justification_apres or '').strip()):
                raise ValueError('Justification cannot be removed while the tool '
                                 'is validated or rejected')
            assignments = ', '.join(f'{cle}=?' for cle in champs)
            try:
                db.execute(f'UPDATE tools SET {assignments}, maj_le=? WHERE id=?',
                           (*champs.values(), maintenant(), tool_id))
            except sqlite3.IntegrityError:
                raise ValueError('Tool URL already in catalogue') from None

    def outil(self, tool_id):
        with self.transaction() as db:
            db.row_factory = sqlite3.Row
            row = db.execute('SELECT * FROM tools WHERE id=?', (tool_id,)).fetchone()
        return None if row is None else dict(row)

    def _trouver_urls(self, db, canonique):
        """Tous les outils dont l'URL normalisée est la même (lignes anciennes comprises)."""
        trouves = [r[0] for r in db.execute(
            'SELECT id FROM tools WHERE url_canonique=?', (canonique,))]
        connus = set(trouves)
        for ident, stockee in db.execute('SELECT id, url_canonique FROM tools'):
            if ident in connus:
                continue
            try:
                if url_canonique(stockee) == canonique:
                    trouves.append(ident)
                    connus.add(ident)
            except ValueError:
                continue
        return trouves

    def outil_par_url(self, url):
        canonique = url_canonique(url)
        with self.transaction() as db:
            identifiants = self._trouver_urls(db, canonique)
        if len(identifiants) > 1:
            raise ValueError('Several tools share this normalized URL: '
                             + ', '.join(identifiants) + '; decide explicitly')
        return None if not identifiants else self.outil(identifiants[0])

    def lister(self, statut=None, categorie=None, projet=None):
        if statut is not None and statut not in STATUTS:
            raise ValueError('Invalid status')
        query = 'SELECT t.* FROM tools t'
        params = []
        if projet is not None:
            query += ' JOIN tool_projects p ON p.tool_id=t.id AND p.project_id=?'
            params.append(_texte(projet, 'project id', obligatoire=True))
        where = []
        if statut is not None:
            where.append('t.statut=?')
            params.append(statut)
        if categorie is not None:
            where.append('t.categorie=?')
            params.append(_texte(categorie, 'category', obligatoire=True))
        if where:
            query += ' WHERE ' + ' AND '.join(where)
        query += ' ORDER BY t.nom COLLATE NOCASE, t.id'
        with self.transaction() as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute(query, params)]

    def _valider_champs(self, champs):
        inconnus = set(champs) - set(CHAMPS)
        if inconnus:
            raise ValueError('Unknown tool fields: ' + ', '.join(sorted(inconnus)))
        out = {}
        for cle, valeur in champs.items():
            if cle == 'url':
                if valeur is not None:
                    out['url_canonique'] = url_canonique(valeur)
            elif cle in ('nom',):
                out[cle] = _texte(valeur, cle, obligatoire=True)
            elif cle == 'statut':
                if valeur is None:
                    continue
                if valeur not in STATUTS:
                    raise ValueError('Invalid status')
                out[cle] = valeur
            elif cle == 'compatible_windows':
                if valeur not in (None, True, False, 0, 1):
                    raise ValueError('compatible_windows is a boolean')
                out[cle] = None if valeur is None else int(bool(valeur))
            else:
                out[cle] = _texte(valeur, cle)
        return out

    # --------------------------------------------------------------- projects

    def associer(self, tool_id, project_id, verifier=None):
        """Link a tool to a project id; ``verifier`` can check it against the Store."""
        project_id = _texte(project_id, 'project id', obligatoire=True)
        if verifier is not None and not verifier(project_id):
            raise ValueError('Unknown project')
        with self.transaction() as db:
            if db.execute('SELECT 1 FROM tools WHERE id=?', (tool_id,)).fetchone() is None:
                raise ValueError('Unknown tool')
            db.execute('INSERT OR IGNORE INTO tool_projects(tool_id,project_id) VALUES(?,?)',
                       (tool_id, project_id))

    def decider_projet(self, tool_id, project_id, decision, justification):
        """Une décision locale, sans toucher au statut global."""
        project_id = _texte(project_id, 'project id', obligatoire=True)
        justification = _texte(justification, 'justification', obligatoire=True)
        if decision not in ('candidat', 'valide', 'rejete'):
            raise ValueError('Invalid decision')
        with self.transaction() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT statut FROM tools WHERE id=?', (tool_id,)).fetchone()
            if row is None:
                raise ValueError('Unknown tool')
            if row[0] == 'rejete' and decision == 'valide':
                raise ValueError('Le refus global reste prioritaire ; il doit être réexaminé explicitement.')
            db.execute('INSERT INTO tool_projects(tool_id,project_id,decision,justification,date_decision) '
                       'VALUES(?,?,?,?,?) ON CONFLICT(tool_id,project_id) DO UPDATE SET '
                       'decision=excluded.decision, justification=excluded.justification, date_decision=excluded.date_decision',
                       (tool_id, project_id, decision, justification, maintenant()))

    def decisions(self, project_id=None, *, linked_only=False, limit=None):
        """Refus global > décision locale explicite > décision globale.

        Candidat local suspend une autorisation globale jusqu'à un nouveau choix local.
        """
        with self.transaction() as db:
            db.row_factory = sqlite3.Row
            query = ('SELECT t.*,p.decision AS decision_projet,p.justification AS raison_projet,'
                     'p.project_id AS projet_lie FROM tools t LEFT JOIN tool_projects p '
                     'ON p.tool_id=t.id AND p.project_id=?')
            if linked_only:
                query += ' WHERE p.project_id IS NOT NULL'
            query += ' ORDER BY t.nom COLLATE NOCASE,t.id'
            args = [project_id]
            if limit is not None:
                query += ' LIMIT ?'
                args.append(limit)
            result = []
            for row in db.execute(query, args):
                r = dict(row)
                r['decision_globale'], r['raison_globale'] = r['statut'], r['justification']
                local = r['decision_projet']
                if r['statut'] == 'rejete' or local is None:
                    r['portee_decision'] = 'globale' if r['statut'] in ('valide','rejete') else 'aucune'
                else:
                    r['statut'], r['justification'], r['portee_decision'] = local, r['raison_projet'], 'projet'
                result.append(r)
            return result

    def dissocier(self, tool_id, project_id):
        with self.transaction() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT decision FROM tool_projects WHERE tool_id=? AND project_id=?', (tool_id, project_id)).fetchone()
            if row and row[0] is not None:
                raise ValueError('Une décision explicite doit rester enregistrée.')
            db.execute('DELETE FROM tool_projects WHERE tool_id=? AND project_id=?',
                       (tool_id, project_id))

    def projets(self, tool_id):
        with self.transaction() as db:
            return [r[0] for r in db.execute(
                'SELECT project_id FROM tool_projects WHERE tool_id=? ORDER BY project_id',
                (tool_id,))]

    def outils_projet(self, project_id):
        return self.lister(projet=project_id)

    # ------------------------------------------------------------ evaluations

    def evaluer(self, tool_id, critere, note=None, justification=None):
        """Record one criterion; a candidate becomes 'evalue' after its first note."""
        if critere not in CRITERES:
            raise ValueError('Unknown criterion')
        if note is not None and (not isinstance(note, int) or isinstance(note, bool)
                                 or not 1 <= note <= 5):
            raise ValueError('A note is an integer from 1 to 5')
        justification = _texte(justification, 'justification')
        with self.transaction() as db:
            if db.execute('SELECT 1 FROM tools WHERE id=?', (tool_id,)).fetchone() is None:
                raise ValueError('Unknown tool')
            db.execute('INSERT INTO evaluations(tool_id,critere,note,justification,date) '
                       'VALUES(?,?,?,?,?) ON CONFLICT(tool_id,critere) DO UPDATE SET '
                       'note=excluded.note, justification=excluded.justification, date=excluded.date',
                       (tool_id, critere, note, justification, maintenant()))
            db.execute("UPDATE tools SET statut='evalue', maj_le=? WHERE id=? AND statut='candidat'",
                       (maintenant(), tool_id))

    def evaluations(self, tool_id):
        with self.transaction() as db:
            db.row_factory = sqlite3.Row
            rows = db.execute('SELECT critere,note,justification,date FROM evaluations '
                              'WHERE tool_id=? ORDER BY critere', (tool_id,))
            return {row['critere']: dict(row) for row in rows}

    def resume_evaluation(self, tool_id):
        """Known notes and their plain mean; no invented weighting."""
        evals = self.evaluations(tool_id)
        notes = [row['note'] for row in evals.values() if row['note'] is not None]
        return {'criteres_connus': len(notes),
                'moyenne': round(sum(notes) / len(notes), 2) if notes else None,
                # Une ligne évaluée sans note reste un critère manquant.
                'manquants': [c for c in CRITERES
                              if (evals.get(c) or {}).get('note') is None],
                'evaluations': evals}

    # ------------------------------------------------------- documented seeds

    # ------------------------------------------------------------------ veille

    def cache_lire(self, url):
        with self.transaction() as db:
            db.row_factory = sqlite3.Row
            row = db.execute('SELECT * FROM veille_cache WHERE url=?', (url,)).fetchone()
        return None if row is None else dict(row)

    def cache_ecrire(self, url, etag, statut, corps, date=None):
        with self.transaction() as db:
            db.execute('INSERT INTO veille_cache(url,etag,statut,corps,fetched_at) '
                       'VALUES(?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET '
                       'etag=excluded.etag, statut=excluded.statut, corps=excluded.corps, '
                       'fetched_at=excluded.fetched_at',
                       (url, etag, statut, corps, date or maintenant()))

    def journaliser(self, tool_id, champ, ancienne, nouvelle, source_url=None):
        with self.transaction() as db:
            db.execute('INSERT INTO veille_journal(tool_id,champ,ancienne,nouvelle,'
                       'source_url,date) VALUES(?,?,?,?,?,?)',
                       (tool_id, champ, ancienne, nouvelle, source_url, maintenant()))

    def historique(self, tool_id):
        with self.transaction() as db:
            db.row_factory = sqlite3.Row
            return [dict(r) for r in db.execute(
                'SELECT * FROM veille_journal WHERE tool_id=? ORDER BY id', (tool_id,))]

    def enregistrer_collecte(self, resume, collecte_id=None):
        """Store one collection with the date it reports (never a second one)."""
        ident = collecte_id or str(uuid4())
        date = (resume.get('date') if isinstance(resume, dict) else None) or maintenant()
        with self.transaction() as db:
            db.execute('INSERT INTO veille_collectes(id,date,resume) VALUES(?,?,?)',
                       (ident, date, json.dumps(resume, ensure_ascii=False)))
        return ident

    def collectes(self):
        with self.transaction() as db:
            db.row_factory = sqlite3.Row
            return [dict(r) for r in db.execute(
                'SELECT * FROM veille_collectes ORDER BY date, id')]

    def derniere_collecte(self):
        rows = self.collectes()
        return None if not rows else {**rows[-1],
                                      'resume': json.loads(rows[-1]['resume'])}

    def importer_documentes(self, chemin=None):
        """Add the candidates documented in VEILLE_OUTILS.md, with their shown data only.

        Only name, URL and usage are written. Licence, version, category,
        compatibility and costs stay NULL: the document says nothing verified.
        """
        chemin = Path(chemin) if chemin is not None else DOCUMENTE
        if not chemin.exists():
            raise FileNotFoundError(f'Documented catalogue not found: {chemin}')
        lus, ajoutes, deja = 0, 0, 0
        for ligne in chemin.read_text(encoding='utf-8').splitlines():
            cellules = [c.strip() for c in ligne.strip().strip('|').split('|')]
            if len(cellules) != 3 or not cellules[1].startswith('http'):
                continue
            nom, url, usage = cellules
            lus += 1
            avant = self.outil_par_url(url)
            self.ajouter(nom, url, usage=usage)
            if avant is None:
                ajoutes += 1
            else:
                deja += 1
        return {'lus': lus, 'ajoutes': ajoutes, 'deja': deja}
