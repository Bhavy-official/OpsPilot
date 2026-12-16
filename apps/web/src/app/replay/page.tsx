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
      void qc.invalidateQueries({ queryKey: ["analytics"] });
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
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#222631] pb-5">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white">
            Incident Replay & Evaluation Lab
          </h1>
          <p className="mt-1 text-xs text-zinc-400">
            Deterministic scenario catalog and automated end-to-end benchmark runner
          </p>
        </div>
        <button
          onClick={() => benchmarkMutation.mutate()}
          disabled={benchmarkMutation.isPending}
          className="inline-flex items-center gap-1.5 rounded-md bg-white px-4 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-zinc-200 disabled:opacity-50"
        >
          <FlaskConical className="h-3.5 w-3.5" />
          {benchmarkMutation.isPending ? "Running 8-Scenario Suite..." : "Run Full Benchmark"}
        </button>
      </div>

      <section className="mt-6 grid gap-4 sm:grid-cols-2">
        {(scenariosQuery.data ?? []).map((scen) => (
          <div key={scen.id} className="rounded-lg border border-[#232733] bg-[#111318] p-4">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="font-mono font-semibold text-indigo-400">{scen.id}</span>
              <span className="rounded border border-zinc-700 bg-zinc-900 px-2 py-0.5 font-mono text-[10px] text-zinc-300">
                {scen.exercises_branch}
              </span>
            </div>
            <h3 className="mt-2 text-sm font-semibold text-white">{scen.title}</h3>
            <p className="mt-1 text-xs leading-relaxed text-zinc-400">{scen.description}</p>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-[#232733] pt-3 text-[11px] text-zinc-400">
              <span>
                RCA target:{" "}
                <code className="text-zinc-200">{scen.expected_root_cause_class}</code>
              </span>
              <button
                onClick={() => runScenarioMutation.mutate(scen.id)}
                disabled={runScenarioMutation.isPending}
                className="inline-flex items-center gap-1.5 rounded-md border border-zinc-700 bg-[#171a21] px-3 py-1.5 text-xs font-medium text-zinc-100 hover:border-indigo-500/60"
              >
                <Play className="h-3 w-3 text-indigo-400" />
                Launch Replay
              </button>
            </div>
          </div>
        ))}
      </section>

      <section className="mt-8">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
          Benchmark Evaluation Runs
        </h2>
        <div className="mt-3 space-y-4">
          {(evalsQuery.data ?? []).map((ev) => (
            <div key={ev.id} className="rounded-lg border border-[#232733] bg-[#111318] p-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-semibold text-white">
                  {ev.run_name} ({ev.dataset_size} scenarios)
                </span>
                <span className="font-mono text-xs text-zinc-500">{ev.id}</span>
              </div>
              <div className="mt-3 grid gap-3 sm:grid-cols-3 lg:grid-cols-4">
                {Object.entries(ev.metrics)
                  .filter(([k]) => k !== "simulated_only")
                  .map(([k, v]) => (
                    <div
                      key={k}
                      className="rounded-md border border-[#232733] bg-[#0a0b0e] p-2.5"
                    >
                      <div className="text-[10px] uppercase tracking-wider text-zinc-500">
                        {k.replace(/_/g, " ")}
                      </div>
                      <div className="mt-0.5 font-mono text-sm font-semibold text-emerald-400 tabular-nums">
                        {String(v)}
                      </div>
                    </div>
                  ))}
              </div>
            </div>
          ))}
        </div>
      </section>
    </AppShell>
  );
}
