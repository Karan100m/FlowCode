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
