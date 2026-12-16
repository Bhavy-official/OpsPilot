"use client";

import {
  ArrowRight,
  Check,
  GitCompare,
  Lock,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";

const PREVIEW_TABS = [
  {
    id: "evidence",
    label: "01. Evidence Ledger",
    title: "Claims verified against SHA-256 telemetry provenance",
    badge: "3/3 Claims Supported",
    rows: [
      {
        label: "OBS-01 (Logs)",
        value: "ZeroDivisionError in pricing.py:calculate_effective_discount(subtotal=0.0)",
        meta: "digest: 91f3c2a8... · untrusted_telemetry",
      },
      {
        label: "OBS-02 (Metrics)",
        value: "checkout-service error_rate=28.4% (baseline 0.2%) · p95=115ms",
        meta: "digest: 44b8e910... · golden_signals",
      },
      {
        label: "HYP-01 (RCA)",
        value: "Missing subtotal <= 0.0 guard introduced in release v2.14.3",
        meta: "confidence: 88% · critic: accepted",
      },
    ],
  },
  {
    id: "gate",
    label: "02. Hash Approval Gate",
    title: "Single-use operator sign-off bound to canonical plan hash",
    badge: "Checkpoint 2 · Armed",
    rows: [
      {
        label: "Action Vocabulary",
        value: "apply_patch -> checkout-service (target: sandbox)",
        meta: "allowlisted · no arbitrary shell strings",
      },
      {
        label: "Risk Breakdown",
        value: "0.55 (High) — action +0.42 · blast +0.11 · rollback -0.08",
        meta: "7 deterministic risk factors evaluated",
      },
      {
        label: "Canonical Digest",
        value: "sha256:d2567ce4541f908a3b2c4e881a0912fc...",
        meta: "expires in 30m · invalidated on plan edit",
      },
    ],
  },
  {
    id: "sandbox",
    label: "03. Differential Proof",
    title: "Counterfactual verification inside isolated container",
    badge: "Verdict: Verified",
    rows: [
      {
        label: "Unmodified Baseline",
        value: "pytest test_pricing.py::test_zero_subtotal_discount -> FAILED (exit 1)",
        meta: "reproduces production regression as required",
      },
      {
        label: "Patched Candidate",
        value: "pytest test_pricing.py::test_zero_subtotal_discount -> PASSED (exit 0)",
        meta: "full regression suite + py_compile passed",
      },
      {
        label: "Canary & Recovery",
        value: "10% -> 50% -> 100% promoted · checkout-service error_rate 0.2%",
        meta: "post-mortem generated · queued for review",
      },
    ],
  },
];

const PIPELINE_STAGES = [
  { step: "01", name: "Ingest & Dedupe", detail: "Redis key deduplication + rate limiting" },
  { step: "02", name: "Parallel Collectors", detail: "Concurrent log, metric, and deploy workers" },
  { step: "03", name: "RCA & Critic Loop", detail: "Bounded revision until every claim cites evidence" },
  { step: "04", name: "Dual Hash Checkpoints", detail: "Persisted LangGraph interrupts with SHA-256 binding" },
  { step: "05", name: "Differential Sandbox", detail: "Baseline-fail, candidate-pass, and suite verification" },
  { step: "06", name: "Verified Memory", detail: "Review-gated post-mortems indexed into Hybrid RAG" },
];

export default function LandingPage() {
  const [activeTab, setActiveTab] = useState(PREVIEW_TABS[0]!.id);
  const current = PREVIEW_TABS.find((t) => t.id === activeTab) ?? PREVIEW_TABS[0]!;

  return (
    <div className="min-h-screen bg-[#0a0b0e] text-zinc-100">
      <header className="border-b border-[#222631] bg-[#0d0f14]/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-md border border-zinc-700 bg-zinc-900 text-indigo-400">
              <ShieldCheck className="h-4 w-4" />
            </div>
            <span className="text-base font-semibold tracking-tight text-white">OpsPilot</span>
          </div>

          <div className="hidden items-center gap-6 text-xs font-medium text-zinc-400 sm:flex">
            <a href="#architecture" className="hover:text-white">
              Architecture
            </a>
            <a href="#verification" className="hover:text-white">
              Verification
            </a>
            <Link href="/replay" className="hover:text-white">
              Replay Lab
            </Link>
            <Link href="/topology" className="hover:text-white">
              Topology
            </Link>
            <Link href="/about" className="hover:text-white">
              About &amp; Specs
            </Link>
          </div>

          <Link
            href="/dashboard"
            className="inline-flex items-center gap-1.5 rounded-md bg-white px-3.5 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-zinc-200"
          >
            Open Console
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </header>

      {/* Split Editorial Hero */}
      <section className="mx-auto max-w-6xl px-6 pb-16 pt-14">
        <div className="grid items-start gap-10 lg:grid-cols-12">
          <div className="lg:col-span-6">
            <div className="inline-flex items-center gap-2 rounded-md border border-zinc-800 bg-[#111318] px-3 py-1 text-[11px] font-medium text-zinc-300">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              Stateful AI SRE & Controlled Remediation Control Plane
            </div>

            <h1 className="mt-5 text-4xl font-bold tracking-tight text-white sm:text-5xl lg:leading-[1.1]">
              Investigate with evidence. Remediate with proof.
            </h1>

            <p className="mt-5 text-[15px] leading-relaxed text-zinc-400">
              OpsPilot orchestrates incident response through a checkpointed LangGraph state
              machine. Parallel collectors build a traceable evidence ledger, deterministic policy
              gates enforce hash-bound human approvals, and isolated sandboxes prove every patch
              against the failing baseline before rollout.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-2 rounded-md bg-white px-5 py-2.5 text-sm font-semibold text-zinc-950 transition hover:bg-zinc-200"
              >
                Open Operations Console
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/replay"
                className="inline-flex items-center gap-2 rounded-md border border-zinc-700 bg-[#111318] px-5 py-2.5 text-sm font-medium text-zinc-200 transition hover:border-zinc-500"
              >
                Explore Scenario Lab
              </Link>
            </div>

            <div className="mt-8 grid grid-cols-3 gap-4 border-t border-[#222631] pt-6">
              <div>
                <div className="font-mono text-xl font-bold text-white tabular-nums">8</div>
                <div className="mt-0.5 text-xs text-zinc-500">Incident Scenarios</div>
              </div>
              <div>
                <div className="font-mono text-xl font-bold text-white tabular-nums">2</div>
                <div className="mt-0.5 text-xs text-zinc-500">Hash Approval Gates</div>
              </div>
              <div>
                <div className="font-mono text-xl font-bold text-white tabular-nums">7</div>
                <div className="mt-0.5 text-xs text-zinc-500">Deterministic Risk Factors</div>
              </div>
            </div>
          </div>

          {/* Interactive Technical Artifact Inspector */}
          <div className="lg:col-span-6">
            <div className="overflow-hidden rounded-lg border border-[#232733] bg-[#111318]">
              <div className="flex items-center justify-between border-b border-[#232733] bg-[#151820] px-4 py-2.5">
                <div className="flex items-center gap-2 text-xs font-medium text-zinc-300">
                  <Terminal className="h-3.5 w-3.5 text-indigo-400" />
                  Incident Execution Artifact
                </div>
                <span className="rounded bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] text-emerald-400">
                  {current.badge}
                </span>
              </div>

              <div className="grid grid-cols-3 border-b border-[#232733] bg-[#0e1015] text-[11px]">
                {PREVIEW_TABS.map((tab) => (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id)}
                    className={`border-b-2 px-3 py-2.5 text-left font-medium transition ${
                      activeTab === tab.id
                        ? "border-indigo-500 bg-[#151820] text-white"
                        : "border-transparent text-zinc-500 hover:text-zinc-300"
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>

              <div className="p-5">
                <div className="text-xs font-semibold text-zinc-200">{current.title}</div>
                <div className="mt-4 space-y-3">
                  {current.rows.map((row) => (
                    <div
                      key={row.label}
                      className="rounded-md border border-[#232733] bg-[#0a0b0e] p-3"
                    >
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="font-mono font-semibold text-indigo-400">{row.label}</span>
                        <span className="font-mono text-[10px] text-zinc-500">{row.meta}</span>
                      </div>
                      <div className="mt-1.5 font-mono text-xs text-zinc-200">{row.value}</div>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Pipeline Strip */}
      <section id="architecture" className="border-y border-[#222631] bg-[#0d0f14] py-14">
        <div className="mx-auto max-w-6xl px-6">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <div className="font-mono text-[11px] uppercase tracking-wider text-indigo-400">
                Execution Architecture
              </div>
              <h2 className="mt-1 text-2xl font-bold text-white">
                Explicit cyclic state machine, never an unbounded loop
              </h2>
            </div>
            <Link href="/incidents" className="text-xs font-medium text-indigo-400 hover:underline">
              Inspect live incident runs →
            </Link>
          </div>

          <div className="mt-8 grid gap-px overflow-hidden rounded-lg border border-[#232733] bg-[#232733] sm:grid-cols-2 lg:grid-cols-3">
            {PIPELINE_STAGES.map((stage) => (
              <div key={stage.step} className="bg-[#111318] p-5">
                <div className="font-mono text-xs font-semibold text-indigo-400">
                  STAGE {stage.step}
                </div>
                <div className="mt-1.5 text-sm font-semibold text-white">{stage.name}</div>
                <p className="mt-1 text-xs leading-relaxed text-zinc-400">{stage.detail}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Technical Verification & Security Proof */}
      <section id="verification" className="mx-auto max-w-6xl px-6 py-16">
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-lg border border-[#232733] bg-[#111318] p-6">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-400">
              <GitCompare className="h-4 w-4 text-emerald-400" />
              Counterfactual Differential Verification
            </div>
            <h3 className="mt-2 text-lg font-bold text-white">
              Baseline fails. Candidate passes. Full suite stays green.
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-zinc-400">
              Every candidate patch is tested inside an isolated ephemeral workspace with network
              disabled, non-root execution, and allowlisted commands only. Tests that pass on the
              unmodified baseline are rejected immediately.
            </p>
            <pre className="mt-4 overflow-x-auto rounded-md border border-[#232733] bg-[#0a0b0e] p-3.5 font-mono text-[11px] leading-relaxed text-zinc-300">
{`--- a/pricing.py
+++ b/pricing.py
@@ -2,6 +2,8 @@
 def calculate_effective_discount(subtotal: float, ...):
+    if subtotal <= 0.0:
+        return 0.0
     effective_discount = discount_amount`}
            </pre>
          </div>

          <div className="rounded-lg border border-[#232733] bg-[#111318] p-6">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-zinc-400">
              <Lock className="h-4 w-4 text-amber-400" />
              Policy Engine & Prompt-Injection Defense
            </div>
            <h3 className="mt-2 text-lg font-bold text-white">
              Deterministic authorization independent of model output
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-zinc-400">
              Adversarial instructions embedded inside logs or unverified runbooks are flagged,
              framed as untrusted quoted data, and blocked from modifying severity or bypassing
              single-use hash-bound approvals.
            </p>
            <ul className="mt-4 space-y-2.5 text-xs text-zinc-300">
              <li className="flex items-start gap-2">
                <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                <span>
                  Single-use approvals bound to canonical SHA-256 hash, target service, plan
                  version, and TTL expiration.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                <span>
                  Typed action registry blocks raw shell commands and production mutations at
                  startup and policy evaluation.
                </span>
              </li>
              <li className="flex items-start gap-2">
                <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                <span>
                  Hybrid keyword + vector RRF retrieval isolates unverified scratch notes from
                  trusted operational memory.
                </span>
              </li>
            </ul>
          </div>
        </div>
      </section>

      <footer className="border-t border-[#222631] px-6 py-8">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 text-xs text-zinc-500">
          <span>OpsPilot — Evidence-Driven AI SRE & Controlled Remediation Platform</span>
          <span>LangGraph · FastAPI · PostgreSQL pgvector · Next.js</span>
        </div>
      </footer>
    </div>
  );
}
