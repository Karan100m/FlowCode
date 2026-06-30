import { useState } from "react";
import { Sparkles, Loader2 } from "lucide-react";
import {
  Dialog, DialogContent, DialogHeader, DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { streamExplain } from "@/lib/api";
import { TEST_IDS } from "@/lib/testIds";

export default function ExplainDialog({ language, code, currentLine }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);

  const lineText = (code.split("\n")[currentLine - 1] || "").trim();

  const run = async () => {
    setOpen(true); setText(""); setLoading(true);
    try {
      await streamExplain({ language, code, line: currentLine, line_text: lineText }, (chunk) => {
        setText((t) => t + chunk);
      });
    } catch (e) {
      setText("Failed to explain this line: " + (e.message || "unknown error"));
    } finally { setLoading(false); }
  };

  return (
    <>
      <Button data-testid={TEST_IDS.workspace.explainBtn} onClick={run} variant="ghost"
        className="text-neutral-300 hover:text-white hover:bg-white/5 h-9 px-3 border border-white/10 rounded-md">
        <Sparkles size={14} className="mr-1.5 text-amber-400"/> Explain line {currentLine}
      </Button>

      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent data-testid={TEST_IDS.workspace.explainDialog} className="bg-[#141414] border-white/10 text-neutral-100 max-w-2xl">
          <DialogHeader>
            <DialogTitle className="font-display tracking-tight flex items-center gap-2">
              <Sparkles size={16} className="text-amber-400"/> Line {currentLine} explained
            </DialogTitle>
          </DialogHeader>
          <div className="rounded-md border border-white/10 bg-black/40 p-3 font-mono text-xs text-amber-200">
            {lineText || "<empty>"}
          </div>
          <div className="font-mono text-[13px] leading-6 whitespace-pre-wrap text-neutral-200 max-h-[50vh] overflow-auto">
            {text || (loading ? "thinking…" : "")}
            {loading && <Loader2 className="inline-block ml-2 animate-spin text-amber-400" size={14}/>}
          </div>
          <div className="text-[11px] text-neutral-500">Powered by Claude Sonnet 4.5</div>
        </DialogContent>
      </Dialog>
    </>
  );
}
