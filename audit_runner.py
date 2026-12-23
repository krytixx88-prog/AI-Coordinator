"""Explicit, sequential audit execution. Use a single runner per checkpoint."""
from audit_plan import build_plan, iter_batches
from audit_checkpoint import AuditCheckpoint, batch_id
from audit_analysis import analyze_batch
from pathlib import Path

def run_audit(root, checkpoint, provider, *, model_id, max_calls=1, max_bytes=16000):
    if type(max_calls) is not int or not 1 <= max_calls <= 100:
        raise ValueError('Invalid call budget')
    if not isinstance(model_id,str) or not model_id.strip():
        raise ValueError('Model identity required')
    root = Path(root).resolve()
    checkpoint = Path(checkpoint).resolve()
    if checkpoint.is_relative_to(root):
        raise ValueError('Checkpoint must be outside audited project')
    plan = build_plan(root)
    ids = [batch_id(b) for b in iter_batches(root, plan, max_bytes=max_bytes)]
    store = AuditCheckpoint(checkpoint)
    with store.transaction() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS audit_errors (
            id INTEGER PRIMARY KEY, run_id TEXT NOT NULL REFERENCES audit_runs(id),
            batch_id TEXT NOT NULL, error_type TEXT NOT NULL,
            occurred_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
    run_id = store.register(revision=plan.revision, project=str(root),
                            policy={'version':1,'model':model_id,'max_bytes':max_bytes},
                            batch_ids=ids)
    _, results, pending = store.resume(run_id)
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
        try:
            result = analyze_batch(provider, batch)
            store.save(run_id, identifier, result)
        except (Exception, KeyboardInterrupt) as exc:
            with store.transaction() as db:
                db.execute('INSERT INTO audit_errors(run_id,batch_id,error_type) VALUES (?,?,?)',
                           (run_id,identifier,type(exc).__name__))
            status = 'interrupted' if isinstance(exc,KeyboardInterrupt) else 'error'
            break
        pending.remove(identifier)
    if not pending:
        status = 'complete'
    return dict(run_id=run_id, revision=plan.revision, status=status,
                calls=calls, completed=len(ids)-len(pending), total=len(ids),
                deferred=len(plan.deferred), excluded=len(plan.excluded))
