import { Play, Pause, SkipBack, SkipForward, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { TEST_IDS } from "@/lib/testIds";

const SPEEDS = [
  { v: 2800, l: "0.25x" },
  { v: 1400, l: "0.5x" },
  { v: 700,  l: "1x" },
  { v: 350,  l: "2x" },
  { v: 150,  l: "4x" },
];

export default function Controls({ playing, onPlay, onPause, onNext, onPrev, onRestart, speed, onSpeed, step, total }) {
  return (
    <div className="flex items-center gap-2">
      <Button data-testid={TEST_IDS.workspace.prevBtn} variant="ghost" size="icon"
        onClick={onPrev} disabled={step <= 0}
        className="text-neutral-300 hover:text-white hover:bg-white/5 disabled:opacity-30">
        <SkipBack size={16}/>
      </Button>
      {playing ? (
        <Button data-testid={TEST_IDS.workspace.pauseBtn} onClick={onPause}
          className="bg-amber-400 hover:bg-amber-300 text-black rounded-md h-9 px-4">
          <Pause size={16} className="mr-1"/> Pause
        </Button>
      ) : (
        <Button data-testid={TEST_IDS.workspace.playBtn} onClick={onPlay}
          className="bg-amber-400 hover:bg-amber-300 text-black rounded-md h-9 px-4">
          <Play size={16} className="mr-1"/> Play
        </Button>
      )}
      <Button data-testid={TEST_IDS.workspace.nextBtn} variant="ghost" size="icon"
        onClick={onNext} disabled={step >= total - 1}
        className="text-neutral-300 hover:text-white hover:bg-white/5 disabled:opacity-30">
        <SkipForward size={16}/>
      </Button>
      <Button data-testid={TEST_IDS.workspace.restartBtn} variant="ghost" size="icon"
        onClick={onRestart}
        className="text-neutral-300 hover:text-white hover:bg-white/5">
        <RotateCcw size={16}/>
      </Button>

      <div className="mx-3 h-6 w-px bg-white/10" />

      <Select value={String(speed)} onValueChange={(v) => onSpeed(Number(v))}>
        <SelectTrigger data-testid={TEST_IDS.workspace.speedSelect} className="w-24 h-9 bg-white/5 border-white/10 text-xs">
          <SelectValue/>
        </SelectTrigger>
        <SelectContent className="bg-[#141414] border-white/10">
          {SPEEDS.map(s => <SelectItem key={s.v} value={String(s.v)}>{s.l}</SelectItem>)}
        </SelectContent>
      </Select>
    </div>
  );
}
