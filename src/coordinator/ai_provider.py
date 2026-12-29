"""Real AI provider for framing: official OpenAI-compatible HTTP API, stdlib only.

The provider is a callable ``(rules, data) -> JSON text`` compatible with
``framing.analyze``. It performs exactly one bounded HTTP request and never
creates or assigns a mission.

Configuration comes from the environment only (never from source):

- ``AI_COORDINATOR_BASE_URL``: OpenAI-compatible base URL. Default is the
  local Ollama endpoint ``http://127.0.0.1:11434/v1`` (free, no paid service).
- ``AI_COORDINATOR_MODEL``: model name, required.
- ``AI_COORDINATOR_API_KEY``: optional bearer token, never logged.
- ``AI_COORDINATOR_TIMEOUT_S``: socket-operation timeout in seconds (1..300), not a total deadline.
- ``AI_COORDINATOR_MAX_OUTPUT_TOKENS``: output cap sent to the provider.
- ``AI_COORDINATOR_MAX_RESPONSE_CHARS``: accepted JSON content size.
"""
from __future__ import annotations

import json
import math
import os
import re
import socket
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_BASE_URL = 'http://127.0.0.1:11434/v1'
DEFAULT_TIMEOUT_S = 60.0
MAX_TIMEOUT_S = 300.0
DEFAULT_MAX_OUTPUT_TOKENS = 2000
MAX_OUTPUT_TOKENS = 16000
DEFAULT_MAX_RESPONSE_CHARS = 24000
MAX_INPUT_CHARS = 200000
CHARS_PER_TOKEN_ESTIMATE = 3.0   # conservative for French prose + JSON + code
ERROR_BODY_PEEK_BYTES = 1024

_CONTEXT_OVERFLOW_RE = re.compile(
    r'context\s*(?:length|size|window|limit)|exceeds?\s+the\s+available\s+context'
    r'|prompt\s+(?:is\s+)?too\s+(?:long|large)|too\s+many\s+(?:input\s+)?tokens'
    r'|maximum\s+context|input\s+(?:length|is\s+too\s+(?:long|large))'
    r'|num_ctx|token\s+limit\s+exceeded',
    re.I,
)


def estimate_tokens(text):
    """Conservative local token approximation (never claimed as exact provider count)."""
    if not text:
        return 0
    if not isinstance(text, str):
        text = str(text)
    return max(1, math.ceil(len(text) / CHARS_PER_TOKEN_ESTIMATE))


def is_context_limit_error(text):
    """Whether a sanitized provider message signals an input/context window overflow."""
    return bool(text and _CONTEXT_OVERFLOW_RE.search(str(text)))


class ProviderError(RuntimeError):
    """Provider failure; the message never contains a secret or raw response."""

    def __init__(self, message, *, retry_after=None, reset_at=None,
                 status_code=None, context_limit=False):
        super().__init__(message)
        self.retry_after = retry_after
        self.reset_at = reset_at
        self.status_code = status_code
        self.context_limit = bool(context_limit)


def _env_number(name, default, minimum, maximum):
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ValueError(f'{name} must be a number') from None
    if not minimum <= value <= maximum:
        raise ValueError(f'{name} must be between {minimum} and {maximum}')
    return value


def _clean_url(url):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        raise ValueError('AI_COORDINATOR_BASE_URL must be an http(s) URL')
    if parts.username or parts.password:
        raise ValueError('credentials are not allowed in AI_COORDINATOR_BASE_URL')
    if parts.query or parts.fragment:
        raise ValueError('query and fragment are not allowed in base URL')
    if parts.scheme == 'http' and parts.hostname not in ('localhost', '127.0.0.1', '::1'):
        raise ValueError('Remote providers require HTTPS')
    return url.rstrip('/')


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _bounded(value, minimum, maximum, name, integer=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + ' must be numeric')
    if not minimum <= value <= maximum or (integer and int(value) != value):
        raise ValueError(name + ' outside allowed bounds')
    return int(value) if integer else value


class OpenAICompatibleProvider:
    """One bounded chat completion, parsed to a JSON object string.

    Errors are raised as ``ProviderError`` without retry and without echoing
    the endpoint, the credentials or the provider body.
    """

    def __init__(self, base_url=None, model=None, api_key=None, timeout_s=None,
                 max_output_tokens=None, max_response_chars=None, opener=None,
                 num_ctx=None, num_predict=None, num_thread=None, reasoning_effort='none',
                 think=False, native_ollama=None):
        self.base_url = _clean_url(
            base_url or os.environ.get('AI_COORDINATOR_BASE_URL') or DEFAULT_BASE_URL)
        self.model = model or os.environ.get('AI_COORDINATOR_MODEL')
        if not self.model:
            raise ValueError('AI_COORDINATOR_MODEL is required')
        self._api_key = (api_key if api_key is not None
                         else os.environ.get('AI_COORDINATOR_API_KEY'))
        self.timeout_s = (timeout_s if timeout_s is not None
                          else _env_number('AI_COORDINATOR_TIMEOUT_S',
                                           DEFAULT_TIMEOUT_S, 1.0, MAX_TIMEOUT_S))
        self.max_output_tokens = (
            max_output_tokens if max_output_tokens is not None
            else _env_number('AI_COORDINATOR_MAX_OUTPUT_TOKENS',
                             DEFAULT_MAX_OUTPUT_TOKENS, 1, MAX_OUTPUT_TOKENS))
        self.max_response_chars = (
            max_response_chars if max_response_chars is not None
            else _env_number('AI_COORDINATOR_MAX_RESPONSE_CHARS',
                             DEFAULT_MAX_RESPONSE_CHARS, 100,
                             DEFAULT_MAX_RESPONSE_CHARS))
        self.timeout_s = _bounded(self.timeout_s, 1, MAX_TIMEOUT_S, 'timeout')
        self.max_output_tokens = _bounded(self.max_output_tokens, 1, MAX_OUTPUT_TOKENS, 'output tokens', True)
        self.max_response_chars = _bounded(self.max_response_chars, 1, DEFAULT_MAX_RESPONSE_CHARS, 'response chars', True)
        self._opener = opener or urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _NoRedirect()).open
        self.native_ollama = (opener is None if native_ollama is None else bool(native_ollama))
        self._explicit_num_ctx = num_ctx is not None
        self.num_ctx = _bounded(
            num_ctx if num_ctx is not None else 4096, 512, 262144, 'num_ctx', True)
        self.num_predict = _bounded(
            num_predict if num_predict is not None else self.max_output_tokens,
            1, MAX_OUTPUT_TOKENS, 'num_predict', True)
        self.num_thread = (None if num_thread is None else
                           _bounded(num_thread, 1, os.cpu_count() or 1, 'num_thread', True))
        if reasoning_effort not in ('none', 'low', 'medium', 'high'):
            raise ValueError('reasoning_effort must be none, low, medium or high')
        self.reasoning_effort = reasoning_effort
        self.think = bool(think)
        self.last_usage = {}

    def __repr__(self):
        return (f'OpenAICompatibleProvider(model={self.model!r}, '
                f'timeout_s={self.timeout_s!r})')
    __str__ = __repr__

    def __call__(self, rules, data):
        return self._complete(rules, data)

    def structured(self, rules, data, schema):
        return self._complete(rules, data, schema)

    def _effective_num_ctx(self, rules, data, schema=None):
        """Compute minimal power-of-2 context window covering prompt + output without RAM spillover."""
        if getattr(self, '_explicit_num_ctx', False):
            return self.num_ctx
        schema_text = json.dumps(schema, ensure_ascii=False) if schema is not None else ''
        needed = estimate_tokens(rules) + estimate_tokens(data) + estimate_tokens(schema_text) + self.num_predict + 256
        ctx = 2048
        while ctx < needed and ctx < 262144:
            ctx *= 2
        return min(262144, max(2048, ctx))

    def ollama_ps(self):
        """Inspect loaded Ollama models via /api/ps to detect RAM spillover (size_vram < size)."""
        native = self.base_url[:-3] if self.base_url.endswith('/v1') else self.base_url
        req = urllib.request.Request(native + '/api/ps', method='GET')
        try:
            with self._opener(req, timeout=min(5.0, self.timeout_s)) as resp:
                payload = json.loads(resp.read(65536).decode('utf-8'))
        except Exception:
            return {'available': False, 'models': [], 'vram_spillover': False}
        models = payload.get('models') if isinstance(payload.get('models'), list) else []
        spillover = any(
            isinstance(m, dict) and (m.get('size_vram') or 0) < (m.get('size') or 0)
            for m in models
        )
        return {'available': True, 'models': models, 'vram_spillover': spillover}

    def _complete(self, rules, data, schema=None):
        if (not isinstance(rules, str) or not isinstance(data, str)
                or not rules.strip() or not data.strip()):
            raise ValueError('rules and data must be non-empty strings')
        if len(rules) + len(data) > MAX_INPUT_CHARS:
            raise ProviderError('input too large for the AI provider')
        parts = urllib.parse.urlsplit(self.base_url)
        if (self.native_ollama and parts.scheme == 'http'
                and parts.hostname in ('localhost', '127.0.0.1', '::1')):
            return self._ollama_complete(rules, data, schema)
        body = {
            'model': self.model,
            'messages': [{'role': 'system', 'content': rules},
                         {'role': 'user', 'content': data}],
            'temperature': 0,
            'stream': False,
            'max_tokens': self.max_output_tokens,
            'response_format': ({'type': 'json_object'} if schema is None else
                                {'type': 'json_schema', 'json_schema': {
                                    'name': 'framing', 'strict': True, 'schema': schema}}),
        }
        request = urllib.request.Request(
            self.base_url + '/chat/completions',
            data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
            headers={'Content-Type': 'application/json'}, method='POST')
        if self._api_key:
            request.add_header('Authorization', 'Bearer ' + self._api_key)
        try:
            with self._opener(request, timeout=self.timeout_s) as answer:
                raw = answer.read(self.max_response_chars * 4 + 1024)
        except (TimeoutError, socket.timeout):
            raise ProviderError('AI provider timed out') from None
        except urllib.error.HTTPError as exc:
            code = exc.code
            retry_after = exc.headers.get('Retry-After') if exc.headers else None
            reset_at = None
            if exc.headers:
                reset_at = (exc.headers.get('X-RateLimit-Reset')
                            or exc.headers.get('RateLimit-Reset'))
            if exc.fp is not None:
                exc.close()
            raise ProviderError(f'AI provider refused the request (HTTP {code})',
                                retry_after=retry_after, reset_at=reset_at) from None
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise ProviderError('AI provider timed out') from None
            raise ProviderError('AI provider unreachable') from None
        except OSError:
            raise ProviderError('AI provider exchange interrupted') from None
        if len(raw) > self.max_response_chars * 4:
            raise ProviderError('AI provider response too large')
        try:
            envelope = json.loads(raw.decode('utf-8'))
        except (UnicodeDecodeError, ValueError):
            raise ProviderError('AI provider response is not readable JSON') from None
        try:
            content = envelope['choices'][0]['message']['content']
        except (KeyError, IndexError, TypeError):
            raise ProviderError('AI provider response has no content') from None
        if not isinstance(content, str) or not content.strip():
            raise ProviderError('AI provider response is empty')
        if len(content) > self.max_response_chars:
            raise ProviderError('AI provider response too large')
        try:
            payload = json.loads(content)
        except ValueError:
            raise ProviderError('AI provider content is not JSON') from None
        if not isinstance(payload, dict):
            raise ProviderError('AI provider content is not a JSON object')
        usage = envelope.get('usage') if isinstance(envelope.get('usage'), dict) else {}
        self.last_usage = {
            'input_tokens': usage.get('prompt_tokens'),
            'output_tokens': usage.get('completion_tokens'),
            'model': envelope.get('model') or self.model,
        }
        return json.dumps(payload, ensure_ascii=False)

    def _ollama_complete(self, rules, data, schema=None):
        native = self.base_url
        if native.endswith('/v1'):
            native = native[:-3]
        body = {
            'model': self.model,
            'messages': [
                {'role': 'system', 'content': rules},
                {'role': 'user', 'content': data},
            ],
            'stream': False,
            'think': self.think,
            'options': {
                'temperature': 0,
                'num_ctx': self._effective_num_ctx(rules, data, schema),
                'num_predict': self.num_predict,
                **({'num_thread': self.num_thread} if self.num_thread is not None else {}),
            },
        }
        if schema is not None:
            body['format'] = schema
        elif isinstance(rules, str) and 'JSON' in rules.upper():
            body['format'] = 'json'
        request = urllib.request.Request(
            native + '/api/chat',
            data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
            headers={'Content-Type': 'application/json'}, method='POST')
        if self._api_key:
            request.add_header('Authorization', 'Bearer ' + self._api_key)
        try:
            with self._opener(request, timeout=self.timeout_s) as answer:
                raw = answer.read(self.max_response_chars * 4 + 1024)
        except (TimeoutError, socket.timeout):
            raise ProviderError('AI provider timed out') from None
        except urllib.error.HTTPError as exc:
            code = exc.code
            retry_after = exc.headers.get('Retry-After') if exc.headers else None
            reset_at = (exc.headers.get('X-RateLimit-Reset')
                        or exc.headers.get('RateLimit-Reset')) if exc.headers else None
            context_limit = code == 413
            if exc.fp is not None:
                try:
                    # Peek solely to classify context overflow; never echo body or secrets.
                    if code in (400, 413):
                        peek = exc.read(ERROR_BODY_PEEK_BYTES).decode('utf-8', 'replace')
                        context_limit = context_limit or is_context_limit_error(peek)
                except OSError:
                    pass
                finally:
                    exc.close()
            detail = (f'AI provider refused the request (HTTP {code}): context length exceeded'
                      if context_limit else f'AI provider refused the request (HTTP {code})')
            raise ProviderError(detail, retry_after=retry_after, reset_at=reset_at,
                                status_code=code, context_limit=context_limit) from None
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise ProviderError('AI provider timed out') from None
            raise ProviderError('AI provider unreachable') from None
        except OSError:
            raise ProviderError('AI provider exchange interrupted') from None
        if len(raw) > self.max_response_chars * 4:
            raise ProviderError('AI provider response too large')
        try:
            envelope = json.loads(raw.decode('utf-8'))
            message = envelope['message']
            content = message['content']
        except (UnicodeDecodeError, KeyError, TypeError, ValueError):
            raise ProviderError('AI provider response is not readable JSON') from None
        if not isinstance(content, str) or not content.strip():
            raise ProviderError('AI provider response is empty')
        if len(content) > self.max_response_chars:
            raise ProviderError('AI provider response too large')
        try:
            payload = json.loads(content)
        except ValueError:
            raise ProviderError('AI provider content is not JSON') from None
        if not isinstance(payload, dict):
            raise ProviderError('AI provider content is not a JSON object')
        schema_text = json.dumps(schema, ensure_ascii=False) if schema is not None else ''
        done_reason = envelope.get('done_reason')
        self.last_usage = {
            'input_tokens': envelope.get('prompt_eval_count'),
            'output_tokens': envelope.get('eval_count'),
            'prompt_tokens_estimated': estimate_tokens(rules) + estimate_tokens(data) + estimate_tokens(schema_text),
            'num_ctx': body['options']['num_ctx'],
            'num_predict': self.num_predict,
            'model': envelope.get('model') or self.model,
            'duration_ms': round((envelope.get('total_duration') or 0) / 1_000_000, 3),
            'load_duration_ms': round((envelope.get('load_duration') or 0) / 1_000_000, 3),
            'prompt_eval_duration_ms': round((envelope.get('prompt_eval_duration') or 0) / 1_000_000, 3),
            'eval_duration_ms': round((envelope.get('eval_duration') or 0) / 1_000_000, 3),
            'done_reason': done_reason,
            'truncated': done_reason == 'length',
            'memory': envelope.get('memory'),
        }
        return json.dumps(payload, ensure_ascii=False)


def provider_from_env():
    """Build the configured provider; raises ValueError if no model is set."""
    return OpenAICompatibleProvider()
