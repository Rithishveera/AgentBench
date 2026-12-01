.PHONY: up down check test fmt sandbox-image qa-tasks migrate check-agent-network gen-types demo

up:
	docker compose --env-file .env -f docker/docker-compose.yml up -d --wait

down:
	docker compose --env-file .env -f docker/docker-compose.yml down

check:
	uv run --all-packages ruff check .
	uv run --all-packages ruff format --check .
	uv run --all-packages mypy --strict
	uv run --all-packages pytest

	corepack pnpm --filter @agentbench/web check-tokens
	corepack pnpm --filter @agentbench/web test
	corepack pnpm --filter @agentbench/web build
	API_KEY="$${API_KEY:-agentbench-test-key}" corepack pnpm --filter @agentbench/web test:security

gen-types:
	corepack pnpm --filter @agentbench/web gen-types

test:
	uv run --all-packages pytest

fmt:
	uv run --all-packages ruff check --fix .
	uv run --all-packages ruff format .

sandbox-image:
	docker build --target sandbox -f simulation/sandbox/sandbox.Dockerfile -t agentbench/sandbox:py312 .

qa-tasks:
	docker compose --env-file .env -f docker/docker-compose.yml --profile qa run --rm --build qa-runner

migrate:
	uv run --package agentbench-api alembic -c backend/alembic.ini upgrade head

check-agent-network:
	docker compose --env-file .env -f docker/docker-compose.yml --profile network-check run --rm --build plain-coder-network-check

demo:
	docker compose -f docker/docker-compose.demo.yml up -d --build --wait
	docker compose -f docker/docker-compose.demo.yml exec -T api alembic -c backend/alembic.ini upgrade head
	docker compose -f docker/docker-compose.demo.yml exec -T api python scripts/seed_demo_data.py
	@echo "AgentBench demo ready at http://localhost:3000"
