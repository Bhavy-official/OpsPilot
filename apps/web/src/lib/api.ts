import { resilientStore } from "./resilientStore.ts";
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

class HttpResponseError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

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
    throw new HttpResponseError(message, res.status);
  }
  return (await res.json()) as T;
}

async function withResilience<T>(remoteCall: () => Promise<T>, fallbackCall: () => T): Promise<T> {
  try {
    return await remoteCall();
  } catch (err) {
    // Preserve explicit HTTP policy/validation responses from a live backend
    if (err instanceof HttpResponseError) {
      throw err;
    }
    return fallbackCall();
  }
}

export const aegisApi = {
  getHealth: () =>
    withResilience(
      () => apiFetch<HealthStatus>("/api/v1/health"),
      () => resilientStore.getHealth(),
    ),
  getSettingsStatus: () =>
    withResilience(
      () => apiFetch<SettingsStatus>("/api/v1/settings/status"),
      () => resilientStore.getSettingsStatus(),
    ),
  getScenarios: () =>
    withResilience(
      () => apiFetch<ScenarioSpec[]>("/api/v1/demo/scenarios"),
      () => resilientStore.getScenarios(),
    ),
  runScenario: (scenarioId: string) =>
    withResilience(
      () =>
        apiFetch<IncidentSummary>(`/api/v1/demo/scenarios/${scenarioId}/run`, {
          method: "POST",
          body: JSON.stringify({ auto_run_until_interrupt: true, environment: "demo" }),
        }),
      () => resilientStore.runScenario(scenarioId),
    ),
  resetDemo: () =>
    withResilience(
      () => apiFetch<{ status: string }>("/api/v1/demo/reset", { method: "POST" }),
      () => resilientStore.resetWorkspace(),
    ),
  listIncidents: (params?: { status?: string; severity?: string; search?: string }) => {
    const qs = new URLSearchParams();
    if (params?.status) qs.set("status", params.status);
    if (params?.severity) qs.set("severity", params.severity);
    if (params?.search) qs.set("search", params.search);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return withResilience(
      () => apiFetch<{ items: IncidentSummary[]; total: number }>(`/api/v1/incidents${suffix}`),
      () => resilientStore.listIncidents(params),
    );
  },
  ingestIncident: (payload: {
    title: string;
    description: string;
    severity: string;
    service_name: string;
  }) =>
    withResilience(
      () =>
        apiFetch<IncidentSummary>("/api/v1/incidents", {
          method: "POST",
          body: JSON.stringify({ ...payload, environment: "demo", auto_investigate: true }),
        }),
      () => resilientStore.ingestIncident(payload),
    ),
  getIncident: (id: string) =>
    withResilience(
      () => apiFetch<IncidentDetail>(`/api/v1/incidents/${id}`),
      () => resilientStore.getIncident(id),
    ),
  decideDiagnosis: (
    id: string,
    body: {
      decision: "approved" | "rejected";
      actor_id: string;
      reason: string;
      expected_action_hash?: string;
    },
  ) =>
    withResilience(
      () =>
        apiFetch<{ incident_status: string }>(`/api/v1/incidents/${id}/approvals/diagnosis`, {
          method: "POST",
          body: JSON.stringify(body),
        }),
      () => resilientStore.decideDiagnosis(id, body),
    ),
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
    withResilience(
      () =>
        apiFetch<{ incident_status: string; new_plan_version?: number }>(
          `/api/v1/incidents/${id}/approvals/remediation`,
          {
            method: "POST",
            body: JSON.stringify(body),
          },
        ),
      () => resilientStore.decideRemediation(id, body),
    ),
  reviewPostmortem: (id: string, body: { approved: boolean; reviewer_id: string }) =>
    withResilience(
      () =>
        apiFetch<{ review_status: string; knowledge_document_id: string | null }>(
          `/api/v1/incidents/${id}/postmortem/review`,
          {
            method: "POST",
            body: JSON.stringify(body),
          },
        ),
      () => resilientStore.reviewPostmortem(id, body),
    ),
  getTopology: () =>
    withResilience(
      () => apiFetch<TopologyData>("/api/v1/services/topology"),
      () => resilientStore.getTopology(),
    ),
  listKnowledge: () =>
    withResilience(
      () => apiFetch<KnowledgeDocumentItem[]>("/api/v1/knowledge/documents"),
      () => resilientStore.listKnowledge(),
    ),
  createKnowledge: (body: {
    title: string;
    source_type: "runbook" | "verified_postmortem" | "unverified_note";
    source_ref: string;
    content: string;
    approved_by?: string;
  }) =>
    withResilience(
      () =>
        apiFetch<{ id: string; trust_status: string }>("/api/v1/knowledge/documents", {
          method: "POST",
          body: JSON.stringify(body),
        }),
      () => resilientStore.createKnowledge(body),
    ),
  searchKnowledge: (body: { query: string; top_k?: number; include_untrusted?: boolean }) =>
    withResilience(
      () =>
        apiFetch<KnowledgeSearchResponse>("/api/v1/knowledge/search", {
          method: "POST",
          body: JSON.stringify(body),
        }),
      () => resilientStore.searchKnowledge(body),
    ),
  listEvaluations: () =>
    withResilience(
      () => apiFetch<EvaluationRunItem[]>("/api/v1/evaluations"),
      () => resilientStore.listEvaluations(),
    ),
  runEvaluation: (scenarioIds?: string[]) =>
    withResilience(
      () =>
        apiFetch<EvaluationRunItem>("/api/v1/evaluations/run", {
          method: "POST",
          body: JSON.stringify({ scenario_ids: scenarioIds ?? null }),
        }),
      () => resilientStore.runEvaluation(scenarioIds),
    ),
  getAnalyticsOverview: () =>
    withResilience(
      () => apiFetch<AnalyticsOverview>("/api/v1/analytics/overview"),
      () => resilientStore.getAnalyticsOverview(),
    ),
};
