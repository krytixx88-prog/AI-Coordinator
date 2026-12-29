"""Deterministic, explainable source triage. Deferral is not exclusion."""
from dataclasses import dataclass
from pathlib import PurePosixPath
from project_audit import Source

@dataclass(frozen=True)
class RankedSource:
    source: Source
    priority: int
    role: str
    reason: str

def classify(source):
    # Chemins Git en « / », mais un appelant Windows peut fournir « \ ».
    p = PurePosixPath(source.path.replace('\\', '/').lower())
    parts = set(p.parts[:-1])
    if source.exclusion:
        return RankedSource(source, 90, 'excluded', source.exclusion)
    if parts & {'archive', 'archives', 'archived'}:
        return RankedSource(source, 80, 'deferred', 'historical source')
    if parts & {'fixtures', 'telemetrie', 'telemetry', 'snapshots'}:
        return RankedSource(source, 70, 'evidence', 'structured or recorded evidence')
    if 'assets' in parts:
        return RankedSource(source, 60, 'asset_source', 'specialized resource source')
    if source.category == 'documentation':
        name = p.stem.replace('-', '_')
        if name in {'agents', 'readme', 'roadmap', 'architecture', 'tasks', 'decisions'} or name.startswith(('cahier_des_charges', 'specification')):
            return RankedSource(source, 0, 'governance', 'candidate project reference')
        if parts & {'contracts', 'contrats', 'dossier-directeur'}:
            return RankedSource(source, 10, 'contract', 'candidate project contract')
        return RankedSource(source, 20, 'documentation', 'supporting documentation')
    if source.category == 'tests':
        return RankedSource(source, 40, 'test', 'verification source')
    if p.suffix in {'.json', '.yaml', '.yml', '.xml', '.toml'}:
        return RankedSource(source, 50, 'data', 'structured data or configuration')
    return RankedSource(source, 30, 'implementation', 'implementation source')

def prioritize(entries):
    """Retain every entry; path conventions are hints, not authority proofs."""
    return tuple(sorted(map(classify, entries),
                        key=lambda e: (e.priority, e.source.path)))
