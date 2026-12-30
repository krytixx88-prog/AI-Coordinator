"""Mission pacing rules and JSON schemas for planning and independent review."""
from __future__ import annotations

import os
import statistics
from dataclasses import dataclass, replace

from agents import SPEND_SPARINGLY


@dataclass(frozen=True)
class Pace:
    """How one mission trades calls for time. The defaults hold whenever the facts are unknown."""
    parallel: int = 2          # steps written at the same time
    files: int = 8             # beyond, one call would hold too much to do or to check well
    chars: int = 6000
    join_free: bool = True     # also join lots that could run side by side
    lots: int = 8              # advised size of a mission, never a refusal
    why: str = 'rythme habituel, forfait ou durées non connus'


LONG_STEP_S, SMALL_LOT = 240, 600


def pace(used, durations, tested, cores=None):
    """Grouping against parallel work, from facts only: plan used (0 to 1 or None), observed durations, tests, machine."""
    seen = durations.get('development', [])
    long = len(seen) >= 3 and statistics.median(seen) >= LONG_STEP_S
    if used is not None and used >= SPEND_SPARINGLY:
        found = Pace(1, 12, 9000, True, 4, 'forfait bien entamé : le moins d’appels possible, une étape à la fois')
    elif used is not None and used < .5 and long:
        found = Pace(3 if (cores or os.cpu_count() or 1) >= 8 else 2, 8, 6000, False, 12,
                     'forfait disponible et étapes longues : les étapes indépendantes avancent en même temps')
    elif used is not None:
        found = Pace(why='forfait suffisant : petites étapes regroupées, les autres en parallèle')
    else:
        found = Pace()
    if not tested:             # nothing mechanical catches a slip: what one reading must check stays small
        found = replace(found, files=min(found.files, 5), chars=min(found.chars, 4000), lots=min(found.lots, 6),
                        why=found.why + ' ; sans test automatique, regroupements plus petits')
    return found


STRINGS = {'type': 'array', 'items': {'type': 'string'}}


def _object(**properties):
    return {'type': 'object', 'additionalProperties': False,
            'required': list(properties), 'properties': properties}


GRAVE = ('securite', 'perte')      # never waived, by lack of a justification or by an agreement
PLAN_SCHEMA = _object(steps={'type': 'array', 'items': _object(
    lot={'type': 'integer'}, title={'type': 'string'}, instructions={'type': 'string'},
    files=STRINGS, depends_on={'type': 'array', 'items': {'type': 'integer'}},
    difficulty={'type': 'string', 'enum': ['simple', 'standard', 'complex']},
    changes_files={'type': 'boolean'})})

REVIEW_SCHEMA = _object(
    verdict={'type': 'string', 'enum': ['approved', 'changes']},
    summary={'type': 'string'},
    issues={'type': 'array', 'items': _object(
        severity={'type': 'string', 'enum': ['blocking', 'minor']}, fix={'type': 'boolean'},
        nature={'type': 'string', 'enum': ['securite', 'perte', 'resultat_faux', 'demande_non_tenue', 'regression', 'autre']},
        usage={'type': 'boolean'}, reproduction={'type': 'string'}, consequence={'type': 'string'},
        file={'type': 'string'}, description={'type': 'string'}, evidence={'type': 'string'})},
    criteria={'type': 'array', 'items': _object(
        criterion={'type': 'string'},
        status={'type': 'string', 'enum': ['met', 'unmet', 'unverified', 'contradictory']},
        evidence={'type': 'string'})})
