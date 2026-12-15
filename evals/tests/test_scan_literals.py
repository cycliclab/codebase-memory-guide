"""scan_literals.py 扫描契约、截断边界与注释过滤回归测试。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

_TESTS_DIR = str(Path(__file__).resolve().parent)
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from _helpers import run_cli  # noqa: E402


class TestScanLiterals(unittest.TestCase):
    def test_standard_literal_categories_and_skips(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / "app.ts").write_text(
                '// https://ignored-comment.org/docs\n'
                'const svgNs = "http://www.w3.org/2000/svg";\n'
                'const url = "https://api.service.internal/v1";\n'
                'const port = "http://localhost:18765";\n'
                'const k = process.env.SECRET_TOKEN;\n'
                'const label = "text_zh";\n',
                encoding="utf-8",
            )
            (tmp_path / "app.test.ts").write_text(
                'const testUrl = "https://mock.test.internal/x";\n',
                encoding="utf-8",
            )
            (tmp_path / "style.css").write_text(
                ".btn { color: #ff00aa; background: var(--bg-primary); }\n",
                encoding="utf-8",
            )
            (tmp_path / "bin.py").write_bytes(b"\x00\x01\x02binary")

            res = run_cli("scan_literals.py", str(tmp_path))
            self.assertEqual(res.returncode, 0, res.stderr)
            data = json.loads(res.stdout)
            self.assertEqual(data["scanned_files"], 2)
            self.assertEqual(data["skipped_binary"], 1)
            self.assertEqual(data["skipped_tests"], 1)
            self.assertEqual(data["counts"]["hardcoded_url"], 1)
            self.assertEqual(data["counts"]["hardcoded_localhost_port"], 1)
            self.assertEqual(data["counts"]["env_lookup"], 1)
            self.assertEqual(data["counts"]["mixed_i18n_keys"], 1)
            self.assertEqual(data["counts"]["hardcoded_hex_color"], 1)
            self.assertEqual(data["counts"]["css_var_usage"], 1)
            self.assertGreaterEqual(len(data["top_string_heavy_files"]), 1)
            self.assertTrue(data["top_string_heavy_files"][0]["file"].endswith("app.ts"))
            self.assertFalse(data["truncated"])

    def test_exact_max_findings_not_truncated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            py = Path(tmp) / "lits.py"
            py.write_text(
                'a = "https://one.service.internal"\n'
                'b = "https://two.service.internal"\n',
                encoding="utf-8",
            )
            exact = json.loads(run_cli("scan_literals.py", str(py), "--max-findings", "2").stdout)
            self.assertEqual(len(exact["findings"]), 2)
            self.assertFalse(exact["truncated"])

            over = json.loads(run_cli("scan_literals.py", str(py), "--max-findings", "1").stdout)
            self.assertEqual(len(over["findings"]), 1)
            self.assertTrue(over["truncated"])

    def test_tight_hash_comment_vs_css_id_and_zero_host_dedup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            py = tmp_path / "sample.py"
            py.write_text(
                '#https://tight-comment.service.internal/docs\n'
                '# https://spaced-comment.service.internal/docs\n'
                'BIND = "0.0.0.0:8080"\n'
                'URL_LOCAL = "http://0.0.0.0:8080/health"\n'
                'URL_PROD = "https://api.service.internal/v1"\n',
                encoding="utf-8",
            )
            res = run_cli("scan_literals.py", str(py))
            self.assertEqual(res.returncode, 0, res.stderr)
            data = json.loads(res.stdout)
            # 紧贴 # 的 Python 注释不再误计，0.0.0.0 不再重复计入 hardcoded_url
            self.assertEqual(data["counts"]["hardcoded_url"], 1)
            self.assertEqual(data["counts"]["hardcoded_localhost_port"], 2)

            css = tmp_path / "id.css"
            css.write_text("#header { color: #ff00aa; }\n", encoding="utf-8")
            css_data = json.loads(run_cli("scan_literals.py", str(css)).stdout)
            # CSS ID 选择器 #header 不应被当作注释跳过
            self.assertEqual(css_data["counts"]["hardcoded_hex_color"], 1)

    def test_missing_target_exits_two(self) -> None:
        self.assertEqual(run_cli("scan_literals.py", "/nonexistent/path/xyz").returncode, 2)


if __name__ == "__main__":
    unittest.main()
