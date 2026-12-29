"""Read-only, bounded catalogue evidence for project framing."""
import hashlib
import json

def catalogue_evidence(catalogue, project_id, *, max_tools=20, max_chars=8000):
    if not isinstance(max_tools, int) or not 1 <= max_tools <= 100:
        raise ValueError('Invalid tool limit')
    if not isinstance(max_chars, int) or not 256 <= max_chars <= 16000:
        raise ValueError('Invalid catalogue budget')
    fields = ('nom', 'url_canonique', 'usage', 'categorie', 'statut',
              'justification', 'licence', 'version_observee', 'version_installee',
              'date_verification', 'compatible_windows', 'couts', 'activite')
    # Read a bounded project-specific snapshot, without modifying catalogue rows.
    with catalogue.transaction() as db:
        db.execute('BEGIN')
        cursor = db.execute(
            'SELECT ' + ','.join('t.' + k for k in fields) +
            ' FROM tools t JOIN tool_projects p ON p.tool_id=t.id '
            'WHERE p.project_id=? ORDER BY t.nom COLLATE NOCASE,t.id LIMIT ?',
            (project_id, max_tools + 1))
        rows = cursor.fetchall()
    snapshot = {'kind': 'project catalogue observations, not installation authorization',
                'tools': [], 'truncated': len(rows) > max_tools}
    def serialize():
        return json.dumps(snapshot, ensure_ascii=False, sort_keys=True)
    for row in rows[:max_tools]:
        snapshot['tools'].append(dict(zip(fields, row)))
        if len(serialize()) > max_chars:
            snapshot['tools'].pop()
            snapshot['truncated'] = True
            break
    body = serialize()
    if len(body) > max_chars:
        raise ValueError('Catalogue evidence exceeds budget')
    digest = hashlib.sha256(body.encode('utf-8')).hexdigest()
    return {'catalogue:sha256:' + digest: body}
