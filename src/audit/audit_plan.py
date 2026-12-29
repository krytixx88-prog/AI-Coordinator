"""Read-only discovery plan; deferred sources remain visible."""
from dataclasses import dataclass
from project_audit import inventory
from audit_priority import prioritize, RankedSource
from audit_segments import segment_source, segment_python_ast

INITIAL_ROLES = frozenset({'governance', 'contract', 'documentation'})

@dataclass(frozen=True)
class AuditPlan:
    revision: str
    selected: tuple[RankedSource, ...]
    deferred: tuple[RankedSource, ...]
    excluded: tuple[RankedSource, ...]

def build_plan(root, *, roles=INITIAL_ROLES):
    try:
        roles = frozenset(roles)
    except TypeError:
        raise ValueError('Unknown source role') from None
    allowed = {'governance', 'contract', 'documentation', 'implementation',
               'test', 'data', 'asset_source', 'evidence', 'deferred'}
    if any(not isinstance(role, str) for role in roles) or not roles <= allowed:
        raise ValueError('Unknown source role')
    revision, entries = inventory(root)
    selected, deferred, excluded = [], [], []
    for item in prioritize(entries):
        if item.role == 'excluded':
            excluded.append(item)
        elif item.role in roles:
            selected.append(item)
        else:
            deferred.append(item)
    return AuditPlan(revision, tuple(selected), tuple(deferred), tuple(excluded))

def iter_batches(root, plan, *, max_bytes=24000, ast_aware=False):
    """Yield one bounded batch at a time; errors propagate, never disappear.

    Budget counts source bytes only, not serialized prompts or model tokens.
    """
    if type(max_bytes) is not int or not 4 <= max_bytes <= 30000:
        raise ValueError('Invalid batch budget')
    current, used = [], 0
    for item in plan.selected:
        segmenter = segment_python_ast if ast_aware else segment_source
        for segment in segmenter(root, item.source, max_bytes=max_bytes):
            size = segment.end - segment.start
            if current and used + size > max_bytes:
                yield tuple(current)
                current, used = [], 0
            current.append(segment)
            used += size
    if current:
        yield tuple(current)
