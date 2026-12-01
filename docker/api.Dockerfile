FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.8 /uv /uvx /bin/

WORKDIR /workspace
COPY backend/alembic.ini backend/alembic.ini
COPY backend/migrations backend/migrations
COPY pyproject.toml uv.lock ./
COPY backend/pyproject.toml backend/pyproject.toml
COPY backend/src backend/src
COPY sdk/pyproject.toml sdk/pyproject.toml
COPY sdk/src sdk/src
COPY simulation/task-spec/pyproject.toml simulation/task-spec/pyproject.toml
COPY simulation/task-spec/src simulation/task-spec/src
COPY simulation/suites/coding simulation/suites/coding
COPY scripts/seed_demo_data.py scripts/seed_demo_data.py

RUN uv sync --frozen --package agentbench-api --no-dev

ENV PATH="/workspace/.venv/bin:${PATH}"

CMD ["uvicorn", "agentbench_api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]