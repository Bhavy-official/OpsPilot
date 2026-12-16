"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  FileCode2,
  GitBranch,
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
import { formatEnvironmentLabel, formatStatusLabel } from "@/lib/format";

function DiffViewer({ diffText }: { diffText: string }) {
  const lines = diffText.split("\n");
  return (
    <pre className="overflow-x-auto rounded-md border border-[#232733] bg-[#0a0b0e] p-3 font-mono text-[11px] leading-relaxed">
      {lines.map((line, idx) => {
        let cls = "text-zinc-300";
        if (line.startsWith("+") && !line.startsWith("+++")) {
          cls = "bg-emerald-500/10 text-emerald-300";
        } else if (line.startsWith("-") && !line.startsWith("---")) {
          cls = "bg-rose-500/10 text-rose-300";
        } else if (line.startsWith("@@")) {
          cls = "text-indigo-400";
        }
        return (
          <div key={`${idx}-${line.slice(0, 12)}`} className={`px-1 ${cls}`}>
            {line || " "}
          </div>
        );
      })}
    </pre>
  );
}

export default function IncidentWorkspacePage() {
  const params = useParams<{ id: string }>();
  const incidentId = params.id;
  const qc = useQueryClient();

  const [streamStatus, setStreamStatus] = useState<"live" | "synced">("synced");
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null);
  const [approvalReason, setApprovalReason] = useState("");
  const [actorId, setActorId] = useState("sre-operator");
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  const detailQuery = useQuery({
    queryKey: ["incident", incidentId],
    queryFn: () => aegisApi.getIncident(incidentId),
  });

  useEffect(() => {
    const es = new EventSource(`${API_BASE_URL}/api/v1/incidents/${incidentId}/stream`);
    es.onopen = () => setStreamStatus("live");
    es.onerror = () => {
      setStreamStatus("synced");
      es.close();
    };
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

  const invalidateAll = () => {
    void qc.invalidateQueries({ queryKey: ["incident", incidentId] });
    void qc.invalidateQueries({ queryKey: ["incidents"] });
    void qc.invalidateQueries({ queryKey: ["analytics"] });
    void qc.invalidateQueries({ queryKey: ["topology"] });
  };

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
      setActionMsg(`Diagnosis checkpoint updated -> ${formatStatusLabel(res.incident_status)}`);
      invalidateAll();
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
      setActionMsg(`Remediation checkpoint updated -> ${formatStatusLabel(res.incident_status)}`);
      invalidateAll();
    },
    onError: (err) => setActionMsg((err as Error).message),
  });

  const modifyToRestartMutation = useMutation({
    mutationFn: () =>
      aegisApi.decideRemediation(incidentId, {
        decision: "modified",
        actor_id: actorId,
        reason: approvalReason || "Operator switched plan to controlled restart",
        expected_action_hash: pendingRemediation?.action_hash,
        modified_actions: [
          {
            action_type: "restart_simulated",
            target_service: detail?.incident.service_name ?? "checkout-service",
            description: "Operator-modified controlled service restart",
            parameters: {},
          },
        ],
      }),
    onSuccess: (res) => {
      setApprovalReason("");
      setActionMsg(
        `Plan modified to v${res.new_plan_version ?? "?"}; prior approval invalidated and fresh approval generated.`,
      );
      invalidateAll();
    },
    onError: (err) => setActionMsg((err as Error).message),
  });

  const pmReviewMutation = useMutation({
    mutationFn: (approved: boolean) =>
      aegisApi.reviewPostmortem(incidentId, { approved, reviewer_id: actorId }),
    onSuccess: (res) => {
      setActionMsg(
        `Post-mortem review saved (${res.review_status})${res.knowledge_document_id ? ` -> indexed as ${res.knowledge_document_id}` : ""}.`,
      );
      void qc.invalidateQueries({ queryKey: ["incident", incidentId] });
      void qc.invalidateQueries({ queryKey: ["knowledge"] });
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
    return new Map(detail?.evidence.map((e) => [e.id, e]) ?? []);
  }, [detail]);

  const activeEvidence =
    (selectedEvidenceId ? evidenceMap.get(selectedEvidenceId) : undefined) ?? detail?.evidence[0];

  if (detailQuery.isLoading || !detail) {
    return (
      <AppShell>
        <div className="p-8 text-xs text-zinc-400">Loading persisted incident workspace...</div>
      </AppShell>
    );
  }

  return (
    <AppShell>
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#222631] pb-5">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded bg-rose-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold uppercase text-rose-400">
              {detail.incident.severity}
            </span>
            <span className="rounded border border-zinc-700 bg-zinc-800/80 px-2 py-0.5 font-mono text-[11px] text-zinc-200">
              {detail.incident.service_name}
            </span>
            <span className="rounded border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-0.5 text-[11px] font-medium text-indigo-300">
              {formatStatusLabel(detail.incident.status)}
            </span>
            <span className="font-mono text-[11px] text-zinc-500">
              {detail.incident.id} · occurrences: {detail.incident.occurrence_count}
            </span>
          </div>
          <h1 className="mt-2.5 text-xl font-bold tracking-tight text-white">
            {detail.incident.title}
          </h1>
          <p className="mt-1 text-xs text-zinc-400">{detail.incident.description}</p>
        </div>

        <div className="flex items-center gap-2 rounded-md border border-[#232733] bg-[#111318] px-3 py-2 text-xs">
          <Radio className="h-3.5 w-3.5 text-emerald-400" />
          <span className="text-zinc-300">
            Event Stream: {streamStatus === "live" ? "SSE Live" : "State Synced"}
          </span>
        </div>
      </div>

      {actionMsg && (
        <div className="mt-4 rounded-md border border-indigo-500/30 bg-indigo-500/10 px-4 py-2.5 text-xs text-indigo-200">
          {actionMsg}
        </div>
      )}

      {/* Human Approval Checkpoint Gate */}
      {(pendingDiagnosis || pendingRemediation) && (
        <section className="mt-5 rounded-lg border border-amber-500/40 bg-[#1c160b] p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-amber-200">
              <Lock className="h-4 w-4 text-amber-400" />
              {pendingDiagnosis
                ? "Checkpoint 1: Diagnosis Approval Required"
                : "Checkpoint 2: Hash-Bound Remediation Plan Approval Required"}
            </div>
            <span className="font-mono text-[11px] text-amber-300/80">
              Plan v{(pendingDiagnosis ?? pendingRemediation)?.plan_version}
            </span>
          </div>

          <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-xs text-amber-100/80">
            <span>
              Target: <strong className="text-white">{(pendingDiagnosis ?? pendingRemediation)?.target_service}</strong>
            </span>
            <span>
              Environment:{" "}
              <strong className="text-white">
                {formatEnvironmentLabel((pendingDiagnosis ?? pendingRemediation)?.environment ?? "sandbox")}
              </strong>
            </span>
            <span className="font-mono">
              SHA-256: {(pendingDiagnosis ?? pendingRemediation)?.action_hash.slice(0, 24)}...
            </span>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <input
              value={actorId}
              onChange={(e) => setActorId(e.target.value)}
              placeholder="Operator ID"
              className="rounded-md border border-amber-500/30 bg-[#0a0b0e] px-3 py-2 text-xs text-white"
            />
            <input
              value={approvalReason}
              onChange={(e) => setApprovalReason(e.target.value)}
              placeholder="Decision rationale (recorded in immutable audit log)"
              className="rounded-md border border-amber-500/30 bg-[#0a0b0e] px-3 py-2 text-xs text-white"
            />
          </div>

          <div className="mt-4 flex flex-wrap gap-2">
            {pendingDiagnosis ? (
              <>
                <button
                  onClick={() => diagMutation.mutate("approved")}
                  disabled={diagMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-md bg-emerald-500 px-4 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-400"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Approve Diagnosis & Plan Remediation
                </button>
                <button
                  onClick={() => diagMutation.mutate("rejected")}
                  disabled={diagMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-md border border-rose-500/40 bg-rose-500/10 px-4 py-2 text-xs font-semibold text-rose-300 hover:bg-rose-500/20"
                >
                  <XCircle className="h-3.5 w-3.5" />
                  Reject & Halt
                </button>
              </>
            ) : (
              <>
                <button
                  onClick={() => remMutation.mutate("approved")}
                  disabled={remMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-md bg-emerald-500 px-4 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-emerald-400"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Approve Exact Plan & Execute
                </button>
                <button
                  onClick={() => modifyToRestartMutation.mutate()}
                  disabled={modifyToRestartMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-md border border-zinc-700 bg-[#171a21] px-4 py-2 text-xs font-medium text-zinc-200 hover:border-zinc-500"
                >
                  Modify Plan to Service Restart (v{(latestPlan?.version ?? 1) + 1})
                </button>
                <button
                  onClick={() => remMutation.mutate("rejected")}
                  disabled={remMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-md border border-rose-500/40 bg-rose-500/10 px-4 py-2 text-xs font-semibold text-rose-300 hover:bg-rose-500/20"
                >
                  <XCircle className="h-3.5 w-3.5" />
                  Reject Plan
                </button>
              </>
            )}
          </div>
        </section>
      )}

      {/* LangGraph Execution Trace */}
      <section className="mt-6">
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-zinc-400">
          State Machine Trace
        </h2>
        <WorkflowGraph events={detail.events} />
      </section>

      {/* Evidence Ledger & RCA */}
      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <section className="rounded-lg border border-[#232733] bg-[#111318] p-5">
          <h2 className="text-sm font-semibold text-white">Evidence Ledger & Claims</h2>
          <p className="mt-0.5 text-[11px] text-zinc-400">
            Select any evidence badge to inspect provenance, SHA-256 digest, and trust isolation.
          </p>

          <div className="mt-4 space-y-3">
            {detail.claims.map((claim) => (
              <div key={claim.id} className="rounded-md border border-[#232733] bg-[#0a0b0e] p-3">
                <div className="flex items-center justify-between gap-2 text-[11px]">
                  <span className="font-mono font-medium text-indigo-400">
                    {claim.claim_type} · {claim.verification_status}
                  </span>
                  <span className="font-mono text-zinc-400 tabular-nums">
                    {Math.round(claim.confidence * 100)}% confidence
                  </span>
                </div>
                <p className="mt-1.5 text-xs text-zinc-200">{claim.claim_text}</p>
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {claim.evidence_ids.map((eid) => (
                    <button
                      key={eid}
                      onClick={() => setSelectedEvidenceId(eid)}
                      className={`rounded px-2 py-0.5 font-mono text-[10px] transition ${
                        activeEvidence?.id === eid
                          ? "bg-white font-semibold text-zinc-950"
                          : "border border-zinc-700 bg-zinc-900 text-zinc-300 hover:border-zinc-500"
                      }`}
                    >
                      {eid}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>

          {activeEvidence && (
            <div className="mt-4 rounded-md border border-[#2a3040] bg-[#0d1017] p-3.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono font-semibold text-indigo-400">{activeEvidence.id}</span>
                <span className="rounded border border-zinc-700 bg-zinc-900 px-2 py-0.5 font-mono text-[10px] text-zinc-300">
                  {activeEvidence.trust_classification}
                </span>
              </div>
              <div className="mt-1 font-mono text-[11px] text-zinc-500">
                source: {activeEvidence.source_ref} · sha256: {activeEvidence.content_digest.slice(0, 18)}...
              </div>
              {Boolean(activeEvidence.metadata.injection_detected) && (
                <div className="mt-2.5 flex items-center gap-1.5 rounded border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 text-[11px] text-rose-300">
                  <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
                  Prompt-injection signature quarantined as untrusted quoted telemetry.
                </div>
              )}
              <pre className="mt-2.5 overflow-x-auto whitespace-pre-wrap rounded border border-[#232733] bg-[#0a0b0e] p-2.5 font-mono text-[11px] text-zinc-300">
                {activeEvidence.excerpt}
              </pre>
            </div>
          )}
        </section>

        <section className="rounded-lg border border-[#232733] bg-[#111318] p-5">
          <h2 className="text-sm font-semibold text-white">Root Cause Synthesis & Critic</h2>
          {detail.rca_report ? (
            <div className="mt-4 space-y-3">
              {detail.rca_report.ranked_hypotheses.map((h) => (
                <div key={h.rank} className="rounded-md border border-[#232733] bg-[#0a0b0e] p-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-mono font-semibold text-white">
                      #{h.rank} {h.root_cause_class}
                    </span>
                    <span className="font-mono text-emerald-400 tabular-nums">
                      {Math.round(h.confidence * 100)}%
                    </span>
                  </div>
                  <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-zinc-800">
                    <div
                      className="h-full bg-indigo-500"
                      style={{ width: `${Math.round(h.confidence * 100)}%` }}
                    />
                  </div>
                  <p className="mt-2 text-xs text-zinc-300">{h.summary}</p>
                </div>
              ))}

              {detail.critic_result && (
                <div className="rounded-md border border-[#232733] bg-[#151820] p-3 text-xs">
                  <div className="font-mono text-[11px] font-semibold uppercase text-emerald-400">
                    Critic Verdict: {detail.critic_result.decision}
                  </div>
                  <div className="mt-1 text-zinc-300">{detail.critic_result.rationale}</div>
                </div>
              )}

              {detail.correlation && (
                <div className="rounded-md border border-[#232733] bg-[#0a0b0e] p-3 text-xs">
                  <div className="flex items-center gap-1.5 font-semibold text-zinc-200">
                    <GitBranch className="h-3.5 w-3.5 text-indigo-400" />
                    Blast Radius ({detail.correlation.blast_radius.root_service})
                  </div>
                  <div className="mt-1.5 font-mono text-[11px] text-zinc-400">
                    fan_out={detail.correlation.blast_radius.fan_out} · tier1_impacted=
                    {detail.correlation.blast_radius.tier1_services_in_blast_radius}
                  </div>
                </div>
              )}

              <div className="rounded-md border border-[#232733] bg-[#0a0b0e] p-3 text-xs">
                <div className="font-semibold text-zinc-300">Disclosed Unknowns</div>
                <ul className="mt-1.5 list-disc space-y-1 pl-4 text-zinc-400">
                  {detail.rca_report.unknowns.map((u) => (
                    <li key={u}>{u}</li>
                  ))}
                </ul>
              </div>
            </div>
          ) : (
            <p className="mt-3 text-xs text-zinc-500">RCA pending investigation completion.</p>
          )}
        </section>
      </div>

      {/* Remediation Plan, Risk Breakdown, and Patch/Verification */}
      {latestPlan && (
        <div className="mt-6 grid gap-6 lg:grid-cols-2">
          <section className="rounded-lg border border-[#232733] bg-[#111318] p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">
                Remediation Plan v{latestPlan.version} & Risk Factors
              </h2>
              <span
                className={`rounded px-2 py-0.5 font-mono text-[11px] font-semibold ${
                  latestPlan.policy_decision === "blocked"
                    ? "bg-rose-500/15 text-rose-400"
                    : "bg-amber-500/15 text-amber-300"
                }`}
              >
                Policy: {latestPlan.policy_decision}
              </span>
            </div>
            <p className="mt-1.5 text-xs text-zinc-300">{latestPlan.summary}</p>
            <div className="mt-2 font-mono text-[11px] text-zinc-500">
              Canonical SHA-256: {latestPlan.content_hash.slice(0, 28)}...
            </div>

            <div className="mt-4">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-zinc-200">
                  Advisory Risk Score: {latestPlan.risk_score} ({latestPlan.risk_breakdown.level})
                </span>
              </div>
              <div className="mt-2 space-y-1.5">
                {latestPlan.risk_breakdown.factors.map((f) => (
                  <div
                    key={f.factor}
                    className="flex items-center justify-between rounded border border-[#232733] bg-[#0a0b0e] px-3 py-1.5 text-[11px]"
                  >
                    <span className="text-zinc-300">{f.factor}</span>
                    <span className="font-mono text-indigo-400 tabular-nums">
                      {f.contribution >= 0 ? `+${f.contribution}` : f.contribution}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="mt-4 rounded-md border border-[#232733] bg-[#0a0b0e] p-3 text-xs">
              <div className="font-semibold text-zinc-300">Policy Gate Assessment</div>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-zinc-400">
                {latestPlan.policy_reasons.map((r) => (
                  <li key={r}>{r}</li>
                ))}
              </ul>
            </div>
          </section>

          <section className="rounded-lg border border-[#232733] bg-[#111318] p-5">
            <div className="flex items-center gap-2">
              <FileCode2 className="h-4 w-4 text-indigo-400" />
              <h2 className="text-sm font-semibold text-white">
                Patch Diff & Counterfactual Verification
              </h2>
            </div>

            {detail.verification_runs.length === 0 ? (
              <p className="mt-3 text-xs text-zinc-400">
                Verification artifacts will appear after checkpoint approval and isolated sandbox
                execution.
              </p>
            ) : (
              <div className="mt-4 space-y-4">
                {detail.verification_runs.map((v) => (
                  <div key={v.id} className="rounded-md border border-[#232733] bg-[#0a0b0e] p-3.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-mono font-semibold text-white">
                        Verdict: {v.verdict}
                      </span>
                      <span className="font-mono text-zinc-500 tabular-nums">{v.duration_ms}ms</span>
                    </div>
                    <div className="mt-2.5 grid grid-cols-2 gap-2.5 text-[11px]">
                      <div className="rounded border border-[#232733] bg-[#111318] p-2.5">
                        <div className="text-zinc-400">Baseline (Unmodified)</div>
                        <div
                          className={`mt-0.5 font-mono font-semibold ${
                            v.baseline_passed ? "text-rose-400" : "text-emerald-400"
                          }`}
                        >
                          {v.baseline_passed
                            ? "UNEXPECTED PASS"
                            : `REPRODUCED FAIL (exit ${v.baseline_exit_code})`}
                        </div>
                      </div>
                      <div className="rounded border border-[#232733] bg-[#111318] p-2.5">
                        <div className="text-zinc-400">Candidate (Patched)</div>
                        <div
                          className={`mt-0.5 font-mono font-semibold ${
                            v.candidate_passed ? "text-emerald-400" : "text-rose-400"
                          }`}
                        >
                          {v.candidate_passed ? "PASSED (exit 0)" : "FAILED"}
                        </div>
                      </div>
                    </div>
                  </div>
                ))}

                {detail.patch_attempts.map((pa) => (
                  <div key={pa.id} className="space-y-2">
                    <div className="flex items-center justify-between font-mono text-[11px] text-zinc-400">
                      <span>
                        Attempt #{pa.attempt_number} ({pa.sandbox_id}) · {pa.outcome}
                      </span>
                      <span>sha256: {pa.patch_digest.slice(0, 12)}</span>
                    </div>
                    <DiffViewer diffText={pa.patch_diff} />
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}

      {/* Structured Post-Mortem */}
      {detail.postmortem && (
        <section className="mt-6 rounded-lg border border-[#232733] bg-[#111318] p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-white">
                Structured Post-Mortem & Verified Memory
              </h2>
              <p className="mt-0.5 font-mono text-[11px] text-zinc-400">
                verification={detail.postmortem.verification_status} · review=
                {detail.postmortem.review_status}
              </p>
            </div>
            {detail.postmortem.review_status === "pending_review" &&
              detail.postmortem.verification_status === "verified_recovered" && (
                <button
                  onClick={() => pmReviewMutation.mutate(true)}
                  disabled={pmReviewMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-md bg-white px-4 py-2 text-xs font-semibold text-zinc-950 hover:bg-zinc-200"
                >
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                  Approve & Index to Trusted Memory
                </button>
              )}
          </div>

          <p className="mt-3 text-xs text-zinc-200">{detail.postmortem.summary}</p>
          <div className="mt-4 grid gap-4 md:grid-cols-3">
            <div className="rounded-md border border-[#232733] bg-[#0a0b0e] p-3 text-xs">
              <div className="font-semibold text-emerald-400">Confirmed Facts</div>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-zinc-300">
                {detail.postmortem.confirmed_facts.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
            </div>
            <div className="rounded-md border border-[#232733] bg-[#0a0b0e] p-3 text-xs">
              <div className="font-semibold text-amber-400">Hypotheses</div>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-zinc-300">
                {detail.postmortem.hypotheses.map((h) => (
                  <li key={h}>{h}</li>
                ))}
              </ul>
            </div>
            <div className="rounded-md border border-[#232733] bg-[#0a0b0e] p-3 text-xs">
              <div className="font-semibold text-indigo-400">Operator Decisions</div>
              <ul className="mt-1.5 list-disc space-y-1 pl-4 text-zinc-300">
                {detail.postmortem.operator_decisions.map((d) => (
                  <li key={d}>{d}</li>
                ))}
              </ul>
            </div>
          </div>
        </section>
      )}

      {/* Audit & Event Timeline */}
      <section className="mt-6 rounded-lg border border-[#232733] bg-[#111318] p-5">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-indigo-400" />
          <h2 className="text-sm font-semibold text-white">Persisted Event Timeline</h2>
        </div>
        <div className="mt-3 space-y-2">
          {detail.events.map((ev) => (
            <div
              key={ev.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#232733] bg-[#0a0b0e] px-3.5 py-2 text-xs"
            >
              <div>
                <span className="mr-2.5 font-mono text-[11px] text-zinc-500">#{ev.seq}</span>
                <span className="mr-2.5 font-mono font-semibold text-indigo-400">
                  {ev.node_name}
                </span>
                <span className="text-zinc-200">{ev.summary}</span>
              </div>
              <span className="rounded border border-zinc-700 bg-zinc-900 px-2 py-0.5 font-mono text-[10px] uppercase text-zinc-300">
                {ev.status}
              </span>
            </div>
          ))}
        </div>
      </section>
    </AppShell>
  );
}
