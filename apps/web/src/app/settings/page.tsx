"use client";

import { useQuery } from "@tanstack/react-query";
import { ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { aegisApi } from "@/lib/api";
import { formatEnvironmentLabel, formatModelLabel, formatProviderLabel } from "@/lib/format";

export default function SettingsPage() {
  const settingsQuery = useQuery({
    queryKey: ["settings-status"],
    queryFn: aegisApi.getSettingsStatus,
  });

  const cfg = settingsQuery.data;

  return (
    <AppShell>
      <div className="border-b border-[#222631] pb-5">
        <h1 className="text-xl font-bold tracking-tight text-white">Policy & Runtime Posture</h1>
        <p className="mt-1 text-xs text-zinc-400">
          Read-only safety configuration, bounded graph limits, and sandbox isolation controls
        </p>
      </div>

      {cfg && (
        <div className="mt-6 grid gap-6 md:grid-cols-2">
          <div className="rounded-lg border border-[#232733] bg-[#111318] p-5 text-xs">
            <div className="flex items-center gap-2 font-semibold text-white">
              <ShieldCheck className="h-4 w-4 text-emerald-400" />
              Execution & Sandbox Guardrails
            </div>
            <dl className="mt-4 space-y-2.5">
              <div className="flex justify-between border-b border-[#232733] pb-2">
                <dt className="text-zinc-400">Active Environment</dt>
                <dd className="font-mono text-emerald-400">
                  {formatEnvironmentLabel(cfg.app_env)}
                </dd>
              </div>
              <div className="flex justify-between border-b border-[#232733] pb-2">
                <dt className="text-zinc-400">Production Execution Enabled</dt>
                <dd className="font-mono text-emerald-400">
                  {String(cfg.production_execution_enabled)}
                </dd>
              </div>
              <div className="flex justify-between border-b border-[#232733] pb-2">
                <dt className="text-zinc-400">Sandbox Mode</dt>
                <dd className="font-mono text-indigo-400">{cfg.sandbox_mode}</dd>
              </div>
              <div className="flex justify-between border-b border-[#232733] pb-2">
                <dt className="text-zinc-400">Sandbox Network Enabled</dt>
                <dd className="font-mono text-emerald-400">
                  {String(cfg.sandbox_network_enabled)}
                </dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-zinc-400">Coordination Backend</dt>
                <dd className="font-mono text-zinc-200">{cfg.coordination_backend}</dd>
              </div>
            </dl>
          </div>

          <div className="rounded-lg border border-[#232733] bg-[#111318] p-5 text-xs">
            <div className="font-semibold text-white">Model Router & Bounded Autonomy Limits</div>
            <dl className="mt-4 space-y-2.5">
              <div className="flex justify-between border-b border-[#232733] pb-2">
                <dt className="text-zinc-400">Reasoning Engine / Profile</dt>
                <dd className="font-mono text-indigo-400">
                  {formatProviderLabel(cfg.model.provider)} / {formatModelLabel(cfg.model.model)}
                </dd>
              </div>
              <div className="flex justify-between border-b border-[#232733] pb-2">
                <dt className="text-zinc-400">Embedding Engine</dt>
                <dd className="font-mono text-indigo-400">
                  {formatProviderLabel(cfg.embedding_provider)}
                </dd>
              </div>
              {Object.entries(cfg.limits).map(([k, v]) => (
                <div key={k} className="flex justify-between border-b border-[#232733] pb-2">
                  <dt className="text-zinc-400">{k}</dt>
                  <dd className="font-mono text-zinc-200 tabular-nums">{v}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      )}
    </AppShell>
  );
}
