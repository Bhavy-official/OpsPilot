"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  BarChart3,
  BookOpen,
  FlaskConical,
  Info,
  LayoutDashboard,
  Menu,
  Network,
  Settings,
  ShieldAlert,
  ShieldCheck,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";
import { aegisApi } from "@/lib/api";
import { formatProviderLabel } from "@/lib/format";

const NAV_GROUPS = [
  {
    label: "Operations",
    items: [
      { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
      { href: "/incidents", label: "Incidents", icon: ShieldAlert },
      { href: "/topology", label: "Service Topology", icon: Network },
    ],
  },
  {
    label: "Verification & Memory",
    items: [
      { href: "/replay", label: "Replay Lab", icon: FlaskConical },
      { href: "/knowledge", label: "Knowledge Base", icon: BookOpen },
      { href: "/analytics", label: "Analytics", icon: BarChart3 },
    ],
  },
  {
    label: "Governance",
    items: [
      { href: "/settings", label: "Policy & Runtime", icon: Settings },
      { href: "/about", label: "About & Specs", icon: Info },
    ],
  },
];

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [mobileOpen, setMobileOpen] = useState(false);

  const healthQuery = useQuery({
    queryKey: ["health"],
    queryFn: aegisApi.getHealth,
    refetchInterval: 15000,
  });

  const providerLabel = formatProviderLabel(healthQuery.data?.llm_provider ?? "deterministic-policy-v1");

  const renderNav = () => (
    <div className="flex h-full flex-col justify-between p-4">
      <div>
        <Link href="/" className="flex items-center gap-2.5 px-2 py-1.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-md border border-zinc-700 bg-zinc-900 text-indigo-400">
            <ShieldCheck className="h-4 w-4" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-zinc-100">OpsPilot</div>
            <div className="text-[11px] text-zinc-500">SRE Control Plane</div>
          </div>
        </Link>

        <div className="mt-4 rounded-md border border-zinc-800 bg-zinc-900/60 px-3 py-2">
          <div className="text-[10px] font-medium uppercase tracking-wider text-zinc-500">
            Execution Posture
          </div>
          <div className="mt-0.5 flex items-center gap-1.5 text-xs font-medium text-emerald-400">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            Controlled Sandbox
          </div>
          <div className="mt-0.5 text-[11px] text-zinc-400">
            Hash-bound policy enforced
          </div>
        </div>

        <div className="mt-6 space-y-5">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <div className="px-2 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                {group.label}
              </div>
              <nav className="mt-1.5 space-y-0.5">
                {group.items.map((item) => {
                  const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setMobileOpen(false)}
                      className={`flex items-center gap-2.5 rounded-md px-2.5 py-2 text-[13px] font-medium transition ${
                        active
                          ? "bg-zinc-800/90 text-white shadow-[inset_2px_0_0_0_#6366f1]"
                          : "text-zinc-400 hover:bg-zinc-900 hover:text-zinc-100"
                      }`}
                    >
                      <Icon className={`h-4 w-4 ${active ? "text-indigo-400" : "text-zinc-500"}`} />
                      {item.label}
                    </Link>
                  );
                })}
              </nav>
            </div>
          ))}
        </div>
      </div>

      <div className="rounded-md border border-zinc-800/90 bg-zinc-950/70 p-3 text-xs">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-medium text-zinc-400">Control Engine</span>
          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-400">
            <Activity className="h-3 w-3" />
            Active
          </span>
        </div>
        <div className="mt-1 truncate font-mono text-[11px] text-zinc-500">{providerLabel}</div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-[#0a0b0e] text-zinc-100 lg:flex">
      {/* Desktop Left Sidebar */}
      <aside className="hidden w-60 shrink-0 border-r border-[#222631] bg-[#0f1116] lg:block">
        <div className="sticky top-0 h-screen overflow-y-auto">{renderNav()}</div>
      </aside>

      {/* Mobile Top Bar */}
      <div className="flex items-center justify-between border-b border-[#222631] bg-[#0f1116] px-4 py-3 lg:hidden">
        <Link href="/" className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-indigo-400" />
          <span className="text-sm font-semibold text-white">OpsPilot</span>
        </Link>
        <button
          onClick={() => setMobileOpen((v) => !v)}
          className="rounded-md border border-zinc-800 p-1.5 text-zinc-300"
          aria-label="Toggle navigation"
        >
          {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
        </button>
      </div>

      {mobileOpen && (
        <div className="border-b border-[#222631] bg-[#0f1116] lg:hidden">{renderNav()}</div>
      )}

      {/* Main Content Workspace */}
      <div className="flex-1 min-w-0">
        <div className="border-b border-[#222631] bg-[#0d0f14] px-4 py-2 sm:px-8">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 text-[11px] text-zinc-400">
            <span>
              Environment: <strong className="font-medium text-zinc-200">Controlled Staging Sandbox</strong> · Production mutation locked
            </span>
            <span className="font-mono text-zinc-500">v0.1.0 · LangGraph Checkpointer</span>
          </div>
        </div>
        <main className="mx-auto max-w-6xl px-4 py-6 sm:px-8 sm:py-8">{children}</main>
      </div>
    </div>
  );
}
