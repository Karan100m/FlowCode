"""C++ flow graph builder via libclang.

Mirrors backend/flow_builder.py for Python — walks the translation unit and
emits one node per statement-like cursor (assign/if/for/while/return/call/expr)
with line + indent + condition text for decision nodes.
"""
from __future__ import annotations
from typing import Any, Dict, List

try:
    import clang.cindex as cc
    _CK = cc.CursorKind
    _AVAILABLE = True
except Exception:
    _AVAILABLE = False

_KIND_MAP = {}
if _AVAILABLE:
    _KIND_MAP = {
        _CK.IF_STMT: "if",
        _CK.FOR_STMT: "for",
        _CK.WHILE_STMT: "while",
        _CK.DO_STMT: "while",
        _CK.CXX_FOR_RANGE_STMT: "for",
        _CK.SWITCH_STMT: "if",
        _CK.RETURN_STMT: "return",
        _CK.CALL_EXPR: "call",
        _CK.FUNCTION_DECL: "func",
        _CK.CXX_METHOD: "func",
        _CK.DECL_STMT: "assign",
        _CK.BINARY_OPERATOR: "assign",
        _CK.COMPOUND_ASSIGNMENT_OPERATOR: "assign",
    }


def _tokens(cursor, code_lines) -> str:
    try:
        line = cursor.location.line
        if 1 <= line <= len(code_lines):
            s = code_lines[line - 1].strip()
            return s[:60] + ("…" if len(s) > 60 else "")
    except Exception:
        pass
    return cursor.spelling or cursor.kind.name


def build_cpp_flow_graph(code: str) -> List[Dict[str, Any]]:
    if not _AVAILABLE:
        return []
    try:
        idx = cc.Index.create()
        tu = idx.parse("inp.cpp", unsaved_files=[("inp.cpp", code)],
                       args=["-std=c++17", "-x", "c++"])
    except Exception:
        return []
    code_lines = code.split("\n")
    nodes: List[Dict[str, Any]] = []
    seen = set()

    def visit(c, depth: int):
        try:
            if str(c.location.file) == "inp.cpp" and c.kind in _KIND_MAP:
                ln = c.location.line
                if ln and ln not in seen:
                    seen.add(ln)
                    kind = _KIND_MAP[c.kind]
                    label = _tokens(c, code_lines)
                    cond = None
                    if kind in ("if", "for", "while"):
                        kids = list(c.get_children())
                        if kids:
                            try:
                                cond = " ".join(t.spelling for t in kids[0].get_tokens())[:80]
                            except Exception:
                                cond = label
                    nodes.append({
                        "id": f"n{ln}",
                        "line": ln,
                        "kind": kind,
                        "label": label,
                        "indent": depth,
                        "condition": cond,
                    })
        except Exception:
            pass
        inc = 1 if (hasattr(c, "kind") and c.kind in (
            _CK.IF_STMT, _CK.FOR_STMT, _CK.WHILE_STMT, _CK.DO_STMT,
            _CK.CXX_FOR_RANGE_STMT, _CK.FUNCTION_DECL, _CK.CXX_METHOD,
            _CK.COMPOUND_STMT,
        )) else 0
        for ch in c.get_children():
            visit(ch, depth + inc)

    visit(tu.cursor, 0)
    nodes.sort(key=lambda n: n["line"])
    return nodes
