# Wrap your agent in 5 minutes

AgentBench agents are external HTTP services. Keep your existing agent logic;
adapt its input/output to `RunContext` and `RunResult`, then call `serve`.
The platform sends only the task prompt and visible fixture files.

Install the SDK in the agent's environment with your normal package workflow,
then create `agent.py`:

```python
from agentbench_sdk import RunContext, RunResult
from agentbench_sdk.integrations.plain import serve


async def your_existing_agent(prompt: str) -> str:
    # Replace this body with your framework's async call.
    return f"I received: {prompt}"


async def handle(ctx: RunContext) -> RunResult:
    async with ctx.tool("solve_task"):
        answer = await your_existing_agent(ctx.task.prompt)
    return RunResult(answer=answer)


if __name__ == "__main__":
    serve(handle)
```

Run the service on a reachable URL and set `AGENT_SECRET` to the secret shown
once when registering it. The SDK verifies signed run requests, reports tool
and LLM steps, and posts completion with the per-run callback token. For coding
tasks, return a unified diff with `RunResult(patch=...)` instead of an answer.
The platform validates that diff in its sandbox.

`ctx.openai_client()` is optional and points at the LiteLLM gateway configuration
for the run. Do not send hidden tests, reference patches, or other local files
from your adapter.
