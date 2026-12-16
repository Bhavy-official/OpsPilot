"use client";

import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { aegisApi } from "@/lib/api";
import { formatStatusLabel } from "@/lib/format";

export default function AnalyticsPage() {
  const analyticsQuery = useQuery({
    queryKey: ["analytics"],
    queryFn: aegisApi.getAnalyticsOverview,
  });

  const data = analyticsQuery.data;

  return (
    <AppShell>
      <div className="border-b border-[#222631] pb-5">
        <h1 className="text-xl font-bold tracking-tight text-white">
          Analytics & Remediation Effectiveness
        </h1>
        <p className="mt-1 text-xs text-zinc-400">
          Operational metrics computed across persisted incidents, approvals, verifications, and
          evaluations
        </p>
      </div>

      {data && (
        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <div className="rounded-lg border border-[#232733] bg-[#111318] p-5">
            <h2 className="text-sm font-semibold text-white">Incident State Distribution</h2>
            <div className="mt-3 space-y-2 text-xs">
              {Object.entries(data.status_distribution).length === 0 ? (
                <div className="text-zinc-500">No incident records available yet.</div>
              ) : (
                Object.entries(data.status_distribution).map(([k, v]) => (
                  <div
                    key={k}
                    className="flex justify-between rounded border border-[#232733] bg-[#0a0b0e] px-3 py-2"
                  >
                    <span className="text-zinc-300">{formatStatusLabel(k)}</span>
                    <span className="font-mono font-semibold text-indigo-400 tabular-nums">
                      {v}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="rounded-lg border border-[#232733] bg-[#111318] p-5">
            <h2 className="text-sm font-semibold text-white">Governance & Verification</h2>
            <div className="mt-3 space-y-2 text-xs">
              <div className="flex justify-between rounded border border-[#232733] bg-[#0a0b0e] px-3 py-2">
                <span className="text-zinc-300">Total Checkpoint Records</span>
                <span className="font-mono text-white tabular-nums">{data.approval_stats.total}</span>
              </div>
              <div className="flex justify-between rounded border border-[#232733] bg-[#0a0b0e] px-3 py-2">
                <span className="text-zinc-300">Approved / Rejected</span>
                <span className="font-mono text-emerald-400 tabular-nums">
                  {data.approval_stats.approved} / {data.approval_stats.rejected}
                </span>
              </div>
              <div className="flex justify-between rounded border border-[#232733] bg-[#0a0b0e] px-3 py-2">
                <span className="text-zinc-300">Differential Verifications Passed</span>
                <span className="font-mono text-indigo-400 tabular-nums">
                  {data.verification_stats.verified_passes} / {data.verification_stats.total_runs}
                </span>
              </div>
              <div className="flex justify-between rounded border border-[#232733] bg-[#0a0b0e] px-3 py-2">
                <span className="text-zinc-300">Healthy Services</span>
                <span className="font-mono text-emerald-400 tabular-nums">
                  {data.healthy_services} / {data.total_services}
                </span>
              </div>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
