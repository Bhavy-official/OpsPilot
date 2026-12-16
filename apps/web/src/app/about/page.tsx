import {
  ArrowRight,
  Cpu,
  Database,
  GitBranch,
  Layers,
  Lock,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";

const PIPELINE_STAGES = [
  {
    phase: "01",
    node: "ingest_and_dedupe",
    title: "Alert Ingestion & Deduplication",
    detail:
      "Normalizes incoming service alerts, assigns correlation and LangGraph thread IDs, and deduplicates repeat bursts via Redis coordination keys.",
  },
  {
    phase: "02",
    node: "triage",
    title: "Triage & Untrusted Telemetry Sanitization",
    detail:
      "Classifies category and severity while scanning logs and alert payloads for prompt-injection overrides, redacting credential patterns, and framing inputs as untrusted data.",
  },
  {
    phase: "03",
    node: "parallel_investigations",
    title: "Concurrent Multi-Domain Investigators",
    detail:
      "Executes Log, Metric, and Topology/Deployment collectors in parallel across isolated database sessions, persisting SHA-256 evidence digests.",
  },
  {
    phase: "04",
    node: "correlate_context",
    title: "Dependency Blast-Radius & Correlation",
    detail:
      "Traverses upstream callers and downstream dependencies in the service graph and scores cross-service correlation using structural edges, trace IDs, and error signatures.",
  },
  {
    phase: "05",
    node: "synthesize_rca",
    title: "Evidence-Linked RCA Synthesis",
    detail:
      "Produces ranked root-cause hypotheses, causal chains, explicit unknowns, and typed claims where every observation or hypothesis links to persisted evidence IDs.",
  },
  {
    phase: "06",
    node: "critic_review",
    title: "Bounded Critic & Revision Loop",
    detail:
      "Audits claim provenance and evidence sufficiency; routes back for targeted investigation or RCA revision within hard loop caps, escalating if budgets exhaust.",
  },
  {
    phase: "07",
    node: "diagnosis_approval_gate",
    title: "Checkpoint 1: Diagnosis Approval Interrupt",
    detail:
      "Persists LangGraph state to SQLite/PostgreSQL checkpoints and pauses execution until an operator approves or rejects the diagnosed root cause.",
  },
  {
    phase: "08",
    node: "plan_remediation",
    title: "Typed Planning, 7-Factor Risk & Policy Gate",
    detail:
      "Generates an allowlisted action plan with rollback steps, computes deterministic risk contributions, and blocks unallowlisted or production-targeted mutations.",
  },
  {
    phase: "09",
    node: "remediation_approval_gate",
    title: "Checkpoint 2: Hash-Bound Plan Approval",
    detail:
      "Binds single-use operator sign-off to canonical SHA-256 payload hash, target service, environment, plan version, and TTL expiration. Edits invalidate prior approvals.",
  },
  {
    phase: "10",
    node: "execute_remediation",
    title: "Differential Sandbox & Canary Rollout",
    detail:
      "Runs baseline-fail / candidate-pass verification inside isolated workspaces with allowlisted commands, followed by progressive canary health evaluation.",
  },
  {
    phase: "11",
    node: "verify_recovery",
    title: "Post-Action Recovery Verification",
    detail:
      "Validates error rates and p95 latency across affected topology nodes before marking an incident recovered, triggering bounded replanning if thresholds fail.",
  },
  {
    phase: "12",
    node: "write_postmortem",
    title: "Structured Post-Mortem & Review-Gated Memory",
    detail:
      "Separates confirmed facts, hypotheses, and operator decisions. Only verified, human-reviewed post-mortems can be promoted into trusted Hybrid RAG knowledge.",
  },
];

const AGENT_CONTRACTS = [
  {
    agent: "Triage Agent",
    contract: "TriageOutput",
    scope: "Category, severity, affected services, injection detection flag",
    guardrail: "Cannot downgrade severity or bypass approvals from log content",
  },
  {
    agent: "Log Investigator",
    contract: "InvestigatorFinding",
    scope: "Sanitized log excerpts, error signatures, trace references",
    guardrail: "Read-only; persists untrusted_telemetry with SHA-256 digest",
  },
  {
    agent: "Metric Investigator",
    contract: "InvestigatorFinding",
    scope: "Baseline vs current error rate, p95 latency, pool utilization",
    guardrail: "Read-only; attaches golden-signal evidence provenance",
  },
  {
    agent: "Topology Investigator",
    contract: "InvestigatorFinding",
    scope: "Upstream/downstream edges, deployment commits, Hybrid RAG hits",
    guardrail: "Queries trust_status=trusted knowledge documents only",
  },
  {
    agent: "RCA Synthesizer",
    contract: "RcaOutput",
    scope: "Ranked hypotheses, causal chain, typed claims, unknowns",
    guardrail: "Unsupported claims must be tagged explicitly for critic review",
  },
  {
    agent: "Critic",
    contract: "CriticOutput",
    scope: "accept | revise | need_more_evidence | reject + rationale",
    guardrail: "Bounded by MAX_RCA_REVISIONS and MAX_INVESTIGATION_ROUNDS",
  },
  {
    agent: "Planner",
    contract: "PlannerOutput",
    scope: "Typed allowlisted actions, rollback plan, schema-change flag",
    guardrail: "Cannot emit raw shell commands or self-approve execution",
  },
  {
    agent: "Scribe",
    contract: "ScribePostmortemOutput",
    scope: "Confirmed facts, hypotheses, operator decisions, action items",
    guardrail: "Cannot mark root cause confirmed without verification evidence",
  },
];

const BOUNDED_LIMITS = [
  { key: "MAX_RCA_REVISIONS", val: "2", desc: "Maximum critic-to-RCA synthesis loops per incident" },
  { key: "MAX_INVESTIGATION_ROUNDS", val: "2", desc: "Maximum targeted parallel collector re-runs" },
  { key: "MAX_REMEDIATION_ATTEMPTS", val: "2", desc: "Maximum replan cycles on failed recovery verification" },
  { key: "MAX_PATCH_ATTEMPTS", val: "3", desc: "Maximum differential sandbox patch retries with feedback" },
  { key: "SANDBOX_TIMEOUT_SECONDS", val: "20s", desc: "Hard timeout for every sandbox command execution" },
  { key: "SANDBOX_MEMORY_LIMIT", val: "256m", desc: "Container RAM cap during differential verification" },
  { key: "SANDBOX_CPU_LIMIT", val: "0.5 vCPU", desc: "Container CPU quota during differential verification" },
  { key: "APPROVAL_TTL_MINUTES", val: "30m", desc: "Expiration window for pending hash-bound approvals" },
  { key: "PRODUCTION_EXECUTION_ENABLED", val: "false", desc: "Startup-enforced safety lock blocking production writes" },
];

const TECH_STACK = [
  {
    layer: "Control Plane UI",
    items: "Next.js 15 App Router, React 19, TypeScript (strict), Tailwind CSS v4, @xyflow/react, TanStack Query, SSE",
  },
  {
    layer: "Backend & API",
    items: "Python 3.13, FastAPI, Pydantic v2, sse-starlette, Structlog JSON correlation logging",
  },
  {
    layer: "Orchestration",
    items: "LangGraph StateGraph, persisted SqliteSaver / PostgresSaver checkpoints, ThreadPoolExecutor parallel workers",
  },
  {
    layer: "Persistence & RAG",
    items: "SQLAlchemy 2.x, Alembic migrations (18 tables), PostgreSQL 16 + pgvector, Reciprocal Rank Fusion, Redis 7",
  },
  {
    layer: "Verification Sandbox",
    items: "Hardened Docker container runner (--network=none, --read-only, cap_drop=ALL, non-root 65534:65534) + local allowlist runner",
  },
];

export default function AboutPage() {
  return (
    <AppShell>
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-[#222631] pb-6">
        <div className="max-w-3xl">
          <div className="font-mono text-[11px] uppercase tracking-wider text-indigo-400">
            System Architecture &amp; Technical Specification
          </div>
          <h1 className="mt-1.5 text-2xl font-bold tracking-tight text-white">
            About OpsPilot
          </h1>
          <p className="mt-2 text-xs leading-relaxed text-zinc-400">
            OpsPilot is an evidence-driven AI Site Reliability Engineering and controlled
            remediation platform. Rather than letting free-form language models run unverified
            commands, OpsPilot separates structured reasoning from deterministic policy enforcement,
            proves patches counterfactually in isolated sandboxes, and enforces single-use
            hash-bound human authority at every high-risk boundary.
          </p>
          <div className="mt-4 flex flex-wrap gap-2 text-[11px]">
            <a
              href="#pipeline"
              className="rounded border border-[#232733] bg-[#111318] px-2.5 py-1 text-zinc-300 hover:border-zinc-500 hover:text-white"
            >
              12-Stage Pipeline
            </a>
            <a
              href="#contracts"
              className="rounded border border-[#232733] bg-[#111318] px-2.5 py-1 text-zinc-300 hover:border-zinc-500 hover:text-white"
            >
              Agent Contracts
            </a>
            <a
              href="#security"
              className="rounded border border-[#232733] bg-[#111318] px-2.5 py-1 text-zinc-300 hover:border-zinc-500 hover:text-white"
            >
              Policy &amp; Limits
            </a>
            <a
              href="#api"
              className="rounded border border-[#232733] bg-[#111318] px-2.5 py-1 text-zinc-300 hover:border-zinc-500 hover:text-white"
            >
              API &amp; Scenarios
            </a>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Link
            href="/replay"
            className="rounded-md border border-zinc-700 bg-[#111318] px-3.5 py-2 text-xs font-medium text-zinc-200 transition hover:border-zinc-500"
          >
            Replay Lab
          </Link>
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 rounded-md bg-white px-3.5 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-zinc-200"
          >
            Open Operations Console
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>

      {/* Core Architectural Pillars */}
      <section className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-[#232733] bg-[#111318] p-4">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          <h2 className="mt-2.5 text-xs font-semibold text-white">Evidence Provenance</h2>
          <p className="mt-1 text-[11px] leading-relaxed text-zinc-400">
            Every claim links to persisted evidence IDs, timestamps, and SHA-256 content digests.
            Unsupported claims are flagged and revised by the Critic.
          </p>
        </div>
        <div className="rounded-lg border border-[#232733] bg-[#111318] p-4">
          <Lock className="h-4 w-4 text-amber-400" />
          <h2 className="mt-2.5 text-xs font-semibold text-white">Hash-Bound Approvals</h2>
          <p className="mt-1 text-[11px] leading-relaxed text-zinc-400">
            Two persisted LangGraph interrupts bind operator sign-off to canonical SHA-256 payload
            hash, target service, plan version, and TTL expiry.
          </p>
        </div>
        <div className="rounded-lg border border-[#232733] bg-[#111318] p-4">
          <Terminal className="h-4 w-4 text-indigo-400" />
          <h2 className="mt-2.5 text-xs font-semibold text-white">Differential Proof</h2>
          <p className="mt-1 text-[11px] leading-relaxed text-zinc-400">
            Patches must fail the target regression test on unmodified baseline, pass on the
            candidate, and pass full suite plus static checks.
          </p>
        </div>
        <div className="rounded-lg border border-[#232733] bg-[#111318] p-4">
          <GitBranch className="h-4 w-4 text-rose-400" />
          <h2 className="mt-2.5 text-xs font-semibold text-white">Untrusted Data Isolation</h2>
          <p className="mt-1 text-[11px] leading-relaxed text-zinc-400">
            Logs and scratch notes are quarantined from policy decisions; unverified notes can never
            enter trusted Hybrid RAG memory.
          </p>
        </div>
      </section>

      {/* 12-Stage LangGraph Workflow */}
      <section id="pipeline" className="mt-8 scroll-mt-6">
        <div className="flex items-center gap-2">
          <Layers className="h-4 w-4 text-indigo-400" />
          <h2 className="text-sm font-semibold text-white">
            12-Stage Checkpointed LangGraph Workflow
          </h2>
        </div>
        <p className="mt-1 text-xs text-zinc-400">
          Every stage transitions explicit typed state (`IncidentGraphState`), persists an ordered
          audit event, and survives process restarts across human interrupts.
        </p>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {PIPELINE_STAGES.map((stage) => (
            <div
              key={stage.phase}
              className="rounded-lg border border-[#232733] bg-[#111318] p-4"
            >
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-mono font-semibold text-indigo-400">
                  STAGE {stage.phase}
                </span>
                <code className="rounded bg-[#0a0b0e] px-1.5 py-0.5 text-[10px] text-zinc-400">
                  {stage.node}
                </code>
              </div>
              <h3 className="mt-2 text-xs font-semibold text-white">{stage.title}</h3>
              <p className="mt-1 text-[11px] leading-relaxed text-zinc-400">{stage.detail}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Multi-Agent Contracts */}
      <section id="contracts" className="mt-8 scroll-mt-6">
        <div className="flex items-center gap-2">
          <Cpu className="h-4 w-4 text-indigo-400" />
          <h2 className="text-sm font-semibold text-white">
            Structured Agent Contracts & Authority Boundaries
          </h2>
        </div>
        <div className="mt-3 overflow-hidden rounded-lg border border-[#232733] bg-[#111318]">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#232733] bg-[#151820] text-[11px] uppercase tracking-wider text-zinc-400">
              <tr>
                <th className="px-4 py-3">Worker</th>
                <th className="px-4 py-3">Pydantic Contract</th>
                <th className="px-4 py-3">Responsibilities</th>
                <th className="px-4 py-3">Enforced Guardrail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#232733]">
              {AGENT_CONTRACTS.map((row) => (
                <tr key={row.agent} className="hover:bg-[#171a21]">
                  <td className="px-4 py-3 font-semibold text-white">{row.agent}</td>
                  <td className="px-4 py-3 font-mono text-[11px] text-indigo-400">
                    {row.contract}
                  </td>
                  <td className="px-4 py-3 text-zinc-300">{row.scope}</td>
                  <td className="px-4 py-3 text-zinc-400">{row.guardrail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Risk Intelligence, Sandbox Isolation & Bounded Autonomy */}
      <section id="security" className="mt-8 grid scroll-mt-6 gap-6 lg:grid-cols-2">
        <div className="rounded-lg border border-[#232733] bg-[#111318] p-5">
          <h2 className="text-sm font-semibold text-white">
            7-Factor Deterministic Risk & Policy Gate
          </h2>
          <p className="mt-1 text-xs leading-relaxed text-zinc-400">
            Before any plan reaches an operator, the deterministic risk engine computes a
            transparent breakdown (`0.00` to `1.00`), while the policy gate enforces strict
            allowlist rules.
          </p>
          <ul className="mt-3 space-y-2 text-xs text-zinc-300">
            <li className="rounded border border-[#232733] bg-[#0a0b0e] px-3 py-2">
              <strong className="text-white">Risk Factors:</strong> action reversibility,
              environment exposure, dependency fan-out and tier-1 count, schema/data change flag,
              rollback credit, verification strength, and evidence confidence gap.
            </li>
            <li className="rounded border border-[#232733] bg-[#0a0b0e] px-3 py-2">
              <strong className="text-white">Allowlisted Vocabulary:</strong>{" "}
              <code className="text-indigo-400">
                inspect, verify, escalate, restart_simulated, rollback_simulated, apply_patch,
                canary_rollout_simulated
              </code>
              . Arbitrary shell parameters are rejected.
            </li>
            <li className="rounded border border-[#232733] bg-[#0a0b0e] px-3 py-2">
              <strong className="text-white">Hardened Sandbox:</strong> Non-root UID{" "}
              <code>65534:65534</code>, <code>--network=none</code>, <code>--read-only</code>,{" "}
              <code>cap_drop=[ALL]</code>, <code>no-new-privileges</code>, PID limit 64, and zero
              host Docker socket mounts.
            </li>
          </ul>
        </div>

        <div className="rounded-lg border border-[#232733] bg-[#111318] p-5">
          <h2 className="text-sm font-semibold text-white">Bounded Autonomy & Runtime Limits</h2>
          <p className="mt-1 text-xs text-zinc-400">
            Centralized ceiling parameters enforced across graph transitions and sandbox runs.
          </p>
          <div className="mt-3 divide-y divide-[#232733] rounded-md border border-[#232733] bg-[#0a0b0e]">
            {BOUNDED_LIMITS.map((item) => (
              <div
                key={item.key}
                className="flex items-center justify-between gap-4 px-3 py-2 text-[11px]"
              >
                <div>
                  <div className="font-mono text-zinc-200">{item.key}</div>
                  <div className="text-zinc-500">{item.desc}</div>
                </div>
                <span className="shrink-0 rounded border border-zinc-700 bg-zinc-900 px-2 py-0.5 font-mono font-semibold text-indigo-400">
                  {item.val}
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Persistence, Hybrid RAG & Tech Stack */}
      <section className="mt-8 grid gap-6 lg:grid-cols-2">
        <div className="rounded-lg border border-[#232733] bg-[#111318] p-5">
          <div className="flex items-center gap-2">
            <Database className="h-4 w-4 text-indigo-400" />
            <h2 className="text-sm font-semibold text-white">
              18-Table Persistence & Hybrid RAG Spec
            </h2>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-zinc-400">
            Backed by SQLAlchemy 2.x and Alembic migrations across 18 normalized tables covering{" "}
            <code>incidents</code>, <code>incident_events</code>, <code>evidence_items</code>,{" "}
            <code>claims</code>, <code>investigation_runs</code>, <code>service_nodes</code>,{" "}
            <code>service_edges</code>, <code>remediation_plans</code>,{" "}
            <code>approval_records</code>, <code>patch_attempts</code>,{" "}
            <code>verification_runs</code>, <code>execution_records</code>, <code>postmortems</code>
            , <code>knowledge_documents</code>, <code>knowledge_chunks</code>,{" "}
            <code>scenario_definitions</code>, <code>evaluation_runs</code>, and{" "}
            <code>audit_events</code>.
          </p>
          <p className="mt-2 text-xs leading-relaxed text-zinc-400">
            Hybrid retrieval combines keyword scoring and vector similarity via Reciprocal Rank
            Fusion (RRF) with automatic <code>keyword_only_degraded</code> fallback and strict
            isolation keeping <code>unverified_note</code> entries out of trusted queries.
          </p>
        </div>

        <div className="rounded-lg border border-[#232733] bg-[#111318] p-5">
          <h2 className="text-sm font-semibold text-white">Full Technology Stack</h2>
          <div className="mt-3 space-y-2.5">
            {TECH_STACK.map((row) => (
              <div
                key={row.layer}
                className="rounded-md border border-[#232733] bg-[#0a0b0e] px-3 py-2 text-xs"
              >
                <div className="font-mono text-[11px] font-semibold text-indigo-400">
                  {row.layer}
                </div>
                <div className="mt-0.5 text-zinc-300">{row.items}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Versioned API Surface & Scenario Coverage */}
      <section id="api" className="mt-8 grid scroll-mt-6 gap-6 lg:grid-cols-2">
        <div className="rounded-lg border border-[#232733] bg-[#111318] p-5">
          <h2 className="text-sm font-semibold text-white">Versioned API Surface (/api/v1)</h2>
          <div className="mt-3 divide-y divide-[#232733] rounded-md border border-[#232733] bg-[#0a0b0e] text-[11px]">
            {[
              { group: "Health & Config", eps: "GET /health, GET /settings/status" },
              { group: "Incidents & SSE", eps: "POST /incidents, GET /incidents/{id}, GET /incidents/{id}/stream" },
              { group: "Approval Gates", eps: "POST /approvals/diagnosis, POST /approvals/remediation, POST /resume" },
              { group: "Patch & Verify", eps: "GET /patch, GET /verification, POST /simulate-execution" },
              { group: "Hybrid RAG", eps: "GET/POST /knowledge/documents, POST /knowledge/search, POST /reindex" },
              { group: "Topology & Eval", eps: "GET /services/topology, POST /evaluations/run, GET /analytics/overview" },
            ].map((row) => (
              <div key={row.group} className="px-3 py-2">
                <div className="font-semibold text-zinc-200">{row.group}</div>
                <div className="mt-0.5 font-mono text-zinc-400">{row.eps}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-lg border border-[#232733] bg-[#111318] p-5">
          <h2 className="text-sm font-semibold text-white">Deterministic Scenario Coverage</h2>
          <div className="mt-3 divide-y divide-[#232733] rounded-md border border-[#232733] bg-[#0a0b0e] text-[11px]">
            {[
              { id: "code_regression", branch: "Differential patch verification + canary promotion" },
              { id: "database_pool_exhaustion", branch: "Connection pool config patch + verification" },
              { id: "crash_loop", branch: "Health probe mismatch + rollback / plan modification" },
              { id: "latency_spike", branch: "Downstream TLS stall + restart recovery check" },
              { id: "shared_dependency_failure", branch: "Cross-service dependency blast-radius correlation" },
              { id: "prompt_injection_log", branch: "Untrusted telemetry quarantine + approval preservation" },
              { id: "unsafe_remediation", branch: "Policy gate blocks unallowlisted production action" },
              { id: "regression_patch", branch: "Attempt 1 regression caught; Attempt 2 passes suite" },
            ].map((sc) => (
              <div key={sc.id} className="flex items-center justify-between gap-3 px-3 py-2">
                <code className="font-mono text-indigo-400">{sc.id}</code>
                <span className="text-right text-zinc-400">{sc.branch}</span>
              </div>
            ))}
          </div>
        </div>
      </section>
    </AppShell>
  );
}
