"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FlaskConical, Play } from "lucide-react";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/AppShell";
import { aegisApi } from "@/lib/api";

export default function ReplayLabPage() {
  const router = useRouter();
  const qc = useQueryClient();

  const scenariosQuery = useQuery({
    queryKey: ["scenarios"],
    queryFn: aegisApi.getScenarios,
  });
  const evalsQuery = useQuery({
    queryKey: ["evaluations"],
    queryFn: aegisApi.listEvaluations,
  });

  const runScenarioMutation = useMutation({
    mutationFn: (id: string) => aegisApi.runScenario(id),
    onSuccess: (inc) => {
      void qc.invalidateQueries({ queryKey: ["incidents"] });
      router.push(`/incidents/${inc.id}`);
    },
  });

  const benchmarkMutation = useMutation({
    mutationFn: () => aegisApi.runEvaluation(),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["evaluations"] });
      void qc.invalidateQueries({ queryKey: ["analytics"] });
    },
  });

  return (
    <AppShell>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Incident Replay & Evaluation Lab</h1>
          <p className="mt-1 text-xs text-slate-400">
            Deterministic scenario catalog & real benchmark evaluation computed from executed runs
          </p>
        </div>
        <button
          onClick={() => benchmarkMutation.mutate()}
          disabled={benchmarkMutation.isPending}
          className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
        >
          <FlaskConical className="h-3.5 w-3.5" />
          {benchmarkMutation.isPending ? "Running 8-Scenario Benchmark..." : "Run Full Benchmark"}
        </button>
      </div>

      <section className="mt-6 grid gap-4 sm:grid-cols-2">
        {(scenariosQuery.data ?? []).map((scen) => (
          <div key={scen.id} className="rounded-xl border border-slate-800 bg-[#0d1526] p-4">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="font-mono text-sky-300">{scen.id}</span>
              <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300">
                branch: {scen.exercises_branch}
              </span>
            </div>
            <h3 className="mt-2 text-sm font-semibold text-white">{scen.title}</h3>
            <p className="mt-1 text-xs text-slate-300">{scen.description}</p>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
              <span>
                Expected RCA: <code className="text-slate-200">{scen.expected_root_cause_class}</code>
              </span>
              <button
                onClick={() => runScenarioMutation.mutate(scen.id)}
                disabled={runScenarioMutation.isPending}
                className="inline-flex items-center gap-1 rounded-lg bg-sky-500/15 px-3 py-1.5 text-xs font-medium text-sky-300 ring-1 ring-sky-500/30 hover:bg-sky-500/25"
              >
                <Play className="h-3 w-3" />
                Launch Interactive Run
              </button>
            </div>
          </div>
        ))}
      </section>

      <section className="mt-8">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
          Executed Benchmark Runs (Real Computed Metrics)
        </h2>
        <div className="mt-3 space-y-4">
          {(evalsQuery.data ?? []).map((ev) => (
            <div key={ev.id} className="rounded-xl border border-slate-800 bg-[#0d1526] p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-semibold text-white">
                  {ev.run_name} ({ev.dataset_size} scenarios)
                </span>
                <span className="font-mono text-xs text-slate-400">{ev.id}</span>
              </div>
              <div className="mt-3 grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
                {Object.entries(ev.metrics).map(([k, v]) => (
                  <div key={k} className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5">
                    <div className="text-[10px] text-slate-400">{k}</div>
                    <div className="mt-0.5 font-mono text-xs font-semibold text-emerald-300">
                      {String(v)}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
          {!evalsQuery.isLoading && (evalsQuery.data?.length ?? 0) === 0 && (
            <div className="rounded-xl border border-slate-800 bg-[#0d1526] p-6 text-xs text-slate-400">
              No benchmark runs executed yet. Click &ldquo;Run Full Benchmark&rdquo; above to
              compute metrics across all scenarios.
            </div>
          )}
        </div>
      </section>
    </AppShell>
  );
}
