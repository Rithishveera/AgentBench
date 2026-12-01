import { NextRequest, NextResponse } from "next/server";
import { apiClient } from "@/lib/api-server";
import { unavailable } from "@/lib/bff-response";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  try {
    const search = request.nextUrl.searchParams;
    const a = search.get("a");
    const b = search.get("b");
    const suite = search.get("suite");
    const agent_a = search.get("agent_a");
    const agent_b = search.get("agent_b");
    if (!a || !b || !suite || !agent_a || !agent_b) {
      return NextResponse.json({ detail: "Select a suite and two agents." }, { status: 400 });
    }
    const result = await apiClient().GET("/results/compare", {
      params: { query: { a, b, suite, agent_a, agent_b } },
    });
    if (!result.response.ok) {
      const problem = result.error;
      return NextResponse.json(
        problem ?? { detail: "The comparison request was rejected." },
        { status: result.response.status },
      );
    }
    return NextResponse.json(result.data ?? null, { status: result.response.status });
  } catch {
    return unavailable();
  }
}
