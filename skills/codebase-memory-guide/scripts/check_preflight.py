#!/usr/bin/env python3
"""Phase 0 本地前置探针：检测 codebase-memory-mcp 配置与仓库最新代码时间戳。"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _internal.contracts import (  # noqa: E402
    EXIT_INPUT_ERROR,
    EXIT_OK,
    SKIP_DIRS,
    IndexFreshnessCheck,
    McpConfigInfo,
    PreflightResult,
    RepoFreshnessInfo,
    emit_error,
)
from _internal.fs_utils import (  # noqa: E402
    is_excluded_path,
    iter_source_files,
    normalize_excludes,
)


def run_git(repo: Path, args: list[str]) -> tuple[int, str]:
    """在目标仓库目录执行只读 git 命令（保留行首空格以兼容 porcelain 格式）。"""
    proc = subprocess.run(
        ["git", "-C", str(repo), *args],
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.returncode, proc.stdout.rstrip("\r\n")


def parse_iso(ts: str) -> datetime | None:
    """解析 ISO-8601 时间戳（兼容 Z 后缀）。"""
    if not ts:
        return None
    normalized = ts.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _candidate_mcp_configs(repo: Path) -> list[Path]:
    """收集工作区祖先目录及常见宿主客户端的 MCP 配置文件候选路径。"""
    candidates: list[Path] = []
    for directory in (repo, *repo.parents):
        candidates.append(directory / ".mcp.json")
        candidates.append(directory / ".vscode" / "mcp.json")

    home = Path.home()
    candidates.extend([
        home / ".mcp.json",
        home / ".claude.json",
        home / ".claude" / "settings.json",
        home / ".cursor" / "mcp.json",
        home / ".codex" / "config.toml",
        home / ".config" / "antigravity" / "mcp_config.json",
        home / ".gemini" / "antigravity" / "mcp_config.json",
        home / ".gemini" / "antigravity-cli" / "mcp_config.json",
    ])
    # 泛化匹配多账号 profile 下的 Antigravity CLI MCP 配置，避免硬编码本机工具名或编号
    config_root = home / ".config"
    if config_root.is_dir():
        candidates.extend(sorted(config_root.glob("*/profiles/*/.gemini/antigravity-cli/mcp_config.json")))
    return candidates


def detect_mcp_config(repo: Path) -> McpConfigInfo:
    """检测工作区或宿主客户端配置中是否声明 codebase-memory-mcp。"""
    seen: set[Path] = set()
    found_in: list[str] = []
    for cfg in _candidate_mcp_configs(repo):
        if cfg in seen:
            continue
        seen.add(cfg)
        if not cfg.is_file():
            continue
        try:
            text = cfg.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if "codebase-memory-mcp" in text:
            found_in.append(str(cfg))
    return {"configured": bool(found_in), "config_paths": found_in}


def _file_mtime_utc(path: Path) -> datetime | None:
    """读取文件 mtime 并转换为 UTC datetime，失败返回 None。"""
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    except OSError:
        return None


def _parse_porcelain_path(line: str) -> str | None:
    """从 git status --porcelain 行解析相对文件路径（兼容 rename）。"""
    if len(line) < 4:
        return None
    rel = line[3:].strip().strip('"')
    if " -> " in rel:
        rel = rel.split(" -> ", 1)[1].strip()
    return rel or None


def _collect_git_freshness(repo: Path, excludes: tuple[str, ...]) -> RepoFreshnessInfo:
    """采集 Git HEAD、最新 commit 时间与未提交文件最大 mtime。"""
    _, head_sha = run_git(repo, ["rev-parse", "--short", "HEAD"])
    _, commit_iso = run_git(repo, ["log", "-1", "--format=%cI"])
    _, porcelain = run_git(repo, ["status", "--porcelain", "-uall"])

    dirty_count = 0
    skipped_dirty_count = 0
    latest_dirty_dt: datetime | None = None
    for line in porcelain.splitlines():
        rel = _parse_porcelain_path(line)
        if rel is None:
            continue
        if is_excluded_path(rel, excludes):
            skipped_dirty_count += 1
            continue
        dirty_count += 1
        fpath = repo / rel
        if fpath.exists():
            mtime = _file_mtime_utc(fpath)
            if mtime is not None and (latest_dirty_dt is None or mtime > latest_dirty_dt):
                latest_dirty_dt = mtime

    commit_dt = parse_iso(commit_iso)
    candidates = [dt for dt in (commit_dt, latest_dirty_dt) if dt is not None]
    repo_latest_dt = max(candidates) if candidates else None
    return {
        "is_git": True,
        "head_sha": head_sha or None,
        "latest_commit_at": commit_dt.isoformat() if commit_dt else None,
        "dirty_file_count": dirty_count,
        "skipped_dirty_count": skipped_dirty_count,
        "latest_dirty_mtime": latest_dirty_dt.isoformat() if latest_dirty_dt else None,
        "repo_latest_at": repo_latest_dt.isoformat() if repo_latest_dt else None,
    }


def _collect_fs_freshness(repo: Path, excludes: tuple[str, ...]) -> RepoFreshnessInfo:
    """非 Git 目录兜底：扫描有效文件最大 mtime 并统计排除文件数。"""
    all_files = iter_source_files(repo, skip_dirs=SKIP_DIRS)
    latest_dt: datetime | None = None
    skipped_count = 0
    for fpath in all_files:
        rel_file = fpath.relative_to(repo).as_posix()
        if is_excluded_path(rel_file, excludes):
            skipped_count += 1
            continue
        mtime = _file_mtime_utc(fpath)
        if mtime is not None and (latest_dt is None or mtime > latest_dt):
            latest_dt = mtime
    return {
        "is_git": False,
        "head_sha": None,
        "latest_commit_at": None,
        "dirty_file_count": 0,
        "skipped_dirty_count": skipped_count,
        "latest_dirty_mtime": None,
        "repo_latest_at": latest_dt.isoformat() if latest_dt else None,
    }


def collect_repo_freshness(repo: Path, exclude_dirs: list[str] | None = None) -> RepoFreshnessInfo:
    """采集 Git 或非 Git 目录的最新代码时间戳（支持排除未索引目录）。"""
    excludes = normalize_excludes(exclude_dirs)
    rc, is_git = run_git(repo, ["rev-parse", "--is-inside-work-tree"])
    if rc == 0 and is_git == "true":
        return _collect_git_freshness(repo, excludes)
    return _collect_fs_freshness(repo, excludes)


def evaluate_index_freshness(
    repo_latest_at: str | None,
    indexed_at: str | None,
    watch: bool,
) -> IndexFreshnessCheck:
    """比对索引时间与仓库最新时间，判定 fresh / stale / unknown。"""
    if not indexed_at:
        return {"freshness": "unknown", "needs_refresh": False, "reason": "indexed_at not provided"}

    idx_dt = parse_iso(indexed_at)
    repo_dt = parse_iso(repo_latest_at) if repo_latest_at else None
    if idx_dt is None:
        return {"freshness": "unknown", "needs_refresh": False, "reason": f"invalid indexed_at: {indexed_at}"}
    if repo_dt is None:
        return {"freshness": "fresh", "needs_refresh": False, "reason": "no newer repo timestamp found"}
    if idx_dt >= repo_dt:
        return {"freshness": "fresh", "needs_refresh": False, "reason": "index is up-to-date"}
    if watch:
        return {
            "freshness": "possibly_stale_watch_active",
            "needs_refresh": False,
            "reason": "indexed_at lags repo_latest_at, verify watcher caught latest changes",
        }
    return {
        "freshness": "stale",
        "needs_refresh": True,
        "reason": f"indexed_at ({idx_dt.isoformat()}) < repo_latest_at ({repo_dt.isoformat()}) and watch=false",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Preflight check for codebase-memory-mcp & repo freshness.")
    parser.add_argument("--repo", default=".", help="Repository root path (default: .)")
    parser.add_argument("--indexed-at", default=None, help="Optional ISO-8601 indexed_at from index_status")
    parser.add_argument("--watch", default="false", choices=("true", "false"), help="Watcher state from index_status")
    parser.add_argument("--exclude-dir", action="append", default=[], help="Relative directory prefix to exclude from dirty freshness checks")
    args = parser.parse_args()

    repo = Path(args.repo).resolve()
    if not repo.exists() or not repo.is_dir():
        emit_error(f"Repository root does not exist or is not a directory: {args.repo}")
        return EXIT_INPUT_ERROR

    repo_info = collect_repo_freshness(repo, exclude_dirs=args.exclude_dir)
    payload: PreflightResult = {
        "repo": str(repo),
        "mcp": detect_mcp_config(repo),
        "git_and_fs": repo_info,
        "index_check": evaluate_index_freshness(
            repo_info["repo_latest_at"],
            args.indexed_at,
            watch=(args.watch == "true"),
        ),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
