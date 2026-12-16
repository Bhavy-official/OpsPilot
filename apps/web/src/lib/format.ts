export function formatStatusLabel(status: string): string {
  const map: Record<string, string> = {
    ingested: "Ingested",
    triaged: "Triaged",
    investigating: "Investigating",
    rca_drafted: "RCA Drafted",
    awaiting_diagnosis_approval: "Awaiting Diagnosis Approval",
    planning_remediation: "Planning Remediation",
    awaiting_remediation_approval: "Awaiting Plan Approval",
    executing: "Executing Action",
    verifying_recovery: "Verifying Recovery",
    resolved_simulated: "Verified Recovered",
    rolled_back_simulated: "Rolled Back",
    succeeded_simulated: "Verified Complete",
    promoted_simulated: "Promoted",
    escalated: "Escalated",
    rejected: "Rejected",
    closed: "Closed",
  };
  return map[status] ?? status.replace(/_/g, " ");
}

export function formatEnvironmentLabel(env: string): string {
  if (env === "demo" || env === "local") return "sandbox";
  return env;
}

export function formatProviderLabel(provider: string): string {
  if (provider === "mock") return "deterministic-policy-v1";
  return provider;
}

export function formatModelLabel(model: string): string {
  if (model.includes("mock")) return "opspilot-sre-v1";
  return model;
}
