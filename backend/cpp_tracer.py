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
#include <cstring>
#include <vector>
#include <string>
#include <unordered_map>
#include <map>
#include <set>
#include <unordered_set>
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
extern "C" void __fc_dbl__(const char* name, double v) {
    fprintf(stderr, "<<FD:%s=%.6g>>", name, v);
}
extern "C" void __fc_vec__(const char* name, const std::vector<int>& v) {
    fprintf(stderr, "<<FA:%s=[", name);
    for (size_t __i = 0; __i < v.size(); ++__i) {
        if (__i) fprintf(stderr, ",");
        fprintf(stderr, "%d", v[__i]);
    }
    fprintf(stderr, "]>>");
}
// String emission with simple escaping: replace |>< with hex codes so the
// stderr marker grammar stays unambiguous; truncate to 256 chars.
static void __fc_emit_str_escaped(const std::string& s, size_t cap = 256) {
    size_t n = s.size() < cap ? s.size() : cap;
    for (size_t i = 0; i < n; ++i) {
        unsigned char c = (unsigned char)s[i];
        if (c == '|' || c == '>' || c == '<' || c == '\\' || c == '"' || c < 32 || c > 126) {
            fprintf(stderr, "\\x%02x", c);
        } else {
            fputc((int)c, stderr);
        }
    }
    if (s.size() > cap) fprintf(stderr, "…");
}
extern "C" void __fc_str__(const char* name, const std::string& v) {
    fprintf(stderr, "<<FS:%s=\"", name);
    __fc_emit_str_escaped(v);
    fprintf(stderr, "\">>");
}
// Map<int,int>
extern "C" void __fc_map_ii__(const char* name, const std::unordered_map<int,int>& m) {
    fprintf(stderr, "<<FH:%s={", name);
    bool first = true;
    for (auto& kv : m) {
        if (!first) fprintf(stderr, ",");
        first = false;
        fprintf(stderr, "%d:%d", kv.first, kv.second);
    }
    fprintf(stderr, "}>>");
}
// Map<string,int>
extern "C" void __fc_map_si__(const char* name, const std::unordered_map<std::string,int>& m) {
    fprintf(stderr, "<<FH:%s={", name);
    bool first = true;
    for (auto& kv : m) {
        if (!first) fprintf(stderr, ",");
        first = false;
        fputc('"', stderr);
        __fc_emit_str_escaped(kv.first, 32);
        fprintf(stderr, "\":%d", kv.second);
    }
    fprintf(stderr, "}>>");
}
// Set<int>
extern "C" void __fc_set_i__(const char* name, const std::set<int>& s) {
    fprintf(stderr, "<<FT:%s={", name);
    bool first = true;
    for (int x : s) {
        if (!first) fprintf(stderr, ",");
        first = false;
        fprintf(stderr, "%d", x);
    }
    fprintf(stderr, "}>>");
}
// Unordered_set<int>
extern "C" void __fc_uset_i__(const char* name, const std::unordered_set<int>& s) {
    fprintf(stderr, "<<FT:%s={", name);
    bool first = true;
    for (int x : s) {
        if (!first) fprintf(stderr, ",");
        first = false;
        fprintf(stderr, "%d", x);
    }
    fprintf(stderr, "}>>");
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
_INT_LINE_RE = re.compile(
    r"^\s*(?:unsigned\s+|signed\s+)?(?:long\s+long|long|short|int)\s+([^;]+);\s*$"
)
_DBL_LINE_RE = re.compile(r"^\s*(?:double|float)\s+([^;]+);\s*$")
_STR_LINE_RE = re.compile(r"^\s*(?:std::)?string\s+([^;]+);\s*$")
_VEC_LINE_RE = re.compile(r"^\s*(?:std::)?vector\s*<\s*int\s*>\s*([^;]+);\s*$")
# Same but allowing initializer: `vector<int> v(n);` or `vector<int> v = {...};`
_VEC_INIT_RE = re.compile(r"^\s*(?:std::)?vector\s*<\s*int\s*>\s*(\w+)\s*(?:[=({])")
_STR_INIT_RE = re.compile(r"^\s*(?:std::)?string\s+(\w+)\s*(?:[=({])")
# Maps & sets — capture the variable name (single-decl form is enough for MVP).
_MAP_II_RE   = re.compile(r"^\s*(?:std::)?(?:unordered_)?map\s*<\s*int\s*,\s*int\s*>\s*(\w+)\b")
_MAP_SI_RE   = re.compile(r"^\s*(?:std::)?(?:unordered_)?map\s*<\s*(?:std::)?string\s*,\s*int\s*>\s*(\w+)\b")
_SET_I_RE    = re.compile(r"^\s*(?:std::)?set\s*<\s*int\s*>\s*(\w+)\b")
_USET_I_RE   = re.compile(r"^\s*(?:std::)?unordered_set\s*<\s*int\s*>\s*(\w+)\b")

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
    """Return [(name, kind)] for tracked-type declarations on this line.

    Kinds: 'int' (any integral), 'dbl' (double/float), 'str' (string),
           'vec_int' (vector<int>), 'map_ii', 'map_si', 'set_i', 'uset_i'.
    """
    decls: List[Tuple[str, str]] = []
    # int x;  /  long x = 5;  /  long long x = 0, y = 1;
    m = _INT_LINE_RE.match(stripped)
    if m:
        for part in _split_top_level(m.group(1), ","):
            nm = re.match(r"\s*[&*]?\s*(\w+)", part.strip())
            if nm and nm.group(1) not in _RESERVED:
                decls.append((nm.group(1), "int"))
        return decls
    # double x;  /  float x = 1.5;
    m = _DBL_LINE_RE.match(stripped)
    if m:
        for part in _split_top_level(m.group(1), ","):
            nm = re.match(r"\s*(\w+)", part.strip())
            if nm and nm.group(1) not in _RESERVED:
                decls.append((nm.group(1), "dbl"))
        return decls
    # string x;  /  string a, b;
    m = _STR_LINE_RE.match(stripped)
    if m:
        for part in _split_top_level(m.group(1), ","):
            nm = re.match(r"\s*(\w+)", part.strip())
            if nm and nm.group(1) not in _RESERVED:
                decls.append((nm.group(1), "str"))
        return decls
    # string s = "..."  /  string s("...")
    m = _STR_INIT_RE.match(stripped)
    if m:
        return [(m.group(1), "str")]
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
    # Maps and sets
    m = _MAP_II_RE.match(stripped)
    if m:
        return [(m.group(1), "map_ii")]
    m = _MAP_SI_RE.match(stripped)
    if m:
        return [(m.group(1), "map_si")]
    m = _SET_I_RE.match(stripped)
    if m:
        return [(m.group(1), "set_i")]
    m = _USET_I_RE.match(stripped)
    if m:
        return [(m.group(1), "uset_i")]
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
        # vector<int> / vector<int>& / const vector<int>&
        vm = re.match(r"(?:const\s+)?(?:std::)?vector\s*<\s*int\s*>\s*[&*]?\s*(\w+)\s*(?:=.*)?$", p)
        if vm:
            out.append((vm.group(1), "vec_int"))
            continue
        # string / string& / const string&
        sm = re.match(r"(?:const\s+)?(?:std::)?string\s*[&*]?\s*(\w+)\s*(?:=.*)?$", p)
        if sm:
            out.append((sm.group(1), "str"))
            continue
        # double / float
        dm = re.match(r"(?:const\s+)?(?:double|float)\s*[&*]?\s*(\w+)\s*(?:=.*)?$", p)
        if dm:
            out.append((dm.group(1), "dbl"))
            continue
        # int / long / long long / short (and unsigned/signed prefixes)
        im = re.match(
            r"(?:const\s+)?(?:unsigned\s+|signed\s+)?(?:long\s+long|long|short|int)\s*[&*]?\s*(\w+)\s*(?:=.*)?$",
            p,
        )
        if im:
            out.append((im.group(1), "int"))
    return out


def _snapshot_call(in_scope: List[Tuple[str, str, int]]) -> str:
    """Inline C++ statement that emits one marker per in-scope variable."""
    parts: List[str] = []
    for nm, kind, _depth in in_scope:
        if kind == "int":
            parts.append(f'__fc_int__("{nm}", (long long)({nm}));')
        elif kind == "dbl":
            parts.append(f'__fc_dbl__("{nm}", (double)({nm}));')
        elif kind == "str":
            parts.append(f'__fc_str__("{nm}", {nm});')
        elif kind == "vec_int":
            parts.append(f'__fc_vec__("{nm}", {nm});')
        elif kind == "map_ii":
            parts.append(f'__fc_map_ii__("{nm}", {nm});')
        elif kind == "map_si":
            parts.append(f'__fc_map_si__("{nm}", {nm});')
        elif kind == "set_i":
            parts.append(f'__fc_set_i__("{nm}", {nm});')
        elif kind == "uset_i":
            parts.append(f'__fc_uset_i__("{nm}", {nm});')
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
        # Try to extract loop total from `cond` like `i < n` or `i >= 0`.
        cond_clean = cond.strip()
        total_expr = "-1LL"
        cm = re.search(r"\w+\s*(<=|>=|<|>)\s*(.+?)\s*$", cond_clean)
        if cm:
            op, bound = cm.group(1), cm.group(2).strip()
            if op == "<":
                total_expr = f"(long long)({bound})"
            elif op == "<=":
                total_expr = f"(long long)(({bound}) + 1)"
            elif op in (">", ">="):
                # Descending loop — count = init_expr - bound (+1 if >=).
                init_m = re.search(r"=\s*(.+?)\s*$", init.strip())
                if init_m:
                    init_expr = init_m.group(1).strip()
                    if op == ">":
                        total_expr = f"(long long)(({init_expr}) - ({bound}))"
                    else:  # >=
                        total_expr = f"(long long)(({init_expr}) - ({bound}) + 1)"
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
    loop_open_depths: List[int] = []
    brace_depth = 0
    prev_nonblank = ""

    # Precompute: for each line index (0-based), does the next non-blank line
    # start with `else`?  Used to avoid injecting a marker that would orphan an
    # else clause (e.g. on inline `if(cond) stmt;` lines).
    next_is_else = [False] * len(lines)
    next_nonblank: List[str] = []
    last = ""
    for i in range(len(lines) - 1, -1, -1):
        s = lines[i].strip()
        next_nonblank.append(last)
        if s:
            last = s
    next_nonblank.reverse()
    for i, nxt in enumerate(next_nonblank):
        if re.match(r"^\s*else\b", nxt):
            next_is_else[i] = True

    for idx, raw in enumerate(lines, start=1):
        line = raw
        stripped = line.strip()
        opens = stripped.count("{")
        closes = stripped.count("}")
        depth_after = brace_depth + opens - closes
        indent = line[: len(line) - len(line.lstrip())]

        loop_info = _parse_loop_header(stripped, idx)
        if loop_info is not None:
            name, total_expr, _kind = loop_info
            out.append(f'{indent}__fc_loop_enter("{name}", {total_expr});')

        out.append(line)

        if loop_info is not None:
            out.append(f"{indent}__fc_loop_iter();")
            loop_open_depths.append(depth_after)

        while loop_open_depths and depth_after < loop_open_depths[-1]:
            loop_open_depths.pop()
            out.append(f"{indent}__fc_loop_exit();")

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

        if depth_after < brace_depth + opens:
            in_scope = [v for v in in_scope if v[2] <= depth_after]
        brace_depth = depth_after

        skip_inject = (
            depth_after <= 0
            or not stripped
            or _SKIP_RE.match(stripped)
            or _FUNC_SIG_RE.match(stripped)
            or not (stripped.endswith(";") or stripped.endswith("}"))
            or _UNBRACED_CTRL_RE.match(prev_nonblank)
            # Don't break an inline `if (cond) stmt;` / `else stmt;` pair: if
            # the very next non-blank line starts with `else`, this line is
            # part of an if/else chain and we must not insert any statement
            # between them.
            or next_is_else[idx - 1]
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
    r"|<<FD:([A-Za-z_]\w*)=([^>]+?)>>"             # 7: dbl name, 8: dbl literal
    r"|<<FS:([A-Za-z_]\w*)=\"([^\"]*)\">>"         # 9: str name, 10: escaped str
    r"|<<FA:([A-Za-z_]\w*)=\[([^\]]*)\]>>"         # 11: array name, 12: comma ints
    r"|<<FH:([A-Za-z_]\w*)=\{([^}]*)\}>>"          # 13: map name, 14: k:v pairs
    r"|<<FT:([A-Za-z_]\w*)=\{([^}]*)\}>>"          # 15: set name, 16: items
)


def _unescape_str(s: str) -> str:
    return re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), s)


def _parse_events(stderr: str, max_steps: int = 2000):
    steps: List[Dict[str, Any]] = []
    current: Dict[str, Any] | None = None
    seen_names: set = set()

    def _add_var(name: str, value, kind: str = "primitive"):
        if current is None or name in seen_names:
            return
        seen_names.add(name)
        current["variables"].append({"name": name, "value": value, "scope": "local", "kind": kind})
        current["call_stack"][0]["locals"][name] = value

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
                "maps": [],
                "sets": [],
                "call_stack": [{"function": "<main>", "line": ln, "locals": {}}],
                "console": "",
                "recursion_depth": 0,
                "note": None,
            }
            seen_names = set()
        elif m.group(2) is not None and current is not None:
            iter_n = int(m.group(3))
            total = int(m.group(4))
            current["loop"] = {
                "name": m.group(2),
                "current": max(0, iter_n - 1),
                "total": total,
            }
        elif m.group(5) is not None:
            _add_var(m.group(5), int(m.group(6)), "int")
        elif m.group(7) is not None:
            try:
                _add_var(m.group(7), float(m.group(8)), "dbl")
            except ValueError:
                _add_var(m.group(7), m.group(8), "dbl")
        elif m.group(9) is not None:
            _add_var(m.group(9), _unescape_str(m.group(10)), "str")
        elif m.group(11) is not None and current is not None:
            name, raw = m.group(11), m.group(12)
            if name in seen_names:
                continue
            seen_names.add(name)
            elements = [int(x) for x in raw.split(",")] if raw else []
            current["arrays"].append({"name": name, "elements": elements})
        elif m.group(13) is not None and current is not None:
            name, raw = m.group(13), m.group(14)
            if name in seen_names:
                continue
            seen_names.add(name)
            entries = []
            if raw:
                for pair in raw.split(","):
                    if ":" in pair:
                        k, v = pair.split(":", 1)
                        # Strip quotes for string keys.
                        if k.startswith('"') and k.endswith('"'):
                            k = _unescape_str(k[1:-1])
                        try:
                            v_parsed = int(v)
                        except ValueError:
                            v_parsed = v
                        entries.append({"key": k, "value": v_parsed})
            current["maps"].append({"name": name, "entries": entries})
        elif m.group(15) is not None and current is not None:
            name, raw = m.group(15), m.group(16)
            if name in seen_names:
                continue
            seen_names.add(name)
            items = [int(x) for x in raw.split(",")] if raw else []
            current["sets"].append({"name": name, "items": items})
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
                    "line": 1, "variables": [], "arrays": [], "maps": [], "sets": [],
                    "call_stack": [{"function": "<main>", "line": 1, "locals": {}}],
                    "console": stdout, "recursion_depth": 0,
                    "note": "Instrumentation skipped (complex C++ constructs). Showing program output only.",
                }],
                "error": err, "truncated": False, "instrumented": False,
                "flow_graph": build_cpp_flow_graph(code),
            }

        steps = _parse_events(stderr, max_steps=2000)

        if not steps:
            return {
                "language": "cpp", "title": "Your C++ code", "code": code,
                "steps": [{
                    "line": 1, "variables": [], "arrays": [], "maps": [], "sets": [],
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
