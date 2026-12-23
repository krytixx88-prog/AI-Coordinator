"""Explicit, sequential audit execution. One runner per checkpoint, enforced."""
import re
from pathlib import Path

from audit_plan import build_plan, iter_batches
from audit_checkpoint import AuditCheckpoint, batch_id, verrou_checkpoint
from audit_analysis import analyze_batch

_SECRET = re.compile(
    r'(?i)\b(bearer|token|api[_-]?key|secret)\b\s*[=:]?\s*[A-Za-z0-9_\-\.]{6,}')


def _diagnostic(exc, max_chars=300):
    """Bounded message with secrets masked.

    Only the exception text is kept: prompts, source texts and raw AI
    responses are never written to the error journal.
    """
    texte = _SECRET.sub('<masqué>', f'{type(exc).__name__}: {exc}')
    return texte[:max_chars]


def _journal(store, run_id, identifier, etape, exc):
    with store.transaction() as db:
        db.execute('INSERT INTO audit_errors(run_id,batch_id,error_type,step,diagnostic) '
                   'VALUES (?,?,?,?,?)',
                   (run_id, identifier, type(exc).__name__, etape, _diagnostic(exc)))


def _preparer_journal(store):
    """Create or migrate the error journal without losing existing rows."""
    with store.transaction() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS audit_errors (
            id INTEGER PRIMARY KEY, run_id TEXT NOT NULL REFERENCES audit_runs(id),
            batch_id TEXT NOT NULL, error_type TEXT NOT NULL,
            step TEXT NOT NULL DEFAULT '', diagnostic TEXT NOT NULL DEFAULT '',
            occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        colonnes = {row[1] for row in db.execute('PRAGMA table_info(audit_errors)')}
        for nom in ('step', 'diagnostic'):
            if nom not in colonnes:
                db.execute(f"ALTER TABLE audit_errors ADD COLUMN {nom} TEXT NOT NULL DEFAULT ''")


def run_audit(root, checkpoint, provider, *, model_id, max_calls=1, max_bytes=16000):
    if type(max_calls) is not int or not 1 <= max_calls <= 100:
        raise ValueError('Invalid call budget')
    if not isinstance(model_id, str) or not model_id.strip():
        raise ValueError('Model identity required')
    root = Path(root).resolve()
    checkpoint = Path(checkpoint).resolve()
    if checkpoint.is_relative_to(root):
        raise ValueError('Checkpoint must be outside audited project')
    # Un seul exécuteur par checkpoint : verrou tenu par le système.
    with verrou_checkpoint(checkpoint):
        return _run_audit(root, checkpoint, provider, model_id, max_calls, max_bytes)


def _run_audit(root, checkpoint, provider, model_id, max_calls, max_bytes):
    plan = build_plan(root)
    ids = [batch_id(b) for b in iter_batches(root, plan, max_bytes=max_bytes)]
    store = AuditCheckpoint(checkpoint)
    _preparer_journal(store)
    run_id = store.register(revision=plan.revision, project=str(root),
                            policy={'version': 1, 'model': model_id, 'max_bytes': max_bytes},
                            batch_ids=ids)
    _, _, pending = store.resume(run_id)
    pending = set(pending)
    calls = 0
    status = 'complete' if not pending else 'paused'
    for batch in iter_batches(root, plan, max_bytes=max_bytes):
        identifier = batch_id(batch)
        if identifier not in pending:
            continue
        if calls >= max_calls:
            break
        calls += 1
        etape = 'analyse'
        try:
            result = analyze_batch(provider, batch)
            etape = 'enregistrement'
            store.save(run_id, identifier, result)
        except (Exception, KeyboardInterrupt) as exc:
            _journal(store, run_id, identifier, etape, exc)
            status = 'interrupted' if isinstance(exc, KeyboardInterrupt) else 'error'
            break
        pending.remove(identifier)
    if not pending:
        status = 'complete'
    return dict(run_id=run_id, revision=plan.revision, status=status,
                calls=calls, completed=len(ids) - len(pending), total=len(ids),
                deferred=len(plan.deferred), excluded=len(plan.excluded))
