"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export type CompareChartData = {
  aName: string;
  bName: string;
  aCost: number;
  bCost: number;
  aSuccess: number;
  bSuccess: number;
  costBuckets: { label: string; a: number; b: number }[];
  taskRows: { task_id: string; a_success_rate: number; b_success_rate: number }[];
};

export function CompareCharts({ data }: Readonly<{ data: CompareChartData }>) {
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <section className="surface" aria-labelledby="scatter-title">
        <div className="surface-header"><h2 className="section-title" id="scatter-title">Cost vs success</h2></div>
        <div className="surface-body h-72">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 12, right: 20, bottom: 12, left: 8 }}>
              <CartesianGrid stroke="var(--color-tan-subtle)" />
              <XAxis type="number" dataKey="cost" name="Mean cost / run" tickFormatter={(value: number) => `$${value.toFixed(3)}`} stroke="var(--color-tan)" />
              <YAxis type="number" dataKey="success" name="Success rate" domain={[0, 1]} tickFormatter={(value: number) => `${Math.round(value * 100)}%`} stroke="var(--color-tan)" />
              <Tooltip formatter={(value, name) => {
                const numeric = Number(value);
                return [name === "success" ? `${(numeric * 100).toFixed(1)}%` : `$${numeric.toFixed(4)}`, name];
              }} />
              <Legend />
              <Scatter name={data.aName} data={[{ cost: data.aCost, success: data.aSuccess }]} fill="var(--color-teal-glow)" />
              <Scatter name={data.bName} data={[{ cost: data.bCost, success: data.bSuccess }]} fill="var(--color-red-glow)" />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
      </section>
      <section className="surface" aria-labelledby="cost-histogram-title">
        <div className="surface-header"><h2 className="section-title" id="cost-histogram-title">Cost distribution</h2></div>
        <div className="surface-body h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.costBuckets} margin={{ top: 12, right: 12, bottom: 18, left: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--color-tan-subtle)" />
              <XAxis dataKey="label" angle={-15} textAnchor="end" interval={0} height={52} stroke="var(--color-tan)" />
              <YAxis allowDecimals={false} stroke="var(--color-tan)" />
              <Tooltip />
              <Legend />
              <Bar dataKey="a" name={data.aName} fill="var(--color-teal-glow)" />
              <Bar dataKey="b" name={data.bName} fill="var(--color-red-glow)" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>
      <section className="surface lg:col-span-2" aria-labelledby="task-chart-title">
        <div className="surface-header"><h2 className="section-title" id="task-chart-title">Success by task</h2></div>
        <div className="surface-body h-80">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.taskRows} margin={{ top: 12, right: 12, bottom: 48, left: 0 }}>
              <CartesianGrid vertical={false} stroke="var(--color-tan-subtle)" />
              <XAxis dataKey="task_id" angle={-25} textAnchor="end" interval={0} height={70} stroke="var(--color-tan)" />
              <YAxis domain={[0, 1]} tickFormatter={(value: number) => `${Math.round(value * 100)}%`} stroke="var(--color-tan)" />
              <Tooltip formatter={(value) => `${(Number(value) * 100).toFixed(1)}%`} />
              <Legend />
              <Bar dataKey="a_success_rate" name={data.aName} fill="var(--color-teal-glow)" />
              <Bar dataKey="b_success_rate" name={data.bName} fill="var(--color-red-glow)" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>
    </div>
  );
}
