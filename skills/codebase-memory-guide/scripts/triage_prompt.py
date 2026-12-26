#!/usr/bin/env python3
"""Phase 0 自然语言 prompt 确定性初筛（仅给出路由提示，语义体检仍由 Agent 完成）。"""

from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _internal.contracts import (  # noqa: E402
    CLI_VALUE_FLAGS,
    EXIT_INPUT_ERROR,
    EXIT_OK,
    ScenarioName,
    TriageResult,
    TriageRoute,
    emit_error,
)
from validate_scope import parse_scenarios  # noqa: E402

DOC_TERMS_RE = re.compile(
    r"(?:readme|\badr\b|\bprd\b|\.md\b|文档|document|\bapi\s*doc|\bdag\b|工作流|workflow|文本)",
    re.IGNORECASE,
)
DOC_HYGIENE_TERMS_RE = re.compile(
    r"(?:残留|过渡|最终态|终态|借鉴|已落盘|空泛|无信息量|无意义|测试向|delta\s*bleed|stale\s*prose|legacy\s*text)",
    re.IGNORECASE,
)
QUALITY_TERMS_RE = re.compile(
    r"(?:逻辑|漏洞|章节|格式|完整|质量|冗余|排版|可读性|拼写|错别字|残留|过渡|最终态|终态|借鉴|已落盘|空泛|无信息量|无意义|测试向|completeness|structure|lint|proofread|typo|readability|clarity)",
    re.IGNORECASE,
)
CODE_COMPARE_RE = re.compile(
    r"(?:代码|对照|一致|漂移|模块|路由|端口|符号|后端|前端|接口|字段|死代码|孤立节点|孤立|遗留|依赖环|架构|\bcode\b|drift|symbol|route|endpoint|\bport\b|\bdto\b|\bschema\b|dead\s*code|orphan|isolated|\bcycle\b)",
    re.IGNORECASE,
)
PATH_LIKE_RE = re.compile(r"[\w.-]+/[\w./-]*")
VALUE_FLAGS = CLI_VALUE_FLAGS


def _first_positional(tokens: list[str]) -> str:
    """提取首个位置参数，正确跳过带值 flag（如 --scope src/）与布尔 flag。"""
    skip_next = False
    for tok in tokens:
        if skip_next:
            skip_next = False
            continue
        if tok in VALUE_FLAGS:
            skip_next = True
            continue
        if tok.startswith("--"):
            continue
        return tok
    return ""


def _resolve_route(prompt: str, scenarios: list[ScenarioName]) -> TriageRoute:
    """依据显式场景与文档质量关键词判定初筛路由提示。"""
    if scenarios:
        return "explicit_cli"
    if DOC_TERMS_RE.search(prompt) and QUALITY_TERMS_RE.search(prompt) and not CODE_COMPARE_RE.search(prompt):
        return "md_review"
    return "agent_triage"


def triage(prompt: str) -> TriageResult:
    """对用户输入 prompt 执行确定性分词与初步路由判断。"""
    try:
        tokens = shlex.split(prompt)
    except ValueError:
        tokens = prompt.split()
    tokens = [t for t in tokens if not t.startswith("/codebase-memory-guide")]
    has_scope = "--scope" in tokens or any(t.startswith("--scope=") for t in tokens) or bool(PATH_LIKE_RE.search(prompt))
    first = _first_positional(tokens)

    scenarios: list[ScenarioName] = []
    if first:
        try:
            scenarios = parse_scenarios(first)
        except ValueError:
            scenarios = []

    is_solo = "--solo" in tokens
    route = _resolve_route(prompt, scenarios)
    has_doc_hygiene = bool(DOC_HYGIENE_TERMS_RE.search(prompt))
    has_code_intent = bool(CODE_COMPARE_RE.search(prompt))
    # 当同时命中代码图谱意图与文档过渡残留/最终态意图时，提示 Phase 0 按双轨拆解
    suggested_dual_track = bool(route != "explicit_cli" and has_doc_hygiene and has_code_intent)
    return {
        "route": route,
        "scenarios": scenarios,
        "has_scope": has_scope,
        "has_doc_hygiene": has_doc_hygiene,
        "suggested_dual_track": suggested_dual_track,
        "solo": is_solo,
        "solo_missing_scenario": bool(is_solo and route != "explicit_cli"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Deterministic Phase 0 prompt pre-triage (routing hint only).")
    parser.add_argument("--prompt", required=True, help="Raw user prompt (including flags)")
    args = parser.parse_args()
    if not args.prompt.strip():
        emit_error("empty prompt")
        return EXIT_INPUT_ERROR
    print(json.dumps(triage(args.prompt), ensure_ascii=False, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
