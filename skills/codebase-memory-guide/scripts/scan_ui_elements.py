#!/usr/bin/env python3
"""确定性 UI 交互入口与静态可见性/API/防连点信号扫描脚本（支持 HTML/JSX/TSX/Vue/Svelte）。

零分母语义约定：
- interactive_rate（占比指标）：total_elements == 0 时返回 0.0。
- accessible_label_coverage（合规通过率）：interactive_inputs == 0 时无缺口，返回 1.0。
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _internal.contracts import (  # noqa: E402
    EXIT_INPUT_ERROR,
    EXIT_OK,
    ElementClassification,
    ElementEntry,
    FormControlClassification,
    FormControlEntry,
    FormControlsReport,
    UiScanResult,
    emit_error,
)
from _internal.fs_utils import is_binary_file, is_test_file, iter_source_files  # noqa: E402
from _internal.ui_classifiers import (  # noqa: E402
    LABEL_FOR_RE,
    classify_element,
    classify_form_control,
)
from _internal.ui_lexer import (  # noqa: E402
    collect_function_bodies,
    extract_opening_tags,
    has_enclosing_label,
    has_multiline_conditional,
)

UI_MARKUP_EXTS: frozenset[str] = frozenset({".html", ".htm", ".jsx", ".tsx", ".vue", ".svelte"})
STATIC_LIMITATIONS: tuple[str, ...] = (
    "CSS computed occlusion/overlap (z-index, overflow, getBoundingClientRect) requires browser runtime QA.",
    "Conditional visibility evaluation, schema resolver validation, and live HTTP 2xx/4xx/timeout API responses require browser/E2E verification.",
)

__all__ = [
    "UI_MARKUP_EXTS",
    "is_binary_file",
    "is_test_file",
    "collect_function_bodies",
    "has_enclosing_label",
    "has_multiline_conditional",
    "extract_opening_tags",
    "classify_element",
    "classify_form_control",
    "scan_ui_target",
    "main",
]


@dataclass
class _UiScanAccumulator:
    """聚合单次 UI 扫描中的触发器、表单控件与缺口计数。"""

    max_elements: int
    categories: dict[str, int] = field(default_factory=lambda: {
        "no_interaction_hidden_or_disabled": 0,
        "no_interaction_conditional": 0,
        "no_interaction_visible_static": 0,
        "interactive_with_api_ref": 0,
        "interactive_no_api_ref": 0,
        "interactive_potential_bug": 0,
    })
    form_categories: dict[str, int] = field(default_factory=lambda: {
        "hidden_or_disabled": 0,
        "uncontrolled_or_unbound": 0,
        "bound_no_validation": 0,
        "bound_with_constraints": 0,
        "non_text_control": 0,
    })
    elements: list[ElementEntry] = field(default_factory=list)
    form_elements: list[FormControlEntry] = field(default_factory=list)
    scanned_files: int = 0
    skipped_tests: int = 0
    a11y_gaps: int = 0
    async_guard_gaps: int = 0
    non_button_async_gaps: int = 0
    detected_input_tags: int = 0
    elements_truncated: bool = False
    inputs_truncated: bool = False
    input_missing_label_gaps: int = 0
    input_placeholder_only_gaps: int = 0
    input_finite_set_candidates: int = 0
    input_validation_gaps: int = 0

    def record_trigger(self, fpath: Path, lineno: int, info: ElementClassification) -> None:
        """累计一条交互触发器分类结果与缺口计数。"""
        self.categories[info["category"]] += 1
        if info["a11y_missing_label"]:
            self.a11y_gaps += 1
        if info["async_guard_missing"]:
            self.async_guard_gaps += 1
        if info["non_button_async_action"]:
            self.non_button_async_gaps += 1
        if len(self.elements) < self.max_elements:
            self.elements.append({
                "file": str(fpath),
                "line": lineno,
                "tag": info["tag"],
                "has_handler": info["has_handler"],
                "handler_name": info["handler_name"],
                "category": info["category"],
                "async_guard_missing": info["async_guard_missing"],
                "non_button_async_action": info["non_button_async_action"],
                "a11y_missing_label": info["a11y_missing_label"],
            })
        else:
            self.elements_truncated = True

    def record_input(self, fpath: Path, lineno: int, finfo: FormControlClassification) -> None:
        """累计一条表单输入控件分类结果与缺口计数。"""
        self.form_categories[finfo["category"]] += 1
        if finfo["missing_accessible_label"]:
            self.input_missing_label_gaps += 1
        if finfo["placeholder_only_label"]:
            self.input_placeholder_only_gaps += 1
        if finfo["finite_set_select_candidate"]:
            self.input_finite_set_candidates += 1
        if finfo["validation_or_error_gap"]:
            self.input_validation_gaps += 1
        if len(self.form_elements) < self.max_elements:
            self.form_elements.append({
                "file": str(fpath),
                "line": lineno,
                "tag": finfo["tag"],
                "category": finfo["category"],
                "has_binding": finfo["has_binding"],
                "has_constraint": finfo["has_constraint"],
                "missing_accessible_label": finfo["missing_accessible_label"],
                "placeholder_only_label": finfo["placeholder_only_label"],
                "finite_set_select_candidate": finfo["finite_set_select_candidate"],
                "validation_or_error_gap": finfo["validation_or_error_gap"],
            })
        else:
            self.inputs_truncated = True

    def build_form_report(self) -> FormControlsReport:
        """生成 form_controls 聚合报告（零交互输入时覆盖率语义保持 1.0）。"""
        total_inputs = sum(self.form_categories.values())
        interactive_inputs = (
            total_inputs - self.form_categories["hidden_or_disabled"] - self.form_categories["non_text_control"]
        )
        coverage = (
            round((interactive_inputs - self.input_missing_label_gaps) / interactive_inputs, 4)
            if interactive_inputs
            else 1.0
        )
        return {
            "total_inputs": total_inputs,
            "interactive_inputs": interactive_inputs,
            "accessible_label_coverage": coverage,
            "missing_label_gaps": self.input_missing_label_gaps,
            "placeholder_only_gaps": self.input_placeholder_only_gaps,
            "finite_set_select_candidates": self.input_finite_set_candidates,
            "validation_or_error_gaps": self.input_validation_gaps,
            "categories": self.form_categories,
            "elements": self.form_elements,
            "truncated": self.inputs_truncated,
        }


def _scan_ui_file(
    fpath: Path,
    acc: _UiScanAccumulator,
    *,
    emit_form: bool,
    inputs_only: bool,
) -> None:
    """扫描单个前端标记文件并将结果写入聚合器。"""
    try:
        text = fpath.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return

    acc.scanned_files += 1
    fn_bodies, async_fns = collect_function_bodies(text)
    lines = text.splitlines()
    label_for_ids = {m.group(1) for m in LABEL_FOR_RE.finditer(text)} if emit_form else set()
    trigger_tags, input_tags = extract_opening_tags(text)
    acc.detected_input_tags += len(input_tags)

    if not inputs_only:
        for tag in trigger_tags:
            info = classify_element(
                tag.raw_tag,
                tag.attrs,
                has_multiline_conditional(lines, tag.lineno),
                fn_bodies,
                async_fns,
            )
            acc.record_trigger(fpath, tag.lineno, info)

    if emit_form:
        for tag in input_tags:
            finfo = classify_form_control(
                tag.raw_tag,
                tag.attrs,
                has_enclosing_label(lines, tag.lineno),
                label_for_ids,
            )
            acc.record_input(fpath, tag.lineno, finfo)


def scan_ui_target(
    target: Path,
    max_elements: int = 300,
    include_inputs: bool = False,
    inputs_only: bool = False,
    include_tests: bool = False,
) -> UiScanResult:
    """扫描目标目录中的前端交互标签（以及可选表单输入控件）并统计静态覆盖率。"""
    acc = _UiScanAccumulator(max_elements=max_elements)
    emit_form = include_inputs or inputs_only

    for fpath in iter_source_files(target):
        if fpath.suffix.lower() not in UI_MARKUP_EXTS:
            continue
        if (not include_tests) and target.is_dir() and is_test_file(fpath):
            acc.skipped_tests += 1
            continue
        if is_binary_file(fpath):
            continue
        _scan_ui_file(fpath, acc, emit_form=emit_form, inputs_only=inputs_only)

    total = sum(acc.categories.values())
    interactive_total = (
        acc.categories["interactive_with_api_ref"]
        + acc.categories["interactive_no_api_ref"]
        + acc.categories["interactive_potential_bug"]
    )
    payload: UiScanResult = {
        "target": str(target),
        "scanned_files": acc.scanned_files,
        "skipped_tests": acc.skipped_tests,
        "total_elements": total,
        "interactive_total": interactive_total,
        "interactive_rate": round(interactive_total / total, 4) if total else 0.0,
        "a11y_label_gaps": acc.a11y_gaps,
        "async_guard_missing_gaps": acc.async_guard_gaps,
        "non_button_async_gaps": acc.non_button_async_gaps,
        "categories": acc.categories,
        "elements": acc.elements,
        "truncated": acc.elements_truncated,
        "detected_input_tags": acc.detected_input_tags,
        "runtime_verification_required": True,
        "static_limitations": list(STATIC_LIMITATIONS),
    }
    if emit_form:
        payload["form_controls"] = acc.build_form_report()
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Static UI interactive element & form-control coverage scanner.")
    parser.add_argument("target", help="Frontend file or directory to scan")
    parser.add_argument("--max-elements", type=int, default=300, help="Max element entries to emit")
    parser.add_argument("--include-inputs", action="store_true", help="Include <input>/<textarea>/<select> form-control scan")
    parser.add_argument("--inputs-only", action="store_true", help="Scan form inputs only (omit button/a/link/i/img elements)")
    parser.add_argument("--include-tests", action="store_true", help="Include test files in UI scan")
    args = parser.parse_args()

    target = Path(args.target)
    if not target.exists():
        emit_error(f"Target path does not exist: {args.target}")
        return EXIT_INPUT_ERROR

    result = scan_ui_target(
        target,
        max_elements=max(1, args.max_elements),
        include_inputs=args.include_inputs,
        inputs_only=args.inputs_only,
        include_tests=args.include_tests,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
