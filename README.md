# AgentBench

AgentBench measures how well external AI agents solve the same versioned tasks.
Register any framework as an HTTP service; the platform sends visible fixtures
and grades returned patches in an isolated validation sandbox.
Compare success rate, pass^k, cost, latency, and resilience under injected faults.
Benchmarks keep task digests and confidence intervals alongside their results.
Start with a seeded local demo, or connect your own agents and model gateway.

## Repository structure

```text
agentbench/
├── frontend/        # Next.js dashboard
├── backend/         # FastAPI + worker + DB + migrations
├── sdk/             # Agent SDK
├── simulation/      # Everything that runs agents on tasks
│   ├── task-spec/   # Task format + validators
│   ├── suites/      # Task content
│   ├── agents/      # Sample agents
│   ├── sandbox/     # Sandbox image, seccomp
│   └── litellm/     # LLM gateway + fault hook
├── docker/          # Dockerfiles, Compose, nginx, Postgres config
├── docs/
├── scripts/
└── Makefile, README.md, .env.example, pyproject.toml, pnpm-workspace.yaml
```

## Quick start: local demo

Requirements: Docker Desktop (or another Docker Engine) with Compose v2. The
demo does not need `.env`, an LLM key, Python, Node.js, or an agent service.
From PowerShell in the repository root, run:

```powershell
docker compose -f docker/docker-compose.demo.yml up -d --build --wait
docker compose -f docker/docker-compose.demo.yml exec -T api alembic -c backend/alembic.ini upgrade head
docker compose -f docker/docker-compose.demo.yml exec -T api python scripts/seed_demo_data.py
```

Open [http://localhost:3000](http://localhost:3000). The API health check is at
[http://localhost:8000/health](http://localhost:8000/health). The dashboard
shows four fictional agents and a paired coding benchmark. Costs, outcomes,
and timelines are deterministic **synthetic demo data**; the demo neither calls
an LLM nor executes new benchmark jobs. Its credentials are fixed, local-only,
and its ports bind to loopback. The seed command is idempotent. If you have GNU
Make installed, `make demo` runs the same startup steps.

Check services and logs in PowerShell:

```powershell
docker compose -f docker/docker-compose.demo.yml ps
docker compose -f docker/docker-compose.demo.yml logs -f
```

Stop the demo while keeping its database:

```powershell
docker compose -f docker/docker-compose.demo.yml down
```

To delete the demo database volume as well:

```powershell
docker compose -f docker/docker-compose.demo.yml down -v
```

## Configure and run real benchmarks

The local demo above is the recommended first run. For real agent/model runs,
`.env.example` is the tracked template and `.env` is a private local file
intentionally ignored by Git. Create it only if it does not already exist, so
you do not overwrite local credentials:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
```

### Values you need

| Variable(s) | Required for | Where the value comes from |
| --- | --- | --- |
| `POSTGRES_USER`, `POSTGRES_DB` | Full local stack | Keep the local defaults unless you need different names. |
| `POSTGRES_PASSWORD`, `REDIS_PASSWORD` | Full local stack | Generate separate random local passwords. Use URL-safe characters because these are also placed in connection URLs. |
| `API_KEY` | Full local stack | Generate a random secret; the web server uses it to authenticate to the API. |
| `ENCRYPTION_KEY` | Full local stack | Generate a Fernet key using the command below. |
| `LITELLM_MASTER_KEY` | Full Compose file; used by worker/model stack | Generate a random secret for the local LiteLLM gateway. |
| `OPENAI_API_KEY` | Full Compose file; required for real model calls | Obtain an API key from your model provider. This is the only value that must come from an external provider. |
| `PLAIN_CODER_SECRET` | Full Compose file; sample-agent profile | Generate a random local agent secret. |
| `POSTGRES_PORT`, `REDIS_PORT`, `API_PORT`, `WEB_PORT` | Optional | Keep defaults or change them if those ports are already occupied. |
| `LITELLM_MODEL`, `LITELLM_UPSTREAM_MODEL` | Optional | Keep defaults or choose a LiteLLM alias and provider model you can access. |

Generate random URL-safe local secrets (run once per secret) and a Fernet key:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
python -c "import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())"
```

Use the first command for `API_KEY`, both passwords, `LITELLM_MASTER_KEY`
(prefix its value with `sk-`), and `PLAIN_CODER_SECRET`. Use the second command
for `ENCRYPTION_KEY`. Enter your provider key for `OPENAI_API_KEY`. Keep
`DATABASE_URL` and `REDIS_URL` passwords aligned if you run the API directly on
your host; Compose constructs its own container connection URLs. Leave
`TEST_DATABASE_URL` unset unless you have created a separate disposable test
database. Do not expose local credentials or the Docker socket to the network.

Start the full local stack from PowerShell:

```powershell
docker compose --env-file .env -f docker/docker-compose.yml --profile worker --profile agents up -d --build --wait
```

Open [http://localhost:3000](http://localhost:3000). The API and web UI are
published only on loopback. Real runs additionally require an agent HTTP
service reachable by the platform and a valid provider key. The worker and
validation sandbox use the Docker socket proxy; review
[docs/networking.md](docs/networking.md) before changing network exposure.
Stop the full stack with:

```powershell
docker compose --env-file .env -f docker/docker-compose.yml down
```

### Host-only and test settings

`DATABASE_URL` and `REDIS_URL` are for running the API process directly on your
host; they must use `localhost` and the published ports. `DB_POOL_SIZE`,
`DB_MAX_OVERFLOW`, `ALLOWED_AGENT_HOSTS`, `CORS_ORIGINS`, and `SUITES_DIR` tune
that host-run API. They are not needed for the Docker Compose startup above.
`TEST_DATABASE_URL` is only for integration tests and must point to a dedicated
disposable database. Do not set `DOCKER_HOST` on your host: the worker image is
configured to use the restricted Docker socket proxy.

## Development

Install dependencies from the repository root:

```sh
uv sync --all-packages
corepack pnpm install --frozen-lockfile
```

Useful checks and maintenance commands:

```sh
make check
corepack pnpm --filter @agentbench/web typecheck
corepack pnpm --filter @agentbench/web test
corepack pnpm --filter @agentbench/web check-tokens
make qa-tasks
```

`make qa-tasks` requires Docker and the Docker socket proxy. See
[docs/adding-tasks.md](docs/adding-tasks.md) to add a task and
[docs/adapter-guide.md](docs/adapter-guide.md) to connect an agent.

## Architecture

```mermaid
flowchart LR
  Browser -->|same-origin| Web["Next.js dashboard / BFF"]
  Web -->|API key, server-side| API["FastAPI platform"]
  API <--> DB[(PostgreSQL)]
  API <--> Redis
  API -->|signed run request| Agent["External agent HTTP service"]
  Agent -->|per-run bearer callback| API
  Worker["arq worker"] --> API
  Worker -->|scoped model key| LLM["LiteLLM gateway"]
  Worker --> Proxy["Docker socket proxy"]
  Proxy --> Sandbox["Network-isolated validation sandbox"]
```

The demo omits the worker, gateway, and Docker proxy. It only serves persisted
synthetic results.

## Metrics

| Metric | Meaning |
| --- | --- |
| Success rate | Passed runs divided by scored runs; infrastructure errors are excluded. |
| pass^k | Probability estimate that a task passes at least one of k attempts. |
| Wilson 95% CI | Uncertainty interval reported with success-rate estimates. |
| Cost / success | LiteLLM spend divided by successful runs. Demo costs are synthetic. |
| Duration | Run latency summaries, including p50 and p95 in milliseconds. |
| Resilience | Faulted success rate relative to the paired baseline. |

See [docs/metrics.md](docs/metrics.md) for formulas, denominators, and examples.

## Security model

- Agent-produced code is untrusted and executes only in the validation sandbox;
  hidden tests and reference patches are never sent to agents.
- Agent URLs are checked against SSRF targets and DNS-pinned for platform calls.
- Callbacks use random, per-run bearer tokens with bounded lifetimes.
- Run requests, patches, event payloads, and sandbox outputs have size limits.
- Model access is routed through LiteLLM with per-run budgets; the dashboard
  browser never receives the platform API key.
- The demo's fixed credentials are deliberately local-only and are not suitable
  for a network-accessible deployment.

See [docs/architecture.md](docs/architecture.md) for the threat model and
[docs/networking.md](docs/networking.md) for the container network boundary.

## Limitations

- The local demo is read-only sample data, not a simulator or a security test.
- MVP authentication is one static API key, without users, roles, or tenancy.
- Agent quality varies with task selection, model versions, sample size, and
  external service availability; confidence intervals do not remove bias.
- The sandbox reduces risk but cannot guarantee protection from host-kernel or
  Docker-daemon compromise.

Progress history: [docs/PROGRESS.md](docs/PROGRESS.md).
