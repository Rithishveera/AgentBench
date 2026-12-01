# Architecture and threat model

## Decisions

- Agents are external HTTP services. They receive visible fixtures only and
  return a patch or answer through the run contract in the agent SDK.
- A task is versioned by a digest over canonical `task.yaml` and the fixture /
  hidden tree. A digest change requires a version bump.
- Hidden tests and `reference/solution.patch` stay on the platform. Untrusted
  patches are applied and tested only in the validator sandbox.
- Run lifecycle is `queued`, `running`, then a terminal state. Infrastructure
  failures are retried and excluded from scoring; agent errors and timeouts are
  scored as failures.
- LiteLLM spend logs are authoritative for real run cost and token counts.
  Agent-reported telemetry is display-only. The local demo is an explicit
  exception for presentation: its `is_demo` rows contain synthetic usage and
  must not be interpreted as gateway measurements.
- Aggregates are computed at benchmark finalization and stored in
  `benchmark.summary`; read endpoints use those summaries.

## Repository layout

- `backend/src/agentbench_api/core/` contains configuration, crypto, logging,
  and API dependencies; `db/` contains sessions, repositories, and ORM models.
- `backend/src/agentbench_api/services/` groups execution, orchestration,
  scoring, LLM/fault, and demo functionality by responsibility.
- `backend/alembic.ini` and `backend/migrations/` own API schema migrations.
  API tests are grouped under `backend/tests/` by domain.
- `frontend/src/app/` contains routes; `frontend/src/components/` groups UI
  components into layout, leaderboard, agents, benchmark, run, compare, and UI.
- `simulation/agents/plain-coder/tools/` contains tools shipped with the
  example agent.
- `simulation/task-spec/` and `simulation/suites/` define and provide tasks.
- `simulation/sandbox/` owns the validator image; `simulation/litellm/` owns
  the gateway configuration and fault hook.
- `docker/` owns Compose files, application images, nginx, and Postgres config.
- `docs/design/web-design-system/` keeps the design-system migration records.

## Request and callback boundaries

The platform signs outbound run requests with an agent-specific HMAC secret.
Callback tokens are random, hashed at rest, scoped to one run, and expire after
the run timeout plus grace. Callback batches are idempotent by `(run_id, seq)`.
The browser talks to a same-origin Next.js BFF; the static API key stays
server-side.

Agent URL validation rejects loopback, private, link-local, and cloud metadata
addresses unless explicitly allowed. DNS is resolved and pinned for the actual
call; redirects are disabled and the destination is rechecked.

## Sandbox boundary

Only the worker communicates with the Docker socket proxy. Validation
containers have no network, run non-root with read-only root filesystems,
capability drops, no-new-privileges, bounded memory/CPU/PIDs/output, and a
wall-clock limit. Containers are removed in `finally` and are labeled for
orphan cleanup.

## Threat model and non-goals

The platform is designed to limit damage from a malicious or buggy agent and
from malicious patches. It does not claim to defend against:

- A compromised host, Docker daemon, kernel, or administrator.
- Denial of service against the deployment host or upstream services beyond the
  configured concurrency, resource, timeout, and payload caps.
- A malicious or compromised task author, API-key holder, or model provider.
- Side channels, covert channels, or all possible sandbox escapes.
- Multi-tenant isolation, user identity/roles, or production-grade account
  management; MVP authentication is a single static API key.
- Plain HTTP exposure to untrusted networks. Production deployments must add
  appropriate TLS, secret management, network policy, and operational controls.

The demo binds its dashboard/API ports to loopback and uses fixed local-only
credentials. Do not expose it to a network.
