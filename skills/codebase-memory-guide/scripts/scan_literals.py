#!/usr/bin/env python3
"""确定性字面量与覆盖率扫描脚本（辅助 coverage / doc-drift / security 场景）。"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

_SCRIPTS_DIR = str(Path(__file__).resolve().parent)
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

from _internal.contracts import (  # noqa: E402
    EXIT_INPUT_ERROR,
    EXIT_OK,
    FileLiteralStats,
    LiteralFinding,
    LiteralScanResult,
    StringHeavyFileEntry,
    emit_error,
)
from _internal.fs_utils import is_binary_file, is_test_file, iter_source_files  # noqa: E402

CODE_EXTS: frozenset[str] = frozenset({
    ".py", ".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte",
    ".go", ".rs", ".java", ".kt", ".rb", ".php", ".sh", ".yaml", ".yml", ".json", ".toml", ".env",
})
UI_EXTS: frozenset[str] = frozenset({".css", ".scss", ".less", ".vue", ".svelte", ".tsx", ".jsx", ".html"})
HASH_COMMENT_EXTS: frozenset[str] = frozenset({".py", ".sh", ".rb", ".yaml", ".yml", ".toml", ".env"})

PATTERNS: dict[str, re.Pattern[str]] = {
    "hardcoded_url": re.compile(
        r"https?://(?!localhost\b|127\.0\.0\.1\b|0\.0\.0\.0\b|example\.com\b|www\.w3\.org\b|json-schema\.org\b|schemas\.openxmlformats\.org\b)[^\s'\"`<>]+"
    ),
    "hardcoded_localhost_port": re.compile(r"(?:localhost|127\.0\.0\.1|0\.0\.0\.0):\d{2,5}"),
    "env_lookup": re.compile(
        r"(?:os\.environ(?:\.get)?\(|os\.getenv\(|process\.env\.[A-Z0-9_]+|import\.meta\.env\.[A-Z0-9_]+)"
    ),
    "mixed_i18n_keys": re.compile(r"\b(?:text_zh|text_en|label_zh|label_en|title_zh|title_en)\b"),
    "hardcoded_hex_color": re.compile(r"#[0-9a-fA-F]{3,8}\b"),
    "css_var_usage": re.compile(r"var\(--[a-zA-Z0-9_-]+\)"),
}
STRING_LITERAL_RE = re.compile(r"""(?:"[^"\n]{4,}"|'[^'\n]{4,}')""")
SLASH_COMMENT_RE = re.compile(r"^(?://|/\*|\*)")

__all__ = ["is_test_file", "is_binary_file", "scan_directory", "main"]


def _is_env_filename(path: Path) -> bool:
    """判断是否为 .env 或 .env.* 配置文件。"""
    return path.name == ".env" or path.name.startswith(".env.")


def _is_comment_line(stripped_line: str, ext: str, is_env_file: bool) -> bool:
    """按文件语法判定注释行，避免将 CSS ID 选择器 #header 误判为注释。"""
    if SLASH_COMMENT_RE.match(stripped_line):
        return True
    if is_env_file or ext in HASH_COMMENT_EXTS:
        return stripped_line.startswith("#")
    return stripped_line.startswith("# ")


def _scan_line(
    line: str,
    rel: str,
    lineno: int,
    *,
    ext: str,
    is_ui: bool,
    is_env_file: bool,
    counts: dict[str, int],
    findings: list[LiteralFinding],
    max_findings: int,
) -> tuple[int, int, bool]:
    """扫描单行字面量与模式命中，返回 (file_hits, string_literals, dropped_any)。"""
    stripped_line = line.lstrip()
    is_comment = _is_comment_line(stripped_line, ext, is_env_file)
    is_css_token_def = stripped_line.startswith("--") and ":" in stripped_line
    string_literals = 0 if is_comment else len(STRING_LITERAL_RE.findall(line))
    file_hits = 0
    dropped = False

    for key, regex in PATTERNS.items():
        if key == "hardcoded_url" and is_comment:
            continue
        if key in ("hardcoded_hex_color", "css_var_usage") and not is_ui:
            continue
        if key == "hardcoded_hex_color" and is_css_token_def:
            continue
        for match in regex.finditer(line):
            counts[key] += 1
            if key == "css_var_usage":
                continue
            file_hits += 1
            if len(findings) < max_findings:
                findings.append({
                    "category": key,
                    "file": rel,
                    "line": lineno,
                    "snippet": match.group(0)[:120],
                })
            else:
                dropped = True
    return file_hits, string_literals, dropped


def _scan_file(
    fpath: Path,
    *,
    ext: str,
    is_ui: bool,
    is_env_file: bool,
    counts: dict[str, int],
    findings: list[LiteralFinding],
    max_findings: int,
) -> tuple[FileLiteralStats | None, bool]:
    """读取并扫描单个源文件，返回文件级统计及是否触发截断。"""
    try:
        text = fpath.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None, False

    rel = str(fpath)
    file_hits = 0
    string_literals = 0
    truncated = False
    for lineno, line in enumerate(text.splitlines(), start=1):
        hits, literals, dropped = _scan_line(
            line,
            rel,
            lineno,
            ext=ext,
            is_ui=is_ui,
            is_env_file=is_env_file,
            counts=counts,
            findings=findings,
            max_findings=max_findings,
        )
        file_hits += hits
        string_literals += literals
        if dropped:
            truncated = True

    if file_hits == 0 and string_literals == 0:
        return None, truncated
    return {"literal_findings": file_hits, "string_literals": string_literals}, truncated


def _rank_string_heavy_files(file_stats: dict[str, FileLiteralStats]) -> list[StringHeavyFileEntry]:
    """按字符串字面量与硬编码命中加权排序，输出前 10 个高密度文件。"""
    ranked = sorted(
        file_stats.items(),
        key=lambda kv: (kv[1]["string_literals"] + kv[1]["literal_findings"] * 3, kv[1]["literal_findings"]),
        reverse=True,
    )[:10]
    return [{"file": fpath, **stats} for fpath, stats in ranked]


def scan_directory(target: Path, max_findings: int = 200, include_tests: bool = False) -> LiteralScanResult:
    """扫描目标目录中的字面量、环境变量与 UI token 覆盖指标，并统计字符串密集文件排行。"""
    counts = {key: 0 for key in PATTERNS}
    findings: list[LiteralFinding] = []
    file_stats: dict[str, FileLiteralStats] = {}
    scanned_files = 0
    skipped_binary = 0
    skipped_tests = 0
    ui_files = 0
    truncated = False

    for fpath in iter_source_files(target):
        ext = fpath.suffix.lower()
        is_env_file = _is_env_filename(fpath)
        if ext not in CODE_EXTS and ext not in UI_EXTS and not is_env_file:
            continue
        if (not include_tests) and target.is_dir() and is_test_file(fpath):
            skipped_tests += 1
            continue
        if is_binary_file(fpath):
            skipped_binary += 1
            continue

        is_ui = ext in UI_EXTS
        stats, file_truncated = _scan_file(
            fpath,
            ext=ext,
            is_ui=is_ui,
            is_env_file=is_env_file,
            counts=counts,
            findings=findings,
            max_findings=max_findings,
        )
        scanned_files += 1
        if is_ui:
            ui_files += 1
        if file_truncated:
            truncated = True
        if stats is not None:
            file_stats[str(fpath)] = stats

    return {
        "target": str(target),
        "scanned_files": scanned_files,
        "ui_files": ui_files,
        "skipped_binary": skipped_binary,
        "skipped_tests": skipped_tests,
        "counts": counts,
        "top_string_heavy_files": _rank_string_heavy_files(file_stats),
        "findings": findings,
        "truncated": truncated,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Deterministic literal/env/UI coverage scanner.")
    parser.add_argument("target", help="File or directory to scan")
    parser.add_argument("--max-findings", type=int, default=200, help="Max findings to include")
    parser.add_argument("--include-tests", action="store_true", help="Include test files in literal scan")
    args = parser.parse_args()

    target = Path(args.target)
    if not target.exists():
        emit_error(f"Target path does not exist: {args.target}")
        return EXIT_INPUT_ERROR

    result = scan_directory(target, max_findings=max(1, args.max_findings), include_tests=args.include_tests)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
