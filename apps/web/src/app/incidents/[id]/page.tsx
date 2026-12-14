"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  FileCode2,
  Lock,
  Radio,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { WorkflowGraph } from "@/components/WorkflowGraph";
import { API_BASE_URL, aegisApi } from "@/lib/api";

export default function IncidentWorkspacePage() {
  const params = useParams<{ id: string }>();
  const incidentId = params.id;
  const qc = useQueryClient();

  const [sseState, setSseState] = useState<"connecting" | "connected" | "reconnecting">("connecting");
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);
  const [approvalReason, setApprovalReason] = useState("");
  const [actorId, setActorId] = useState("sre-operator-demo");
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const detailQuery = useQuery({
    queryKey: ["incident", incidentId],
    queryFn: () => aegisApi.getIncident(incidentId),
  });

  useEffect(() => {
    const es = new EventSource(`${API_BASE_URL}/api/v1/incidents/${incidentId}/stream`);
    es.onopen = () => setSseState("connected");
    es.onerror = () => setSseState("reconnecting");
    const onGraphEvent = () => {
      void qc.invalidateQueries({ queryKey: ["incident", incidentId] });
    };
    es.addEventListener("node_completed", onGraphEvent);
    es.addEventListener("interrupt_awaiting_approval", onGraphEvent);
    es.addEventListener("approval_resumed", onGraphEvent);
    es.addEventListener("execution_blocked", onGraphEvent);
    return () => {
      es.close();
    };
  }, [incidentId, qc]);

  const diagMutation = useMutation({
    mutationFn: (decision: "approved" | "rejected") =>
      aegisApi.decideDiagnosis(incidentId, {
        decision,
        actor_id: actorId,
        reason: approvalReason || (decision === "approved" ? "Diagnosis verified" : "Rejected"),
        expected_action_hash: pendingDiagnosis?.action_hash,
      }),
    onSuccess: (res) => {
      setApprovalReason("");
      setActionMsg(`Diagnosis checkpoint updated -> incident status: ${res.incident_status}`);
      void qc.invalidateQueries({ queryKey: ["incident", incidentId] });
    },
    onError: (err) => setActionMsg((err as Error).message),
  });

  const remMutation = useMutation({
    mutationFn: (decision: "approved" | "rejected") =>
      aegisApi.decideRemediation(incidentId, {
        decision,
        actor_id: actorId,
        reason: approvalReason || (decision === "approved" ? "Plan & risk verified" : "Rejected"),
        expected_action_hash: pendingRemediation?.action_hash,
      }),
    onSuccess: (res) => {
      setApprovalReason("");
      setActionMsg(`Remediation checkpoint updated -> incident status: ${res.incident_status}`);
      void qc.invalidateQueries({ queryKey: ["incident", incidentId] });
    },
    onError: (err) => setActionMsg((err as Error).message),
  });

  const modifyToRestartMutation = useMutation({
    mutationFn: () =>
      aegisApi.decideRemediation(incidentId, {
        decision: "modified",
        actor_id: actorId,
        reason: approvalReason || "Operator switched plan to simulated restart",
        expected_action_hash: pendingRemediation?.action_hash,
        modified_actions: [
          {
            action_type: "restart_simulated",
            target_service: detail?.incident.service_name ?? "checkout-service",
            description: "Operator-modified simulated service restart",
            parameters: {},
          },
        ],
      }),
    onSuccess: (res) => {
      setApprovalReason("");
      setActionMsg(
        `Plan modified to v${res.new_plan_version ?? "?"}; prior approval invalidated and fresh approval required.`,
      );
      void qc.invalidateQueries({ queryKey: ["incident", incidentId] });
    },
    onError: (err) => setActionMsg((err as Error).message),
  });

  const pmReviewMutation = useMutation({
    mutationFn: (approved: boolean) =>
      aegisApi.reviewPostmortem(incidentId, { approved, reviewer_id: actorId }),
    onSuccess: (res) => {
      setActionMsg(
        `Postmortem review saved (${res.review_status})${res.knowledge_document_id ? ` -> indexed as ${res.knowledge_document_id}` : ""}.`,
      );
      void qc.invalidateQueries({ queryKey: ["incident", incidentId] });
    },
    onError: (err) => setActionMsg((err as Error).message),
  });

  const detail = detailQuery.data;
  const pendingDiagnosis = detail?.approvals.find(
    (a) => a.checkpoint_type === "diagnosis" && a.decision === "pending",
  );
  const pendingRemediation = detail?.approvals.find(
    (a) => a.checkpoint_type === "remediation" && a.decision === "pending",
  );
  const latestPlan = detail?.remediation_plans[0];

  const evidenceMap = useMemo(() => {
    const map = new Map(detail?.evidence.map((e) => [e.id, e]) ?? []);
    return map;
  }, [detail]);

  const selectedEvidence = selectedEvidenceId ? evidenceMap.get(selectedEvidenceId) : undefined;

  if (detailQuery.isLoading) {
    return (
      <AppShell>
        <div className="p-8 text-xs text-slate-400">Loading persisted incident workspace...</div>
      </AppShell>
    );
  }

  if (detailQuery.isError || !detail) {
    return (
      <AppShell>
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-6 text-xs text-rose-200">
          Could not load incident {incidentId}: {(detailQuery.error as Error)?.message}
        </div>
      </AppShell>
    );
  }

  return (
    <AppShell>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded bg-rose-500/15 px-2 py-0.5 text-[11px] font-semibold uppercase text-rose-300">
              {detail.incident.severity}
            </span>
            <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-sky-300">
              {detail.incident.service_name}
            </span>
            <span className="rounded-full bg-amber-500/15 px-2.5 py-0.5 text-[11px] font-medium text-amber-200">
              {detail.incident.status}
            </span>
          </div>
          <h1 className="mt-2 text-2xl font-bold text-white">{detail.incident.title}</h1>
          <p className="mt-1 text-xs text-slate-400">{detail.incident.description}</p>
        </div>

        <div className="flex items-center gap-2 rounded-lg border border-slate-800 bg-[#0d1526] px-3 py-2 text-xs">
          <Radio
            className={`h-3.5 w-3.5 ${
              sseState === "connected" ? "text-emerald-400" : "text-amber-400"
            }`}
          />
          <span className="text-slate-300">SSE Stream: {sseState}</span>
        </div>
      </div>

      {actionMsg && (
        <div className="mt-4 rounded-xl border border-sky-500/30 bg-sky-500/10 px-4 py-2.5 text-xs text-sky-200">
          {actionMsg}
        </div>
      )}

      {/* Pending Human Approval Interrupt Panel */}
      {(pendingDiagnosis || pendingRemediation) && (
        <section className="mt-5 rounded-xl border border-amber-500/40 bg-amber-500/10 p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-amber-200">
            <Lock className="h-4 w-4" />
            {pendingDiagnosis
              ? "Human Checkpoint 1: Diagnosis Approval Required"
              : "Human Checkpoint 2: Hash-Bound Remediation Plan Approval Required"}
          </div>
          <p className="mt-1 text-xs text-amber-100/80">
            Target: <strong>{(pendingDiagnosis ?? pendingRemediation)?.target_service}</strong> |
            Environment: <strong>{(pendingDiagnosis ?? pendingRemediation)?.environment}</strong> |
            Canonical Hash:{" "}
            <code className="rounded bg-black/40 px-1.5 py-0.5 text-[11px]">
              {(pendingDiagnosis ?? pendingRemediation)?.action_hash.slice(0, 20)}...
            </code>
          </p>

          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <input
              value={actorId}
              onChange={(e) => setActorId(e.target.value)}
              placeholder="Operator ID"
              className="rounded-lg border border-amber-500/30 bg-slate-950/90 px-3 py-2 text-xs text-white"
            />
            <input
              value={approvalReason}
              onChange={(e) => setApprovalReason(e.target.value)}
              placeholder="Decision rationale (recorded in audit log)"
              className="rounded-lg border border-amber-500/30 bg-slate-950/90 px-3 py-2 text-xs text-white"
            />
          </div>

          <div className="mt-3 flex flex-wrap gap-2">
            {pendingDiagnosis ? (
              <>
                <button
                  onClick={() => diagMutation.mutate("approved")}
                  disabled={diagMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Approve Diagnosis & Plan Remediation
                </button>
                <button
                  onClick={() => diagMutation.mutate("rejected")}
                  disabled={diagMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-rose-500/20 px-4 py-2 text-xs font-semibold text-rose-200 ring-1 ring-rose-500/40 hover:bg-rose-500/30"
                >
                  <XCircle className="h-3.5 w-3.5" />
                  Reject & Stop
                </button>
              </>
            ) : (
              <>
                <button
                  onClick={() => remMutation.mutate("approved")}
                  disabled={remMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Approve Exact Plan & Execute Simulated
                </button>
                <button
                  onClick={() => modifyToRestartMutation.mutate()}
                  disabled={modifyToRestartMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500/20 px-4 py-2 text-xs font-semibold text-sky-200 ring-1 ring-sky-500/40 hover:bg-sky-500/30"
                >
                  Modify to Simulated Restart (New Version)
                </button>
                <button
                  onClick={() => remMutation.mutate("rejected")}
                  disabled={remMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-rose-500/20 px-4 py-2 text-xs font-semibold text-rose-200 ring-1 ring-rose-500/40 hover:bg-rose-500/30"
                >
                  <XCircle className="h-3.5 w-3.5" />
                  Reject Plan
                </button>
              </>
            )}
          </div>
        </section>
      )}

      {/* LangGraph State Flow */}
      <section className="mt-6">
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
          Live LangGraph Workflow Trace
        </h2>
        <WorkflowGraph events={detail.events} />
      </section>

      {/* Evidence Ledger & RCA */}
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-800 bg-[#0d1526] p-5">
          <h2 className="text-sm font-semibold text-white">Evidence Ledger & Claims Traceability</h2>
          <p className="mt-1 text-[11px] text-slate-400">
            Click any evidence chip to inspect source provenance, SHA-256 digest, and injection flags.
          </p>
          <div className="mt-4 space-y-3">
            {detail.claims.map((claim) => (
              <div key={claim.id} className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                <div className="flex items-center justify-between gap-2 text-[11px]">
                  <span className="rounded bg-sky-500/15 px-2 py-0.5 font-medium text-sky-300">
                    {claim.claim_type} · {claim.verification_status}
                  </span>
                  <span className="text-slate-400">
                    confidence {Math.round(claim.confidence * 100)}%
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-slate-200">{claim.claim_text}</p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {claim.evidence_ids.map((eid) => (
                    <button
                      key={eid}
                      onClick={() => setSelectedEvidenceId(eid)}
                      className={`rounded px-2 py-0.5 text-[10px] font-mono transition ${
                        selectedEvidenceId === eid
                          ? "bg-sky-500 text-slate-950 font-semibold"
                          : "bg-slate-800 text-sky-300 hover:bg-slate-700"
                      }`}
                    >
                      {eid}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>

          {selectedEvidence && (
            <div className="mt-4 rounded-lg border border-sky-500/30 bg-sky-950/20 p-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono font-semibold text-sky-300">{selectedEvidence.id}</span>
                <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-amber-200">
                  {selectedEvidence.trust_classification}
                </span>
              </div>
              <div className="mt-1 text-[11px] text-slate-400">
                Source: {selectedEvidence.source_ref} | Digest: {selectedEvidence.content_digest.slice(0, 16)}...
              </div>
              {Boolean(selectedEvidence.metadata.injection_detected) && (
                <div className="mt-2 flex items-center gap-1.5 rounded bg-rose-500/20 px-2 py-1 text-[11px] text-rose-200">
                  <AlertTriangle className="h-3.5 w-3.5" />
                  Prompt-injection pattern detected & quarantined as untrusted quoted data.
                </div>
              )}
              <pre className="mt-2 overflow-x-auto whitespace-pre-wrap rounded bg-black/50 p-2 font-mono text-[11px] text-slate-200">
                {selectedEvidence.excerpt}
              </pre>
            </div>
          )}
        </section>

        <section className="rounded-xl border border-slate-800 bg-[#0d1526] p-5">
          <h2 className="text-sm font-semibold text-white">RCA & Critic Synthesis</h2>
          {detail.rca_report ? (
            <div className="mt-3 space-y-3">
              {detail.rca_report.ranked_hypotheses.map((h) => (
                <div key={h.rank} className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-white">
                      #{h.rank} {h.root_cause_class}
                    </span>
                    <span className="text-emerald-300">{Math.round(h.confidence * 100)}%</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-300">{h.summary}</p>
                </div>
              ))}
              {detail.critic_result && (
                <div className="rounded-lg border border-slate-800 bg-slate-900/50 p-3 text-xs">
                  <div className="font-semibold text-sky-300">
                    Critic: {detail.critic_result.decision}
                  </div>
                  <div className="mt-1 text-slate-300">{detail.critic_result.rationale}</div>
                </div>
              )}
              <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs">
                <div className="font-semibold text-slate-300">Disclosed Unknowns</div>
                <ul className="mt-1 list-disc pl-4 text-slate-400">
                  {detail.rca_report.unknowns.map((u) => (
                    <li key={u}>{u}</li>
                  ))}
                </ul>
              </div>
            </div>
          ) : (
            <p className="mt-3 text-xs text-slate-400">RCA pending investigation completion.</p>
          )}
        </section>
      </div>

      {/* Remediation Plan, Risk Breakdown, and Patch/Verification */}
      {latestPlan && (
        <div className="mt-6 grid gap-6 lg:grid-cols-2">
          <section className="rounded-xl border border-slate-800 bg-[#0d1526] p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">
                Remediation Plan v{latestPlan.version} & Risk Intelligence
              </h2>
              <span
                className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                  latestPlan.policy_decision === "blocked"
                    ? "bg-rose-500/20 text-rose-300"
                    : "bg-amber-500/20 text-amber-200"
                }`}
              >
                Policy: {latestPlan.policy_decision}
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-300">{latestPlan.summary}</p>
            <div className="mt-2 font-mono text-[11px] text-slate-400">
              Content Hash: {latestPlan.content_hash.slice(0, 24)}...
            </div>

            <div className="mt-4">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-200">
                  Risk Score: {latestPlan.risk_score} ({latestPlan.risk_breakdown.level})
                </span>
              </div>
              <div className="mt-2 space-y-1.5">
                {latestPlan.risk_breakdown.factors.map((f) => (
                  <div
                    key={f.factor}
                    className="flex items-center justify-between rounded bg-slate-950/70 px-3 py-1.5 text-[11px]"
                  >
                    <span className="text-slate-300">{f.factor}</span>
                    <span className="font-mono text-sky-300">
                      {f.contribution >= 0 ? `+${f.contribution}` : f.contribution}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="mt-4 rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs">
              <div className="font-semibold text-slate-300">Policy Gate Reasons</div>
              <ul className="mt-1 list-disc pl-4 text-slate-400">
                {latestPlan.policy_reasons.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </div>
          </section>

          <section className="rounded-xl border border-slate-800 bg-[#0d1526] p-5">
            <div className="flex items-center gap-2">
              <FileCode2 className="h-4 w-4 text-sky-300" />
              <h2 className="text-sm font-semibold text-white">
                Patch Diff & Counterfactual Differential Verification
              </h2>
            </div>

            {detail.verification_runs.length === 0 ? (
              <p className="mt-3 text-xs text-slate-400">
                No sandbox verification runs executed yet (awaits remediation approval or non-patch action).
              </p>
            ) : (
              <div className="mt-3 space-y-4">
                {detail.verification_runs.map((v) => (
                  <div key={v.id} className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-white">Verdict: {v.verdict}</span>
                      <span className="text-slate-400">{v.duration_ms}ms</span>
                    </div>
                    <div className="mt-2 grid grid-cols-2 gap-2 text-[11px]">
                      <div className="rounded bg-slate-900 p-2">
                        <div className="text-slate-400">Baseline (Unmodified)</div>
                        <div className={v.baseline_passed ? "text-rose-300" : "text-emerald-300"}>
                          {v.baseline_passed ? "UNEXPECTED PASS" : "FAILED AS EXPECTED (exit " + v.baseline_exit_code + ")"}
                        </div>
                      </div>
                      <div className="rounded bg-slate-900 p-2">
                        <div className="text-slate-400">Candidate (Patched)</div>
                        <div className={v.candidate_passed ? "text-emerald-300" : "text-rose-300"}>
                          {v.candidate_passed ? "PASSED (exit 0)" : "FAILED"}
                        </div>
                      </div>
                    </div>
                  </div>
                ))}

                {detail.patch_attempts.map((pa) => (
                  <div key={pa.id} className="rounded-lg border border-slate-800 bg-black/60 p-3">
                    <div className="mb-2 flex items-center justify-between text-[11px] text-slate-400">
                      <span>
                        Attempt #{pa.attempt_number} ({pa.sandbox_id}) — {pa.outcome}
                      </span>
                      <span className="font-mono">{pa.patch_digest.slice(0, 12)}</span>
                    </div>
                    <pre className="overflow-x-auto whitespace-pre font-mono text-[11px] text-emerald-200">
                      {pa.patch_diff}
                    </pre>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}

      {/* Post-Mortem & Verified Memory Promotion */}
      {detail.postmortem && (
        <section className="mt-6 rounded-xl border border-slate-800 bg-[#0d1526] p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-white">
                Structured Post-Mortem & Verified Incident Memory
              </h2>
              <p className="mt-0.5 text-xs text-slate-400">
                Verification: {detail.postmortem.verification_status} · Review:{" "}
                {detail.postmortem.review_status}
              </p>
            </div>
            {detail.postmortem.review_status === "pending_review" &&
              detail.postmortem.verification_status === "verified_recovered" && (
                <button
                  onClick={() => pmReviewMutation.mutate(true)}
                  disabled={pmReviewMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Approve & Promote to Trusted Memory
                </button>
              )}
          </div>

          <p className="mt-3 text-xs text-slate-200">{detail.postmortem.summary}</p>
          <div className="mt-4 grid gap-4 md:grid-cols-3">
            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs">
              <div className="font-semibold text-emerald-300">Confirmed Facts</div>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-300">
                {detail.postmortem.confirmed_facts.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs">
              <div className="font-semibold text-amber-300">Hypotheses</div>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-300">
                {detail.postmortem.hypotheses.map((h) => (
                  <li key={h}>{h}</li>
                ))}
              </ul>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 text-xs">
              <div className="font-semibold text-sky-300">Operator Decisions</div>
              <ul className="mt-1 list-disc space-y-1 pl-4 text-slate-300">
                {detail.postmortem.operator_decisions.map((d) => (
                  <li key={d}>{d}</li>
                ))}
              </ul>
            </div>
          </div>
        </section>
      )}

      {/* Ordered Event Log */}
      <section className="mt-6 rounded-xl border border-slate-800 bg-[#0d1526] p-5">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-sky-300" />
          <h2 className="text-sm font-semibold text-white">Persisted Incident Event Timeline</h2>
        </div>
        <div className="mt-3 space-y-2">
          {detail.events.map((ev) => (
            <div
              key={ev.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-2 text-xs"
            >
              <div>
                <span className="mr-2 font-mono text-[11px] text-slate-500">#{ev.seq}</span>
                <span className="mr-2 font-semibold text-sky-300">{ev.node_name}</span>
                <span className="text-slate-200">{ev.summary}</span>
              </div>
              <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] uppercase text-slate-300">
                {ev.status}
              </span>
            </div>
          ))}
        </div>
      </section>
    </AppShell>
  );
}
