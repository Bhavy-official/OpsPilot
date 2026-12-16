"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Search } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { aegisApi } from "@/lib/api";
import { formatStatusLabel } from "@/lib/format";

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
  const [description, setDescription] = useState(
    "Elevated HTTP 500 errors observed on /checkout/quote.",
  );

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
      void qc.invalidateQueries({ queryKey: ["analytics"] });
      router.push(`/incidents/${inc.id}`);
    },
  });

  return (
    <AppShell>
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-[#222631] pb-5">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white">Incident Queue</h1>
          <p className="mt-1 text-xs text-zinc-400">
            Persisted incidents, alert deduplication counters, and active orchestration threads
          </p>
        </div>
        <button
          onClick={() => setShowNew((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-md bg-white px-3.5 py-2 text-xs font-semibold text-zinc-950 transition hover:bg-zinc-200"
        >
          <Plus className="h-3.5 w-3.5" />
          Ingest Alert
        </button>
      </div>

      {showNew && (
        <div className="mt-5 rounded-lg border border-[#232733] bg-[#111318] p-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-300">
            Alert Ingestion Payload
          </h2>
          <div className="mt-3 grid gap-3 sm:grid-cols-3">
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Alert title"
              className="rounded-md border border-zinc-700 bg-[#0a0b0e] px-3 py-2 text-xs text-white"
            />
            <input
              value={service}
              onChange={(e) => setService(e.target.value)}
              placeholder="Service name"
              className="rounded-md border border-zinc-700 bg-[#0a0b0e] px-3 py-2 text-xs text-white"
            />
            <select
              value={newSev}
              onChange={(e) => setNewSev(e.target.value)}
              className="rounded-md border border-zinc-700 bg-[#0a0b0e] px-3 py-2 text-xs text-white"
            >
              <option value="sev1">SEV-1 (Critical)</option>
              <option value="sev2">SEV-2 (High)</option>
              <option value="sev3">SEV-3 (Medium)</option>
              <option value="sev4">SEV-4 (Low)</option>
            </select>
          </div>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            rows={2}
            className="mt-3 w-full rounded-md border border-zinc-700 bg-[#0a0b0e] px-3 py-2 text-xs text-white"
          />
          <div className="mt-3 flex justify-end gap-2">
            <button
              onClick={() => setShowNew(false)}
              className="rounded-md px-3 py-1.5 text-xs text-zinc-400 hover:text-white"
            >
              Cancel
            </button>
            <button
              onClick={() => ingestMutation.mutate()}
              disabled={ingestMutation.isPending}
              className="rounded-md bg-white px-4 py-1.5 text-xs font-semibold text-zinc-950"
            >
              {ingestMutation.isPending ? "Ingesting..." : "Ingest & Start Workflow"}
            </button>
          </div>
        </div>
      )}

      <div className="mt-5 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-zinc-500" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search incident title or description..."
            className="w-full rounded-md border border-[#232733] bg-[#111318] py-2 pl-9 pr-3 text-xs text-white placeholder:text-zinc-500"
          />
        </div>
        <select
          value={severity}
          onChange={(e) => setSeverity(e.target.value)}
          className="rounded-md border border-[#232733] bg-[#111318] px-3 py-2 text-xs text-white"
        >
          <option value="">All severities</option>
          <option value="sev1">SEV-1</option>
          <option value="sev2">SEV-2</option>
          <option value="sev3">SEV-3</option>
          <option value="sev4">SEV-4</option>
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-md border border-[#232733] bg-[#111318] px-3 py-2 text-xs text-white"
        >
          <option value="">All statuses</option>
          <option value="awaiting_diagnosis_approval">Awaiting Diagnosis Approval</option>
          <option value="awaiting_remediation_approval">Awaiting Plan Approval</option>
          <option value="resolved_simulated">Verified Recovered</option>
          <option value="escalated">Escalated</option>
          <option value="rejected">Rejected</option>
        </select>
      </div>

      <div className="mt-4 overflow-hidden rounded-lg border border-[#232733] bg-[#111318]">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-[#232733] bg-[#151820] text-[11px] uppercase tracking-wider text-zinc-400">
            <tr>
              <th className="px-4 py-3">Incident</th>
              <th className="px-4 py-3">Service</th>
              <th className="px-4 py-3">Severity</th>
              <th className="px-4 py-3">State</th>
              <th className="px-4 py-3 text-right">Occurrences</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#232733]">
            {(incidentsQuery.data?.items ?? []).map((inc) => (
              <tr key={inc.id} className="transition hover:bg-[#171a21]">
                <td className="px-4 py-3">
                  <Link
                    href={`/incidents/${inc.id}`}
                    className="font-semibold text-white hover:text-indigo-400"
                  >
                    {inc.title}
                  </Link>
                  <div className="mt-0.5 font-mono text-[11px] text-zinc-500">{inc.id}</div>
                </td>
                <td className="px-4 py-3 font-mono text-zinc-300">{inc.service_name}</td>
                <td className="px-4 py-3 font-mono uppercase text-rose-400">{inc.severity}</td>
                <td className="px-4 py-3">
                  <span className="rounded border border-zinc-700 bg-zinc-800 px-2 py-0.5 text-[11px] text-zinc-200">
                    {formatStatusLabel(inc.status)}
                  </span>
                </td>
                <td className="px-4 py-3 text-right font-mono text-zinc-300 tabular-nums">
                  {inc.occurrence_count}
                </td>
              </tr>
            ))}
            {!incidentsQuery.isLoading && (incidentsQuery.data?.items.length ?? 0) === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-zinc-500">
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
