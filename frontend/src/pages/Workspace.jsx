import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Play, ArrowLeft, Save, Loader2, Share2, Copy, Check, Terminal, ChevronDown, ChevronUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import {
  Dialog, DialogContent, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { toast } from "sonner";

import CodeEditor from "@/components/CodeEditor";
import VizCanvas from "@/components/VizCanvas";
import MemoryView from "@/components/MemoryView";
import ConsoleOutput from "@/components/ConsoleOutput";
import Controls from "@/components/Controls";
import Timeline from "@/components/Timeline";
import ExplainDialog from "@/components/ExplainDialog";
import { TEST_IDS } from "@/lib/testIds";
import { executeTrace, getProject, updateProject, listDemos, shareProject } from "@/lib/api";

const LANGS = [
  { id: "python", label: "Python", active: true },
  { id: "cpp",    label: "C++",    active: true },
  { id: "java",   label: "Java",   active: false },
  { id: "javascript", label: "JS", active: false },
];

const SAMPLE = {
  python: "arr = [5, 2, 4, 1, 3]\nn = len(arr)\nfor i in range(n):\n    for j in range(0, n - i - 1):\n        if arr[j] > arr[j + 1]:\n            arr[j], arr[j + 1] = arr[j + 1], arr[j]\nprint(arr)\n",
  cpp: "#include <vector>\n#include <unordered_map>\nusing namespace std;\n\nvector<int> twoSum(vector<int>& nums, int target) {\n    unordered_map<int,int> seen;\n    for (int i = 0; i < nums.size(); ++i) {\n        int need = target - nums[i];\n        if (seen.count(need)) return {seen[need], i};\n        seen[nums[i]] = i;\n    }\n    return {};\n}\n",
};

export default function Workspace() {
  const nav = useNavigate();
  const { projectId } = useParams();
  const [searchParams] = useSearchParams();
  const demoId = searchParams.get("demo");

  const [language, setLanguage] = useState("python");
  const [code, setCode] = useState(SAMPLE.python);
  const [projectName, setProjectName] = useState("Untitled");
  const [demos, setDemos] = useState([]);
  const [selectedDemo, setSelectedDemo] = useState(demoId || "");
  const [saving, setSaving] = useState(false);

  // Trace + player state
  const [trace, setTrace] = useState(null);
  const [stepIdx, setStepIdx] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1400);
  const [running, setRunning] = useState(false);
  const [shareUrl, setShareUrl] = useState("");
  const [shareOpen, setShareOpen] = useState(false);
  const [shareCopied, setShareCopied] = useState(false);
  const [stdinValue, setStdinValue] = useState("");
  const [stdinOpen, setStdinOpen] = useState(false);
  const timerRef = useRef(null);

  const steps = trace?.steps || [];
  const currentStep = steps[stepIdx];
  const total = steps.length;
  const consoleText = useMemo(
    () => steps.slice(0, stepIdx + 1).map(s => s.console || "").join(""),
    [steps, stepIdx]
  );

  // Load project or demo
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try { const d = await listDemos(); if (!cancelled) setDemos(d); } catch {}
      if (projectId) {
        try {
          const p = await getProject(projectId);
          if (cancelled) return;
          setProjectName(p.name); setLanguage(p.language || "python"); setCode(p.code || "");
        } catch { toast.error("Couldn't load project"); }
      } else if (demoId) {
        // try to fetch demo trace immediately
        try {
          const t = await executeTrace({ language: "python", code: "", demo: demoId });
          if (cancelled) return;
          setTrace(t); setLanguage(t.language); setCode(t.code);
          setProjectName(`Demo · ${demoId}`);
        } catch { toast.error("Couldn't load demo"); }
      }
    })();
    return () => { cancelled = true; };
  }, [projectId, demoId]);

  // Play loop
  useEffect(() => {
    if (!playing) return;
    if (stepIdx >= total - 1) { setPlaying(false); return; }
    timerRef.current = setTimeout(() => setStepIdx((i) => Math.min(i + 1, total - 1)), speed);
    return () => clearTimeout(timerRef.current);
  }, [playing, stepIdx, speed, total]);

  const runViz = async () => {
    setRunning(true);
    try {
      // Run button ALWAYS executes the editor's current code/language —
      // never replay a previously-picked demo (that's what the demo dropdown does).
      const t = await executeTrace({ language, code, stdin: stdinValue });
      setTrace(t); setStepIdx(0);
      if (t.error) { toast.error(t.error.split("\n")[0].slice(0, 120)); setPlaying(false); }
      else { setPlaying(true); toast.success(`Traced ${t.steps?.length || 0} steps`); }
    } catch (e) {
      toast.error("Run failed");
    } finally { setRunning(false); }
  };

  const onShare = async () => {
    if (!projectId) { toast.message("Save the project first"); return; }
    try {
      await updateProject(projectId, { name: projectName, language, code });
      const { share_token } = await shareProject(projectId);
      const url = `${window.location.origin}/replay/${share_token}`;
      setShareUrl(url); setShareCopied(false); setShareOpen(true);
    } catch { toast.error("Couldn't create share link"); }
  };

  const save = async () => {
    if (!projectId) { toast.message("Open or create a project to save"); return; }
    setSaving(true);
    try {
      await updateProject(projectId, { name: projectName, language, code });
      toast.success("Saved");
    } catch { toast.error("Save failed"); }
    finally { setSaving(false); }
  };

  const onLanguage = (lng) => {
    setLanguage(lng);
    // Switching language invalidates any previously-picked demo.
    setSelectedDemo("");
    if (!code.trim()) setCode(SAMPLE[lng] || "");
  };

  const onDemo = async (id) => {
    setSelectedDemo(id);
    if (!id) return;
    setRunning(true);
    try {
      const t = await executeTrace({ language, code, demo: id });
      setTrace(t); setLanguage(t.language); setCode(t.code); setStepIdx(0);
    } catch { toast.error("Couldn't load demo"); }
    finally { setRunning(false); }
  };

  const activeLine = currentStep?.line || 0;

  // Detect whether the current snippet reads stdin — auto-open the input panel.
  const readsStdin = useMemo(
    () => /\b(cin\s*>>|scanf\s*\(|getline\s*\(\s*cin|^[\s\w]*input\s*\(|sys\.stdin)/m.test(code || ""),
    [code]
  );
  useEffect(() => { if (readsStdin) setStdinOpen(true); }, [readsStdin]);

  return (
    <div data-testid={TEST_IDS.workspace.container} className="h-screen w-screen bg-[#0A0A0A] text-neutral-100 flex flex-col overflow-hidden">
      {/* top bar */}
      <header className="h-14 border-b border-white/5 flex items-center px-4 gap-3 shrink-0">
        <Button data-testid={TEST_IDS.workspace.backBtn} onClick={() => nav("/dashboard")} variant="ghost" size="icon" className="text-neutral-400 hover:text-white hover:bg-white/5">
          <ArrowLeft size={16}/>
        </Button>
        <div className="font-display font-semibold tracking-tight">{projectName}</div>

        <div className="ml-4 flex items-center gap-2">
          <Select value={language} onValueChange={onLanguage}>
            <SelectTrigger data-testid={TEST_IDS.workspace.languageSelect} className="w-36 h-9 bg-white/5 border-white/10 text-xs">
              <SelectValue/>
            </SelectTrigger>
            <SelectContent className="bg-[#141414] border-white/10">
              {LANGS.map(l => (
                <SelectItem key={l.id} value={l.id} disabled={!l.active}>
                  {l.label}{!l.active && <span className="text-neutral-500 ml-2 text-[10px]">soon</span>}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>

          <Select value={selectedDemo} onValueChange={onDemo}>
            <SelectTrigger data-testid={TEST_IDS.workspace.demoSelect} className="w-40 h-9 bg-white/5 border-white/10 text-xs">
              <SelectValue placeholder="Pick a demo"/>
            </SelectTrigger>
            <SelectContent className="bg-[#141414] border-white/10">
              {demos.map(d => <SelectItem key={d.id} value={d.id}>{d.title}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>

        <div className="ml-auto flex items-center gap-2">
          {currentStep && <ExplainDialog language={language} code={code} currentLine={activeLine || 1}/>}
          {projectId && (
            <Button data-testid={TEST_IDS.workspace.shareBtn} onClick={onShare} variant="ghost"
              className="text-neutral-300 hover:text-white hover:bg-white/5 h-9 px-3 border border-white/10 rounded-md">
              <Share2 size={14}/><span className="ml-1.5 hidden sm:inline">Share</span>
            </Button>
          )}
          {projectId && (
            <Button onClick={save} variant="ghost" disabled={saving} className="text-neutral-300 hover:text-white hover:bg-white/5 h-9 px-3 border border-white/10 rounded-md">
              {saving ? <Loader2 size={14} className="animate-spin"/> : <Save size={14}/>}
              <span className="ml-1.5">Save</span>
            </Button>
          )}
          <Button data-testid={TEST_IDS.workspace.runBtn} onClick={runViz} disabled={running}
            className="bg-amber-400 hover:bg-amber-300 text-black rounded-md h-9 px-4 font-medium">
            {running ? <Loader2 size={14} className="animate-spin mr-1"/> : <Play size={14} className="mr-1"/>}
            Run
          </Button>
        </div>
      </header>

      {/* main grid */}
      <div className="flex-1 grid grid-cols-12 min-h-0">
        {/* Editor */}
        <div data-testid={TEST_IDS.workspace.editor} className="col-span-12 lg:col-span-5 border-r border-white/5 min-h-0 flex flex-col">
          <div className="flex-1 min-h-0">
            <CodeEditor language={language} value={code} onChange={setCode} activeLine={activeLine}/>
          </div>

          {/* Stdin Input panel — collapsible */}
          <div className={`border-t border-white/5 bg-[#0E0E0E] transition-all ${stdinOpen ? "max-h-44" : "max-h-9"} overflow-hidden shrink-0`}>
            <button
              data-testid={TEST_IDS.workspace.stdinToggle}
              onClick={() => setStdinOpen(o => !o)}
              className="w-full h-9 flex items-center justify-between px-3 text-[11px] font-mono uppercase tracking-wider text-neutral-400 hover:text-neutral-200">
              <span className="flex items-center gap-2">
                <Terminal size={12}/> Input (stdin)
                {readsStdin && !stdinValue.trim() && (
                  <span className="ml-2 text-[10px] normal-case text-amber-400/90 tracking-normal">
                    your code reads input — provide values here
                  </span>
                )}
              </span>
              {stdinOpen ? <ChevronDown size={12}/> : <ChevronUp size={12}/>}
            </button>
            {stdinOpen && (
              <textarea
                data-testid={TEST_IDS.workspace.stdinInput}
                value={stdinValue}
                onChange={(e) => setStdinValue(e.target.value)}
                placeholder={"One value per line, e.g.\n12\n0 1 0 2 1 0 1 3 2 1 2 1"}
                spellCheck={false}
                className="w-full h-32 resize-none bg-transparent border-0 outline-none px-3 pb-2 font-mono text-xs text-neutral-200 placeholder:text-neutral-600"
              />
            )}
          </div>
        </div>

        {/* Visualization */}
        <div className="col-span-12 lg:col-span-4 border-r border-white/5 min-h-0">
          <VizCanvas step={currentStep}/>
        </div>

        {/* Right column: call stack + console */}
        <div data-testid={TEST_IDS.workspace.memory} className="col-span-12 lg:col-span-3 grid grid-rows-2 min-h-0">
          <div className="border-b border-white/5 min-h-0">
            <MemoryView step={currentStep}/>
          </div>
          <div className="min-h-0">
            <ConsoleOutput output={consoleText}/>
          </div>
        </div>
      </div>

      {/* Timeline */}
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
        <div className="font-mono text-[11px] text-neutral-500 tabular-nums hidden sm:block">
          line {activeLine || "—"}
        </div>
      </footer>

      <Dialog open={shareOpen} onOpenChange={setShareOpen}>
        <DialogContent data-testid={TEST_IDS.workspace.shareDialog} className="bg-[#141414] border-white/10 text-neutral-100">
          <DialogHeader><DialogTitle className="font-display tracking-tight">Share replay link</DialogTitle></DialogHeader>
          <p className="text-sm text-neutral-400">
            Anyone with this link can open a read-only replay of your trace. Save again to update.
          </p>
          <div className="flex items-center gap-2">
            <input readOnly value={shareUrl} className="flex-1 bg-white/[0.04] border border-white/10 rounded-md px-3 py-2 font-mono text-xs text-neutral-200"/>
            <Button data-testid={TEST_IDS.workspace.shareCopyBtn}
              onClick={async () => { await navigator.clipboard.writeText(shareUrl); setShareCopied(true); toast.success("Link copied"); }}
              className="bg-amber-400 hover:bg-amber-300 text-black rounded-md">
              {shareCopied ? <Check size={14}/> : <Copy size={14}/>}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
