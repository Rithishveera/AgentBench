import { ComparePanel } from "@/components/compare/compare-panel";
import { AppShell } from "@/components/layout/app-shell";
import { allAgents, apiClient, type Agent, type Suite } from "@/lib/api-server";

export const dynamic = "force-dynamic";

export default async function ComparePage() {
  let agents: Agent[] = [];
  let suites: Suite[] = [];
  let loadError = false;
  try {
    const [agentRows, suiteResult] = await Promise.all([
      allAgents(),
      apiClient().GET("/suites"),
    ]);
    agents = agentRows;
    if (suiteResult.data) suites = suiteResult.data as Suite[];
    else loadError = true;
  } catch {
    loadError = true;
  }
  return (
    <AppShell active="/compare">
      <ComparePanel agents={agents} suites={suites} loadError={loadError} />
    </AppShell>
  );
}
