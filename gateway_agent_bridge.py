"""Non-invasive bridge preparing OpenAICompatibleAdapter for AgentPool registration.

Implements the AgentPool interface contract (``status()``, ``offers()``, ``run()``,
``levels()``, ``key``) without editing ``agents.py`` or ``orchestrator.py`` while
S2/S4 are active. Strictly read-only and guarded by ``openai_gateway.classify_billing``.
"""
from __future__ import annotations

import json
import urllib.parse
from dataclasses import dataclass

import openai_gateway


@dataclass(frozen=True)
class BridgeStatus:
    state: str
    detail: str
    quota: str | None = None
    reset_at: float | None = None
    retry_at: float | None = None
    used: float | None = None

    @property
    def ready(self) -> bool:
        return self.state == 'ready'


class GatewayPoolAgent:
    """Wraps an OpenAICompatibleAdapter with the AgentPool contract."""

    can_write = False
    subscription = False
    advanced = False

    def __init__(self, adapter: openai_gateway.OpenAICompatibleAdapter, *,
                 label: str = '', level: int = 0, sheet_mode: str | None = None):
        self.adapter = adapter
        self.id = adapter.config.id
        self.label = label or self.id
        self.model = adapter.config.model
        self.key = f'{self.id}/{self.model}'
        self._level = int(level)
        self._sheet_mode = sheet_mode
        host = (urllib.parse.urlparse(adapter.base_url).hostname or '').lower()
        self.local = host in ('localhost', '127.0.0.1', '::1')

    def levels(self) -> tuple[int, ...]:
        return (self._level,)

    def offers(self) -> list[str]:
        return self.adapter.discover_models()

    def status(self) -> BridgeStatus:
        billing, reason = openai_gateway.classify_billing(
            self.adapter.base_url, self.model, sheet_mode=self._sheet_mode,
        )
        if billing in ('refused_paid', 'unknown_risk'):
            return BridgeStatus('unavailable', reason)
        try:
            models = self.adapter.discover_models()
        except openai_gateway.GatewayError as exc:
            state = 'quota' if exc.kind == 'quota' else 'signed_out' if exc.kind == 'auth' else 'unavailable'
            return BridgeStatus(state, str(exc))
        if not models:
            return BridgeStatus('unavailable', f'{self.label} : aucun modèle exposé.')
        if self.model not in models:
            return BridgeStatus('unavailable', f'{self.label} : modèle {self.model} absent ({len(models)} disponibles).')
        return BridgeStatus('ready', f'Prêt ({billing}).', quota='sans quota' if self.local else None)

    def run(self, prompt: str, cwd=None, mode: str = 'read', schema=None, timeout=None, cancel=None):
        """Execute a single read-only call and return AgentPool's 4-tuple."""
        if mode != 'read':
            raise openai_gateway.GatewayError('config', 'Passerelle générique limitée au mode lecture seule.')
        system = 'Réponds uniquement par un objet JSON valide.' if schema is not None else ''
        result = self.adapter.chat(system, prompt, model=self.model, json_object=schema is not None)
        text = result['text']
        structured = None
        if schema is not None:
            try:
                parsed = json.loads(text)
                structured = parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                structured = None
        cost = 0.0 if self.local else None
        usage = {
            'input_tokens': result['usage'].get('input_tokens'),
            'output_tokens': result['usage'].get('output_tokens'),
            'model': result['model'],
        }
        return text, structured, cost, usage
