---
name: codebase-memory-guide
description: 'Read-only, graph-first code intelligence workflow for codebase-memory-mcp across 10 inspection scenarios (scout, trace, impact, arch, audit, pattern, coverage, security, test-gap, doc-drift) with Evidence Tiers and 12 Action Scenario handoffs. Use whenever orienting in a repo, tracing call chains or ports, assessing diff blast radius, auditing dead code/cycles/boundaries/security sinks/test gaps/doc drift/i18n-CSS literals, or running multi-scenario parallel inspections and --solo CI health gates. Interactive natural-language prompts first pass a read-only prompt-quality gate (underspecified requests are clarified through the built-in read-only use-base interview; pure document-quality requests route to md-review) and then an inspection-plan confirmation gate.'
license: MIT
allowed-tools: Read, Glob, Grep, Bash, Write
metadata:
  author: cycliclab
  version: "1.4.0"
  category: code-intelligence
  related_skills: [code-review, ask-matt, gstack-router, pstack-router, tdd, prior-art, md-review, openspec, reverse-skill-router, simplify, no-prose, no-comments, archify, project-cairn, frontend-design, impeccable, emil-design-eng, web-design-guidelines, react-best-practices, composition-patterns, react-view-transitions, vue-antfu, shadcn, ui-ux-pro-max, modern-web-guidance, chrome-extensions]
---

# Codebase Memory Guide (codebase-memory-mcp)

Read-only, graph-first code intelligence workflow. Discover via graph, verify in source/`check_index_coverage`, and emit edits under `Next Steps`. `Write` is solely for `--output`/`handoff-plan.md` (MCP/subagents use host permissions).

## Inspection Scenarios (Read-Only)

Load only the matching checklist under `references/scenarios/<scenario>.md` when running a scenario.

| Scenario | Focus | Default Tier | Primary Tools |
|---|---|---|---|
| `scout` | Repo orientation, hotspots, entry points | Tier 1 (`Scout`) | `list_projects`, `index_status`, `get_architecture`, `search_graph` |
| `trace` | Call chains, `HTTP_CALLS`, port/config literal origins | Tier 2 (`Verify`) | `search_code`/`grep`, `trace_path`, `get_code_snippet` |
| `impact` | Diff blast radius & snapshot regression | Tier 2 (`Verify`) | `detect_changes`, `trace_path(inbound)`, `compare_graphs`, `check_index_coverage` |
| `arch` | Boundaries, cycles, God files, coupling, types, legacy | Tier 3 (`Auditor`) | `get_architecture`, `query_graph`, `manage_adr`, `scan_code_shape.py` |
| `audit` | Dead code, long/complex/tiny/`fan_in`, Feature Envy, smells | Tier 3 (`Auditor`) | `query_graph`, `check_index_coverage`, `get_code_snippet`, `scan_code_shape.py` |
| `pattern` | Contract omissions, DTO/null, retry/OOM, weak typing | Tier 2 (`Verify`) | `search_graph`, `search_code`/`grep`, `trace_path` |
| `coverage` | Constants, `.env`, i18n, optional UI/CSS/a11y/forms | Hybrid (`Verify`) | `scan_literals.py`, `scan_ui_elements.py`, `search_code`, `search_graph` |
| `security` | Entry-to-sink trust boundaries, auth/rate/origin guards | Tier 2 (`Verify`) | `get_architecture`, `search_code`/`grep`, `trace_path` |
| `test-gap` | Untested high-fan-in/complex/changed symbols & E2E chains | Tier 2 (`Verify`) | `get_architecture(hotspots)`, `query_graph`, `trace_path(include_tests=true)` |
| `doc-drift` | Stale `README`/`ADR`/`API` claims vs. graph | Hybrid (`Verify`) | `read_file`/`grep`, `get_architecture`, `search_graph` |

## Scenario Presets (Shortcuts)

| Preset | Expanded Scenarios | Typical Use |
|---|---|---|
| `onboard` | `scout,arch` | Fast repo orientation, hotspots, boundaries & legacy overview |
| `cleanup` | `arch,audit,doc-drift` | Dead code, isolated nodes, legacy architecture & stale doc claims |
| `pre-pr` | `impact,pattern,test-gap` | Diff blast radius, contract omissions & missing tests |
| `release` | `audit,security,test-gap,doc-drift` | Pre-release convergence, security, test gaps & doc sync |
| `full` / `all` | `arch,audit,pattern,coverage,security,test-gap,doc-drift` | Comprehensive multi-scenario sweep |

## Action Scenarios (Post-Inspection Handoffs)

Finish an Inspection Scenario first, then load `references/action-handoffs.md` on demand for chains, AGY dispatch, and contracts (`A1`-`A12`):

- **A1** Directory cleanup, monolith file splits & architecture alignment
- **A2** Function polish (split long, inline tiny `fan_in=1`, param objects, clones; `simplify` + `no-comments`)
- **A3** Hardcoded constants (`const.*`/`config.*`) & `.env` extraction
- **A4** UI / CSS token / copy redesign — stack-specialized (`A4-react`/`A4-vue`/`A4-web`/`A4-ext` + `A4-visual`; `references/a4-ui-rules.md`)
- **A5** Dead code removal & semantic bug review (`code-review` / `pstack-router (interrogate)` + `no-comments`)
- **A6** Deep-module refactoring, decoupling & type convergence
- **A7** Complex bug triage & root-cause fix
- **A8** Test-gap closure & runtime QA (`rpa-wsl devtools` / Playwright)
- **A9** Documentation & spec sync (`md-review` per-document + `no-prose` + `openspec`)
- **A10** Security hardening & protocol/exploit review
- **A11** Shared-lib deduplication & modernization
- **A12** Live architecture diagramming & project memory

## Usage

```text
/codebase-memory-guide <scenario|preset|s1,s2|full|all> [target] [--tier scout|verify|auditor] [--format full|summary|handoff] [--scope <path>] [--parallel] [--solo] [--pass-threshold N] [--fail-on-p0] [--output <file>] [json]
```

Full flag semantics, examples, Phase 0–4 commands, severity rubric, and error matrix live in `references/workflow-details.md`.

## Evidence Tiers

- **Scout (Tier 1)**: fast orientation; skip `check_index_coverage`; mark findings provisional; never claim absence or dead code.
- **Verify (Tier 2 — default)**: verify `index_status`, trace relevant directions, read `get_code_snippet`, finish pagination, run `check_index_coverage` on cited paths.
- **Auditor (Tier 3 — exhaustive/structural)**: require current index generation, bounded scope, full pagination, `check_index_coverage`, and direct local reads for every gap.
- **Hybrid (`Verify`)**: local deterministic scan (`scripts/scan_*.py` or doc read) paired with Tier 2 graph verification (`--tier verify` in `scripts/score_and_gate.py`).

## Modes

- **Interactive Mode (default)**: applies to all non-`--solo` calls. Runs Phase 0 read-only probes + prompt-quality gate, pauses at `example/inspection-plan.md` (**STOP** for confirmation), then dispatches **1 strictly read-only `invoke_subagent` per confirmed scenario**.
- **Solo Mode (`--solo`)**: CI/headless mode; skips demand shaping and plan STOP (`exit 2` without valid `<scenario>`/preset or required target like `impact`'s base ref); runs Phase 1–4 and exits `0` (pass), `1` (gate/report fail), or `2` (input/MCP error).

## Workflow (Strictly Read-Only)

Never edit source files, delete dead code, or move directories inside this skill. Emit all changes under `Next Steps` (`A1`-`A12`). Load `references/workflow-details.md` when executing Phase 0–4 details.

1. **Phase 0 — Triage, Probe & Plan Gate** (`Facts First, Zero Silent Assumptions`):
   - Run `scripts/triage_prompt.py --prompt "<raw prompt>"` (hint only). Explicit valid `<scenario>`/preset and `--solo` bypass natural-language triage.
   - **Pure document-quality intent** (no doc-vs-code claim) -> **STOP** and recommend `/md-review <path> [scenario]`; never map to `doc-drift` or emulate `md-review`.
   - **Mixed code + doc-hygiene intent** (`suggested_dual_track: true` in `triage_prompt.py`) -> split in `example/inspection-plan.md` into Track 1 (CBM scenarios like `audit,doc-drift`) and Track 2 (downstream `md-review` prose cleanup); never emulate `md-review`.
   - Silently inspect local workspace/`GLOSSARY.md`/`docs/adr/` and optional read-only `list_projects` + `index_status`. Do **not** run `index_repository`, `scan_*.py`, `query_graph`, or subagents yet.
   - If natural-language triage fails (Target Clarity, Dimension/Coverage, Scenario Determinacy, Scope Boundability), **STOP** and run the built-in read-only interview `use-base/demand-shaping-grill.md`.
   - Once clear: run `scripts/validate_scope.py` + `scripts/check_preflight.py`, probe MCP/index freshness (`MCP_OFFLINE` aborts `--solo`/`Auditor` with exit `2`), print `example/inspection-plan.md`, and **STOP** (`--solo` skips plan print & STOP).
2. **Phase 1 — Scenario Lock**: lock confirmed scenarios/flags and load `references/scenarios/<scenario>.md` (plus `references/cypher-templates.md` if querying).
3. **Phase 2 — Execution**:
   - Parent runs `check_index_coverage` once and dispatches **1 read-only `invoke_subagent` per confirmed scenario** (`references/subagent-handoff.md`; `self` for `scan_*.py`/CBM MCP, `research` for pure local reads; run sequentially if host lacks `invoke_subagent`).
   - Single-scenario `--solo` may run inline; Python AST shape checks use `scripts/scan_code_shape.py`.
4. **Phase 3 — Verify, Score & Report**: confirm findings via source + `check_index_coverage`, score via `scripts/score_and_gate.py`, render `example/*.md`, and end `full`/`summary` with `CBM-REVIEW-SUMMARY` (`handoff` omits it):
   ```text
   CBM-REVIEW-SUMMARY
   Project: <project_name> | Scenario: <scenario(s)> | P0: N | Coverage gaps: N | Actions: N | Generated: <timestamp>
   ```
5. **Phase 4 — Validate & Follow-Up**: validate `--output` Markdown/JSON with `scripts/validate_report.py`; keep Follow-Up read-only (`example/delta-table.md`, focused re-check, format regen).

## Critical Guardrails (v0.11.0+)

1. **`search_graph` has no `direction` filter**: use `query_graph` Cypher for inbound-only / dead-code / isolated checks.
2. **Mutually exclusive search modes**: never pass `query` and `semantic_query` together in `search_graph`.
3. **`trace_path` paging & tests**: use `direction="inbound"` for callers and `include_tests=true` when tests matter.
4. **Scoping & dialect traps**: `get_architecture` aspects `system_structure`/`cycles` ignore/forbid `path`; see `references/guardrails-v0.11.md` for pagination, coverage codes, and Cypher traps (`Module.lines=0`, `File-[:IMPORTS]->Module`, single-edge `NOT EXISTS`).
5. **Graph, text & runtime boundary**:
   - Literals & UI declarations -> `scan_literals.py` / `scan_ui_elements.py` / `search_code`; Python AST shape/weak types -> `scan_code_shape.py`.
   - Pure logic bugs -> `code-review` / `pstack-router (interrogate)`; runtime DOM occlusion / live HTTP checks -> `Action A8` (`rpa-wsl devtools` / Playwright).

## Error Handling

See the full matrix in `references/workflow-details.md` §5. Key rules: `MCP_OFFLINE` aborts `--solo`/`Auditor` (`exit 2`); never repeat `index_repository` after `[CBM Guard]` `guarded_skip`; always direct-read `partial`/`skipped`/`excluded` paths before negative claims.

## References, Built-In Base & Templates (Load on Demand)

- `use-base/demand-shaping-grill.md` — Built-in read-only grill interview (MIT; notice in `use-base/LICENSE-mattpocock-skills`)
- `references/workflow-details.md` — Full CLI flags, examples, Phase 0–4 commands, severity/scoring rubric, error matrix
- `references/scenarios/{scout,trace,impact,arch,audit,pattern,coverage,security,test-gap,doc-drift}.md` — Scenario checklists
- `references/a4-ui-rules.md` — Action A4 UI/CSS/a11y checklist & routing matrix
- `references/cypher-templates.md` — Live-tested openCypher queries (§1–§8 with ToC)
- `references/guardrails-v0.11.md` — Pagination, coverage codes, Cypher dialect caveats, `compare_graphs` & `manage_adr`
- `references/subagent-handoff.md` — Per-scenario read-only subagent dispatch & context packet protocol
- `references/action-handoffs.md` — Action Scenarios (`A1`-`A12`), AGY dispatch protocol & downstream contracts
- `scripts/{validate_scope,check_preflight,triage_prompt,scan_literals,scan_ui_elements,scan_code_shape,score_and_gate,validate_report}.py` — Thin CLI wrappers backed by `scripts/_internal/`
- `example/{inspection-plan,report-full,audit-report,impact-report,summary-table,delta-table,subagent-packet,handoff-plan}.md` — Output templates
