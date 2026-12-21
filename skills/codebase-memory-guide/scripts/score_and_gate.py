#!/usr/bin/env python3
"""健康度评分与 CI 门禁退出码计算脚本。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _internal.contracts import (  # noqa: E402
    EXIT_GATE_FAIL,
    EXIT_INPUT_ERROR,
    EXIT_OK,
    TIER_BY_NAME,
    VALID_TIERS,
    GradeName,
    RiskLevel,
    ScoreGateResult,
    ScoreResult,
    emit_error,
)


def _resolve_grade(overall: int, p0: int) -> GradeName:
    """将总分与阻断项数量映射为健康度评级。"""
    if overall >= 90 and p0 == 0:
        return "Excellent"
    if overall >= 75 and p0 == 0:
        return "Good"
    return "Passing" if overall >= 60 else "Failing"


def _resolve_risk(overall: int, p0: int) -> RiskLevel:
    """将总分与阻断项数量映射为风险等级。"""
    if overall >= 80 and p0 == 0:
        return "Low"
    if overall >= 60:
        return "Medium"
    return "High" if overall >= 40 else "Critical"


def compute_score(p0: int, p1: int, p2: int, coverage_gaps: int, tier: str) -> ScoreResult:
    """根据 P0/P1/P2、覆盖盲区与 Tier 计算 0-100 健康分和风险等级。"""
    if min(p0, p1, p2, coverage_gaps) < 0:
        raise ValueError("Counts (p0, p1, p2, coverage_gaps) must be >= 0.")
    resolved_tier = TIER_BY_NAME.get(tier)
    if resolved_tier is None:
        raise ValueError(f"Invalid tier '{tier}'. Valid values: {', '.join(VALID_TIERS)}.")

    p0_penalty = p0 * 25
    p1_penalty = p1 * 8
    # 对低优先级 P2 设扣分上限 20，避免大量同类提示（如缺 disabled 防连点）将无 P0/P1 仓库压成 0 分
    p2_penalty = min(p2 * 2, 20)
    coverage_penalty = coverage_gaps * 5
    overall = max(0, min(100, 100 - (p0_penalty + p1_penalty + p2_penalty + coverage_penalty)))

    return {
        "overall": overall,
        "grade": _resolve_grade(overall, p0),
        "risk": _resolve_risk(overall, p0),
        "tier": resolved_tier,
        "counts": {"p0": p0, "p1": p1, "p2": p2, "coverage_gaps": coverage_gaps},
        "penalty_breakdown": {
            "p0_penalty": p0_penalty,
            "p1_penalty": p1_penalty,
            "p2_penalty": p2_penalty,
            "coverage_penalty": coverage_penalty,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Compute codebase inspection health score and CI gate.")
    parser.add_argument("--p0", type=int, required=True, help="P0 blocking findings count")
    parser.add_argument("--p1", type=int, default=0, help="P1 findings count")
    parser.add_argument("--p2", type=int, default=0, help="P2 findings count")
    parser.add_argument(
        "--coverage-gaps",
        type=int,
        default=0,
        help="Unresolved coverage gaps (0 if excluded paths were 100% verified locally; else 1 per unverified subtree/binary unit)",
    )
    parser.add_argument("--tier", default="verify", choices=VALID_TIERS, help="Evidence tier")
    parser.add_argument("--pass-threshold", type=int, default=75, help="Solo gate pass threshold (0-100)")
    parser.add_argument("--fail-on-p0", action="store_true", help="Fail gate whenever P0 > 0")
    parser.add_argument("--solo", action="store_true", help="Return exit code 1 when gate fails")
    args = parser.parse_args()

    if not (0 <= args.pass_threshold <= 100):
        emit_error(f"--pass-threshold must be 0..100, got {args.pass_threshold}")
        return EXIT_INPUT_ERROR

    try:
        score = compute_score(args.p0, args.p1, args.p2, args.coverage_gaps, args.tier)
    except ValueError as exc:
        emit_error(str(exc))
        return EXIT_INPUT_ERROR

    gate_passed = score["overall"] >= args.pass_threshold and not (args.fail_on_p0 and args.p0 > 0)
    payload: ScoreGateResult = {
        **score,
        "pass_threshold": args.pass_threshold,
        "fail_on_p0": bool(args.fail_on_p0),
        "gate_passed": gate_passed,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return EXIT_GATE_FAIL if (args.solo and not gate_passed) else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
