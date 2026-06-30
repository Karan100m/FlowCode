import { TEST_IDS } from "@/lib/testIds";

export default function Timeline({ step, total, onSeek }) {
  return (
    <div data-testid={TEST_IDS.workspace.timeline} className="flex-1 flex items-center gap-3 min-w-0">
      <div className="font-mono text-[11px] text-neutral-500 tabular-nums">{step + 1}/{total}</div>
      <input
        type="range"
        min={0}
        max={Math.max(0, total - 1)}
        value={step}
        onChange={(e) => onSeek(Number(e.target.value))}
        data-testid={TEST_IDS.workspace.timelineSlider}
        className="flex-1 accent-amber-400 cursor-pointer"
      />
    </div>
  );
}
