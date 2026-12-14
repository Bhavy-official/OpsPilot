"use client";

import { useQuery } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { aegisApi } from "@/lib/api";

export default function SettingsPage() {
  const settingsQuery = useQuery({
    queryKey: ["settings-status"],
    queryFn: aegisApi.getSettingsStatus,
  });

  const cfg = settingsQuery.data;

  return (
    <AppShell>
      <div>
        <h1 className="text-2xl font-bold text-white">Safety & Configuration Status</h1>
        <p className="mt-1 text-xs text-slate-400">
          Read-only runtime safety posture, bounded loop limits, and provider status (secrets are
          never exposed)
        </p>
      </div>

      {cfg && (
        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <div className="rounded-xl border border-slate-800 bg-[#0d1526] p-5 text-xs">
            <div className="flex items-center gap-2 font-semibold text-white">
              <ShieldCheck className="h-4 w-4 text-emerald-400" />
              Execution & Sandbox Guardrails
            </div>
            <dl className="mt-4 space-y-2">
              <div className="flex justify-between border-b border-slate-800/80 pb-2">
                <dt className="text-slate-400">Demo Mode</dt>
                <dd className="font-mono text-emerald-300">{String(cfg.demo_mode)}</dd>
              </div>
              <div className="flex justify-between border-b border-slate-800/80 pb-2">
                <dt className="text-slate-400">Production Execution Enabled</dt>
                <dd className="font-mono text-emerald-300">
                  {String(cfg.production_execution_enabled)}
                </dd>
              </div>
              <div className="flex justify-between border-b border-slate-800/80 pb-2">
                <dt className="text-slate-400">Sandbox Mode</dt>
                <dd className="font-mono text-sky-300">{cfg.sandbox_mode}</dd>
              </div>
              <div className="flex justify-between border-b border-slate-800/80 pb-2">
                <dt className="text-slate-400">Sandbox Network Enabled</dt>
                <dd className="font-mono text-emerald-300">
                  {String(cfg.sandbox_network_enabled)}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-400">Coordination Backend</dt>
                <dd className="font-mono text-slate-200">{cfg.coordination_backend}</dd>
              </div>
            </dl>
          </div>

          <div className="rounded-xl border border-slate-800 bg-[#0d1526] p-5 text-xs">
            <div className="font-semibold text-white">Model Providers & Bounded Graph Limits</div>
            <dl className="mt-4 space-y-2">
              <div className="flex justify-between border-b border-slate-800/80 pb-2">
                <dt className="text-slate-400">LLM Provider / Model</dt>
                <dd className="font-mono text-sky-300">
                  {cfg.model.provider} / {cfg.model.model}
                </dd>
              </div>
              <div className="flex justify-between border-b border-slate-800/80 pb-2">
                <dt className="text-slate-400">Embedding Provider</dt>
                <dd className="font-mono text-sky-300">{cfg.embedding_provider}</dd>
              </div>
              {Object.entries(cfg.limits).map(([k, v]) => (
                <div key={k} className="flex justify-between border-b border-slate-800/80 pb-2">
                  <dt className="text-slate-400">{k}</dt>
                  <dd className="font-mono text-slate-200">{v}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      )}
    </AppShell>
  );
}
