import { motion, AnimatePresence } from "framer-motion";
import { useEffect, useState } from "react";
import { TEST_IDS } from "@/lib/testIds";
import ValueFlip from "@/components/ValueFlip";

function VarCard({ v }) {
  const display = v.kind === "str" ? `"${v.value}"` :
                  v.kind === "dbl" ? Number(v.value).toString() :
                  v.value;
  return (
    <motion.div layout
      initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
      className="rounded-md border border-white/10 bg-white/[0.03] px-3 py-2"
    >
      <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500">{v.scope || "global"}</div>
      <div className="font-mono text-xs mt-0.5 flex items-baseline gap-1">
        <span className="text-amber-300">{v.name}</span>
        <span className="text-neutral-500">=</span>
        <ValueFlip value={display} className="text-neutral-100"/>
      </div>
    </motion.div>
  );
}

function MapCard({ m }) {
  return (
    <motion.div layout
      initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
      className="rounded-md border border-white/10 bg-white/[0.03] px-3 py-2"
    >
      <div className="font-mono text-xs text-neutral-400 mb-1">
        <span className="text-amber-300">{m.name}</span>
        <span className="text-neutral-500"> · map · {m.entries.length}</span>
      </div>
      <div className="flex gap-1.5 flex-wrap">
        {m.entries.length === 0 ? (
          <span className="text-[11px] text-neutral-500 font-mono">{"{ }"}</span>
        ) : m.entries.map((e, i) => (
          <motion.div key={`${m.name}-${e.key}`} layout
            className="rounded border border-amber-400/30 bg-amber-400/[0.06] px-2 py-0.5 font-mono text-[11px]">
            <span className="text-amber-200">{String(e.key)}</span>
            <span className="text-neutral-500"> → </span>
            <span className="text-neutral-100">{String(e.value)}</span>
          </motion.div>
        ))}
      </div>
    </motion.div>
  );
}

function SetCard({ s }) {
  return (
    <motion.div layout
      initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
      className="rounded-md border border-white/10 bg-white/[0.03] px-3 py-2"
    >
      <div className="font-mono text-xs text-neutral-400 mb-1">
        <span className="text-amber-300">{s.name}</span>
        <span className="text-neutral-500"> · set · {s.items.length}</span>
      </div>
      <div className="flex gap-1.5 flex-wrap">
        {s.items.length === 0 ? (
          <span className="text-[11px] text-neutral-500 font-mono">{"{ }"}</span>
        ) : s.items.map((x, i) => (
          <motion.div key={`${s.name}-${x}`} layout
            className="rounded-full border border-emerald-400/30 bg-emerald-400/[0.06] px-2 py-0.5 font-mono text-[11px] text-emerald-200">
            {String(x)}
          </motion.div>
        ))}
      </div>
    </motion.div>
  );
}

function ArrayView({ arr, cursors }) {
  const highlights = new Set(arr.highlights || []);
  const swap = arr.swap || null;
  const cells = arr.elements.map((el, idx) =>
    el !== null && typeof el === "object" && "value" in el
      ? { id: `${arr.name}-id-${el.id}`, value: el.value, idx }
      : { id: `${arr.name}-pos-${idx}`, value: el, idx }
  );
  // cursors is { idx: [name1, name2, ...] } — indices that match int-variable values.
  return (
    <div>
      <div className="font-mono text-xs text-neutral-400 mb-2">{arr.name}</div>
      <div className="flex gap-1.5 flex-wrap">
        {cells.map((c) => {
          const isHL = highlights.has(c.idx);
          const isSwap = swap && (swap[0] === c.idx || swap[1] === c.idx);
          const cursorNames = cursors && cursors[c.idx];
          return (
            <div key={c.id} className="flex flex-col items-center">
              {/* cursor labels above the cell — only render slot if any cursor present */}
              <div className="h-5 flex flex-col items-center justify-end font-mono text-[10px] leading-none">
                {cursorNames && cursorNames.length > 0 && (
                  <motion.div
                    layoutId={`cursor-${cursorNames.join("-")}-${c.idx}`}
                    initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }}
                    className="flex items-center gap-0.5 text-amber-300"
                  >
                    <span>{cursorNames.join(",")}</span>
                  </motion.div>
                )}
                {cursorNames && cursorNames.length > 0 && (
                  <span className="text-amber-300 text-[9px] leading-none">▼</span>
                )}
              </div>
              <motion.div layout layoutId={c.id}
                animate={isSwap ? { y: [0, -16, 0], scale: [1, 1.04, 1] } : { y: 0, scale: 1 }}
                transition={{
                  layout: { type: "spring", stiffness: 280, damping: 26, mass: 0.6 },
                  duration: 0.55,
                }}
                className={`min-w-10 h-10 px-2 grid place-items-center rounded-md font-mono text-sm border ${
                  cursorNames && cursorNames.length > 0 ? "border-amber-300 bg-amber-400/15 text-amber-100" :
                  isHL ? "border-amber-400 bg-amber-400/10 text-amber-200" :
                       "border-white/10 bg-white/[0.03] text-neutral-200"
                }`}
              ><ValueFlip value={c.value}/></motion.div>
              <div className="min-w-10 text-center font-mono text-[10px] text-neutral-500 mt-0.5">{c.idx}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default function VizCanvas({ step }) {
  const [lastLoop, setLastLoop] = useState(null);
  useEffect(() => {
    if (step?.loop) setLastLoop(step.loop);
  }, [step]);
  const loopToShow = step?.loop || lastLoop;

  if (!step) {
    return (
      <div data-testid={TEST_IDS.workspace.viz} className="h-full grid place-items-center text-neutral-500 font-mono text-sm">
        Run code to visualise execution
      </div>
    );
  }
  return (
    <div data-testid={TEST_IDS.workspace.viz} className="h-full overflow-auto p-6 space-y-6">
      {step.note && (
        <div
          className="rounded-lg border px-4 py-3 font-mono text-sm leading-relaxed"
          style={{
            borderColor: "#426e86",
            backgroundColor: "rgba(66, 110, 134, 0.18)",
            color: "#cfe0ea",
          }}
        >
          {step.note}
        </div>
      )}

      <section>
        <div className="label-eyebrow mb-2">Variables</div>
        <div className="grid grid-cols-2 lg:grid-cols-3 gap-2">
          <AnimatePresence>
            {(step.variables || []).map((v) => <VarCard key={`${v.scope}-${v.name}`} v={v} />)}
          </AnimatePresence>
          {(!step.variables || step.variables.length === 0) && (
            <div className="text-xs text-neutral-500 col-span-full font-mono">— none —</div>
          )}
        </div>
      </section>

      {(step.arrays || []).length > 0 && (() => {
        // Compute index cursors: map each array's valid index → which int-vars point at it.
        // We only treat numeric variables with kind=int (or unspecified) as potential cursors.
        const intVars = (step.variables || []).filter(
          (v) => (v.kind === "int" || v.kind === undefined) && typeof v.value === "number"
        );
        return (
          <section>
            <div className="label-eyebrow mb-2">Arrays</div>
            <div className="space-y-4">
              {step.arrays.map((a) => {
                const cursors = {};
                for (const v of intVars) {
                  if (v.value >= 0 && v.value < a.elements.length) {
                    (cursors[v.value] = cursors[v.value] || []).push(v.name);
                  }
                }
                return <ArrayView key={a.name} arr={a} cursors={cursors} />;
              })}
            </div>
          </section>
        );
      })()}

      {(step.maps || []).length > 0 && (
        <section>
          <div className="label-eyebrow mb-2">Maps</div>
          <div className="space-y-2">
            <AnimatePresence>
              {step.maps.map((m) => <MapCard key={m.name} m={m} />)}
            </AnimatePresence>
          </div>
        </section>
      )}

      {(step.sets || []).length > 0 && (
        <section>
          <div className="label-eyebrow mb-2">Sets</div>
          <div className="space-y-2">
            <AnimatePresence>
              {step.sets.map((s) => <SetCard key={s.name} s={s} />)}
            </AnimatePresence>
          </div>
        </section>
      )}

      {loopToShow && (
        <section>
          <div className="label-eyebrow mb-2">Loop</div>
          <div className="flex items-center gap-4">
            {(() => {
              const known = loopToShow.total > 0;
              const total = known ? loopToShow.total : Math.max(1, loopToShow.current + 1);
              const pct = known ? Math.min(1, Math.max(0, (loopToShow.current + 1) / total)) : 0;
              const r = 30, c = 2 * Math.PI * r, off = c * (1 - pct);
              return (
                <div className="relative size-[80px] shrink-0">
                  <svg viewBox="0 0 80 80" className="size-full -rotate-90">
                    <circle cx="40" cy="40" r={r} fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="6"/>
                    {known ? (
                      <motion.circle cx="40" cy="40" r={r} fill="none"
                        stroke="#FACC15" strokeWidth="6" strokeLinecap="round"
                        strokeDasharray={c}
                        animate={{ strokeDashoffset: off }}
                        transition={{ duration: 0.35, ease: "easeOut" }}
                      />
                    ) : (
                      <motion.circle cx="40" cy="40" r={r} fill="none"
                        stroke="#FACC15" strokeWidth="6" strokeLinecap="round"
                        strokeDasharray={`${c * 0.25} ${c}`}
                        animate={{ strokeDashoffset: [0, -c] }}
                        transition={{ duration: 1.6, repeat: Infinity, ease: "linear" }}
                      />
                    )}
                    {/* traveling token: orbits the ring each time iteration advances */}
                    <motion.circle
                      key={`token-${loopToShow.current}`}
                      r={4} fill="#FACC15"
                      initial={{ rotate: 0 }}
                      animate={{ rotate: 360 }}
                      transition={{ duration: 0.9, ease: "easeInOut" }}
                      style={{ originX: "40px", originY: "40px", cx: 40 + r, cy: 40 }}
                    />
                  </svg>
                  <div className="absolute inset-0 grid place-items-center font-mono text-base text-amber-300 tabular-nums">
                    <ValueFlip value={loopToShow.current}/>
                  </div>
                </div>
              );
            })()}
            <div className="font-mono text-xs text-neutral-400">
              <div className="truncate max-w-[180px]" title={loopToShow.name}>
                <span className="text-neutral-500">cond</span> <span className="text-amber-300">{loopToShow.name}</span>
              </div>
              <div className="mt-1">
                <span className="text-neutral-500">iter</span> {loopToShow.current}
                {loopToShow.total > 0 && <> / {Math.max(0, loopToShow.total - 1)}</>}
              </div>
            </div>
          </div>
        </section>
      )}

      {typeof step.recursion_depth === "number" && step.recursion_depth > 0 && (
        <section>
          <div className="label-eyebrow mb-2">Recursion depth</div>
          <div className="flex items-center gap-2">
            {Array.from({ length: step.recursion_depth }).map((_, i) => (
              <div key={i} className="size-3 rounded-full bg-amber-400/80 border border-amber-400" />
            ))}
            <span className="font-mono text-xs text-neutral-300 ml-2">{step.recursion_depth}</span>
          </div>
        </section>
      )}
    </div>
  );
}
