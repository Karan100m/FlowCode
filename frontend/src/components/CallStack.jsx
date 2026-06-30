import { motion } from "framer-motion";
import { TEST_IDS } from "@/lib/testIds";

export default function CallStack({ step }) {
  const frames = step?.call_stack || [];
  return (
    <div data-testid={TEST_IDS.workspace.callStack} className="h-full p-4 overflow-auto">
      <div className="label-eyebrow mb-3">Call stack</div>
      <div className="space-y-1.5">
        {frames.length === 0 && <div className="font-mono text-xs text-neutral-500">— empty —</div>}
        {frames.map((f, i) => (
          <motion.div key={`${f.function}-${i}`} layout
            initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }}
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
      </div>
    </div>
  );
}
