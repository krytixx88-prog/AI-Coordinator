"""Generic OpenAI-compatible gateway adapter (stdlib only, Linux/Windows).

Allows discovering models and calling any local or remote OpenAI-compatible
endpoint (Ollama /v1, LM Studio, llama-server, LiteLLM proxy, OpenRouter :free,
Groq, Cloudflare Workers AI, or future providers) from a declarative config
without modifying the central orchestrator.

Safety invariants:
- HTTP is strictly restricted to loopback (127.0.0.1, localhost, ::1).
- Remote endpoints require HTTPS; redirects and env proxies are disabled.
- In ``free_only`` mode, OpenRouter requests are restricted to ``openrouter/free``
  or ``:free`` model IDs.
- Paid-by-use sheets (``mode == 'payant'``) are refused by ``from_sheet``.
- Secrets are never logged or returned in error messages.
"""
from __future__ import annotations

import ipaddress
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

_SECRET_RE = re.compile(
    r'(?i)(["\']?(?:api[_-]?key|token|secret|password|authorization)["\']?\s*[:=]\s*(?:bearer\s+)?["\']?|bearer\s+)([^\s"\',;}]+)'
)


class GatewayError(RuntimeError):
    """Sanitized gateway error distinguishing quota, auth, config, and transport."""

    def __init__(self, kind: str, message: str):
        super().__init__(_redact(message))
        self.kind = kind


def _redact(text: str) -> str:
    return _SECRET_RE.sub(r'\1[masqué]', str(text))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise GatewayError('transport', f'Redirection HTTP refusée ({code}).')


def _is_loopback(host: str) -> bool:
    if not host:
        return False
    low = host.lower().strip('[]')
    if low == 'localhost':
        return True
    try:
        return ipaddress.ip_address(low).is_loopback
    except ValueError:
        return False


def validate_base_url(base_url: str, *, allow_remote: bool = False) -> str:
    """Validate and normalize an OpenAI-compatible base URL (no query/fragment)."""
    raw = str(base_url or '').strip().rstrip('/')
    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme not in ('http', 'https') or not parsed.hostname:
        raise GatewayError('config', 'URL de passerelle invalide.')
    if parsed.query or parsed.fragment:
        raise GatewayError('config', 'Query et fragment interdits dans l’URL de passerelle.')
    local = _is_loopback(parsed.hostname)
    if parsed.scheme == 'http' and not local:
        raise GatewayError('config', 'HTTP interdit hors loopback : HTTPS obligatoire pour une passerelle distante.')
    if not local and not allow_remote:
        raise GatewayError('config', 'Passerelle distante refusée (allow_remote=False).')
    return raw


def check_free_model(base_url: str, model: str, *, free_only: bool = True) -> None:
    """Guard against accidental paid model calls on multi-model routers like OpenRouter."""
    if not free_only:
        return
    host = (urllib.parse.urlparse(base_url).hostname or '').lower()
    if host.endswith('openrouter.ai'):
        if model != 'openrouter/free' and not model.endswith(':free'):
            raise GatewayError(
                'cost',
                f'Modèle OpenRouter non garanti gratuit refusé : {model}. '
                'Utilisez openrouter/free ou un identifiant se terminant par :free.',
            )


@dataclass(frozen=True)
class GatewayConfig:
    id: str
    base_url: str
    model: str
    api_key_env: str = ''
    allow_remote: bool = False
    free_only: bool = True
    timeout_s: int = 60
    max_input_chars: int = 120_000
    max_output_bytes: int = 1_000_000


class OpenAICompatibleAdapter:
    """Pure-stdlib adapter for any OpenAI-compatible gateway or local server."""

    def __init__(self, config: GatewayConfig):
        self.base_url = validate_base_url(config.base_url, allow_remote=config.allow_remote)
        if not config.model or not str(config.model).strip():
            raise GatewayError('config', 'Nom de modèle requis.')
        if not (1 <= int(config.timeout_s) <= 300):
            raise GatewayError('config', 'timeout_s doit être compris entre 1 et 300 secondes.')
        self.config = config
        self._opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            _NoRedirect(),
        )

    def _headers(self) -> dict[str, str]:
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json'}
        if self.config.api_key_env:
            key = os.environ.get(self.config.api_key_env, '').strip()
            if key:
                headers['Authorization'] = f'Bearer {key}'
        return headers

    def _request(self, method: str, path: str, payload: dict | None = None) -> dict:
        url = f'{self.base_url}{path}'
        data = json.dumps(payload, ensure_ascii=False).encode('utf-8') if payload is not None else None
        req = urllib.request.Request(url, data=data, headers=self._headers(), method=method)
        try:
            with self._opener.open(req, timeout=self.config.timeout_s) as resp:
                raw = resp.read(self.config.max_output_bytes + 1)
                if len(raw) > self.config.max_output_bytes:
                    raise GatewayError('output_limit', 'Réponse de la passerelle trop volumineuse.')
                body = raw.decode('utf-8', errors='replace')
        except urllib.error.HTTPError as exc:
            kind = 'quota' if exc.code == 429 else 'auth' if exc.code in (401, 403) else 'http'
            raise GatewayError(kind, f'Passerelle {self.config.id} : erreur HTTP {exc.code}.') from exc
        except urllib.error.URLError as exc:
            raise GatewayError('transport', f'Passerelle {self.config.id} inaccessible : {exc.reason}') from exc
        except TimeoutError as exc:
            raise GatewayError('timeout', f'Passerelle {self.config.id} : délai dépassé.') from exc
        try:
            parsed = json.loads(body)
        except json.JSONDecodeError as exc:
            raise GatewayError('invalid', f'Passerelle {self.config.id} : JSON invalide.') from exc
        if not isinstance(parsed, dict):
            raise GatewayError('invalid', f'Passerelle {self.config.id} : objet JSON attendu.')
        return parsed

    def discover_models(self) -> list[str]:
        """List models offered by the gateway (zero inference cost)."""
        parsed = self._request('GET', '/models')
        items = parsed.get('data')
        if not isinstance(items, list):
            return []
        ids = [str(item['id']).strip() for item in items if isinstance(item, dict) and item.get('id')]
        return sorted(set(ids))

    def chat(self, system: str, user: str, *, model: str | None = None, json_object: bool = False) -> dict:
        """Send a single bounded chat completion request; returns text, model, and usage."""
        chosen = (model or self.config.model).strip()
        check_free_model(self.base_url, chosen, free_only=self.config.free_only)
        total_len = len(system) + len(user)
        if total_len > self.config.max_input_chars:
            raise GatewayError(
                'input_limit',
                f'Requête trop volumineuse ({total_len} > {self.config.max_input_chars} caractères).',
            )
        messages = []
        if system:
            messages.append({'role': 'system', 'content': system})
        messages.append({'role': 'user', 'content': user})
        payload: dict = {'model': chosen, 'messages': messages, 'stream': False}
        if json_object:
            payload['response_format'] = {'type': 'json_object'}
        parsed = self._request('POST', '/chat/completions', payload)
        choices = parsed.get('choices') or []
        if not choices or not isinstance(choices[0], dict):
            raise GatewayError('invalid', f'Passerelle {self.config.id} : aucune réponse.')
        msg = choices[0].get('message') or {}
        content = msg.get('content', '')
        usage = parsed.get('usage') if isinstance(parsed.get('usage'), dict) else {}
        return {
            'text': str(content),
            'model': str(parsed.get('model') or chosen),
            'usage': {
                'input_tokens': usage.get('prompt_tokens'),
                'output_tokens': usage.get('completion_tokens'),
            },
        }


def from_sheet(sheet: dict, *, base_url: str, model: str, api_key_env: str = '',
               allow_remote: bool = False, free_only: bool = True) -> OpenAICompatibleAdapter:
    """Instantiate a generic adapter from a ``ressources_ia.json`` access sheet.

    Refuses paid-by-use sheets (``mode == 'payant'``) unconditionally.
    """
    if sheet.get('mode') == 'payant':
        raise GatewayError('cost', f'Accès payant à l’usage refusé : {sheet.get("id")}.')
    if sheet.get('interface') not in ('api', 'local', 'gateway'):
        raise GatewayError('config', f'Interface non compatible passerelle OpenAI : {sheet.get("interface")}.')
    return OpenAICompatibleAdapter(GatewayConfig(
        id=str(sheet.get('id') or 'gateway'),
        base_url=base_url,
        model=model,
        api_key_env=api_key_env,
        allow_remote=allow_remote,
        free_only=free_only,
    ))
