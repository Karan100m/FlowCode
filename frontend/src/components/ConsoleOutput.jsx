import { TEST_IDS } from "@/lib/testIds";

export default function ConsoleOutput({ output }) {
  return (
    <div data-testid={TEST_IDS.workspace.console} className="h-full p-4 overflow-auto">
      <div className="label-eyebrow mb-2">Console</div>
      <pre className="font-mono text-xs text-neutral-200 whitespace-pre-wrap">{output || <span className="text-neutral-600">stdout is empty</span>}</pre>
    </div>
  );
}
