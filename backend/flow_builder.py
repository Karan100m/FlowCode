"""Builds a cinematic flow graph from Python source via the `ast` module.

Returns a list of node descriptors keyed by source line so the frontend can
position them and animate transitions. Decision nodes (`if`, `for`, `while`)
carry their condition text so the UI can reveal-operands → compare → pulse the
chosen branch.

Phase 1 layout: vertical stack ordered by source line; indent level determines
horizontal offset. Sufficient for the cinematic single-focus animation. A
richer DAG layout (true/false columns, loop back-edges) lands in Phase 2.
"""
from __future__ import annotations
import ast
from typing import Any, Dict, List


def _label(node: ast.AST, src_line: str) -> str:
    src = (src_line or "").strip()
    if len(src) > 60:
        src = src[:57] + "…"
    return src or type(node).__name__


def _kind(node: ast.AST) -> str:
    return {
        ast.If: "if",
        ast.For: "for",
        ast.While: "while",
        ast.FunctionDef: "func",
        ast.AsyncFunctionDef: "func",
        ast.Return: "return",
        ast.Assign: "assign",
        ast.AugAssign: "assign",
        ast.Expr: "expr",
        ast.Call: "call",
    }.get(type(node), "stmt")


def _condition_text(node: ast.AST, src_line: str) -> str | None:
    try:
        if isinstance(node, (ast.If, ast.While)):
            return ast.unparse(node.test)
        if isinstance(node, ast.For):
            return f"{ast.unparse(node.target)} in {ast.unparse(node.iter)}"
    except Exception:
        pass
    return (src_line or "").strip() or None


def build_flow_graph(code: str) -> List[Dict[str, Any]]:
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    src_lines = code.split("\n")
    nodes: List[Dict[str, Any]] = []
    seen_lines = set()

    def visit(node: ast.AST, depth: int):
        ln = getattr(node, "lineno", None)
        if ln and ln not in seen_lines and isinstance(node, ast.stmt):
            seen_lines.add(ln)
            src_line = src_lines[ln - 1] if ln - 1 < len(src_lines) else ""
            kind = _kind(node)
            nodes.append({
                "id": f"n{ln}",
                "line": ln,
                "kind": kind,
                "label": _label(node, src_line),
                "indent": depth,
                "condition": _condition_text(node, src_line) if kind in ("if", "for", "while") else None,
            })
        for child in ast.iter_child_nodes(node):
            inc = 1 if isinstance(node, (ast.If, ast.For, ast.While,
                                         ast.FunctionDef, ast.AsyncFunctionDef)) else 0
            visit(child, depth + inc)

    visit(tree, 0)
    nodes.sort(key=lambda n: n["line"])
    return nodes
