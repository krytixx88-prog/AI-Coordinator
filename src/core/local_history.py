"""Private Git history for a folder that does not use Git; nothing is written in the folder.

Every engine keeps working through Git. For such a project the history lives in the
application's data, and the current state is recorded before each analysis.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import time
from contextlib import closing, contextmanager
from functools import lru_cache
from pathlib import Path

HOME = Path.home() / '.ai-coordinator' / 'historiques'
BRANCH = 'principal'
# Settings of a repository that would start a program: refused on every call, whatever its files say.
SAFE_GIT = ('-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=' + os.devnull, '-c', 'protocol.ext.allow=never',
            '-c', 'submodule.recurse=false')
MAX_FILE = 20_000_000
EXCLUDED = ('__pycache__/', '*.py[co]', '.pytest_cache/', '.mypy_cache/', '.ruff_cache/', '.tox/', 'node_modules/',
            '.venv/', 'venv/', 'DerivedDataCache/', 'Intermediate/', 'Binaries/', 'htmlcov/', '.coverage',
            '.env', '.env.*', '*.pem', '*.key', '*.pfx', '*.p12', '*.kdbx', 'id_rsa*', 'id_ed25519*',
            'credentials.json', 'secrets.json', 'Thumbs.db', 'desktop.ini', '~$*')


def folder(root):
    name = os.path.normcase(str(Path(root).resolve()))
    return HOME / hashlib.sha256(name.encode('utf-8', 'surrogatepass')).hexdigest()[:24]


def active(root):
    """The project's own Git always wins, including when it is created later."""
    return not (Path(root) / '.git').exists() and (folder(root) / 'HEAD').is_file()


def prefix(root):
    """Git arguments that select the right history for this folder."""
    if active(root):
        return ['-C', str(root), '--git-dir', str(folder(root)), '--work-tree', str(root), *SAFE_GIT]
    return ['-C', str(root), *SAFE_GIT, *_without_filters(root)]


# What a project may ask Git to start. Git obeys on a mere reading; a project from elsewhere must not decide.
_FILTER = re.compile(r'filter\.(.+)\.(?:clean|smudge|process)', re.I | re.S)
_DIAL = re.compile(r'core\.(?:sshcommand|gitproxy|askpass)|credential\.(?:.+\.)?helper'
                   r'|remote\..+\.(?:uploadpack|receivepack|vcs)', re.I | re.S)
# Well-known tools, called by their bare name, with plain arguments: ordinary projects need them.
_KNOWN = re.compile(r"""git-(?:lfs|crypt)(?:\ [\w%.=-]+)*
    |ssh(?:\ -i\ (?:"[^"$`\\]+"|'[^']+'|[\w./:~-]+)|\ -o\ ?IdentitiesOnly=(?:yes|no))*
    |(?:manager|manager-core|store|cache|wincred|osxkeychain)?|!gh\ auth\ git-credential""", re.X)


def _settings(root):
    """{setting: value} written by the project itself, not by the user of this PC; starts nothing."""
    done = subprocess.run(['git', '-C', str(root), 'config', '--includes', '--show-scope', '-z', '--list'], capture_output=True,
                          timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    parts = done.stdout.decode('utf-8', 'surrogateescape').split('\0')
    return [tuple(line.partition('\n')[::2]) for scope, line in zip(parts[::2], parts[1::2]) if scope in ('local', 'worktree')]


def _foreign(root, kind):
    return [(key, value) for key, value in _settings(root) if kind.fullmatch(key) and not _KNOWN.fullmatch(value.strip())]


@lru_cache(maxsize=64)
def _filters(root, _text):
    names = dict.fromkeys(_FILTER.fullmatch(key)[1] for key, _ in _foreign(root, _FILTER))
    if any('=' in name for name in names):      # Git could not be told to ignore it
        raise ValueError('Réglage Git anormal dans ce projet : un filtre porte un nom interdit. Rien n’a été lancé.')
    return tuple(part for name in names for key, value in (('clean', ''), ('smudge', ''), ('process', ''), ('required', 'false'))
                 for part in ('-c', f'filter.{name}.{key}={value}'))


def _without_filters(root):
    """Options that switch off the project's own filters. Read again whenever its settings change."""
    dot = Path(root) / '.git'
    try:
        text = (dot / 'config').read_bytes().lower() if dot.is_dir() else None
    except OSError:
        return ()
    if text is not None and b'include' not in text and b'worktreeconfig' not in text:
        return _filters(str(root), text) if b'filter' in text else ()
    return _filters.__wrapped__(str(root), text)     # part of the settings is in another file


def programs(root):
    """Settings by which this project would start programs, and that the application ignores."""
    if active(root):
        return []
    settings = _settings(root)
    watch = [(k, v) for k, v in settings if k.lower() == 'core.fsmonitor'
             and v.strip().lower() not in ('', 'true', 'false', 'yes', 'no', 'on', 'off', '0', '1')]
    foreign = [(k, v) for k, v in settings if _FILTER.fullmatch(k) and not _KNOWN.fullmatch(v.strip())]
    return list(dict.fromkeys(key for key, _ in [*watch, *foreign]))


def dials(root):
    """True when the project imposes its own program to reach its remote."""
    return bool(_foreign(root, _DIAL))


def source(root):
    """Where a copy can be cloned from."""
    return str(folder(root)) if active(root) else str(root)


def _git(root, *args, stdin=None):
    try:
        done = subprocess.run(
            ['git', *prefix(root), '-c', 'user.name=AI Coordinator',
             '-c', 'user.email=ai-coordinator@localhost', '-c', 'commit.gpgsign=false', *args],
            input=stdin, capture_output=True, timeout=600,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except (OSError, subprocess.SubprocessError):
        raise ValueError('Historique local impossible : Git est absent ou ne répond pas.') from None
    if done.returncode:
        raise ValueError('Historique local impossible : ' + done.stderr.decode('utf-8', 'replace').strip()[-300:])
    return done.stdout.decode('utf-8', 'surrogateescape')


def versioned(root):
    """True when the folder itself has a history; a larger repository around it does not count."""
    if active(root):
        return True
    done = subprocess.run(['git', *prefix(root), 'rev-parse', '--verify', 'HEAD'], capture_output=True,
                          timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if done.returncode:
        return False
    inside = subprocess.run(['git', *prefix(root), 'rev-parse', '--show-prefix'], capture_output=True,
                            timeout=30, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return inside.returncode == 0 and not inside.stdout.strip()


def enable(root):
    """Create the private history, with the user's agreement. The folder is not changed."""
    root = Path(root).resolve(strict=True)
    if (root / '.git').exists():
        raise ValueError('Ce projet utilise déjà Git : faites-y un premier enregistrement (commit).')
    target = folder(root)
    if not (target / 'HEAD').is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        done = subprocess.run(['git', 'init', '--quiet', '--bare', '-b', BRANCH, str(target)], capture_output=True,
                              timeout=60, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if done.returncode:
            raise ValueError('Création de l’historique local impossible.')
        for key, value in (('core.bare', 'false'), ('core.worktree', str(root)), ('core.autocrlf', 'false'),
                           ('core.longpaths', 'true')):
            _git(root, 'config', key, value)
        (target / 'info').mkdir(exist_ok=True)
        (target / 'info' / 'exclude').write_text('\n'.join(EXCLUDED) + '\n', encoding='utf-8')


def left_out(root):
    """Everything set aside so far: other Git projects and very large files."""
    try:
        lines = (folder(root) / 'info' / 'set-aside').read_text(encoding='utf-8', errors='surrogateescape').splitlines()
    except OSError:
        return []
    return [name for name in dict.fromkeys(lines) if (Path(root) / name).exists()]


def _exclude(root, names):
    with open(folder(root) / 'info' / 'exclude', 'a', encoding='utf-8', errors='surrogateescape') as out:
        for name in names:
            out.write('/' + ''.join('\\' + c if c in '\\*?[]!# ' else c for c in name) + '\n')


def record(root):
    """Save the folder's current state; returns what was left out because of its size or nature."""
    root, left = Path(root).resolve(), []
    names = [n for n in _git(root, 'ls-files', '-o', '-m', '-z', '--exclude-standard').split('\0') if n]
    # A Python environment is recognised by its content, whatever its name.
    environments = [n[:-len('pyvenv.cfg')] for n in names if n.endswith('/pyvenv.cfg')]
    _exclude(root, environments)
    for name in names:
        if name.startswith(tuple(environments)):
            continue
        path = root / name
        # A trailing slash is another Git repository; a very large file is a resource, not code.
        if name.endswith('/') or (path.is_file() and path.stat().st_size > MAX_FILE):
            left.append(name.rstrip('/'))
    if left:
        with open(folder(root) / 'info' / 'set-aside', 'a', encoding='utf-8', errors='surrogateescape') as out:
            out.write('\n'.join(left) + '\n')
        _exclude(root, left)
    _git(root, 'add', '-A', '--', '.')
    empty = subprocess.run(['git', *prefix(root), 'rev-parse', '--verify', 'HEAD'], capture_output=True, timeout=30,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).returncode != 0
    if empty or _git(root, 'status', '--porcelain', '--untracked-files=no').strip():
        _git(root, 'commit', '--quiet', '--allow-empty', '-m', 'État du projet')
    return left


def bring(root, branch, join):
    """Run `join`, which writes a delivered branch into the project's files: everything arrives, or nothing does.

    Git writes file by file: one file held by another program left half of the result in the project.
    The caller has checked that no tracked file has a change in progress."""
    root = Path(root)
    fields = _git(root, 'diff', '--name-status', '-z', '--no-renames', f'HEAD...{branch}').split('\0')
    changes = list(zip(fields[1::2], fields[::2]))
    new = [name for name, kind in changes if kind == 'A' and not os.path.lexists(root / name)]
    known = [name for name, kind in changes if kind != 'A']
    held = _held(root, known)
    if held:
        raise ValueError('Fichier du projet ouvert dans un autre logiciel, ou protégé : ' + ', '.join(held[:5])
                         + '. Fermez-le, puis réessayez. Rien n’a été modifié.')
    folders = {f for name in new for f in (root / name).parents if root in f.parents and not f.exists()}
    try:
        join()
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError):
        if not (Path(_git(root, 'rev-parse', '--absolute-git-dir').strip()) / 'MERGE_HEAD').is_file():
            _put_back(root, known, new, folders)
        raise


def _held(root, names):
    """Files that cannot be replaced now; a program that only passes by (antivirus) is given a moment."""
    for wait in (0.2, 0.4, 0):
        held = []
        for name in names:
            try:
                os.rename(root / name, root / name)   # changes nothing, but needs the same right as Git
            except PermissionError:
                held.append(name)
            except OSError:
                pass   # absent, or a name Windows refuses here: Git will say so itself
        if not held or not wait:
            return held
        time.sleep(wait)


def _put_back(root, known, new, folders):
    """After a failed join: the project's files as they were, or the plain truth."""
    left = []
    try:
        listed = '\0'.join(known).encode('utf-8', 'surrogateescape')
        if known and _git(root, 'diff', '--name-only', 'HEAD'):
            _git(root, 'checkout', '--quiet', 'HEAD', '--pathspec-from-file=-', '--pathspec-file-nul', stdin=listed)
    except ValueError:
        left += known
    for name in new:
        try:
            (root / name).unlink(missing_ok=True)
        except OSError:
            left.append(name)
    for path in sorted(folders, key=lambda f: -len(f.parts)):
        try:
            path.rmdir()
        except OSError:
            pass
    if left:
        raise ValueError('L’ajout a échoué et n’a pas pu être annulé entièrement. À vérifier dans le projet avant de '
                         'continuer : ' + ', '.join(left[:5]) + '. La version précédente reste dans l’historique.') from None


def merge(root, branch):
    """Bring a delivered branch into the folder, or change nothing at all."""
    try:
        bring(root, branch, lambda: _git(root, 'merge', '--quiet', '--no-edit', branch))
    except ValueError as exc:
        started = (folder(root) / 'MERGE_HEAD').is_file()
        if not started and not str(exc).startswith('Historique local'):
            raise   # already said in plain words
        try:
            if started:
                _git(root, 'merge', '--abort')
        except ValueError:
            raise ValueError('L’ajout a échoué et n’a pas pu être annulé entièrement : vérifiez le dossier '
                             'avant de continuer.') from None
        raise ValueError(('Vos changements récents touchent les mêmes lignes que la mission. ' if started else
                          'Le résultat n’a pas pu être ajouté. ')
                         + 'Rien n’a été modifié.') from None


def first_pass_repair_episode(run, steps, *, integrated, integration_head, integration_branch,
                              parents, changes, blobs, normal_delivery, adopted, no_reserves,
                              scope_allowed, expected_criteria):
    """Return existing EpisodeStore arguments for a proved first-pass repair, or None.

    This is a pure, fail-closed eligibility check, NOT a proof builder. The
    caller must read the persisted engine trace, establish the exact integration
    event, current Git HEAD/branch/parents, complete diff and test blob IDs under
    its existing locks, read the approved acceptance criteria, and enforce
    normal delivery and protected-scope policy. Never pass an AI claim as one
    of these facts. Overlay evidence was measured
    in the controlled replays; a collection or ordinary green run alone is not it.
    No database is opened here. Persist a returned tuple with once=True only
    after confirmed integration; existing recall performs its own Git check.
    """
    try:
        return _first_pass_repair_episode(run, steps, integrated=integrated,
            integration_head=integration_head, integration_branch=integration_branch,
            parents=parents, changes=changes, blobs=blobs, normal_delivery=normal_delivery,
            adopted=adopted, no_reserves=no_reserves, scope_allowed=scope_allowed,
            expected_criteria=expected_criteria)
    except (AttributeError, KeyError, TypeError, ValueError, ImportError):
        return None


def _first_pass_repair_episode(run, steps, *, integrated, integration_head, integration_branch,
                               parents, changes, blobs, normal_delivery, adopted, no_reserves,
                               scope_allowed, expected_criteria):
    import json
    from check_scope import _replay_command, _replay_counts, _replay_finished, _replay_path

    def sha(value, n=None):
        return (isinstance(value, str) and len(value) in (40, 64)
                and (n is None or len(value) == n) and re.fullmatch(r'[0-9a-f]+', value))

    if not (integrated is True and normal_delivery is True and adopted is False
            and no_reserves is True and scope_allowed is True):
        return None
    if (run['state'] != 'delivered' or type(run['corrections']) is not int or run['corrections'] != 0
            or run['accepted'] not in (None, {})):
        return None
    base, head, branch = run['base_sha'], run['head_sha'], run['base_branch']
    if (not sha(base) or not sha(head, len(base)) or base == head or not isinstance(branch, str) or not branch
            or integration_head != head or integration_branch != branch
            or not isinstance(parents, (list, tuple)) or tuple(parents) != (base,)):
        return None
    review, tests = run['review'], run['tests']
    if (review['commit'] != head or review['verdict'] != 'approved' or review['independent'] is not True
            or review.get('local_bounded') or review.get('bounded_independent')
            or review.get('criteria_unmatched') or review.get('criteria_duplicates')
            or not isinstance(review['agent'], str) or review['agent'] in ('', 'local')
            or not isinstance(review['criteria'], list) or not review['criteria']
            or any(c['status'] != 'met' for c in review['criteria'])
            or not isinstance(review['issues'], list) or any(c['severity'] == 'blocking' for c in review['issues'])
            or tests['commit'] != head):
        return None
    if (not isinstance(expected_criteria, list) or not expected_criteria
            or any(not isinstance(c, str) or not c.strip() for c in expected_criteria)
            or len(set(expected_criteria)) != len(expected_criteria)
            or len(review['criteria']) != len(expected_criteria)
            or {c['criterion'] for c in review['criteria']} != set(expected_criteria)):
        return None
    # The durable evidence comes from the controlled S4 overlay (never the
    # original pytest collection, a report summary, or a supervisor assertion).
    proof = tests['red_green_overlay']
    if (set(proof) != {'kind','base','head','argv','empreinte','overlay','nodes','red','green'}
            or proof['kind'] != 'base_with_candidate_tests' or proof['base'] != base or proof['head'] != head
            or not isinstance(proof['argv'], list) or not isinstance(proof['empreinte'], list)
            or len(proof['empreinte']) != 7 or any(v is None for v in proof['empreinte'])):
        return None
    selected = _replay_command(proof['argv'])  # same explicit-test command contract as S4
    overlay, nodes, red, green = proof['overlay'], proof['nodes'], proof['red'], proof['green']
    if (not isinstance(overlay, list) or not 1 <= len(overlay) <= 3
            or not isinstance(nodes, list) or not 1 <= len(nodes) <= 60
            or any(not isinstance(node, str) or not node or len(node) > 4000
                   or '\0' in node or '\n' in node or '\r' in node for node in nodes)
            or len(set(nodes)) != len(nodes) or not isinstance(red, dict) or not isinstance(green, dict)
            or set(red) != set(nodes) or set(green) != set(nodes)
            or any(state not in ('passed','failed') for state in red.values())
            or any(state != 'passed' for state in green.values()) or 'failed' not in red.values()):
        return None
    paths = {}
    for test in overlay:
        if set(test) != {'path','blob','sha256'}:
            return None
        path = _replay_path(test['path'])
        if (path.as_posix() not in selected or test['path'] in paths
                or not sha(test['blob'], len(head)) or not sha(test['sha256'], 64)):
            return None
        paths[test['path']] = test['blob']
    if set(paths) != set(selected) or not isinstance(blobs, dict) or blobs != paths:
        return None
    collected_files = set()
    for node in nodes:
        name, sep, test = node.partition('::')
        if not sep or name not in paths or not test.startswith('test_'):
            return None
        collected_files.add(name)
    if collected_files != set(paths):
        return None
    # The full actual diff must describe one existing ordinary Python product
    # file, plus precisely the modified/added tests from the replay. The
    # trusted scope check also rejects protected code and changed Git modes.
    if not isinstance(changes, (list, tuple)) or len(changes) != len(paths) + 1:
        return None
    product, changed, count = '', set(), 0
    forbidden = {'conftest.py','setup.py','__init__.py','sitecustomize.py','usercustomize.py'}
    for row in changes:
        status, name, plus, minus = row
        p = _replay_path(name)
        if (name.casefold() in {c.casefold() for c in changed} or p.suffix != '.py'
                or p.name.lower() in forbidden or status not in ('A','M')
                or any(type(n) is not int or n < 0 for n in (plus, minus))):
            return None
        changed.add(name)
        count += plus + minus
        if name in paths:
            continue
        if (product or status != 'M' or any(n.lower().startswith('test') or n.lower().endswith('_test.py') for n in p.parts)
                or re.search(r'secur|s\u00e9cur|secret|protect|guard|sandbox|enclos|allowlist|permission|access[_-]?control|auth(?!or)|authori[sz]|redact|gitleaks|bandit|(?:^|/)mxc(?:\.|/)', name, re.I)):
            return None
        product = name
    if not product or changed != set(paths) | {product} or not 1 <= count <= 200:
        return None
    plan = run['plan']
    if (not isinstance(plan, list) or len(plan) != 1 or plan[0]['changes_files'] is not True
            or not isinstance(plan[0]['files'], list) or len(plan[0]['files']) != len(changed) or set(plan[0]['files']) != changed):
        return None
    makers = [s for s in steps if s['kind'] == 'development']
    corrections = [s for s in steps if s['kind'] == 'correction']
    reviews = [s for s in steps if s['kind'] == 'review']
    # The review flag alone does not establish advanced reasoning. Use the
    # actual completed step, not the requested level or the model's claim.
    if (len(makers) != 1 or len(corrections) != 1 or corrections[0]['state'] != 'skipped'
            or len(reviews) != 1 or reviews[0]['state'] != 'completed'
            or reviews[0]['agent'] != review['agent'] or type(reviews[0]['level']) is not int
            or reviews[0]['level'] != 3):
        return None
    step = makers[0]
    detail = step['detail']
    author, model, level = step['agent'], step['model'] or step['agent'], step['level']
    if (step['state'] != 'completed' or not isinstance(author, str) or author in ('', 'local', review['agent'])
            or not isinstance(model, str) or not re.fullmatch(r'[\w ./:-]{1,160}', model)
            or type(level) is not int or not 1 <= level <= 3
            or detail['commit'] != head or not isinstance(detail['files'], list)
            or len(detail['files']) != len(changed) or set(detail['files']) != changed
            or detail['unplanned'] != [] or detail.get('avec') is not None):
        return None
    authors = detail.get('auteurs', [])  # direct development has no split-author metadata
    if (not isinstance(authors, list) or any(not isinstance(a, (list, tuple)) or len(a) != 3
            or tuple(a) != (step['agent'], step['model'] or '', level) for a in authors)):
        return None
    results = tests['results']
    uncertain = ('incomplet','enceinte','droits','non_verifies','origine_non_verifiee','comparaison_non_verifiee',
                 'git_setup_blocked','deferred','failed','instables','nouveaux','partial','conserves','reutilise',
                 'reused','groupes','asked')
    if (not isinstance(results, list) or not results or any(r['status'] != 'passed'
            or type(r.get('code')) is not int or r['code'] != 0
            or any(r.get(k) for k in uncertain) for r in results)):
        return None
    measured = [r for r in results if r.get('argv') == proof['argv'] and not r.get('tool')]
    if (len(measured) != 1 or not _replay_finished(measured[0], 'passed', 0, proof['empreinte'])
            or (_replay_counts(measured[0].get('output')) or {}).get('passed') != len(nodes)):
        return None
    # Other executed tests also require actual positive counts, not a skipped
    # or partial suite; only the chosen overlay establishes per-node proof.
    for row in results:
        if not row.get('tool'):
            counts = _replay_counts(row.get('output')) or {}
            if not counts.get('passed') or counts.get('failed'):
                return None
    failed = sorted(node for node, status in red.items() if status == 'failed')
    digest = hashlib.sha256(json.dumps(failed).encode()).hexdigest()
    return (product, 'R\u00e9gression pytest ' + digest, 'Avant ' + base, 'Correction Git ' + head, model)


class EpisodeStore:
    def __init__(self, db_path, *, timeout=10):
        self.timeout = timeout
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._base(self.timeout) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS validated_episodes (id INTEGER PRIMARY KEY AUTOINCREMENT, target_relpath TEXT NOT NULL, error_signature TEXT NOT NULL, anti_pattern TEXT NOT NULL, validated_fix TEXT NOT NULL, model_id TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
            db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS episodes_fts USING fts5(target_relpath, error_signature, anti_pattern, validated_fix, content='validated_episodes', content_rowid='id')")
            db.execute("CREATE TRIGGER IF NOT EXISTS episodes_ai AFTER INSERT ON validated_episodes BEGIN INSERT INTO episodes_fts(rowid, target_relpath, error_signature, anti_pattern, validated_fix) VALUES (new.id, new.target_relpath, new.error_signature, new.anti_pattern, new.validated_fix); END")

    @contextmanager
    def _base(self, timeout):
        """Committed or rolled back, then closed: left to the garbage collector, a connection keeps the file open and
        rewrites it (WAL checkpoint) at an unpredictable moment, even while it is only being read."""
        import sqlite3
        with closing(sqlite3.connect(self.path, timeout=timeout)) as db, db:
            yield db

    def record_validated_fix(self, target_relpath, error_signature, anti_pattern, validated_fix, model_id, *, once=False):
        with self._base(self.timeout) as db:
            if once:
                # The commit pair identifies a delivery, even if a resume changed the model label.
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT id FROM validated_episodes "
                                 "WHERE target_relpath=? AND anti_pattern=? AND validated_fix=? LIMIT 1",
                                 (target_relpath, anti_pattern, validated_fix)).fetchone()
                if row:
                    return row[0]
            cur = db.execute("INSERT INTO validated_episodes(target_relpath, error_signature, anti_pattern, validated_fix, model_id) VALUES (?, ?, ?, ?, ?)", (str(target_relpath), str(error_signature)[:500], str(anti_pattern)[:2000], str(validated_fix)[:2000], str(model_id)))
            return cur.lastrowid

    def recall_similar_fixes(self, query_text, *, limit=2):
        import sqlite3
        # Free-form French/code text is data, never FTS operators. Keep twelve distinct words.
        tokens = list(dict.fromkeys(re.findall(r'\w{3,}', str(query_text or '').casefold())))[:12]
        if not tokens:
            return []
        fts_query = ' OR '.join(f'"{token}"' for token in tokens)
        with self._base(10) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("SELECT e.target_relpath, e.error_signature, e.anti_pattern, e.validated_fix, e.model_id FROM episodes_fts f JOIN validated_episodes e ON e.id = f.rowid WHERE episodes_fts MATCH ? ORDER BY bm25(episodes_fts) LIMIT ?", (fts_query, int(limit))).fetchall()
            return [dict(r) for r in rows]

    def format_prompt_hints(self, query_text, *, limit=2):
        episodes = self.recall_similar_fixes(query_text, limit=limit)
        if not episodes:
            return ''
        nl = chr(10)
        blocks = ["Retours d'experience valides sur ce projet (a respecter) :"]
        for ep in episodes:
            blocks.append(f"- Fichier {ep['target_relpath']} | Erreur : {ep['error_signature']}{nl}  A EVITER :{nl}{ep['anti_pattern'][:500]}{nl}  CORRECTION VALIDEE :{nl}{ep['validated_fix'][:500]}")
        return nl.join(blocks)


def skill_report(db_path):
    """Read project episodes without initializing the store or exposing free text."""
    import sqlite3
    from contextlib import closing

    uri = Path(db_path).resolve().as_uri() + '?mode=ro'
    # Stored fields can be truncated at 500/2000 characters. Never equate prefixes.
    query = """
        SELECT MIN(id), COUNT(DISTINCT target_relpath), COUNT(DISTINCT validated_fix),
               MAX(length(validated_fix)), length(error_signature)
        FROM validated_episodes
        WHERE trim(error_signature) <> '' AND trim(target_relpath) <> ''
          AND trim(validated_fix) <> ''
        GROUP BY error_signature
        HAVING COUNT(DISTINCT target_relpath) > 1
        ORDER BY COUNT(DISTINCT target_relpath) DESC, MIN(id)
    """
    with closing(sqlite3.connect(uri, uri=True, timeout=0.25)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("BEGIN")
        total = db.execute("SELECT COUNT(*) FROM validated_episodes").fetchone()[0]
        rows = db.execute(query).fetchall()
    candidates = [{'episode': first, 'fichiers': files, 'variantes': variants,
             'action': ('verifier_source' if size >= 2000 or signature >= 500
                        else 'comparer' if variants > 1 else 'tester_en_isolation')}
            for first, files, variants, size, signature in rows]
    return dict(episodes=total, candidats=candidates)


def _diagnostic():
    import argparse
    import json
    import sqlite3

    parser = argparse.ArgumentParser(description="Repérer les corrections récurrentes du projet")
    parser.add_argument('projet', type=Path)
    project = parser.parse_args().projet
    if not project.is_dir():
        parser.error('Dossier projet introuvable')
    path = folder(project) / 'episodes.sqlite'
    if not path.is_file():
        parser.exit(1, 'Historique des corrections absent ou inaccessible.\n')
    try:
        report = skill_report(path)
    except sqlite3.Error:
        parser.exit(1, 'Historique indisponible ou incompatible.\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    _diagnostic()
