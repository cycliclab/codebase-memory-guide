"""score_and_gate.py、validate_report.py 与 fixture 集成测试。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

_TESTS_DIR = str(Path(__file__).resolve().parent)
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from _helpers import FIXTURES_DIR, run_cli  # noqa: E402


class TestScoreAndGate(unittest.TestCase):
    def test_pass_p2_cap_p0_block_and_invalid(self) -> None:
        ok = run_cli("score_and_gate.py", "--p0", "0", "--p1", "1", "--p2", "2", "--solo", "--pass-threshold", "75", "--fail-on-p0")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        ok_data = json.loads(ok.stdout)
        self.assertEqual(ok_data["overall"], 88)
        self.assertTrue(ok_data["gate_passed"])

        p2_cap = run_cli("score_and_gate.py", "--p0", "0", "--p1", "0", "--p2", "49", "--coverage-gaps", "1", "--solo")
        self.assertEqual(p2_cap.returncode, 0, p2_cap.stderr)
        p2_data = json.loads(p2_cap.stdout)
        self.assertEqual(p2_data["overall"], 75)
        self.assertEqual(p2_data["penalty_breakdown"]["p2_penalty"], 20)
        self.assertTrue(p2_data["gate_passed"])

        blocked = run_cli("score_and_gate.py", "--p0", "1", "--p1", "0", "--solo", "--pass-threshold", "75", "--fail-on-p0")
        self.assertEqual(blocked.returncode, 1)
        self.assertFalse(json.loads(blocked.stdout)["gate_passed"])

        self.assertEqual(run_cli("score_and_gate.py", "--p0", "-1").returncode, 2)


class TestValidateReport(unittest.TestCase):
    def test_valid_handoff_and_missing_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            good_md = tmp_path / "report.md"
            good_md.write_text(
                "# Report\n\nBody\n\nCBM-REVIEW-SUMMARY\n"
                "Project: demo | Scenario: audit | P0: 0 | Coverage gaps: 0 | Actions: 1 | Generated: 2026-12-16T00:00:00Z\n",
                encoding="utf-8",
            )
            good_json = tmp_path / "report.json"
            good_json.write_text(
                json.dumps({
                    "project": "demo",
                    "scenario": "audit",
                    "tier": "auditor",
                    "coverage_gaps": [],
                    "counts": {"p0": 0, "p1": 0, "p2": 0},
                    "findings": [],
                    "next_steps": [],
                }),
                encoding="utf-8",
            )
            res = run_cli("validate_report.py", str(good_md), "--format", "full", "--json-file", str(good_json))
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(run_cli("validate_report.py", str(good_md), "--format", "handoff").returncode, 1)

            bad_md = tmp_path / "bad.md"
            bad_md.write_text("# Incomplete\n", encoding="utf-8")
            self.assertEqual(run_cli("validate_report.py", str(bad_md), "--format", "summary").returncode, 1)


class TestFixturesIntegration(unittest.TestCase):
    def test_clean_defect_and_bad_report_fixtures(self) -> None:
        clean_repo = FIXTURES_DIR / "clean-repo"
        defect_repo = FIXTURES_DIR / "defect-repo"
        bad_reports = FIXTURES_DIR / "bad-reports"

        preflight = run_cli("check_preflight.py", "--repo", str(clean_repo))
        self.assertEqual(preflight.returncode, 0, preflight.stderr)
        self.assertTrue(json.loads(preflight.stdout)["mcp"]["configured"])

        clean_lit = json.loads(run_cli("scan_literals.py", str(clean_repo)).stdout)["counts"]
        self.assertEqual(clean_lit["hardcoded_url"], 0)
        self.assertEqual(clean_lit["hardcoded_hex_color"], 0)

        defect_lit = json.loads(run_cli("scan_literals.py", str(defect_repo)).stdout)
        self.assertGreaterEqual(defect_lit["skipped_binary"], 1)
        self.assertGreaterEqual(defect_lit["counts"]["hardcoded_url"], 1)
        self.assertGreaterEqual(defect_lit["counts"]["hardcoded_localhost_port"], 1)
        self.assertGreaterEqual(defect_lit["counts"]["mixed_i18n_keys"], 1)
        self.assertGreaterEqual(defect_lit["counts"]["hardcoded_hex_color"], 2)

        self.assertEqual(run_cli("validate_report.py", str(bad_reports / "missing-summary.md")).returncode, 1)
        self.assertEqual(
            run_cli("validate_report.py", str(bad_reports / "handoff-with-summary.md"), "--format", "handoff").returncode,
            1,
        )
        valid_res = run_cli(
            "validate_report.py",
            str(bad_reports / "valid-report.md"),
            "--format", "full",
            "--json-file", str(bad_reports / "valid-report.json"),
        )
        self.assertEqual(valid_res.returncode, 0, valid_res.stderr)


if __name__ == "__main__":
    unittest.main()
