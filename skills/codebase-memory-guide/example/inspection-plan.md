# Inspection Plan Template

Fill in this template during Phase 0 **only after the prompt passes the 4-dimension quality gate** and preflight probes, and **present it for user confirmation before running heavy scans or spawning subagents (all interactive modes; `--solo` skips printing and approval)**. If a natural-language prompt fails clarity/coverage triage, do **not** use this template — run the built-in interview in `use-base/demand-shaping-grill.md` instead.

## Inspection Plan

### 1. Project, Intent & Index Overview

- **Project**: `<project_name>` | **Root**: `<root_path>` | **Default Scope**: `<--scope or full repo>`
- **Prompt Intent Summary**: `<1-line summary of the request & runtime/semantic boundary exclusions>`
- **MCP Status**: `<Online (list_projects OK) | Offline>` | **MCP Configured**: `<Yes/No>`
- **Index Status**: `<status>` | **Indexed At**: `<indexed_at>` | **Repo Latest**: `<repo_latest_at>`
- **Index Freshness**: `<fresh | possibly_stale_watch_active | stale | unknown>` | **Watcher**: `<watch>`
- **Frontend Stack**: `<frontend_stack.framework or none>` | **Recommended A4 Track**: `<A4-react | A4-vue | A4-web | A4-ext | N/A>` (`has_shadcn=<true|false>`)
- **Dispatch Policy**: `<1 strictly read-only Subagent per confirmed scenario (N recommended)>`

### 2. Recommended Scenarios Pre-Allocation

| Selection | Scenario | Prompt Intent / Focus | Evidence Tier | Scope | Worker | Priority |
|---|---|---|---|---|---|---|
| `Recommended` | `<scenario_1>` | `<matched requirement & checklist focus>` | `Scout \| Verify \| Auditor \| Hybrid` | `<scope>` | `1 Subagent (read-only)` | `P0 \| P1 \| P2` |
| `Optional` | `<scenario_2>` | `<optional follow-on domain if helpful>` | `Scout \| Verify \| Auditor \| Hybrid` | `<scope>` | `1 Subagent (read-only)` | `P1 \| P2` |

### 2b. Parallel / Downstream Track (Only When Mixed Request Detected)

- Omit this section when the prompt is code/graph-only.
- When `triage_prompt.py` reports `suggested_dual_track: true` (e.g., dead code/isolated nodes + transitional prose, version remnants, or final-state wording):
  - **CBM Graph Track (this run)**: `<e.g., audit,doc-drift — verifies dead code, isolated nodes, and doc-vs-code claim drift>`.
  - **Downstream Doc-Hygiene Track (separate handoff, not emulated here)**: `/md-review <doc_path> [scenario] --format summary` (one doc per invocation; handles stale/transitional prose, delta bleed, low-signal/vague text, and final-state consistency).

### 3. Risk Warnings

- This inspection is **strictly read-only**; no source files, symbols, or directories will be modified.
- Any `partial`, `skipped`, `excluded`, or `stale` paths from `check_index_coverage` will be verified via direct local reads/greps before negative claims.
- Static AST and lexical scans cannot measure browser-computed CSS occlusion (`z-index`/`boundingBox`), runtime conditional visibility, or live HTTP API responsiveness; any such UI metrics will be labeled `Static Heuristic (Needs Browser Verification)` for downstream browser QA (`Action A8`).
- Pure semantic business-logic bugs outside AST/call-graph reach are flagged for handoff to `code-review` / `pstack-router (interrogate)`.

Confirm which scenarios to run? (reply `y` to run all `Recommended` scenarios with 1 read-only subagent per scenario, or specify which scenarios/scopes/tiers to run or skip)
