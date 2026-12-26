#!/usr/bin/env python3
"""Phase 0 入参、场景与作用域校验门禁。"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _internal.contracts import (  # noqa: E402
    DEFAULT_SCENARIO_TIERS,
    EXIT_INPUT_ERROR,
    EXIT_OK,
    FORMAT_BY_NAME,
    FULL_SUITE_SCENARIOS,
    SCENARIO_BY_NAME,
    SCENARIO_PRESETS,
    TIER_BY_NAME,
    TIER_RANK,
    VALID_FORMATS,
    VALID_SCENARIOS,
    VALID_TIERS,
    ScenarioName,
    ScopeValidationResult,
    TierName,
    emit_error,
)

__all__ = [
    "VALID_SCENARIOS",
    "VALID_TIERS",
    "VALID_FORMATS",
    "FULL_SUITE_SCENARIOS",
    "SCENARIO_PRESETS",
    "DEFAULT_SCENARIO_TIERS",
    "TIER_RANK",
    "parse_scenarios",
    "resolve_default_tier",
    "validate_args",
    "main",
]


def parse_scenarios(raw: str) -> list[ScenarioName]:
    """解析单个、逗号分隔、预设别名或 full/all 场景别名。"""
    token = raw.strip().lower()
    if not token:
        raise ValueError("Empty scenario value.")
    if token in ("full", "all"):
        return list(FULL_SUITE_SCENARIOS)
    if token in SCENARIO_PRESETS:
        return list(SCENARIO_PRESETS[token])

    items = [part.strip().lower() for part in token.split(",") if part.strip()]
    if not items:
        raise ValueError("No valid scenarios provided.")

    expanded: list[str] = []
    for item in items:
        if item in ("full", "all"):
            expanded.extend(FULL_SUITE_SCENARIOS)
        elif item in SCENARIO_PRESETS:
            expanded.extend(SCENARIO_PRESETS[item])
        else:
            expanded.append(item)

    invalid = [item for item in expanded if item not in SCENARIO_BY_NAME]
    if invalid:
        valid_list = ", ".join(VALID_SCENARIOS)
        preset_list = ", ".join(SCENARIO_PRESETS)
        raise ValueError(
            f"Invalid scenario(s): {', '.join(invalid)}. "
            f"Valid scenarios: {valid_list} (presets: {preset_list}; or 'full'/'all')."
        )
    # 保持顺序去重
    return [SCENARIO_BY_NAME[item] for item in dict.fromkeys(expanded)]


def resolve_default_tier(scenarios: list[ScenarioName]) -> TierName:
    """未显式指定 --tier 时，取所选场景中的最高默认 Evidence Tier。"""
    return max((DEFAULT_SCENARIO_TIERS[s] for s in scenarios), key=lambda t: TIER_RANK[t])


def _resolve_repo_root(raw_repo: str) -> Path:
    """解析并校验仓库根目录存在且为目录。"""
    repo_root = Path(raw_repo).resolve()
    if not repo_root.exists() or not repo_root.is_dir():
        raise ValueError(f"Repository root does not exist or is not a directory: {raw_repo}")
    return repo_root


def _resolve_scope_path(repo_root: Path, raw_scope: str | None) -> str | None:
    """解析 --scope 路径并拦截越出仓库根目录的访问。"""
    if not raw_scope:
        return None
    candidate = (repo_root / raw_scope).resolve() if not os.path.isabs(raw_scope) else Path(raw_scope).resolve()
    if not candidate.exists():
        raise ValueError(f"--scope target does not exist: {raw_scope}")
    if not candidate.is_relative_to(repo_root):
        raise ValueError(f"--scope target escapes repository root: {raw_scope}")
    return str(candidate)


def _resolve_output_path(raw_output: str | None) -> str | None:
    """校验 --output 父目录存在且目标本身不是目录。"""
    if not raw_output:
        return None
    out_path = Path(raw_output)
    parent = out_path.parent if out_path.parent != Path("") else Path(".")
    if not parent.exists():
        raise ValueError(f"--output parent directory does not exist: {parent}")
    if out_path.exists() and out_path.is_dir():
        raise ValueError(f"--output points to a directory, expected a file path: {raw_output}")
    return str(out_path)


def validate_args(args: argparse.Namespace) -> ScopeValidationResult:
    """校验所有 CLI 参数与本地路径约束，失败抛出 ValueError。"""
    scenarios = parse_scenarios(args.scenario)

    raw_tier = args.tier.strip().lower() if args.tier else resolve_default_tier(scenarios)
    tier = TIER_BY_NAME.get(raw_tier)
    if tier is None:
        raise ValueError(f"Invalid --tier '{args.tier}'. Valid values: {', '.join(VALID_TIERS)}.")

    raw_fmt = args.format.strip().lower()
    fmt = FORMAT_BY_NAME.get(raw_fmt)
    if fmt is None:
        raise ValueError(f"Invalid --format '{args.format}'. Valid values: {', '.join(VALID_FORMATS)}.")

    if not (0 <= args.pass_threshold <= 100):
        raise ValueError(f"Invalid --pass-threshold {args.pass_threshold}. Must be between 0 and 100.")

    repo_root = _resolve_repo_root(args.repo)
    scope_path = _resolve_scope_path(repo_root, args.scope)
    output_path = _resolve_output_path(args.output)

    return {
        "valid": True,
        "repo": str(repo_root),
        "scenarios": scenarios,
        "is_multi_scenario": len(scenarios) > 1,
        "tier": tier,
        "format": fmt,
        "scope": args.scope,
        "resolved_scope": scope_path,
        "output": output_path,
        "solo": bool(args.solo),
        "parallel": bool(args.parallel or len(scenarios) > 1),
        "pass_threshold": args.pass_threshold,
        "fail_on_p0": bool(args.fail_on_p0),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate codebase-memory-guide invocation arguments.")
    parser.add_argument(
        "--scenario",
        required=True,
        help="Scenario name, preset (onboard/cleanup/pre-pr/release), comma-separated list, or full/all",
    )
    parser.add_argument("--repo", default=".", help="Repository root path (default: .)")
    parser.add_argument("--scope", default=None, help="Optional subdirectory or file scope")
    parser.add_argument("--tier", default=None, help="Evidence tier override: scout|verify|auditor")
    parser.add_argument("--format", default="full", help="Output format: full|summary|handoff")
    parser.add_argument("--output", default=None, help="Optional report output file path")
    parser.add_argument("--solo", action="store_true", help="Non-interactive mode (skip plan approval)")
    parser.add_argument("--parallel", action="store_true", help="Enable concurrent subagent execution")
    parser.add_argument("--pass-threshold", type=int, default=75, help="CI gate pass threshold (0-100)")
    parser.add_argument("--fail-on-p0", action="store_true", help="Fail gate when P0 > 0")
    args = parser.parse_args()

    try:
        result = validate_args(args)
    except ValueError as exc:
        emit_error(str(exc))
        return EXIT_INPUT_ERROR

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
