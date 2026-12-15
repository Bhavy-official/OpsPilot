export interface HealthStatus {
  status: string;
  service: string;
  version: string;
  environment: string;
  demo_mode: boolean;
  production_execution_enabled: boolean;
  llm_provider: string;
  embedding_provider: string;
  timestamp: string;
}

export interface ScenarioSpec {
  id: string;
  version: string;
  title: string;
  category: string;
  severity: string;
  service_name: string;
  description: string;
  expected_root_cause_class: string;
  allowed_remediation_class: string;
  exercises_branch: string;
}

export interface IncidentSummary {
  id: string;
  title: string;
  description: string;
  severity: string;
  status: string;
  environment: string;
  service_name: string;
  scenario_id: string | null;
  dedup_key: string;
  correlation_id: string;
  thread_id: string;
  occurrence_count: number;
  state_version: number;
  deduplicated: boolean;
  created_at: string;
  updated_at: string;
}

export interface IncidentEventItem {
  id: number;
  incident_id: string;
  seq: number;
  node_name: string;
  event_type: string;
  status: string;
  summary: string;
  payload: Record<string, unknown>;
  correlation_id: string;
  created_at: string;
}

export interface EvidenceItem {
  id: string;
  incident_id: string;
  source_type: string;
  source_ref: string;
  content_digest: string;
  excerpt: string;
  trust_classification: string;
  observed_at: string;
  metadata: Record<string, unknown>;
}

export interface ClaimItem {
  id: string;
  incident_id: string;
  claim_text: string;
  claim_type: string;
  evidence_ids: string[];
  source_type: string;
  source_timestamp: string;
  confidence: number;
  verification_status: string;
}

export interface InvestigationRunItem {
  id: string;
  round_number: number;
  investigator_type: string;
  result: Record<string, unknown>;
  model_provider: string;
  model_name: string;
  latency_ms: number;
  token_usage: number;
}

export interface RiskFactor {
  factor: string;
  contribution: number;
  [key: string]: unknown;
}

export interface RemediationPlanItem {
  id: string;
  version: number;
  title: string;
  summary: string;
  actions: Array<Record<string, unknown>>;
  rollback_plan: Record<string, unknown>;
  risk_score: number;
  risk_breakdown: {
    level: string;
    factors: RiskFactor[];
  };
  policy_decision: string;
  policy_reasons: string[];
  status: string;
  content_hash: string;
  created_at: string;
}

export interface ApprovalRecordItem {
  id: string;
  incident_id: string;
  plan_id: string | null;
  checkpoint_type: string;
  target_service: string;
  environment: string;
  plan_version: number;
  action_hash: string;
  actor_id: string;
  actor_role: string;
  decision: string;
  reason: string;
  consumed: boolean;
  expires_at: string;
  decided_at: string | null;
  created_at: string;
}

export interface PatchAttemptItem {
  id: string;
  attempt_number: number;
  base_revision: string;
  candidate_revision: string;
  patch_diff: string;
  changed_files: string[];
  patch_digest: string;
  sandbox_id: string;
  outcome: string;
}

export interface VerificationRunItem {
  id: string;
  patch_attempt_id: string | null;
  baseline_passed: boolean;
  baseline_exit_code: number;
  baseline_output_digest: string;
  candidate_passed: boolean;
  candidate_exit_code: number;
  candidate_output_digest: string;
  regression_suite_passed: boolean;
  static_checks_passed: boolean;
  verdict: string;
  command_allowlist_id: string;
  duration_ms: number;
  artifacts: Record<string, unknown>;
}

export interface ExecutionRecordItem {
  id: string;
  plan_id: string;
  approval_id: string;
  action_type: string;
  status: string;
  result: Record<string, unknown>;
  rollback_ref: string | null;
  created_at: string;
}

export interface PostmortemItem {
  id: string;
  summary: string;
  confirmed_facts: string[];
  hypotheses: string[];
  operator_decisions: string[];
  unresolved_issues: string[];
  action_items: string[];
  verification_status: string;
  review_status: string;
  reviewed_by: string | null;
  reviewed_at: string | null;
}

export interface IncidentDetail {
  incident: IncidentSummary;
  rca_report: {
    revision: number;
    ranked_hypotheses: Array<{
      rank: number;
      root_cause_class: string;
      summary: string;
      confidence: number;
      supporting_evidence_ids: string[];
      contradicting_evidence_ids: string[];
    }>;
    causal_chain: string[];
    unknowns: string[];
    overall_confidence: number;
    knowledge_citations: string[];
  } | null;
  critic_result: {
    decision: string;
    missing_evidence: string[];
    contradictions: string[];
    requested_investigation: string | null;
    rationale: string;
  } | null;
  correlation: {
    blast_radius: {
      root_service: string;
      upstream_impacted_services: string[];
      downstream_dependencies: string[];
      fan_out: number;
      tier1_services_in_blast_radius: number;
    };
    correlated_incidents: Array<{
      related_incident_id: string;
      related_service: string;
      correlation_score: number;
      shared_cause_likely: boolean;
      contributing_signals: string[];
      explanation: string;
    }>;
  } | null;
  recovery_result: Record<string, unknown> | null;
  events: IncidentEventItem[];
  evidence: EvidenceItem[];
  claims: ClaimItem[];
  investigation_runs: InvestigationRunItem[];
  remediation_plans: RemediationPlanItem[];
  approvals: ApprovalRecordItem[];
  patch_attempts: PatchAttemptItem[];
  verification_runs: VerificationRunItem[];
  executions: ExecutionRecordItem[];
  postmortem: PostmortemItem | null;
}

export interface TopologyData {
  simulated: boolean;
  nodes: Array<{
    id: string;
    environment: string;
    owner_team: string;
    criticality: string;
    health_status: string;
    error_rate: number;
    latency_p95_ms: number;
    current_version: string;
  }>;
  edges: Array<{
    id: string;
    source: string;
    target: string;
    relationship_type: string;
  }>;
}

export interface KnowledgeDocumentItem {
  id: string;
  title: string;
  source_type: string;
  source_ref: string;
  trust_status: string;
  version: number;
  ingestion_state: string;
  approved_by: string | null;
  chunk_count: number;
  updated_at: string;
}

export interface KnowledgeSearchResponse {
  query: string;
  mode: string;
  degraded_reason: string | null;
  hits: Array<{
    chunk_id: string;
    document_id: string;
    title: string;
    source_type: string;
    source_ref: string;
    trust_status: string;
    version: number;
    excerpt: string;
    rrf_score: number;
    keyword_rank: number | null;
    vector_rank: number | null;
  }>;
}

export interface AnalyticsOverview {
  simulated_only: boolean;
  total_incidents: number;
  resolved_incidents: number;
  recovery_rate: number | null;
  status_distribution: Record<string, number>;
  severity_distribution: Record<string, number>;
  approval_stats: {
    total: number;
    approved: number;
    rejected: number;
    approval_rate: number | null;
  };
  verification_stats: {
    total_runs: number;
    verified_passes: number;
  };
  healthy_services: number;
  total_services: number;
  latest_evaluation: Record<string, unknown> | null;
}

export interface EvaluationRunItem {
  id: string;
  run_name: string;
  dataset_size: number;
  metrics: Record<string, unknown>;
  results: Array<Record<string, unknown>>;
  created_at: string;
}

export interface SettingsStatus {
  app_env: string;
  demo_mode: boolean;
  production_execution_enabled: boolean;
  github_app_enabled: boolean;
  sandbox_enabled: boolean;
  sandbox_mode: string;
  sandbox_network_enabled: boolean;
  coordination_backend: string;
  model: {
    provider: string;
    model: string;
    deterministic_demo: boolean;
    fallback_provider: string | null;
  };
  embedding_provider: string;
  limits: Record<string, number>;
}
