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
  { id: "ingest_and_dedupe", label: "Ingest & Dedupe", x: 20, y: 70 },
  { id: "triage", label: "Triage & Sanitizer", x: 195, y: 70 },
  { id: "parallel_investigations", label: "Parallel Collectors", x: 370, y: 70 },
  { id: "correlate_context", label: "Blast Radius", x: 555, y: 70 },
  { id: "synthesize_rca", label: "RCA Synthesizer", x: 735, y: 70 },
  { id: "critic_review", label: "Critic Review", x: 915, y: 70 },
  { id: "diagnosis_approval_gate", label: "Diagnosis Gate", x: 915, y: 200 },
  { id: "plan_remediation", label: "Risk & Policy Gate", x: 705, y: 200 },
  { id: "remediation_approval_gate", label: "Plan Hash Gate", x: 495, y: 200 },
  { id: "execute_remediation", label: "Differential Sandbox", x: 285, y: 200 },
  { id: "verify_recovery", label: "Recovery Probe", x: 95, y: 200 },
  { id: "write_postmortem", label: "Post-Mortem Scribe", x: 95, y: 320 },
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
      return { border: "#10b981", bg: "#0c1f19", text: "#a7f3d0" };
    case "awaiting_approval":
      return { border: "#f59e0b", bg: "#241908", text: "#fde68a" };
    case "failed":
      return { border: "#ef4444", bg: "#271014", text: "#fecaca" };
    case "running":
      return { border: "#6366f1", bg: "#171830", text: "#c7d2fe" };
    default:
      return { border: "#272b36", bg: "#14161d", text: "#71717a" };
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
          <div className="text-left">
            <div className="text-[11px] font-semibold leading-tight">{step.label}</div>
            <div className="mt-1 font-mono text-[9px] uppercase tracking-wider opacity-80">{st}</div>
          </div>
        ),
      },
      style: {
        width: 152,
        borderRadius: 6,
        border: `1px solid ${palette.border}`,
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
    style: { stroke: "#3f4454", strokeWidth: 1.5 },
    markerEnd: { type: MarkerType.ArrowClosed, color: "#525866" },
  }));

  return (
    <div className="h-[390px] w-full overflow-hidden rounded-lg border border-[#232733] bg-[#0b0c10]">
      <ReactFlow nodes={nodes} edges={edges} fitView proOptions={{ hideAttribution: true }}>
        <Background color="#1d202a" gap={20} />
        <Controls />
      </ReactFlow>
    </div>
  );
}
