"use client";

import dynamic from "next/dynamic";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { Badge } from "@/components/ui/badge";
import type { Agent, LeaderboardItem, Suite } from "@/lib/api-server";
import type { CompareChartData } from "@/components/compare/compare-charts";

const CompareCharts = dynamic(
  () =>
    import("@/components/compare/compare-charts").then(
      (module) => module.CompareCharts,
    ),
  { ssr: false, loading: () => <div className="empty-state">Loading charts…</div> },
);

type Summary = {
  success_rate?: number;
  ci?: [number, number];
  n?: number;
  passed?: number;
  pass_at_k?: { k?: number; value?: number };
  cost_per_success_usd?: number;
  mean_cost_per_run_usd?: number;
  cost_distribution_usd?: Record<string, number>;
  duration_ms?: { p50?: number; p95?: number };
  duration_distribution_ms?: Record<string, number>;
  resilience?: number;
};
type CompareAgent = { id: string; agent_id: string; summary: Summary };
type TaskDifference = {
  task_id: string;
  a_passes: number;
  a_attempts: number;
  b_passes: number;
  b_attempts: number;
  delta: number;
  a_success_rate: number;
  b_success_rate: number;
  disagreement: number;
};
type Comparison = {
  a: CompareAgent;
  b: CompareAgent;
  deltas: Record<string, number>;
  success_rate_ci_overlap: boolean;
  cost_distribution: { a: Record<string, number>; b: Record<string, number> };
  duration_distribution_ms: { a: Record<string, number>; b: Record<string, number> };
  task_differences: TaskDifference[];
};
type LeaderboardPayload = { items: LeaderboardItem[] };
type ApiFailure = Error & { status: number; detail: string };

const metricCards = [
  { key: "success_rate", label: "Success rate", kind: "percent" },
  { key: "pass_at_k", label: "Pass^k", kind: "percent" },
  { key: "cost_per_success_usd", label: "Cost / success", kind: "money" },
  { key: "mean_cost_per_run_usd", label: "Mean cost / run", kind: "money" },
  { key: "duration_p95_ms", label: "P95 duration", kind: "duration" },
  { key: "resilience", label: "Resilience", kind: "percent" },
] as const;

const costLabels: Record<string, string> = {
  zero: "$0",
  under_0_01: "<$0.01",
  "0_01_to_0_10": "$0.01–$0.10",
  "0_10_to_1": "$0.10–$1",
  "1_or_more": "$1+",
};

function formatValue(value: number, kind: (typeof metricCards)[number]["kind"]) {
  if (kind === "percent") return `${(value * 100).toFixed(1)}%`;
  if (kind === "money") return `$${value.toFixed(4)}`;
  if (kind === "duration") return `${(value / 1000).toFixed(2)}s`;
  return String(value);
}

function getErrorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Comparison could not be loaded.";
}

export function ComparePanel({
  agents,
  suites,
  loadError,
}: Readonly<{ agents: Agent[]; suites: Suite[]; loadError: boolean }>) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const suiteId = searchParams.get("suite") ?? suites[0]?.id ?? "";
  const agentAId = searchParams.get("agent_a") ?? "";
  const agentBId = searchParams.get("agent_b") ?? "";

  const leaderboard = useQuery({
    queryKey: ["compare-leaderboard", suiteId],
    enabled: Boolean(suiteId),
    queryFn: async () => {
      const response = await fetch(`/api/results/leaderboard?suite=${encodeURIComponent(suiteId)}`);
      if (!response.ok) throw new Error("Could not load benchmarked agents for this suite.");
      return (await response.json()) as LeaderboardPayload;
    },
  });
  const entries = leaderboard.data?.items ?? [];
  const entryA = entries.find((item) => item.agent_id === agentAId);
  const entryB = entries.find((item) => item.agent_id === agentBId);
  const nameById = useMemo(() => new Map(agents.map((agent) => [agent.id, agent.name])), [agents]);

  useEffect(() => {
    if (!suiteId || !entries.length) return;
    const first = entries[0];
    const second = entries.find((entry) => entry.agent_id !== first.agent_id);
    if ((!agentAId || !entries.some((entry) => entry.agent_id === agentAId)) && first) {
      setParams({ suite: suiteId, agent_a: first.agent_id, agent_b: second?.agent_id ?? "" });
    } else if ((!agentBId || !entries.some((entry) => entry.agent_id === agentBId)) && second) {
      setParams({ suite: suiteId, agent_a: agentAId, agent_b: second.agent_id });
    }
    // URL values are intentionally reconciled only when the suite's available results change.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [suiteId, entries]);

  function setParams(values: { suite?: string; agent_a?: string; agent_b?: string }) {
    const params = new URLSearchParams(searchParams.toString());
    for (const [key, value] of Object.entries(values)) {
      if (value) params.set(key, value);
      else params.delete(key);
    }
    router.replace(`${pathname}?${params.toString()}`, { scroll: false });
  }

  const comparison = useQuery({
    queryKey: ["comparison", suiteId, entryA?.benchmark_id, entryB?.benchmark_id, agentAId, agentBId],
    enabled: Boolean(entryA && entryB && agentAId !== agentBId),
    queryFn: async () => {
      const params = new URLSearchParams({
        a: entryA!.benchmark_id,
        b: entryB!.benchmark_id,
        suite: suiteId,
        agent_a: agentAId,
        agent_b: agentBId,
      });
      const response = await fetch(`/api/results/compare?${params}`);
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as { detail?: string };
        const error = new Error(body.detail ?? "Comparison could not be loaded.") as ApiFailure;
        error.status = response.status;
        error.detail = body.detail ?? error.message;
        throw error;
      }
      return (await response.json()) as Comparison;
    },
  });

  const comparisonData = comparison.data;
  const sortedTasks = useMemo(
    () => [...(comparisonData?.task_differences ?? [])].sort((a, b) => b.disagreement - a.disagreement || a.task_id.localeCompare(b.task_id)),
    [comparisonData?.task_differences],
  );
  const chartData: CompareChartData | undefined = comparisonData
    ? {
        aName: nameById.get(agentAId) ?? "Agent A",
        bName: nameById.get(agentBId) ?? "Agent B",
        aCost: comparisonData.a.summary.mean_cost_per_run_usd ?? 0,
        bCost: comparisonData.b.summary.mean_cost_per_run_usd ?? 0,
        aSuccess: comparisonData.a.summary.success_rate ?? 0,
        bSuccess: comparisonData.b.summary.success_rate ?? 0,
        costBuckets: Object.keys(costLabels).map((key) => ({
          label: costLabels[key],
          a: comparisonData.cost_distribution.a[key] ?? 0,
          b: comparisonData.cost_distribution.b[key] ?? 0,
        })),
        taskRows: sortedTasks,
      }
    : undefined;
  const apiError = comparison.error as ApiFailure | null;
  const mismatch = apiError?.status === 409 && /task digest/i.test(apiError.detail);

  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">Paired analysis</p>
          <h1>Compare agents</h1>
          <p className="page-subtitle">Compare latest suite results with uncertainty and task-level disagreement in view.</p>
        </div>
      </div>
      {loadError ? <div className="empty-state" role="alert">Agent and suite choices are unavailable. Check the API connection.</div> : null}
      <section className="surface mb-6" aria-label="Comparison selection">
        <div className="surface-body grid gap-4 md:grid-cols-3">
          <label className="control-label">Suite
            <select className="control h-10" value={suiteId} onChange={(event) => setParams({ suite: event.target.value, agent_a: "", agent_b: "" })}>
              {suites.map((suite) => <option key={suite.id} value={suite.id}>{suite.title}</option>)}
            </select>
          </label>
          <label className="control-label">Agent A
            <select className="control h-10" value={agentAId} onChange={(event) => setParams({ suite: suiteId, agent_a: event.target.value, agent_b: agentBId === event.target.value ? "" : agentBId })}>
              <option value="">Select an agent</option>
              {entries.map((entry) => <option key={entry.agent_id} value={entry.agent_id}>{nameById.get(entry.agent_id) ?? entry.agent_id}</option>)}
            </select>
          </label>
          <label className="control-label">Agent B
            <select className="control h-10" value={agentBId} onChange={(event) => setParams({ suite: suiteId, agent_a: agentAId, agent_b: event.target.value })}>
              <option value="">Select an agent</option>
              {entries.filter((entry) => entry.agent_id !== agentAId).map((entry) => <option key={entry.agent_id} value={entry.agent_id}>{nameById.get(entry.agent_id) ?? entry.agent_id}</option>)}
            </select>
          </label>
        </div>
      </section>

      {leaderboard.isLoading ? <div className="empty-state">Loading completed suite benchmarks…</div> : null}
      {leaderboard.isError ? <div className="empty-state" role="alert">{getErrorMessage(leaderboard.error)}</div> : null}
      {!leaderboard.isLoading && !leaderboard.isError && entries.length < 2 ? <div className="empty-state">At least two agents need completed benchmarks in this suite.</div> : null}
      {comparison.isFetching ? <div className="empty-state">Comparing saved benchmark summaries…</div> : null}
      {mismatch ? (
        <section className="surface" role="alert" aria-labelledby="digest-mismatch-title">
          <div className="surface-body">
            <h2 className="section-title" id="digest-mismatch-title">These results use different task versions</h2>
            <p className="page-subtitle">A fair comparison requires identical task digests for every task in the selected suite. Run both agents against the same suite version, then compare again.</p>
            <p className="section-note">{apiError.detail}</p>
          </div>
        </section>
      ) : comparison.error ? (
        <div className="empty-state" role="alert">{getErrorMessage(comparison.error)}</div>
      ) : null}
      {comparisonData && chartData ? (
        <div className="grid gap-6">
          <section aria-label="Metric comparison" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {metricCards.map(({ key, label, kind }) => {
              const aValue = key === "pass_at_k"
                ? comparisonData.a.summary.pass_at_k?.value ?? 0
                : key === "duration_p95_ms"
                  ? comparisonData.a.summary.duration_ms?.p95 ?? 0
                  : comparisonData.a.summary[key as keyof Summary] as number ?? 0;
              const bValue = key === "pass_at_k"
                ? comparisonData.b.summary.pass_at_k?.value ?? 0
                : key === "duration_p95_ms"
                  ? comparisonData.b.summary.duration_ms?.p95 ?? 0
                  : comparisonData.b.summary[key as keyof Summary] as number ?? 0;
              const deltaKey = key === "pass_at_k" ? "pass_at_k" : key;
              const delta = comparisonData.deltas[deltaKey] ?? (bValue - aValue);
              return (
                <article className="surface p-5" key={key}>
                  <p className="eyebrow">{label}</p>
                  {key === "success_rate" && comparisonData.success_rate_ci_overlap ? (
                    <Badge tone="warning">Not statistically distinguishable</Badge>
                  ) : null}
                  <div className="mt-3 grid grid-cols-2 gap-3">
                    <p className="metric-main">{formatValue(aValue, kind)}<span className="metric-sub">{nameById.get(agentAId) ?? "Agent A"}</span></p>
                    <p className="metric-main">{formatValue(bValue, kind)}<span className="metric-sub">{nameById.get(agentBId) ?? "Agent B"}</span></p>
                  </div>
                  <p className="metric-sub mt-3">B − A: {delta >= 0 ? "+" : ""}{formatValue(delta, kind)}</p>
                  {key === "success_rate" ? <p className="metric-sub">95% Wilson CI: {formatValue(comparisonData.a.summary.ci?.[0] ?? 0, "percent")}–{formatValue(comparisonData.a.summary.ci?.[1] ?? 0, "percent")} / {formatValue(comparisonData.b.summary.ci?.[0] ?? 0, "percent")}–{formatValue(comparisonData.b.summary.ci?.[1] ?? 0, "percent")}</p> : null}
                </article>
              );
            })}
          </section>

          <CompareCharts data={chartData} />

          <section className="surface" aria-labelledby="task-diff-title">
            <div className="surface-header">
              <div><h2 className="section-title" id="task-diff-title">Task disagreement</h2><p className="section-note">Sorted by absolute success-rate gap.</p></div>
            </div>
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Task</th><th>{nameById.get(agentAId) ?? "Agent A"}</th><th>{nameById.get(agentBId) ?? "Agent B"}</th><th>Pass delta</th><th>Disagreement</th></tr></thead>
                <tbody>{sortedTasks.map((task) => (
                  <tr key={task.task_id}>
                    <td>{task.task_id}</td>
                    <td>{task.a_passes}/{task.a_attempts} · {formatValue(task.a_success_rate, "percent")}</td>
                    <td>{task.b_passes}/{task.b_attempts} · {formatValue(task.b_success_rate, "percent")}</td>
                    <td>{task.delta > 0 ? "+" : ""}{task.delta}</td>
                    <td>{formatValue(task.disagreement, "percent")}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </section>
        </div>
      ) : null}
    </>
  );
}
