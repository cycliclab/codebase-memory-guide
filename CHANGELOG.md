# Changelog

## [Unreleased]

### Added
- Scenario preset aliases `SCENARIO_PRESETS` (`onboard`, `cleanup`, `pre-pr`, `release`) in `scripts/_internal/contracts.py` and `scripts/validate_scope.py`, plus matching tables/examples in `SKILL.md`, `references/workflow-details.md`, `README.md`, and `README-zh.md`.
- Dual-track mixed-request triage in `scripts/triage_prompt.py` (`DOC_HYGIENE_TERMS_RE`, `has_doc_hygiene`, `suggested_dual_track`) and optional section `2b` in `example/inspection-plan.md` to split code-graph checks from downstream `md-review` final-state/transitional prose cleanup without emulating `md-review`.
- Stack-specialized Action A4 UI routing matrix in `references/a4-ui-rules.md` §4 (`A4-react` / `A4-vue` / `A4-web` / `A4-ext` driven by `check_preflight.py` `frontend_stack.recommended_a4_track` & `has_shadcn`, orthogonal `A4-visual` workflow `frontend-design` / `impeccable` / `emil-design-eng`, and `web-design-guidelines` audit gate) plus `Frontend Stack` / `Recommended A4 Track` fields in `example/inspection-plan.md`.

### Changed
- Deduplicated downstream skill handoffs and aligned AGY dispatch topology across `SKILL.md`, `references/action-handoffs.md`, `references/scenarios/*.md`, `example/*.md`, `README.md`, `README-zh.md`, and `evals/run_self_test.sh`: retired `open-code-review-delegate`, `ponytail`, `ponytail-review`, `design-taste-frontend`, and `oil-ui` in favor of `code-review`, `pstack-router` (`interrogate`, `create-verification-skill`), `no-prose`, `no-comments`, project-local `openspec` subskills, and explicit CLI classification (`rpa-wsl devtools`, `knip`, `dev-quick-test`).

## [1.4.0] - 2026-12-22

### Added
- Shared stdlib package `skills/codebase-memory-guide/scripts/_internal/` (`contracts.py`, `fs_utils.py`, `py_shape.py`, `ui_lexer.py`, `ui_classifiers.py`) unifying CLI contracts, exit codes, ignore dirs, test/binary detection, and UI lexer/classifier logic across all scripts.
- Optional pure-stdlib Python AST shape & type-convergence scanner `skills/codebase-memory-guide/scripts/scan_code_shape.py` (monolith files, long-linear functions, CC, nesting, param counts, tiny functions, untyped signatures, bare `dict`/`Any`, `cast`, `tokenize.COMMENT`-accurate `# type: ignore`, duplicate `TypedDict`/`NamedTuple`/`Protocol`/`Enum`/`dataclass` names).
- Live-tested Cypher templates `§7` (file-level monoliths, `:File-[:IMPORTS]->:Module` `Ca`/`Ce` with `count(DISTINCT ...)`, `FILE_CHANGES_WITH`, `change_count`, `Feature Envy`) and `§8` (duplicate `Interface`/`Type`, missing exported `return_type`) in `references/cypher-templates.md`, with openCypher dialect caveats consolidated in `references/guardrails-v0.11.md`.
- Extracted `skills/codebase-memory-guide/references/workflow-details.md` (CLI flags, examples, Phase 0–4 commands, severity/scoring rubric, error matrix) and modular `evals/tests/` suite (`test_doc_contracts.py` enforcing doc-to-`contracts.py` tier parity, Cypher dialect/limit safety, and section-prefix hygiene).
- Evals 16–21 (`monolith-coupling-and-type-convergence`, `function-shape-and-python-ast-audit`, `cypher-not-exists-single-edge`, `impact-pre-edit-and-dual-cycles`, `security-inverse-rate-and-redaction`, `tiny-wrapper-fan-in-2-and-test-globs`; 22 evals total).

### Changed
- Self-converged oversized Markdown docs: slimmed `SKILL.md` (-64.8%), deduplicated `references/action-handoffs.md` (-46.4%), moved A4 routing matrix to `references/a4-ui-rules.md` §4, added `Quick Index` ToC to `references/cypher-templates.md`, and enforced Markdown size, single-H1, heading-skip, and nested-backtick budgets in `evals/run_self_test.sh`.
- Strengthened inspection & action contracts after full 29-doc `/md-review` audit and 3-round evaluation: split `NOT EXISTS` in `§1` isolated-node query into 6 single-edge clauses, raised `§5`/`§7` pre-filter `LIMIT` to `200`, added `fan_in=2` triage, pre-edit `impact` & dual-snapshot `cycles` diff, inverse `security` rate/bounds check + secret redaction, `test_*.py`/`*.test.*` & `excluded` local fallback in `test-gap`, `max(0, min(100, ...))` formula clamp in `workflow-details.md`, and aligned `README.md`/`README-zh.md` default Tiers and `rpa-wsl devtools` Action A8.
- Removed hardcoded profile/local paths in `check_preflight.py` and `evals/run_self_test.sh`; kept all 7 existing CLI script contracts backward compatible and skill AGY-specialized.

### Fixed
- `scan_ui_elements.py`: skips comments and `<script>`/`<style>` blocks, matches member JSX tags (`<UI.Button>`, `<Form.Input>`) safely, emits exact `truncated` and `skipped_tests`, and supports `--include-tests` (preserving documented zero-denominator semantics).
- `scan_literals.py`: exact `truncated`, extension-aware `#` comment skipping, and `0.0.0.0` URL double-count avoidance.
- `triage_prompt.py`: shares `CLI_VALUE_FLAGS` (including `--repo`) from `_internal/contracts.py`.
- `cypher-templates.md`, `example/report-full.md`, and `example/subagent-packet.md`: fixed H1→H3 skip, dual H1, inverted nested backticks, misleading `is_exported = false` comment, and unified `<project_name>` summary markers.

## [1.3.0]

### Added
- Phase 0 read-only fact probe and 4-dimension prompt-quality gate (Target Clarity, Dimension & Coverage, Scenario Determinacy, Scope Boundability).
- Built-in read-only grill interview `use-base/demand-shaping-grill.md` (adapted from `grilling` / `grill-me` / `grill-with-docs`, MIT; notice in `use-base/LICENSE-mattpocock-skills`), always used for Phase 0 demand shaping and Actions A1 / A6.
- Pure document-quality prompts route to `md-review`; Action A9 handles documentation & spec sync (`md-review` per-document read-only table + host edit tools + optional `openspec-sync-specs` / `openspec-update-change` -> `doc-drift`), and Action A12 handles live architecture diagramming & project memory (`archify` + `project-cairn`).
- `scripts/triage_prompt.py` deterministic prompt pre-check (routing hint only, supporting flag-before-positional forms and `--solo` missing-scenario checks).
- `scripts/scan_literals.py` `top_string_heavy_files` ranking, `.env.*` variant checks, and default test-file exclusion (`--include-tests` opt-in).
- `scripts/scan_ui_elements.py --include-inputs` / `--inputs-only` form-control scan (`form_controls` metrics) with multiline `<label>` / conditional rendering detection.
- `scripts/check_preflight.py` multi-client MCP config detection (`.vscode/mcp.json`, Claude Code, Cursor, Codex, Antigravity) and `validate_scope.py` repository-boundary guard.
- Missing downstream skills fallback contract in `references/action-handoffs.md`.
- Evals 9-17 and form-control fixture (`evals/fixtures/defect-repo/src/forms/`).

### Changed
- Interactive invocations always stop at `example/inspection-plan.md` for confirmation; `--solo` skips both gates.
