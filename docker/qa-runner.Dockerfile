FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.8 /uv /uvx /bin/

WORKDIR /workspace
COPY pyproject.toml uv.lock ./
COPY backend/pyproject.toml backend/pyproject.toml
COPY backend/src backend/src
COPY sdk/pyproject.toml sdk/pyproject.toml
COPY sdk/src sdk/src
COPY simulation/task-spec/pyproject.toml simulation/task-spec/pyproject.toml
COPY simulation/task-spec/src simulation/task-spec/src
COPY simulation/suites/coding simulation/suites/coding

RUN uv sync --frozen --package agentbench-api --no-dev

ENV PATH="/workspace/.venv/bin:${PATH}" \
    DOCKER_HOST="tcp://docker-socket-proxy:2375"

CMD ["python", "-m", "agentbench_api.services.execution.validator", "check", "simulation/suites/coding"]