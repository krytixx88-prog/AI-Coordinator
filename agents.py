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
from dataclasses import dataclass, field
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

_EXECUTOR = Path(__file__).resolve().parent / 'executor' / 'src'
if _EXECUTOR.is_dir() and str(_EXECUTOR) not in sys.path:
    sys.path.append(str(_EXECUTOR))

from ai_coordinator.executor.report import redact_secrets  # noqa: E402
from ai_coordinator.executor.windows_job import WindowsJobObject  # noqa: E402

READ, WRITE = 'read', 'write'
MAX_OUTPUT_BYTES = 8_000_000
# Variables that would switch a CLI to separately billed API usage, or make it
# believe it runs inside another session.
_BLOCKED_ENV = re.compile(
    r'^(ANTHROPIC_|CLAUDE|OPENAI_|CODEX_|AI_COORDINATOR_API_KEY|GEMINI_API|GOOGLE_API|OPENROUTER_)'
    r'|_API_KEY$|_TOKEN$|_SECRET$|PASSWORD', re.IGNORECASE)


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


def run_process(argv, *, stdin='', cwd=None, env=None, timeout=900.0, cancel=None):
    """Run one confined process tree; return (code, stdout, stderr)."""
    if cancel is not None and cancel.is_set():
        raise AgentError('cancelled', 'Arrêt demandé.')
    flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    job = None
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=out, stderr=err,
                                    cwd=cwd, env=env if env is not None else child_env(),
                                    creationflags=flags, start_new_session=os.name != 'nt')
        except OSError as exc:
            raise AgentError('unavailable', f'Lancement impossible : {exc.strerror or exc}') from None
        if os.name == 'nt':
            # The tool waits for stdin, so it is confined before it does any work.
            job = WindowsJobObject()
            if not job.create() or not job.assign_pid(proc.pid):
                proc.kill()
                proc.wait()
                job.close()
                raise AgentError('failed', 'Confinement du processus impossible.')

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
        try:
            while proc.poll() is None:
                if cancel is not None and cancel.is_set():
                    problem = AgentError('cancelled', 'Arrêt demandé.')
                elif time.monotonic() >= deadline:
                    problem = AgentError('timeout', f'Aucune réponse en {timeout:.0f} s.')
                elif os.fstat(out.fileno()).st_size > MAX_OUTPUT_BYTES:
                    problem = AgentError('output_limit', 'Sortie trop volumineuse.')
                if problem:
                    break
                time.sleep(0.1)
        finally:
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
        return (proc.returncode, out.read(MAX_OUTPUT_BYTES).decode('utf-8', 'replace'),
                err.read(200_000).decode('utf-8', 'replace'))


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


def check_schema(value, schema, path='réponse'):
    """Validate the small JSON Schema subset used by this project."""
    if not _type_ok(value, schema.get('type')):
        raise AgentError('invalid', f'{path} : type attendu {schema["type"]}.')
    if 'enum' in schema and value not in schema['enum']:
        raise AgentError('invalid', f'{path} : valeur inattendue.')
    if isinstance(value, dict):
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
    r'|service unavailable|server_error', re.I)
_TRANSIENT = re.compile(
    r'econnreset|enotfound|eai_again|econnrefused|network (?:error|failure|unreachable)'
    r'|connection (?:error|reset|refused|closed)|fetch failed'
    r'|stream[ _](?:connection|disconnected)', re.I)
_TIMEOUT = re.compile(r'etimedout|timed? ?out|timeout|deadline exceeded', re.I)
_AUTH = re.compile(r'not logged in|/login|unauthori[sz]ed|please sign in|authentication|\b401\b|\b403\b', re.I)
_CREDITS = re.compile(r'insufficient[ _](?:credits?|quota)|credit balance|payment required|\b402\b'
                      r'|credits_depleted|check your plan and billing', re.I)
_QUOTA = re.compile(r'usage[ _]limit|rate[ _]limit|quota|too many requests|hit your (?:usage )?limit'
                    r'|limit reached|\b429\b', re.I)
# « limit » alone is not enough: "response 429, rate limit reached" is a quota.
_OUTPUT_LIMIT = re.compile(
    r'(?:output|response).{0,40}(?:too (?:large|long)|truncat)'
    r'|output[_ -](?:tokens?[_ -]|length[_ -])?(?:limit|maximum)'
    r'|(?:max(?:imum)?[_ -]output[_ -](?:tokens?|length))|too many output tokens',
    re.I)
_UNAVAILABLE = re.compile(
    r'(?:model|provider|agent|endpoint).{0,40}'
    r'(?:not found|not available|unavailable|unreachable|disabled)'
    r'|(?:not available|unavailable).{0,40}(?:model|provider|agent|endpoint)'
    r'|HTTP\s+(?:404|410)\b',
    re.I)


def _deadline(value, *, relative=False):
    value = str(value).strip().strip('"\'')
    try:
        numeric = float(value)
    except ValueError:
        numeric = None
    if numeric is not None:
        if not math.isfinite(numeric) or numeric < 0:
            return None
        return time.time() + numeric if relative else numeric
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
    return timestamp if math.isfinite(timestamp) else None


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
    reset_at = None
    match = re.search(r'(?i)["\']?(?:reset_at|resetsAt|resetAt)["\']?\s*[:=]\s*["\']?'
                      r'([^"\'},\s]+)', text)
    if match:
        reset_at = _deadline(match.group(1))
    return retry_at, reset_at


def _failure(text, default):
    """Classify a provider failure without echoing more than one short line."""
    message = redact_secrets(' '.join(text.split()))[:300] or default
    retry_at, reset_at = _provider_deadlines(text)
    if _OUTPUT_LIMIT.search(text):
        return AgentError('output_limit', message)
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


_EFFORTS = {'low': 'légère', 'medium': 'moyenne', 'high': 'élevée', 'xhigh': 'très élevée',
            'max': 'maximale'}


ECONOMY, STANDARD, ADVANCED = 1, 2, 3
LEVELS = {ECONOMY: 'économique', STANDARD: 'courant', ADVANCED: 'avancé'}
SPEND_SPARINGLY = 0.8  # share of a plan beyond which an equal agent goes first


@dataclass(frozen=True)
class Model:
    """One model of an agent. ``declared`` is the provider's own words, never a local proof."""
    name: str | None      # as the tool expects it; None: the tool's own default
    level: int
    effort: str
    write_effort: str
    declared: str
    source: str


class Agent:
    id = label = provider = access = ''
    models = ()           # lighter models of the same account, when the tool offers them
    model = None
    advanced = False      # suited to complex reasoning and changes
    can_write = True
    subscription = False  # enabled by default: already paid for by the user
    note = ''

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

    def fitted(self, level):
        """The same agent with its model of this level."""
        found = next((m for m in self.models if m.level == level), None)
        if found is None:
            return self
        same = copy.copy(self)
        same.model, same.effort, same.write_effort = found.name, found.effort, found.write_effort
        return same

    def written_once(self):
        """The same agent, asked for a long answer in one go instead of a draft then a copy."""
        return self

    def lighter(self):
        """The same agent for work whose facts are already gathered: less reflection, when it can."""
        return self

    def run(self, prompt, *, cwd, mode=READ, schema=None, timeout=1200.0, cancel=None):
        if mode == WRITE and not self.can_write:
            raise AgentError('failed', f'{self.label} ne modifie pas de fichiers.')
        start = time.monotonic()
        text, data, cost, usage = self._run(prompt, str(cwd), mode, schema, timeout, cancel)
        if schema is not None:
            data = data if data is not None else extract_object(text)
            check_schema(data, schema)
        return AgentResult(self.id, text, data, time.monotonic() - start, cost, usage,
                           str(usage.get('model') or ''))


class ClaudeAgent(Agent):
    id, label, provider = 'claude', 'Claude', 'Anthropic'
    access = 'Abonnement Claude, via Claude Code'
    advanced = subscription = True
    note = ("Gardez « usage credits » désactivé dans claude.ai > Settings > Usage. "
            "Chaque réponse indique si elle a été facturée : l'application s'arrête dans ce cas.")
    CREDIT_MARGIN = 0.9  # with paid credits on the account, stop well before them
    _DOCS = 'platform.claude.com/docs, lu le 24/12/2026'
    # Aliases follow the provider's current versions; the answer says which one really worked.
    models = (
        Model('haiku', ECONOMY, 'medium', 'medium', 'tâches rapides et nombreuses', _DOCS),
        Model('sonnet', STANDARD, 'medium', 'medium', 'meilleur équilibre entre vitesse et intelligence', _DOCS),
        Model('opus', ADVANCED, 'high', 'medium', 'code et travaux longs', _DOCS))

    def __init__(self, executable=None, model='opus', effort='high', write_effort='medium'):
        self.executable = executable or shutil.which('claude')
        self.model = model
        self.effort = effort
        self.write_effort = write_effort
        self._limits = None  # last ``rate_limit_info`` reported by a real call
        self._origin = self
        self.once = False    # long answers: plain JSON, checked here, instead of a draft then a copy
        self._memory = None

    def remember_in(self, path):
        """Keep the last reported limits across restarts; expired windows are ignored."""
        self._memory = Path(path)
        try:
            saved = json.loads(self._memory.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return
        self._limits = saved if isinstance(saved, dict) else None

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
        return self.read_limits(self._limits)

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
        windows = {k: w for k, w in (info.get('unifiedWindows') or {}).items()
                   if (w.get('resetsAt') or 0) > now}
        names = {'five_hour': '5 h', 'seven_day': 'semaine'}
        quota = ' · '.join(f"{names.get(k, k)} : {100 * (w.get('utilization') or 0):.0f} % utilisé"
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

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        known = self.read_limits(self._limits)
        if not known.ready:
            raise AgentError('quota', known.detail, reset_at=known.reset_at)
        tools = 'Read,Grep,Glob' + (',Edit,Write' if mode == WRITE else '')
        argv = [self.executable, '-p', '--output-format', 'json', '--verbose', '--restricted',
                '--strict-mcp-config', '--no-session-persistence', '--tools', tools,
                '--permission-mode', 'acceptEdits' if mode == WRITE else 'dontAsk',
                '--model', self.model,
                '--effort', self.write_effort if mode == WRITE else self.effort]
        if schema is not None and self.once:
            prompt += ('\n\n--- FORMAT ---\nYour whole reply is one JSON object matching this schema, written once, with no '
                       'text around it. Do not draft it beforehand.\n' + json.dumps(schema))
        elif schema is not None:
            argv += ['--json-schema', json.dumps(schema)]
        code, out, err = run_process(argv, stdin=prompt, cwd=cwd, timeout=timeout, cancel=cancel)
        try:
            messages = json.loads(out)
        except ValueError:
            raise _failure(err or out, 'Réponse illisible de Claude.') from None
        messages = [m for m in (messages if isinstance(messages, list) else [messages])
                    if isinstance(m, dict)]
        answer = next((m for m in reversed(messages) if m.get('type') == 'result'), {})
        limits = [m['rate_limit_info'] for m in messages
                  if m.get('type') == 'rate_limit_event' and isinstance(m.get('rate_limit_info'), dict)]
        if limits:
            self._limits = self._origin._limits = limits[-1]
            if self._memory is not None:
                try:
                    self._memory.write_text(json.dumps(self._limits), encoding='utf-8')
                except OSError:
                    pass  # only a convenience: the next call reports the limits again
        if any(info.get('isUsingOverage') for info in limits):
            raise AgentError('cost', 'Claude a utilisé des crédits payants : agent arrêté. '
                             'Désactivez « usage credits » dans claude.ai.')
        text = str(answer.get('result') or '')
        if code or answer.get('is_error') or not answer:
            problem = _failure(text or err, 'Claude a échoué.')
            state = self.read_limits(self._limits)
            if state.state == 'quota':
                problem = AgentError('quota', state.detail, reset_at=state.reset_at)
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
    id, label, provider = 'codex', 'Codex', 'OpenAI'
    access = 'Abonnement ChatGPT, via Codex'
    advanced = subscription = True
    note = 'Refusé si le forfait est épuisé ou proche de crédits payants.'
    CREDIT_MARGIN = 90  # with paid credits on the account, stop well before them

    _DOCS = 'codex app-server model/list, lu le 24/12/2026'
    models = (
        Model('gpt-6.2-sol', STANDARD, 'medium', 'medium', 'rapide, code et travail courant', _DOCS),
        Model(None, ADVANCED, 'high', 'high', 'modèle par défaut de Codex, le plus capable', _DOCS))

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
        """Ask the local Codex app-server; no model call, no consumption."""
        flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        proc = subprocess.Popen([self.executable, 'app-server'], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                env=child_env(), creationflags=flags)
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
                    send({'id': 2, 'method': 'account/rateLimits/read'})
                elif message.get('id') == 2:
                    if 'result' not in message:
                        raise AgentError('failed', 'Quota Codex non communiqué.')
                    return message['result']
        except OSError:
            pass
        finally:
            timer.cancel()
            proc.kill()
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
        return self.read_limits(answer)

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
            f"{names.get(w.get('windowDurationMins'), 'période')} : {w.get('usedPercent', 0)} % utilisé"
            for w in windows)
        until = f' Disponible le {_when(reset)}.' if reset else ''
        if (used >= 100 or answer.get('ordinaryUsageAllowed') is False
                or limits.get('rateLimitReachedType')):
            return AgentStatus('quota', 'Forfait épuisé.' + until, quota, reset)
        credits = limits.get('credits')
        paid = (None if not isinstance(credits, dict)
                else bool(credits.get('hasCredits') or credits.get('unlimited')))
        if paid is not False and used >= cls.CREDIT_MARGIN:
            return AgentStatus('quota', 'Suspendu avant des crédits payants.' + until, quota, reset)
        return AgentStatus('ready', 'Connecté avec ChatGPT.', quota, reset, paid, used=used / 100)

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        state = self.status()
        if not state.ready:
            kinds = {'quota': 'quota', 'signed_out': 'auth', 'absent': 'unavailable'}
            raise AgentError(kinds.get(state.state, 'failed'), state.detail,
                             reset_at=state.reset_at)
        with tempfile.TemporaryDirectory(prefix='aic-codex-') as tmp:
            last = os.path.join(tmp, 'last.txt')
            argv = [self.executable, 'exec', '--json', '--ephemeral', '--ignore-user-config',
                    '--skip-git-repo-check', '-C', cwd, '-o', last,
                    '-s', 'workspace-write' if mode == WRITE else 'read-only',
                    '-c', f'model_reasoning_effort="{self.write_effort if mode == WRITE else self.effort}"',
                    '-c', 'service_tier="default"', '-c', 'web_search="disabled"']
            if self.model:
                argv += ['-m', self.model]
            if schema is not None:
                path = os.path.join(tmp, 'schema.json')
                Path(path).write_text(json.dumps(schema), encoding='utf-8')
                argv += ['--output-schema', path]
            code, out, err = run_process(argv + ['-'], stdin=prompt, cwd=cwd,
                                         timeout=timeout, cancel=cancel)
            usage, problem = {}, ''
            for event in json_lines(out):
                if event.get('type') == 'turn.completed':
                    usage = event.get('usage') or {}
                elif event.get('type') == 'turn.failed':
                    problem = str((event.get('error') or {}).get('message', ''))
                elif event.get('type') == 'error':
                    problem = problem or str(event.get('message', ''))
            if code:
                raise _failure(problem or err, 'Codex a échoué.')
            try:
                text = Path(last).read_text(encoding='utf-8')
            except OSError:
                raise AgentError('invalid', 'Codex n’a rendu aucune réponse.') from None
        # Without paid credits on the account, no extra spending is possible.
        return text, None, 0.0 if state.paid_credits is False else None, usage


class OpenCodeAgent(Agent):
    id, label, provider = 'subq', 'SubQ', 'OpenCode Zen (gratuit)'
    access = 'Modèle gratuit SubQ Savant, via OpenCode'
    note = ('Service gratuit tiers : le contenu utile du projet lui est envoyé. '
            'Activez-le seulement si cela vous convient.')

    def __init__(self, executable=None, model='opencode/subq-savant-1.4-free'):
        if not model.endswith('-free'):
            raise ValueError('Seuls les modèles gratuits « -free » sont autorisés.')
        self.executable = executable or self.find()
        self.model = model
        self._listed = None

    @staticmethod
    def find():
        path = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs',
                            'ai.opencode.desktop', 'opencode-cli.exe')
        return path if os.path.isfile(path) else shutil.which('opencode')

    def status(self):
        if not self.executable:
            return AgentStatus('absent', 'OpenCode introuvable.')
        if self._listed is None:
            try:
                _, out, _ = run_process([self.executable, 'models'], timeout=60)
            except AgentError as exc:
                return AgentStatus('unknown', str(exc))
            self._listed = self.model in out.split()
        if not self._listed:
            return AgentStatus('unavailable', f'{self.model} n’est plus proposé gratuitement.')
        return AgentStatus('ready', 'Modèle gratuit disponible.', 'Non communiqué')

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        deny = ('bash', 'webfetch', 'websearch', 'external_directory', 'task', 'skill')
        permission = {key: 'deny' for key in deny}
        permission['edit'] = 'allow' if mode == WRITE else 'deny'
        if schema is not None:
            prompt += ('\n\nRéponds uniquement par un objet JSON conforme à ce schéma, '
                       'sans texte autour :\n' + json.dumps(schema, ensure_ascii=False))
        argv = [self.executable, 'run', '--standalone', '--format', 'json', '-m', self.model]
        env = child_env({'OPENCODE_CONFIG_CONTENT': json.dumps({'permission': permission})})
        code, out, err = run_process(argv, stdin=prompt, cwd=cwd, env=env,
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
                problem = json.dumps(event.get('error'), ensure_ascii=False)
        if cost > 0:
            raise AgentError('cost', f'Coût signalé ({cost}) : agent arrêté.')
        if problem or code:
            raise _failure(problem or err, 'OpenCode a échoué.')
        if not messages:
            raise AgentError('invalid', 'Aucune réponse.')
        return '\n'.join(list(messages.values())[-1]), None, 0.0, usage


class OllamaAgent(Agent):
    id, label, provider = 'ollama', 'Ollama', 'Local'
    access = 'Modèle local gratuit'
    can_write = False
    note = 'Petit modèle local : réservé aux analyses simples.'

    def __init__(self, model=None):
        self.model = model or os.environ.get('AI_COORDINATOR_MODEL') or 'qwen3.5:9b'

    def status(self):
        import urllib.request
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open('http://127.0.0.1:11434/api/tags', timeout=3) as answer:
                names = {m.get('name') for m in json.load(answer).get('models', [])}
        except (OSError, ValueError):
            return AgentStatus('unavailable', 'Ollama n’est pas démarré.')
        if self.model not in names:
            return AgentStatus('unavailable', f'Modèle {self.model} non installé.')
        return AgentStatus('ready', f'{self.model} prêt.', 'Sans quota')

    def _run(self, prompt, cwd, mode, schema, timeout, cancel):
        from ai_provider import OpenAICompatibleProvider, ProviderError
        provider = OpenAICompatibleProvider(
            base_url='http://127.0.0.1:11434/v1', model=self.model, api_key='',
            timeout_s=min(timeout, 300), max_output_tokens=6000)
        try:
            text = (provider.structured('Réponds en JSON.', prompt, schema) if schema
                    else provider('Réponds en JSON.', prompt))
        except ProviderError as exc:
            message = str(exc)
            if 'timed out' in message.lower():
                raise AgentError('timeout', message) from None
            error = _failure(message, 'Ollama a échoué.')
            retry_at = _deadline(
                exc.retry_after, relative=bool(exc.retry_after and
                                                re.fullmatch(r'\d+(?:\.\d+)?', str(exc.retry_after))))
            reset_at = _deadline(exc.reset_at) if exc.reset_at else None
            if error.kind == 'quota':
                error.reset_at = error.reset_at or reset_at or retry_at
            else:
                error.retry_at = error.retry_at or retry_at or reset_at
            raise error from None
        return text, None, 0.0, {}


# Checked on this machine but not driven: no fake connection is offered.
NOT_CONNECTED = (
    ('Antigravity', 'Google', 'CLI agy installée, connexion Google requise ; pilotage non validé.'),
    ('Kilo Code', 'Kilo', 'Compte connecté, mais aucun modèle identifié comme gratuit : exclu.'),
    ('ChatGPT (application)', 'OpenAI',
     'Pas d’interface locale officielle ; accessible ici par Codex, avec le même abonnement.'),
)


def default_agents():
    return [ClaudeAgent(), CodexAgent(), OpenCodeAgent(), OllamaAgent()]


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
    STREAK, STREAK_DAYS = 2, 7  # as many work failures in a row, this recent, send an agent behind the others

    def __init__(self, settings_path, agents=None):
        self.path = Path(settings_path)
        self.agents = {a.id: a for a in (agents if agents is not None else default_agents())}
        self._cache = {}
        self._lock = threading.RLock()
        for agent in self.agents.values():
            if isinstance(agent, ClaudeAgent):
                agent.remember_in(self.path.with_name('quota-claude.json'))

    # What an agent did with real work. Quotas and outages say nothing about its competence.
    WORK_FAILURES = ('invalid', 'failed', 'timeout', 'output_limit')

    def _results(self):
        try:
            raw = json.loads(self.path.with_name('resultats-agents.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raw = {}
        return raw if isinstance(raw, dict) else {}

    def record(self, agent_id, *, write, duration_s=None, error=None):
        """Keep the last ten outcomes of an agent, apart for reading and writing."""
        if error is not None and error.kind not in self.WORK_FAILURES:
            return
        with self._lock:
            results = self._results()
            key = f"{agent_id}:{'write' if write else 'read'}"
            results[key] = [*results.get(key, []), {
                'ok': error is None, 'at': time.time(), 'duration_s': duration_s,
                'why': '' if error is None else error.kind}][-10:]
            self._save_results(results)

    def _save_results(self, results):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name('resultats-agents.tmp')
            tmp.write_text(json.dumps(results, indent=1), encoding='utf-8')
            os.replace(tmp, self.path.with_name('resultats-agents.json'))
        except OSError:
            pass  # a preference only: the mission does not depend on it

    def refute(self, key, why):
        """The last writing of ``key``, accepted when it was made, was found wrong by the checks."""
        with self._lock:
            results = self._results()
            rows = results.get(f'{key}:write') or []
            if rows and rows[-1]['ok']:
                rows[-1] = {**rows[-1], 'ok': False, 'why': why}
                self._save_results(results)

    def observed(self, agent_id):
        """{model or '': (successes, attempts, median seconds)} really measured here, all work together."""
        found = {}
        for key, rows in self._results().items():
            name = key.rsplit(':', 1)[0]
            if name.split('/')[0] == agent_id:
                found.setdefault(name.partition('/')[2], []).extend(rows)
        return {model: (sum(r['ok'] for r in rows), len(rows),
                        statistics.median([r['duration_s'] for r in rows if r['duration_s']] or [0]))
                for model, rows in found.items()}

    def forget(self):
        """Drop every observation: selection goes back to its plain rules."""
        with self._lock:
            self._save_results({})

    def failing(self, agent_id, *, write=False):
        """Recent failures in a row for this kind of work, 0 as soon as one succeeds."""
        count = 0
        for row in reversed(self._results().get(f"{agent_id}:{'write' if write else 'read'}", [])):
            if row['ok'] or time.time() - row['at'] > self.STREAK_DAYS * 86400:
                break
            count += 1
        return count

    def settings(self):
        try:
            raw = json.loads(self.path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raw = {}
        raw = raw if isinstance(raw, dict) else {}
        enabled = raw.get('enabled') if isinstance(raw.get('enabled'), dict) else {}
        coordinator = raw.get('coordinator')
        return {'enabled': {i: bool(enabled.get(i, a.subscription)) for i, a in self.agents.items()},
                'coordinator': coordinator if coordinator in self.agents else None}

    def _save(self, settings):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(settings, indent=2), encoding='utf-8')
        os.replace(tmp, self.path)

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
            return known[0]
        state = self.agents[agent_id].status()
        with self._lock:
            self._cache[agent_id] = (state, now + self.TTL_S)
        return state

    def report_failure(self, agent_id, error):
        """Remember a refusal observed during a call, so another agent is chosen."""
        states = {'quota': 'quota', 'auth': 'signed_out', 'absent': 'unavailable',
                  'unavailable': 'unavailable', 'cost': 'unavailable', 'credits': 'unavailable',
                  'transient': 'unavailable', 'timeout': 'unavailable'}
        state = states.get(error.kind)
        if state is None:
            return
        now = time.time()
        if error.kind in ('transient', 'timeout'):
            until = max(now, error.retry_at) if error.retry_at is not None else (
                now + self.TEMPORARY_FAILURE_S)
        else:
            until = error.reset_at or error.retry_at or (now + self.FAILURE_CACHE_S)
        with self._lock:
            self._cache[agent_id] = (
                AgentStatus(state, str(error), reset_at=error.reset_at,
                            retry_at=error.retry_at), until)

    def eligible(self, *, write=False, level=ECONOMY, exclude=()):
        """Allowed agents able to do this, available or not. Nobody is probed here."""
        settings = self.settings()
        return [a for a in self.agents.values()
                if settings['enabled'][a.id] and a.id not in exclude and (a.can_write or not write)
                and (max(a.levels()) >= level or a.id == settings['coordinator'])]

    def next_reset(self, *, write=False, complex_task=False):
        """When the first allowed agent stopped by its plan comes back; None if unknown."""
        states = [self.status(a.id) for a in
                  self.eligible(write=write, level=ADVANCED if complex_task else ECONOMY)]
        return min((s.reset_at for s in states if s.state == 'quota' and s.reset_at), default=None)

    def next_retry(self, *, write=False, complex_task=False):
        """Earliest provider retry deadline among currently enabled agents."""
        states = [self.status(a.id) for a in
                  self.eligible(write=write, level=ADVANCED if complex_task else ECONOMY)]
        return min((s.retry_at for s in states if s.retry_at), default=None)

    def usable(self, *, write=False, exclude=()):
        enabled = self.settings()['enabled']
        return [a for a in self.agents.values()
                if enabled[a.id] and a.id not in exclude and (a.can_write or not write)
                and self.status(a.id).ready]

    def coordinator(self, *, exclude=()):
        """The user's choice, else the first available advanced agent."""
        settings = self.settings()
        chosen, enabled = settings['coordinator'], settings['enabled']
        state = None
        if chosen and chosen not in exclude and enabled[chosen]:
            state = self.status(chosen)
            if state.ready:
                return self.agents[chosen]
        advanced = [a for a in self.agents.values()
                    if enabled[a.id] and a.advanced and a.id not in exclude]
        states = {a.id: self.status(a.id) for a in advanced}
        ready = [a for a in advanced if states[a.id].ready]
        if ready:
            return ready[0]
        if state is not None:
            kind = {'quota': 'quota', 'signed_out': 'auth', 'absent': 'unavailable',
                    'unavailable': 'unavailable'}.get(state.state, 'failed')
            raise AgentError(kind, f'{self.agents[chosen].label} : {state.detail}',
                             reset_at=state.reset_at, retry_at=state.retry_at)
        details = '\n'.join(
            f'• {a.label} : ' + (
                states[a.id].detail if a.id in states else 'désactivé dans Agents.')
            for a in self.agents.values() if a.advanced and a.id not in exclude)
        reset_at = min((s.reset_at for s in states.values()
                        if s.state == 'quota' and s.reset_at), default=None)
        retry_at = min((s.retry_at for s in states.values() if s.retry_at), default=None)
        raise AgentError('unavailable', 'Aucun coordinateur avancé disponible.\n' + details +
                         '\nVous pouvez choisir un autre coordinateur dans Agents.',
                         reset_at=reset_at, retry_at=retry_at)

    def choose(self, *, complex_task=True, write=False, avoid=(), exclude=()):
        """Best allowed agent for a simple or a complex task, or None."""
        found = self.select(level=ADVANCED if complex_task else ECONOMY, write=write, avoid=avoid, exclude=exclude)
        return found.agent if found else None

    def select(self, *, level=ADVANCED, write=False, avoid=(), exclude=(), prefer=''):
        """Best allowed agent and model with the facts behind the choice, or None. No AI is asked.

        ``level`` is the least competence accepted, never lowered; only the coordinator the user
        chose may be below it. ``exclude`` holds agents, or single models (``Agent.key``), already
        ruled out; ``avoid`` and ``prefer`` are preferences. In order: no repeated failures at this
        kind of work, not avoided, already at work on it, no stronger than needed, user's choice,
        plan not nearly spent, free, then the fastest once every candidate has been timed.
        """
        chosen = self.settings()['coordinator']
        found, away = [], []
        for agent in self.eligible(write=write, level=level, exclude=exclude):
            if not agent.models:
                options = [(agent.levels()[0], agent)]
            else:
                options = [(n, agent.fitted(n)) for n in agent.levels() if n >= level]
                options = [o for o in options if o[1].key not in exclude]
                if not options:
                    continue
            late = [self.failing(o[1].key, write=write) >= self.STREAK for o in options]
            best = late.index(False) if False in late else 0
            state = self.status(agent.id)
            if state.ready:
                found.append((late[best], *options[best], state, best and late[0]))
            else:
                away.append(agent.label)
        if not found:
            return None
        timed = [self.observed(a.id).get(a.key.partition('/')[2], (0, 0, 0)) for _, _, a, _, _ in found]
        speed = [t[2] if all(n >= 3 for _, n, _ in timed) else 0 for t in timed]
        order = sorted(range(len(found)), key=lambda i: (
            found[i][0], found[i][2].id in avoid, found[i][2].id != prefer, abs(found[i][1] - level),
            found[i][2].id != chosen, (found[i][3].used or 0) >= SPEND_SPARINGLY,
            found[i][2].subscription, speed[i]))
        late, got, agent, state, stepped = found[order[0]]
        why = [f'niveau {LEVELS[got]}' + (' suffisant' if got == level and got < ADVANCED else '')]
        if got < level:
            why = ['coordinateur que vous avez choisi, malgré un niveau plus limité']
        elif agent.id == chosen:
            why.append('votre coordinateur')
        if agent.id == prefer:
            why.append('déjà au travail sur cette mission')
        if stepped:
            why.append('le modèle plus léger a échoué plusieurs fois récemment')
        if not agent.subscription:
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
        return Choice(agent, got, ', '.join(why))
