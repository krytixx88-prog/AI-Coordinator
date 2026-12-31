"""Explicit, sequential audit execution. One runner per checkpoint, enforced."""
from pathlib import Path

from audit_plan import build_plan, iter_batches, INITIAL_ROLES
from audit_checkpoint import AuditCheckpoint, batch_id, verrou_checkpoint
from audit_analysis import analyze_batch

DIAGNOSTIC_MAX = 300
_DIAGNOSTICS = {
    'ValueError': 'valeur refusée par les contrôles',
    'TypeError': 'type ou interface invalide',
    'KeyError': 'élément attendu absent',
    'TimeoutError': 'délai dépassé',
    'ConnectionError': 'connexion au service impossible',
    'OSError': 'échec d’entrée-sortie ou de connexion',
    'KeyboardInterrupt': 'interruption demandée',
    'RuntimeError': 'échec à l’exécution du fournisseur ou du stockage',
}


def _diagnostic(exc, etape, max_chars=DIAGNOSTIC_MAX):
    """Predefined diagnostic from the exception type and the step.

    The exception text is never read: an arbitrary message can embed a
    secret, a prompt or a raw AI response without any identifiable prefix.
    """
    libelle = _DIAGNOSTICS.get(type(exc).__name__, 'échec non détaillé')
    return f'{etape} : {libelle} ({type(exc).__name__})'[:max_chars]


def _journal(store, run_id, identifier, etape, exc):
    with store.transaction() as db:
        db.execute('INSERT INTO audit_errors(run_id,batch_id,error_type,step,diagnostic) '
                   'VALUES (?,?,?,?,?)',
                   (run_id, identifier, type(exc).__name__, etape,
                    _diagnostic(exc, etape)))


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


def run_audit(root, checkpoint, provider, *, model_id, max_calls=1, max_bytes=16000,
              roles=INITIAL_ROLES, focus=None, expected_revision=None):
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
        return _run_audit(root, checkpoint, provider, model_id, max_calls, max_bytes,
                          roles=roles, focus=focus, expected_revision=expected_revision)


def _run_audit(root, checkpoint, provider, model_id, max_calls, max_bytes, *,
               roles=INITIAL_ROLES, focus=None, expected_revision=None):
    roles = tuple(sorted(set(roles)))
    plan = build_plan(root, roles=roles)
    if expected_revision is not None and plan.revision != expected_revision:
        raise ValueError("Révision modifiée avant l'analyse ; aucun appel effectué.")
    ids = [batch_id(b) for b in iter_batches(root, plan, max_bytes=max_bytes)]
    store = AuditCheckpoint(checkpoint)
    _preparer_journal(store)
    policy = {'version': 1, 'model': model_id, 'max_bytes': max_bytes}
    if focus is not None or set(roles) != set(INITIAL_ROLES):
        policy |= {'version': 2, 'focus': focus, 'roles': list(roles)}
    run_id = store.register(revision=plan.revision, project=str(root), policy=policy, batch_ids=ids)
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
            result = analyze_batch(provider, batch, focus=focus) if focus else analyze_batch(provider, batch)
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


DEFAULT_PROTECTED_FILES = frozenset({
    'mxc.py', 'enclosure.py', 'enclosure_start.py', 'fiabilite.py', 'health.py'
})


def _apply_search_replace_blocks(source_text, response_text):
    lines = response_text.splitlines()
    blocks = []
    i = 0
    while i < len(lines):
        if lines[i].strip() == '<<<<<<< SEARCH':
            i += 1
            search_lines = []
            while i < len(lines) and lines[i].strip() != '=======':
                search_lines.append(lines[i])
                i += 1
            if i >= len(lines):
                raise ValueError('Bloc SEARCH incomplet')
            i += 1
            replace_lines = []
            while i < len(lines) and lines[i].strip() != '>>>>>>> REPLACE':
                replace_lines.append(lines[i])
                i += 1
            if i < len(lines) and lines[i].strip() == '>>>>>>> REPLACE':
                blocks.append((chr(10).join(search_lines), chr(10).join(replace_lines)))
            else:
                raise ValueError('Bloc REPLACE incomplet')
        i += 1
    if not blocks:
        raise ValueError('Aucun bloc SEARCH/REPLACE valide detecte')
    eol = chr(13) + chr(10) if chr(13) + chr(10) in source_text else chr(10)
    updated = source_text.replace(chr(13) + chr(10), chr(10))
    for search_block, replace_block in blocks:
        if not search_block.strip() or updated.count(search_block) > 1:
            raise ValueError('Bloc SEARCH vide ou ambigu')
        if search_block not in updated:
            raise ValueError('Bloc SEARCH introuvable dans le fichier cible')
        updated = updated.replace(search_block, replace_block, 1)
    return updated.replace(chr(10), eol)


def run_contract_heal(workspace_copy, target_relpath, provider, *,
                      contract_prompt, verify_fn, max_attempts=3,
                      protected_names=DEFAULT_PROTECTED_FILES, episode_store=None, bandit_router=None, role='correction'):
    import ast
    from hashlib import sha256
    from atomic_edit import replace_bytes, TargetChanged, edit_object, edit_value
    from pathlib import PureWindowsPath
    from orchestrator import protected, through_link

    if type(max_attempts) is not int or not 1 <= max_attempts <= 10:
        raise ValueError('Invalid attempt budget')
    root = Path(workspace_copy).resolve()
    path = PureWindowsPath(str(target_relpath))
    if (path.anchor or not path.parts or '..' in path.parts
            or any(':' in p or p.endswith((' ', '.')) for p in path.parts)):
        raise ValueError('Chemin cible relatif invalide')
    relative = path.as_posix()
    if protected(relative) or path.name.casefold() in {str(n).casefold() for n in protected_names}:
        raise PermissionError(f'Fichier protege non modifiable automatiquement : {path.name}')
    if through_link(root, relative):
        raise ValueError('Cible liee non modifiable automatiquement')
    target = (root / Path(*path.parts)).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise ValueError('Cible hors de l espace de travail isole')
    if protected(target.relative_to(root).as_posix()) or target.name.casefold() in {str(n).casefold() for n in protected_names}:
        raise PermissionError(f'Fichier protege non modifiable automatiquement : {target.name}')

    def unchanged_path():
        return not through_link(root, relative) and (root / Path(*path.parts)).resolve() == target

    baseline = target.read_bytes()
    encoding = 'utf-8-sig' if baseline.startswith(bytes.fromhex('efbbbf')) else 'utf-8'
    original = current_text = baseline.decode(encoding)
    seen_digests = {sha256(original.encode('utf-8')).hexdigest()}
    invalid_replies = set()
    feedback = ''
    last_failed_code = ''
    last_error_sig = ''
    hints = episode_store.format_prompt_hints(f'{target_relpath} {contract_prompt}') if episode_store else ''
    nl = chr(10)

    def not_verified(status, count, reason=None):
        if bandit_router is not None:
            bandit_router.record_outcome(getattr(provider, 'model', 'unknown'), role, success=False)
        return {'status': status, 'attempts': count, 'verified': False, **({'reason': reason} if reason else {})}

    for attempt in range(1, max_attempts + 1):
        conflict = {'status': 'target_changed', 'attempts': attempt, 'verified': False}
        if not unchanged_path() or target.read_bytes() != baseline:
            return conflict
        user_payload = (
            f'Fichier cible : {target_relpath}{nl}{nl}'
            f'Code actuel :{nl}```python{nl}{current_text}{nl}```{nl}' + (f'{nl}{hints}{nl}' if hints else '')
            + (f'{nl}Erreur objective precedente (a corriger) :{nl}{feedback}{nl}' if feedback else '')
        )
        raw_reply = provider(contract_prompt, user_payload)
        try:
            patch_text = raw_reply
            if isinstance(raw_reply, str) and raw_reply.lstrip().lower().startswith(('{', '[', '```json')):
                parsed = edit_object(raw_reply)
                patch_text = edit_value(parsed, 'patch', 'content')
                no_changes = parsed.get('no_changes', False)
                if type(no_changes) is not bool or no_changes:
                    raise ValueError('Proposition contradictoire ou sans correction')
            if not isinstance(patch_text, str):
                raise ValueError('Patch texte requis')
            candidate = _apply_search_replace_blocks(current_text, patch_text)
            if target.suffix.lower() == '.py':
                ast.parse(candidate, filename=target.name)
        except (ValueError, SyntaxError) as exc:
            feedback = f'Echec validation statique : {type(exc).__name__}: {exc}'
            # The same invalid proposal against the same source cannot make progress.
            # Keep only hashes, never expand the prompt or repeat all remaining paid attempts.
            identity = (sha256(current_text.encode('utf-8')).hexdigest(),
                        sha256(raw_reply.encode('utf-8', errors='surrogatepass')).hexdigest()
                        if isinstance(raw_reply, str) else type(raw_reply).__name__)
            if identity in invalid_replies:
                return not_verified('oscillation_stopped', attempt, 'repeated_invalid_patch')
            invalid_replies.add(identity)
            continue

        digest = sha256(candidate.encode('utf-8')).hexdigest()
        if digest in seen_digests:
            return not_verified('oscillation_stopped', attempt, 'repeated_candidate')
        seen_digests.add(digest)

        if not unchanged_path() or target.read_bytes() != baseline:
            return conflict
        proposed = candidate.encode(encoding)
        accepted, may_have_written = False, True
        try:
            try:
                replace_bytes(target, baseline, proposed)
            except TargetChanged:
                may_have_written = False
                return conflict
            ok, proof_output = verify_fn(target)
            if not unchanged_path() or target.read_bytes() != proposed:
                return conflict
            accepted = ok is True
        finally:
            # Keep failed candidates only in memory for the next prompt.
            if not accepted and may_have_written and unchanged_path():
                try:
                    replace_bytes(target, proposed, baseline)
                except TargetChanged:
                    pass  # do not overwrite intervening changes
        if accepted:
            model_name = getattr(provider, 'model', 'unknown')
            if episode_store is not None and last_error_sig:
                episode_store.record_validated_fix(target_relpath, last_error_sig, last_failed_code or original, candidate, model_name)
            if bandit_router is not None:
                bandit_router.record_outcome(model_name, role, success=True)
            return {'status': 'verified', 'attempts': attempt, 'verified': True}
        tail = nl.join(str(proof_output).splitlines()[-20:])
        current_text = last_failed_code = candidate
        last_error_sig = tail.splitlines()[-1] if tail.strip() else 'AssertionError'
        feedback = f'Echec de la preuve objective :{nl}{tail}'

    return not_verified('exhausted', max_attempts)
