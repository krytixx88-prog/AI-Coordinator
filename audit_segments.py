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
