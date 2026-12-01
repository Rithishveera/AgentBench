from __future__ import annotations

import asyncio
import re
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from agentbench_sdk import RunResult
from agentbench_sdk.integrations import plain


def test_adapter_guide_example_executes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    guide = Path(__file__).resolve().parents[2] / "docs" / "adapter-guide.md"
    content = guide.read_text(encoding="utf-8")
    snippets = re.findall(r"```python\s+(.*?)```", content, flags=re.DOTALL)
    assert len(snippets) == 1

    handlers: list[Any] = []
    monkeypatch.setattr(plain, "serve", handlers.append)
    namespace: dict[str, Any] = {"__name__": "__main__"}
    exec(compile(snippets[0], str(guide), "exec"), namespace)
    assert len(handlers) == 1

    class FakeContext:
        task = SimpleNamespace(prompt="Add a safe clamp function.")

        @asynccontextmanager
        async def tool(self, _name: str):
            yield

    result = asyncio.run(handlers[0](FakeContext()))
    assert isinstance(result, RunResult)
    assert result.answer == "I received: Add a safe clamp function."
