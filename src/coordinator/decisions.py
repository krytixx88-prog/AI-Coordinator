"""Choices attached to the questions of a framing: validated data, never commands.

Each line reads ``Q1 | recommander | Label | reason``. Choosing starts nothing: the work of a framing is
written for its recommendations, so any other choice asks for a revision before it can be confirmed.
"""
import re

RECOMMEND, OTHER, EXPLAIN = 'recommander', 'alternative', 'expliquer'
MAX_LABEL, MAX_OPTIONS = 40, 4

RULES = """
questions: each one precise question in plain language, in at most two sentences, without your
recommendation, which goes to choices. choices: for question number n (Q1, Q2...), one line per
option, exactly "Q1 | recommander | label | short reason" for the single option you recommend,
"Q1 | alternative | label | what it changes" for one to three real alternatives, and one line
"Q1 | expliquer | - | explanation" that helps a non-technical user to decide: what it is about, the
consequence of each option, in two to four sentences. A label is a short button text answering that
very question in the user's language (at most 40 characters), not always accept or refuse. proposal,
lots, acceptance and method must be exactly what applies if every recommendation is followed. A risk
that should stop the user from confirming must be a question or a missing source, never only a
critique. No question: empty choices. Never invent a question to offer choices."""


def settle(lines, questions):
    """Keep the lines that match a real question; return (kept, refused)."""
    kept, refused, seen, conflicts = [], [], {}, set()
    for line in lines:
        parts = [' '.join(p.split()) for p in line.split('|', 3)]
        number = re.fullmatch(r'Q?(\d{1,2})', parts[0], re.I)
        n = int(number[1]) if number else 0
        kind = parts[1].lower() if len(parts) == 4 else ''
        known = seen.setdefault(n, {'labels': {}, 'kinds': []})
        options = [k for k in known['kinds'] if k != EXPLAIN]
        label = '-' if kind == EXPLAIN else parts[2] if len(parts) == 4 else ''
        if (not 1 <= n <= len(questions) or kind not in (RECOMMEND, OTHER, EXPLAIN) or not parts[3]
                or not label or len(label) > MAX_LABEL):
            refused.append(line)
            continue
        definition = (kind, parts[3])
        previous = known['labels'].get(label.lower())
        if previous is not None:
            if kind != EXPLAIN and previous != definition:
                conflicts.add(n)
            refused.append(line)
            continue
        if kind == RECOMMEND and kind in known['kinds']:
            # The plan is supposed to apply one recommendation. Choosing the
            # first of two different recommendations would invent that decision.
            conflicts.add(n)
            refused.append(line)
            continue
        if kind == EXPLAIN and kind in known['kinds'] or kind != EXPLAIN and len(options) >= MAX_OPTIONS:
            refused.append(line)
            continue
        known['labels'][label.lower()] = definition
        known['kinds'].append(kind)
        kept.append(f'Q{n} | {kind} | {label} | {parts[3]}')
    if conflicts:
        valid = []
        for line in kept:
            name, kind, _, _ = line.split(' | ', 3)
            if int(name[1:]) in conflicts and kind != EXPLAIN:
                refused.append(line)
            else:
                valid.append(line)
        kept = valid
    return kept, refused


def options(payload):
    """{question number: {'options': [(kind, label, reason)], 'explanation': text}}, for every question."""
    found = {n: {'options': [], 'explanation': ''} for n in range(1, len(payload['questions']) + 1)}
    for line in settle(payload.get('choices') or [], payload['questions'])[0]:
        name, kind, label, text = line.split(' | ', 3)
        entry = found[int(name[1:])]
        if kind == EXPLAIN:
            entry['explanation'] = text
        else:
            entry['options'].append((kind, label, text))
    for entry in found.values():
        entry['options'].sort(key=lambda o: o[0] != RECOMMEND)
        if len(entry['options']) < 2 or sum(o[0] == RECOMMEND for o in entry['options']) != 1:
            entry['options'] = []
    return found


def state(payload, answers):
    """(open question numbers, True when a chosen alternative needs a revised proposal)."""
    waiting, revise = [], False
    for n, entry in options(payload).items():
        kind = next((k for k, label, _ in entry['options'] if label == (answers or {}).get(n)), None)
        waiting += [n] if kind is None else []
        revise = revise or kind == OTHER
    return waiting, revise


def as_text(payload, answers):
    return '\n'.join(f'{n}. {payload["questions"][n - 1]} Réponse : {answers[n]}.'
                     for n, entry in options(payload).items()
                     if any(label == (answers or {}).get(n) for _, label, _ in entry['options']))
