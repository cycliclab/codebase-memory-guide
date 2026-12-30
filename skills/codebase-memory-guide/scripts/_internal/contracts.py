"""共享常量、类型契约、退出码与错误输出辅助函数。"""

from __future__ import annotations

import sys
from typing import Literal, TypedDict

ScenarioName = Literal[
    "scout",
    "trace",
    "impact",
    "arch",
    "audit",
    "pattern",
    "coverage",
    "security",
    "test-gap",
    "doc-drift",
]
TierName = Literal["scout", "verify", "auditor"]
FormatName = Literal["full", "summary", "handoff"]
GradeName = Literal["Excellent", "Good", "Passing", "Failing"]
RiskLevel = Literal["Low", "Medium", "High", "Critical"]
FreshnessStatus = Literal["fresh", "stale", "possibly_stale_watch_active", "unknown"]
TriageRoute = Literal["explicit_cli", "md_review", "agent_triage"]
FrontendStackName = Literal["react", "vue", "vanilla-web", "none"]
A4TrackName = Literal["A4-react", "A4-vue", "A4-web", "A4-ext", "none"]

EXIT_OK = 0
EXIT_GATE_FAIL = 1
EXIT_INPUT_ERROR = 2

VALID_SCENARIOS: tuple[ScenarioName, ...] = (
    "scout",
    "trace",
    "impact",
    "arch",
    "audit",
    "pattern",
    "coverage",
    "security",
    "test-gap",
    "doc-drift",
)
VALID_TIERS: tuple[TierName, ...] = ("scout", "verify", "auditor")
VALID_FORMATS: tuple[FormatName, ...] = ("full", "summary", "handoff")
# 供运行时校验后直接窄化为 Literal 类型，避免使用 typing.cast
SCENARIO_BY_NAME: dict[str, ScenarioName] = {name: name for name in VALID_SCENARIOS}
TIER_BY_NAME: dict[str, TierName] = {name: name for name in VALID_TIERS}
FORMAT_BY_NAME: dict[str, FormatName] = {name: name for name in VALID_FORMATS}
FULL_SUITE_SCENARIOS: tuple[ScenarioName, ...] = (
    "arch",
    "audit",
    "pattern",
    "coverage",
    "security",
    "test-gap",
    "doc-drift",
)
# 面向高频研发意图的预设场景组合别名（唯一权威映射）
SCENARIO_PRESETS: dict[str, tuple[ScenarioName, ...]] = {
    "onboard": ("scout", "arch"),
    "cleanup": ("arch", "audit", "doc-drift"),
    "pre-pr": ("impact", "pattern", "test-gap"),
    "release": ("audit", "security", "test-gap", "doc-drift"),
}
DEFAULT_SCENARIO_TIERS: dict[ScenarioName, TierName] = {
    "scout": "scout",
    "trace": "verify",
    "impact": "verify",
    "arch": "auditor",
    "audit": "auditor",
    "pattern": "verify",
    "coverage": "verify",
    "security": "verify",
    "test-gap": "verify",
    "doc-drift": "verify",
}
TIER_RANK: dict[TierName, int] = {"scout": 1, "verify": 2, "auditor": 3}

# validate_scope 与 triage_prompt 共享的带值 CLI flag 清单，防止解析口径漂移
CLI_VALUE_FLAGS: frozenset[str] = frozenset({
    "--repo",
    "--scope",
    "--tier",
    "--format",
    "--output",
    "--pass-threshold",
})

# 所有本地遍历脚本共享的忽略目录集合
SKIP_DIRS: frozenset[str] = frozenset({
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "dist",
    "build",
    "__pycache__",
    ".next",
    "coverage",
})


class ScopeValidationResult(TypedDict):
    valid: bool
    repo: str
    scenarios: list[ScenarioName]
    is_multi_scenario: bool
    tier: TierName
    format: FormatName
    scope: str | None
    resolved_scope: str | None
    output: str | None
    solo: bool
    parallel: bool
    pass_threshold: int
    fail_on_p0: bool


class TriageResult(TypedDict):
    route: TriageRoute
    scenarios: list[ScenarioName]
    has_scope: bool
    has_doc_hygiene: bool
    suggested_dual_track: bool
    solo: bool
    solo_missing_scenario: bool


class McpConfigInfo(TypedDict):
    configured: bool
    config_paths: list[str]


class RepoFreshnessInfo(TypedDict):
    is_git: bool
    head_sha: str | None
    latest_commit_at: str | None
    dirty_file_count: int
    skipped_dirty_count: int
    latest_dirty_mtime: str | None
    repo_latest_at: str | None


class IndexFreshnessCheck(TypedDict):
    freshness: FreshnessStatus
    needs_refresh: bool
    reason: str


class FrontendStackInfo(TypedDict):
    primary: FrontendStackName
    frameworks: list[str]
    has_shadcn: bool
    recommended_a4_track: A4TrackName
    tracks: list[A4TrackName]


class PreflightResult(TypedDict):
    repo: str
    mcp: McpConfigInfo
    git_and_fs: RepoFreshnessInfo
    index_check: IndexFreshnessCheck
    frontend_stack: FrontendStackInfo


class ScoreCounts(TypedDict):
    p0: int
    p1: int
    p2: int
    coverage_gaps: int


class PenaltyBreakdown(TypedDict):
    p0_penalty: int
    p1_penalty: int
    p2_penalty: int
    coverage_penalty: int


class ScoreResult(TypedDict):
    overall: int
    grade: GradeName
    risk: RiskLevel
    tier: TierName
    counts: ScoreCounts
    penalty_breakdown: PenaltyBreakdown


class ScoreGateResult(ScoreResult):
    pass_threshold: int
    fail_on_p0: bool
    gate_passed: bool


class LiteralFinding(TypedDict):
    category: str
    file: str
    line: int
    snippet: str


class FileLiteralStats(TypedDict):
    literal_findings: int
    string_literals: int


class StringHeavyFileEntry(FileLiteralStats):
    file: str


class LiteralScanResult(TypedDict):
    target: str
    scanned_files: int
    ui_files: int
    skipped_binary: int
    skipped_tests: int
    counts: dict[str, int]
    top_string_heavy_files: list[StringHeavyFileEntry]
    findings: list[LiteralFinding]
    truncated: bool


class ElementClassification(TypedDict):
    tag: str
    has_handler: bool
    handler_name: str | None
    category: str
    async_guard_missing: bool
    non_button_async_action: bool
    a11y_missing_label: bool


class ElementEntry(ElementClassification):
    file: str
    line: int


class FormControlClassification(TypedDict):
    tag: str
    category: str
    has_binding: bool
    has_constraint: bool
    missing_accessible_label: bool
    placeholder_only_label: bool
    finite_set_select_candidate: bool
    validation_or_error_gap: bool


class FormControlEntry(FormControlClassification):
    file: str
    line: int


class FormControlsReport(TypedDict):
    total_inputs: int
    interactive_inputs: int
    accessible_label_coverage: float
    missing_label_gaps: int
    placeholder_only_gaps: int
    finite_set_select_candidates: int
    validation_or_error_gaps: int
    categories: dict[str, int]
    elements: list[FormControlEntry]
    truncated: bool


class UiScanResult(TypedDict, total=False):
    target: str
    scanned_files: int
    skipped_tests: int
    total_elements: int
    interactive_total: int
    interactive_rate: float
    a11y_label_gaps: int
    async_guard_missing_gaps: int
    non_button_async_gaps: int
    categories: dict[str, int]
    elements: list[ElementEntry]
    truncated: bool
    detected_input_tags: int
    runtime_verification_required: bool
    static_limitations: list[str]
    form_controls: FormControlsReport


class CodeShapeThresholds(TypedDict):
    max_file_lines: int
    max_fn_lines: int
    max_fn_cc: int
    max_nesting: int
    max_params: int
    tiny_fn_lines: int


class CodeShapeCounts(TypedDict):
    monolith_files: int
    long_functions: int
    complex_functions: int
    deep_nesting_functions: int
    high_param_functions: int
    tiny_functions: int
    untyped_functions: int
    weak_type_hits: int
    duplicate_type_names: int


class MonolithFileEntry(TypedDict):
    file: str
    lines: int
    imports: int
    symbols: int
    classes: int
    functions: int
    max_fn_lines: int
    max_fn_cc: int


class FunctionSmellEntry(TypedDict):
    file: str
    line: int
    name: str
    lines: int
    cc: int
    nesting: int
    params: int
    annotated_params: int
    has_return_annotation: bool
    reasons: list[str]


class WeakTypeSignal(TypedDict):
    file: str
    line: int
    kind: str
    detail: str


class DuplicateTypeEntry(TypedDict):
    name: str
    locations: list[str]


class CodeShapeScanResult(TypedDict):
    target: str
    scanned_files: int
    skipped_binary: int
    skipped_tests: int
    skipped_parse_errors: int
    thresholds: CodeShapeThresholds
    counts: CodeShapeCounts
    monolith_files: list[MonolithFileEntry]
    function_smells: list[FunctionSmellEntry]
    weak_type_signals: list[WeakTypeSignal]
    duplicate_type_names: list[DuplicateTypeEntry]
    truncated: bool


def emit_error(message: str) -> None:
    """统一向 stderr 输出单行 ERROR 诊断信息。"""
    print(f"ERROR: {message}", file=sys.stderr)
