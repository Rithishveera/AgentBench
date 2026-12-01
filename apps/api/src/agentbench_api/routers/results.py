"""Leaderboard and comparison endpoints for scored benchmarks."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from agentbench_api.core.deps import get_session
from agentbench_api.db.models import Benchmark
from agentbench_api.security.auth import require_api_key

router = APIRouter(prefix="/results", tags=["results"])
ApiKey = Annotated[None, Depends(require_api_key)]
Session = Annotated[AsyncSession, Depends(get_session)]


def _etag_response(request: Request, payload: dict[str, object]) -> Response:
    encoded_payload = jsonable_encoder(payload)
    body = json.dumps(
        encoded_payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    etag = f'W/"{hashlib.sha256(body).hexdigest()}"'
    if request.headers.get("If-None-Match") == etag:
        return Response(
            status_code=304,
            headers={"ETag": etag, "Cache-Control": "private, max-age=60"},
        )
    response = JSONResponse(
        content=encoded_payload,
        headers={"ETag": etag, "Cache-Control": "private, max-age=60"},
    )
    return response


def _metric_value(summary: dict[str, Any], key: str) -> float:
    value = summary.get(key)
    return float(value) if isinstance(value, (int, float)) else 0.0


def _selected_agent_summary(
    benchmark: Benchmark,
    agent_id: str | None,
) -> tuple[str, dict[str, Any]]:
    summary = benchmark.summary or {}
    agents = summary.get("agents")
    if not isinstance(agents, dict) or not agents:
        raise HTTPException(
            status_code=409, detail="Benchmark agent summaries are missing"
        )
    selected_id = agent_id or (next(iter(agents)) if len(agents) == 1 else None)
    if selected_id is None or selected_id not in agents:
        raise HTTPException(
            status_code=422,
            detail="Select an agent present in each benchmark",
        )
    agent_summary = agents[selected_id]
    if not isinstance(agent_summary, dict):
        raise HTTPException(
            status_code=409, detail="Benchmark agent summary is invalid"
        )
    return selected_id, agent_summary


@router.get("/leaderboard")
async def leaderboard(
    request: Request,
    session: Session,
    _: ApiKey,
    category: Annotated[str | None, Query()] = None,
    suite: Annotated[str | None, Query()] = None,
) -> Response:
    statement = (
        select(
            Benchmark.id,
            Benchmark.created_at,
            Benchmark.suite_id,
            Benchmark.summary,
            Benchmark.is_demo,
        )
        .where(Benchmark.status == "completed")
        .order_by(Benchmark.created_at.desc())
    )
    benchmarks = (await session.execute(statement)).all()
    latest_by_agent: dict[str, dict[str, object]] = {}
    for benchmark_id, created_at, suite_id, summary, is_demo in benchmarks:
        benchmark_id = cast(UUID, benchmark_id)
        created_at = cast(datetime, created_at)
        suite_id = cast(str, suite_id)
        if suite is not None and suite_id != suite:
            continue
        summary_dict = cast(dict[str, Any] | None, summary) or {}
        if category is not None and summary_dict.get("category") != category:
            continue
        for agent_id, agent_summary in (summary_dict.get("agents") or {}).items():
            current = latest_by_agent.get(agent_id)
            if current is None or created_at > cast(datetime, current["created_at"]):
                latest_by_agent[agent_id] = {
                    "agent_id": agent_id,
                    "benchmark_id": str(benchmark_id),
                    "created_at": created_at,
                    "success_rate": (agent_summary or {}).get("success_rate", 0.0),
                    "ci": (agent_summary or {}).get("ci", [0.0, 0.0]),
                    "n": (agent_summary or {}).get("n", 0),
                    "summary": agent_summary,
                    "is_demo": is_demo,
                }
    items = sorted(
        latest_by_agent.values(),
        key=lambda item: (
            -cast(float, item["success_rate"]),
            str(item["agent_id"]),
        ),
    )
    payload: dict[str, object] = {"items": items}
    return _etag_response(request, payload)


@router.get("/compare")
async def compare_benchmarks(
    request: Request,
    session: Session,
    _: ApiKey,
    a: Annotated[UUID, Query(...)],
    b: Annotated[UUID, Query(...)],
    suite: Annotated[str | None, Query()] = None,
    agent_a: Annotated[str | None, Query()] = None,
    agent_b: Annotated[str | None, Query()] = None,
) -> Response:
    benchmark_a = await session.get(Benchmark, a)
    benchmark_b = await session.get(Benchmark, b)
    if benchmark_a is None or benchmark_b is None:
        raise HTTPException(status_code=404, detail="Benchmark not found")
    if benchmark_a.suite_id != benchmark_b.suite_id or (
        suite is not None
        and (benchmark_a.suite_id != suite or benchmark_b.suite_id != suite)
    ):
        raise HTTPException(status_code=409, detail="Benchmark suite mismatch")
    digest_a = (benchmark_a.summary or {}).get("task_digests")
    digest_b = (benchmark_b.summary or {}).get("task_digests")
    if not isinstance(digest_a, dict) or not isinstance(digest_b, dict) or not digest_a:
        raise HTTPException(
            status_code=409,
            detail="Benchmark task digests are missing",
        )
    if digest_a != digest_b:
        raise HTTPException(status_code=409, detail="Benchmark task digests differ")
    selected_a, summary_a = _selected_agent_summary(benchmark_a, agent_a)
    selected_b, summary_b = _selected_agent_summary(benchmark_b, agent_b)
    task_ids = sorted((digest_a or {}).keys())
    task_rows = []
    for task_id in task_ids:
        a_task = summary_a.get("task_passes", {}).get(task_id, {})
        b_task = summary_b.get("task_passes", {}).get(task_id, {})
        a_attempts = int(a_task.get("attempts", 0))
        b_attempts = int(b_task.get("attempts", 0))
        a_passes = int(a_task.get("passes", 0))
        b_passes = int(b_task.get("passes", 0))
        a_rate = (a_passes / a_attempts) if a_attempts else 0.0
        b_rate = (b_passes / b_attempts) if b_attempts else 0.0
        task_rows.append(
            {
                "task_id": task_id,
                "a_passes": a_passes,
                "a_attempts": a_attempts,
                "b_passes": b_passes,
                "b_attempts": b_attempts,
                "delta": b_passes - a_passes,
                "a_success_rate": a_rate,
                "b_success_rate": b_rate,
                "disagreement": abs(b_rate - a_rate),
            }
        )
    ci_a = summary_a.get("ci", [0.0, 0.0])
    ci_b = summary_b.get("ci", [0.0, 0.0])
    ci_overlap: bool | None = None
    if (
        isinstance(ci_a, list)
        and len(ci_a) == 2
        and all(isinstance(value, (int, float)) for value in ci_a)
        and isinstance(ci_b, list)
        and len(ci_b) == 2
        and all(isinstance(value, (int, float)) for value in ci_b)
    ):
        ci_overlap = float(ci_a[0]) <= float(ci_b[1]) and float(ci_b[0]) <= float(
            ci_a[1]
        )
    duration_a = summary_a.get("duration_ms", {})
    duration_b = summary_b.get("duration_ms", {})
    pass_a = summary_a.get("pass_at_k", {})
    pass_b = summary_b.get("pass_at_k", {})
    payload = {
        "a": {
            "id": str(a),
            "agent_id": selected_a,
            "status": benchmark_a.status,
            "summary": summary_a,
        },
        "b": {
            "id": str(b),
            "agent_id": selected_b,
            "status": benchmark_b.status,
            "summary": summary_b,
        },
        "deltas": {
            "success_rate": _metric_value(summary_b, "success_rate")
            - _metric_value(summary_a, "success_rate"),
            "pass_at_k": _metric_value(pass_b, "value")
            - _metric_value(pass_a, "value"),
            "cost_per_success_usd": _metric_value(summary_b, "cost_per_success_usd")
            - _metric_value(summary_a, "cost_per_success_usd"),
            "mean_cost_per_run_usd": _metric_value(summary_b, "mean_cost_per_run_usd")
            - _metric_value(summary_a, "mean_cost_per_run_usd"),
            "duration_p50_ms": _metric_value(duration_b, "p50")
            - _metric_value(duration_a, "p50"),
            "duration_p95_ms": _metric_value(duration_b, "p95")
            - _metric_value(duration_a, "p95"),
            "duration_mean_ms": _metric_value(duration_b, "mean")
            - _metric_value(duration_a, "mean"),
            "resilience": _metric_value(summary_b, "resilience")
            - _metric_value(summary_a, "resilience"),
            "recovery_rate": _metric_value(summary_b, "recovery_rate")
            - _metric_value(summary_a, "recovery_rate"),
        },
        "success_rate_ci_overlap": ci_overlap,
        "cost_distribution": {
            "a": summary_a.get("cost_distribution_usd", {}),
            "b": summary_b.get("cost_distribution_usd", {}),
        },
        "duration_distribution_ms": {
            "a": summary_a.get("duration_distribution_ms", {}),
            "b": summary_b.get("duration_distribution_ms", {}),
        },
        "task_differences": task_rows,
    }
    return _etag_response(request, payload)
