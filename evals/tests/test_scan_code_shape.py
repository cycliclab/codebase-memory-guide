"""scan_code_shape.py Python AST 形态与类型收敛静态扫描测试。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

_TESTS_DIR = str(Path(__file__).resolve().parent)
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from _helpers import SCRIPTS_DIR, run_cli  # noqa: E402


class TestScanCodeShape(unittest.TestCase):
    def test_monolith_function_smells_weak_types_and_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            body_lines = "\n".join(f"    step_{i} = {i}" for i in range(12))
            (root / "mod_a.py").write_text(
                "from dataclasses import dataclass\n"
                "from typing import Any, TypedDict, cast\n\n"
                "@dataclass\n"
                "class UserDTO:\n"
                "    name: str\n\n"
                "class Payload(TypedDict):\n"
                "    raw: dict[str, Any]\n\n"
                "def tiny(x: int) -> int:\n"
                "    return x + 1\n\n"
                "def linear_long(a, b, c, d, e):\n"
                f"{body_lines}\n"
                "    x = cast(int, a)  # type: ignore\n"
                "    return step_0\n\n"
                "def nested(v: dict) -> None:\n"
                "    if v:\n"
                "        for k in v:\n"
                "            if k:\n"
                "                try:\n"
                "                    pass\n"
                "                except ValueError:\n"
                "                    pass\n",
                encoding="utf-8",
            )
            (root / "mod_b.py").write_text(
                "from typing import TypedDict\n\n"
                "class UserDTO(TypedDict):\n"
                "    id: str\n",
                encoding="utf-8",
            )
            (root / "broken.py").write_text("def invalid(:\n", encoding="utf-8")
            (root / "test_ignore.py").write_text("def helper(x):\n    return x\n", encoding="utf-8")

            res = run_cli(
                "scan_code_shape.py",
                str(root),
                "--max-file-lines", "20",
                "--max-fn-lines", "12",
                "--max-fn-cc", "5",
                "--max-nesting", "4",
                "--max-params", "5",
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            data = json.loads(res.stdout)

            self.assertEqual(data["scanned_files"], 2)
            self.assertEqual(data["skipped_tests"], 1)
            self.assertEqual(data["skipped_parse_errors"], 1)
            self.assertEqual(data["counts"]["monolith_files"], 1)
            self.assertEqual(data["counts"]["duplicate_type_names"], 1)
            self.assertEqual(data["duplicate_type_names"][0]["name"], "UserDTO")
            self.assertEqual(len(data["duplicate_type_names"][0]["locations"]), 2)

            by_name = {item["name"]: item for item in data["function_smells"]}
            self.assertIn("tiny_function", by_name["tiny"]["reasons"])
            self.assertIn("long_function", by_name["linear_long"]["reasons"])
            self.assertIn("high_params", by_name["linear_long"]["reasons"])
            self.assertIn("untyped_params", by_name["linear_long"]["reasons"])
            self.assertIn("untyped_return", by_name["linear_long"]["reasons"])
            self.assertIn("deep_nesting", by_name["nested"]["reasons"])
            self.assertIn("high_complexity", by_name["nested"]["reasons"])

            weak_kinds = {item["kind"] for item in data["weak_type_signals"]}
            self.assertIn("any_annotation", weak_kinds)
            self.assertIn("bare_dict_annotation", weak_kinds)
            self.assertIn("cast_call", weak_kinds)
            self.assertIn("type_ignore", weak_kinds)
            # dict[str, Any] 应只检出 Any，不误报已参数化的 dict
            bare_details = [w for w in data["weak_type_signals"] if w["kind"] == "bare_dict_annotation"]
            self.assertEqual(len(bare_details), 1)

    def test_truncation_boundary_include_tests_and_missing_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.py").write_text("def f1(x):\n    return x\n\ndef f2(x):\n    return x\n", encoding="utf-8")
            (root / "test_a.py").write_text("def t(x):\n    return x\n", encoding="utf-8")

            exact = json.loads(run_cli("scan_code_shape.py", str(root), "--max-findings", "2").stdout)
            self.assertEqual(len(exact["function_smells"]), 2)
            self.assertFalse(exact["truncated"])

            capped = json.loads(run_cli("scan_code_shape.py", str(root), "--max-findings", "1").stdout)
            self.assertEqual(len(capped["function_smells"]), 1)
            self.assertTrue(capped["truncated"])

            with_tests = json.loads(run_cli("scan_code_shape.py", str(root), "--include-tests").stdout)
            self.assertEqual(with_tests["scanned_files"], 2)
            self.assertEqual(with_tests["skipped_tests"], 0)

        self.assertEqual(run_cli("scan_code_shape.py", "/nonexistent/python/target").returncode, 2)

    def test_dogfood_self_scan_clean(self) -> None:
        for fname in ("scan_code_shape.py", "_internal/py_shape.py"):
            target = SCRIPTS_DIR / fname
            data = json.loads(run_cli("scan_code_shape.py", str(target)).stdout)
            self.assertEqual(data["counts"]["monolith_files"], 0, fname)
            self.assertEqual(data["counts"]["long_functions"], 0, fname)
            self.assertEqual(data["counts"]["complex_functions"], 0, fname)
            self.assertEqual(data["counts"]["deep_nesting_functions"], 0, fname)
            self.assertEqual(data["counts"]["high_param_functions"], 0, fname)
            self.assertEqual(data["counts"]["weak_type_hits"], 0, fname)

    def test_type_ignore_string_literal_not_flagged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            py = Path(tmp) / "literal.py"
            py.write_text('MSG = "example # type: ignore inside string"\n', encoding="utf-8")
            data = json.loads(run_cli("scan_code_shape.py", str(py)).stdout)
            self.assertEqual(data["counts"]["weak_type_hits"], 0)


if __name__ == "__main__":
    unittest.main()
