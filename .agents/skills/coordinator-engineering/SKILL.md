---
name: coordinator-engineering
description: Develop and harden AI Coordinator itself, only inside the AI Coordinator repository. Use when modifying its orchestration, agents, missions, persistence, recovery, quotas, interface or integration. Do not use to pilot another project from AI Coordinator, nor for generic framing or delivery (intelligent-project-framing, quality-and-delivery).
---

# Coordinator Engineering

Repository-specific: only inside AI Coordinator, an independent universal software product — not a component of FICSIT AI or of any project it pilots. Read the authorised lot and the sources of truth in force (`AGENTS.md`, `TASKS.md`, cahier des charges, architecture, `COORDINATION.md`, `PILOTAGE_INTELLIGENT.md`) before touching anything.

## Rules

- Preserve independence from piloted projects: never integrate a dependency specific to FICSIT AI or to another user project. Keep the architecture adaptable to any language and environment.
- Preserve existing responsibilities and contracts. Secure state transitions, concurrency and reservations; prevent double execution.
- Guarantee reliable, idempotent recovery. Preserve data across SQLite migrations.
- Protect secrets and sensitive files. Respect quotas and spending authorisations. Never silently degrade quality when the agent changes.
- Apply user-centred ergonomic reasoning to every interaction; absorb complexity in the software rather than transferring it to the user.
- Test interruptions, errors, recovery and conflicts. Distinguish simulated agents from real providers.
- Preserve mission isolation and consent before any integration. Modify no piloted project from this work.
- Hand results to `quality-and-delivery` for checking and delivery; this skill grants no extra permission.

## Output

Modifications · guarantees verified · tests · measures · limits · residual risks · lot status.
