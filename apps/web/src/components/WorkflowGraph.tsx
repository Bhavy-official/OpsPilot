"use client";

import {
  Background,
  Controls,
  MarkerType,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import type { IncidentEventItem } from "@/lib/types";

const GRAPH_STEPS: Array<{ id: string; label: string; x: number; y: number }> = [
  { id: "ingest_and_dedupe", label: "Ingest & Dedupe", x: 20, y: 80 },
  { id: "triage", label: "Triage Agent", x: 190, y: 80 },
  { id: "parallel_investigations", label: "Parallel Investigators", x: 360, y: 80 },
  { id: "correlate_context", label: "Topology & Correlation", x: 550, y: 80 },
  { id: "synthesize_rca", label: "RCA Synthesizer", x: 740, y: 80 },
  { id: "critic_review", label: "Critic Review", x: 920, y: 80 },
  { id: "diagnosis_approval_gate", label: "Diagnosis Approval", x: 920, y: 210 },
  { id: "plan_remediation", label: "Planner + Risk + Policy", x: 710, y: 210 },
  { id: "remediation_approval_gate", label: "Plan Approval", x: 500, y: 210 },
  { id: "execute_remediation", label: "Sandbox & Sim Exec", x: 290, y: 210 },
  { id: "verify_recovery", label: "Verify Recovery", x: 110, y: 210 },
  { id: "write_postmortem", label: "Scribe Postmortem", x: 110, y: 330 },
];

const GRAPH_EDGES: Array<[string, string]> = [
  ["ingest_and_dedupe", "triage"],
  ["triage", "parallel_investigations"],
  ["parallel_investigations", "correlate_context"],
  ["correlate_context", "synthesize_rca"],
  ["synthesize_rca", "critic_review"],
  ["critic_review", "diagnosis_approval_gate"],
  ["diagnosis_approval_gate", "plan_remediation"],
  ["plan_remediation", "remediation_approval_gate"],
  ["remediation_approval_gate", "execute_remediation"],
  ["execute_remediation", "verify_recovery"],
  ["verify_recovery", "write_postmortem"],
];

function statusStyle(status: string): { border: string; bg: string; text: string } {
  switch (status) {
    case "succeeded":
      return { border: "#34d399", bg: "#062c22", text: "#a7f3d0" };
    case "awaiting_approval":
      return { border: "#fbbf24", bg: "#332206", text: "#fde68a" };
    case "failed":
      return { border: "#f87171", bg: "#350c12", text: "#fecaca" };
    case "running":
      return { border: "#38bdf8", bg: "#08253a", text: "#bae6fd" };
    default:
      return { border: "#334155", bg: "#0f172a", text: "#94a3b8" };
  }
}

export function WorkflowGraph({ events }: { events: IncidentEventItem[] }) {
  const latestStatusByNode = new Map<string, string>();
  for (const ev of events) {
    latestStatusByNode.set(ev.node_name, ev.status);
  }

  const nodes: Node[] = GRAPH_STEPS.map((step) => {
    const st = latestStatusByNode.get(step.id) ?? "queued";
    const palette = statusStyle(st);
    return {
      id: step.id,
      position: { x: step.x, y: step.y },
      data: {
        label: (
          <div className="text-center">
            <div className="text-[11px] font-semibold leading-tight">{step.label}</div>
            <div className="mt-1 text-[9px] uppercase tracking-wider opacity-80">{st}</div>
          </div>
        ),
      },
      style: {
        width: 150,
        borderRadius: 10,
        border: `1.5px solid ${palette.border}`,
        background: palette.bg,
        color: palette.text,
        padding: "8px 10px",
      },
    };
  });

  const edges: Edge[] = GRAPH_EDGES.map(([src, dst]) => ({
    id: `${src}-${dst}`,
    source: src,
    target: dst,
    animated: latestStatusByNode.get(src) === "succeeded" && !latestStatusByNode.has(dst),
    style: { stroke: "#475569", strokeWidth: 1.5 },
    markerEnd: { type: MarkerType.ArrowClosed, color: "#64748b" },
  }));

  return (
    <div className="h-[410px] w-full overflow-hidden rounded-xl border border-slate-800 bg-[#060a12]">
      <ReactFlow nodes={nodes} edges={edges} fitView proOptions={{ hideAttribution: true }}>
        <Background color="#1e293b" gap={18} />
        <Controls />
      </ReactFlow>
    </div>
  );
}
