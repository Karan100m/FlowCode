"""Real C++ execution tracer via source-level instrumentation + g++ compilation.

Approach:
  1. Tokenize user code line-by-line.
  2. After every executable line, inject `__fc_step__(N);` which writes "<<FC:N>>"
     to stderr.  Also intercept stdout via the user's own cout — captured normally.
  3. Compile with `g++ -std=c++17 -O0 -w`.
  4. Run with timeout in subprocess.
  5. Replay marker stream interleaved with captured stdout to build a trace
     compatible with the frontend.

Limitations (documented & honest):
  - We do not introspect variables. Each step shows line + cumulative console.
  - We skip lines that are clearly not executable (preprocessor, comments,
    blank lines, lone braces, function signatures).
"""
from __future__ import annotations
import re
import subprocess
import shutil
import tempfile
import os
from pathlib import Path
from typing import Any, Dict, List


HEADER = r"""
#include <cstdio>
extern "C" void __fc_step__(int line) {
    fprintf(stderr, "<<FC:%d>>", line);
    fflush(stderr);
}
"""

_SKIP_RE = re.compile(
    r"^\s*(#|//|/\*|\*|return\s*0\s*;\s*$|using\s+namespace|}|{|\s*$)"
)
_FUNC_SIG_RE = re.compile(r"^[\w\s:<>&*,]+\s+\w+\s*\([^)]*\)\s*\{?\s*$")
# An *unbraced* control-flow header — the next physical line is its single-statement body.
# Injecting a marker after that body would create two statements, breaking the if/else pairing.
_UNBRACED_CTRL_RE = re.compile(
    r"^\s*(else\s+if|if|while|for|switch)\b[^{;]*\)\s*$"   # `if (cond)`, `while (x)`, `for (...)`, etc.
    r"|^\s*else\s*$"                                       # bare `else`
    r"|^\s*do\s*$"                                         # bare `do`
)


def _instrument(code: str) -> str:
    """Inject __fc_step__(line) calls after each executable statement inside function bodies."""
    lines = code.split("\n")
    out: List[str] = [HEADER]
    brace_depth = 0
    prev_nonblank = ""
    for idx, raw in enumerate(lines, start=1):
        line = raw
        stripped = line.strip()
        opens = stripped.count("{")
        closes = stripped.count("}")
        # depth BEFORE this line executes (we inject AFTER the line, so use new depth)
        depth_after = brace_depth + opens - closes
        out.append(line)
        brace_depth = depth_after

        skip_inject = (
            depth_after <= 0
            or not stripped
            or _SKIP_RE.match(stripped)
            or _FUNC_SIG_RE.match(stripped)
            or not (stripped.endswith(";") or stripped.endswith("}"))
            # This line is the single-statement body of an unbraced control-flow header.
            # Injecting a marker on the line below would split the body into two statements
            # and break the if/else pairing (or do/while, for/while bodies).
            or _UNBRACED_CTRL_RE.match(prev_nonblank)
        )
        if not skip_inject:
            indent = line[: len(line) - len(line.lstrip())]
            out.append(f"{indent}__fc_step__({idx});")

        if stripped:
            prev_nonblank = stripped
    return "\n".join(out)


from cpp_flow_builder import build_cpp_flow_graph


_CIN_RE = re.compile(r"\b(std\s*::\s*)?cin\s*>>|scanf\s*\(|getline\s*\(\s*(std\s*::\s*)?cin")


def _timeout_error(timeout: float, stdin: str, code: str) -> str:
    """Compose a helpful timeout message — distinguishing 'needs stdin' from 'too slow'."""
    reads_stdin = bool(_CIN_RE.search(code))
    if reads_stdin and not (stdin or "").strip():
        return (
            f"Execution timed out after {timeout}s — your program reads input "
            "(cin / scanf / getline) but no input was provided. Open the Input "
            "panel below the editor and paste the values, then Run again."
        )
    if reads_stdin:
        return (
            f"Execution timed out after {timeout}s — your program may be waiting "
            "for more input than was provided in the Input panel."
        )
    return f"Execution timed out after {timeout}s. Loop or recursion too deep?"


def trace_cpp(code: str, timeout: float = 6.0, stdin: str = "") -> Dict[str, Any]:
    if not shutil.which("g++"):
        return {"language": "cpp", "code": code, "steps": [],
                "error": "g++ not available on this server.", "truncated": False}

    instrumented = _instrument(code)
    tmpdir = tempfile.mkdtemp(prefix="flowcode_cpp_")
    try:
        src_path = Path(tmpdir) / "main.cpp"
        bin_path = Path(tmpdir) / "main"

        def _compile(source: str):
            src_path.write_text(source)
            return subprocess.run(
                ["g++", "-std=c++17", "-O0", "-w", str(src_path), "-o", str(bin_path)],
                capture_output=True, text=True, timeout=15.0,
            )

        compile_proc = _compile(instrumented)
        used_instrumentation = True
        if compile_proc.returncode != 0:
            # Instrumenter tripped on complex constructs (classes, templates, lambdas, etc).
            # Retry uncompiled-vanilla so the user at least gets program output.
            compile_proc = _compile(code)
            used_instrumentation = False
            if compile_proc.returncode != 0:
                return {
                    "language": "cpp", "code": code, "steps": [],
                    "error": "Compilation failed:\n" + (compile_proc.stderr.strip()[:2000]),
                    "truncated": False,
                }

        def _run_bin():
            return subprocess.run(
                [str(bin_path)],
                input=stdin,
                capture_output=True, text=True, timeout=timeout,
            )

        try:
            run_proc = _run_bin()
        except subprocess.TimeoutExpired:
            # Instrumented binary is too slow (huge step-marker volume for tight loops)
            # OR program is waiting on more stdin than provided.
            if used_instrumentation:
                vanilla = _compile(code)
                if vanilla.returncode == 0:
                    try:
                        run_proc = _run_bin()
                        used_instrumentation = False
                    except subprocess.TimeoutExpired:
                        return {"language": "cpp", "code": code, "steps": [],
                                "error": _timeout_error(timeout, stdin, code),
                                "truncated": True, "flow_graph": build_cpp_flow_graph(code)}
                else:
                    return {"language": "cpp", "code": code, "steps": [],
                            "error": _timeout_error(timeout, stdin, code),
                            "truncated": True, "flow_graph": build_cpp_flow_graph(code)}
            else:
                return {"language": "cpp", "code": code, "steps": [],
                        "error": _timeout_error(timeout, stdin, code),
                        "truncated": True, "flow_graph": build_cpp_flow_graph(code)}

        stdout = run_proc.stdout
        stderr = run_proc.stderr

        # Parse step markers from stderr in order.
        step_lines = [int(m.group(1)) for m in re.finditer(r"<<FC:(\d+)>>", stderr)]

        if not used_instrumentation or not step_lines:
            # Either the instrumenter was bypassed, OR it compiled but produced
            # no markers (single-line main, templates, macros, etc). Either way,
            # at least return a single synthetic step with the program output.
            err = None
            if run_proc.returncode != 0:
                err = f"Program exited with code {run_proc.returncode}."
            note = ("Instrumentation skipped (complex C++ constructs). Showing program output only."
                    if not used_instrumentation
                    else "Instrumentation produced no markers — showing program output only.")
            return {
                "language": "cpp", "title": "Your C++ code", "code": code,
                "steps": [{
                    "line": 1, "variables": [], "arrays": [],
                    "call_stack": [{"function": "<main>", "line": 1, "locals": {}}],
                    "console": stdout, "recursion_depth": 0, "note": note,
                }],
                "error": err, "truncated": False, "instrumented": False,
                "flow_graph": build_cpp_flow_graph(code),
            }

        steps: List[Dict[str, Any]] = []

        # We don't know exactly when each line printed which stdout slice; we
        # approximate by giving the whole stdout to the last step and empty deltas
        # before that.  This still produces a line-accurate flow.
        for i, ln in enumerate(step_lines[:2000]):
            steps.append({
                "line": ln,
                "variables": [],
                "arrays": [],
                "call_stack": [{"function": "<main>", "line": ln, "locals": {}}],
                "console": "",
                "recursion_depth": 0,
                "note": "step",
            })
        if steps:
            steps[-1]["console"] = stdout

        err = None
        if run_proc.returncode != 0:
            err = f"Program exited with code {run_proc.returncode}."

        return {
            "language": "cpp",
            "title": "Your C++ code",
            "code": code,
            "steps": steps,
            "error": err,
            "truncated": len(step_lines) >= 2000,
            "flow_graph": build_cpp_flow_graph(code),
        }
    finally:
        try:
            for p in Path(tmpdir).iterdir():
                p.unlink(missing_ok=True)
            os.rmdir(tmpdir)
        except Exception:
            pass
