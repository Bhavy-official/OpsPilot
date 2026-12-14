"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { aegisApi } from "@/lib/api";

export default function IncidentsPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [severity, setSeverity] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [showNew, setShowNew] = useState(false);

  const [title, setTitle] = useState("Checkout 5xx spike after release");
  const [service, setService] = useState("checkout-service");
  const [newSev, setNewSev] = useState("sev1");
  const [description, setDescription] = useState("Elevated HTTP 500 errors observed on /checkout/quote.");

  const incidentsQuery = useQuery({
    queryKey: ["incidents", search, severity, statusFilter],
    queryFn: () =>
      aegisApi.listIncidents({
        search: search || undefined,
        severity: severity || undefined,
        status: statusFilter || undefined,
      }),
  });

  const ingestMutation = useMutation({
    mutationFn: () =>
      aegisApi.ingestIncident({
        title,
        description,
        severity: newSev,
        service_name: service,
      }),
    onSuccess: (inc) => {
      void qc.invalidateQueries({ queryKey: ["incidents"] });
      router.push(`/incidents/${inc.id}`);
    },
  });

  return (
    <AppShell>
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Incidents</h1>
          <p className="mt-1 text-xs text-slate-400">
            Persisted incidents, deduplicated alerts, and active LangGraph threads
          </p>
        </div>
        <button
          onClick={() => setShowNew((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
        >
          <Plus className="h-3.5 w-3.5" />
          Ingest Simulated Alert
        </button>
      </div>

      {showNew && (
        <div className="mt-4 rounded-xl border border-slate-800 bg-[#0d1526] p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            New Simulated Alert Payload
          </h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Alert title"
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            />
            <input
              value={service}
              onChange={(e) => setService(e.target.value)}
              placeholder="Service name"
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            />
            <select
              value={newSev}
              onChange={(e) => setNewSev(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
            >
              <option value="sev1">sev1</option>
              <option value="sev2">sev2</option>
              <option value="sev3">sev3</option>
              <option value="sev4">sev4</option>
            </select>
          </div>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={2}
            className="mt-3 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-white"
          />
          <div className="mt-3 flex justify-end gap-2">
            <button
              onClick={() => setShowNew(false)}
              className="rounded-lg px-3 py-1.5 text-xs text-slate-400 hover:text-white"
            >
              Cancel
            </button>
            <button
              onClick={() => ingestMutation.mutate()}
              disabled={ingestMutation.isPending}
              className="rounded-lg bg-sky-500 px-4 py-1.5 text-xs font-semibold text-slate-950"
            >
              {ingestMutation.isPending ? "Ingesting..." : "Ingest & Start Graph"}
            </button>
          </div>
        </div>
      )}

      <div className="mt-5 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search incident title or description..."
            className="w-full rounded-lg border border-slate-800 bg-[#0d1526] py-2 pl-9 pr-3 text-xs text-white"
          />
        </div>
        <select
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
          className="rounded-lg border border-slate-800 bg-[#0d1526] px-3 py-2 text-xs text-white"
        >
          <option value="">All severities</option>
          <option value="sev1">sev1</option>
          <option value="sev2">sev2</option>
          <option value="sev3">sev3</option>
          <option value="sev4">sev4</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-800 bg-[#0d1526] px-3 py-2 text-xs text-white"
        >
          <option value="">All statuses</option>
          <option value="awaiting_diagnosis_approval">awaiting_diagnosis_approval</option>
          <option value="awaiting_remediation_approval">awaiting_remediation_approval</option>
          <option value="resolved_simulated">resolved_simulated</option>
          <option value="escalated">escalated</option>
          <option value="rejected">rejected</option>
        </select>
      </div>

      <div className="mt-4 overflow-hidden rounded-xl border border-slate-800 bg-[#0d1526]">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 bg-slate-900/50 text-[11px] uppercase text-slate-400">
            <tr>
              <th className="px-4 py-3">Incident</th>
              <th className="px-4 py-3">Service</th>
              <th className="px-4 py-3">Severity</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Occurrences</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/80">
            {(incidentsQuery.data?.items ?? []).map((inc) => (
              <tr key={inc.id} className="hover:bg-slate-800/30">
                <td className="px-4 py-3">
                  <Link href={`/incidents/${inc.id}`} className="font-semibold text-sky-300 hover:underline">
                    {inc.title}
                  </Link>
                  <div className="text-[11px] text-slate-400">{inc.id}</div>
                </td>
                <td className="px-4 py-3 text-slate-200">{inc.service_name}</td>
                <td className="px-4 py-3 uppercase text-rose-300">{inc.severity}</td>
                <td className="px-4 py-3">
                  <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-[11px] text-slate-200">
                    {inc.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-slate-300">{inc.occurrence_count}</td>
              </tr>
            ))}
            {!incidentsQuery.isLoading && (incidentsQuery.data?.items.length ?? 0) === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-slate-400">
                  No matching incidents found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}
