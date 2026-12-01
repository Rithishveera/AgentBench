FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.8 /uv /uvx /bin/

WORKDIR /workspace
COPY pyproject.toml uv.lock ./
COPY backend/pyproject.toml backend/pyproject.toml
COPY sdk/pyproject.toml sdk/pyproject.toml
COPY simulation/task-spec/pyproject.toml simulation/task-spec/pyproject.toml
COPY sdk/src sdk/src
COPY simulation/agents/plain-coder/agent.py simulation/agents/plain-coder/agent.py
COPY simulation/agents/plain-coder/tools/network_probe.py simulation/agents/plain-coder/tools/network_probe.py

RUN uv sync --frozen --package agentbench-sdk --no-dev

ENV PATH="/workspace/.venv/bin:${PATH}"
EXPOSE 8000
CMD ["python", "simulation/agents/plain-coder/agent.py"]
