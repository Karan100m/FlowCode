"""Real C++ execution tracer via source-level instrumentation + g++ compilation.

Approach:
  1. Walk the user source line-by-line tracking brace depth.
  2. Statically detect `int` and `vector<int>` declarations (locals + function params).
  3. After every executable line, inject:
        __fc_step__(N);   -> emits "<<FC:N>>" to stderr
     followed by a fprintf snapshot of all in-scope int / vector<int> values, e.g.
        <<FV:left=4>><<FA:height=[0,1,0,2,1,0,1,3,2,1,2,1]>>
  4. Compile with `g++ -std=c++17 -O0 -w`, run with timeout + piped stdin.
  5. Parse the marker stream into `steps` with `variables` and `arrays` populated.

Limitations (documented & honest):
  - We track only `int` scalars and `vector<int>` (the most common interview types).
    No floats/doubles/strings/maps/sets, no nested vectors, no pointers.
  - For-header iterators like `for (int i = 0; ...)` are NOT tracked.
  - Single-statement bodies of unbraced if/else/while/for get NO step marker
    (otherwise the marker would break the if/else pairing at compile time).
"""
from __future__ import annotations
import re
import subprocess
import shutil
import tempfile
import os
from pathlib import Path
from typing import Any, Dict, List, Tuple


HEADER = r"""
#include <cstdio>
#include <vector>
struct __FcLoopFrame { const char* name; long long iter; long long total; };
static __FcLoopFrame __fc_lstack[16];
static int __fc_lstop = -1;

extern "C" void __fc_loop_enter(const char* name, long long total) {
    if (__fc_lstop < 15) { __fc_lstack[++__fc_lstop] = {name, 0, total}; }
}
extern "C" void __fc_loop_iter() {
    if (__fc_lstop >= 0) __fc_lstack[__fc_lstop].iter++;
}
extern "C" void __fc_loop_exit() {
    if (__fc_lstop >= 0) __fc_lstop--;
}
extern "C" void __fc_step__(int line) {
    fprintf(stderr, "<<FC:%d>>", line);
    if (__fc_lstop >= 0) {
        const auto& L = __fc_lstack[__fc_lstop];
        fprintf(stderr, "<<FL:%s|%lld|%lld>>", L.name, L.iter, L.total);
    }
}
extern "C" void __fc_int__(const char* name, long long v) {
    fprintf(stderr, "<<FV:%s=%lld>>", name, v);
}
extern "C" void __fc_vec__(const char* name, const std::vector<int>& v) {
    fprintf(stderr, "<<FA:%s=[", name);
    for (size_t __i = 0; __i < v.size(); ++__i) {
        if (__i) fprintf(stderr, ",");
        fprintf(stderr, "%d", v[__i]);
    }
    fprintf(stderr, "]>>");
}
"""

_SKIP_RE = re.compile(
    r"^\s*(#|//|/\*|\*|return\s*0\s*;\s*$|using\s+namespace|}|{|\s*$)"
)
_FUNC_SIG_RE = re.compile(r"^[\w\s:<>&*,]+\s+\w+\s*\([^)]*\)\s*\{?\s*$")
_UNBRACED_CTRL_RE = re.compile(
    r"^\s*(else\s+if|if|while|for|switch)\b[^{;]*\)\s*$"
    r"|^\s*else\s*$"
    r"|^\s*do\s*$"
)

# Variable declaration patterns (must be on their own line and end with ';' or '(' or '=').
_INT_LINE_RE = re.compile(r"^\s*int\s+([^;]+);\s*$")
_VEC_LINE_RE = re.compile(r"^\s*(?:std::)?vector\s*<\s*int\s*>\s*([^;]+);\s*$")
# Same but allowing initializer: `vector<int> v(n);` or `vector<int> v = {...};`
_VEC_INIT_RE = re.compile(r"^\s*(?:std::)?vector\s*<\s*int\s*>\s*(\w+)\s*(?:[=({])")

# Loop headers ending with `{` on the same line.
_LOOP_FOR_RE   = re.compile(r"^\s*for\s*\(([^;]*);([^;]*);([^)]*)\)\s*\{\s*$")
_LOOP_WHILE_RE = re.compile(r"^\s*while\s*\(([^)]*)\)\s*\{\s*$")
_LOOP_DO_RE    = re.compile(r"^\s*do\s*\{\s*$")

_RESERVED = {"const", "static", "unsigned", "signed", "long", "short", "auto", "register"}


def _split_top_level(s: str, sep: str = ",") -> List[str]:
    parts, depth, buf = [], 0, ""
    for ch in s:
        if ch in "({[":
            depth += 1
        elif ch in ")}]":
            depth -= 1
        if ch == sep and depth == 0:
            parts.append(buf)
            buf = ""
        else:
            buf += ch
    parts.append(buf)
    return parts


def _parse_decls(stripped: str) -> List[Tuple[str, str]]:
    """Return [(name, kind)] for `int`/`vector<int>` declarations on this line."""
    decls: List[Tuple[str, str]] = []
    # int x;  /  int x = 5;  /  int x = 0, y = 1;
    m = _INT_LINE_RE.match(stripped)
    if m:
        for part in _split_top_level(m.group(1), ","):
            nm = re.match(r"\s*(\w+)", part.strip())
            if nm and nm.group(1) not in _RESERVED:
                decls.append((nm.group(1), "int"))
        return decls
    # vector<int> v;  /  vector<int> a, b;
    m = _VEC_LINE_RE.match(stripped)
    if m:
        for part in _split_top_level(m.group(1), ","):
            nm = re.match(r"\s*(\w+)", part.strip())
            if nm:
                decls.append((nm.group(1), "vec_int"))
        return decls
    # vector<int> v(n);  /  vector<int> v = {...};
    m = _VEC_INIT_RE.match(stripped)
    if m:
        decls.append((m.group(1), "vec_int"))
    return decls


def _parse_func_params(stripped: str) -> List[Tuple[str, str]]:
    """Extract (name, kind) for each parameter of a function signature line."""
    m = re.match(r"^[\w\s:<>&*,]+?\s+\w+\s*\(([^)]*)\)\s*\{?\s*$", stripped)
    if not m:
        return []
    body = m.group(1).strip()
    if not body or body == "void":
        return []
    out: List[Tuple[str, str]] = []
    for p in _split_top_level(body, ","):
        p = p.strip()
        if not p:
            continue
        vm = re.match(r"(?:const\s+)?(?:std::)?vector\s*<\s*int\s*>\s*[&*]?\s*(\w+)\s*(?:=.*)?$", p)
        if vm:
            out.append((vm.group(1), "vec_int"))
            continue
        im = re.match(r"(?:const\s+)?int\s*[&*]?\s*(\w+)\s*(?:=.*)?$", p)
        if im:
            out.append((im.group(1), "int"))
    return out


def _snapshot_call(in_scope: List[Tuple[str, str, int]]) -> str:
    """Inline C++ statement that emits one FV/FA marker per in-scope variable."""
    parts: List[str] = []
    for nm, kind, _depth in in_scope:
        if kind == "int":
            parts.append(f'__fc_int__("{nm}", (long long)({nm}));')
        elif kind == "vec_int":
            parts.append(f'__fc_vec__("{nm}", {nm});')
    return " ".join(parts)


def _parse_loop_header(stripped: str, line_no: int) -> Tuple[str, str, str] | None:
    """If `stripped` is a loop header ending with `{`, return (loop_name, total_expr, kind).

    - for(int i=0; i<n; i++) {  → ("i",   "(long long)(n)",   "for")
    - while(left<right) {       → ("loop@L", "-1LL",           "while")
    - do {                       → ("loop@L", "-1LL",           "do")
    """
    m = _LOOP_FOR_RE.match(stripped)
    if m:
        init, cond, _step = m.group(1), m.group(2), m.group(3)
        nm_match = re.search(r"\b(?:int\s+)?(\w+)\s*=", init)
        name = nm_match.group(1) if nm_match else f"loop@{line_no}"
        # Try to extract loop total from `cond` like `i < n` or `i <= n`.
        cond_clean = cond.strip()
        total_expr = "-1LL"
        cm = re.search(r"\w+\s*(<|<=|>|>=)\s*(.+?)\s*$", cond_clean)
        if cm:
            op, bound = cm.group(1), cm.group(2).strip()
            if op == "<":
                total_expr = f"(long long)({bound})"
            elif op == "<=":
                total_expr = f"(long long)(({bound}) + 1)"
            elif op == ">":
                total_expr = f"(long long)({bound})"
            elif op == ">=":
                total_expr = f"(long long)(({bound}) + 1)"
        return name, total_expr, "for"
    m = _LOOP_WHILE_RE.match(stripped)
    if m:
        cond = m.group(1).strip()
        # Use the condition as the loop "name" so the UI shows e.g. `left < right`.
        # Escape backslashes/quotes for the C string literal.
        safe = cond.replace("\\", "\\\\").replace('"', '\\"')
        return safe or f"while@{line_no}", "-1LL", "while"
    m = _LOOP_DO_RE.match(stripped)
    if m:
        return f"do@{line_no}", "-1LL", "do"
    return None


def _instrument(code: str) -> str:
    """Inject __fc_step__ + variable snapshot + loop tracking calls."""
    lines = code.split("\n")
    out: List[str] = [HEADER]
    in_scope: List[Tuple[str, str, int]] = []  # (name, kind, declared_at_depth)
    # Each entry: depth_at_which_loop_was_opened (i.e. brace_depth right after the loop's `{`).
    # When a closing `}` brings depth back below this, we emit __fc_loop_exit().
    loop_open_depths: List[int] = []
    brace_depth = 0
    prev_nonblank = ""

    for idx, raw in enumerate(lines, start=1):
        line = raw
        stripped = line.strip()
        opens = stripped.count("{")
        closes = stripped.count("}")
        depth_after = brace_depth + opens - closes
        indent = line[: len(line) - len(line.lstrip())]

        # --- Loop entry detection (before emitting the line) ---
        loop_info = _parse_loop_header(stripped, idx)
        if loop_info is not None:
            name, total_expr, _kind = loop_info
            out.append(f'{indent}__fc_loop_enter("{name}", {total_expr});')

        out.append(line)

        # If this line opened a loop, immediately bump the iteration counter
        # so the first body step sees iter=1.
        if loop_info is not None:
            out.append(f"{indent}__fc_loop_iter();")
            loop_open_depths.append(depth_after)

        # --- Loop exit detection ---
        # If closing braces dropped depth below one or more loop-open depths, emit exits.
        while loop_open_depths and depth_after < loop_open_depths[-1]:
            loop_open_depths.pop()
            out.append(f"{indent}__fc_loop_exit();")
            # We also need to re-bump iter for outer loops? No — outer loop's iter
            # counter is updated independently when control returns to its body start.
        # --- Per-iteration re-entry: if a closing `}` brings us back to the
        # immediate loop body depth, the loop's body will re-enter on the
        # next iteration; the existing `__fc_loop_iter()` after the loop
        # header will be hit again, so no extra emission here.

        # 1) Variable declarations
        is_func_open = (
            brace_depth == 0
            and opens >= 1
            and bool(_FUNC_SIG_RE.match(stripped))
        )
        if is_func_open:
            for nm, kind in _parse_func_params(stripped):
                in_scope.append((nm, kind, depth_after))
        elif brace_depth >= 1:
            decl_depth = brace_depth if opens == 0 else depth_after
            for nm, kind in _parse_decls(stripped):
                in_scope.append((nm, kind, decl_depth))

        # 2) Pop scopes that just closed
        if depth_after < brace_depth + opens:
            in_scope = [v for v in in_scope if v[2] <= depth_after]
        brace_depth = depth_after

        # 3) Emit step marker + variable snapshot
        skip_inject = (
            depth_after <= 0
            or not stripped
            or _SKIP_RE.match(stripped)
            or _FUNC_SIG_RE.match(stripped)
            or not (stripped.endswith(";") or stripped.endswith("}"))
            or _UNBRACED_CTRL_RE.match(prev_nonblank)
        )
        if not skip_inject:
            snapshot = _snapshot_call(in_scope)
            out.append(f"{indent}__fc_step__({idx}); {snapshot}")

        if stripped:
            prev_nonblank = stripped

    return "\n".join(out)


from cpp_flow_builder import build_cpp_flow_graph


_CIN_RE = re.compile(r"\b(std\s*::\s*)?cin\s*>>|scanf\s*\(|getline\s*\(\s*(std\s*::\s*)?cin")


def _timeout_error(timeout: float, stdin: str, code: str) -> str:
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


# Marker grammar emitted by the instrumented binary into stderr.
# Each FC starts a new step; FL/FV/FA events that follow belong to that step.
_EVENT_RE = re.compile(
    r"<<FC:(\d+)>>"                                # 1: line number
    r"|<<FL:([^|]+?)\|(-?\d+)\|(-?\d+)>>"          # 2: loop name, 3: iter, 4: total
    r"|<<FV:([A-Za-z_]\w*)=(-?\d+)>>"              # 5: int name, 6: int value
    r"|<<FA:([A-Za-z_]\w*)=\[([^\]]*)\]>>"         # 7: array name, 8: comma-joined ints
)


def _parse_events(stderr: str, max_steps: int = 2000):
    steps: List[Dict[str, Any]] = []
    current: Dict[str, Any] | None = None
    seen_names: set = set()
    for m in _EVENT_RE.finditer(stderr):
        if m.group(1) is not None:
            if current is not None:
                steps.append(current)
                if len(steps) >= max_steps:
                    return steps
            ln = int(m.group(1))
            current = {
                "line": ln,
                "variables": [],
                "arrays": [],
                "call_stack": [{"function": "<main>", "line": ln, "locals": {}}],
                "console": "",
                "recursion_depth": 0,
                "note": None,
            }
            seen_names = set()
        elif m.group(2) is not None and current is not None:
            # Loop frame for this step (innermost active loop).
            name = m.group(2)
            iter_n = int(m.group(3))
            total = int(m.group(4))
            current["loop"] = {
                "name": name,
                # The frontend uses 0-based current; subtract 1 since iter is 1-based.
                "current": max(0, iter_n - 1),
                "total": total,
            }
        elif m.group(5) is not None and current is not None:
            name, val = m.group(5), int(m.group(6))
            if name in seen_names:
                continue
            seen_names.add(name)
            current["variables"].append({"name": name, "value": val, "scope": "local"})
            current["call_stack"][0]["locals"][name] = val
        elif m.group(7) is not None and current is not None:
            name, raw = m.group(7), m.group(8)
            if name in seen_names:
                continue
            seen_names.add(name)
            elements = [int(x) for x in raw.split(",")] if raw else []
            current["arrays"].append({"name": name, "elements": elements})
    if current is not None:
        steps.append(current)
    return steps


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

        # If we couldn't instrument, return a single synthetic step with program output.
        if not used_instrumentation:
            err = None
            if run_proc.returncode != 0:
                err = f"Program exited with code {run_proc.returncode}."
            return {
                "language": "cpp", "title": "Your C++ code", "code": code,
                "steps": [{
                    "line": 1, "variables": [], "arrays": [],
                    "call_stack": [{"function": "<main>", "line": 1, "locals": {}}],
                    "console": stdout, "recursion_depth": 0,
                    "note": "Instrumentation skipped (complex C++ constructs). Showing program output only.",
                }],
                "error": err, "truncated": False, "instrumented": False,
                "flow_graph": build_cpp_flow_graph(code),
            }

        steps = _parse_events(stderr, max_steps=2000)

        if not steps:
            # Instrumented compile succeeded but no markers fired (template-only, macros, etc.)
            return {
                "language": "cpp", "title": "Your C++ code", "code": code,
                "steps": [{
                    "line": 1, "variables": [], "arrays": [],
                    "call_stack": [{"function": "<main>", "line": 1, "locals": {}}],
                    "console": stdout, "recursion_depth": 0,
                    "note": "No step markers fired — showing program output only.",
                }],
                "error": None, "truncated": False, "instrumented": False,
                "flow_graph": build_cpp_flow_graph(code),
            }

        # We can't slice stdout per-step accurately; attach the full program output
        # to the final step so the console view shows everything by the end.
        steps[-1]["console"] = stdout

        err = None
        if run_proc.returncode != 0:
            err = f"Program exited with code {run_proc.returncode}."

        # Truncation indicator: was the marker stream cut at the cap?
        truncated = len(re.findall(r"<<FC:\d+>>", stderr)) > 2000

        return {
            "language": "cpp",
            "title": "Your C++ code",
            "code": code,
            "steps": steps,
            "error": err,
            "truncated": truncated,
            "flow_graph": build_cpp_flow_graph(code),
        }
    finally:
        try:
            for p in Path(tmpdir).iterdir():
                p.unlink(missing_ok=True)
            os.rmdir(tmpdir)
        except Exception:
            pass
