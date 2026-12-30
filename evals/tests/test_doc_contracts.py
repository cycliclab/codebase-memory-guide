"""文档与源码契约一致性静态对账测试（Round 1 回归门禁）。"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

_TESTS_DIR = str(Path(__file__).resolve().parent)
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from _helpers import REPO_DIR, ensure_scripts_on_path  # noqa: E402

ensure_scripts_on_path()
from _internal.contracts import DEFAULT_SCENARIO_TIERS, VALID_SCENARIOS  # noqa: E402

SKILL_DIR = REPO_DIR / "skills" / "codebase-memory-guide"


def _parse_tier_cell(cell: str) -> str:
    """将 Markdown 表格中的 Tier 描述归一化为 scout/verify/auditor。"""
    low = cell.lower()
    if "auditor" in low or "tier 3" in low:
        return "auditor"
    if "scout" in low or "tier 1" in low:
        return "scout"
    if "verify" in low or "tier 2" in low or "hybrid" in low or "混合" in cell:
        return "verify"
    raise AssertionError(f"Unrecognized tier cell: {cell!r}")


def _extract_scenario_tiers(md_path: Path) -> dict[str, str]:
    """从 SKILL.md / README.md / README-zh.md 提取 10 场景默认 Tier 映射。"""
    tiers: dict[str, str] = {}
    for line in md_path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| `"):
            continue
        cols = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip("|"))]
        name = cols[0].strip("`")
        if name in VALID_SCENARIOS:
            tiers[name] = _parse_tier_cell(cols[2])
    return tiers


def _find_bare_section_refs(path: Path) -> list[str]:
    """收集场景文档中缺少文档前缀的裸 §N 引用。"""
    doc_prefixes = ("cypher-templates.md", "workflow-details.md", "action-handoffs.md", "a4-ui-rules.md", "/")
    bare: list[str] = []
    for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        for match in re.finditer(r"§\d+", line):
            prefix = line[max(0, match.start() - 40) : match.start()]
            # 允许 "cypher-templates.md` §3"、"§2/§3/§5"、"§7 ... §8" 等延续引用
            if any(tok in prefix for tok in doc_prefixes) or re.search(r"§\d+", line[: match.start()]):
                continue
            bare.append(f"{path.name}:{idx} bare section ref near: {line}")
    return bare


class TestDocContracts(unittest.TestCase):
    def test_default_scenario_tiers_match_docs(self) -> None:
        """SKILL.md / README.md / README-zh.md 的默认 Tier 必须与 contracts.py 完全一致。"""
        for doc_path in (SKILL_DIR / "SKILL.md", REPO_DIR / "README.md", REPO_DIR / "README-zh.md"):
            with self.subTest(doc=doc_path.name):
                parsed = _extract_scenario_tiers(doc_path)
                self.assertEqual(set(parsed.keys()), set(VALID_SCENARIOS))
                self.assertEqual(parsed, dict(DEFAULT_SCENARIO_TIERS))

    def test_cypher_templates_dialect_and_limits(self) -> None:
        """cypher-templates.md 必须规避 NOT EXISTS 联合边陷阱与过小过滤前 LIMIT。"""
        text = (SKILL_DIR / "references" / "cypher-templates.md").read_text(encoding="utf-8")
        # 禁止 NOT EXISTS 块内出现竖线联合边类型（实测 CBM 会静默忽略 | 后的边类型）
        self.assertIsNone(re.search(r"NOT EXISTS\s*\{[^}]*\|", text))
        # Feature Envy 查询过滤自调用前 LIMIT 必须 >= 100
        envy_match = re.search(r"-- Feature Envy[\s\S]*?LIMIT\s+(\d+)", text)
        self.assertIsNotNone(envy_match, "Feature Envy LIMIT block not found")
        assert envy_match is not None
        self.assertGreaterEqual(int(envy_match.group(1)), 100)
        # 已测函数差集清单 LIMIT 必须 >= 100
        tested_match = re.search(r"test_refs[\s\S]*?LIMIT\s+(\d+)", text)
        self.assertIsNotNone(tested_match, "test_refs LIMIT block not found")
        assert tested_match is not None
        self.assertGreaterEqual(int(tested_match.group(1)), 100)

    def test_scenario_files_have_no_bare_section_refs(self) -> None:
        """scenarios/*.md 中的 §N 引用必须带文档前缀，避免与自身章节号冲突。"""
        bare_refs: list[str] = []
        for path in sorted((SKILL_DIR / "references" / "scenarios").glob("*.md")):
            bare_refs.extend(_find_bare_section_refs(path))
        self.assertEqual(bare_refs, [])

    def test_example_summary_markers_use_project_name(self) -> None:
        """4 个含 CBM-REVIEW-SUMMARY 的模板必须统一使用 Project: <project_name>。"""
        for name in ("audit-report.md", "impact-report.md", "report-full.md", "summary-table.md"):
            text = (SKILL_DIR / "example" / name).read_text(encoding="utf-8")
            self.assertIn("Project: <project_name>", text, f"{name} should use <project_name>")
            self.assertNotIn("Project: <name>", text, f"{name} still uses <name>")


if __name__ == "__main__":
    unittest.main()
