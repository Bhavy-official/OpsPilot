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
  "checkout-service": { x: 100, y: 150 },
  "order-service": { x: 340, y: 150 },
  "inventory-service": { x: 580, y: 150 },
  "payment-gateway": { x: 20, y: 310 },
  "postgres-primary": { x: 340, y: 310 },
  "redis-cache": { x: 580, y: 310 },
};

function healthColor(health: string): { border: string; bg: string; text: string } {
  if (health === "down") {
    return { border: "#ef4444", bg: "#291014", text: "#fecaca" };
  }
  if (health === "degraded") {
    return { border: "#f59e0b", bg: "#261a08", text: "#fde68a" };
  }
  return { border: "#10b981", bg: "#0c1f19", text: "#a7f3d0" };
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
              <span className="rounded bg-black/35 px-1.5 py-0.5 font-mono text-[9px] uppercase">
                {n.criticality}
              </span>
            </div>
            <div className="mt-1 font-mono text-[10px] opacity-85">
              {n.health_status} · err {(n.error_rate * 100).toFixed(1)}% · {n.latency_p95_ms.toFixed(0)}ms
            </div>
          </div>
        ),
      },
      style: {
        width: 215,
        borderRadius: 6,
        border: `1px solid ${palette.border}`,
        background: palette.bg,
        color: palette.text,
        padding: "9px 11px",
      },
    };
  });

  const edges: Edge[] = topology.edges.map((e) => ({
    id: e.id,
    source: e.source,
    target: e.target,
    label: e.relationship_type,
    labelStyle: { fill: "#9ca3af", fontSize: 10 },
    labelBgStyle: { fill: "#111318" },
    style: { stroke: "#3f4454", strokeWidth: 1.5 },
    markerEnd: { type: MarkerType.ArrowClosed, color: "#525866" },
  }));

  return (
    <div className="h-[430px] w-full overflow-hidden rounded-lg border border-[#232733] bg-[#0b0c10]">
      <ReactFlow nodes={nodes} edges={edges} fitView proOptions={{ hideAttribution: true }}>
        <Background color="#1d202a" gap={20} />
        <Controls />
      </ReactFlow>
    </div>
  );
}
