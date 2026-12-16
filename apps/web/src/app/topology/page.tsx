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
      <div className="border-b border-[#222631] pb-5">
        <h1 className="text-xl font-bold tracking-tight text-white">Service Dependency Topology</h1>
        <p className="mt-1 text-xs text-zinc-400">
          Live microservice dependency graph used for blast-radius calculation and structural
          incident correlation
        </p>
      </div>

      <div className="mt-5">
        {topoQuery.data ? (
          <TopologyGraph topology={topoQuery.data} />
        ) : (
          <div className="rounded-lg border border-[#232733] bg-[#111318] p-8 text-xs text-zinc-400">
            Loading dependency topology...
          </div>
        )}
      </div>

      {topoQuery.data && (
        <div className="mt-6 overflow-hidden rounded-lg border border-[#232733] bg-[#111318]">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#232733] bg-[#151820] text-[11px] uppercase tracking-wider text-zinc-400">
              <tr>
                <th className="px-4 py-3">Service</th>
                <th className="px-4 py-3">Owner</th>
                <th className="px-4 py-3">Tier</th>
                <th className="px-4 py-3">Health</th>
                <th className="px-4 py-3">Error Rate</th>
                <th className="px-4 py-3">Latency p95</th>
                <th className="px-4 py-3">Version</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#232733]">
              {topoQuery.data.nodes.map((n) => (
                <tr key={n.id} className="hover:bg-[#171a21]">
                  <td className="px-4 py-3 font-mono font-semibold text-white">{n.id}</td>
                  <td className="px-4 py-3 text-zinc-300">{n.owner_team}</td>
                  <td className="px-4 py-3 font-mono uppercase text-indigo-400">{n.criticality}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded border px-2 py-0.5 font-mono text-[11px] ${
                        n.health_status === "healthy"
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                          : n.health_status === "degraded"
                            ? "border-amber-500/30 bg-amber-500/10 text-amber-300"
                            : "border-rose-500/30 bg-rose-500/10 text-rose-300"
                      }`}
                    >
                      {n.health_status}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-mono text-zinc-200 tabular-nums">
                    {(n.error_rate * 100).toFixed(2)}%
                  </td>
                  <td className="px-4 py-3 font-mono text-zinc-200 tabular-nums">
                    {n.latency_p95_ms.toFixed(1)} ms
                  </td>
                  <td className="px-4 py-3 font-mono text-zinc-400">{n.current_version}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  );
}
