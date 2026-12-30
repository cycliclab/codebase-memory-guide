# Detailed Guardrails (v0.11.0+ / Verified through v0.12.x)

Reference guardrails for `codebase-memory-mcp` pagination, coverage codes, snapshot diffs, ADR edits, and openCypher dialect limits.

## Pagination Rules
- `search_graph`: default 50 rows; continue via `offset=next_offset` while `has_more` is `true`. Page `semantic_query` independently via `semantic_offset=semantic_next_offset` while `semantic_has_more` is `true`.
- `query_graph`: `LIMIT` bounds query computation; `max_rows` (default 200, max 99998; `0` uses legacy max) controls visible page size. Continue via `cursor=next_cursor` keeping `query`/`project`/`graph` unchanged. On `stale_cursor`, re-run without `cursor`.
- `search_code`: pages 3 streams independently (`result_offset`, `raw_offset`, `directory_offset` with their reported next offsets).
- `get_file_outline`: continue via `offset += returned` while `has_more` is `true`.
- `trace_path`: continue via `cursor=next` (tree) or `cursor=next_cursor` (json) with traversal arguments unchanged (`budget` may increase). Defaults exclude tests (`include_tests=false`).
- `detect_changes`: pages snapshot sections independently via `changed_cursor`, `impact_cursor`, `module_cursor`, and `seed_cursor` (for `seeds="list"`).

## `check_index_coverage` Path Statuses (Observed v0.11.x)
> Always pass `paths=[...]` and/or `scopes=[...]` (at least one is required). Inspect `diagnostics="full"` raw output if statuses differ across versions.
- `no_recorded_issue`: no recorded gap (still not absolute proof; pair with `metadata.generation_matches` / `index_status`).
- `partial`: read the listed missed line ranges directly from source.
- `unusable` / `skipped`: read the source file directly via local tools.
- `excluded`: read the source or inspect `.gitignore` / `.cbmignore`.
- `coverage_unavailable`: metadata cannot answer; read source and reindex if unindexed.
- `outside_project` / `invalid_path`: request path syntax issue (project-relative path expected) or symlink escaping canonical root (do not follow outside root).

## `compare_graphs` & `manage_adr`
- `compare_graphs(base_project, target_project)`: per schema, returns deterministic target-only additions and base-only removals of stable node/edge identities, each capped by `limit` (default 200, max 1000) and a 512 KiB budget with exact totals and truncation reasons (and `scan_limit`, default 2,000,000). Check truncation reasons before assuming completeness; in v0.11.x, if qualified names include project prefixes, strip prefixes and cancel matching pairs before reporting real diffs.
- `manage_adr`: read first via `mode="outline"` or `mode="get"`. When modifying an existing ADR, prefer `mode="set_sections"` (`section_updates={exact "## heading": new_body}`, idempotent/safe to retry) over `mode="update"` (which overwrites the entire ADR document; reserve `mode="update"` for initial creation when no ADR exists).

## openCypher Dialect Caveats (Observed v0.11.x / v0.12.x)
> Single source of truth for `references/cypher-templates.md`. Always verify node/edge availability via `get_graph_schema(project=..., diagnostics="full")` first.
- **`NOT EXISTS { ... }`**: supports single-hop, single-edge-type `(var)-[:TYPE]->()` / `(var)<-[:TYPE]-()` only (no inner `WHERE`). **Verified trap**: `[:CALLS|USAGE|CALL_REFERENCE]` inside `NOT EXISTS` parses without error yet silently ignores types after `|` — always split into separate `AND NOT EXISTS` clauses.
- **`:Module.lines` / `:Module.complexity`**: remain `0`; aggregate `(f:Function OR f:Method)` per `f.file_path` (`count(f)`, `sum(f.lines)`, `sum(f.complexity)`) and cross-check file LOC via `wc -l` or `scripts/scan_code_shape.py`.
- **`IMPORTS` edge direction**: runs `:File -> :Module` (not `:Module -> :Module`) and emits multiple edges per imported symbol; use `count(DISTINCT ...)` for unique module `Ca`/`Ce`.
- **Property types**: `alloc_in_loop` and `linear_scan_in_loop` are integers (`> 0`), while `unguarded_recursion` is boolean.
- **Cross-node comparisons**: `WHERE f.file_path <> t.file_path` fails parsing; project both paths via `WITH` and filter `src_file != target_file` (and unresolved `-`) after retrieval.
