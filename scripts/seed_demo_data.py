"""Seed a stable, synthetic coding benchmark for the local demo."""

from __future__ import annotations

import asyncio
import random
from datetime import timedelta

from agentbench_api.core.config import Settings
from agentbench_api.core.crypto import encrypt_agent_secret
from agentbench_api.db.models import Agent, Benchmark, FaultEvent, Run
from agentbench_api.db.repositories import (
    bulk_insert_steps,
    claim_run,
    mark_run_terminal,
)
from agentbench_api.db.session import get_engine, get_session_factory
from agentbench_api.services.demo.demo_seed import (
    DEMO_BENCHMARK_ID,
    DEMO_EPOCH,
    DEMO_SEED,
    PERSONAS,
    _agent_id,
    _sample_outcome,
    _step_events,
)
from agentbench_api.services.orchestration.orchestrator import create_benchmark
from agentbench_api.services.scoring.benchmark_summary import finalize_benchmark
from agentbench_tasks.loader import Suite, load_suite
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def _ensure_agents(
    session: AsyncSession,
    settings: Settings,
) -> None:
    for persona in PERSONAS:
        agent_id = _agent_id(persona)
        existing = await session.get(Agent, agent_id)
        if existing is not None:
            if not existing.is_demo or existing.name != persona.name:
                raise RuntimeError(f"demo agent ID is already in use: {agent_id}")
            continue
        session.add(
            Agent(
                id=agent_id,
                name=persona.name,
                url=f"https://{persona.slug}.demo.invalid",
                category="coding",
                framework_tag=persona.description,
                secret_encrypted=encrypt_agent_secret(
                    f"local-demo-only:{persona.slug}",
                    settings.encryption_key,
                ),
                max_concurrency=2,
                is_demo=True,
                created_at=DEMO_EPOCH - timedelta(days=14),
                last_health_check_at=DEMO_EPOCH,
            )
        )
    await session.commit()


async def seed_demo_data(
    *,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
    settings: Settings | None = None,
    suite: Suite | None = None,
) -> bool:
    """Create one deterministic paired benchmark; return False when already seeded."""
    app_settings = settings or Settings()
    factory = session_factory or get_session_factory()
    coding_suite = suite or load_suite(app_settings.suites_dir / "coding")
    async with factory() as session:
        await _ensure_agents(session, app_settings)
        existing = await session.get(Benchmark, DEMO_BENCHMARK_ID)
        if existing is not None:
            if not existing.is_demo or existing.summary is None:
                raise RuntimeError(
                    "the existing demo benchmark is incomplete or invalid"
                )
            return False

        agent_ids = [_agent_id(persona) for persona in PERSONAS]
        benchmark = await create_benchmark(
            session,
            "coding",
            agent_ids,
            repetitions=2,
            fault_flags={"rate_limit_429": {"count": 1, "at_call": 2}},
            paired=True,
            seed=DEMO_SEED,
            suites={"coding": coding_suite},
            benchmark_id=DEMO_BENCHMARK_ID,
            is_demo=True,
        )
        benchmark.created_at = DEMO_EPOCH
        await session.flush()

        runs = list(
            (
                await session.scalars(
                    select(Run).where(Run.benchmark_id == benchmark.id).order_by(Run.id)
                )
            ).all()
        )
        persona_by_id = {_agent_id(persona): persona for persona in PERSONAS}
        task_order = {task.id: index for index, task in enumerate(coding_suite.tasks)}
        runs.sort(
            key=lambda run: (
                task_order[run.task_id],
                PERSONAS.index(persona_by_id[run.agent_id]),
                run.attempt_no,
                run.fault_mode,
            )
        )
        rng = random.Random(DEMO_SEED)
        fault_events: list[FaultEvent] = []
        for index, run in enumerate(runs):
            persona = persona_by_id[run.agent_id]
            outcome = _sample_outcome(persona, run.task_id, run.fault_mode, rng)
            started_at = DEMO_EPOCH + timedelta(days=1, minutes=index * 4)
            events = _step_events(outcome, started_at, rng)
            if await claim_run(session, run.id) is None:
                raise RuntimeError(f"could not claim demo run {run.id}")
            await bulk_insert_steps(session, run.id, events, is_demo=True)
            passed = outcome.status == "completed" and outcome.passed
            verdict = (
                {
                    "passed": passed,
                    "score": 1.0 if passed else 0.0,
                    "error_kind": "none" if passed else "tests_failed",
                    "details": {
                        "summary": (
                            "All hidden checks passed."
                            if passed
                            else "A synthetic demo test failure."
                        )
                    },
                }
                if outcome.status == "completed"
                else None
            )
            await mark_run_terminal(
                session,
                run.id,
                outcome.status,
                verdict=verdict,
                failure_cause=(
                    None
                    if passed
                    else "test_failure"
                    if outcome.status == "completed"
                    else outcome.status
                ),
                error=(
                    None
                    if outcome.status == "completed"
                    else f"Synthetic demo {outcome.status.replace('_', ' ')}."
                ),
                duration_ms=outcome.duration_ms,
            )
            run.cost_usd = outcome.cost_usd
            run.tokens_in = outcome.tokens_in
            run.tokens_out = outcome.tokens_out
            run.steps_count = len(events)
            run.tool_calls = 1
            run.started_at = started_at
            run.finished_at = started_at + timedelta(milliseconds=outcome.duration_ms)
            run.is_demo = True
            if outcome.fault_type is not None:
                fault_events.append(
                    FaultEvent(
                        run_id=run.id,
                        seq=0,
                        fault_type=outcome.fault_type,
                        ts=started_at + timedelta(seconds=1),
                        agent_reaction=(
                            "retried_ok"
                            if outcome.retry and passed
                            else "gave_up"
                            if outcome.status != "completed"
                            else "degraded"
                        ),
                        is_demo=True,
                        detail={"synthetic": True, "persona": persona.slug},
                    )
                )
        session.add_all(fault_events)
        await session.commit()

    await finalize_benchmark(benchmark.id, session_factory=factory)
    async with factory() as session:
        finalized = await session.get(Benchmark, DEMO_BENCHMARK_ID)
        if finalized is None or finalized.summary is None:
            raise RuntimeError("demo benchmark finalization did not persist a summary")
        finalized.created_at = DEMO_EPOCH
        finalized.finished_at = DEMO_EPOCH + timedelta(days=2)
        finalized.is_demo = True
        await session.commit()
    return True


async def _main() -> None:
    settings = Settings()
    try:
        created = await seed_demo_data(settings=settings)
        print(
            "Seeded paired demo benchmark."
            if created
            else "Demo benchmark already seeded."
        )
    finally:
        await get_engine().dispose()


if __name__ == "__main__":
    asyncio.run(_main())
