"""Reproducible fictional agents and run telemetry for the local demo."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from agentbench_sdk.schemas import StepEvent

DEMO_SEED = 15015
DEMO_NAMESPACE = uuid5(NAMESPACE_URL, "agentbench.demo.module15")
DEMO_BENCHMARK_ID = uuid5(DEMO_NAMESPACE, "coding-paired-benchmark")
DEMO_EPOCH = datetime(2026, 1, 15, tzinfo=UTC)
FAULT_TYPES = ("rate_limit_429", "latency_spike", "empty_response", "error_5xx")


@dataclass(frozen=True)
class Persona:
    slug: str
    name: str
    description: str
    baseline_success: float
    faulted_success: float
    cost_micros: int
    duration_ms: int
    tokens_in: int
    retry_chance: float


PERSONAS = (
    Persona(
        "ledgerline",
        "Ledgerline",
        "Accurate, careful, and premium-priced",
        0.96,
        0.82,
        118_000,
        31_000,
        6_400,
        0.82,
    ),
    Persona(
        "pocketpatch",
        "PocketPatch",
        "Cheap and quick, but inconsistent",
        0.68,
        0.48,
        9_000,
        12_000,
        1_300,
        0.58,
    ),
    Persona(
        "faultline",
        "Faultline",
        "Strong on clean runs, brittle under faults",
        0.93,
        0.28,
        76_000,
        24_000,
        4_800,
        0.24,
    ),
    Persona(
        "quickdraw",
        "Quickdraw",
        "Fast, inexpensive, and middling on correctness",
        0.61,
        0.43,
        21_000,
        4_500,
        1_900,
        0.42,
    ),
)


@dataclass(frozen=True)
class Outcome:
    status: Literal["completed", "agent_error", "timeout"]
    passed: bool
    retry: bool
    duration_ms: int
    cost_usd: Decimal
    tokens_in: int
    tokens_out: int
    fault_type: str | None


def _agent_id(persona: Persona) -> UUID:
    return uuid5(DEMO_NAMESPACE, f"agent:{persona.slug}")


def _sample_outcome(
    persona: Persona,
    task_id: str,
    fault_mode: str,
    rng: random.Random,
) -> Outcome:
    faulted = fault_mode == "faulted"
    success_rate = persona.faulted_success if faulted else persona.baseline_success
    passed = rng.random() < success_rate
    status: Literal["completed", "agent_error", "timeout"] = "completed"
    if persona.slug == "pocketpatch" and faulted and task_id == "fix-failing-test":
        status, passed = "agent_error", False
    elif persona.slug == "faultline" and faulted and task_id == "refactor-extract-func":
        status, passed = "timeout", False
    elif not passed and rng.random() < 0.12:
        status = "agent_error" if rng.random() < 0.65 else "timeout"

    retry = faulted and rng.random() < persona.retry_chance
    duration = max(
        500,
        persona.duration_ms
        + rng.randint(-max(200, persona.duration_ms // 8), persona.duration_ms // 8)
        + (6_000 if faulted else 0)
        + (3_500 if retry else 0),
    )
    cost_micros = persona.cost_micros + rng.randrange(
        0, max(1, persona.cost_micros // 5)
    )
    if faulted:
        cost_micros += persona.cost_micros // 10
    if retry:
        cost_micros += persona.cost_micros // 8
    return Outcome(
        status=status,
        passed=passed,
        retry=retry,
        duration_ms=duration,
        cost_usd=Decimal(cost_micros) / Decimal(1_000_000),
        tokens_in=persona.tokens_in + rng.randrange(0, max(1, persona.tokens_in // 5)),
        tokens_out=180 + rng.randrange(0, 420),
        fault_type=FAULT_TYPES[rng.randrange(len(FAULT_TYPES))] if faulted else None,
    )


def _step_events(
    outcome: Outcome,
    started_at: datetime,
    rng: random.Random,
) -> list[StepEvent]:
    first_duration = max(100, outcome.duration_ms // 3)
    tool_duration = min(
        rng.randrange(120, 640),
        max(1, outcome.duration_ms - first_duration - 1),
    )
    next_started_at = started_at + timedelta(
        milliseconds=first_duration + tool_duration
    )
    events = [
        StepEvent(
            seq=0,
            type="llm",
            started_at=started_at.isoformat(),
            duration_ms=first_duration,
            ok=True,
            payload={"model": "demo/simulated-coder", "phase": "analysis"},
        ),
        StepEvent(
            seq=1,
            type="tool",
            started_at=(
                started_at + timedelta(milliseconds=first_duration)
            ).isoformat(),
            duration_ms=tool_duration,
            ok=True,
            payload={"name": "inspect_visible_fixture"},
        ),
    ]
    next_seq = 2
    if outcome.retry:
        retry_duration = min(
            rng.randrange(250, 1_800),
            max(1, outcome.duration_ms - first_duration - tool_duration - 1),
        )
        events.append(
            StepEvent(
                seq=next_seq,
                type="retry",
                started_at=next_started_at.isoformat(),
                duration_ms=retry_duration,
                ok=outcome.status == "completed" and outcome.passed,
                payload={"reason": "temporary upstream fault", "attempt": 2},
            )
        )
        next_seq += 1
        next_started_at += timedelta(milliseconds=retry_duration)
    final_duration = max(
        1,
        outcome.duration_ms
        - first_duration
        - tool_duration
        - (events[-1].duration_ms if outcome.retry else 0),
    )
    events.append(
        StepEvent(
            seq=next_seq,
            type="llm",
            started_at=next_started_at.isoformat(),
            duration_ms=final_duration,
            ok=outcome.status == "completed",
            payload={"model": "demo/simulated-coder", "phase": "patch"},
        )
    )
    return events
