import { motion, AnimatePresence } from "framer-motion";
import { useMemo, useRef, useEffect, useState } from "react";
import { TEST_IDS } from "@/lib/testIds";

/**
 * Cinematic flow graph: single-focus execution flowchart.
 *
 *  - Nodes laid out vertically by source line; indent gives x offset.
 *  - Active node scales 1.25 with amber glow + halo; others dim to 40%.
 *  - Decision nodes (if / for / while) show inline operand reveal when active.
 *  - Edge pulse animates from the previously active node to the current one.
 *
 * Phase 2 will add: per-iteration loop traversal animation, value-transition
 * micro-anims, physical array element movement.
 */

const NODE_W = 240;
const NODE_H = 64;
const ROW_GAP = 38;
const INDENT_X = 36;

const KIND_STYLE = {
  if: { tag: "decision", color: "amber" },
  for: { tag: "loop", color: "sky" },
  while: { tag: "loop", color: "sky" },
  func: { tag: "function", color: "emerald" },
  return: { tag: "return", color: "rose" },
  call: { tag: "call", color: "violet" },
  assign: { tag: "assign", color: "neutral" },
  expr: { tag: "expr", color: "neutral" },
  stmt: { tag: "stmt", color: "neutral" },
};

export default function FlowGraph({ flowGraph, step, prevLine }) {
  const nodes = flowGraph || [];
  const layout = useMemo(() => layoutNodes(nodes), [nodes]);
  const activeLine = step?.line || 0;
  const containerRef = useRef(null);
  const activeRef = useRef(null);

  // Scroll active node into view
  useEffect(() => {
    if (activeRef.current && containerRef.current) {
      activeRef.current.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [activeLine]);

  if (nodes.length === 0) {
    return (
      <div data-testid={TEST_IDS.workspace.viz} className="h-full grid place-items-center text-neutral-500 font-mono text-sm p-6 text-center">
        Run code to see the execution flow.<br/>
        <span className="text-neutral-600 text-xs mt-1 block">(cinematic engine: Python only in Phase 1)</span>
      </div>
    );
  }

  const prevPos = layout.byLine[prevLine];
  const curPos = layout.byLine[activeLine];

  return (
    <div data-testid={TEST_IDS.workspace.viz} ref={containerRef} className="h-full overflow-auto bg-[#0A0A0A] relative">
      <svg width={layout.width} height={layout.height} className="block mx-auto" style={{ minHeight: "100%" }}>
        {/* Edges */}
        {layout.edges.map((e, i) => (
          <line key={i} x1={e.x1} y1={e.y1} x2={e.x2} y2={e.y2}
            stroke="rgba(255,255,255,0.08)" strokeWidth="1.5"/>
        ))}

        {/* Active edge pulse */}
        {prevPos && curPos && prevPos !== curPos && (
          <motion.circle
            key={`${prevLine}->${activeLine}`}
            r={5} fill="#FACC15"
            initial={{ cx: prevPos.cx, cy: prevPos.cy, opacity: 0 }}
            animate={{ cx: curPos.cx, cy: curPos.cy, opacity: [0, 1, 1, 0] }}
            transition={{ duration: 0.6, ease: "easeInOut", times: [0, 0.15, 0.85, 1] }}
          />
        )}

        {/* Nodes */}
        {layout.placed.map((n) => {
          const active = n.line === activeLine;
          const isDecision = n.kind === "if" || n.kind === "for" || n.kind === "while";
          const style = KIND_STYLE[n.kind] || KIND_STYLE.stmt;
          return (
            <motion.g key={n.id}
              animate={{ opacity: active ? 1 : 0.4, scale: active ? 1.25 : 1 }}
              transition={{ duration: 0.35, ease: "easeOut" }}
              style={{ transformOrigin: `${n.cx}px ${n.cy}px`, transformBox: "fill-box" }}>
              {active && (
                <motion.rect
                  x={n.x - 8} y={n.y - 8}
                  width={NODE_W + 16} height={NODE_H + 16}
                  rx={isDecision ? 28 : 16}
                  fill="rgba(250,204,21,0.10)" stroke="rgba(250,204,21,0.45)" strokeWidth="1"
                  initial={{ opacity: 0 }} animate={{ opacity: 1 }}
                  className="pulse-amber"
                />
              )}
              <foreignObject x={n.x} y={n.y} width={NODE_W} height={NODE_H}>
                <div ref={active ? activeRef : null}
                  className={`h-full rounded-lg border px-3 py-2 flex flex-col justify-center ${
                    active
                      ? "bg-[#1a1404] border-amber-400/70 shadow-[0_0_30px_-6px_rgba(250,204,21,0.55)]"
                      : "bg-white/[0.025] border-white/10"
                  }`}>
                  <div className="flex items-center gap-1.5">
                    <span className={`text-[9px] uppercase tracking-[0.18em] ${active ? "text-amber-300" : "text-neutral-500"}`}>
                      {style.tag}
                    </span>
                    <span className="text-[9px] font-mono text-neutral-600">L{n.line}</span>
                  </div>
                  <div className={`font-mono text-[12px] mt-0.5 truncate ${active ? "text-amber-100" : "text-neutral-300"}`}>
                    {n.label}
                  </div>
                </div>
              </foreignObject>
            </motion.g>
          );
        })}
      </svg>

      {/* Decision reveal overlay */}
      <DecisionReveal step={step} activeNode={layout.placed.find(n => n.line === activeLine)}/>
    </div>
  );
}

function DecisionReveal({ step, activeNode }) {
  if (!activeNode) return null;
  const isDecision = ["if", "for", "while"].includes(activeNode.kind);
  if (!isDecision) return null;
  return (
    <AnimatePresence>
      <motion.div key={activeNode.id}
        initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
        transition={{ duration: 0.35 }}
        className="absolute left-1/2 -translate-x-1/2 bottom-6 max-w-[420px]
                   rounded-lg border border-amber-400/40 bg-black/85 backdrop-blur-md px-4 py-3"
      >
        <div className="text-[10px] uppercase tracking-[0.22em] text-amber-300">condition</div>
        <div className="font-mono text-sm text-neutral-100 mt-1 break-words">
          {activeNode.condition || activeNode.label}
        </div>
        <div className="font-mono text-[11px] text-neutral-500 mt-1">
          → evaluating &amp; choosing branch
        </div>
      </motion.div>
    </AnimatePresence>
  );
}

function layoutNodes(nodes) {
  const placed = [];
  const byLine = {};
  const edges = [];
  let y = 24;
  let prev = null;

  for (const n of nodes) {
    const x = 80 + (n.indent || 0) * INDENT_X;
    const cx = x + NODE_W / 2;
    const cy = y + NODE_H / 2;
    const p = { ...n, x, y, cx, cy };
    placed.push(p);
    byLine[n.line] = p;
    if (prev) edges.push({ x1: prev.cx, y1: prev.y + NODE_H, x2: p.cx, y2: p.y });
    prev = p;
    y += NODE_H + ROW_GAP;
  }

  const width = 80 + NODE_W + 80 + Math.max(0, Math.max(...nodes.map(n => n.indent || 0))) * INDENT_X;
  const height = y + 24;
  return { placed, byLine, edges, width, height };
}
