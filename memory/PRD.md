# FlowCode AI — PRD

## Vision
Interactive code execution visualizer for coding-interview prep. Every line animates so beginners *see* execution, not just output. Polish bar: Linear / Vercel / Notion.

## Architecture
- Frontend: React (JS) + Tailwind + framer-motion + lucide-react + @monaco-editor/react + shadcn/ui
- Backend: FastAPI + MongoDB (motor)
- Auth: Emergent Google OAuth (session cookie + Bearer fallback)
- AI: Claude Sonnet 4.5 via `emergentintegrations` (streaming)
- Execution: Phase-1 pluggable trace registry (`backend/traces.py`) with hand-crafted demos; real parser pluggable later at `/api/execute`.

## Phase 1 — Shipped (2026-02)
- Landing page (dark hero, glass nav, animated mock IDE)
- Emergent Google sign-in + AuthCallback handler + ProtectedRoute
- Dashboard: project list, create project dialog, delete, demo gallery (4 demos)
- Workspace: Monaco editor with custom flowcode-dark theme + active-line decoration; visualization panel (variables, arrays as cards w/ swap animation, loop, recursion depth, scope tags); call stack panel; console; timeline slider; play/pause/next/prev/restart; speed selector (0.5x–4x); language selector (Python, C++ active; Java/JS coming soon)
- AI "Explain line N" dialog streaming Claude Sonnet 4.5
- 4 demo traces: hello_world_py (3 steps), bubble_sort_py (35), fibonacci_py (34), two_sum_cpp (8)

## Tested (iteration 1)
- Backend: 88% pass — all endpoints OK; Explain was blocked by 0-budget LLM key, now resolved after recharge.
- Frontend: 90% pass — auth gating, demo routing, Monaco, viz, timeline, controls all functional.

## Backlog
- P0: Real parsers (Python AST tracing, C++ via wasm/lambda) replacing demo-only traces
- P0: Memory view distinguishing stack vs heap with pointers/arrows (currently call stack only)
- P1: Multi-project autosave, share by link, embed mode
- P1: React Flow-based animated pointer arrows between cards
- P1: Java + JavaScript activation
- P2: Voice walkthrough, problem-bank presets (LeetCode top 75), team workspaces

## Phase 2 — Shipped (2026-02)
- Real Python execution tracer (`backend/python_tracer.py`): `sys.settrace` in a sandboxed subprocess with 6 s timeout, 2 000-step cap, syntax-error & runtime-error surfacing. Filters tracer harness frames so only user code shows up in stack/variables/heap.
- Real C++ execution tracer (`backend/cpp_tracer.py`): source-level line instrumentation + `g++ -std=c++17 -O0`, brace-depth gated so only in-function lines emit step markers. Returns clear "Compilation failed" or "timed out" errors.
- Memory panel split: dedicated **Stack** (call frames + locals) and **Heap** (list/dict objects as cards) sections inside the right column. Best-effort pointer label connecting a frame local to its heap object.
- Share-by-link: `POST /api/projects/{id}/share` mints `shr_*` token; public `GET /api/replay/{token}` exposes code+language (no owner identity). New `/replay/:token` frontend route is read-only and auto-plays the trace. Share button + copy dialog in the workspace toolbar.
- Default playback speed lowered to 0.5×; added 0.25× option.

## Tested (iteration 3) — PASS
- Python tracer: real bubble sort + fibonacci + timeout + syntax-error all covered.
- C++ tracer: spec snippet compiles & returns final console "15".
- Workspace: variables panel shows USER vars (no tracer leak); Stack+Heap render; Share dialog yields a valid `/replay/...` URL; unauth replay loads.

## Backlog (after Phase 2)
- P1: Autosave + version history.
- P1: Embed mode (iframe-friendly chrome).
- P1: Java + JavaScript execution engines (use SpiderMonkey / Node for JS; ?Truffle for Java — investigate).
- P1: Single-line C++ programs: insert step calls between same-line statements.
- P2: Voice walkthrough, LeetCode problem-bank presets, team workspaces, freemium gating on AI Explain quota.


## Phase 3 — Bug Fix (2026-02) — C++ Timeout Resilience
- `cpp_tracer.py` lines 108-132: catch `subprocess.TimeoutExpired` on the instrumented binary and transparently recompile + rerun the **un-instrumented** original once. User now always gets program output even when stderr marker volume in tight loops blows the 6 s budget.
- Verified end-to-end (testing_agent iteration 6, 16/16 pass):
  - Trapping Rainwater two-pass: 42 steps, console "6", ~3.5 s.
  - Trapping Rainwater O(n²) brute force: completes <15 s, console "6".
  - `while(true){}`: returns within ~13 s with `error: "Execution timed out…"`, `truncated: true`, no hang.
  - Broken syntax: clean `Compilation failed` error, no crash.
  - Templated `Box<int>` snippet: falls back to vanilla, single synthetic step with output.
- All other backend endpoints regression-verified (health, demos, auth gating, projects CRUD 401s, Claude streaming).

## Backlog (after Phase 3)
- P0: None outstanding.
- P1: Autosave + version history; Embed mode; Java + JavaScript engines; React Flow pointer arrows.
- P2: "Problem of the day" widget; voice walkthrough; LeetCode preset bank; AI Explain quota / freemium.
- Open code-review note: bound worst-case C++ wall time tighter (vanilla retry could use `timeout/2`) and add 50 KB code-size cap on `/api/execute`.
