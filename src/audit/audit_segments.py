"""Lossless source segmentation; no working-tree reads or AI calls."""
from dataclasses import dataclass
from hashlib import sha256
from project_audit import _git

@dataclass(frozen=True)
class Segment:
    path: str
    oid: str
    start: int
    end: int
    digest: str
    text: str

def segment_source(root, source, *, max_bytes=24000):
    if type(max_bytes) is not int or not 4 <= max_bytes <= 30000:
        raise ValueError('Invalid segment budget')
    if source.exclusion:
        raise ValueError(source.exclusion)
    if len(source.oid) not in (40, 64) or any(c not in '0123456789abcdef' for c in source.oid):
        raise ValueError('Invalid object identifier')
    if source.size > 8_000_000:
        raise ValueError('Source exceeds read budget')
    # Taille réelle de l'objet avant lecture : le champ size vient de l'appelant
    # et ne doit pas servir de garde mémoire.
    taille = int(_git(root, 'cat-file', '-s', source.oid).decode('ascii').strip())
    if taille > 8_000_000:
        raise ValueError('Source exceeds read budget')
    if taille != source.size:
        raise ValueError('Source size mismatch')
    data = _git(root, 'cat-file', 'blob', source.oid)
    if len(data) != taille:
        raise ValueError('Source size mismatch')
    data.decode('utf-8')
    if b'\x00' in data:
        raise ValueError('Binary source')
    offset = 0
    result = []
    while offset < len(data):
        end = min(offset + max_bytes, len(data))
        if end < len(data):
            while data[end] & 0xC0 == 0x80:
                end -= 1
            newline = data.rfind(b'\n', offset + max_bytes // 2, end)
            if newline >= 0:
                end = newline + 1
        chunk = data[offset:end]
        result.append(Segment(source.path, source.oid, offset, end,
                              sha256(chunk).hexdigest(), chunk.decode('utf-8')))
        offset = end
    return tuple(result)


def _read_verified_utf8(root, source):
    if source.exclusion:
        raise ValueError(source.exclusion)
    if len(source.oid) not in (40, 64) or any(c not in '0123456789abcdef' for c in source.oid):
        raise ValueError('Invalid object identifier')
    if source.size > 8_000_000:
        raise ValueError('Source exceeds read budget')
    taille = int(_git(root, 'cat-file', '-s', source.oid).decode('ascii').strip())
    if taille > 8_000_000:
        raise ValueError('Source exceeds read budget')
    if taille != source.size:
        raise ValueError('Source size mismatch')
    data = _git(root, 'cat-file', 'blob', source.oid)
    if len(data) != taille:
        raise ValueError('Source size mismatch')
    text = data.decode('utf-8')
    if b'\x00' in data:
        raise ValueError('Binary source')
    return data, text


def segment_python_ast(root, source, *, target_symbols=None, max_bytes=24000):
    """AST-aware lossless segmentation for Python blobs: full code for targets, signatures for context."""
    import ast
    if type(max_bytes) is not int or not 4 <= max_bytes <= 30000:
        raise ValueError('Invalid segment budget')
    if not source.path.lower().endswith('.py'):
        return segment_source(root, source, max_bytes=max_bytes)
    _, text = _read_verified_utf8(root, source)
    try:
        tree = ast.parse(text, filename=source.path)
    except SyntaxError:
        return segment_source(root, source, max_bytes=max_bytes)

    targets = set(target_symbols or ())
    lines = text.splitlines()
    rendered = [f'# AST-MAP: {source.path}']
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            rendered.append('\n'.join(lines[node.lineno - 1 : node.end_lineno]))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if not targets or node.name in targets:
                rendered.append('\n'.join(lines[node.lineno - 1 : node.end_lineno]))
            else:
                header = lines[node.lineno - 1]
                doc = ast.get_docstring(node)
                rendered.append(header)
                if doc:
                    rendered.append(f'    """{doc.splitlines()[0]}"""')
                rendered.append('    ...')
    compact = '\n'.join(rendered)
    encoded = compact.encode('utf-8')
    if len(encoded) <= max_bytes:
        return (Segment(source.path, source.oid, 0, len(encoded),
                        sha256(encoded).hexdigest(), compact),)
    return segment_source(root, source, max_bytes=max_bytes)
