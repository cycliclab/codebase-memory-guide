"""前端标记语言词法工具：跳过注释/脚本样式块并提取开标签与函数体。"""

from __future__ import annotations

import re
from typing import NamedTuple

TAG_START_RE = re.compile(r"<([A-Za-z][A-Za-z0-9_-]*(?:\.[A-Za-z][A-Za-z0-9_-]*)*)(?=[\s/>])")
FN_DECL_RE = re.compile(
    r"(async\s+)?(?:function\s+([A-Za-z_][A-Za-z0-9_]*)|const\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(async\s*)?\()"
)
RAW_CLOSE_RE_MAP = {
    "script": re.compile(r"</script\s*>", re.IGNORECASE),
    "style": re.compile(r"</style\s*>", re.IGNORECASE),
}
CONDITIONAL_RE = re.compile(r"(?:\bv-if\b|\bv-show\b|\{#if\b|\?\s*<|&&\s*<)")
MULTILINE_COND_RE = re.compile(r"(?:\bv-if\b|\bv-show\b|\{#if\b|&&\s*\($|\?\s*\($)", re.MULTILINE)
QUOTED_STRING_RE = re.compile(r"""(?:"[^"\\]*(?:\\.[^"\\]*)*"|'[^'\\]*(?:\\.[^'\\]*)*')""")

TARGET_TAGS: frozenset[str] = frozenset({"button", "a", "link", "i", "img"})
INPUT_TAGS: frozenset[str] = frozenset({"input", "textarea", "select"})
# JSX 成员标签（如 <UI.Button>）仅对明确的交互语义尾段匹配，避免 <Foo.I> / <React.Fragment> 误报
MEMBER_TRIGGER_TAGS: frozenset[str] = frozenset({"button", "link"})
MEMBER_INPUT_TAGS: frozenset[str] = frozenset({"input", "textarea", "select"})
BUTTON_ROLE_RE = re.compile(r'\brole\s*=\s*["\']button["\']', re.IGNORECASE)
INPUT_ROLE_RE = re.compile(r'\brole\s*=\s*["\'](?:textbox|combobox|searchbox|spinbutton)["\']', re.IGNORECASE)


class OpeningTag(NamedTuple):
    lineno: int
    raw_tag: str
    attrs: str


def strip_quoted_strings(line: str) -> str:
    """移除单行引号字符串，降低花括号深度计数的误判。"""
    return QUOTED_STRING_RE.sub("", line)


def collect_function_bodies(text: str) -> tuple[dict[str, str], set[str]]:
    """按花括号深度提取同文件函数体与 async 函数集合，避免跨函数串扰。"""
    bodies: dict[str, str] = {}
    async_fns: set[str] = set()
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        match = FN_DECL_RE.search(line)
        if not match:
            continue
        is_async = bool(match.group(1) or match.group(4))
        name = match.group(2) or match.group(3)
        if not name:
            continue
        if is_async:
            async_fns.add(name)
        bodies[name] = _slice_brace_block(lines, idx, max_lines=150)
    return bodies, async_fns


def _slice_brace_block(lines: list[str], start_idx: int, max_lines: int) -> str:
    """从起始行按花括号配平截取最多 max_lines 行的函数体。"""
    depth = 0
    started = False
    collected: list[str] = []
    for sub in lines[start_idx : min(len(lines), start_idx + max_lines)]:
        collected.append(sub)
        cleaned = strip_quoted_strings(sub)
        opens = cleaned.count("{")
        closes = cleaned.count("}")
        if opens > 0:
            started = True
        depth += opens - closes
        if started and depth <= 0:
            break
    return "\n".join(collected)


def has_enclosing_label(lines: list[str], lineno: int) -> bool:
    """判断当前元素是否处于跨行包裹式 <label>...</label> 内部。"""
    idx = lineno - 1
    current = lines[idx] if 0 <= idx < len(lines) else ""
    if "<label" in current.lower():
        return True
    before = "\n".join(lines[max(0, idx - 6) : idx]).lower()
    last_open = before.rfind("<label")
    if last_open == -1 or before.rfind("</label") > last_open:
        return False
    after = "\n".join(lines[idx : min(len(lines), idx + 6)]).lower()
    return "</label" in after


def has_multiline_conditional(lines: list[str], lineno: int) -> bool:
    """检查当前行及其前 3 行开括号内是否存在条件渲染信号。"""
    idx = lineno - 1
    if 0 <= idx < len(lines) and CONDITIONAL_RE.search(lines[idx]):
        return True
    before = "\n".join(lines[max(0, idx - 3) : idx])
    return bool(MULTILINE_COND_RE.search(before.rstrip()))


def _skip_non_markup_comment(text: str, pos: int) -> int | None:
    """若 pos 位于 HTML 注释 <!--...--> 或 JSX 注释 {/*...*/} 起点，返回注释结束后的索引。"""
    if text.startswith("<!--", pos):
        end = text.find("-->", pos + 4)
        return len(text) if end == -1 else end + 3
    if text.startswith("{/*", pos):
        end = text.find("*/}", pos + 3)
        return len(text) if end == -1 else end + 3
    return None


def _skip_quoted(text: str, pos: int, quote: str) -> int:
    """跳过带反斜杠转义的引号字符串，返回闭引号后的索引。"""
    n = len(text)
    i = pos + 1
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == quote:
            return i + 1
        i += 1
    return n


def _skip_tag_end(text: str, start: int) -> int:
    """从 tag 名称末尾扫描到配平的开标签闭合 '>' 索引（找不到时返回 len(text)）。"""
    n = len(text)
    i = start
    brace_depth = 0
    while i < n:
        ch = text[i]
        if ch in ('"', "'", "`"):
            i = _skip_quoted(text, i, ch)
            continue
        if brace_depth > 0 and text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue
        if brace_depth > 0 and text.startswith("//", i):
            end = text.find("\n", i + 2)
            i = n if end == -1 else end + 1
            continue
        if ch == "{":
            brace_depth += 1
            i += 1
            continue
        if ch == "}" and brace_depth > 0:
            brace_depth -= 1
            i += 1
            continue
        if ch == ">" and brace_depth == 0:
            return i
        i += 1
    return n


def _matches_role_or_tag(raw_tag: str, attrs: str) -> tuple[bool, bool]:
    """判定标签属于触发控件、表单控件还是无关标签。"""
    if "." in raw_tag:
        tail = raw_tag.rsplit(".", 1)[-1].lower()
        is_trigger = tail in MEMBER_TRIGGER_TAGS or bool(BUTTON_ROLE_RE.search(attrs))
        is_input = tail in MEMBER_INPUT_TAGS or bool(INPUT_ROLE_RE.search(attrs))
        return is_trigger, is_input
    lower = raw_tag.lower()
    is_trigger = lower in TARGET_TAGS or bool(BUTTON_ROLE_RE.search(attrs))
    is_input = lower in INPUT_TAGS or bool(INPUT_ROLE_RE.search(attrs))
    return is_trigger, is_input


def _skip_raw_block(text: str, raw_tag: str, attrs: str, after_gt: int) -> int:
    """跳过非自闭合 <script>/<style> 标签体，避免误扫 JS/CSS 字符串内的伪标签。"""
    close_re = RAW_CLOSE_RE_MAP.get(raw_tag.lower())
    if close_re is None or attrs.rstrip().endswith("/"):
        return after_gt
    close_match = close_re.search(text, after_gt)
    return close_match.end() if close_match else len(text)


def extract_opening_tags(text: str) -> tuple[list[OpeningTag], list[OpeningTag]]:
    """词法级扫描开标签：跳过注释与 script/style 原文，并支持 JSX 表达式与成员标签。"""
    triggers: list[OpeningTag] = []
    inputs: list[OpeningTag] = []
    n = len(text)
    pos = 0

    while pos < n:
        next_html_c = text.find("<!--", pos)
        next_jsx_c = text.find("{/*", pos)
        tag_match = TAG_START_RE.search(text, pos)

        candidates = [idx for idx in (next_html_c, next_jsx_c) if idx != -1]
        if tag_match:
            candidates.append(tag_match.start())
        if not candidates:
            break

        earliest = min(candidates)
        comment_end = _skip_non_markup_comment(text, earliest)
        if comment_end is not None:
            pos = max(pos + 1, comment_end)
            continue

        assert tag_match is not None
        raw_tag = tag_match.group(1)
        gt_idx = _skip_tag_end(text, tag_match.end())
        if gt_idx >= n:
            break

        attrs = text[tag_match.end() : gt_idx]
        after_gt = gt_idx + 1
        is_trigger, is_input = _matches_role_or_tag(raw_tag, attrs)
        if is_trigger or is_input:
            lineno = text.count("\n", 0, tag_match.start()) + 1
            tag = OpeningTag(lineno, raw_tag, attrs)
            if is_trigger:
                triggers.append(tag)
            if is_input:
                inputs.append(tag)

        pos = _skip_raw_block(text, raw_tag, attrs, after_gt)

    return triggers, inputs
