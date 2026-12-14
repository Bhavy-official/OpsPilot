"use client";

import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { aegisApi } from "@/lib/api";

export default function AnalyticsPage() {
  const analyticsQuery = useQuery({
    queryKey: ["analytics"],
    queryFn: aegisApi.getAnalyticsOverview,
  });

  const data = analyticsQuery.data;

  return (
    <AppShell>
      <div>
        <h1 className="text-2xl font-bold text-white">Analytics & Remediation Effectiveness</h1>
        <p className="mt-1 text-xs text-slate-400">
          Metrics computed strictly from persisted incident, approval, verification, and replay runs
        </p>
      </div>

      {analyticsQuery.isLoading ? (
        <div className="mt-6 text-xs text-slate-400">Loading analytics...</div>
      ) : data ? (
        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <div className="rounded-xl border border-slate-800 bg-[#0d1526] p-5">
            <h2 className="text-sm font-semibold text-white">Incident Status Distribution</h2>
            <div className="mt-3 space-y-2 text-xs">
              {Object.entries(data.status_distribution).length === 0 ? (
                <div className="text-slate-400">No incident runs yet.</div>
              ) : (
                Object.entries(data.status_distribution).map(([k, v]) => (
                  <div key={k} className="flex justify-between rounded bg-slate-950/70 px-3 py-2">
                    <span className="text-slate-300">{k}</span>
                    <span className="font-mono font-semibold text-sky-300">{v}</span>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-[#0d1526] p-5">
            <h2 className="text-sm font-semibold text-white">Human Approval & Verification</h2>
            <div className="mt-3 space-y-2 text-xs">
              <div className="flex justify-between rounded bg-slate-950/70 px-3 py-2">
                <span className="text-slate-300">Total Approvals</span>
                <span className="font-mono text-white">{data.approval_stats.total}</span>
              </div>
              <div className="flex justify-between rounded bg-slate-950/70 px-3 py-2">
                <span className="text-slate-300">Approved / Rejected</span>
                <span className="font-mono text-emerald-300">
                  {data.approval_stats.approved} / {data.approval_stats.rejected}
                </span>
              </div>
              <div className="flex justify-between rounded bg-slate-950/70 px-3 py-2">
                <span className="text-slate-300">Differential Verifications Passed</span>
                <span className="font-mono text-sky-300">
                  {data.verification_stats.verified_passes} / {data.verification_stats.total_runs}
                </span>
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </AppShell>
  );
}
