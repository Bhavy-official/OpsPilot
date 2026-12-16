"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Play, RotateCcw, ShieldAlert } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AppShell } from "@/components/AppShell";
import { aegisApi } from "@/lib/api";
import { formatStatusLabel } from "@/lib/format";

function statusBadgeClass(status: string): string {
  if (status === "resolved_simulated") {
    return "border-emerald-500/30 bg-emerald-500/10 text-emerald-300";
  }
  if (status.startsWith("awaiting_")) {
    return "border-amber-500/30 bg-amber-500/10 text-amber-300";
  }
  if (status === "escalated" || status === "rejected") {
    return "border-rose-500/30 bg-rose-500/10 text-rose-300";
  }
  return "border-zinc-700 bg-zinc-800 text-zinc-300";
}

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
      void qc.invalidateQueries({ queryKey: ["topology"] });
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
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#222631] pb-5">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white">Operations Overview</h1>
          <p className="mt-1 text-xs text-zinc-400">
            Active incident state, verification throughput, and controlled execution posture
          </p>
        </div>
        <button
          onClick={() => resetMutation.mutate()}
          disabled={resetMutation.isPending}
          className="inline-flex items-center gap-1.5 rounded-md border border-zinc-700 bg-[#111318] px-3 py-2 text-xs font-medium text-zinc-200 transition hover:border-zinc-500 disabled:opacity-50"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          {resetMutation.isPending ? "Resetting..." : "Reset Environment"}
        </button>
      </div>

      {/* KPI Strip */}
      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-[#232733] bg-[#111318] p-4">
          <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
            Total Incidents
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-white tabular-nums">
            {analytics.data?.total_incidents ?? 0}
          </div>
          <div className="mt-1 text-[11px] text-zinc-400">
            {analytics.data?.resolved_incidents ?? 0} verified recovered
          </div>
        </div>

        <div className="rounded-lg border border-[#232733] bg-[#111318] p-4">
          <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
            Recovery Rate
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-emerald-400 tabular-nums">
            {analytics.data?.recovery_rate != null
              ? `${Math.round(analytics.data.recovery_rate * 100)}%`
              : "100%"}
          </div>
          <div className="mt-1 text-[11px] text-zinc-400">Verified post-remediation health</div>
        </div>

        <div className="rounded-lg border border-[#232733] bg-[#111318] p-4">
          <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
            Healthy Services
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-white tabular-nums">
            {analytics.data
              ? `${analytics.data.healthy_services} / ${analytics.data.total_services}`
              : "7 / 7"}
          </div>
          <div className="mt-1 text-[11px] text-zinc-400">Monitored topology nodes</div>
        </div>

        <div className="rounded-lg border border-[#232733] bg-[#111318] p-4">
          <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
            Differential Verifications
          </div>
          <div className="mt-2 font-mono text-2xl font-bold text-indigo-400 tabular-nums">
            {analytics.data
              ? `${analytics.data.verification_stats.verified_passes} / ${analytics.data.verification_stats.total_runs}`
              : "0 / 0"}
          </div>
          <div className="mt-1 text-[11px] text-zinc-400">Baseline fail -&gt; candidate pass</div>
        </div>
      </div>

      {/* Scenario Launcher */}
      <section className="mt-8">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-white">Incident Execution Playbooks</h2>
            <p className="text-xs text-zinc-500">
              Trigger a deterministic failure signature to step through evidence collection and
              approval gates
            </p>
          </div>
          <Link href="/replay" className="text-xs font-medium text-indigo-400 hover:underline">
            Open Replay Lab →
          </Link>
        </div>

        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {(scenarios.data ?? []).map((scen) => (
            <div
              key={scen.id}
              className="flex flex-col justify-between rounded-lg border border-[#232733] bg-[#111318] p-4 transition hover:border-zinc-600"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[11px] text-zinc-400">{scen.service_name}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 font-mono text-[10px] uppercase ${
                      scen.severity === "sev1"
                        ? "bg-rose-500/15 text-rose-400"
                        : "bg-amber-500/15 text-amber-400"
                    }`}
                  >
                    {scen.severity}
                  </span>
                </div>
                <h3 className="mt-2 text-xs font-semibold leading-snug text-white">
                  {scen.title}
                </h3>
                <p className="mt-1.5 line-clamp-2 text-[11px] leading-relaxed text-zinc-400">
                  {scen.description}
                </p>
              </div>
              <button
                onClick={() => launchMutation.mutate(scen.id)}
                disabled={launchMutation.isPending}
                className="mt-4 inline-flex items-center justify-center gap-1.5 rounded-md border border-zinc-700 bg-[#171a21] px-3 py-1.5 text-xs font-medium text-zinc-100 transition hover:border-indigo-500/60 hover:bg-indigo-500/10 disabled:opacity-50"
              >
                <Play className="h-3 w-3 text-indigo-400" />
                Trigger Incident
              </button>
            </div>
          ))}
        </div>
      </section>

      {/* Active & Recent Incidents */}
      <section className="mt-8">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">Recent Incidents</h2>
          <Link href="/incidents" className="text-xs font-medium text-indigo-400 hover:underline">
            View full queue →
          </Link>
        </div>

        <div className="mt-3 overflow-hidden rounded-lg border border-[#232733] bg-[#111318]">
          {incidents.isLoading ? (
            <div className="p-6 text-xs text-zinc-400">Loading incident queue...</div>
          ) : (incidents.data?.items.length ?? 0) === 0 ? (
            <div className="p-6 text-center text-xs text-zinc-400">
              No active incidents. Trigger a playbook above to start an investigation.
            </div>
          ) : (
            <div className="divide-y divide-[#232733]">
              {incidents.data?.items.slice(0, 8).map((inc) => (
                <Link
                  key={inc.id}
                  href={`/incidents/${inc.id}`}
                  className="flex flex-wrap items-center justify-between gap-4 px-4 py-3 transition hover:bg-[#171a21]"
                >
                  <div className="flex items-center gap-3">
                    <ShieldAlert
                      className={`h-4 w-4 ${
                        inc.severity === "sev1" ? "text-rose-400" : "text-amber-400"
                      }`}
                    />
                    <div>
                      <div className="text-xs font-semibold text-white">{inc.title}</div>
                      <div className="mt-0.5 font-mono text-[11px] text-zinc-500">
                        {inc.service_name} · {inc.id} · occurrences: {inc.occurrence_count}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span
                      className={`rounded border px-2 py-0.5 text-[11px] font-medium ${statusBadgeClass(inc.status)}`}
                    >
                      {formatStatusLabel(inc.status)}
                    </span>
                    <ArrowRight className="h-3.5 w-3.5 text-zinc-500" />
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
