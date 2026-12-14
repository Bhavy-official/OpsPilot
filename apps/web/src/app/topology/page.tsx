"use client";

import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { TopologyGraph } from "@/components/TopologyGraph";
import { aegisApi } from "@/lib/api";

export default function TopologyPage() {
  const topoQuery = useQuery({
    queryKey: ["topology"],
    queryFn: aegisApi.getTopology,
    refetchInterval: 8000,
  });

  return (
    <AppShell>
      <div>
        <h1 className="text-2xl font-bold text-white">Service Dependency Topology</h1>
        <p className="mt-1 text-xs text-slate-400">
          Simulated microservice dependency graph used for blast-radius & cross-service correlation
        </p>
      </div>

      <div className="mt-5">
        {topoQuery.isLoading ? (
          <div className="rounded-xl border border-slate-800 bg-[#0d1526] p-8 text-xs text-slate-400">
            Loading simulated topology...
          </div>
        ) : topoQuery.data ? (
          <TopologyGraph topology={topoQuery.data} />
        ) : (
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-6 text-xs text-rose-200">
            Unable to load topology from backend.
          </div>
        )}
      </div>

      {topoQuery.data && (
        <div className="mt-6 overflow-hidden rounded-xl border border-slate-800 bg-[#0d1526]">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 bg-slate-900/60 text-[11px] uppercase text-slate-400">
              <tr>
                <th className="px-4 py-3">Service</th>
                <th className="px-4 py-3">Owner</th>
                <th className="px-4 py-3">Criticality</th>
                <th className="px-4 py-3">Health</th>
                <th className="px-4 py-3">Error Rate</th>
                <th className="px-4 py-3">Latency p95</th>
                <th className="px-4 py-3">Version</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {topoQuery.data.nodes.map((n) => (
                <tr key={n.id}>
                  <td className="px-4 py-3 font-semibold text-white">{n.id}</td>
                  <td className="px-4 py-3 text-slate-300">{n.owner_team}</td>
                  <td className="px-4 py-3 uppercase text-sky-300">{n.criticality}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] ${
                        n.health_status === "healthy"
                          ? "bg-emerald-500/15 text-emerald-300"
                          : n.health_status === "degraded"
                            ? "bg-amber-500/15 text-amber-300"
                            : "bg-rose-500/15 text-rose-300"
                      }`}
                    >
                      {n.health_status}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-200">
                    {(n.error_rate * 100).toFixed(2)}%
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-200">
                    {n.latency_p95_ms.toFixed(1)} ms
                  </td>
                  <td className="px-4 py-3 font-mono text-slate-400">{n.current_version}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  );
}
