"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Search, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { aegisApi } from "@/lib/api";

export default function KnowledgePage() {
  const qc = useQueryClient();
  const [query, setQuery] = useState("checkout pricing division zero");
  const [includeUntrusted, setIncludeUntrusted] = useState(false);

  const [newTitle, setNewTitle] = useState("");
  const [newRef, setNewRef] = useState("");
  const [newType, setNewType] = useState<"runbook" | "verified_postmortem" | "unverified_note">(
    "unverified_note",
  );
  const [newContent, setNewContent] = useState("");

  const docsQuery = useQuery({
    queryKey: ["knowledge"],
    queryFn: aegisApi.listKnowledge,
  });

  const searchMutation = useMutation({
    mutationFn: () =>
      aegisApi.searchKnowledge({ query, top_k: 5, include_untrusted: includeUntrusted }),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      aegisApi.createKnowledge({
        title: newTitle,
        source_type: newType,
        source_ref: newRef,
        content: newContent,
        approved_by: newType === "unverified_note" ? undefined : "sre-operator",
      }),
    onSuccess: () => {
      setNewTitle("");
      setNewRef("");
      setNewContent("");
      void qc.invalidateQueries({ queryKey: ["knowledge"] });
    },
  });

  return (
    <AppShell>
      <div>
        <h1 className="text-2xl font-bold text-white">Verified Knowledge & Hybrid RAG</h1>
        <p className="mt-1 text-xs text-slate-400">
          Keyword + vector Reciprocal Rank Fusion with strict isolation between trusted runbooks and
          unverified notes
        </p>
      </div>

      <section className="mt-6 rounded-xl border border-slate-800 bg-[#0d1526] p-5">
        <h2 className="text-sm font-semibold text-white">Hybrid Search Playground</h2>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[240px]">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2 pl-9 pr-3 text-xs text-white"
            />
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={includeUntrusted}
              onChange={(e) => setIncludeUntrusted(e.target.checked)}
            />
            Include untrusted notes
          </label>
          <button
            onClick={() => searchMutation.mutate()}
            disabled={searchMutation.isPending}
            className="rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
          >
            {searchMutation.isPending ? "Searching..." : "Run Hybrid Search"}
          </button>
        </div>

        {searchMutation.data && (
          <div className="mt-4 space-y-2">
            <div className="text-[11px] text-slate-400">
              Mode: <strong className="text-sky-300">{searchMutation.data.mode}</strong> · Hits:{" "}
              {searchMutation.data.hits.length}
            </div>
            {searchMutation.data.hits.map((hit) => (
              <div key={hit.chunk_id} className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="font-semibold text-white">{hit.title}</span>
                  <span className="font-mono text-[11px] text-emerald-300">
                    RRF {hit.rrf_score} (kw:{hit.keyword_rank ?? "—"} vec:{hit.vector_rank ?? "—"})
                  </span>
                </div>
                <div className="mt-1 text-[11px] text-slate-400">
                  {hit.source_ref} · trust: {hit.trust_status} · v{hit.version}
                </div>
                <p className="mt-1.5 text-xs text-slate-300">{hit.excerpt}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <section className="rounded-xl border border-slate-800 bg-[#0d1526] p-5 lg:col-span-2">
          <div className="flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-sky-300" />
            <h2 className="text-sm font-semibold text-white">Indexed Knowledge Documents</h2>
          </div>
          <div className="mt-3 space-y-2">
            {(docsQuery.data ?? []).map((doc) => (
              <div
                key={doc.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2.5 text-xs"
              >
                <div>
                  <div className="font-semibold text-white">{doc.title}</div>
                  <div className="text-[11px] text-slate-400">
                    {doc.source_type} · {doc.source_ref} · v{doc.version} ({doc.chunk_count} chunks)
                  </div>
                </div>
                <span
                  className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                    doc.trust_status === "trusted"
                      ? "bg-emerald-500/15 text-emerald-300"
                      : "bg-amber-500/15 text-amber-300"
                  }`}
                >
                  <ShieldCheck className="h-3 w-3" />
                  {doc.trust_status}
                </span>
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-xl border border-slate-800 bg-[#0d1526] p-5">
          <h2 className="text-sm font-semibold text-white">Ingest Knowledge Document</h2>
          <div className="mt-3 space-y-2.5 text-xs">
            <input
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="Document title"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white"
            />
            <input
              value={newRef}
              onChange={(e) => setNewRef(e.target.value)}
              placeholder="Source reference (e.g. runbooks/cache-v1)"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white"
            />
            <select
              value={newType}
              onChange={(e) =>
                setNewType(
                  e.target.value as "runbook" | "verified_postmortem" | "unverified_note",
                )
              }
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white"
            >
              <option value="unverified_note">unverified_note (kept untrusted)</option>
              <option value="runbook">runbook (trusted)</option>
              <option value="verified_postmortem">verified_postmortem (trusted)</option>
            </select>
            <textarea
              value={newContent}
              onChange={(e) => setNewContent(e.target.value)}
              rows={4}
              placeholder="Runbook or incident note content..."
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white"
            />
            <button
              onClick={() => createMutation.mutate()}
              disabled={createMutation.isPending || !newTitle || !newContent}
              className="w-full rounded-lg bg-sky-500 py-2 font-semibold text-slate-950 disabled:opacity-50"
            >
              {createMutation.isPending ? "Indexing..." : "Ingest Document"}
            </button>
          </div>
        </section>
      </div>
    </AppShell>
  );
}
