"""文件遍历、测试文件与二进制文件检测工具。"""

from __future__ import annotations

import os
import re
from collections.abc import Iterable
from pathlib import Path

from _internal.contracts import SKIP_DIRS

TEST_FILE_RE = re.compile(r"(?:\.(?:test|spec)\.[^.]+$|^test_.*\.py$|_test\.(?:py|go)$)", re.IGNORECASE)
TEST_DIRS: frozenset[str] = frozenset({"tests", "__tests__"})


def is_test_file(path: Path) -> bool:
    """统一判断是否为测试文件（覆盖文件名模式及 tests/__tests__ 目录）。"""
    return bool(TEST_FILE_RE.search(path.name)) or any(part in TEST_DIRS for part in path.parts[:-1])


def is_binary_file(path: Path) -> bool:
    """通过头部 NUL 字节检测安全跳过二进制文件。"""
    try:
        with path.open("rb") as fh:
            return b"\x00" in fh.read(4096)
    except OSError:
        return True


def normalize_excludes(exclude_dirs: Iterable[str] | None) -> tuple[str, ...]:
    """规范化相对排除目录前缀列表。"""
    if not exclude_dirs:
        return ()
    return tuple(p.strip().strip("/") for p in exclude_dirs if p.strip())


def is_excluded_path(rel_path: str, excludes: tuple[str, ...]) -> bool:
    """判断相对路径是否命中任一排除目录前缀。"""
    if not excludes:
        return False
    norm = rel_path.strip().lstrip("./")
    return any(norm == ex or norm.startswith(ex + "/") for ex in excludes)


def iter_source_files(
    target: Path,
    *,
    skip_dirs: frozenset[str] = SKIP_DIRS,
    exclude_dirs: Iterable[str] | None = None,
) -> list[Path]:
    """按确定性字典序收集目标文件或目录下的候选文件路径。"""
    if target.is_file():
        return [target]
    if not target.is_dir():
        return []

    excludes = normalize_excludes(exclude_dirs)
    collected: list[Path] = []
    for root, dirs, files in os.walk(target):
        rel_root = Path(root).relative_to(target).as_posix()
        dirs[:] = sorted(
            d for d in dirs
            if d not in skip_dirs
            and not is_excluded_path(d if rel_root == "." else f"{rel_root}/{d}", excludes)
        )
        for name in sorted(files):
            rel_file = name if rel_root == "." else f"{rel_root}/{name}"
            if is_excluded_path(rel_file, excludes):
                continue
            collected.append(Path(root) / name)
    return collected
