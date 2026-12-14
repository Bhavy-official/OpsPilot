import {
  ArrowRight,
  CheckCircle2,
  Cpu,
  FlaskConical,
  GitBranch,
  Lock,
  SearchCheck,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import Link from "next/link";

const FEATURES = [
  {
    icon: Cpu,
    title: "Parallel Evidence Collectors",
    desc: "Log, metric, and topology investigators run concurrently and persist SHA-256 provenance records before synthesis.",
  },
  {
    icon: SearchCheck,
    title: "Evidence Ledger & Critic Loop",
    desc: "Every RCA claim cites evidence IDs; unsupported claims are flagged and revised within bounded critic loops.",
  },
  {
    icon: ShieldAlert,
    title: "Deterministic Risk & Policy Gate",
    desc: "Advisory risk breakdown across 7 factors plus a deterministic policy gate that blocks unallowlisted or production actions.",
  },
  {
    icon: GitBranch,
    title: "Differential Sandbox Verification",
    desc: "Proves fixes objectively: target regression test MUST fail on unmodified baseline and pass on patched candidate.",
  },
  {
    icon: Lock,
    title: "Hash-Bound Human Approvals",
    desc: "Two LangGraph interrupts bind operator approvals to canonical payload SHA-256 hash, target, environment, and expiry.",
  },
  {
    icon: FlaskConical,
    title: "Incident Replay & Evaluation Lab",
    desc: "Eight repeatable failure scenarios—including prompt injection and regression patches—with real computed metrics.",
  },
];

const WORKFLOW_STEPS = [
  "Alert & Dedupe",
  "Triage",
  "Parallel Logs / Metrics / Topology",
  "RCA & Critic",
  "Diagnosis Approval",
  "Risk & Policy Gate",
  "Plan Approval",
  "Differential Sandbox",
  "Simulated Recovery & Memory",
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100">
      <div className="border-b border-amber-500/30 bg-amber-500/10 px-4 py-1.5 text-center text-xs font-medium text-amber-200">
        Simulated environment — all telemetry, services, and remediations run in safe local demo mode
      </div>

      <header className="mx-auto flex max-w-6xl items-center justify-between px-6 py-5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-sky-400/40 bg-sky-500/15 text-sky-300">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <span className="text-lg font-bold tracking-tight text-white">AegisOps</span>
        </div>
        <div className="flex items-center gap-3">
          <Link
            href="/replay"
            className="rounded-lg px-3 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800 hover:text-white"
          >
            Replay Lab
          </Link>
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-sky-400"
          >
            Launch interactive demo
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </header>

      <section className="mx-auto max-w-6xl px-6 pb-16 pt-10">
        <div className="inline-flex items-center gap-2 rounded-full border border-sky-500/30 bg-sky-500/10 px-3 py-1 text-xs font-medium text-sky-300">
          Evidence-Driven AI SRE & Controlled Remediation Platform
        </div>
        <h1 className="mt-5 max-w-3xl text-4xl font-bold tracking-tight text-white sm:text-6xl">
          Investigate with evidence. Remediate with proof.
        </h1>
        <p className="mt-5 max-w-2xl text-base leading-relaxed text-slate-300">
          AegisOps replaces opaque chatbots with a checkpointed LangGraph incident workflow.
          Parallel collectors gather telemetry, a critic enforces evidence traceability, isolated
          sandboxes run differential baseline-vs-candidate verification, and operators approve
          exact hash-bound plans.
        </p>

        <div className="mt-8 flex flex-wrap items-center gap-4">
          <Link
            href="/dashboard"
            className="inline-flex items-center gap-2 rounded-xl bg-sky-500 px-5 py-3 text-sm font-semibold text-slate-950 shadow-lg shadow-sky-500/20 transition hover:bg-sky-400"
          >
            Launch interactive demo
            <ArrowRight className="h-4 w-4" />
          </Link>
          <Link
            href="/topology"
            className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900/70 px-5 py-3 text-sm font-medium text-slate-200 transition hover:border-slate-500"
          >
            Inspect service topology
          </Link>
        </div>

        <div className="mt-12 rounded-2xl border border-slate-800 bg-[#0d1526] p-6">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Stateful LangGraph Workflow Pipeline
            </span>
            <span className="text-xs text-emerald-300">Checkpointed + Bounded Retries</span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {WORKFLOW_STEPS.map((step, i) => (
              <div key={step} className="flex items-center gap-2">
                <div className="rounded-lg border border-slate-700/80 bg-slate-900/90 px-3 py-2 text-xs font-medium text-slate-200">
                  <span className="mr-1.5 text-sky-400">{i + 1}.</span>
                  {step}
                </div>
                {i < WORKFLOW_STEPS.length - 1 && (
                  <ArrowRight className="h-3.5 w-3.5 text-slate-500" />
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-12">
        <h2 className="text-2xl font-bold text-white">Built for verifiable reliability</h2>
        <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((feat) => {
            const Icon = feat.icon;
            return (
              <div
                key={feat.title}
                className="rounded-xl border border-slate-800 bg-[#0d1526] p-5 transition hover:border-slate-700"
              >
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/15 text-sky-300">
                  <Icon className="h-4 w-4" />
                </div>
                <h3 className="mt-3 text-sm font-semibold text-white">{feat.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{feat.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-6 py-12">
        <div className="rounded-2xl border border-emerald-500/20 bg-emerald-950/15 p-6">
          <h2 className="text-lg font-semibold text-white">Safety & Simulated Demo Guarantees</h2>
          <div className="mt-4 grid gap-3 text-xs text-slate-300 sm:grid-cols-2">
            <div className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              <span>
                <strong>Production mutation disabled:</strong> `PRODUCTION_EXECUTION_ENABLED=false`
                is enforced at config startup and in the policy gate.
              </span>
            </div>
            <div className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              <span>
                <strong>Prompt injection defense:</strong> Logs and unverified notes are quarantined
                as untrusted data and can never alter approval requirements.
              </span>
            </div>
            <div className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              <span>
                <strong>No fabricated metrics:</strong> Analytics and evaluation benchmarks compute
                directly from persisted scenario runs.
              </span>
            </div>
            <div className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
              <span>
                <strong>Offline-ready demo mode:</strong> Deterministic adapters run the full
                end-to-end flow without external API keys.
              </span>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-800/80 px-6 py-8 text-center text-xs text-slate-400">
        AegisOps — Independent AI SRE & Controlled Remediation Platform (Simulated Demo Environment)
      </footer>
    </div>
  );
}
