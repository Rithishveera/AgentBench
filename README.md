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

Requirements: Docker Compose v2 and GNU Make. The demo does not need `.env`, an
LLM key, or an agent service. From the repository root:

```sh
make demo
```

Open [http://localhost:3000](http://localhost:3000). The dashboard shows four
fictional agents and a paired coding benchmark. Costs, outcomes, and timelines
are deterministic **synthetic demo data**; the demo neither calls an LLM nor
executes new benchmark jobs. Its credentials are fixed, local-only, and its
ports bind to loopback. `make demo` is idempotent.

Stop the demo while keeping its database:

```sh
docker compose -f docker/docker-compose.demo.yml down
```

To delete the demo database volume as well:

```sh
docker compose -f docker/docker-compose.demo.yml down -v
```

## Configure and run real benchmarks

`.env.example` is the tracked template; `.env` is intentionally ignored by Git
because it contains secrets. Create a local copy and edit it:

```sh
# macOS / Linux / Git Bash
cp .env.example .env

# PowerShell
Copy-Item .env.example .env
```

Set unique local database/Redis passwords, `API_KEY`, and a Fernet
`ENCRYPTION_KEY`. Generate a Fernet key in the project Python environment:

```sh
uv run --package agentbench-api python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep the passwords in `DATABASE_URL` and `REDIS_URL` aligned with
`POSTGRES_PASSWORD` and `REDIS_PASSWORD`. For the full worker stack, also set
`LITELLM_MASTER_KEY`, `OPENAI_API_KEY`, and `PLAIN_CODER_SECRET`; the provider
key is required to make real model calls. Never reuse demo credentials.

Start the platform, worker, and example agent:

```sh
docker compose --env-file .env -f docker/docker-compose.yml --profile worker --profile agents up -d --build --wait
```

Then open [http://localhost:3000](http://localhost:3000), register an externally
reachable agent URL, and create a benchmark. The worker and validation sandbox
require Docker and the configured Docker socket proxy. Review
[docs/networking.md](docs/networking.md) before exposing any service.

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
