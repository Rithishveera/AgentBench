from __future__ import annotations

import random
from datetime import datetime
from decimal import Decimal

from agentbench_api.services.demo.demo_seed import (
    DEMO_EPOCH,
    DEMO_SEED,
    PERSONAS,
    Outcome,
    _agent_id,
    _sample_outcome,
    _step_events,
)


def test_demo_personas_generate_repeatable_seeded_outcomes() -> None:
    def outcomes() -> list[Outcome]:
        rng = random.Random(DEMO_SEED)
        return [
            _sample_outcome(persona, task_id, mode, rng)
            for task_id in (
                "add-feature-edge-cases",
                "fix-failing-test",
                "refactor-extract-func",
            )
            for persona in PERSONAS
            for mode in ("none", "faulted")
        ]

    assert outcomes() == outcomes()
    generated = outcomes()
    assert any(item.status == "agent_error" for item in generated)
    assert any(item.status == "timeout" for item in generated)
    assert len({_agent_id(persona) for persona in PERSONAS}) == 4
    assert PERSONAS[0].cost_micros > PERSONAS[1].cost_micros
    assert PERSONAS[2].baseline_success > PERSONAS[2].faulted_success


def test_demo_retry_timeline_is_ordered_and_bounded_by_run_duration() -> None:
    outcome = Outcome(
        status="completed",
        passed=True,
        retry=True,
        duration_ms=6_000,
        cost_usd=Decimal("0.12"),
        tokens_in=100,
        tokens_out=200,
        fault_type="rate_limit_429",
    )
    events = _step_events(outcome, DEMO_EPOCH, random.Random(DEMO_SEED))

    timestamps = [datetime.fromisoformat(event.started_at) for event in events]
    assert timestamps == sorted(timestamps)
    assert events[2].type == "retry"
    assert sum(event.duration_ms for event in events) <= outcome.duration_ms
