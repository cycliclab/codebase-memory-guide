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

    def test_frontend_stack_react_next_shadcn(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            app_dir = repo / "apps" / "web"
            app_dir.mkdir(parents=True)
            (app_dir / "package.json").write_text(
                json.dumps(
                    {
                        "dependencies": {
                            "react": "^19.0.0",
                            "next": "^15.0.0",
                            "@radix-ui/react-dialog": "^1.1.0",
                        },
                        "devDependencies": {
                            "tailwindcss": "^4.0.0",
                        },
                    }
                ),
                encoding="utf-8",
            )
            (app_dir / "components.json").write_text('{"style": "new-york"}', encoding="utf-8")

            res = run_cli("check_preflight.py", "--repo", str(repo))
            self.assertEqual(res.returncode, 0, res.stderr)
            stack = json.loads(res.stdout)["frontend_stack"]
            self.assertEqual(stack["primary"], "react")
            self.assertTrue(stack["has_shadcn"])
            self.assertEqual(stack["recommended_a4_track"], "A4-react")
            self.assertEqual(stack["tracks"], ["A4-react"])
            for dep in ("react", "next", "tailwindcss", "shadcn"):
                self.assertIn(dep, stack["frameworks"])

    def test_frontend_stack_vue_nuxt_pinia(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "package.json").write_text(
                json.dumps(
                    {
                        "dependencies": {
                            "vue": "^3.5.0",
                            "nuxt": "^3.14.0",
                            "pinia": "^2.2.0",
                        },
                        "devDependencies": {
                            "unocss": "^0.63.0",
                        },
                    }
                ),
                encoding="utf-8",
            )

            res = run_cli("check_preflight.py", "--repo", str(repo))
            self.assertEqual(res.returncode, 0, res.stderr)
            stack = json.loads(res.stdout)["frontend_stack"]
            self.assertEqual(stack["primary"], "vue")
            self.assertFalse(stack["has_shadcn"])
            self.assertEqual(stack["recommended_a4_track"], "A4-vue")
            self.assertEqual(stack["tracks"], ["A4-vue"])
            self.assertEqual(stack["frameworks"], ["vue", "nuxt", "pinia", "unocss"])

    def test_frontend_stack_chrome_mv3_extension(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            ext_dir = repo / "extension"
            ext_dir.mkdir(parents=True)
            (ext_dir / "manifest.json").write_text(
                json.dumps({"manifest_version": 3, "name": "Demo Ext", "version": "1.0.0"}),
                encoding="utf-8",
            )
            (ext_dir / "popup.html").write_text("<html><body>Popup</body></html>\n", encoding="utf-8")

            res = run_cli("check_preflight.py", "--repo", str(repo))
            self.assertEqual(res.returncode, 0, res.stderr)
            stack = json.loads(res.stdout)["frontend_stack"]
            self.assertEqual(stack["primary"], "vanilla-web")
            self.assertFalse(stack["has_shadcn"])
            self.assertEqual(stack["recommended_a4_track"], "A4-ext")
            self.assertEqual(stack["tracks"], ["A4-ext", "A4-web"])
            self.assertIn("chrome-extension", stack["frameworks"])

    def test_frontend_stack_vanilla_html_css(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "index.html").write_text("<!doctype html><html></html>\n", encoding="utf-8")
            (repo / "styles.css").write_text("body { margin: 0; }\n", encoding="utf-8")

            res = run_cli("check_preflight.py", "--repo", str(repo))
            self.assertEqual(res.returncode, 0, res.stderr)
            stack = json.loads(res.stdout)["frontend_stack"]
            self.assertEqual(stack["primary"], "vanilla-web")
            self.assertEqual(stack["frameworks"], [])
            self.assertFalse(stack["has_shadcn"])
            self.assertEqual(stack["recommended_a4_track"], "A4-web")
            self.assertEqual(stack["tracks"], ["A4-web"])

    def test_frontend_stack_pure_backend_repo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            (repo / "main.py").write_text("def main():\n    return 0\n", encoding="utf-8")
            (repo / "node_modules").mkdir()
            (repo / "node_modules" / "ignored.html").write_text("<html></html>\n", encoding="utf-8")

            res = run_cli("check_preflight.py", "--repo", str(repo))
            self.assertEqual(res.returncode, 0, res.stderr)
            stack = json.loads(res.stdout)["frontend_stack"]
            self.assertEqual(stack["primary"], "none")
            self.assertEqual(stack["frameworks"], [])
            self.assertFalse(stack["has_shadcn"])
            self.assertEqual(stack["recommended_a4_track"], "none")
            self.assertEqual(stack["tracks"], [])


if __name__ == "__main__":
    unittest.main()
