import { motion, AnimatePresence } from "framer-motion";
import { TEST_IDS } from "@/lib/testIds";

/**
 * Two-panel memory view:
 *   - Stack: function frames + their local primitive bindings (top = innermost)
 *   - Heap: list / dict objects extracted from the step (each "heap object" gets a card)
 *
 * A subtle dashed line connects a stack-local variable to its heap object when
 * the local's repr matches the heap object's contents (best-effort visual pointer).
 */
export default function MemoryView({ step }) {
  const frames = step?.call_stack || [];
  const arrays = step?.arrays || [];

  return (
    <div className="h-full p-4 overflow-auto space-y-5">
      <section data-testid={TEST_IDS.workspace.callStack}>
        <div className="label-eyebrow mb-2">Stack</div>
        <div className="space-y-1.5">
          {frames.length === 0 && (
            <div className="font-mono text-xs text-neutral-500">— empty —</div>
          )}
          <AnimatePresence initial={false}>
            {frames.map((f, i) => (
              <motion.div key={`${f.function}-${i}`} layout
                initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0 }}
                className={`rounded-md border px-3 py-2 ${
                  i === 0 ? "border-amber-400/50 bg-amber-400/[0.06]" : "border-white/10 bg-white/[0.03]"
                }`}>
                <div className="font-mono text-xs">
                  <span className={i === 0 ? "text-amber-300" : "text-neutral-200"}>{f.function}</span>
                  <span className="text-neutral-500"> @ line {f.line}</span>
                </div>
                {f.locals && Object.keys(f.locals).length > 0 && (
                  <div className="mt-1 font-mono text-[11px] text-neutral-400 truncate">
                    {Object.entries(f.locals).map(([k, v]) => `${k}=${v}`).join(", ")}
                  </div>
                )}
              </motion.div>
            ))}
          </AnimatePresence>
        </div>
      </section>

      <section>
        <div className="label-eyebrow mb-2">Heap</div>
        <div className="space-y-2">
          {arrays.length === 0 && (
            <div className="font-mono text-xs text-neutral-500">— no heap objects —</div>
          )}
          <AnimatePresence initial={false}>
            {arrays.map((a) => {
              const cells = a.elements.map((el, i) =>
                el !== null && typeof el === "object" && "value" in el ? el.value : el
              );
              const repr = `[${cells.join(", ")}]`;
              const pointer = findPointer(frames, repr, a.name);
              return (
                <motion.div key={a.name} layout
                  initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
                  className="rounded-md border border-white/10 bg-white/[0.02] p-2.5"
                >
                  <div className="flex items-center justify-between mb-1.5">
                    <div className="font-mono text-[11px] text-neutral-400">
                      <span className="text-amber-300">{a.name}</span>
                      <span className="text-neutral-600"> · list[{cells.length}]</span>
                    </div>
                    {pointer && (
                      <div className="font-mono text-[10px] text-neutral-500">
                        ← <span className="text-amber-300">{pointer}</span>
                      </div>
                    )}
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {cells.map((el, i) => (
                      <motion.span key={`${a.name}-${i}-${el}`} layout
                        className="font-mono text-[11px] bg-white/[0.04] border border-white/10 rounded px-1.5 py-0.5 text-neutral-200">
                        {String(el)}
                      </motion.span>
                    ))}
                  </div>
                </motion.div>
              );
            })}
          </AnimatePresence>
        </div>
      </section>
    </div>
  );
}

function findPointer(frames, repr, arrName) {
  for (const f of frames) {
    if (!f.locals) continue;
    for (const [k, v] of Object.entries(f.locals)) {
      if (k === arrName || v === repr) return `${f.function}.${k}`;
    }
  }
  return null;
}
