"""UI 交互触发器与表单输入控件的静态规则分类器。"""

from __future__ import annotations

import re

from _internal.contracts import ElementClassification, FormControlClassification

LABEL_FOR_RE = re.compile(r'<label\b[^>]*\b(?:for|htmlFor)\s*=\s*["\']([^"\']+)["\']', re.IGNORECASE)
ATTR_ID_RE = re.compile(r'\bid\s*=\s*["\']([^"\']+)["\']', re.IGNORECASE)
PLACEHOLDER_VAL_RE = re.compile(r'\bplaceholder\s*=\s*["\']([^"\']*)["\']', re.IGNORECASE)
INPUT_LABEL_ATTR_RE = re.compile(r'\b(?:aria-label|aria-labelledby|label|title)\s*=', re.IGNORECASE)
INPUT_BINDING_RE = re.compile(
    r'(?:\b(?:value|defaultValue|v-model|onChange|onInput|@input|@change|v-on:input|v-on:change|register)\b|\{\.\.\.)'
)
INPUT_CONSTRAINT_RE = re.compile(
    r'(?:\b(?:required|pattern|minLength|maxLength|min|max|rules|schema|aria-invalid|aria-errormessage|aria-describedby|error|helperText)\b|\btype\s*=\s*["\'](?:email|url|number|tel|date|datetime-local|password)["\'])',
    re.IGNORECASE,
)
FINITE_SET_HINT_RE = re.compile(
    r'\b(?:currency|timezone|time_zone|locale|country|language|region)\b',
    re.IGNORECASE,
)
NAME_LIKE_ATTR_RE = re.compile(r'\b(?:name|id|v-model|formControlName)\s*=\s*["\']([^"\']+)["\']', re.IGNORECASE)
INPUT_TYPE_RE = re.compile(r'\btype\s*=\s*["\']([A-Za-z-]+)["\']', re.IGNORECASE)
ACTION_INPUT_TYPES: frozenset[str] = frozenset({"submit", "button", "reset", "image"})
CHOICE_INPUT_TYPES: frozenset[str] = frozenset({"checkbox", "radio", "file", "range", "color"})
SAMPLE_PLACEHOLDER_RE = re.compile(
    r'(?:\be\.g\.|\bexample\b|\bUSD\b|\bEUR\b|\bCNY\b|\bUTC\b|Asia/|America/|en-US|zh-CN)',
    re.IGNORECASE,
)
HIDDEN_INPUT_TYPE_RE = re.compile(r'\btype\s*=\s*["\']hidden["\']', re.IGNORECASE)
READONLY_ATTR_RE = re.compile(r"\breadOnly\b|\breadonly\b")
HANDLER_RE = re.compile(r"(?:\bon[A-Z][a-zA-Z0-9_]*|@[a-zA-Z0-9_.-]+|v-on:[a-zA-Z0-9_.-]+|addEventListener)")
SUBMIT_OR_ASCHILD_RE = re.compile(r"(?:\btype\s*=\s*[\"']submit[\"']|\basChild\b)")
NOOP_HANDLER_RE = re.compile(r"(?:=>\s*\{\s*\}|javascript:\s*void\(0\)|href\s*=\s*[\"']#[\"'])", re.IGNORECASE)
HIDDEN_OR_DISABLED_RE = re.compile(
    r"(?:\bdisabled\b(?!\s*=\s*\{)|\bhidden\b|aria-hidden\s*=\s*[\"']true[\"']|display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0\b|pointer-events\s*:\s*none|sr-only)",
    re.IGNORECASE,
)
DYNAMIC_DISABLED_RE = re.compile(r"\bdisabled\s*=\s*\{")
API_CALL_RE = re.compile(r"(?:\bfetch\s*\(|\baxios\.|\brequest\s*\(|/api/|\buseMutation\b|\buseQuery\b|ApiGateway\.)")
POTENTIAL_BUG_RE = re.compile(r"(?:catch\s*(?:\([^)]*\))?\s*\{\s*\}|\bTODO\b|\bFIXME\b|console\.error\([^)]*\)\s*;?\s*\})")
HANDLERS_NAME_RE = re.compile(
    r"(?:onClick|@click|v-on:click|onSubmit|@submit)\s*=\s*\{?\s*(?:\([^)]*\)\s*=>\s*(?:void\s+)?)?([A-Za-z_][A-Za-z0-9_.]*)"
)
IGNORED_HANDLER_NAMES: frozenset[str] = frozenset({"void", "async", "return"})


def _extract_handler_name(attrs: str) -> str | None:
    """从事件属性中提取具名处理函数末段标识。"""
    match = HANDLERS_NAME_RE.search(attrs)
    if not match:
        return None
    candidate = match.group(1).split(".")[-1]
    return None if candidate in IGNORED_HANDLER_NAMES else candidate


def _resolve_trigger_category(
    *,
    has_handler: bool,
    is_noop: bool,
    is_static_hidden: bool,
    is_conditional: bool,
    has_bug_signal: bool,
    has_api: bool,
) -> str:
    """将交互触发器的静态信号映射为 6 类标准分类之一。"""
    if not has_handler or is_noop:
        if is_static_hidden:
            return "no_interaction_hidden_or_disabled"
        return "no_interaction_conditional" if is_conditional else "no_interaction_visible_static"
    if has_bug_signal:
        return "interactive_potential_bug"
    return "interactive_with_api_ref" if has_api else "interactive_no_api_ref"


def _is_button_tag(lower_tag: str) -> bool:
    """识别原生 button 或组件成员尾段为 button（如 UI.Button）的标签。"""
    return lower_tag == "button" or lower_tag.endswith(".button")


def _is_link_tag(lower_tag: str) -> bool:
    """识别原生 a/link 或成员尾段为 link 的导航标签。"""
    return lower_tag in ("a", "link") or lower_tag.endswith(".link")


def classify_element(
    raw_tag: str,
    attrs: str,
    is_conditional: bool,
    fn_bodies: dict[str, str],
    async_fns: set[str],
) -> ElementClassification:
    """依据静态源码信号对交互入口进行近似分类。"""
    lower_tag = raw_tag.lower()
    attrs_lower = attrs.lower()
    is_button = _is_button_tag(lower_tag)
    has_link_target = _is_link_tag(lower_tag) and ("href=" in attrs_lower or "to=" in attrs_lower)
    has_submit_or_aschild = is_button and bool(SUBMIT_OR_ASCHILD_RE.search(attrs))
    has_handler = bool(HANDLER_RE.search(attrs)) or has_link_target or has_submit_or_aschild
    is_noop = bool(NOOP_HANDLER_RE.search(attrs))
    is_static_hidden = bool(HIDDEN_OR_DISABLED_RE.search(attrs))
    has_dynamic_disabled = bool(DYNAMIC_DISABLED_RE.search(attrs))

    handler_name = _extract_handler_name(attrs)
    handler_body = fn_bodies.get(handler_name or "", "") + "\n" + attrs
    has_api = bool(API_CALL_RE.search(handler_body))
    is_async_action = (handler_name in async_fns) or ("async " in attrs) or has_api
    active_handler = has_handler and not is_noop

    category = _resolve_trigger_category(
        has_handler=has_handler,
        is_noop=is_noop,
        is_static_hidden=is_static_hidden,
        is_conditional=is_conditional,
        has_bug_signal=bool(POTENTIAL_BUG_RE.search(handler_body)) or is_noop,
        has_api=has_api,
    )
    return {
        "tag": raw_tag,
        "has_handler": active_handler,
        "handler_name": handler_name,
        "category": category,
        "async_guard_missing": bool(
            is_button and active_handler and is_async_action and not has_dynamic_disabled and not is_static_hidden
        ),
        "non_button_async_action": bool((not is_button) and active_handler and is_async_action),
        "a11y_missing_label": (
            lower_tag in ("i", "img")
            and has_handler
            and "aria-label" not in attrs_lower
            and "alt=" not in attrs_lower
        ),
    }


def _non_text_control(raw_tag: str) -> FormControlClassification:
    """构造 submit/button/reset/image 等非文本输入控件的默认分类。"""
    return {
        "tag": raw_tag,
        "category": "non_text_control",
        "has_binding": False,
        "has_constraint": False,
        "missing_accessible_label": False,
        "placeholder_only_label": False,
        "finite_set_select_candidate": False,
        "validation_or_error_gap": False,
    }


def _is_finite_set_candidate(tail_tag: str, attrs: str, placeholder_text: str | None) -> bool:
    """判断输入控件是否属于应改用 Select 的有限枚举字段候选。"""
    if tail_tag == "select" or HIDDEN_INPUT_TYPE_RE.search(attrs):
        return False
    name_hint = " ".join(NAME_LIKE_ATTR_RE.findall(attrs))
    return bool(FINITE_SET_HINT_RE.search(name_hint)) or bool(
        placeholder_text and SAMPLE_PLACEHOLDER_RE.search(placeholder_text)
    )


def _resolve_form_category(is_hidden: bool, has_binding: bool, has_constraint: bool) -> str:
    """将表单控件状态映射为标准分类。"""
    if is_hidden:
        return "hidden_or_disabled"
    if not has_binding:
        return "uncontrolled_or_unbound"
    return "bound_with_constraints" if has_constraint else "bound_no_validation"


def classify_form_control(
    raw_tag: str,
    attrs: str,
    has_inline_label: bool,
    label_for_ids: set[str],
) -> FormControlClassification:
    """依据静态源码信号对表单输入控件（input/textarea/select）进行分类与缺口检测。"""
    tail_tag = raw_tag.rsplit(".", 1)[-1].lower()
    type_match = INPUT_TYPE_RE.search(attrs)
    input_type = type_match.group(1).lower() if (type_match and tail_tag == "input") else None
    if input_type in ACTION_INPUT_TYPES:
        return _non_text_control(raw_tag)

    is_hidden_or_disabled = bool(
        HIDDEN_INPUT_TYPE_RE.search(attrs) or HIDDEN_OR_DISABLED_RE.search(attrs) or READONLY_ATTR_RE.search(attrs)
    )
    id_match = ATTR_ID_RE.search(attrs)
    elem_id = id_match.group(1) if id_match else None
    has_label = bool(INPUT_LABEL_ATTR_RE.search(attrs)) or bool(elem_id and elem_id in label_for_ids) or has_inline_label
    ph_match = PLACEHOLDER_VAL_RE.search(attrs)
    placeholder_text = ph_match.group(1) if ph_match else None
    has_binding = bool(INPUT_BINDING_RE.search(attrs))
    has_constraint = (tail_tag == "select") or bool(INPUT_CONSTRAINT_RE.search(attrs))

    missing_accessible_label = (not is_hidden_or_disabled) and (not has_label)
    return {
        "tag": raw_tag,
        "category": _resolve_form_category(is_hidden_or_disabled, has_binding, has_constraint),
        "has_binding": has_binding,
        "has_constraint": has_constraint,
        "missing_accessible_label": missing_accessible_label,
        "placeholder_only_label": bool(missing_accessible_label and placeholder_text),
        "finite_set_select_candidate": _is_finite_set_candidate(tail_tag, attrs, placeholder_text),
        "validation_or_error_gap": bool(
            (not is_hidden_or_disabled)
            and tail_tag in ("input", "textarea")
            and (input_type not in CHOICE_INPUT_TYPES)
            and (not has_constraint)
        ),
    }
