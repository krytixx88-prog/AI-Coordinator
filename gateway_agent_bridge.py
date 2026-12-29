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
    paid_credits: bool = False

    @property
    def ready(self) -> bool:
        return self.state == 'ready'


class GatewayPoolAgent:
    """Wraps an OpenAICompatibleAdapter with the AgentPool contract."""

    can_write = False
    subscription = False
    advanced = False

    def __init__(self, adapter: openai_gateway.OpenAICompatibleAdapter, *,
                 label: str = '', level: int = 0, sheet_mode: str | None = None,
                 capabilities: tuple[str, ...] = (), delegation: bool = False,
                 quota_group: str | None = None, spend_cap_eur: float | None = None,
                 authorized_spend: bool = False):
        self.adapter = adapter
        self.id = adapter.config.id
        self.label = label or self.id
        self.model = adapter.config.model
        self.key = f'{self.id}/{self.model}'
        self._level = int(level)
        self._sheet_mode = sheet_mode
        self._spend_cap_eur = spend_cap_eur
        self._authorized_spend = authorized_spend
        self.capabilities = tuple(capabilities)
        self.delegation = bool(delegation)
        self.quota_group = quota_group
        host = (urllib.parse.urlparse(adapter.base_url).hostname or '').lower()
        self.local = host in ('localhost', '127.0.0.1', '::1')

    def levels(self) -> tuple[int, ...]:
        return (self._level,)

    def offers(self) -> list[str]:
        return self.adapter.discover_models()

    def status(self) -> BridgeStatus:
        billing, reason = openai_gateway.classify_billing(
            self.adapter.base_url, self.model, sheet_mode=self._sheet_mode,
            spend_cap_eur=self._spend_cap_eur,
        )
        if billing in ('refused_paid', 'unknown_risk'):
            return BridgeStatus('unavailable', reason)
        if billing == 'capped_authorized' and not self._authorized_spend:
            return BridgeStatus('unavailable', 'Dépense plafonnée non autorisée explicitement.')
        try:
            models = self.adapter.discover_models()
        except openai_gateway.GatewayError as exc:
            state = ('quota' if exc.kind == 'quota' else 'signed_out'
                     if exc.kind == 'auth' else 'unavailable')
            return BridgeStatus(state, str(exc), reset_at=getattr(exc, 'reset_at', None),
                                retry_at=getattr(exc, 'retry_at', None))
        if not models:
            return BridgeStatus('unavailable', f'{self.label} : aucun modèle exposé.')
        if self.model not in models:
            return BridgeStatus('unavailable', f'{self.label} : modèle {self.model} absent ({len(models)} disponibles).')
        return BridgeStatus('ready', f'Prêt ({billing}).', quota='sans quota' if self.local else None)

    def run(self, prompt: str, cwd=None, mode: str = 'read', schema=None, timeout=None, cancel=None):
        """Execute a single read-only call and return AgentPool's 4-tuple."""
        if mode != 'read':
            raise openai_gateway.GatewayError('config', 'Passerelle générique limitée au mode lecture seule.')
        billing, reason = openai_gateway.classify_billing(
            self.adapter.base_url, self.model, sheet_mode=self._sheet_mode,
            spend_cap_eur=self._spend_cap_eur,
        )
        if billing not in ('local_free', 'verified_free') and not (
            billing == 'capped_authorized' and self._authorized_spend
        ):
            raise openai_gateway.GatewayError('cost', reason)
        system = 'Réponds uniquement par un objet JSON valide.' if schema is not None else ''
        try:
            result = self.adapter.chat(system, prompt, model=self.model, json_object=schema is not None)
        except openai_gateway.GatewayError as exc:
            from agents import AgentError
            kind = {
                'quota': 'quota',
                'auth': 'auth',
                'timeout': 'timeout',
                'output_limit': 'output_limit',
                'transport': 'unavailable',
                'transient': 'transient',
                'cost': 'cost',
            }.get(exc.kind, 'unavailable')
            raise AgentError(kind, str(exc),
                             reset_at=getattr(exc, 'reset_at', None),
                             retry_at=getattr(exc, 'retry_at', None)) from None
        text = result['text']
        structured = None
        if schema is not None:
            try:
                parsed = json.loads(text)
                structured = parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                structured = None
        cost = 0.0 if billing in ('local_free', 'verified_free') else None
        usage = {
            'input_tokens': result['usage'].get('input_tokens'),
            'output_tokens': result['usage'].get('output_tokens'),
            'model': result['model'],
        }
        return text, structured, cost, usage


def attach_gateways(pool, adapters: list[openai_gateway.OpenAICompatibleAdapter], *,
                    labels=None, levels=None, sheets=None,
                    authorized_spend=False) -> list[GatewayPoolAgent]:
    """Attach deduplicated, free or local gateway models to an existing AgentPool.

    No model is activated by the mere presence of an API key: billing, remote access
    and the free-only gate remain required. Unknown and paid remote configurations stay
    outside the pool.
    """
    labels = labels or {}
    levels = levels or {}
    sheets = sheets or {}
    discovery = openai_gateway.discover_and_deduplicate(adapters)
    attached = []
    for item in discovery['models']:
        adapter = next((a for a in adapters if a.config.id == item['adapter_id']), None)
        if adapter is None:
            continue
        sheet = sheets.get(adapter.config.id) or {}
        billing, _ = openai_gateway.classify_billing(
            adapter.base_url, item['model'], sheet_mode=sheet.get('mode'),
            spend_cap_eur=sheet.get('spend_cap_eur'),
        )
        if billing not in ('local_free', 'verified_free', 'capped_authorized'):
            continue
        if billing == 'capped_authorized' and not authorized_spend:
            continue
        sheet_free_only = sheet.get('free_only', True)
        if sheet_free_only:
            try:
                openai_gateway.check_free_model(
                    adapter.base_url, item['model'], free_only=True,
                    sheet_mode=sheet.get('mode'),
                    spend_cap_eur=sheet.get('spend_cap_eur'),
                )
            except openai_gateway.GatewayError:
                continue
        agent = GatewayPoolAgent(
            adapter, label=labels.get(adapter.config.id, adapter.config.id),
            level=int(levels.get(adapter.config.id, 0)),
            sheet_mode=sheet.get('mode'),
            capabilities=tuple(sheet.get('capacites') or ()),
            delegation=bool(sheet.get('delegation')),
            quota_group=sheet.get('quota_partage'),
            spend_cap_eur=sheet.get('spend_cap_eur'),
            authorized_spend=authorized_spend,
        )
        agent.model = item['model']
        agent.key = f'{agent.id}/{agent.model}'
        if agent.id in pool.agents:
            agent.id = f'{adapter.config.id}/{item["model"]}'
            agent.key = f'{agent.id}/{agent.model}'
        if agent.id in pool.agents:
            continue
        pool.agents[agent.id] = agent
        pool._cache.pop(agent.id, None)
        pool.set_enabled(agent.id, True)
        attached.append(agent)
    return attached
