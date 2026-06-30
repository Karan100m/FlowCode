import { motion, AnimatePresence } from "framer-motion";
import { TEST_IDS } from "@/lib/testIds";

function VarCard({ v }) {
  return (
    <motion.div layout
      initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }}
      className="rounded-md border border-white/10 bg-white/[0.03] px-3 py-2"
    >
      <div className="text-[10px] uppercase tracking-[0.18em] text-neutral-500">{v.scope || "global"}</div>
      <div className="font-mono text-xs mt-0.5">
        <span className="text-amber-300">{v.name}</span>
        <span className="text-neutral-500"> = </span>
        <motion.span key={String(v.value)}
          initial={{ backgroundColor: "rgba(250,204,21,0.25)" }}
          animate={{ backgroundColor: "rgba(250,204,21,0)" }}
          transition={{ duration: 0.8 }}
          className="text-neutral-100 rounded px-1"
        >
          {String(v.value)}
        </motion.span>
      </div>
    </motion.div>
  );
}

function ArrayView({ arr }) {
  const highlights = new Set(arr.highlights || []);
  const swap = arr.swap || null;
  return (
    <div>
      <div className="font-mono text-xs text-neutral-400 mb-2">{arr.name}</div>
      <div className="flex gap-1.5 flex-wrap">
        {arr.elements.map((el, i) => {
          const isHL = highlights.has(i);
          const isSwap = swap && (swap[0] === i || swap[1] === i);
          return (
            <motion.div key={`${arr.name}-${i}`} layout
              layoutId={`${arr.name}-cell-${i}`}
              animate={isSwap ? { scale: [1, 1.08, 1] } : {}}
              transition={{ duration: 0.4 }}
              className={`min-w-10 h-10 px-2 grid place-items-center rounded-md font-mono text-sm border ${
                isHL ? "border-amber-400 bg-amber-400/10 text-amber-200" :
                       "border-white/10 bg-white/[0.03] text-neutral-200"
              }`}
            >{String(el)}</motion.div>
          );
        })}
      </div>
      {arr.elements.length > 0 && (
        <div className="flex gap-1.5 mt-1 flex-wrap">
          {arr.elements.map((_, i) => (
            <div key={i} className="min-w-10 text-center font-mono text-[10px] text-neutral-500">{i}</div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function VizCanvas({ step }) {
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
        <div className="rounded-md border border-amber-400/30 bg-amber-400/[0.06] px-3 py-2 font-mono text-xs text-amber-200">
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

      {(step.arrays || []).length > 0 && (
        <section>
          <div className="label-eyebrow mb-2">Arrays</div>
          <div className="space-y-4">
            {step.arrays.map((a) => <ArrayView key={a.name} arr={a} />)}
          </div>
        </section>
      )}

      {step.loop && (
        <section>
          <div className="label-eyebrow mb-2">Loop</div>
          <div className="rounded-md border border-white/10 bg-white/[0.03] p-3 font-mono text-xs">
            <div>{step.loop.name}: <span className="text-amber-300">{step.loop.current}</span> / {step.loop.total - 1}</div>
            <div className="mt-2 h-1.5 bg-white/5 rounded-full overflow-hidden">
              <motion.div className="h-full bg-amber-400"
                initial={false}
                animate={{ width: `${Math.max(0, ((step.loop.current + 1) / step.loop.total) * 100)}%` }}
                transition={{ duration: 0.3 }}
              />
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
