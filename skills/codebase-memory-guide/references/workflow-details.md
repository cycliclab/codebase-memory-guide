# Detailed Workflow, CLI Flags & Scoring Rubric

Load on demand from `SKILL.md` during Phase 0–4 execution, `--solo` CI runs, or report scoring. Subagents executing a single scenario checklist (`references/scenarios/<scenario>.md`) normally do not need this file.

## 1. CLI Flags & Examples

```text
/codebase-memory-guide <scenario: scout|trace|impact|arch|audit|pattern|coverage|security|test-gap|doc-drift|preset|s1,s2|full|all> [target] [--tier scout|verify|auditor] [--format full|summary|handoff] [--scope <path>] [--parallel] [--solo] [--pass-threshold N] [--fail-on-p0] [--output <file>] [json]
```

- **scenario**: one of the 10 read-only modes, comma-separated list (`arch,security,test-gap`), preset alias (`onboard` -> `scout,arch`; `cleanup` -> `arch,audit,doc-drift`; `pre-pr` -> `impact,pattern,test-gap`; `release` -> `audit,security,test-gap,doc-drift`), or `full`/`all` (`arch,audit,pattern,coverage,security,test-gap,doc-drift`).
- **target**: optional symbol name, file/dir path, literal/port/config key, or `base_branch`.
- **`--tier`**: `scout` | `verify` | `auditor`. When omitted, `validate_scope.py` picks the highest default tier (`scout -> scout`, `arch/audit -> auditor`, others -> `verify`), upgrading `verify -> auditor` for exhaustive claims or coverage gaps.
- **`--format`**: `full` (default, with `Next Steps`) | `summary` (compact table + `CBM-REVIEW-SUMMARY`) | `handoff` (subagent context packet, omits `CBM-REVIEW-SUMMARY`).
- **`--scope`**: subdirectory/file filter (`get_architecture.path`, `search_code.path_filter`, `search_graph.file_pattern`, `query_graph` `f.file_path STARTS WITH '<scope>'`, `check_index_coverage.scopes`; distinct from `detect_changes.scope`).
- **`--parallel`**: spawn 1 strictly read-only `invoke_subagent` per confirmed scenario concurrently (default for confirmed interactive plans and multi-scenario / `full` runs).
- **`--solo`**: headless CI mode skipping demand-shaping and `example/inspection-plan.md` confirmation (`exit 0/1/2`).
- **`--pass-threshold`**: minimum health score `0–100` (default `75`).
- **`--fail-on-p0`**: fail `--solo` CI gate whenever `P0 > 0`.
- **`--output`**: write report to a file (recommended for large `audit`/`coverage` outputs).
- **`json`**: append to also emit `{project, scenario, tier, coverage_gaps, counts, findings[], next_steps[]}`.

### Examples
- `/codebase-memory-guide scout` — Orient in a new repo, list hotspots and entry points.
- `/codebase-memory-guide trace 18765 --scope src/` — Locate port `18765` and trace callers.
- `/codebase-memory-guide impact main` — Assess diff blast radius before/after edits.
- `/codebase-memory-guide arch legacy-adapter` — Check cycles, God files, coupling (`IMPORTS`/`FILE_CHANGES_WITH`), duplicate types, and legacy removal.
- `/codebase-memory-guide audit src/ --output audit-report.md` — Audit dead code, long-linear/complex/high-param/`fan_in`-tiny hotspots, Feature Envy, weak typing, and optional `scan_code_shape.py`.
- `/codebase-memory-guide pattern "missing input validation" --scope api/` — Find handlers lacking boundary guards.
- `/codebase-memory-guide coverage i18n --scope frontend/` — Measure i18n/CSS coverage and denoise dead code.
- `/codebase-memory-guide cleanup --scope src/` — Preset shortcut expanding to `arch,audit,doc-drift`.
- `/codebase-memory-guide release --solo --fail-on-p0` — Pre-release preset gate expanding to `audit,security,test-gap,doc-drift`.
- `/codebase-memory-guide "scan interactive UI buttons/links and API error handling" --scope frontend/` — Composite prompt -> Phase 0 triage -> `inspection-plan.md` STOP -> 1 read-only subagent per scenario.

## 2. Phase 0: Fact Probe, Triage & Preflight Details

1. **Exemptions & pre-check**: explicit valid `<scenario>` (including presets) CLI invocations and `--solo` runs skip natural-language triage (run Step 3, skip Step 4, then proceed to Step 5; `--solo` without valid scenario exits `2`). Run `python3 <skill-dir>/scripts/triage_prompt.py --prompt "<raw prompt>"` as a deterministic hint (`explicit_cli` bypasses triage, `md_review` suggests doc-quality handoff, `agent_triage` invokes the 4-dimension check; `has_doc_hygiene` flags transitional/final-state prose intent and `suggested_dual_track` flags mixed code + doc-hygiene prompts for dual-track plan splitting).
2. **Pure document-quality intent -> `md-review`**: when the prompt only asks to review a Markdown document's logic, completeness, sections, references, redundancy, or format with no code-claim check, do **not** map to `doc-drift`. STOP and recommend `/md-review <path> [scenario]` (one doc per invocation). If `md-review` is missing, say so and stop — never emulate its rules.
3. **Facts-First read-only probe**: silently check workspace stack, `GLOSSARY.md` / `docs/adr/`, and optional read-only `list_projects` + `index_status`. **Never** run `index_repository`, `check_index_coverage`, `scan_literals.py`, `scan_ui_elements.py`, `scan_code_shape.py`, `query_graph`, or spawn subagents before Phase 0 gates pass.
4. **4-dimension triage (natural-language prompts)**:
   - **Target Clarity**: concrete module, symbol, endpoint, or UI control family (not bare `"scan inputs"` / `"扫描 输入框"`).
   - **Dimension & Coverage Completeness**: specifies defect classes, contracts, or metrics (not generic `"scan X"` / `"optimize code"`).
   - **Scenario Determinacy**: maps cleanly to a small unambiguous scenario set (not 3+ competing interpretations).
   - **Scope Boundability**: `--scope` or subtree is unambiguously boundable from prompt/workspace.
   - If `(1)–(3)` fail or `(4)` leaves conflicting scopes, **STOP** (no `inspection-plan.md`, no `index_repository`, no workers) and run `use-base/demand-shaping-grill.md`. Re-enter Step 5 once settled.
5. **Candidate mapping & local preflight**: map verified intent across the 10 scenarios, flag runtime/semantic gaps for `Action A8`, then run both (must exit `0`; exit `2` on error):
   - `python3 <skill-dir>/scripts/validate_scope.py --repo <repo> --scenario <scenario> [--scope <path>] [--tier <tier>] [--format <format>] [--output <file>] [--solo] [--parallel] [--pass-threshold N] [--fail-on-p0]`
   - `python3 <skill-dir>/scripts/check_preflight.py --repo <repo>`
6. **MCP liveness & index readiness**: call `list_projects` (match `root_path` -> exact `project` name) and `index_status(project=...)`. If indexed, re-run `check_preflight.py --repo <repo> --indexed-at <indexed_at> --watch <true|false> [--exclude-dir <not_indexed_dir> ...]`; if `not_indexed`, skip `--indexed-at` and follow the branch below:
   - **`MCP_OFFLINE`**: `--solo` or `Auditor` exits `2` immediately; interactive `Scout`/`Verify` asks inside the plan confirmation whether to fall back to `Provisional (MCP Offline)`.
   - **`not_indexed`**: call `index_repository(repo_path=..., mode="moderate")` once (`mode="full"` only for C macros or full scripts/docs; interactive runs may confirm before indexing very large repos).
   - **`in_progress`**: wait until ready (`--solo` uses a bounded wait: poll `status=true` up to 3 attempts / 60s) or allow `Scout` provisional fallback.
   - **`stale` (`needs_refresh=true`)**: skip `index_repository` when `--scope` is covered by `not_indexed.dirs` (record `excluded_subtree`); otherwise refresh once (`mode="moderate"`). On host `[CBM Guard]` skip, record `guarded_skip` and read dirty files directly without retrying.
7. **Confirmation gate**: fill `example/inspection-plan.md` (`MCP Status`, `Repo Latest`, `Index Freshness`, `1 Subagent` per scenario, `Scope`, `Tier`, boundary warnings) and **STOP** for user confirmation (`--solo` skips).

## 3. Phase 1–2: Dispatch & Local Scripts

- **Excluded-scope shortcut**: if `not_indexed.dirs` covers `--scope`, run `check_index_coverage(project=..., scopes=[<scope>])` once and inspect locally instead of empty graph queries.
- **Confirmed-scenario subagent dispatch** (interactive default and `--solo --parallel`): parent calls `check_index_coverage` once, packages `example/subagent-packet.md` per `references/subagent-handoff.md`, and spawns **1 strictly read-only `invoke_subagent` per confirmed scenario** concurrently (`TypeName: "self"` with read-only constraint when running `scripts/scan_*.py` or CBM MCP queries; `TypeName: "research"` only for pure local reads with parent-supplied context). Deduplicate by `(file, line, symbol)`.
- **Inline `--solo` path** (single-scenario `--solo`, or sequential fallback when the host lacks `invoke_subagent`; multi-scenario/`full` runs default to `parallel=true`):
  - `python3 <skill-dir>/scripts/scan_literals.py <target> [--max-findings N] [--include-tests]`
  - `python3 <skill-dir>/scripts/scan_ui_elements.py <target> [--include-inputs|--inputs-only] [--include-tests] [--max-elements N]`
  - `python3 <skill-dir>/scripts/scan_code_shape.py <target>` (optional Python AST shape/weak-type/duplicate-type supplement)

## 4. Phase 3–4: Scoring, Validation & Error Matrix

- **Severity rubric**:
  - `P0`: exploitable security sink, dependency cycle, broken mutation / error swallow causing silent data loss, untested critical security entry.
  - `P1`: missing input/DTO boundary, hardcoded internal URL/port/secret fallback, unanchored mutating route / missing gateway isolation, God File (`IMPORTS`/`FILE_CHANGES_WITH` + high `change_count`), unguarded recursion / loop hazard, missing exported-handler test, `a11y`/CSS-token violation, non-`<button>` async API trigger.
  - `P2`: missing `<button disabled={pending}>` re-entry lock, long-linear / high-param / Feature-Envy / `fan_in=1` tiny-wrapper smells, weak-typing escape hatches or non-breaking duplicate `Interface`/`Type`/`TypedDict`, unused CSS / dead helper, doc drift.
- **`--coverage-gaps` granularity**: `0` for `excluded`/`stale` paths once 100% of files in `--scope` are directly verified locally (`resolved_locally`); otherwise `1` per unverified subtree or skipped binary/unparseable unit.
- **Health score & CI gate**:
  - `python3 <skill-dir>/scripts/score_and_gate.py --p0 N --p1 N --p2 N --coverage-gaps N --tier <scout|verify|auditor> [--pass-threshold N] [--fail-on-p0] [--solo]` (`--tier` is recorded as metadata; pass `--tier verify` for `Hybrid`, i.e., local scan + Verify).
  - Formula (single source in `score_and_gate.py`; gate passes when `overall >= pass_threshold`): `max(0, min(100, 100 - (p0*25 + p1*8 + min(p2*2, 20) + coverage_gaps*5)))`.
- **Report templates**: `example/report-full.md`, `example/audit-report.md`, `example/impact-report.md`, `example/summary-table.md` (`--format summary`), `example/subagent-packet.md` (`--format handoff`).
- **Validation**: when `--output <file>` is set for Markdown reports, run `python3 <skill-dir>/scripts/validate_report.py <file> --format <format> [--json-file <json>]`. On write failure, print to stdout and report the failure explicitly.
- **Exit codes**: `0` pass | `1` gate or report validation failed | `2` invalid args/scenario/tier/format/repo/scope/output, negative counts, bad `--pass-threshold`, or `MCP_OFFLINE`.
- **Follow-Up (in-session, read-only)**: explain already-fetched findings without re-scanning; focused re-check on changed scope only; delta table via `example/delta-table.md`; regenerate format (`full`/`summary`/`handoff`/`json`) from existing findings.

## 5. Error Handling Matrix

| Condition | Action |
|---|---|
| `MCP_OFFLINE` / unreachable | `--solo` & `Auditor`: exit `2`. Interactive `Scout`/`Verify`: ask confirmation before `Provisional (MCP Offline)`. |
| `not_indexed` / `stale` | Call `index_repository(mode="moderate")` once (skip excluded `--scope` and `[CBM Guard]` `guarded_skip`). |
| `in_progress` | Wait (`status=true` if `async=true`) or provisional `Scout` local lookup. |
| Invalid scenario | Print valid 10 scenarios (`scout`, `trace`, `impact`, `arch`, `audit`, `pattern`, `coverage`, `security`, `test-gap`, `doc-drift`) and stop. |
| `query_graph` / `stale_cursor` | Call `get_graph_schema(project=..., diagnostics="full")`; on `stale_cursor`, re-run without `cursor`. |
| Coverage `partial` / `skipped` / `excluded` | Direct-read/grep flagged paths before any negative claim. |
