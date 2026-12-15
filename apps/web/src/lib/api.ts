import type {
  AnalyticsOverview,
  EvaluationRunItem,
  HealthStatus,
  IncidentDetail,
  IncidentSummary,
  KnowledgeDocumentItem,
  KnowledgeSearchResponse,
  ScenarioSpec,
  SettingsStatus,
  TopologyData,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    let message = `API request failed (${res.status})`;
    try {
      const errBody = (await res.json()) as { detail?: string; error?: { message?: string } };
      message = errBody.detail ?? errBody.error?.message ?? message;
    } catch {
      // ignore non-json body
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export const aegisApi = {
  getHealth: () => apiFetch<HealthStatus>("/api/v1/health"),
  getSettingsStatus: () => apiFetch<SettingsStatus>("/api/v1/settings/status"),
  getScenarios: () => apiFetch<ScenarioSpec[]>("/api/v1/demo/scenarios"),
  runScenario: (scenarioId: string) =>
    apiFetch<IncidentSummary>(`/api/v1/demo/scenarios/${scenarioId}/run`, {
      method: "POST",
      body: JSON.stringify({ auto_run_until_interrupt: true, environment: "demo" }),
    }),
  resetDemo: () =>
    apiFetch<{ status: string }>("/api/v1/demo/reset", { method: "POST" }),
  listIncidents: (params?: { status?: string; severity?: string; search?: string }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set("status", params.status);
    if (params?.severity) qs.set("severity", params.severity);
    if (params?.search) qs.set("search", params.search);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return apiFetch<{ items: IncidentSummary[]; total: number }>(`/api/v1/incidents${suffix}`);
  },
  ingestIncident: (payload: {
    title: string;
    description: string;
    severity: string;
    service_name: string;
  }) =>
    apiFetch<IncidentSummary>("/api/v1/incidents", {
      method: "POST",
      body: JSON.stringify({ ...payload, environment: "demo", auto_investigate: true }),
    }),
  getIncident: (id: string) => apiFetch<IncidentDetail>(`/api/v1/incidents/${id}`),
  decideDiagnosis: (
    id: string,
    body: { decision: "approved" | "rejected"; actor_id: string; reason: string; expected_action_hash?: string },
  ) =>
    apiFetch<{ incident_status: string }>(`/api/v1/incidents/${id}/approvals/diagnosis`, {
      method: "POST",
      body: JSON.stringify(body),
    }),
  decideRemediation: (
    id: string,
    body: {
      decision: "approved" | "rejected" | "modified";
      actor_id: string;
      reason: string;
      expected_action_hash?: string;
      modified_actions?: Array<Record<string, unknown>>;
    },
  ) =>
    apiFetch<{ incident_status: string; new_plan_version?: number }>(
      `/api/v1/incidents/${id}/approvals/remediation`,
      {
        method: "POST",
        body: JSON.stringify(body),
      },
    ),
  reviewPostmortem: (id: string, body: { approved: boolean; reviewer_id: string }) =>
    apiFetch<{ review_status: string; knowledge_document_id: string | null }>(
      `/api/v1/incidents/${id}/postmortem/review`,
      {
        method: "POST",
        body: JSON.stringify(body),
      },
    ),
  getTopology: () => apiFetch<TopologyData>("/api/v1/services/topology"),
  listKnowledge: () => apiFetch<KnowledgeDocumentItem[]>("/api/v1/knowledge/documents"),
  createKnowledge: (body: {
    title: string;
    source_type: "runbook" | "verified_postmortem" | "unverified_note";
    source_ref: string;
    content: string;
    approved_by?: string;
  }) =>
    apiFetch<{ id: string; trust_status: string }>("/api/v1/knowledge/documents", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  searchKnowledge: (body: { query: string; top_k?: number; include_untrusted?: boolean }) =>
    apiFetch<KnowledgeSearchResponse>("/api/v1/knowledge/search", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  listEvaluations: () => apiFetch<EvaluationRunItem[]>("/api/v1/evaluations"),
  runEvaluation: (scenarioIds?: string[]) =>
    apiFetch<EvaluationRunItem>("/api/v1/evaluations/run", {
      method: "POST",
      body: JSON.stringify({ scenario_ids: scenarioIds ?? null }),
    }),
  getAnalyticsOverview: () => apiFetch<AnalyticsOverview>("/api/v1/analytics/overview"),
};
