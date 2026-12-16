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
      <div className="border-b border-[#222631] pb-5">
        <h1 className="text-xl font-bold tracking-tight text-white">
          Verified Knowledge & Hybrid RAG
        </h1>
        <p className="mt-1 text-xs text-zinc-400">
          Keyword + vector Reciprocal Rank Fusion with strict isolation between trusted runbooks and
          unverified notes
        </p>
      </div>

      <section className="mt-6 rounded-lg border border-[#232733] bg-[#111318] p-5">
        <h2 className="text-sm font-semibold text-white">Hybrid Retrieval Query</h2>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[240px]">
            <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-zinc-500" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="w-full rounded-md border border-[#232733] bg-[#0a0b0e] py-2 pl-9 pr-3 text-xs text-white"
            />
          </div>
          <label className="flex items-center gap-2 text-xs text-zinc-300">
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
            className="rounded-md bg-white px-4 py-2 text-xs font-semibold text-zinc-950 hover:bg-zinc-200"
          >
            {searchMutation.isPending ? "Searching..." : "Run Hybrid Search"}
          </button>
        </div>

        {searchMutation.data && (
          <div className="mt-4 space-y-2.5">
            <div className="font-mono text-[11px] text-zinc-400">
              mode={searchMutation.data.mode} · hits={searchMutation.data.hits.length}
            </div>
            {searchMutation.data.hits.map((hit) => (
              <div
                key={hit.chunk_id}
                className="rounded-md border border-[#232733] bg-[#0a0b0e] p-3.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                  <span className="font-semibold text-white">{hit.title}</span>
                  <span className="font-mono text-[11px] text-emerald-400">
                    RRF {hit.rrf_score} (kw:{hit.keyword_rank ?? "—"} vec:{hit.vector_rank ?? "—"})
                  </span>
                </div>
                <div className="mt-1 font-mono text-[11px] text-zinc-500">
                  {hit.source_ref} · trust={hit.trust_status} · v{hit.version}
                </div>
                <p className="mt-2 text-xs text-zinc-300">{hit.excerpt}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <section className="rounded-lg border border-[#232733] bg-[#111318] p-5 lg:col-span-2">
          <div className="flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-indigo-400" />
            <h2 className="text-sm font-semibold text-white">Indexed Knowledge Documents</h2>
          </div>
          <div className="mt-3 space-y-2">
            {(docsQuery.data ?? []).map((doc) => (
              <div
                key={doc.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#232733] bg-[#0a0b0e] px-3.5 py-2.5 text-xs"
              >
                <div>
                  <div className="font-semibold text-white">{doc.title}</div>
                  <div className="mt-0.5 font-mono text-[11px] text-zinc-500">
                    {doc.source_type} · {doc.source_ref} · v{doc.version} ({doc.chunk_count} chunks)
                  </div>
                </div>
                <span
                  className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-mono text-[11px] ${
                    doc.trust_status === "trusted"
                      ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                      : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                  }`}
                >
                  <ShieldCheck className="h-3 w-3" />
                  {doc.trust_status}
                </span>
              </div>
            ))}
          </div>
        </section>

        <section className="rounded-lg border border-[#232733] bg-[#111318] p-5">
          <h2 className="text-sm font-semibold text-white">Ingest Knowledge Document</h2>
          <div className="mt-3 space-y-2.5 text-xs">
            <input
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="Document title"
              className="w-full rounded-md border border-[#232733] bg-[#0a0b0e] px-3 py-2 text-white"
            />
            <input
              value={newRef}
              onChange={(e) => setNewRef(e.target.value)}
              placeholder="Source ref (e.g. runbooks/cache-v1)"
              className="w-full rounded-md border border-[#232733] bg-[#0a0b0e] px-3 py-2 text-white"
            />
            <select
              value={newType}
              onChange={(e) =>
                setNewType(
                  e.target.value as "runbook" | "verified_postmortem" | "unverified_note",
                )
              }
              className="w-full rounded-md border border-[#232733] bg-[#0a0b0e] px-3 py-2 text-white"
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
              className="w-full rounded-md border border-[#232733] bg-[#0a0b0e] px-3 py-2 text-white"
            />
            <button
              onClick={() => createMutation.mutate()}
              disabled={createMutation.isPending || !newTitle || !newContent}
              className="w-full rounded-md bg-white py-2 font-semibold text-zinc-950 disabled:opacity-50"
            >
              {createMutation.isPending ? "Indexing..." : "Ingest Document"}
            </button>
          </div>
        </section>
      </div>
    </AppShell>
  );
}
