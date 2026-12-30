#!/usr/bin/env python3
"""可选 Python AST 代码形态与类型收敛静态体检脚本（辅助 arch / audit / pattern 场景）。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _internal.contracts import (  # noqa: E402
    EXIT_INPUT_ERROR,
    EXIT_OK,
    CodeShapeScanResult,
    CodeShapeThresholds,
    emit_error,
)
from _internal.fs_utils import is_binary_file, is_test_file, iter_source_files  # noqa: E402
from _internal.py_shape import (  # noqa: E402
    ShapeAccumulator,
    collect_duplicate_types,
    scan_python_file,
)

DEFAULT_THRESHOLDS: CodeShapeThresholds = {
    "max_file_lines": 300,
    "max_fn_lines": 60,
    "max_fn_cc": 15,
    "max_nesting": 4,
    "max_params": 5,
    "tiny_fn_lines": 3,
}


def scan_code_shape(
    target: Path,
    *,
    thresholds: CodeShapeThresholds | None = None,
    max_findings: int = 100,
    include_tests: bool = False,
) -> CodeShapeScanResult:
    """对目标 Python 文件或目录执行 AST 形态与类型收敛静态扫描。"""
    resolved: CodeShapeThresholds = thresholds if thresholds is not None else {
        "max_file_lines": DEFAULT_THRESHOLDS["max_file_lines"],
        "max_fn_lines": DEFAULT_THRESHOLDS["max_fn_lines"],
        "max_fn_cc": DEFAULT_THRESHOLDS["max_fn_cc"],
        "max_nesting": DEFAULT_THRESHOLDS["max_nesting"],
        "max_params": DEFAULT_THRESHOLDS["max_params"],
        "tiny_fn_lines": DEFAULT_THRESHOLDS["tiny_fn_lines"],
    }
    acc = ShapeAccumulator(thresholds=resolved, max_findings=max(1, max_findings))

    for fpath in iter_source_files(target):
        if fpath.suffix.lower() != ".py":
            continue
        if (not include_tests) and target.is_dir() and is_test_file(fpath):
            acc.skipped_tests += 1
            continue
        if is_binary_file(fpath):
            acc.skipped_binary += 1
            continue
        scan_python_file(fpath, acc)

    duplicates = collect_duplicate_types(acc.type_defs)
    acc.counts["duplicate_type_names"] = len(duplicates)
    acc.monolith_files.sort(key=lambda item: (item["lines"], item["max_fn_cc"]), reverse=True)
    return {
        "target": str(target),
        "scanned_files": acc.scanned_files,
        "skipped_binary": acc.skipped_binary,
        "skipped_tests": acc.skipped_tests,
        "skipped_parse_errors": acc.skipped_parse_errors,
        "thresholds": resolved,
        "counts": acc.counts,
        "monolith_files": acc.monolith_files,
        "function_smells": acc.function_smells,
        "weak_type_signals": acc.weak_type_signals,
        "duplicate_type_names": duplicates,
        "truncated": acc.truncated,
    }


def _build_thresholds(args: argparse.Namespace) -> CodeShapeThresholds:
    """从 CLI 参数构造类型化的静态阈值对象。"""
    return {
        "max_file_lines": max(1, args.max_file_lines),
        "max_fn_lines": max(1, args.max_fn_lines),
        "max_fn_cc": max(1, args.max_fn_cc),
        "max_nesting": max(1, args.max_nesting),
        "max_params": max(1, args.max_params),
        "tiny_fn_lines": max(1, args.tiny_fn_lines),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Optional Python AST code-shape and type-convergence scanner.")
    parser.add_argument("target", help="Python file or directory to scan")
    parser.add_argument("--max-file-lines", type=int, default=DEFAULT_THRESHOLDS["max_file_lines"], help="Monolith file line threshold")
    parser.add_argument("--max-fn-lines", type=int, default=DEFAULT_THRESHOLDS["max_fn_lines"], help="Long function line threshold")
    parser.add_argument("--max-fn-cc", type=int, default=DEFAULT_THRESHOLDS["max_fn_cc"], help="Cyclomatic complexity threshold")
    parser.add_argument("--max-nesting", type=int, default=DEFAULT_THRESHOLDS["max_nesting"], help="Max control-flow nesting depth")
    parser.add_argument("--max-params", type=int, default=DEFAULT_THRESHOLDS["max_params"], help="Parameter count threshold")
    parser.add_argument("--tiny-fn-lines", type=int, default=DEFAULT_THRESHOLDS["tiny_fn_lines"], help="Tiny function line threshold")
    parser.add_argument("--max-findings", type=int, default=100, help="Max smell/weak-type entries to emit")
    parser.add_argument("--include-tests", action="store_true", help="Include test files in shape scan")
    args = parser.parse_args()

    target = Path(args.target)
    if not target.exists():
        emit_error(f"Target path does not exist: {args.target}")
        return EXIT_INPUT_ERROR

    result = scan_code_shape(
        target,
        thresholds=_build_thresholds(args),
        max_findings=max(1, args.max_findings),
        include_tests=args.include_tests,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
