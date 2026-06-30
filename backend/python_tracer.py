"""Real Python execution tracer using sys.settrace, run in an isolated subprocess.

Produces a trace in the same shape as backend/traces.py demos so the frontend
animation engine doesn't need to change.
"""
from __future__ import annotations
import json
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any, Dict

from flow_builder import build_flow_graph


CHILD_PROGRAM = r'''
import sys, io, json, traceback, os

MAX_STEPS = 2000
MAX_VAR_REPR = 240
MAX_CONSOLE = 32_000

code = sys.stdin.read()

# Replace sys.stdin so user code's input()/sys.stdin.read() consume the
# stdin payload passed by the parent (env FLOWCODE_STDIN) instead of EOF.
sys.stdin = io.StringIO(os.environ.get("FLOWCODE_STDIN", ""))

# Track console output via a tee that mirrors to a buffer.
class TeeIO(io.TextIOBase):
    def __init__(self):
        self.buf = io.StringIO()
    def write(self, s):
        if len(self.buf.getvalue()) < MAX_CONSOLE:
            self.buf.write(s)
        return len(s)
    def flush(self):
        pass

tee = TeeIO()
sys.stdout = tee
sys.stderr = tee

steps = []
console_marker = 0

def safe_repr(v):
    try:
        r = repr(v)
    except Exception:
        return "<unrepr>"
    if len(r) > MAX_VAR_REPR:
        return r[:MAX_VAR_REPR] + "…"
    return r

def collect_frames(frame):
    out = []
    f = frame
    while f is not None:
        if f.f_code.co_filename == "<user>":
            name = f.f_code.co_name
            locals_dict = {}
            for k, v in list(f.f_locals.items())[:24]:
                if k.startswith("__"):
                    continue
                locals_dict[k] = safe_repr(v)
            out.append({
                "function": name,
                "line": f.f_lineno,
                "locals": locals_dict,
            })
        f = f.f_back
        if len(out) > 30:
            break
    return out

def collect_vars(frame):
    seen = set()
    vars_out = []
    f = frame
    depth = 0
    while f is not None:
        if f.f_code.co_filename == "<user>":
            scope = f.f_code.co_name or "global"
            for k, v in list(f.f_locals.items())[:32]:
                if k.startswith("__"):
                    continue
                key = (scope, k)
                if key in seen:
                    continue
                seen.add(key)
                kind = "list" if isinstance(v, list) else (
                       "dict" if isinstance(v, dict) else (
                       "tuple" if isinstance(v, tuple) else "primitive"))
                vars_out.append({"name": k, "value": safe_repr(v), "scope": scope, "kind": kind})
        f = f.f_back
        depth += 1
        if depth > 16:
            break
    return vars_out

def collect_arrays(frame):
    out = []
    seen = set()
    f = frame
    depth = 0
    while f is not None:
        if f.f_code.co_filename == "<user>":
            for k, v in list(f.f_locals.items())[:32]:
                if k.startswith("__") or k in seen:
                    continue
                if isinstance(v, list) and len(v) <= 64 and all(
                    isinstance(x, (int, float, str, bool)) or x is None for x in v
                ):
                    seen.add(k)
                    out.append({"name": k, "elements": list(v), "highlights": []})
        f = f.f_back
        depth += 1
        if depth > 8:
            break
    return out

def make_step(frame, event):
    global console_marker
    full = tee.buf.getvalue()
    delta = full[console_marker:]
    console_marker = len(full)
    return {
        "line": frame.f_lineno,
        "variables": collect_vars(frame),
        "arrays": collect_arrays(frame),
        "call_stack": collect_frames(frame),
        "console": delta,
        "recursion_depth": max(0, sum(1 for _ in iter_frames(frame, "user")) - 1),
        "note": event,
    }

def iter_frames(frame, label):
    f = frame
    while f is not None:
        if f.f_code.co_filename == "<user>":
            yield f
        f = f.f_back

def tracer(frame, event, arg):
    # Skip internal frames – only trace user file
    if frame.f_code.co_filename != "<user>":
        return tracer
    if len(steps) >= MAX_STEPS:
        sys.settrace(None)
        return None
    if event in ("line", "call", "return"):
        try:
            steps.append(make_step(frame, event))
        except Exception:
            pass
    return tracer

user_globals = {"__name__": "__main__", "__file__": "<user>"}

compiled = None
err = None
try:
    compiled = compile(code, "<user>", "exec")
except SyntaxError as e:
    err = f"SyntaxError: {e.msg} (line {e.lineno})"

if compiled is not None:
    sys.settrace(tracer)
    try:
        exec(compiled, user_globals)
    except Exception:
        err = traceback.format_exc(limit=4)
    finally:
        sys.settrace(None)

# Final console flush as a synthetic last step (covers stdout printed after last traced line)
final_console = tee.buf.getvalue()
if final_console and (not steps or sum(len(s.get("console","")) for s in steps) < len(final_console)):
    tail = final_console[console_marker:]
    if tail and steps:
        steps[-1]["console"] = (steps[-1].get("console") or "") + tail

payload = {
    "language": "python",
    "title": "Your code",
    "code": code,
    "steps": steps,
    "error": err,
    "truncated": len(steps) >= MAX_STEPS,
}

# Write JSON to a separate fd (3) so user prints don't pollute it.
out = json.dumps(payload)
sys.__stdout__.write("\n<<<TRACE_JSON>>>\n")
sys.__stdout__.write(out)
sys.__stdout__.write("\n<<<END_TRACE_JSON>>>\n")
sys.__stdout__.flush()
'''


def trace_python(code: str, timeout: float = 6.0, stdin: str = "") -> Dict[str, Any]:
    """Run user Python code in a sandboxed subprocess; return execution trace."""
    import os as _os
    env = {**_os.environ, "FLOWCODE_STDIN": stdin or ""}
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-S", "-c", CHILD_PROGRAM],
            input=code,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
    except subprocess.TimeoutExpired:
        return {
            "language": "python",
            "title": "Your code",
            "code": code,
            "steps": [],
            "error": f"Execution timed out after {timeout}s. Loop or recursion too deep?",
            "truncated": True,
        }

    output = proc.stdout
    marker_start = output.find("<<<TRACE_JSON>>>\n")
    marker_end = output.find("\n<<<END_TRACE_JSON>>>")
    if marker_start == -1 or marker_end == -1:
        return {
            "language": "python",
            "title": "Your code",
            "code": code,
            "steps": [],
            "error": (proc.stderr or "tracer produced no output").strip()[:2000],
            "truncated": False,
        }
    json_blob = output[marker_start + len("<<<TRACE_JSON>>>\n"): marker_end]
    try:
        result = json.loads(json_blob)
        # Attach cinematic flow graph (Python only)
        result["flow_graph"] = build_flow_graph(code)
        return result
    except json.JSONDecodeError as e:
        return {
            "language": "python",
            "title": "Your code",
            "code": code,
            "steps": [],
            "error": f"tracer json decode failed: {e}",
            "truncated": False,
        }
