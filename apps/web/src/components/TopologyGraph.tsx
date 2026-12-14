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
import type { TopologyData } from "@/lib/types";

const NODE_COORDS: Record<string, { x: number; y: number }> = {
  "api-gateway": { x: 320, y: 20 },
  "checkout-service": { x: 110, y: 150 },
  "order-service": { x: 350, y: 150 },
  "inventory-service": { x: 590, y: 150 },
  "payment-gateway": { x: 30, y: 310 },
  "postgres-primary": { x: 350, y: 310 },
  "redis-cache": { x: 590, y: 310 },
};

function healthColor(health: string): { border: string; bg: string; text: string } {
  if (health === "down") {
    return { border: "#f87171", bg: "#3a0d14", text: "#fecaca" };
  }
  if (health === "degraded") {
    return { border: "#fbbf24", bg: "#352306", text: "#fde68a" };
  }
  return { border: "#34d399", bg: "#062c22", text: "#a7f3d0" };
}

export function TopologyGraph({ topology }: { topology: TopologyData }) {
  const nodes: Node[] = topology.nodes.map((n, idx) => {
    const pos = NODE_COORDS[n.id] ?? { x: (idx % 3) * 240, y: Math.floor(idx / 3) * 140 };
    const palette = healthColor(n.health_status);
    return {
      id: n.id,
      position: pos,
      data: {
        label: (
          <div className="text-left">
            <div className="flex items-center justify-between gap-2 text-xs font-semibold">
              <span>{n.id}</span>
              <span className="rounded bg-black/30 px-1.5 py-0.5 text-[9px] uppercase">
                {n.criticality}
              </span>
            </div>
            <div className="mt-1 text-[10px] opacity-85">
              {n.health_status} | err {(n.error_rate * 100).toFixed(1)}% | p95 {n.latency_p95_ms.toFixed(0)}ms
            </div>
          </div>
        ),
      },
      style: {
        width: 210,
        borderRadius: 10,
        border: `1.5px solid ${palette.border}`,
        background: palette.bg,
        color: palette.text,
        padding: "8px 10px",
      },
    };
  });

  const edges: Edge[] = topology.edges.map((e) => ({
    id: e.id,
    source: e.source,
    target: e.target,
    label: e.relationship_type,
    labelStyle: { fill: "#94a3b8", fontSize: 10 },
    labelBgStyle: { fill: "#0b1220" },
    style: { stroke: "#475569", strokeWidth: 1.5 },
    markerEnd: { type: MarkerType.ArrowClosed, color: "#64748b" },
  }));

  return (
    <div className="h-[440px] w-full overflow-hidden rounded-xl border border-slate-800 bg-[#060a12]">
      <ReactFlow nodes={nodes} edges={edges} fitView proOptions={{ hideAttribution: true }}>
        <Background color="#1e293b" gap={18} />
        <Controls />
      </ReactFlow>
    </div>
  );
}
