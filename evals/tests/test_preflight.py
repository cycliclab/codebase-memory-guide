"""check_preflight.py MCP 探测与仓库新鲜度测试。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

_TESTS_DIR = str(Path(__file__).resolve().parent)
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from _helpers import REPO_DIR, SCRIPTS_DIR, run_cli, run_cmd  # noqa: E402


class TestCheckPreflight(unittest.TestCase):
    def test_real_git_repo_and_parent_mcp_detection(self) -> None:
        res = run_cli("check_preflight.py", "--repo", str(REPO_DIR))
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertTrue(data["git_and_fs"]["is_git"])
        self.assertIsNotNone(data["git_and_fs"]["repo_latest_at"])
        self.assertTrue(data["mcp"]["configured"], f"expected parent/host MCP detection: {data['mcp']}")

    def test_nested_parent_and_vscode_mcp_configs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            sub = parent / "nested" / "subrepo"
            (sub / ".vscode").mkdir(parents=True)
            (parent / ".mcp.json").write_text('{"mcpServers":{"codebase-memory-mcp":{}}}', encoding="utf-8")
            (sub / ".vscode" / "mcp.json").write_text('{"servers":{"codebase-memory-mcp":{}}}', encoding="utf-8")
            res = run_cli("check_preflight.py", "--repo", str(sub))
            self.assertEqual(res.returncode, 0, res.stderr)
            sub_data = json.loads(res.stdout)
            self.assertTrue(sub_data["mcp"]["configured"])
            self.assertIn(str(parent / ".mcp.json"), sub_data["mcp"]["config_paths"])
            self.assertIn(str(sub / ".vscode" / "mcp.json"), sub_data["mcp"]["config_paths"])

    def test_exclude_dir_filters_dirty_git_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            git_repo = Path(tmp) / "git_excl"
            git_repo.mkdir()
            run_cmd(["git", "-C", str(git_repo), "init", "-q"])
            run_cmd(["git", "-C", str(git_repo), "config", "user.email", "test@example.com"])
            run_cmd(["git", "-C", str(git_repo), "config", "user.name", "Test"])
            (git_repo / "app.py").write_text("print(1)\n", encoding="utf-8")
            run_cmd(["git", "-C", str(git_repo), "add", "app.py"])
            run_cmd(["git", "-C", str(git_repo), "commit", "-q", "-m", "init"])
            (git_repo / "evals" / "fixtures").mkdir(parents=True)
            (git_repo / "evals" / "fixtures" / "dirty.py").write_text("x = 1\n", encoding="utf-8")

            res = run_cli("check_preflight.py", "--repo", str(git_repo), "--exclude-dir", "evals/fixtures")
            self.assertEqual(res.returncode, 0, res.stderr)
            excl_data = json.loads(res.stdout)
            self.assertEqual(excl_data["git_and_fs"]["dirty_file_count"], 0)
            self.assertEqual(excl_data["git_and_fs"]["skipped_dirty_count"], 1)

    def test_index_freshness_stale_and_fresh(self) -> None:
        stale = run_cli(
            "check_preflight.py", "--repo", str(REPO_DIR), "--indexed-at", "2020-01-01T00:00:00Z", "--watch", "false"
        )
        self.assertEqual(stale.returncode, 0, stale.stderr)
        stale_data = json.loads(stale.stdout)
        self.assertEqual(stale_data["index_check"]["freshness"], "stale")
        self.assertTrue(stale_data["index_check"]["needs_refresh"])

        fresh = run_cli(
            "check_preflight.py", "--repo", str(REPO_DIR), "--indexed-at", "2099-01-01T00:00:00Z", "--watch", "false"
        )
        self.assertEqual(fresh.returncode, 0, fresh.stderr)
        fresh_data = json.loads(fresh.stdout)
        self.assertEqual(fresh_data["index_check"]["freshness"], "fresh")
        self.assertFalse(fresh_data["index_check"]["needs_refresh"])

    def test_non_git_fallback_and_missing_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / ".mcp.json").write_text('{"mcpServers":{"codebase-memory-mcp":{}}}', encoding="utf-8")
            (tmp_path / "main.py").write_text("print(1)\n", encoding="utf-8")
            res = run_cli("check_preflight.py", "--repo", str(tmp_path))
            self.assertEqual(res.returncode, 0, res.stderr)
            data = json.loads(res.stdout)
            self.assertTrue(data["mcp"]["configured"])
            self.assertFalse(data["git_and_fs"]["is_git"])
            self.assertIsNotNone(data["git_and_fs"]["repo_latest_at"])

        self.assertEqual(run_cli("check_preflight.py", "--repo", "/nonexistent/repo/xyz").returncode, 2)

    def test_no_hardcoded_private_profile_path(self) -> None:
        src = (SCRIPTS_DIR / "check_preflight.py").read_text(encoding="utf-8")
        self.assertNotIn("gemini-multi", src)
        self.assertNotIn('"profiles" / "4"', src)


if __name__ == "__main__":
    unittest.main()
