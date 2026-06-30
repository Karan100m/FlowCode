import { useEffect, useMemo, useRef, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { Play, ArrowLeft, Loader2, Code2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";

import CodeEditor from "@/components/CodeEditor";
import FlowGraph from "@/components/FlowGraph";
import VizCanvas from "@/components/VizCanvas";
import MemoryView from "@/components/MemoryView";
import ConsoleOutput from "@/components/ConsoleOutput";
import Controls from "@/components/Controls";
import Timeline from "@/components/Timeline";
import { TEST_IDS } from "@/lib/testIds";
import { getReplay, executeTrace } from "@/lib/api";

export default function Replay() {
  const { token } = useParams();
  const nav = useNavigate();
  const [meta, setMeta] = useState(null);
  const [trace, setTrace] = useState(null);
  const [stepIdx, setStepIdx] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1400);
  const [running, setRunning] = useState(false);
  const timerRef = useRef(null);

  useEffect(() => {
    (async () => {
      try {
        const m = await getReplay(token);
        setMeta(m);
        const t = await executeTrace({ language: m.language, code: m.code });
        setTrace(t); setPlaying(true);
      } catch {
        toast.error("Shared trace not found");
      }
    })();
  }, [token]);

  const steps = trace?.steps || [];
  const total = steps.length;
  const currentStep = steps[stepIdx];
  const consoleText = useMemo(() => steps.slice(0, stepIdx + 1).map(s => s.console || "").join(""), [steps, stepIdx]);

  useEffect(() => {
    if (!playing) return;
    if (stepIdx >= total - 1) { setPlaying(false); return; }
    timerRef.current = setTimeout(() => setStepIdx(i => Math.min(i + 1, total - 1)), speed);
    return () => clearTimeout(timerRef.current);
  }, [playing, stepIdx, total, speed]);

  return (
    <div className="h-screen w-screen bg-[#0A0A0A] text-neutral-100 flex flex-col overflow-hidden">
      <header className="h-14 border-b border-white/5 flex items-center px-4 gap-3 shrink-0">
        <Button onClick={() => nav("/")} variant="ghost" size="icon" className="text-neutral-400 hover:text-white hover:bg-white/5">
          <ArrowLeft size={16}/>
        </Button>
        <div className="size-7 rounded-md bg-amber-400 grid place-items-center text-black"><Code2 size={16}/></div>
        <div className="font-display font-semibold tracking-tight">{meta?.name || "Shared replay"}</div>
        <span className="ml-2 px-2 py-0.5 text-[10px] uppercase tracking-[0.18em] border border-white/10 rounded-md text-neutral-400">read-only</span>
        <div className="ml-auto">
          <Button onClick={() => nav("/")} className="bg-amber-400 hover:bg-amber-300 text-black rounded-md h-9 px-4 font-medium">
            Try FlowCode <Play size={14} className="ml-1"/>
          </Button>
        </div>
      </header>

      <div className="flex-1 grid grid-cols-12 min-h-0">
        <div className="col-span-12 lg:col-span-5 border-r border-white/5 min-h-0">
          <CodeEditor language={meta?.language || "python"} value={meta?.code || ""} onChange={() => {}} activeLine={currentStep?.line || 0}/>
        </div>
        <div className="col-span-12 lg:col-span-4 border-r border-white/5 min-h-0">
          {!trace ? <div className="h-full grid place-items-center text-neutral-500 text-sm font-mono"><Loader2 className="animate-spin"/></div> :
            trace.flow_graph?.length ? <FlowGraph flowGraph={trace.flow_graph} step={currentStep} prevLine={steps[stepIdx - 1]?.line}/> : <VizCanvas step={currentStep}/>}
        </div>
        <div className="col-span-12 lg:col-span-3 grid grid-rows-2 min-h-0">
          <div className="border-b border-white/5 min-h-0"><MemoryView step={currentStep}/></div>
          <div className="min-h-0"><ConsoleOutput output={consoleText}/></div>
        </div>
      </div>

      <footer className="h-16 border-t border-white/5 px-4 flex items-center gap-4 shrink-0 glass">
        <Controls
          playing={playing}
          onPlay={() => { if (total > 0) setPlaying(true); }}
          onPause={() => setPlaying(false)}
          onNext={() => setStepIdx(i => Math.min(i + 1, Math.max(0, total - 1)))}
          onPrev={() => setStepIdx(i => Math.max(0, i - 1))}
          onRestart={() => { setStepIdx(0); setPlaying(false); }}
          speed={speed} onSpeed={setSpeed}
          step={stepIdx} total={Math.max(1, total)}
        />
        <Timeline step={stepIdx} total={Math.max(1, total)} onSeek={(v) => { setPlaying(false); setStepIdx(v); }}/>
      </footer>
    </div>
  );
}
