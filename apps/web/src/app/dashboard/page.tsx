"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Play, RotateCcw, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/AppShell";
import { aegisApi } from "@/lib/api";

export default function DashboardPage() {
  const router = useRouter();
  const qc = useQueryClient();

  const analytics = useQuery({
    queryKey: ["analytics"],
    queryFn: aegisApi.getAnalyticsOverview,
  });
  const incidents = useQuery({
    queryKey: ["incidents", "recent"],
    queryFn: () => aegisApi.listIncidents(),
  });
  const scenarios = useQuery({
    queryKey: ["scenarios"],
    queryFn: aegisApi.getScenarios,
  });

  const launchMutation = useMutation({
    mutationFn: (scenarioId: string) => aegisApi.runScenario(scenarioId),
    onSuccess: (inc) => {
      void qc.invalidateQueries({ queryKey: ["incidents"] });
      void qc.invalidateQueries({ queryKey: ["analytics"] });
      router.push(`/incidents/${inc.id}`);
    },
  });

  const resetMutation = useMutation({
    mutationFn: aegisApi.resetDemo,
    onSuccess: () => {
      void qc.invalidateQueries();
    },
  });

  return (
    <AppShell>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Operations Overview</h1>
          <p className="mt-1 text-xs text-slate-400">
            Live state from FastAPI + SQLAlchemy + LangGraph checkpointer (simulated topology)
          </p>
        </div>
        <button
          onClick={() => resetMutation.mutate()}
          disabled={resetMutation.isPending}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800 disabled:opacity-50"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          {resetMutation.isPending ? "Resetting..." : "Reset Demo State"}
        </button>
      </div>

      {analytics.isError && (
        <div className="mt-4 rounded-xl border border-rose-500/30 bg-rose-500/10 p-4 text-xs text-rose-200">
          Failed to reach backend API: {(analytics.error as Error).message}. Start the API server on
          port 8000 to view live telemetry.
        </div>
      )}

      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-800 bg-[#0d1526] p-4">
          <div className="text-xs text-slate-400">Total Incidents</div>
          <div className="mt-1 text-2xl font-bold text-white">
            {analytics.data?.total_incidents ?? "—"}
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0d1526] p-4">
          <div className="text-xs text-slate-400">Simulated Recovery Rate</div>
          <div className="mt-1 text-2xl font-bold text-emerald-300">
            {analytics.data?.recovery_rate != null
              ? `${Math.round(analytics.data.recovery_rate * 100)}%`
              : "No runs yet"}
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0d1526] p-4">
          <div className="text-xs text-slate-400">Healthy Simulated Services</div>
          <div className="mt-1 text-2xl font-bold text-sky-300">
            {analytics.data
              ? `${analytics.data.healthy_services} / ${analytics.data.total_services}`
              : "—"}
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0d1526] p-4">
          <div className="text-xs text-slate-400">Sandbox Verified Fixes</div>
          <div className="mt-1 text-2xl font-bold text-white">
            {analytics.data
              ? `${analytics.data.verification_stats.verified_passes} / ${analytics.data.verification_stats.total_runs}`
              : "—"}
          </div>
        </div>
      </div>

      <section className="mt-8">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Launch Repeatable Incident Scenario
          </h2>
          <Link href="/replay" className="text-xs text-sky-400 hover:underline">
            Open Replay Lab & Benchmark →
          </Link>
        </div>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {(scenarios.data ?? []).map((scen) => (
            <div
              key={scen.id}
              className="flex flex-col justify-between rounded-xl border border-slate-800 bg-[#0d1526] p-4"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] font-medium text-sky-300">
                    {scen.service_name}
                  </span>
                  <span className="rounded bg-rose-500/15 px-2 py-0.5 text-[10px] uppercase text-rose-300">
                    {scen.severity}
                  </span>
                </div>
                <h3 className="mt-2 text-xs font-semibold text-white">{scen.title}</h3>
                <p className="mt-1 line-clamp-2 text-[11px] text-slate-400">{scen.description}</p>
              </div>
              <button
                onClick={() => launchMutation.mutate(scen.id)}
                disabled={launchMutation.isPending}
                className="mt-3 inline-flex items-center justify-center gap-1.5 rounded-lg bg-sky-500/15 px-3 py-1.5 text-xs font-medium text-sky-300 ring-1 ring-sky-500/30 hover:bg-sky-500/25 disabled:opacity-50"
              >
                <Play className="h-3 w-3" />
                Run Scenario
              </button>
            </div>
          ))}
        </div>
      </section>

      <section className="mt-8">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
            Recent Incidents
          </h2>
          <Link href="/incidents" className="text-xs text-sky-400 hover:underline">
            View all incidents →
          </Link>
        </div>
        <div className="mt-3 overflow-hidden rounded-xl border border-slate-800 bg-[#0d1526]">
          {incidents.isLoading ? (
            <div className="p-6 text-xs text-slate-400">Loading incidents...</div>
          ) : (incidents.data?.items.length ?? 0) === 0 ? (
            <div className="p-6 text-center text-xs text-slate-400">
              No incidents recorded yet. Launch a scenario above to start an evidence-driven
              investigation.
            </div>
          ) : (
            <div className="divide-y divide-slate-800">
              {incidents.data?.items.slice(0, 8).map((inc) => (
                <Link
                  key={inc.id}
                  href={`/incidents/${inc.id}`}
                  className="flex items-center justify-between gap-4 px-4 py-3 transition hover:bg-slate-800/40"
                >
                  <div className="flex items-center gap-3">
                    <ShieldAlert className="h-4 w-4 text-amber-400" />
                    <div>
                      <div className="text-xs font-semibold text-white">{inc.title}</div>
                      <div className="mt-0.5 text-[11px] text-slate-400">
                        {inc.service_name} · {inc.id} · occurrences: {inc.occurrence_count}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-[11px] text-slate-200">
                      {inc.status}
                    </span>
                    <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </section>
    </AppShell>
  );
}
