"""Real AI agents driven through their official command-line tools.

Zero extra spending is enforced here, not merely requested:

- API keys are removed from the child environment, so a CLI can only use the
  subscription login (or the free models) of the user;
- Codex usage is read from its own ``account/rateLimits/read`` call, which costs
  nothing; an exhausted plan, or a plan about to spill over to paid credits, is
  refused;
- OpenCode is restricted to models whose name ends in ``-free`` and any reported
  cost above zero is an error;
- anything that cannot be measured is reported as unknown.

Agents never get a shell or the network: they read and edit files in one
directory. Tests are run by the orchestrator, with commands the user approved.
"""
from __future__ import annotations

import glob
import hashlib
import copy
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
from dataclasses import dataclass, field, replace
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

_EXECUTOR = Path(__file__).resolve().parents[2] / 'executor' / 'src'
if _EXECUTOR.is_dir() and str(_EXECUTOR) not in sys.path:
    sys.path.append(str(_EXECUTOR))

import mxc  # noqa: E402
import ressources  # noqa: E402
import telemetrie
from ai_coordinator.executor.report import redact_secrets  # noqa: E402
from ai_coordinator.executor.windows_job import CREATE_SUSPENDED, Awake, WindowsJobObject  # noqa: E402

READ, WRITE = 'read', 'write'
MAX_OUTPUT_BYTES = 32_000_000   # Claude streams its answer piece by piece
# Variables that would switch a CLI to separately billed API usage, or make it
# believe it runs inside another session.
_BLOCKED_ENV = re.compile(
    r'^(ANTHROPIC_|CLAUDE|OPENAI_|CODEX_|AI_COORDINATOR_API_KEY|GEMINI_API|GOOGLE_API|OPENROUTER_)'
    r'|_API_KEY$|_TOKEN$|_SECRET$|PASSWORD', re.IGNORECASE)


def load_kept(path):
    """A small JSON file: {} when it does not exist, None when it exists but cannot be read, which is recorded."""
    path = Path(path)
    try:
        found = json.loads(path.read_text(encoding='utf-8'))
        if isinstance(found, dict):
            return found
        reason = 'format'
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        reason = type(exc).__name__
    telemetrie.note('fichier_illisible', fichier=path.name, motif=reason)
    return None


def keep(path, data, *, indent=None):
    """Write whole or not at all. A damaged file is set aside before being replaced; OSError tells it was not kept."""
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        if load_kept(path) is None:
            path.read_bytes()      # locked, not damaged: nothing is replaced blindly
            shutil.copy2(path, path.with_name(f'{path.name}.abime-{time.strftime("%Y%m%d-%H%M%S")}'))
        tmp = path.with_name(f'{path.name}.{os.getpid()}-{threading.get_ident()}.tmp')
        try:
            with open(tmp, 'w', encoding='utf-8') as out:
                out.write(json.dumps(data, ensure_ascii=False, indent=indent))
                out.flush()
                os.fsync(out.fileno())       # a power cut must not leave an empty file under the right name
            for wait in (.05, .2, None):       # an antivirus may hold the file for an instant
                try:
                    os.replace(tmp, path)
                    break
                except PermissionError:
                    if wait is None:
                        raise
                    time.sleep(wait)
        finally:
            tmp.unlink(missing_ok=True)
    except OSError as exc:
        telemetrie.note('non_enregistre', fichier=path.name, motif=type(exc).__name__)
        raise


_ONE_AT_A_TIME = threading.RLock()     # read, change, write: two missions must not forget each other's entry


def keep_one(path, key, value, *, indent=None):
    """Change one entry; a file that is only locked is never replaced by this entry alone."""
    with _ONE_AT_A_TIME:
        saved = load_kept(path)
        if saved is None:
            Path(path).read_bytes()        # locked: refuse, the other entries are still in it
            saved = load_kept(path) or {}
        keep(path, {**saved, key: value}, indent=indent)


UNKEPT = ' Cette information n’a pas pu être enregistrée : elle sera oubliée si l’application se ferme.'


class AgentError(RuntimeError):
    """Typed provider failure; deadlines are absolute Unix timestamps."""

    def __init__(self, kind, message, *, reset_at=None, retry_at=None):
        deadline = reset_at or retry_at
        text = str(message)
        if (deadline and deadline > time.time()
                and 'disponible le ' not in text.lower()
                and 'au plus tôt' not in text.lower()):
            remaining = deadline - time.time()
            if remaining < 3600:
                delay = max(1, int(remaining + 0.999))
                text += f' Réessayez au plus tôt dans {delay} s.'
            else:
                text += ' Réessayez au plus tôt le ' + datetime.fromtimestamp(
                    deadline).strftime('%d/%m/%Y à %H:%M:%S') + '.'
        super().__init__(text)
        self.kind = kind
        self.reset_at = reset_at
        self.retry_at = retry_at


@dataclass(frozen=True)
class AgentStatus:
    state: str  # ready, quota, signed_out, unavailable, unknown
    detail: str
    quota: str = 'Inconnu'
    reset_at: float | None = None
    paid_credits: bool | None = None  # None: unknown
    retry_at: float | None = None
    used: float | None = None  # busiest plan window, 0 to 1; None: not reported

    @property
    def ready(self):
        return self.state == 'ready'


@dataclass(frozen=True)
class AgentResult:
    agent_id: str
    text: str
    data: dict | None
    duration_s: float
    cost: float | None  # extra spending; None when it cannot be verified
    usage: dict = field(default_factory=dict)
    model: str = ''  # model that really answered, when the tool reports it


def child_env(extra=None):
    env = {k: v for k, v in os.environ.items() if not _BLOCKED_ENV.search(k)}
    env.update(extra or {})
    return env


LINGER_S = 3.0


class _Follower:
    """Reads what a running tool has already written, through its own handle, and says what it is doing."""

    def __init__(self, name, watch, describe, last=None):
        self.watch, self.describe, self.rest = watch, describe, b''
        self.last, self.over = last, False      # over: the final event has been written, and nothing since
        flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_TEMPORARY', 0)
        self.fd = os.open(name, flags)

    def read(self):
        """True when the tool wrote something since the last look."""
        data = os.read(self.fd, 4_000_000)
        if not data:
            return False
        *lines, self.rest = (self.rest + data).split(b'\n')
        said = None
        for line in lines:
            if line.lstrip().startswith(b'{'):
                try:
                    event = json.loads(line)
                    self.over = bool(self.last and self.last(event))
                    said = self.describe(event) or said
                except (ValueError, TypeError, AttributeError, KeyError):
                    continue   # an unknown event is still a sign of life
        self.watch(said)
        return True


def _launch(argv, **options):
    """(process, job): on Windows the program is created suspended and starts only once inside its job."""
    if os.name != 'nt':
        return subprocess.Popen(argv, start_new_session=True, **options), None
    job = WindowsJobObject()
    if not job.create():
        raise AgentError('failed', 'Confinement du processus impossible.')
    try:
        proc = subprocess.Popen(argv, creationflags=subprocess.CREATE_NO_WINDOW | CREATE_SUSPENDED, **options)
    except BaseException:
        job.close()
        raise
    if not job.adopt(proc):
        proc.kill()
        proc.wait()
        job.close()
        raise AgentError('failed', 'Confinement du processus impossible.')
    return proc, job


def run_process(argv, *, stdin='', cwd=None, env=None, timeout=900.0, cancel=None, watch=None,
                describe=lambda event: None, quiet=None, last=None):
    """Run one confined process tree; return (code, stdout, stderr).

    ``watch(text or None)`` is told each time the tool writes; ``quiet`` seconds without a word stop it.
    ``last`` recognises the final event of a tool that may not end by itself: closed ``LINGER_S`` later, its answer kept.
    """
    if cancel is not None and cancel.is_set():
        raise AgentError('cancelled', 'Arrêt demandé.')
    with tempfile.NamedTemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            proc, job = _launch(argv, stdin=subprocess.PIPE, stdout=out, stderr=err,
                                cwd=cwd, env=env if env is not None else child_env())
        except OSError as exc:
            raise AgentError('unavailable', f'Lancement impossible : {exc.strerror or exc}') from None

        def feed():
            try:
                proc.stdin.write(stdin.encode('utf-8'))
                proc.stdin.close()
            except OSError:
                pass

        writer = threading.Thread(target=feed, daemon=True)
        writer.start()
        deadline = time.monotonic() + timeout
        problem = None
        follower = _Follower(out.name, watch or (lambda said: None), describe, last) if watch is not None or last else None
        ended = False
        heard, look = time.monotonic(), 0.0
        awake = Awake()
        try:
            awake.__enter__()
            while proc.poll() is None:
                slept = awake.slept()      # the tool slept too: that time is neither its delay nor its silence
                deadline, heard = deadline + slept, heard + slept
                if follower is not None and time.monotonic() >= look:
                    look = time.monotonic() + 0.5
                    if follower.read():
                        heard = time.monotonic()
                if cancel is not None and cancel.is_set():
                    problem = AgentError('cancelled', 'Arrêt demandé.')
                elif time.monotonic() >= deadline:
                    problem = AgentError('timeout', f'Aucune réponse en {timeout:.0f} s.')
                elif quiet and follower is not None and time.monotonic() - heard >= quiet:
                    problem = AgentError('timeout', f'Aucun signe d’activité pendant {quiet / 60:.0f} min : interrompu.')
                elif os.fstat(out.fileno()).st_size > MAX_OUTPUT_BYTES:
                    problem = AgentError('output_limit', 'Sortie trop volumineuse.')
                if problem:
                    break
                if follower is not None and follower.over and time.monotonic() - heard >= LINGER_S:
                    ended = True
                    break
                time.sleep(0.1)
        finally:
            awake.__exit__()
            if follower is not None:
                os.close(follower.fd)
            if job is not None:
                job.terminate()
                job.close()
            elif proc.poll() is None:
                import signal
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(timeout=15)
            writer.join(timeout=5)
        if problem:
            raise problem
        if os.fstat(out.fileno()).st_size > MAX_OUTPUT_BYTES:
            raise AgentError('output_limit', 'Sortie trop volumineuse.')
        out.seek(0)
        err.seek(0)
        return (0 if ended else proc.returncode, out.read(MAX_OUTPUT_BYTES).decode('utf-8', 'replace'),
                err.read(200_000).decode('utf-8', 'replace'))


COMMAND_SEEN = 'Lance une commande'


def _doing(tool, given):
    """One tool call in plain words: the file or the search, never the content."""
    name = str(tool or '').lower()
    path = str(given.get('file_path') or given.get('filePath') or given.get('path') or '').replace('\\', '/')
    parts = path.rstrip('/').split('/')[-2:]
    # The private copy's own folder means nothing to the user.
    place = '/'.join(p for i, p in enumerate(parts) if i or p not in ('depot', 'verification'))
    if name in ('edit', 'write', 'patch', 'multiedit', 'apply_patch'):
        return f'Modifie {place}' if place else 'Modifie des fichiers'
    if name in ('grep', 'glob', 'list', 'ls'):
        return 'Cherche dans le projet' + (f' ({place})' if place else '')
    if name == 'read':
        return f'Lit {place}' if place else 'Lit le projet'
    if name in ('bash', 'command', 'shell'):
        return COMMAND_SEEN + ' : ' + redact_secrets(str(given.get('command') or ''))[:80]
    return 'Met sa réponse en forme' if name == 'structuredoutput' else f'Utilise {tool}' if tool else None


def json_lines(text):
    for line in text.splitlines():
        line = line.strip()
        if line.startswith('{'):
            try:
                value = json.loads(line)
            except ValueError:
                continue
            if isinstance(value, dict):
                yield value


def extract_object(text):
    """First complete JSON object of a free-form answer."""
    decoder = json.JSONDecoder()
    for match in re.finditer(r'\{', text):
        try:
            value, _ = decoder.raw_decode(text, match.start())
        except ValueError:
            continue
        if isinstance(value, dict):
            return value
    raise AgentError('invalid', "La réponse de l'agent n'est pas un objet JSON.")


def _type_ok(value, kind):
    return {'object': isinstance(value, dict), 'array': isinstance(value, list),
            'string': isinstance(value, str), 'boolean': isinstance(value, bool),
            'integer': isinstance(value, int) and not isinstance(value, bool)}.get(kind, True)


# Asked of every agent, but an answer without it stays usable: the cautious value is taken.
DEFAULTS = {'fix': False, 'nature': 'autre', 'usage': True, 'reproduction': '', 'consequence': ''}


def check_schema(value, schema, path='réponse'):
    """Validate the small JSON Schema subset used by this project."""
    if not _type_ok(value, schema.get('type')):
        raise AgentError('invalid', f'{path} : type attendu {schema["type"]}.')
    if 'enum' in schema and value not in schema['enum']:
        raise AgentError('invalid', f'{path} : valeur inattendue.')
    if isinstance(value, dict):
        for key in schema.get('required', ()):
            if key in DEFAULTS:
                value.setdefault(key, DEFAULTS[key])
        missing = [k for k in schema.get('required', ()) if k not in value]
        if missing:
            raise AgentError('invalid', f'{path} : champs manquants {missing}.')
        properties = schema.get('properties', {})
        if schema.get('additionalProperties') is False and set(value) - set(properties):
            raise AgentError('invalid', f'{path} : champs inattendus.')
        for key, sub in properties.items():
            if key in value:
                check_schema(value[key], sub, f'{path}.{key}')
    elif isinstance(value, list) and 'items' in schema:
        for index, item in enumerate(value):
            check_schema(item, schema['items'], f'{path}[{index}]')


# Order and vocabulary adapted from agetor, src/shared/harness-limits.ts
# (MIT, Copyright (c) 2026 Alamo Saravali; see THIRD_PARTY_NOTICES.md): outages are
# recognised first, so "rate limited while overloaded" never blocks an account.
_TRANSIENT_STATUS = re.compile(
    r'\b(?:500|502|503|504|529)\b|overloaded|internal[ _]server[ _]error'
    r'|service unavailable|server_error|\bat capacity\b', re.I)
_TRANSIENT = re.compile(
    r'econnreset|enotfound|eai_again|econnrefused|network (?:error|failure|unreachable)'
    r'|connection (?:error|reset|refused|closed)|unable to connect|fetch failed|socket hang up'
    r'|stream[ _](?:connection|disconnected)', re.I)
_TIMEOUT = re.compile(r'etimedout|timed? ?out|timeout|deadline exceeded', re.I)
_AUTH = re.compile(r'not logged in|/login|unauthori[sz]ed|please sign in|authentication|token (?:has|is) (?:expired|revoked)|organization has been disabled|\b401\b|\b403\b', re.I)
_CREDITS = re.compile(r'insufficient[ _](?:credits?|quota)|credit balance|payment required|\b402\b'
                      r'|credits_depleted|check your plan and billing', re.I)
_QUOTA = re.compile(r'usage[ _]limit|rate[ _]limit|quota|too many requests|hit your (?:[\w-]+ ){0,2}limit'
                    r'|limit reached|\b429\b', re.I)
# « limit » alone is not enough: "response 429, rate limit reached" is a quota.
_OUTPUT_LIMIT = re.compile(
    r'(?:output|response).{0,40}(?:too (?:large|long)|truncat)'
    r'|output[_ -](?:tokens?[_ -]|length[_ -])?(?:limit|maximum)'
    r'|(?:max(?:imum)?[_ -]output[_ -](?:tokens?|length))|too many output tokens',
    re.I)
_CONTEXT_LIMIT = re.compile(
    r'context\s*(?:length|size|window|limit)|exceeds?\s+the\s+available\s+context'
    r'|prompt\s+(?:is\s+)?too\s+(?:long|large)|too\s+many\s+(?:input\s+)?tokens'
    r'|maximum\s+context|input\s+(?:length|is\s+too\s+(?:long|large))'
    r'|num_ctx|HTTP\s+413\b',
    re.I)
_UNAVAILABLE = re.compile(
    r'(?:model|provider|agent|endpoint).{0,40}'
    r'(?:not found|not available|unavailable|unreachable|disabled|does not exist)'
    r'|(?:not available|unavailable).{0,40}(?:model|provider|agent|endpoint)'
    r'|HTTP\s+(?:404|410)\b',
    re.I)


FARTHEST_S = 400 * 86400.0   # a date beyond is a misreading, not a plan coming back


def _deadline(value, *, relative=False):
    value = str(value).strip().strip('"\'')
    try:
        numeric = float(value)
    except ValueError:
        numeric = None
    if numeric is not None:
        if not math.isfinite(numeric) or numeric < 0:
            return None
        if relative:
            numeric += time.time()
        elif numeric > 1e11:      # milliseconds
            numeric /= 1000
        return numeric if numeric < time.time() + FARTHEST_S else None
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        try:
            parsed = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None
    if parsed.tzinfo is None:
        from datetime import timezone
        parsed = parsed.replace(tzinfo=timezone.utc)
    timestamp = parsed.timestamp()
    return timestamp if math.isfinite(timestamp) and timestamp < time.time() + FARTHEST_S else None


def _provider_deadlines(text):
    retry_at = None
    header = re.search(r'(?im)^\s*retry-after\s*:\s*([^\r\n]+)', text)
    if header:
        value = header.group(1).strip()
        retry_at = _deadline(value, relative=bool(re.fullmatch(r'\d+(?:\.\d+)?', value)))
    if retry_at is None:
        match = re.search(r'(?i)["\']?retry[_-]?after["\']?\s*[:=]\s*["\']?'
                          r'(\d+(?:\.\d+)?|20\d\d-\d\d-\d\d[T ][^"\'},\s]+)', text)
        if match:
            retry_at = _deadline(match.group(1), relative=bool(
                re.fullmatch(r'\d+(?:\.\d+)?', match.group(1))))
    if retry_at is None:      # OpenCode: a delay in milliseconds
        match = re.search(r'(?i)"retry_?after_?ms"\s*:\s*(\d+(?:\.\d+)?)', text)
        if match:
            retry_at = _deadline(float(match.group(1)) / 1000, relative=True)
    reset_at = None
    match = re.search(r'(?i)["\']?(?:resets?_?at)["\']?\s*[:=]\s*["\']?'
                      r'([^"\'},\s]+)', text)
    if match:
        reset_at = _deadline(match.group(1))
    return retry_at, reset_at


_NOT_SAID = {'request', 'prompt', 'input', 'metadata', 'config', 'messages'}     # what we sent, never why it failed
_SAID = {'message', 'error', 'type', 'code', 'name', 'status', 'reason', 'detail', 'title', 'description'}
_WAITS = {'retryafter': 1, 'retryafterseconds': 1, 'retryafterms': .001, 'retrydelay': 1, 'retrydelayms': .001,
          'resetinseconds': 1, 'resetsinseconds': 1, 'quotaresetdelay': 1}
_DATES = {'resetat', 'resetsat', 'resettime', 'quotaresettimestamp'}


def _told(text):
    """(words, first message, waits, dates) of a failure given as JSON, wherever it is nested; None when it is not.

    Reading the fields avoids taking any number for a status: a wait of 502 s, an identifier holding 403."""
    decoder, start, found = json.JSONDecoder(), 0, None
    while (start := text.find('{', start)) >= 0:
        try:
            found, _ = decoder.raw_decode(text, start)
            break
        except ValueError:
            start += 1
    if not isinstance(found, dict):
        return None
    words, messages, waits, dates = [text[:start]], [], [], []

    def walk(value, depth=0):
        if depth > 8:
            return
        if isinstance(value, list):
            for item in value:
                walk(item, depth + 1)
        elif isinstance(value, str) and value.lstrip().startswith('{'):
            try:
                walk(json.loads(value), depth + 1)
            except ValueError:
                words.append(value)
        elif isinstance(value, dict):
            for key, item in value.items():
                plain = re.sub(r'[^a-z]', '', str(key).lower())
                if plain in _NOT_SAID:
                    continue
                if plain in _WAITS and (wait := _seconds(item)) is not None:
                    waits.append(wait * _WAITS[plain])
                elif plain in _DATES or plain in _WAITS:
                    dates.append(item)
                elif plain in ('status', 'statuscode', 'httpstatus', 'code') and isinstance(item, int) and 100 <= item < 600:
                    words.append(f'HTTP {item}')
                elif plain in _SAID and isinstance(item, str) and not item.lstrip().startswith('{'):
                    words.append(item)
                    if plain in ('message', 'error', 'detail'):
                        messages.append(item)
                elif isinstance(item, (dict, list, str)):
                    if not isinstance(item, str) or item.lstrip().startswith('{'):
                        walk(item, depth + 1)
    walk(found)
    if len(words) == 1:
        return None
    return ' \n'.join(words), next(iter(messages), ''), waits, dates


def _seconds(value):
    """30, "30", "34.07s" or "1h2m3s"; None for anything else."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) and number >= 0 else None
    except ValueError:
        parts = re.fullmatch(r'(?:(\d+)d)?(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?', value.strip())
        if not value.strip() or not parts:
            return None
        return sum(float(n or 0) * unit for n, unit in zip(parts.groups(), (86400, 3600, 60, 1)))


def _failure(text, default):
    """Classify a provider failure without echoing more than one short line."""
    if isinstance(text, (dict, list)):
        text = json.dumps(text, ensure_ascii=False)
    text = str(text or '')
    told = _told(text)
    if told:
        text, said, waits, dates = told
        dates = [d for d in map(_deadline, dates) if d]
        retry_at = _deadline(max(waits), relative=True) if waits else None
        reset_at = max(dates, default=None)
    else:
        said = ''
        retry_at, reset_at = _provider_deadlines(text)
    message = redact_secrets(' '.join((said or text).split()))[:300] or default
    if _OUTPUT_LIMIT.search(text):
        return AgentError('output_limit', message)
    if _CONTEXT_LIMIT.search(text):
        return AgentError('context_limit', message)
    if _TRANSIENT_STATUS.search(text):
        return AgentError('transient', message, retry_at=retry_at or reset_at)
    if _AUTH.search(text):
        return AgentError('auth', message)
    if _CREDITS.search(text):
        return AgentError('credits', message)
    if _QUOTA.search(text):
        return AgentError('quota', message, reset_at=reset_at or retry_at)
    if _TIMEOUT.search(text):
        return AgentError('timeout', message, retry_at=retry_at or reset_at)
    if _TRANSIENT.search(text):
        return AgentError('transient', message, retry_at=retry_at or reset_at)
    if _UNAVAILABLE.search(text):
        return AgentError('unavailable', message)
    return AgentError('failed', message)


def _when(timestamp):
    return datetime.fromtimestamp(timestamp).strftime('%d/%m/%Y à %H:%M')


def _quota_display(value, *, fraction=False):
    """Display only supplied usage; the existing operational limits stay separate."""
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        return 'utilisation non communiquée'
    return f'{100 * value:.0f} % utilisé' if fraction else f'{value} % utilisé'


def _renouvele(window):
    return f' (renouvellement le {_when(window["resetsAt"])})' if window.get('resetsAt') else ''


_EFFORTS = {'low': 'légère', 'medium': 'moyenne', 'high': 'élevée', 'xhigh': 'très élevée',
            'max': 'maximale'}


ECONOMY, STANDARD, ADVANCED = 1, 2, 3
LEVELS = {ECONOMY: 'économique', STANDARD: 'courant', ADVANCED: 'avancé'}
SEUILS = (0.5, 0.7, 0.9)     # shares of a subscription the user may choose to stop at
SPEND_SPARINGLY = 0.8  # share of a plan beyond which an equal agent goes first

# The user's own words about free agents. Read without any AI; quotations are only mentioned, never meant.
PREFERENCE_NON = 'préférence pour une IA gratuite non appliquée : '
EXIGENCE = 'Vous avez exigé une IA gratuite : '
_CITATION = re.compile(r'«[^»]*(?:»|$)|“[^”]*(?:”|$)|"[^"]*(?:"|$)|`[^`]*(?:`|$)')     # unclosed: up to the end
_PHRASE = re.compile(r'[.!?;\n]+')
_PUCE = re.compile(r'^\s*(?:[-*•–—]+|\d+\))\s*')
_POLI = re.compile(r"(?:(?:je veux que tu|merci de|merci d['’]|s['’]il te pla[iî]t|stp)\s*,?\s*)?", re.I)
# The question asked before « Envoyer » when the wish is ambiguous, and the sentence each of its buttons adds to the
# request: read back exactly as written below, so the question never comes again once answered.
GRATUIT_QUESTION = ('Votre demande parle de gratuité : est-ce une consigne pour les IA de ce travail ? '
                    'Aucune IA ne sera appelée avant votre choix.')
GRATUIT_BOUTONS = (('Gratuit obligatoire', 'Consigne pour ce travail : uniquement des IA gratuites.'),
                   ('Gratuit de préférence', 'Consigne pour ce travail : une IA gratuite de préférence.'),
                   ('Pas une consigne', 'Gratuité : pas une consigne pour les IA de ce travail.'))


def gratuit_strict(voeu):
    """The wish as the agents must apply it: an undecided one ('ambigu') is never less strict than 'exigence'."""
    return 'exigence' if voeu == 'ambigu' else voeu


def _plat(texte):
    """Lower case, without accents, straight apostrophes and hyphens as spaces: « N’utilise » reads as « n'utilise »."""
    texte = texte.lower().replace('’', "'").replace('‘', "'").replace('-', ' ')
    return ''.join(c for c in unicodedata.normalize('NFD', texte) if not unicodedata.combining(c))


_BOUTONS = dict(zip((' '.join(_plat(p).rstrip('.').split()) for _, p in GRATUIT_BOUTONS),
                    ('exigence', 'preference', 'pas_consigne')))
# Everything below reads text already passed through _plat.
_PROPOSITION = re.compile(r",|:|\(|\)|\b(?:et|mais|puis|ensuite|sinon|cependant|toutefois|pourtant|par contre)\b")
_NOM_IA = r"(?:ia|ias|modeles?|llms?|agents?)"
_GRATUIT = re.compile(rf"\bgratuit(?:e|s|es|ement)?\b|\bgratos\b|\b{_NOM_IA}\s+(?:locale?s?|locaux)\b"
                      r"|\bsans\s+(?:aucun\s+)?(?:frais|cout)\b|\b(?:ne\s+|n')?coute(?:nt)?\s+rien\b|\brien\s+couter\b")
_PAYANT = re.compile(r"\bpayant(?:e|s|es)?\b|\bpa(?:yer|yez|yees?|yes?|ient|ies?)\b|\bdepens(?:er|ez)\b"
                     r"|\bne\s+(?:te\s+|vous\s+|nous\s+)?depens\w*"      # « Ne dépense pas un centime »
                     r"|\b(?:aucune?s?|pas de|zero|sans)\s+depenses?\b")
# Only an extra expense refused (« aucune dépense supplémentaire », « sans frais en plus »): the agents already allowed
# stay usable, and no pay-per-use credit is ever engaged anyway (read_limits, AgentError 'cost'). Masked before the
# clause is read, so a free or paid agent named beside it still decides (« …, uniquement des IA gratuites » requires).
_SUPPLEMENT = re.compile(r"\b(?:depenses?|frais|couts?)\s+(?:supplementaires?|additionnel(?:le)?s?|en plus\b"
                         r"|de plus\b(?!\s+(?:de\b|d'|que?\b|qu'|\d)))"
                         r"|\bdepens\w*\s+rien\s+(?:de|en)\s+plus\b")
# What the product to build is or shows, never a wish about the agents of this work.
_OBJET = (r"(?:pages?|boutons?|sites?|applications?|applis?|apps?|ecrans?|menus?|champs?|fenetres?|interfaces?|produits?"
          r"|logiciels?|offres?|formulaires?|tableaux?|listes?|onglets?|rapports?|messages?|textes?|titres?|sections?"
          r"|fonctions?|fonctionnalites?|jeux?|utilisat(?:eur|rice)s?|clientes?|clients?|visiteurs?|abonnes?|membres?"
          r"|versions?|liens?|panneaux?|libelles?|etiquettes?|vues?|affichages?|annonces?|badges?|icones?|mentions?"
          r"|tarifs?|prix|essais?|plans?|formules?|comptes?|livraisons?|abonnements?|periodes?|editions?|forfaits?"
          r"|options?|contenus?|articles?|cours|services?|ressources?|montants?)")
_PRODUIT_ACCOLE = re.compile(
    rf"\b{_OBJET}\s+(?:(?:des|du|de la|de l'|de|d')\s*)?(?:[\w']+\s+)?(?:gratuit|payant)"
    r"|\b(?:gratuit|payant)\w*\s+pour\s+(?:les|des|nos|vos|mes|tes|ses|leurs|tous|toutes|chaque|l'|le|la)\s*(?:\w+\s+)?"
    r"(?:utilisat\w*|clients?|clientes?|visiteurs?|membres?|abonnes?|eleves?|etudiants?|joueurs?|lecteurs?|gens"
    r"|personnes?|public|internautes?|usagers?)\b|\b(?:montant|somme|reste|total|prix)\s+a\s+payer\b")
_PRODUIT_PROCHE = re.compile(rf"\b{_OBJET}\s+(?:[\w']+\s+){{0,2}}?(?:soit|soient|est|sont|reste|restent|devient"
                             r"|deviennent|sera|seront|serait|etre|rester|devenir|demeure)\s+(?:[\w']+\s+)?(?:gratuit|payant)")
# The same, up to the end of the word: masked so the rest of the clause is still read (« Utilise uniquement des IA
# gratuites pour corriger la page payante » requires).
_PRODUIT_MASQUE = tuple(re.compile(rf"(?:{motif.pattern})\w*") for motif in (_PRODUIT_ACCOLE, _PRODUIT_PROCHE))
_ARGENT = re.compile(r"\b(?:euros?|centimes?|budgets?|facture(?:e?s?)|debours\w*|abonnements?|quotas?|depenses?)\b")
_ELEMENT = re.compile(rf"\b{_OBJET}\b")
# The user's own money (« mon abonnement ») is never a part of the product, whatever the word also names.
_ARGENT_A_MOI = re.compile(rf"\b(?:mon|ma|mes|notre|nos)\s+{_ARGENT.pattern}")
_PRODUIT_SUJET = re.compile(
    r"(?:(?:alors|donc|aussi|enfin)\s+)?(?:(?:le|la|les|l'|un|une|des|mon|ma|mes|ton|ta|tes|notre|nos|votre|vos|son|sa"
    rf"|ses|leur|leurs|ce|cet|cette|ces|chaque|tout|toute|tous|toutes|aucun|aucune)\b\s*(?:[\w']+\s+)?{_OBJET}\b"
    r"|(?:ajoute|ajouter|affiche|afficher|indique|indiquer|montre|montrer|liste|lister|signale|signaler|mentionne"
    r"|mentionner|vends|vendre|offre|offrir|integre|integrer|annonce|annoncer)\b)")
_TRAVAIL = r"\bpour\s+(?:ce travail|cette mission|cette tache|cette etape|ce lot|ce cadrage|cette demande)\b"
_INSTRUMENT = re.compile(r"(?:\b(?:avec|par|via|grace a|a l'aide de|au moyen de)\s+|\b(?:a l'aide|au moyen) d')"
                         rf"(?:(?:uniquement|seulement|que)\s+)?(?:(?:une|des|les|un|la|le|du)\s+|l'|d')?{_NOM_IA}\b"
                         rf"|{_TRAVAIL}"
                         r"|\ben\s+(?:ne\s+|n')?(?:utilisant|employant|prenant|passant par|recourant a|faisant appel a"
                         r"|te limitant a|vous limitant a)\b"
                         rf"|\bsans\s+(?:(?:aucune?\s+)?{_NOM_IA}|utiliser|employer|prendre|passer par|recourir a|faire appel a)\b")
_SUJET_TRAVAIL = re.compile(rf"\b{_NOM_IA}\b|\bintelligences? artificielles?\b|{_TRAVAIL}"
                            r"|\b(?:ce travail|cette mission|cette tache|cette etape|ce lot|ce cadrage)\b")
# The negation: « ne … pas », « aucun », « sans »… but never « ne … que », which restricts.
_NIE = re.compile(r"\bn(?:e\s+|')(?:(?!qu)[\w]+['\s]+){0,4}?(?:pas|plus|jamais|rien|aucune?|point|nullement|guere)\b"
                  r"|\b(?:pas|jamais|aucune?s?|aucuns|sans|nullement|zero)\b|\brien\b(?!\s+qu)")
_RESTREINT = re.compile(r"\b(?:uniquement|seulement|exclusivement|obligatoirement|strictement|rien qu(?:e\b|'))"
                        r"|^\s*qu(?:e\s+|')(?:des|du|de|d'|les|une?)\b"
                        r"|\bgratuit\w*\s+(?:obligatoire|exige|impose|exclusivement)\w*"
                        r"|\bn(?:e\s+|')(?:(?!(?:pas|plus|jamais|rien|aucune?|point|guere)\b)[\w]+['\s]+){0,4}?qu(?:e\b|')")
_SE_LIMITER = re.compile(r"\b(?:limite toi|limitez vous|limitons nous|te limiter|vous limiter|te limites?|vous limitez"
                         r"|cantonne toi|cantonnez vous|te cantonner|tiens toi|tenez vous|t'en tenir|t'en tiens"
                         r"|contente toi|contentez vous|te contenter)\b")
_LIANT = frozenset("une un des les le la l du de d aux au a avec par pour en ia ias modele modeles llm llms agent agents "
                   "intelligence intelligences artificielle artificielles qui soient soit sont est toi te vous utiliser "
                   "employer prendre que qu".split())
_NOMS_AGENTS = frozenset(a['id'] for a in ressources.raccordes())
_SOUPLE = re.compile(r"\b(?:si (?:c'est )?possible|autant que (?:possible|tu peux|vous pouvez)|dans la mesure du possible"
                     r"|de preference|preferablement|preferentiellement|idealement|dans l'ideal|si tu peux"
                     r"|si vous pouvez|si on peut|quand c'est possible|plutot)\b")
_PREFERE = re.compile(r"\b(?:privilegi\w*|prefer\w*|favoris\w*|j'aimerais|je voudrais|je souhaiterais|mieux vaut"
                      r"|ce serait (?:bien|mieux|top|ideal)|il vaut mieux|vaudrait mieux)\b")
_OBLIGE = re.compile(r"\b(?:obligatoire\w*|oblige\w*|imperati\w*|absolument|exige\w*|impose\w*|indispensable\w*|requis\w*"
                     r"|necessaire\w*|il (?:me |nous |te )?faut|faut|doi[st] (?:etre|rester)|doivent (?:etre|rester)"
                     r"|devra(?:it)? (?:etre|rester)|devront (?:etre|rester)|je tiens a|j'exige)\b")
# The constraint lifted, whatever the order of the words.
_LEVE = re.compile(r"\b(?:peu importe|qu'importe|indifferent\w*)\b"     # « n'importe quelle tâche » lifts nothing
                   rf"|\bn'importe (?:quel|quelle|quels|quelles)\s+(?:{_NOM_IA}|intelligences?)\b"
                   r"|\bn'importe (?:lequel|laquelle|lesquels|lesquelles)\b"
                   r"|\bgratuit\w*\s+ou\s+(?:non|pas|payant\w*)\b|\bpayant\w*\s+ou\s+(?:non|pas|gratuit\w*)\b")
_LEVE_BESOIN = re.compile(r"\bpas\s+(?:(?:du tout|vraiment)\s+)?(?:besoin|la peine|oblige\w*|obligatoire\w*|necessaire\w*"
                          r"|forcement|indispensable|impose\w*|exige\w*|requis\w*|tenue?s?|essentiel\w*)\b"
                          r"|\bpas\s+(?:uniquement|seulement|exclusivement)\b|\bpas\s+qu(?:e\s+(?:des|du|de|les)\b|'une?\b)")
_REFUS = re.compile(r"\b(?:interdi\w*|refus\w*|exclu|exclue|exclus|exclues|exclure|proscri\w*|banni\w*|bannir|jamais)\b")
_EVITE = re.compile(r"\bevit\w*")
_PERMIS = re.compile(r"\b(?:tu peux|vous pouvez|on peut|tu as le droit|libre d\w*|autoris\w*|accept\w*|permis\w*|ok"
                     r"|d'accord|bienvenue?s?|admis\w*|convien\w*|possible|utilise\w*|prends?|prendre|choisis|choisir"
                     r"|confie\w*|passe|si besoin|au besoin|si necessaire|s'il le faut|quitte a|aussi|egalement|meme)\b")
_CONDITION = re.compile(r"(?:si|s'ils?|quand|lorsque?|au cas ou|dans le cas ou)\b")
_REPERES = (_RESTREINT, _SE_LIMITER, _SOUPLE, _PREFERE, _OBLIGE, re.compile(_TRAVAIL))


def _accole(c, motifs, mention):
    """True when a match of ``motifs`` touches ``mention``: only articles, prepositions or the AI's name between."""
    for motif in motifs:
        for m in motif.finditer(c):
            entre = (c[m.end():mention.start()] if m.end() <= mention.start() else
                     c[mention.end():m.start()] if m.start() >= mention.end() else '')
            if all(w in _LIANT or w in _NOMS_AGENTS for w in re.findall(r"\w+", entre)):
                return True
    return False


def _seul_repere(c):
    """True for a clause made only of a marker, « si possible », « c'est obligatoire », « pour ce travail »:
    it belongs to the clause about free agents beside it."""
    if _NIE.search(c):
        return False
    reste = c
    for motif in _REPERES:
        reste = motif.sub(' ', reste)
    return reste != c and len(reste.split()) <= 1


def _voeu_proposition(c):
    """'exigence', 'preference', 'leve', 'ambigu' or '' for one clause: its subject, sense and strength."""
    for motif in _PRODUIT_MASQUE:
        c = motif.sub(' objet ', c)
    c = _SUPPLEMENT.sub(' ', c)
    gratuit, payant = _GRATUIT.search(c), _PAYANT.search(c)
    travail = _SUJET_TRAVAIL.search(c)
    nie = _NIE.search(c)
    refus = nie or _REFUS.search(c)
    moyen = _INSTRUMENT.search(c)
    if not (gratuit or payant):
        if _ARGENT.search(c) and (travail or refus and (_ARGENT_A_MOI.search(c) or not _PRODUIT_SUJET.search(c))):
            return 'ambigu'
        return ''
    if _PRODUIT_SUJET.match(c):
        return _voeu_proposition(c[moyen.start():]) if moyen else ''
    if not moyen and _ELEMENT.search(c) and not re.search(_TRAVAIL, c):
        return ''
    restreint = gratuit and _accole(c, (_RESTREINT, _SE_LIMITER), gratuit)
    if _LEVE_BESOIN.search(c) or (nie and _SE_LIMITER.search(c) and not (gratuit and _accole(c, (_RESTREINT,), gratuit))
                                   and nie.start() < _SE_LIMITER.search(c).start()):
        return 'leve' if gratuit else 'preference'
    if _LEVE.search(c) and not restreint and not (payant and refus):
        return 'leve'
    if _CONDITION.match(c) and not _SOUPLE.match(c):
        return 'ambigu'                                      # « S'il y a une IA gratuite, … »: a wish or a test?
    avant = c[:gratuit.start()] if gratuit else ''
    if gratuit and payant and payant.start() < gratuit.start() and (_NIE.search(avant) or _REFUS.search(avant)):
        gratuit = None      # the negation bears on the paid agents named first: « N'utilise aucune IA payante même si
                            # les IA gratuites échouent » refuses them
    if gratuit:
        # The negation bears on the free agents themselves, unless a restriction touches them: it then bears on
        # what comes before (« N'oublie pas d'utiliser uniquement des IA gratuites »).
        if nie and _NIE.search(c[nie.end():gratuit.start()]) and not payant:
            return 'ambigu'
        if _NIE.search(avant) and not restreint:
            return 'leve'
        if _SOUPLE.search(c):
            return 'preference'
        if restreint:
            return 'exigence'
        if _PREFERE.search(c):
            return 'preference'
        if _OBLIGE.search(c) and _SUJET_TRAVAIL.search(c):
            return 'exigence'
        if re.search(r"\b(?:local(?:e|es|aux)?|ollama)\b", c):
            return 'preference'
        return 'ambigu'
    if not (_SUJET_TRAVAIL.search(c) or not payant.group().startswith('payant')):
        return 'ambigu'                                      # « Ce ne doit pas être payant »: the work or the product?
    if nie or _REFUS.search(c):                              # paid agents, or paying, refused
        # « pour éviter les frais » is the reason of the refusal, never a weaker one
        return 'preference' if _SOUPLE.search(c) or _PREFERE.search(c[:payant.start()]) else 'exigence'
    if _EVITE.search(c):
        return 'preference'                                  # « Évite les IA payantes »
    if _PERMIS.search(c) or _RESTREINT.search(c):
        return 'leve'                                        # paid agents allowed, or even asked for
    return 'ambigu'


def _tranche(dits, phrase=False):
    """Combine the clauses of a sentence or the sentences of a message in reading order."""
    if 'exigence' in dits:
        return 'exigence'
    resultat = ''
    for dit in filter(None, dits):
        if dit == 'leve' and phrase and resultat == 'preference':
            continue
        resultat = dit
    return resultat


def _voeu_phrase(phrase):
    """'exigence', 'preference', 'leve', 'ambigu', 'pas_consigne' or '' for one sentence."""
    plate = ' '.join(_plat(phrase).split())
    if plate in _BOUTONS:
        return _BOUTONS[plate]
    if not (_GRATUIT.search(plate) or _PAYANT.search(plate) or _ARGENT.search(plate)):
        return ''
    # A marker alone (« si possible ») goes with the clause about free agents beside it, never across another
    # clause: in « Si possible, corrige le bug, mais n'utilise jamais d'IA payante » it bears on the bug.
    propositions, attente, ferme = [], [], False
    for c in _PROPOSITION.split(plate):
        c = c.strip()
        c = c[_POLI.match(c).end():].strip()
        if _GRATUIT.search(c) or _PAYANT.search(c) or _ARGENT.search(c):
            propositions.append(' '.join((*attente, c)))
            attente, ferme = [], False
        elif c and _seul_repere(c):
            attente.append(c)
        elif c:
            attente, ferme = [], True
    if attente and propositions and not ferme:
        propositions[-1] = ' '.join((propositions[-1], *attente))
    return _tranche([_voeu_proposition(c) for c in propositions], phrase=True)


def _voeu_message(text):
    return _tranche([_voeu_phrase(_PUCE.sub('', raw, count=1))
                     for raw in _PHRASE.split(_CITATION.sub(' citation ', text))])


def voeu_gratuit(*messages):
    """Read the wording alone. Across messages return the last expressed wish (historical API)."""
    wish = ''
    for message in messages:
        found = _voeu_message(message) if isinstance(message, str) else ''
        if found and found != 'pas_consigne':
            wish = '' if found == 'leve' else found
    return wish


def appliquer_voeu(precedent, message, choix=None):
    """Apply a UI decision separately from the editable message. A textual relaxation requires a click."""
    lecture = _voeu_message(message)
    if lecture == 'exigence':
        return lecture
    if choix is not None:      # « Automatique » never erases a preference written in this message
        if choix == 'pas_consigne':
            return 'preference' if lecture == 'preference' else ''
        return {'exigence': 'exigence', 'preference': 'preference'}[choix]
    if precedent == 'exigence':
        return 'ambigu' if lecture else precedent
    if lecture == 'pas_consigne':
        return precedent
    return '' if lecture == 'leve' else lecture or precedent


def _known_access(agent):
    value = getattr(agent, 'subscription', None)
    return value is False or value is True


def _free_agent(agent):
    return getattr(agent, 'subscription', None) is False


def verifier_cout(agent, gratuit):
    """Last check on the actual adapter, including relays, before it can spend anything."""
    strict = gratuit_strict(gratuit) == 'exigence'
    # The generic framing API also accepts plain callables with no access class;
    # an actual adapter declaring an unknown class is never a free or paid permission.
    if hasattr(agent, 'subscription') and not _known_access(agent):
        raise AgentError('unavailable', (EXIGENCE if strict else '') + 'Coût non établi : aucun appel autorisé.')
    if strict and not _free_agent(agent):
        raise AgentError('unavailable', EXIGENCE + 'en attente d’une IA gratuite autorisée.')


def appel_autorise(agent, gratuit, *args, **kwargs):
    verifier_cout(agent, gratuit)
    return agent.run(*args, **kwargs)


@dataclass(frozen=True)
class Model:
    """One model of an agent. ``declared`` is the provider's own words, never a local proof."""
    name: str | None      # as the tool expects it; None: the tool's own default
    level: int
    effort: str
    write_effort: str
    declared: str
    source: str


def described(ident):
    """Label, supplier, access, note, rights and models of an agent, from the central referential."""
    sheet, known = ressources.acces(ident), ressources.referentiel()['modeles']
    models = tuple(Model(m['nom'], known[m['modele']]['niveau'], m['effort'], m['effort_ecriture'],
                         known[m['modele']]['annonce'], known[m['modele']]['sources'][0]) for m in sheet['modeles'])
    return (sheet['libelle'], sheet['societe'], sheet['acces'], sheet['note'], sheet['ecriture'],
            sheet['abonnement'], models, any(m.level == ADVANCED for m in models))


NO_TERMINAL = "Tu n'as ni terminal ni accès réseau."      # true of every agent that reads with tools of its own


class Agent:
    id = label = provider = access = ''
    reading = ''         # said instead of NO_TERMINAL by an agent whose only way to read is a command
    models = ()           # models of the same account, from the central referential
    withdrawn = frozenset()  # models of the referential the tool no longer proposes
    model = None
    advanced = False      # suited to complex reasoning and changes
    can_write = True
    subscription = False  # enabled by default: already paid for by the user
    local = False         # runs on this PC: at equal level, first among free agents when the user wants one
    note = ''
    reads_quota = False   # its status reads the plan itself, without any model call: an early return can be seen

    def status(self):
        raise NotImplementedError

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        """Return (text, data or None, extra cost, usage)."""
        raise NotImplementedError

    @property
    def key(self):
        """What results are remembered under: the agent, and its model when it has several."""
        return f'{self.id}/{self.model or "défaut"}' if self.models else self.id

    def levels(self):
        return sorted(m.level for m in self.models) or [ADVANCED if self.advanced else ECONOMY]

    def offers(self):
        """Names of the models the tool proposes now, without calling any; None when it cannot tell."""
        return None

    def variants(self, level):
        """(level, agent set to this model) for each model still offered from this level up."""
        return [(m.level, self._with(m)) for m in sorted(self.models, key=lambda m: m.level)
                if m.level >= level and m.name not in self.withdrawn]

    def using(self, name):
        """The same agent set to this model name."""
        found = next((m for m in self.models if (m.name or '') == (name or '')), None)
        return self._with(found) if found else self

    def fitted(self, level):
        """The same agent with its first model of this level."""
        found = next((m for m in self.models if m.level == level), None)
        return self._with(found) if found else self

    def _with(self, found):
        same = copy.copy(self)
        same.model, same.effort, same.write_effort = found.name, found.effort, found.write_effort
        return same

    def written_once(self):
        """The same agent, asked for a long answer in one go instead of a draft then a copy."""
        return self

    def lighter(self):
        """The same agent for work whose facts are already gathered: less reflection, when it can."""
        return self

    watch = None      # called with what the tool is really doing, or None for a mere sign of life
    QUIET_S = None    # silence that proves a stall, only for tools known to report continuously

    def watched(self, watch):
        same = copy.copy(self)
        same.watch = watch
        return same

    @staticmethod
    def describe(event):
        """Short French words for one event of the tool, or None."""
        return None

    hosts = ()        # the only addresses its tool may reach from an enclosure
    routes = {}       # made-up addresses, for trials without any provider

    def lent(self):
        """Sign-in files its tool must read; the enclosure lends them read-only, never a copy."""
        return ()

    def tools(self):
        """Folders of programs its tool normally downloads for itself, lent read-only."""
        return ()

    def at_home(self, home):
        """Variables its tool needs in an enclosure whose personal folder is ``home``."""
        return {}

    own_walls = False  # its tool confines its own commands: walls inside walls are impossible, it stays out of ours
    unproven = ''     # why its tool is not used inside the enclosure on trial: no call is spent to find out again

    def kept_out(self):
        return AgentStatus('unavailable', self.unproven) if self.unproven and mxc.enabled() else None

    last = None       # recognises the final event of a tool that does not end by itself in an enclosure

    def _process(self, argv, *, write=False, shared=(), extra=None, **options):
        """Run its tool for one piece of work. ``shared``: other folders it exchanges files in."""
        if self.watch is not None:
            options |= {'watch': self.watch, 'describe': self.describe, 'quiet': self.QUIET_S}
        if self.own_walls or not mxc.enabled():
            ending = {'last': self.last} if self.own_walls else {}
            return run_process(argv, **({'env': child_env(extra)} if extra else {}), **ending, **options)
        try:
            with mxc.AgentWalls(self, argv, options.pop('cwd'), write=write, shared=shared, extra=extra) as walls:
                code, out, err = run_process(walls.argv, env={**child_env(), **walls.env}, cwd=str(walls.home), last=self.last, **options)
                relay = walls.relay
        except OSError as exc:
            raise AgentError('walls', f'Enceinte impossible, rien n’a été lancé : {exc}') from None
        why = mxc.problem(code, err, out)
        if not why and code and relay.refused and not relay.seen:
            why = 'adresse non prévue pour cet outil : ' + ', '.join(sorted(set(relay.refused))[:3])
        if relay.refused:
            telemetrie.note('enceinte', agent=self.id, refus=sorted(set(relay.refused))[:10])
        if why:
            raise AgentError('walls', 'L’enceinte empêche ce travail, l’IA n’est pas en cause : ' + why)
        return code, out, err

    def run(self, prompt, *, cwd, mode=READ, schema=None, timeout=1200.0, cancel=None):
        if mode == WRITE and not self.can_write:
            raise AgentError('failed', f'{self.label} ne modifie pas de fichiers.')
        start = time.monotonic()
        prompt = redact_secrets(prompt)     # one door for every provider
        if self.reading:
            prompt = prompt.replace(NO_TERMINAL, self.reading)
        text, data, cost, usage = self._run(prompt, str(cwd), mode, schema, timeout, cancel)
        if schema is not None:
            try:
                # A provider-confirmed output truncation can leave a complete
                # nested object inside an incomplete root. Never parse that as
                # the requested answer or misdiagnose it as an arbitrary schema error.
                if (usage or {}).get('truncated') is True or (usage or {}).get('done_reason') == 'length':
                    raise AgentError('output_limit', 'Réponse structurée tronquée par la limite de sortie du modèle.')
                data = data if data is not None else extract_object(text)
                check_schema(data, schema)
            except AgentError as exc:
                if exc.kind in ('invalid', 'output_limit'):
                    # No body/JSON is attached to the exception. The framing adapter
                    # can account for the response that actually failed the schema.
                    exc.answer_measure = {'agent': self.id, 'model': str((usage or {}).get('model') or ''),
                                          'duration_s': time.monotonic() - start,
                                          'usage': usage or {}, 'cost': cost}
                    exc.answer_length = len(text) if isinstance(text, str) else None
                raise
        return AgentResult(self.id, text, data, time.monotonic() - start, cost, usage,
                           str(usage.get('model') or ''))


class ClaudeAgent(Agent):
    id = 'claude'
    # Aliases follow the provider's current versions; the answer says which one really worked.
    label, provider, access, note, can_write, subscription, models, advanced = described('claude')
    QUIET_S = 600.0
    CREDIT_MARGIN = 0.9  # with paid credits on the account, stop well before them

    def __init__(self, executable=None, model='opus', effort='high', write_effort='medium'):
        self.executable = executable or shutil.which('claude')
        self.model = model
        self.effort = effort
        self.write_effort = write_effort
        self._limits = None  # last ``rate_limit_info`` reported by a real call
        self._origin = self
        self.once = False    # long answers: plain JSON, checked here, instead of a draft then a copy
        self._memory = None
        self.unkept = False

    def remember_in(self, path):
        """Keep the last reported limits across restarts; expired windows are ignored."""
        self._memory = Path(path)
        saved = load_kept(self._memory)
        try:
            self.read_limits(saved)
            self._limits = saved or None
        except (TypeError, ValueError, AttributeError, OSError, OverflowError):
            telemetrie.note('fichier_illisible', fichier=self._memory.name, motif='format')

    def status(self):
        if not self.executable:
            return AgentStatus('absent', 'Claude Code introuvable.')
        try:
            _, out, _ = run_process([self.executable, 'auth', 'status'], timeout=30)
            info = extract_object(out)
        except AgentError as exc:
            return AgentStatus('unknown', str(exc))
        if not info.get('loggedIn'):
            return AgentStatus('signed_out', 'Connexion requise : claude auth login')
        method = str(info.get('authMethod', ''))
        if 'claude.ai' not in method.lower() and 'oauth' not in method.lower():
            return AgentStatus('unavailable', 'Connexion facturée à l’usage refusée : '
                               'utilisez la connexion par abonnement.')
        state = self.read_limits(self._limits)
        return replace(state, detail=state.detail + UNKEPT) if self.unkept else state

    @staticmethod
    def describe(event):
        if event.get('type') == 'assistant':
            for block in (event.get('message') or {}).get('content') or []:
                if block.get('type') == 'tool_use':
                    return _doing(block.get('name'), block.get('input') or {})
        block = (event.get('event') or {}).get('content_block') or {}
        return {'thinking': 'Réfléchit', 'text': 'Rédige sa réponse'}.get(block.get('type'))

    def written_once(self):
        same = copy.copy(self)
        same.once = True
        return same

    def lighter(self):
        same = self.written_once()
        same.effort = self.write_effort    # 'low' was measured: faster, but it lost order rules and dependencies
        return same

    def read_limits(self, info, now=None):
        """Availability from the limits Claude attached to its last answer."""
        ready = f'Connecté par abonnement. Modèle : {self.model}, réflexion {_EFFORTS.get(self.effort, self.effort)}.'
        if not info:
            return AgentStatus('ready', ready, 'Communiqué après le premier appel')
        now = now or time.time()
        if info.get('lu_a'):   # Claude only says it when answering: use made elsewhere since then is unknown
            ready += f' Quota lu à sa dernière réponse, le {datetime.fromtimestamp(info["lu_a"]).strftime("%d/%m à %H:%M")} : votre usage depuis n’y figure pas.'
        windows = {k: w for k, w in (info.get('unifiedWindows') or {}).items()
                   if (w.get('resetsAt') or 0) > now}
        names = {'five_hour': '5 h', 'seven_day': 'semaine'}
        quota = ' · '.join(f"{names.get(k, k)} : {_quota_display(w.get('utilization'), fraction=True)}{_renouvele(w)}"
                           for k, w in windows.items()) or 'Renouvelé depuis le dernier appel'
        used = max((w.get('utilization') or 0 for w in windows.values()), default=None)
        paid = {'rejected': False, 'allowed': True, 'allowed_warning': True}.get(
            info.get('overageStatus'))
        reset = info.get('resetsAt')
        if info.get('status') == 'rejected' and (reset or 0) > now:
            return AgentStatus('quota', f'Forfait épuisé. Disponible le {_when(reset)}.',
                               quota, reset, paid)
        near = [w for w in windows.values() if (w.get('utilization') or 0) >= self.CREDIT_MARGIN]
        if near and paid is not False:
            reset = max(w['resetsAt'] for w in near)
            return AgentStatus('quota', 'Suspendu avant des crédits payants. Disponible le '
                               f'{_when(reset)}.', quota, reset, paid)
        return AgentStatus('ready', ready, quota, None, paid, used=used)

    hosts = ('api.anthropic.com',)

    @staticmethod
    def _sign_in():
        return Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude') / '.credentials.json'

    def lent(self):
        return (self._sign_in(),)

    def at_home(self, home):
        return {'CLAUDE_CONFIG_DIR': str(self._sign_in().parent), 'CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC': '1',
                'DISABLE_AUTOUPDATER': '1'}

    def _expires(self):
        """When the sign-in must be renewed; only this date is read. None: unknown."""
        try:
            return float(json.loads(self._sign_in().read_bytes())['claudeAiOauth']['expiresAt']) / 1000
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def _renew(self, timeout):
        """An enclosed tool cannot renew its sign-in: the official tool does it outside, before, without any tool nor project."""
        if not mxc.enabled() or self.routes:
            return
        with self._renewing:
            due = self._expires()
            left = math.inf if due is None else due - time.time()
            # The tool only renews at the last moment: asked once early, then again when it cannot refuse.
            if left > timeout + 300 or due in self._asked and left > 240:
                return
            self._asked.add(due)
            with tempfile.TemporaryDirectory(prefix='aic-appel-', ignore_cleanup_errors=True) as empty:
                run_process([self.executable, '-p', '--model', 'haiku', '--tools', '', '--restricted', '--strict-mcp-config',
                             '--no-session-persistence'], stdin='ok', cwd=empty, timeout=90)
            again = self._expires()
            telemetrie.note('connexion', agent=self.id, renouvelee=bool(again and again > due))

    _renewing, _asked = threading.Lock(), set()

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        known = self.read_limits(self._limits)
        if not known.ready:
            raise AgentError('quota', known.detail, reset_at=known.reset_at)
        tools = 'Read,Grep,Glob' + (',Edit,Write' if mode == WRITE else '')
        argv = [self.executable, '-p', '--output-format', 'stream-json', '--include-partial-messages',
                '--verbose', '--restricted',
                '--strict-mcp-config', '--no-session-persistence', '--tools', tools,
                '--permission-mode', 'acceptEdits' if mode == WRITE else 'dontAsk',
                '--model', self.model,
                '--effort', self.write_effort if mode == WRITE else self.effort]
        if schema is not None and self.once:
            prompt += ('\n\n--- FORMAT ---\nYour whole reply is one JSON object matching this schema, written once, with no '
                       'text around it. Do not draft it beforehand.\n' + json.dumps(schema))
        elif schema is not None:
            argv += ['--json-schema', json.dumps(schema)]
        self._renew(timeout)
        code, out, err = self._process(argv, stdin=prompt, cwd=cwd, write=mode == WRITE, timeout=timeout, cancel=cancel)
        messages = [m for m in json_lines(out) if m.get('type') != 'stream_event']
        if not messages:
            raise _failure(err or out, 'Réponse illisible de Claude.')
        answer = next((m for m in reversed(messages) if m.get('type') == 'result'), {})
        limits = [m['rate_limit_info'] for m in messages
                  if m.get('type') == 'rate_limit_event' and isinstance(m.get('rate_limit_info'), dict)]
        if limits:
            self._limits = self._origin._limits = {**limits[-1], 'lu_a': time.time()}
            if self._memory is not None:
                try:
                    keep(self._memory, self._limits)
                    self._origin.unkept = False
                except OSError:
                    self._origin.unkept = True   # said with the status; the next call reports the limits again
        if any(info.get('isUsingOverage') for info in limits):
            raise AgentError('cost', 'Claude a utilisé des crédits payants : agent arrêté. '
                             'Désactivez « usage credits » dans claude.ai.')
        text = str(answer.get('result') or '')
        if code or answer.get('is_error') or not answer:
            problem = _failure(text or err, 'Claude a échoué.')
            state = self.read_limits(self._limits)
            if state.state == 'quota':
                problem = AgentError('quota', state.detail, reset_at=state.reset_at)
            elif problem.kind == 'auth' and mxc.enabled() and (self._expires() or math.inf) < time.time():
                problem = AgentError('transient', 'La connexion de Claude a expiré pendant ce travail ; elle est renouvelée au prochain appel.')
            raise problem
        models = answer.get('modelUsage') or {}
        main = max(models, key=lambda m: models[m].get('outputTokens') or 0, default='')
        usage = {**(answer.get('usage') or {}), 'model': main}
        # total_cost_usd is a list-price estimate, not a bill. Only the explicit
        # "no overage" flag proves that the subscription covered the call.
        covered = bool(limits) and all(info.get('isUsingOverage') is False for info in limits)
        data = answer.get('structured_output')
        if schema is not None and self.once:
            # An empty list left out must not cost the whole answer; anything else is still refused.
            data = extract_object(text)
            for key in set(schema.get('required', ())) - set(data):
                if schema['properties'][key].get('type') == 'array':
                    data[key] = []
        return text, data, 0.0 if covered else None, usage


class CodexAgent(Agent):
    id = 'codex'
    reads_quota = True
    label, provider, access, note, can_write, subscription, models, advanced = described('codex')
    CREDIT_MARGIN = 90  # with paid credits on the account, stop well before them
    # It has no reading tool: told « no terminal », most of its refused developments of 27-28/12/2026 had read
    # nothing, and its reviews worked from extracts. What a command may touch is held by its MXC sandbox, never by these words.
    reading = ("Tu n'as pas accès au réseau. Ton outil de commande est autorisé pour lire et chercher dans le dossier de travail : "
               "c'est ton seul moyen de lecture (PowerShell : `Get-Content -Encoding UTF8`, `Select-String`, `Get-ChildItem` ; "
               "ni rg ni Python). Lis ainsi AGENTS.md et le code concerné avant de conclure, même si une tentative précédente "
               "dit la lecture impossible. N'y lance ni test, ni compilation, ni installation, et n'y écris rien : "
               "pour modifier un fichier, emploie ton outil de modification.")

    def __init__(self, executable=None, model=None, effort='high'):
        self.executable = executable or self.find()
        self.model = model
        self.effort = self.write_effort = effort

    @staticmethod
    def find():
        found = shutil.which('codex')
        if found:
            return found
        base = os.environ.get('LOCALAPPDATA', '')
        candidates = glob.glob(os.path.join(base, 'OpenAI', 'Codex', 'bin', '*', 'codex.exe'))
        return max(candidates, key=os.path.getmtime) if candidates else None

    def rate_limits(self, timeout=25.0):
        return self._ask_server('account/rateLimits/read', timeout)

    def offers(self):
        return [m['model'] for m in self._ask_server('model/list', 25.0, {}).get('data', []) if m.get('model')]

    def _ask_server(self, method, timeout, params=None):
        """Ask the local Codex app-server; no model call, no consumption."""
        proc, job = _launch([self.executable, *self._closed, 'app-server'], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=child_env())
        timer = threading.Timer(timeout, proc.kill)
        timer.start()

        def send(message):
            proc.stdin.write((json.dumps(message) + '\n').encode())
            proc.stdin.flush()

        try:
            send({'id': 1, 'method': 'initialize', 'params': {'clientInfo': {
                'name': 'ai_coordinator', 'title': 'AI Coordinator', 'version': '0.4.0'}}})
            for line in proc.stdout:
                message = next(json_lines(line.decode('utf-8', 'replace')), {})
                if message.get('id') == 1:
                    send({'method': 'initialized'})
                    send({'id': 2, 'method': method, **({} if params is None else {'params': params})})
                elif message.get('id') == 2:
                    if 'result' not in message:
                        raise AgentError('failed', 'Quota Codex non communiqué.')
                    return message['result']
        except OSError:
            pass
        finally:
            timer.cancel()
            proc.kill()
            if job is not None:
                job.terminate()
                job.close()
            proc.wait(timeout=10)
            proc.stdin.close()
            proc.stdout.close()
        raise AgentError('failed', 'Quota Codex illisible.')

    def status(self):
        if not self.executable:
            return AgentStatus('absent', 'Codex introuvable.')
        try:
            _, out, err = run_process([self.executable, 'login', 'status'], timeout=30)
            if 'chatgpt' not in (out + err).lower():
                return AgentStatus('signed_out', 'Connexion ChatGPT requise : codex login')
            answer = self.rate_limits()
        except AgentError as exc:
            return AgentStatus('unknown', str(exc))
        state = self.read_limits(answer)
        # Exhausted or not: no date is promised for a return that would not happen. Its quota stays shown.
        if state.state in ('ready', 'quota') and os.name == 'nt' and not mxc.enabled():
            return replace(state, state='unavailable', detail=self.EXPOSED, reset_at=None)
        return state

    @classmethod
    def read_limits(cls, answer):
        limits = answer.get('rateLimits') or {}
        windows = [w for w in (limits.get('primary'), limits.get('secondary')) if w]
        if not windows:
            return AgentStatus('unknown', 'Quota Codex non communiqué.')
        worst = max(windows, key=lambda w: w.get('usedPercent', 0))
        used = worst.get('usedPercent', 0)
        reset = worst.get('resetsAt')
        names = {300: '5 h', 10080: 'semaine'}
        quota = ' · '.join(
            f"{names.get(w.get('windowDurationMins'), 'période')} : {_quota_display(w.get('usedPercent'))}{_renouvele(w)}"
            for w in windows)
        until = f' Disponible le {_when(reset)}.' if reset else ''
        if (used >= 100 or answer.get('ordinaryUsageAllowed') is False
                or limits.get('rateLimitReachedType')):
            return AgentStatus('quota', 'Forfait épuisé.' + until, quota, reset)
        credits = limits.get('credits')
        # Missing or malformed billing flags are not proof that no credits exist.
        paid = None
        if isinstance(credits, dict):
            flags = (credits.get('hasCredits'), credits.get('unlimited'))
            if any(flag is True for flag in flags):
                paid = True
            elif all(flag is False for flag in flags):
                paid = False
        if paid is not False and used >= cls.CREDIT_MARGIN:
            return AgentStatus('quota', 'Suspendu avant des crédits payants.' + until, quota, reset)
        return AgentStatus('ready', 'Connecté avec ChatGPT.', quota, reset, paid, used=used / 100)

    @staticmethod
    def describe(event):
        item = event.get('item') or {}
        kind = item.get('type')
        if kind == 'command_execution':
            return _doing('command', {'command': item.get('command')})
        if kind == 'file_change':
            return _doing('edit', {'path': next((c.get('path') for c in item.get('changes') or []), '')})
        return {'reasoning': 'Réfléchit', 'agent_message': 'Rédige sa réponse'}.get(kind)

    own_walls = True

    @staticmethod
    def last(event):      # one time in ten (25/12/2026), its program never ends after its answer: the answer was lost
        return event.get('type') in ('turn.completed', 'turn.failed')

    # Its light sandbox was tried on 25/12/2026: commands read the sign-in files and reach the Internet. « elevated » opens
    # the user's folders to other accounts. Without any, it refuses every command. Only its MXC holds.
    EXPOSED = ('Codex attend la protection MXC, désactivée. Sans elle, ses commandes pourraient lire vos fichiers de connexion. '
               'Pour l’utiliser : Paramètres, « Protection MXC », puis rouvrir AI Coordinator.')
    _shielded = set()     # executables whose sandbox was seen starting
    # Its account's connectors and modules come along even when the user's settings are ignored, and act outside any
    # sandbox. The user's own Codex is not touched: these words only bind the programs started here.
    CLOSED = ('apps', 'plugins', 'remote_plugin', 'hooks', 'skill_mcp_dependency_install')
    # Its request also carried the names and folders of the user's own skills (26/12/2026).
    _closed = [*(word for name in CLOSED for word in ('--disable', name)), '-c', 'skills.include_instructions=false']

    def _carries_skills(self, cwd):
        """Codex keeps silent about a setting it does not know: what it would really send is read, on this PC, without any call."""
        code, out, _ = run_process([self.executable, *self._closed, 'debug', 'prompt-input', 'ESSAI'], cwd=cwd, timeout=30)
        try:
            names = [d.name for d in (Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex') / 'skills').iterdir()]
        except OSError:
            names = []
        return bool(code) or 'ESSAI' not in out or '<skills_instructions>' in out or any(name in out for name in names if len(name) > 6 and name[0] != '.')

    def _shield(self, mode):
        """Its own sandbox, always named since the user's settings are not read: this project and Windows only, no network."""
        if os.name != 'nt':
            return ['-s', 'workspace-write' if mode == WRITE else 'read-only']
        files = {':minimal': 'read', str(Path(self.executable).parent): 'read'}      # the latter: its own patch tool
        listed = ','.join(f'{json.dumps(k)}={json.dumps(v)}' for k, v in files.items())
        return ['-c', 'windows.sandbox="mxc"', '-c', 'default_permissions="mission"',
                '-c', 'permissions.mission.filesystem={%s,":workspace_roots"={"."="%s"}}' % (listed, 'write' if mode == WRITE else 'read'),
                '-c', 'permissions.mission.network={enabled=false}']

    def _check_shield(self):
        """Codex's own free trial of its sandbox: a call would be wasted if it did not start."""
        if os.name != 'nt' or self.executable in self._shielded:
            return
        if not mxc.enabled():
            raise AgentError('unavailable', self.EXPOSED)
        code, out, _ = run_process([self.executable, *self._closed, 'features', 'list'], timeout=30)
        shut = {words[0] for words in map(str.split, out.splitlines()) if words and words[-1] == 'false'}
        if code or not shut.issuperset(self.CLOSED):      # another version may name them differently: never guessed
            raise AgentError('unavailable', 'Cette version de Codex ne permet pas de fermer ses connecteurs et modules personnels : il n’est pas appelé.')
        with tempfile.TemporaryDirectory(prefix='aic-appel-', ignore_cleanup_errors=True, dir=mxc.folder()) as empty:
            code, out, err = run_process([self.executable, '-c', 'windows.sandbox="mxc"', 'sandbox', '--permission-profile',
                                          ':workspace', '--', 'cmd.exe', '/d', '/c', 'echo PROTEGE'], cwd=empty, timeout=60)
            private = not code and 'PROTEGE' in out and self._carries_skills(empty)
        if private:
            raise AgentError('unavailable', 'Cette version de Codex transmettrait vos compétences personnelles : il n’est pas appelé.')
        if code or 'PROTEGE' not in out:
            why = redact_secrets((err or out).strip())[-200:] or f'code {code}'
            raise AgentError('unavailable', f'La protection de Codex ne démarre pas, il n’est pas appelé : {why}')
        self._shielded.add(self.executable)

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        state = self.status()
        if not state.ready:
            kinds = {'quota': 'quota', 'signed_out': 'auth', 'absent': 'unavailable', 'unavailable': 'unavailable'}
            raise AgentError(kinds.get(state.state, 'failed'), state.detail,
                             reset_at=state.reset_at)
        self._check_shield()
        with tempfile.TemporaryDirectory(prefix='aic-codex-', dir=mxc.folder(), ignore_cleanup_errors=True) as tmp:
            last = os.path.join(tmp, 'last.txt')
            argv = [self.executable, 'exec', *self._closed, '--json', '--ephemeral', '--ignore-user-config',
                    '--skip-git-repo-check', '-C', cwd, '-o', last,
                    # Otherwise Codex writes this folder in the user's own settings. Not trusted: nothing the project holds sets it up.
                    '-c', 'projects={%s={trust_level="untrusted"}}' % json.dumps(str(cwd)),
                    *self._shield(mode), '-c', 'shell_environment_policy.inherit="core"',
                    # The user's own Git settings are out of its reach, and Git then refuses everything.
                    '-c', 'shell_environment_policy.set={GIT_CONFIG_GLOBAL="NUL"}',
                    '-c', f'model_reasoning_effort="{self.write_effort if mode == WRITE else self.effort}"',
                    '-c', 'service_tier="default"', '-c', 'web_search="disabled"']
            if self.model:
                argv += ['-m', self.model]
            if schema is not None:
                path = os.path.join(tmp, 'schema.json')
                Path(path).write_text(json.dumps(schema), encoding='utf-8')
                argv += ['--output-schema', path]
            code, out, err = self._process(argv + ['-'], stdin=prompt, cwd=cwd,
                                         timeout=timeout, cancel=cancel)
            usage, problem, failed, said = {}, '', False, ''
            for event in json_lines(out):
                item = event.get('item') or {}
                if item.get('type') == 'mcp_tool_call' and item.get('server') != 'codex':
                    raise AgentError('failed', 'Codex a employé un connecteur extérieur, qui aurait dû être fermé : sa réponse est refusée.')
                if event.get('type') == 'item.completed' and item.get('type') == 'agent_message':
                    said = str(item.get('text') or '')
                if event.get('type') == 'turn.completed':
                    usage = event.get('usage') or {}
                elif event.get('type') == 'turn.failed':
                    problem, failed = event.get('error') or 'Tour interrompu.', True
                elif event.get('type') == 'error':
                    problem = problem or event
            if code or failed:
                error = _failure(problem or err, 'Codex a échoué.')
                if error.kind == 'quota' and not error.reset_at:
                    error.reset_at = self.status().reset_at
                raise error
            try:
                text = Path(last).read_text(encoding='utf-8')
            except OSError:
                text = ''
            text = text or said      # closed before it wrote its file: its last message is the same text
            if not text:
                raise AgentError('invalid', 'Codex n’a rendu aucune réponse.')
        # Without paid credits on the account, no extra spending is possible.
        return text, None, 0.0 if state.paid_credits is False else None, usage


class OpenCodeAgent(Agent):
    id = 'opencode'
    blind = True             # its limit is only known from a refusal: the pool keeps the date given
    label, provider, access, note, can_write, subscription, models, advanced = described('opencode')

    # Six paired synthetic controls under MXC on 31/12/2026, 6/6 with
    # all seeded defects found, zero cost. A remote SKU has no local digest:
    # expire the narrow evidence and never promote the declared model level.
    BOUNDED_CONTROL_PROOF = {'model': 'opencode/deepseek-v4.1-flash-free',
                             'passed': 6, 'total': 6, 'cost': 0,
                             'verified_at': '2026-12-31T16:01:19Z',
                             'valid_until': '2027-01-07T16:01:19+00:00'}

    def bounded_review_variant(self):
        proof = self.BOUNDED_CONTROL_PROOF
        model = proof['model']
        if (self.subscription is not False or proof['passed'] != proof['total'] or proof['total'] != 6
                or proof['cost'] != 0 or time.time() >= datetime.fromisoformat(proof['valid_until']).timestamp()
                or not model.endswith('-free') or model not in {m.name for m in self.models}
                or model in getattr(self, 'withdrawn', set())):
            return None
        candidate = self.using(model)
        return candidate if candidate.model == model else None

    def __init__(self, executable=None, model=None):
        self.model = model or self.models[0].name
        if not all(name.endswith('-free') for name in (self.model, *(m.name for m in self.models))):
            raise ValueError('Seuls les modèles gratuits « -free » sont autorisés.')
        self.executable = executable or self.find()

    @staticmethod
    def find():
        path = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs',
                            'ai.opencode.desktop', 'opencode-cli.exe')
        return path if os.path.isfile(path) else shutil.which('opencode')

    def status(self):
        if not self.executable:
            return AgentStatus('absent', 'OpenCode introuvable.')
        try:
            offered = self.offers()
        except AgentError as exc:
            return AgentStatus('unknown', str(exc))
        self.withdrawn = {m.name for m in self.models} - set(offered)
        if len(self.withdrawn) == len(self.models):
            return AgentStatus('unavailable', 'Ces modèles ne sont plus proposés gratuitement.')
        return AgentStatus('ready', 'Modèle gratuit proposé ; sa limite n’est connue qu’au refus.', 'Non communiqué')

    def offers(self):
        _, out, _ = run_process([self.executable, 'models'], timeout=60)
        return [name for name in out.split() if name.endswith('-free')]

    def discover_agents(self):
        """Inventory configured OpenCode agents and declared permissions, never model outputs."""
        code, out, _ = run_process([self.executable, 'debug', 'agents'], timeout=30)
        if code:
            raise AgentError('unavailable', 'OpenCode ne peut pas énumérer ses agents configurés.')
        try:
            rows = json.loads(out)
        except (TypeError, json.JSONDecodeError):
            raise AgentError('failed', 'OpenCode a renvoyé une liste d’agents illisible.') from None
        if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
            raise AgentError('failed', 'OpenCode a renvoyé un inventaire d’agents invalide.')

        agents_found = []
        for row in rows:
            ident = row.get('id')
            if not isinstance(ident, str) or not ident.strip():
                raise AgentError('failed', 'OpenCode a renvoyé un agent sans identifiant.')
            permissions = row.get('permissions', [])
            if not isinstance(permissions, list) or any(not isinstance(rule, dict) for rule in permissions):
                raise AgentError('failed', 'OpenCode a renvoyé des permissions d’agent illisibles.')
            actions = {rule.get('action', '').casefold() for rule in permissions
                       if rule.get('effect') == 'allow' and isinstance(rule.get('action'), str)}
            capabilities = set()
            if actions & {'read', 'glob', 'grep', 'list'}:
                capabilities.add('lecture')
            if actions & {'edit', 'write'}:
                capabilities.add('écriture')
            if actions & {'bash', 'terminal'}:
                capabilities.add('exécution de commande')
            if actions & {'task', 'delegate'}:
                capabilities.add('délégation')
            model = row.get('model')
            if isinstance(model, dict):
                provider = model.get('providerID')
                name = model.get('model') or model.get('id')
                model = f'{provider}/{name}' if isinstance(provider, str) and isinstance(name, str) else None
            if not isinstance(model, str):
                model = None
            agents_found.append({
                'id': ident,
                'mode': row.get('mode') if isinstance(row.get('mode'), str) else None,
                'model': model,
                'declared_capabilities': sorted(capabilities),
                'capability_evidence': 'permissions OpenCode déclarées, non qualifiées',
                'qualified_for': [],
            })

        return sorted(agents_found, key=lambda row: row['id'])

    @staticmethod
    def describe(event):
        part = event.get('part') or {}
        if event.get('type') == 'tool_use':
            return _doing(part.get('tool'), (part.get('state') or {}).get('input') or {})
        return {'step_start': 'Réfléchit', 'text': 'Rédige sa réponse'}.get(event.get('type'))

    hosts = ('opencode.ai', 'models.opencode.ai')
    settings = {}

    def tools(self):       # its search program: without it, a search never ends
        found = shutil.which('rg')
        kept = Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache') / 'opencode/bin/ripgrep'
        return (Path(found).parent,) if found else tuple(p.parent for p in sorted(kept.glob('*/rg.exe'), key=os.path.getmtime)[-1:])

    def at_home(self, home):
        # Its terminal helper cannot open its own pipe from an enclosure: told absent, it is not waited for.
        return {'OPENCODE_PTY_BIN': str(Path(home) / 'aucun.exe'), 'OPENCODE_DISABLE_AUTOUPDATE': '1', 'CI': '1',
                **{f'XDG_{k}_HOME': str(Path(home) / k.lower()) for k in ('DATA', 'CONFIG', 'CACHE', 'STATE')}}

    @staticmethod
    def last(event):
        return event.get('type') == 'step_finish' and (event.get('part') or {}).get('reason') == 'stop'

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        # Closed unless named: a tool that changes its name, or comes from a module, stays closed.
        permission = {'*': 'deny', **dict.fromkeys(('read', 'glob', 'grep', 'list'), 'allow'), 'external_directory': 'deny',
                      'edit': 'allow' if mode == WRITE else 'deny'}
        if schema is not None:
            prompt += ('\n\nRéponds uniquement par un objet JSON conforme à ce schéma, '
                       'sans texte autour :\n' + json.dumps(schema, ensure_ascii=False))
        argv = [self.executable, 'run', '--standalone', '--format', 'json', '-m', self.model]
        rules = [str(p) for p in (Path(cwd) / 'AGENTS.md', Path(cwd) / 'CLAUDE.md') if p.is_file() and not p.is_symlink()][:1]
        with tempfile.TemporaryDirectory(prefix='aic-appel-', ignore_cleanup_errors=True) as empty:
            # Neither the project's settings, modules and servers, nor the user's own: only what is written here.
            alone = {} if mxc.enabled() else {'XDG_CONFIG_HOME': empty}
            code, out, err = self._process(argv, stdin=prompt, cwd=cwd, write=mode == WRITE,
                                         extra={'OPENCODE_CONFIG_CONTENT': json.dumps({'permission': permission, 'instructions': rules, **self.settings}),
                                                'OPENCODE_DISABLE_PROJECT_CONFIG': '1', **alone},
                                         timeout=timeout, cancel=cancel)
        messages, cost, usage, problem = {}, 0.0, {}, ''
        for event in json_lines(out):
            part = event.get('part') or {}
            if event.get('type') == 'text':
                messages.setdefault(part.get('messageID'), []).append(str(part.get('text', '')))
            elif event.get('type') == 'step_finish':
                cost += float(part.get('cost') or 0)
                for key in ('input', 'output', 'reasoning'):
                    usage[key] = usage.get(key, 0) + int((part.get('tokens') or {}).get(key) or 0)
            elif event.get('type') == 'error':
                problem = event.get('error') or 'Erreur sans motif.'
        if cost > 0:
            raise AgentError('cost', f'Coût signalé ({cost}) : agent arrêté.')
        if problem or code:
            raise _failure(problem or err, 'OpenCode a échoué.')
        if not messages:
            raise AgentError('invalid', 'Aucune réponse.')
        return '\n'.join(list(messages.values())[-1]), None, 0.0, usage


from local_agents import AntigravityAgent, OllamaAgent  # noqa: F401


ADAPTERS = {'claude': ClaudeAgent, 'codex': CodexAgent, 'antigravity': AntigravityAgent,
            'opencode': OpenCodeAgent, 'ollama': OllamaAgent}




def default_agents():
    return [ADAPTERS[sheet['adaptateur']]() for sheet in ressources.raccordes()]


@dataclass(frozen=True)
class Choice:
    """An agent ready to run, with the facts that led to it."""
    agent: Agent
    level: int
    reason: str


class AgentPool:
    """User preferences, cached availability and competence-based selection."""

    TTL_S = 120.0
    TEMPORARY_FAILURE_S = 15.0
    FAILURE_CACHE_S = 1800.0
    FRESH_DAYS = 60             # older results stay on record but no longer weigh
    ENOUGH, GAP = 10, 0.5       # results needed on each side, and difference of success rate, before it weighs
    PROVEN = 0.8                # share of usable answers that qualifies a free model one level higher
    TIMED, SLOW, SLOW_MIN_S = 5, 2, 300.0      # unusually slow: twice its longest success out of five or more, and five minutes
    STREAK, STREAK_DAYS = 2, 7  # as many work failures in a row, this recent, send an agent behind the others

    def __init__(self, settings_path, agents=None):
        self.path = Path(settings_path)
        self.agents = {a.id: a for a in (agents if agents is not None else default_agents())}
        self._cache = {}
        self._allowed = None     # last permissions read
        self._bad_results_noted = False
        self._lock = threading.RLock()
        for agent in self.agents.values():
            if isinstance(agent, ClaudeAgent):
                agent.remember_in(self.path.with_name('quota-claude.json'))

    # What an agent did with real work. Quotas and outages say nothing about its competence.
    WORK_FAILURES = ('invalid', 'failed', 'timeout', 'output_limit')

    @staticmethod
    def _checked_results(raw):
        """An optional performance journal must not stop work or manufacture evidence."""
        def number(value):
            if type(value) not in (int, float):
                return False
            try:
                return math.isfinite(value) and value >= 0
            except OverflowError:
                return False

        def valid_row(row):
            if not isinstance(row, dict) or type(row.get('ok')) is not bool or not number(row.get('at')):
                return False
            if row['at'] > time.time() + 60:
                return False
            duration, model = row.get('duration_s'), row.get('model')
            if duration is not None and not number(duration) or model is not None and not isinstance(model, str):
                return False
            attempt = row.get('attempt')
            return (attempt is None or isinstance(attempt, list) and len(attempt) == 3
                    and isinstance(attempt[0], str) and bool(attempt[0])
                    and all(type(n) is int and n > 0 for n in attempt[1:]))

        valid, bad, identities = {}, set(), {}
        for key, rows in raw.items():
            name, sep, kind = key.rpartition(':')
            if not sep or not name.split('/')[0] or kind not in ('read', 'write') or not isinstance(rows, list) or not all(map(valid_row, rows)):
                bad.add(key)
                continue
            valid[key] = [{**r, 'duration_s': r.get('duration_s'), 'model': r.get('model') or ''} for r in rows]
            for row in valid[key]:
                if row.get('attempt') is not None:
                    identity = tuple(row['attempt'])
                    if identity in identities:
                        bad.update((key, identities[identity]))
                    identities[identity] = key
        # A damaged series cannot establish a streak or a qualification; valid peers remain usable.
        return {key: rows for key, rows in valid.items() if key not in bad}, bool(bad)

    def _results(self):
        raw = load_kept(self.path.with_name('resultats-agents.json')) or {}
        results, bad = self._checked_results(raw)
        if bad and not self._bad_results_noted:
            telemetrie.note('fichier_illisible', fichier='resultats-agents.json', motif='observations invalides')
        self._bad_results_noted = bad
        return results

    def record(self, agent_id, *, write, duration_s=None, error=None, model='', attempt=None):
        """Keep the last ten outcomes of an agent, apart for reading and writing."""
        if error is not None and error.kind not in self.WORK_FAILURES:
            return
        with self._lock:
            results = self._results()
            key = f"{agent_id}:{'write' if write else 'read'}"
            identity = list(attempt) if attempt is not None else None
            if identity is not None and any(r.get('attempt') == identity for rows in results.values() for r in rows):
                return      # a repeated journal event must not become a second score
            results[key] = [*results.get(key, []), {
                'ok': error is None, 'at': time.time(), 'duration_s': duration_s, 'model': model,
                'why': '' if error is None else error.kind,
                **({'attempt': identity} if identity is not None else {})}][-10:]
            self._save_results(results)

    def _save_results(self, results):
        try:
            path = self.path.with_name('resultats-agents.json')
            raw = load_kept(path)
            if raw is not None and self._checked_results(raw)[1]:
                # keep() already preserves malformed top-level JSON. Preserve valid JSON
                # with damaged nested records too, before replacing only its usable series.
                original = path.read_bytes()
                archive = path.with_name(f'{path.name}.abime-{hashlib.sha256(original).hexdigest()}')
                if not archive.exists() or archive.read_bytes() != original:
                    archive.write_bytes(original)     # exactly one backup for a repeated failure to save
                    if archive.read_bytes() != original:
                        raise OSError('Sauvegarde du journal incomplète')
            keep(path, results, indent=1)
        except OSError:
            pass  # a preference only, and already recorded: the mission does not depend on it

    def refute(self, key, why):
        """The last writing of ``key``, accepted when it was made, was found wrong by the checks."""
        with self._lock:
            results = self._results()
            rows = results.get(f'{key}:write') or []
            if rows and rows[-1]['ok']:
                rows[-1] = {**rows[-1], 'ok': False, 'why': why}
                self._save_results(results)

    def refute_call(self, agent_id, attempt, why):
        """Refute only the exact written attempt, never another mission or an unassociated legacy row."""
        identity = list(attempt)
        with self._lock:
            results = self._results()
            matches = [(key, index) for key, rows in results.items()
                       if key.endswith(':write') and key.rsplit(':', 1)[0].split('/')[0] == agent_id
                       for index, row in enumerate(rows) if row.get('attempt') == identity]
            if len(matches) != 1:
                return
            key, index = matches[0]
            row = results[key][index]
            if row['ok']:
                results[key][index] = {**row, 'ok': False, 'why': why}
                self._save_results(results)

    def observed(self, agent_id, write=None):
        """{model or '': (successes, attempts, median seconds)} really measured here,
        all work together, or only what was written (True) or read (False).

        Results that are too old, or that came from an earlier version behind the same name, are kept
        on record but not counted: they say nothing sure about what would answer now.
        """
        found = {}
        for key, rows in self._results().items():
            name, kind = key.rsplit(':', 1)
            if name.split('/')[0] == agent_id and write in (None, kind == 'write'):
                found.setdefault(name.partition('/')[2], []).extend(rows)
        for model, rows in found.items():
            # A reported version is evidence for that version alone. Unversioned legacy
            # observations remain on record, but cannot make a newer known version qualify
            # or look faster. Histories with no reported version retain their old meaning.
            real = next((r['model'] for _, r in sorted(enumerate(rows), key=lambda pair: (pair[1]['at'], pair[0]), reverse=True)
                         if r.get('model')), '')
            found[model] = [r for r in rows if time.time() - r['at'] <= self.FRESH_DAYS * 86400
                            and (r.get('model') or '') == real]
        found = {model: rows for model, rows in found.items() if rows}
        return {model: (sum(r['ok'] for r in rows), len(rows),
                        statistics.median([r['duration_s'] for r in rows if r['duration_s']] or [0]))
                for model, rows in found.items()}

    def patience(self, agent, *, write=False):
        """(seconds this agent and model may take, longest recent success) before being called slow, or None when too
        little was measured. Its own longest recent success is the reference, by kind of work: never another one's pace."""
        rows = self._results().get(f"{agent.key}:{'write' if write else 'read'}", [])
        known = [r['duration_s'] for r in rows if r['ok'] and r.get('duration_s')
                 and time.time() - r['at'] <= self.FRESH_DAYS * 86400]
        if len(known) < self.TIMED:
            return None
        return max(self.SLOW_MIN_S, self.SLOW * max(known)), max(known)

    def forget(self):
        """Drop every observation: selection goes back to its plain rules."""
        with self._lock:
            self._save_results({})

    def failing(self, agent_id, *, write=False):
        """Recent failures in a row for this kind of work, 0 as soon as one succeeds."""
        rows = self._results().get(f"{agent_id}:{'write' if write else 'read'}", [])
        current = next((r['model'] for r in reversed(rows) if r.get('model')), '')
        count = 0
        for row in reversed(rows):
            if (row['ok'] or time.time() - row['at'] > self.STREAK_DAYS * 86400
                    or current and row.get('model') and row['model'] != current):
                break
            count += 1      # an unversioned recent refusal still matters operationally
        return count

    def rediscover(self):
        """Look again for tools that were absent, with the PATH an installer may just have changed."""
        if os.name == 'nt':
            import winreg
            paths = os.environ.get('PATH', '').split(os.pathsep)
            for root, place in ((winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment'),
                                (winreg.HKEY_CURRENT_USER, 'Environment')):
                try:
                    with winreg.OpenKey(root, place) as key:
                        added = os.path.expandvars(winreg.QueryValueEx(key, 'Path')[0]).split(os.pathsep)
                except OSError:
                    continue
                paths += [p for p in added if p and p not in paths]
            os.environ['PATH'] = os.pathsep.join(paths)
        for ident, agent in list(self.agents.items()):
            if ident in ADAPTERS and type(agent) is ADAPTERS[ident] and getattr(agent, 'executable', True) is None:
                again = type(agent)()
                if again.executable:
                    if isinstance(again, ClaudeAgent):
                        again.remember_in(self.path.with_name('quota-claude.json'))
                    with self._lock:
                        self.agents[ident] = again
                        self._cache.pop(ident, None)

    def settings(self):
        raw = load_kept(self.path)
        if raw is None:      # unreadable: what the user last allowed, or nothing; never the default permissions
            raw = self._allowed or {'enabled': dict.fromkeys(self.agents, False)}
        self._allowed = raw
        enabled = raw.get('enabled') if isinstance(raw.get('enabled'), dict) else {}
        coordinator = raw.get('coordinator')
        found = {'enabled': {i: bool(enabled.get(i, a.subscription is True)) for i, a in self.agents.items()},
                 'coordinator': coordinator if coordinator in self.agents else None}
        if raw.get('seuil') in SEUILS:
            found['seuil'] = raw['seuil']
        return found

    def set_seuil(self, seuil):
        """Stop calling a subscription once this share of its plan is used; None: no threshold of your own."""
        with self._lock:
            settings = self.settings()
            settings.pop('seuil', None)
            if seuil in SEUILS:
                settings['seuil'] = seuil
            self._save(settings)

    def _au_seuil(self, agent_id, state):
        """The user's threshold, applied to what was read: an unknown use is never guessed nor blocked."""
        seuil = self.settings().get('seuil')
        if seuil is None or not state.ready or state.used is None or state.used < seuil \
                or not self.agents[agent_id].subscription:
            return state
        return AgentStatus('quota', f'Seuil choisi de {round(seuil * 100)} % atteint ({round(state.used * 100)} % utilisés) : '
                           'plus aucun appel.', state.quota, state.reset_at, state.paid_credits, state.retry_at, state.used)

    def _save(self, settings):
        keep(self.path, settings, indent=2)
        self._allowed = settings

    def set_enabled(self, agent_id, enabled):
        with self._lock:
            settings = self.settings()
            settings['enabled'][agent_id] = bool(enabled)
            if not enabled and settings['coordinator'] == agent_id:
                settings['coordinator'] = None
            self._save(settings)
            self._cache.pop(agent_id, None)

    def set_coordinator(self, agent_id):
        with self._lock:
            settings = self.settings()
            if agent_id is not None:
                settings['enabled'][agent_id] = True
            settings['coordinator'] = agent_id
            self._save(settings)
            if agent_id is not None:
                self._cache.pop(agent_id, None)

    def status(self, agent_id, *, refresh=False):
        now = time.time()
        with self._lock:
            known = self._cache.get(agent_id)
        if known and not refresh and now < known[1]:
            return self._au_seuil(agent_id, known[0])
        shared = self._quota_peers(agent_id)
        for peer in (agent_id, *shared):
            detail, until = self._refusals().get(peer) or ('', 0)
            if until > now:
                state = AgentStatus('quota', detail or f'{self.agents[agent_id].label} : quota partagé.', reset_at=until)
                with self._lock:
                    self._cache[agent_id] = (state, until)
                return self._au_seuil(agent_id, state)
        state = self.agents[agent_id].status()
        if state.ready and getattr(self.agents[agent_id], 'blind', False):
            detail, until = self._refusals().get(agent_id) or ('', 0)
            if until > now:
                state = AgentStatus('quota', detail, reset_at=until)
        deadline = min((t for t in (state.reset_at, state.retry_at) if t is not None and t > now), default=None)
        expiry = min(now + self.TTL_S, deadline) if deadline is not None else now + self.TTL_S
        with self._lock:
            before = self._cache.get(agent_id)
            self._cache[agent_id] = (state, expiry)
        if before is None or before[0].state != state.state:
            telemetrie.note('agent', agent=agent_id, etat=state.state, utilise=state.used, retour=state.reset_at)
        return self._au_seuil(agent_id, state)

    def relire(self, *, sure=False, **need):
        """Read again every eligible agent that is not ready, whatever date was kept. No model is called.
        ``sure``: only those whose reading proves a return; for the others « ready » could just mean « unknown »."""
        for agent in self.eligible(**need):
            if not self.status(agent.id).ready and (agent.reads_quota or not sure):
                self.status(agent.id, refresh=True)

    def _refusals(self):
        """{agent: [message, return date]}: kept on disk, a restart must not make a spent agent look available."""
        raw = load_kept(self.path.with_name('refus-quota.json')) or {}
        return {k: v for k, v in raw.items() if isinstance(v, list) and len(v) == 2 and isinstance(v[1], (int, float))}

    def _quota_peers(self, agent_id):
        """Other access/agent ids in the same verified shared quota pool."""
        peers = set()
        try:
            for ids in ressources.groupes_quota().values():
                if agent_id in ids:
                    peers.update(ids)
        except (OSError, ValueError, KeyError):
            return ()
        peers.discard(agent_id)
        return tuple(sorted(peers))

    def report_failure(self, agent_id, error):
        """Remember a refusal observed during a call, so another agent is chosen."""
        states = {'quota': 'quota', 'auth': 'signed_out', 'absent': 'unavailable',
                  'unavailable': 'unavailable', 'cost': 'unavailable', 'credits': 'unavailable',
                  'transient': 'unavailable', 'timeout': 'unavailable'}
        state = states.get(error.kind)
        if state is None:
            return
        now, detail = time.time(), str(error)
        if error.kind in ('transient', 'timeout'):
            until = max(now, error.retry_at) if error.retry_at is not None else (
                now + self.TEMPORARY_FAILURE_S)
        else:
            until = error.reset_at or error.retry_at or 0
            if until <= now:      # no hour, or one already past: a refusal is never read as « available »
                until, error.reset_at, error.retry_at = now + self.FAILURE_CACHE_S, None, None
            if state == 'quota' and error.reset_at and getattr(self.agents.get(agent_id), 'blind', False):
                with self._lock:
                    try:
                        keep_one(self.path.with_name('refus-quota.json'), agent_id, [detail, error.reset_at])
                    except OSError:
                        detail += UNKEPT
        with self._lock:
            self._cache[agent_id] = (
                AgentStatus(state, detail, reset_at=error.reset_at,
                            retry_at=error.retry_at), until)
        if state == 'quota':
            peers = self._quota_peers(agent_id)
            deadline = error.reset_at or error.retry_at or until
            for peer in peers:
                if peer not in self.agents:
                    continue
                with self._lock:
                    self._cache[peer] = (
                        AgentStatus('quota', detail, reset_at=error.reset_at,
                                    retry_at=error.retry_at), max(now, deadline))
                if deadline > now:
                    try:
                        keep_one(self.path.with_name('refus-quota.json'), peer,
                                 [detail, deadline])
                    except OSError:
                        pass

    def eligible(self, *, write=False, level=ECONOMY, exclude=(), gratuit='', strict_level=False):
        """Allowed agents able to do this, available or not. Nobody is probed here.

        ``gratuit``: the user's wish read by ``voeu_gratuit``; 'exigence' (or 'ambigu') keeps only agents without a
        subscription.
        """
        gratuit = gratuit_strict(gratuit)
        settings = self.settings()
        return [a for a in self.agents.values()
                if settings['enabled'][a.id] and a.id not in exclude and (a.models or a.key not in exclude
                    or write and callable(getattr(a, 'write_relay_variants', None)))
                and (a.can_write or not write)
                and _known_access(a)
                and (max(a.levels()) >= level or not strict_level and a.id == settings['coordinator']
                     or not write and self.proven(a, level))
                and (gratuit != 'exigence' or _free_agent(a))]

    def proven(self, agent, level):
        """Free economical models that earned the standard level for reading work on this PC: ``ENOUGH``
        recent answers, most of them usable. Never the advanced level, never for writing."""
        if (level != STANDARD or not _free_agent(agent)
                or (not agent.models and not getattr(agent, 'observed_standard_allowed', True))):
            return []
        seen = self.observed(agent.id, False)
        return [(STANDARD, o) for _, o in agent.variants(ECONOMY)
                if getattr(o, 'observed_standard_allowed', True)
                and (r := seen.get(o.key.partition('/')[2])) and r[1] >= self.ENOUGH and r[0] >= self.PROVEN * r[1]]

    def next_reset(self, *, write=False, complex_task=False, gratuit='', level=None, strict_level=False, exclude=()):
        """When the first allowed agent stopped by its plan comes back; None if unknown."""
        states = [self.status(a.id) for a in
                  self.eligible(write=write, level=level if level is not None else ADVANCED if complex_task else ECONOMY,
                                gratuit=gratuit, strict_level=strict_level, exclude=exclude)]
        return min((s.reset_at for s in states if s.state == 'quota' and s.reset_at), default=None)

    def next_retry(self, *, write=False, complex_task=False, gratuit='', level=None, strict_level=False):
        """Earliest provider retry deadline among currently enabled agents."""
        states = [self.status(a.id) for a in
                  self.eligible(write=write, level=level if level is not None else ADVANCED if complex_task else ECONOMY,
                                gratuit=gratuit, strict_level=strict_level)]
        return min((s.retry_at for s in states if s.retry_at), default=None)

    def motifs_gratuits(self, *, level=ADVANCED, write=False, avoid=(), exclude=()):
        """Why each free agent cannot take this work, one distinct reason each. Nobody is asked.

        ``avoid`` holds whoever wrote the work. Allowed, availability and competence are never mixed up.
        """
        enabled, said = self.settings()['enabled'], []
        for agent in self.agents.values():
            if agent.subscription is True:
                continue
            best = max(agent.levels())
            if not enabled[agent.id]:
                why = 'non activée'
            elif not _known_access(agent):
                why = 'coût non établi'
            elif agent.id in avoid:
                why = 'a écrit le travail'
            elif agent.id in exclude or agent.key in exclude:
                why = 'déjà écartée pour ce travail'
            elif write and (not agent.can_write or (isinstance(agent, OllamaAgent)
                    and (variants := agent.variants(ECONOMY))
                    and not any(o.can_write for _, o in variants))):
                why = 'ne peut pas écrire'
            elif best < level:
                why = f'niveau insuffisant (niveau {LEVELS[best]}, {LEVELS[level]} requis)'
            elif not (state := self.status(agent.id)).ready:
                why = f'indisponible ({state.detail})'
            elif self.failing(agent.key, write=write) >= self.STREAK:
                why = 'échecs répétés récemment'
            else:
                why = 'disponible'
            said.append(f'{agent.label} : {why}')
        return ' ; '.join(said) or 'aucune IA gratuite n’est raccordée'

    def refus_gratuit(self, **need):
        """The message of a required free agent nobody can be: no paid agent is ever asked instead."""
        return EXIGENCE + self.motifs_gratuits(**need) + '. Aucune IA payante n’a été appelée.'

    def ligne_gratuites(self):
        """One line for framing and planning: allowed free agents, best level, writing and availability."""
        enabled = self.settings()['enabled']
        free = sorted((a for a in self.agents.values() if _free_agent(a) and enabled[a.id]),
                      key=lambda a: (-max(a.levels()), not a.local))
        said = [f'{a.label}{" (locale)" if a.local else ""} : niveau {LEVELS[max(a.levels())]} au plus, '
                f'{"écrit" if a.can_write else "n’écrit pas"}, {"disponible" if self.status(a.id).ready else "indisponible"}'
                for a in free]
        if not said:
            return 'aucune.'
        return ('; '.join(said) + '. Découpe en lots dont la difficulté reste dans ces niveaux (simple : économique, '
                'standard : courant, complex : avancé) quand c’est possible sans baisser la fiabilité ; sinon, '
                'signale-le dans la critique.')

    def sans_avancee(self, gratuit=''):
        """What the absence of any advanced agent changes for the cutting of a mission, or '' when one is available
        or when no free agent could write anything meanwhile. Nobody is asked."""
        if any(self.status(a.id).ready for a in self.eligible(level=ADVANCED, gratuit=gratuit, strict_level=True)):
            return ''
        if not any(_free_agent(a) and self.status(a.id).ready for a in self.eligible(write=True)):
            return ''
        return ('aucune disponible pour l’instant. Une mission dont tous les lots sont `simple` et vérifiés par les tests du '
                'projet peut être réalisée et contrôlée sans elles ; un seul lot `standard` ou `complex` fait attendre leur '
                'contrôle à toute la mission. S’il existe des lots réellement simples et utiles seuls, ne garde qu’eux dans '
                'cette mission et annonce le reste, sans rien omettre, comme missions suivantes. N’abaisse jamais la difficulté '
                'd’un lot pour éviter l’attente : sinon, garde le découpage normal et dis dans la critique que la mission attendra.')

    def usable(self, *, write=False, exclude=()):
        enabled = self.settings()['enabled']
        return [a for a in self.agents.values()
                if enabled[a.id] and a.id not in exclude and (a.can_write or not write)
                and _known_access(a) and self.status(a.id).ready]

    def coordinator(self, *, exclude=(), gratuit='', level=ADVANCED):
        """The user's choice, else the first available advanced agent; see ``lead`` for ``gratuit`` and ``level``."""
        return self.lead(exclude=exclude, gratuit=gratuit, level=level).agent

    @staticmethod
    def _current_choice(agent, level, reason):
        """Describe the selected model, not the strongest model that account could offer."""
        if agent.models:
            current = next((m for m in agent.models if m.name == agent.model), None)
            if current is None:
                return Choice(agent, ECONOMY, reason + ' ; niveau du modèle courant non établi')
            got = current.level
        else:
            got = max(agent.levels())
        if got < level:
            reason += f' ; niveau {LEVELS[got]} inférieur au niveau {LEVELS[level]} demandé'
        return Choice(agent, got, reason)

    def lead(self, *, exclude=(), gratuit='', level=ADVANCED):
        """Who frames, plans or reads documents, with its level and why. No AI is asked.

        Without a wish, the coordinator as always; report the level of its actual model. 'preference': a free agent allowed,
        available and of ``level`` first, else the coordinator, saying why no free one fits. 'exigence': only
        free agents; none fits raises AgentError starting with ``EXIGENCE``. 'ambigu' is read as 'exigence'.
        A preferred free agent failing again and again gives way to an available coordinator that is not.
        """
        gratuit = gratuit_strict(gratuit)
        if not gratuit:
            if level >= ADVANCED:
                return self._current_choice(self._coordinator(exclude), level, 'coordinateur de la mission')
            settings = self.settings()
            chosen = settings['coordinator']
            if (chosen and chosen not in exclude and settings['enabled'][chosen]
                    and _known_access(self.agents[chosen]) and self.status(chosen).ready):
                agent = self.agents[chosen]
                variants = agent.variants(level)
                if variants:
                    got, agent = variants[0]
                    return Choice(agent, got, 'votre coordinateur, au niveau que demande la tâche')
                return self._current_choice(agent, level, 'votre coordinateur')
            return (self.select(level=level, exclude=exclude)
                    or self._current_choice(self._coordinator(exclude), level, 'coordinateur de la mission'))
        paid = tuple(a.id for a in self.agents.values() if not _free_agent(a))
        found = self.select(level=level, exclude=(*exclude, *paid), gratuit=gratuit)
        if found is not None and gratuit == 'preference' and self.failing(found.agent.key) >= self.STREAK:
            try:
                agent = self._coordinator(exclude)
            except AgentError:
                agent = None
            if agent is not None and self.failing(agent.key) < self.STREAK:
                motifs = self.motifs_gratuits(level=level, exclude=exclude)
                if 'échecs répétés récemment' not in motifs:      # the failing one is a single model of the agent
                    motifs += f' ; {found.agent.label} : échecs répétés récemment avec ce modèle'
                variants = agent.variants(level)
                reason = PREFERENCE_NON + motifs + ' ; coordinateur de la mission'
                if variants:
                    got, agent = variants[0]
                    return Choice(agent, got, reason)
                return self._current_choice(agent, level, reason)
        if found is not None:
            return found
        if gratuit == 'exigence':
            states = [self.status(a.id) for a in self.eligible(level=level, exclude=exclude, gratuit=gratuit)]
            raise AgentError('unavailable', self.refus_gratuit(level=level, exclude=exclude),
                             reset_at=min((s.reset_at for s in states if s.state == 'quota' and s.reset_at), default=None),
                             retry_at=min((s.retry_at for s in states if s.retry_at), default=None))
        why = PREFERENCE_NON + self.motifs_gratuits(level=level, exclude=exclude)
        agent = self._coordinator(exclude)
        variants = agent.variants(level)
        reason = why + ' ; coordinateur de la mission'
        if variants:
            got, agent = variants[0]
            return Choice(agent, got, reason)
        return self._current_choice(agent, level, reason)

    def _coordinator(self, exclude=()):
        """The user's choice, else the first available advanced agent."""
        settings = self.settings()
        chosen, enabled = settings['coordinator'], settings['enabled']
        state = None
        if chosen and chosen not in exclude and enabled[chosen] and _known_access(self.agents[chosen]):
            state = self.status(chosen)
            if state.ready:
                return self.agents[chosen]
        advanced = [a for a in self.agents.values()
                    if enabled[a.id] and a.advanced and a.id not in exclude and _known_access(a)]
        states = {a.id: self.status(a.id) for a in advanced}
        ready = [a for a in advanced if states[a.id].ready]
        if ready:
            return ready[0]
        if state is not None:
            all_states = [*states.values(), state]
            earliest_reset = min((s.reset_at for s in all_states if s.state == 'quota' and s.reset_at), default=None)
            earliest_retry = min((s.retry_at for s in all_states if s.retry_at), default=None)
            kind = {'quota': 'quota', 'signed_out': 'auth', 'absent': 'unavailable',
                    'unavailable': 'unavailable'}.get(state.state, 'failed')
            raise AgentError(kind, f'{self.agents[chosen].label} : {state.detail}',
                             reset_at=earliest_reset, retry_at=earliest_retry)
        details = '\n'.join(
            f'• {a.label} : ' + (
                states[a.id].detail if a.id in states else 'coût non établi' if not _known_access(a) else 'désactivé dans Agents.')
            for a in self.agents.values() if a.advanced and a.id not in exclude)
        reset_at = min((s.reset_at for s in states.values()
                        if s.state == 'quota' and s.reset_at), default=None)
        retry_at = min((s.retry_at for s in states.values() if s.retry_at), default=None)
        raise AgentError('unavailable', 'Aucun coordinateur avancé disponible.\n' + details +
                         '\nVous pouvez choisir un autre coordinateur dans Agents.',
                         reset_at=reset_at, retry_at=retry_at)

    def choose(self, *, complex_task=True, write=False, avoid=(), exclude=(), gratuit=''):
        """Best allowed agent for a simple or a complex task, or None."""
        found = self.select(level=ADVANCED if complex_task else ECONOMY, write=write, avoid=avoid, exclude=exclude,
                            gratuit=gratuit)
        return found.agent if found else None

    def cloud_quota_recovered(self, now: float | None = None) -> bool:
        """Return True without any paid API call when Claude or Codex has recovered from quota."""
        for agent_id in ("claude", "codex"):
            if agent_id in self.agents and self.status(agent_id).ready:
                return True
        return False

    def select_with_local_fallback(self, *, level=ADVANCED, write=False, avoid=(), exclude=(), prefer="", gratuit="",
                                   allow_lower=True, strict_level=False):
        """Primary selection; if cloud agents are out of quota, fall back to bounded local/free execution (Lot N2)."""
        primary = self.select(level=level, write=write, avoid=avoid, exclude=exclude, prefer=prefer, gratuit=gratuit,
                              strict_level=strict_level)
        if primary is not None:
            return primary, False
        if allow_lower and not strict_level and write and level > ECONOMY:
            # A bounded writing fallback is not a licence to choose a remote
            # subscription, relax a cost requirement, or lower a reviewer's level.
            outside = tuple(a.id for a in self.agents.values() if not a.local or not _free_agent(a))
            # For an advanced request, try the closest admissible local level first.
            # Jumping directly to ECONOMY selected tiny models even when a standard
            # local model was available. This is still a non-equivalent relay;
            # the original control / proof requirements are unchanged.
            for lower in range(level - 1, ECONOMY - 1, -1):
                fallback = self.select(
                    level=lower, write=True, avoid=avoid, exclude=(*exclude, *outside), prefer=prefer,
                    gratuit=gratuit_strict(gratuit), strict_level=True
                )
                if fallback is not None and fallback.agent.local and _free_agent(fallback.agent):
                    detail = fallback.reason.replace(f'niveau {LEVELS[fallback.level]} suffisant',
                                                     f'niveau {LEVELS[fallback.level]} (repli non équivalent)')
                    why = (f'Relais local gratuit : niveau {LEVELS[level]} indisponible, niveau {LEVELS[fallback.level]} '
                           f'pour une écriture bornée à contrôler ; {detail}')
                    return Choice(fallback.agent, fallback.level, why), True
        return None, False

    def bounded_independent_review(self, makers):
        # Only known local authors, an enabled distinct/free provider, current
        # proof and current availability. The provider keeps its declared level.
        writer, agent = self.agents.get('ollama'), self.agents.get('opencode')
        if (not isinstance(writer, OllamaAgent) or not isinstance(agent, OpenCodeAgent)
                or not makers or any(s.get('agent') != writer.id for s in makers)
                or agent not in self.eligible(level=ECONOMY, gratuit='exigence', strict_level=True)):
            return None
        if not writer.verified_bounded_writers([s.get('model') for s in makers]):
            return None
        if not self.status(agent.id).ready:
            return None
        variant = agent.bounded_review_variant()
        return (Choice(variant, ECONOMY, 'Contrôle indépendant borné : SKU gratuit éprouvé 6/6 sur corpus synthétique, '
                       'niveau avancé indisponible') if variant else None)

    def bounded_local_review(self, makers):
        # Only an enabled, available, genuinely local Ollama adapter can
        # offer this deliberately limited second-model opinion.
        agent = self.agents.get('ollama')
        if (not isinstance(agent, OllamaAgent) or not makers
                or any(s.get('agent') != agent.id for s in makers)
                or agent not in self.eligible(level=STANDARD, gratuit='exigence', strict_level=True)
                or not self.status(agent.id).ready):
            return None
        model = agent.bounded_review_model([s.get('model') for s in makers])
        return (Choice(model, STANDARD, 'Relecture locale bornée par un second modèle vérifié ; '
                       'aucun contrôle avancé indépendant disponible') if model is not None else None)

    def select(self, *, level=ADVANCED, write=False, avoid=(), exclude=(), prefer='', gratuit='', strict_level=False):
        """Best allowed agent and model with the facts behind the choice, or None. No AI is asked.

        ``level`` is the least competence accepted, never lowered; only the coordinator the user
        chose may be below it, unless ``strict_level`` is required. ``exclude`` holds agents, or single models (``Agent.key``), already
        ruled out; ``avoid`` and ``prefer`` are preferences. In order: no repeated failures at this
        kind of work, not avoided, already at work on it, no stronger than needed, user's choice,
        clearly more successful at this kind of work, plan not nearly spent, free, then the fastest
        once every candidate has been timed. Inside local discovery, current basic-stage qualifications take precedence
        over name heuristics, without changing the model level or suppressing unqualified alternatives.
        Success needs ``ENOUGH`` results on each side and a gap
        chance alone hardly explains: below that, nothing is concluded.

        ``gratuit`` is the user's wish read by ``voeu_gratuit``. 'preference': free right after repeated
        failures and ``avoid``, and a paid choice says why no free agent fits. 'exigence': free agents only.
        With either, a local agent goes first at equal level. 'ambigu' is read as 'exigence'. '': nothing changes.
        """
        gratuit = gratuit_strict(gratuit)
        chosen = self.settings()['coordinator']
        found, away = [], []
        for agent in self.eligible(write=write, level=level, exclude=exclude, gratuit=gratuit, strict_level=strict_level):
            state = self.status(agent.id)
            options = [(agent.levels()[0], agent)]
            local_relay = (write and not agent.models and callable(getattr(agent, 'write_relay_variants', None))
                           and (agent.key in exclude or self.failing(agent.key, write=True) >= self.STREAK))
            if local_relay:
                options = agent.write_relay_variants(level)
                if not options and agent.key not in exclude:
                    options = [(agent.levels()[0], agent)]
                options = [o for o in options if o[1].key not in exclude and _known_access(o[1])
                           and (gratuit != 'exigence' or _free_agent(o[1]))]
                if not options:
                    continue
            elif agent.models:
                # A coordinator chosen below the level keeps its own best model.
                local_capable = getattr(agent, 'local', False) and level <= STANDARD
                options = agent.variants(level) or ((not write or local_capable) and self.proven(agent, level)) or (
                    agent.variants(max(agent.levels())) if not strict_level and max(agent.levels()) < level else [])
                options = [o for o in options if o[1].key not in exclude and _known_access(o[1])
                           and (gratuit != 'exigence' or _free_agent(o[1]))]
                if not options:
                    continue
            # Capabilities belong to the selected model, not just its provider.
            if write:
                options = [o for o in options if o[1].can_write]
                if not options:
                    continue
            if isinstance(agent, OllamaAgent):
                # The inventory contains the measured revision, not just its name.
                # Prefer it inside this provider, then the least adequate level;
                # repeated failures below still allow a different available model.
                options.sort(key=lambda o: (o[1].selection_priority(write), abs(o[0] - level)))
            late = [self.failing(o[1].key, write=write) >= self.STREAK for o in options]
            best = late.index(False) if False in late else 0
            if state.ready:
                found.append((late[best], *options[best], state, best and late[0]))
            else:
                away.append(agent.label)
        if not found:
            return None
        timed = [self.observed(a.id, write).get(a.key.partition('/')[2], (0, 0, 0)) for _, _, a, _, _ in found]
        speed = [t[2] if all(n >= 3 for _, n, _ in timed) else 0 for t in timed]
        behind_of = {}      # index -> the comparable candidate that clearly succeeds more often
        for level_ in {f[1] for f in found}:
            peers = [i for i, f in enumerate(found) if f[1] == level_]
            if len(peers) > 1 and all(timed[i][1] >= self.ENOUGH for i in peers):
                top = max(peers, key=lambda i: timed[i][0] / timed[i][1])
                behind_of |= {i: top for i in peers
                              if timed[top][0] / timed[top][1] - timed[i][0] / timed[i][1] >= self.GAP}
        paid = (lambda i: (not _free_agent(found[i][2]),)) if gratuit else (lambda i: ())
        remote = (lambda i: (not found[i][2].local,)) if gratuit else (lambda i: ())
        order = sorted(range(len(found)), key=lambda i: (
            found[i][0], found[i][2].id in avoid, *paid(i), found[i][2].id != prefer, abs(found[i][1] - level), *remote(i),
            found[i][2].id != chosen, i in behind_of, (found[i][3].used or 0) >= SPEND_SPARINGLY,
            not _free_agent(found[i][2]), speed[i]))
        late, got, agent, state, stepped = found[order[0]]
        why = [f'niveau {LEVELS[got]}' + (' suffisant' if got == level and got < ADVANCED else '')]
        if got < level:
            why = ['coordinateur que vous avez choisi, malgré un niveau plus limité']
        elif agent.id == chosen:
            why.append('votre coordinateur')
        if isinstance(agent, OllamaAgent) and agent.basic_stage_proven():
            why.append('révision testée sur des tâches bornées')
        if agent.id == prefer:
            why.append('déjà au travail sur cette mission')
        if stepped:
            why.append('le modèle essayé avant lui a échoué plusieurs fois récemment')
        if order[0] in behind_of.values():
            ok, count, _ = timed[order[0]]
            why.append(f'réussit plus souvent ici : {ok} sur {count}')
        if gratuit and _free_agent(agent):
            why.append(('IA locale gratuite' if agent.local else 'IA gratuite')
                       + (', exigée par vous' if gratuit == 'exigence' else ', selon votre préférence'))
        elif _free_agent(agent):
            why.append('gratuit')
        if len(found) == 1:
            why.append('seul agent adapté disponible')
        elif late:
            why.append('échecs récents, mais personne de mieux placé')
        behind = [f[2].label for f in found if f[0] and not late]
        if behind:
            why.append(f'{", ".join(behind)} écarté après plusieurs échecs récents')
        if away:
            why.append(f'{", ".join(away)} indisponible')
        if gratuit == 'preference' and not _free_agent(agent):
            return Choice(agent, got, PREFERENCE_NON + self.motifs_gratuits(
                level=level, write=write, avoid=avoid, exclude=exclude) + ' ; ' + ', '.join(why))
        return Choice(agent, got, ', '.join(why))
