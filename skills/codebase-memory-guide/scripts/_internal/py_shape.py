"""Python AST 代码形态分析与类型收敛检测核心（纯标准库，无副作用）。"""

from __future__ import annotations

import ast
import io
import re
import tokenize
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from _internal.contracts import (
    CodeShapeCounts,
    CodeShapeThresholds,
    DuplicateTypeEntry,
    FunctionSmellEntry,
    MonolithFileEntry,
    WeakTypeSignal,
)

BRANCH_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.ExceptHandler,
    ast.With,
    ast.AsyncWith,
    ast.IfExp,
    ast.comprehension,
)
NESTING_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)
TYPE_IGNORE_RE = re.compile(r"#\s*type:\s*ignore\b")
TYPED_BASE_NAMES: frozenset[str] = frozenset({"TypedDict", "NamedTuple", "Protocol", "Enum"})
WEAK_ANN_NAMES: frozenset[str] = frozenset({"Any", "Dict", "dict"})

FnNode = ast.FunctionDef | ast.AsyncFunctionDef


@dataclass
class ShapeAccumulator:
    """聚合单次 Python AST 体检的计数、命中项与跨文件类型定义索引。"""

    thresholds: CodeShapeThresholds
    max_findings: int
    scanned_files: int = 0
    skipped_binary: int = 0
    skipped_tests: int = 0
    skipped_parse_errors: int = 0
    truncated: bool = False
    counts: CodeShapeCounts = field(default_factory=lambda: {
        "monolith_files": 0,
        "long_functions": 0,
        "complex_functions": 0,
        "deep_nesting_functions": 0,
        "high_param_functions": 0,
        "tiny_functions": 0,
        "untyped_functions": 0,
        "weak_type_hits": 0,
        "duplicate_type_names": 0,
    })
    monolith_files: list[MonolithFileEntry] = field(default_factory=list)
    function_smells: list[FunctionSmellEntry] = field(default_factory=list)
    weak_type_signals: list[WeakTypeSignal] = field(default_factory=list)
    type_defs: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))

    def add_smell(self, entry: FunctionSmellEntry) -> None:
        if len(self.function_smells) < self.max_findings:
            self.function_smells.append(entry)
        else:
            self.truncated = True

    def add_weak_type(self, signal: WeakTypeSignal) -> None:
        self.counts["weak_type_hits"] += 1
        if len(self.weak_type_signals) < self.max_findings:
            self.weak_type_signals.append(signal)
        else:
            self.truncated = True


def _cyclomatic_complexity(node: ast.AST) -> int:
    """计算函数 AST 的近似圈复杂度。"""
    score = 1
    for child in ast.walk(node):
        if isinstance(child, BRANCH_NODES):
            score += 1
        elif isinstance(child, ast.BoolOp):
            score += max(0, len(child.values) - 1)
    return score


def _max_nesting_depth(node: ast.AST) -> int:
    """计算单个函数体内部的最大控制流嵌套深度（不穿入嵌套函数/类）。"""
    def _walk(cur: ast.AST, depth: int) -> int:
        best = depth
        for child in ast.iter_child_nodes(cur):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            next_depth = depth + 1 if isinstance(child, NESTING_NODES) else depth
            best = max(best, _walk(child, next_depth))
        return best

    return _walk(node, 0)


def _param_typing_stats(fn: FnNode) -> tuple[int, int]:
    """统计除 self/cls 外的 (已注解参数数, 总参数数)。"""
    args = [a for a in (fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs) if a.arg not in ("self", "cls")]
    if fn.args.vararg is not None:
        args.append(fn.args.vararg)
    if fn.args.kwarg is not None:
        args.append(fn.args.kwarg)
    return sum(1 for a in args if a.annotation is not None), len(args)


def _expr_tail_name(node: ast.AST) -> str | None:
    """提取 Name/Attribute/Call 表达式的末尾标识名。"""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Call):
        return _expr_tail_name(node.func)
    return None


def _is_typed_model_class(cls: ast.ClassDef) -> bool:
    """判断类定义是否属于 TypedDict/NamedTuple/Protocol/Enum 或 dataclass。"""
    has_base = any(_expr_tail_name(b) in TYPED_BASE_NAMES for b in cls.bases)
    has_dataclass = any(_expr_tail_name(d) == "dataclass" for d in cls.decorator_list)
    return has_base or has_dataclass


def _count_imports(tree: ast.Module) -> int:
    """统计模块顶层导入目标总数。"""
    return sum(len(stmt.names) for stmt in tree.body if isinstance(stmt, (ast.Import, ast.ImportFrom)))


def _collect_comment_type_ignores(src: str, rel: str, acc: ShapeAccumulator) -> None:
    """通过 tokenize 仅检查真实 COMMENT token，避免误报字符串或 docstring 内的字面量。"""
    try:
        tokens = tokenize.generate_tokens(io.StringIO(src).readline)
        for tok in tokens:
            if tok.type == tokenize.COMMENT and TYPE_IGNORE_RE.search(tok.string):
                acc.add_weak_type({
                    "file": rel,
                    "line": tok.start[0],
                    "kind": "type_ignore",
                    "detail": tok.string.strip()[:80],
                })
    except tokenize.TokenError:
        return


def _collect_annotation_weak_types(expr: ast.AST | None, rel: str, acc: ShapeAccumulator) -> None:
    """递归检查类型注解中的裸 dict/Dict 与 Any 信号。"""
    if expr is None:
        return
    if isinstance(expr, ast.Subscript):
        # 仅检查下标内部参数（如 dict[str, Any] 检出 Any，不误报已参数化的 dict）
        _collect_annotation_weak_types(expr.slice, rel, acc)
        return
    name = _expr_tail_name(expr)
    if isinstance(expr, (ast.Name, ast.Attribute)) and name in WEAK_ANN_NAMES:
        kind = "any_annotation" if name == "Any" else "bare_dict_annotation"
        acc.add_weak_type({"file": rel, "line": getattr(expr, "lineno", 1), "kind": kind, "detail": name})
        return
    for child in ast.iter_child_nodes(expr):
        _collect_annotation_weak_types(child, rel, acc)


def _evaluate_function(fn: FnNode, rel: str, acc: ShapeAccumulator) -> tuple[int, int]:
    """评估单个函数的行数、复杂度、嵌套、参数数与类型注解覆盖，返回 (lines, cc)。"""
    th = acc.thresholds
    lines = (fn.end_lineno or fn.lineno) - fn.lineno + 1
    cc = _cyclomatic_complexity(fn)
    nesting = _max_nesting_depth(fn)
    annotated, total_params = _param_typing_stats(fn)
    has_ret = fn.returns is not None

    reasons: list[str] = []
    if lines >= th["max_fn_lines"]:
        reasons.append("long_function")
        acc.counts["long_functions"] += 1
    if cc >= th["max_fn_cc"]:
        reasons.append("high_complexity")
        acc.counts["complex_functions"] += 1
    if nesting >= th["max_nesting"]:
        reasons.append("deep_nesting")
        acc.counts["deep_nesting_functions"] += 1
    if total_params >= th["max_params"]:
        reasons.append("high_params")
        acc.counts["high_param_functions"] += 1
    if 0 < lines <= th["tiny_fn_lines"]:
        reasons.append("tiny_function")
        acc.counts["tiny_functions"] += 1
    if annotated < total_params:
        reasons.append("untyped_params")
    if (not has_ret) and fn.name != "__init__":
        reasons.append("untyped_return")
    if "untyped_params" in reasons or "untyped_return" in reasons:
        acc.counts["untyped_functions"] += 1

    if reasons:
        acc.add_smell({
            "file": rel,
            "line": fn.lineno,
            "name": fn.name,
            "lines": lines,
            "cc": cc,
            "nesting": nesting,
            "params": total_params,
            "annotated_params": annotated,
            "has_return_annotation": has_ret,
            "reasons": reasons,
        })
    return lines, cc


def _inspect_fn_annotations(fn: FnNode, rel: str, acc: ShapeAccumulator) -> None:
    """检查函数参数与返回值注解中的弱类型信号。"""
    for arg in fn.args.posonlyargs + fn.args.args + fn.args.kwonlyargs:
        _collect_annotation_weak_types(arg.annotation, rel, acc)
    _collect_annotation_weak_types(fn.returns, rel, acc)


def _scan_ast_nodes(tree: ast.Module, rel: str, acc: ShapeAccumulator) -> tuple[int, int, int, int]:
    """遍历 AST 收集函数指标、弱类型信号与类型模型定义。"""
    class_count = 0
    fn_count = 0
    max_fn_lines = 0
    max_fn_cc = 0

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            class_count += 1
            if _is_typed_model_class(node):
                acc.type_defs[node.name].append(f"{rel}:{node.lineno}")
            continue
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fn_count += 1
            lines, cc = _evaluate_function(node, rel, acc)
            max_fn_lines = max(max_fn_lines, lines)
            max_fn_cc = max(max_fn_cc, cc)
            _inspect_fn_annotations(node, rel, acc)
            continue
        if isinstance(node, ast.AnnAssign):
            _collect_annotation_weak_types(node.annotation, rel, acc)
        elif isinstance(node, ast.Call) and _expr_tail_name(node.func) == "cast":
            acc.add_weak_type({"file": rel, "line": node.lineno, "kind": "cast_call", "detail": "cast(...)"})
    return class_count, fn_count, max_fn_lines, max_fn_cc


def scan_python_file(fpath: Path, acc: ShapeAccumulator) -> None:
    """读取并分析单个 Python 文件的代码形态与类型信号。"""
    try:
        src = fpath.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(fpath))
    except (OSError, UnicodeDecodeError, SyntaxError):
        acc.skipped_parse_errors += 1
        return

    acc.scanned_files += 1
    rel = str(fpath)
    _collect_comment_type_ignores(src, rel, acc)

    class_count, fn_count, max_fn_lines, max_fn_cc = _scan_ast_nodes(tree, rel, acc)
    file_lines = len(src.splitlines())
    if file_lines >= acc.thresholds["max_file_lines"]:
        acc.counts["monolith_files"] += 1
        acc.monolith_files.append({
            "file": rel,
            "lines": file_lines,
            "imports": _count_imports(tree),
            "symbols": class_count + fn_count,
            "classes": class_count,
            "functions": fn_count,
            "max_fn_lines": max_fn_lines,
            "max_fn_cc": max_fn_cc,
        })


def collect_duplicate_types(type_defs: dict[str, list[str]]) -> list[DuplicateTypeEntry]:
    """筛选在 2 处及以上定义的类型模型名称。"""
    return [
        {"name": name, "locations": locs}
        for name, locs in sorted(type_defs.items())
        if len(locs) >= 2
    ]
