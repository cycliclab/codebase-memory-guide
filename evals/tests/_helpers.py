"""测试套件共享路径常量与 CLI 子进程调用辅助函数。"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_DIR = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_DIR / "skills" / "codebase-memory-guide" / "scripts"
FIXTURES_DIR = REPO_DIR / "evals" / "fixtures"


def ensure_scripts_on_path() -> None:
    """允许单测直接导入 scripts/ 下的公共模块。"""
    s = str(SCRIPTS_DIR)
    if s not in sys.path:
        sys.path.insert(0, s)


def run_cli(script_name: str, *args: str) -> subprocess.CompletedProcess[str]:
    """执行公开 CLI 脚本并返回 CompletedProcess。"""
    return subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / script_name), *args],
        text=True,
        capture_output=True,
        check=False,
    )


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    """执行任意辅助命令（如 git 初始化）并返回 CompletedProcess。"""
    return subprocess.run(cmd, text=True, capture_output=True, check=False)
