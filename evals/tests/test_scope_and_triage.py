"""validate_scope.py 与 triage_prompt.py 契约与边界测试。"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

_TESTS_DIR = str(Path(__file__).resolve().parent)
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from _helpers import REPO_DIR, ensure_scripts_on_path, run_cli  # noqa: E402

ensure_scripts_on_path()
import triage_prompt  # noqa: E402
import validate_scope  # noqa: E402


class TestValidateScope(unittest.TestCase):
    def test_single_scenario_default_tiers(self) -> None:
        res = run_cli("validate_scope.py", "--scenario", "audit", "--repo", str(REPO_DIR), "--scope", "skills")
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["scenarios"], ["audit"])
        self.assertEqual(data["tier"], "auditor")
        self.assertFalse(data["is_multi_scenario"])

        res_scout = run_cli("validate_scope.py", "--scenario", "scout", "--repo", str(REPO_DIR))
        self.assertEqual(res_scout.returncode, 0, res_scout.stderr)
        self.assertEqual(json.loads(res_scout.stdout)["tier"], "scout")

    def test_full_suite_enables_parallel(self) -> None:
        res = run_cli("validate_scope.py", "--scenario", "full", "--repo", str(REPO_DIR), "--solo", "--fail-on-p0")
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(len(data["scenarios"]), 7)
        self.assertTrue(data["is_multi_scenario"])
        self.assertTrue(data["parallel"])
        self.assertTrue(data["solo"])

    def test_invalid_and_mixed_scenarios(self) -> None:
        res = run_cli("validate_scope.py", "--scenario", "nonexistent", "--repo", str(REPO_DIR))
        self.assertEqual(res.returncode, 2)
        self.assertIn("Valid scenarios:", res.stderr)

        res_mix = run_cli("validate_scope.py", "--scenario", "arch,full", "--repo", str(REPO_DIR))
        self.assertEqual(res_mix.returncode, 0, res_mix.stderr)
        self.assertEqual(len(json.loads(res_mix.stdout)["scenarios"]), 7)

    def test_scope_missing_and_repo_escape_rejected(self) -> None:
        res = run_cli("validate_scope.py", "--scenario", "scout", "--repo", str(REPO_DIR), "--scope", "does-not-exist")
        self.assertEqual(res.returncode, 2)
        res_escape = run_cli(
            "validate_scope.py",
            "--scenario", "scout",
            "--repo", str(REPO_DIR / "evals"),
            "--scope", "../README.md",
        )
        self.assertEqual(res_escape.returncode, 2)
        self.assertIn("escapes repository root", res_escape.stderr)

    def test_preset_aliases_and_mixing(self) -> None:
        self.assertEqual(validate_scope.parse_scenarios("onboard"), ["scout", "arch"])
        self.assertEqual(validate_scope.parse_scenarios("cleanup"), ["arch", "audit", "doc-drift"])
        self.assertEqual(validate_scope.parse_scenarios("pre-pr"), ["impact", "pattern", "test-gap"])
        self.assertEqual(validate_scope.parse_scenarios("release"), ["audit", "security", "test-gap", "doc-drift"])
        self.assertEqual(
            validate_scope.parse_scenarios("cleanup,security"),
            ["arch", "audit", "doc-drift", "security"],
        )
        res = run_cli("validate_scope.py", "--scenario", "cleanup", "--repo", str(REPO_DIR))
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["scenarios"], ["arch", "audit", "doc-drift"])
        self.assertEqual(data["tier"], "auditor")
        self.assertTrue(data["is_multi_scenario"])
        self.assertTrue(data["parallel"])

    def test_reexports_preserved(self) -> None:
        self.assertEqual(validate_scope.parse_scenarios("coverage,trace"), ["coverage", "trace"])
        self.assertEqual(validate_scope.resolve_default_tier(["scout", "arch"]), "auditor")


class TestTriagePrompt(unittest.TestCase):
    def _triage_cli(self, prompt: str) -> dict:
        res = run_cli("triage_prompt.py", "--prompt", prompt)
        self.assertEqual(res.returncode, 0, res.stderr)
        return json.loads(res.stdout)

    def test_explicit_cli_and_flag_first_forms(self) -> None:
        self.assertEqual(self._triage_cli("/codebase-memory-guide audit src/ --solo")["route"], "explicit_cli")
        flag_first = self._triage_cli("/codebase-memory-guide --scope src/ coverage")
        self.assertEqual(flag_first["route"], "explicit_cli")
        self.assertEqual(flag_first["scenarios"], ["coverage"])
        self.assertTrue(flag_first["has_scope"])
        # 回归：--repo 带值 flag 与 validate_scope 共享，不应被误当成首个位置参数
        repo_first = triage_prompt.triage("/codebase-memory-guide --repo /tmp/demo security")
        self.assertEqual(repo_first["route"], "explicit_cli")
        self.assertEqual(repo_first["scenarios"], ["security"])
        self.assertEqual(self._triage_cli("coverage,trace --scope src")["scenarios"], ["coverage", "trace"])

    def test_md_review_vs_agent_triage(self) -> None:
        self.assertEqual(
            self._triage_cli("审查 docs/adr/0001-gateway.md 这份 ADR 的逻辑漏洞、缺失章节、冗余和格式问题")["route"],
            "md_review",
        )
        self.assertEqual(self._triage_cli("检查 docs/api.md 里接口字段和后端 DTO 逻辑漏洞")["route"], "agent_triage")
        self.assertEqual(self._triage_cli("核对 README 里的模块和端口声明是否和代码一致")["route"], "agent_triage")

    def test_preset_cli_and_dual_track_hygiene_triage(self) -> None:
        preset = self._triage_cli("/codebase-memory-guide cleanup --scope src/")
        self.assertEqual(preset["route"], "explicit_cli")
        self.assertEqual(preset["scenarios"], ["arch", "audit", "doc-drift"])
        self.assertFalse(preset["suggested_dual_track"])

        mixed = self._triage_cli(
            "审查旧版文本残留，过渡版本信息，无信息量内容，无意义文本，死代码，孤立节点，无上下文的空泛内容。"
            "dag图文件和整套工作流都要按照文档最终态来写，不需要提及 '从哪里借鉴' 'v3.2已落盘' 这样的测试向 文本。"
        )
        self.assertEqual(mixed["route"], "agent_triage")
        self.assertTrue(mixed["has_doc_hygiene"])
        self.assertTrue(mixed["suggested_dual_track"])

        pure_doc_hygiene = self._triage_cli("审查 docs/workflow.md 里的过渡版本信息、从哪里借鉴和无信息量空泛文本")
        self.assertEqual(pure_doc_hygiene["route"], "md_review")
        self.assertTrue(pure_doc_hygiene["has_doc_hygiene"])
        self.assertFalse(pure_doc_hygiene["suggested_dual_track"])

    def test_ambiguous_and_empty_prompts(self) -> None:
        vague = self._triage_cli("扫描 输入框")
        self.assertEqual(vague["route"], "agent_triage")
        self.assertFalse(vague["has_scope"])
        solo_vague = self._triage_cli('/codebase-memory-guide "扫描 输入框" --solo')
        self.assertTrue(solo_vague["solo"])
        self.assertTrue(solo_vague["solo_missing_scenario"])
        self.assertEqual(run_cli("triage_prompt.py", "--prompt", "  ").returncode, 2)


if __name__ == "__main__":
    unittest.main()
