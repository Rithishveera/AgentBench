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

## Try the demo

Requirements: Docker Compose v2 and `make`. No external LLM key or running agent
is needed. The demo uses a local-only API key between its containers; it is not
an account credential and the ports bind to loopback.

```sh
make demo
```

Open [http://localhost:3000](http://localhost:3000). The dashboard contains four
fictional agents and a paired coding benchmark. Costs, outcomes, and timelines
are deterministic **synthetic demo data**, clearly marked in the UI; the demo
does not call an LLM or execute new benchmark jobs. `make demo` can be run again
without duplicating or changing the seeded results.

Stop the demo with:

```sh
docker compose -f docker/docker-compose.demo.yml down
```

## Run real benchmarks

1. Copy `.env.example` to `.env`; set unique local passwords, `API_KEY`, and a
   Fernet `ENCRYPTION_KEY` (`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`).
2. Set `OPENAI_API_KEY`, `LITELLM_MASTER_KEY`, and `PLAIN_CODER_SECRET` for the
   example agent and gateway.
3. Start the platform and worker/agent profiles:

   ```sh
   docker compose -f docker/docker-compose.yml --profile worker --profile agents up -d --build --wait
   ```

4. Open [http://localhost:3000](http://localhost:3000), register an externally
   reachable agent URL, and create a benchmark.

The worker and sandbox require Docker plus the configured Docker socket proxy.
Never use demo credentials outside the loopback-only demo deployment.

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

## Screenshots

- Leaderboard: screenshot placeholder — success, pass^k, cost, latency, and
  uncertainty.
- Run inspector: screenshot placeholder — step timeline, retries, and verdict.
- Compare: screenshot placeholder — task disagreements and lazy-loaded charts.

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
