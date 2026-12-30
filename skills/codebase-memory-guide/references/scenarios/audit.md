# Scenario: `audit` — Full Graph Health & Code Smells

Default Evidence Tier: **Tier 3 (`Auditor`)**

## 1. Intent & Triggers

- Full repository graph health audit: dead code, isolated nodes, dangling/invalid references, duplicate calls, bloated/long-linear functions, callback hell / deep-loop / unguarded-recursion hotspots, excessive parameters, tiny over-split wrappers triaged by `fan_in`, Feature Envy, weak-typed exported signatures, and similar/cloned functions.
- Graph-assisted pre-review paired with `code-review` / `pstack-router (interrogate)`.

## 2. Tool Boundary & Anti-Patterns

- **Never use `search_graph` `min_degree=0` / `max_degree=0` as sole proof of dead code** (`search_graph` combines `in + out` degree and lacks direction filtering). Use `query_graph` Cypher templates for zero inbound (`dead code`) vs. zero `in + out` (`isolated nodes`).
- **Callback hell & nesting depth**: the graph does not store callback nesting depth directly; use `cognitive >= 25` + high `fan_out` from `query_graph` as candidates, then verify actual callback/nesting depth in source.
- Never declare dead code or dangling references without checking `is_exported`, `OVERRIDE`, `IMPLEMENTS`, `FFI`, decorators, CLI entry points, dynamic dispatch, and reflection in source + `search_code`/`grep`.

## 3. Execution Steps

1. Run `list_projects` (get `project`) + `index_status(project=...)` + `get_graph_schema(project=..., diagnostics="full")` (confirm available node properties and edges such as `SIMILAR_TO` / `SEMANTICALLY_RELATED`).
2. Run `query_graph(project=..., query=...)` templates from `references/cypher-templates.md` (when `--scope` is set, normalize trailing `/` and append `f.file_path STARTS WITH '<scope>/'` inside the template's `WHERE` using its node alias; page `has_more` / `next_cursor`):
   - Zero-inbound non-entry, non-exported, non-test functions/methods (dead code candidates) and unused module-level config/credential bindings (e.g., `API_KEY = os.environ.get(...)` never referenced after assignment).
   - Zero-inbound & zero-outbound functions/methods (isolated nodes).
   - Complexity/cognitive/fan-out & long-linear function hotspots (`f.lines >= 80`, `complexity >= 20`, `cognitive >= 25`, adjusting thresholds on small repos), parameter bloat (`param_count >= 5`), and deep-loop / `alloc_in_loop` / `linear_scan_in_loop` / `unguarded_recursion` candidates (`references/cypher-templates.md` §3).
   - Tiny functions (`lines <= 3`) triaged with `fan_in`: `fan_in = 0` (dead-code candidate), `fan_in = 1` (inlineable pass-through wrapper candidate), `fan_in = 2` (keep if reused across modules, else inline when trivial), `fan_in >= 3` (reused helper — keep).
   - Feature Envy candidates (`references/cypher-templates.md` §7: filter `src_file != target_file` and unresolved `-` after retrieval), weak-typed exported signatures (§8: missing `return_type` when supported by schema), and `SIMILAR_TO` / `SEMANTICALLY_RELATED` clones (§4, skip if absent in schema).
   - **Optional Python AST supplement**: for Python targets (or when CBM is offline/stale), run `python3 <skill-dir>/scripts/scan_code_shape.py <target>` to collect exact file LOC, function LOC, cyclomatic complexity, nesting depth, parameter count, bare `dict`/`Any` annotations, `cast`/`# type: ignore`, and duplicate `TypedDict`/`dataclass` names.
3. Check recursion / mutual-call depth via `get_architecture(project=..., aspects=["cycles"])` and `trace_path(project=..., function_name=...)` on suspect chains.
4. Check dangling/invalid references by cross-checking `search_code(project=..., pattern=...)` / `grep` hits for deprecated/removed symbols.
5. **JS/TS supplementary check (`knip`)**: when the target repository (or `--scope`) contains `package.json` and `knip` is available (`npx knip --reporter json` or `@knip/mcp`), run a read-only `knip` scan to catch unused npm dependencies, barrel `index.ts` re-exports, and orphaned files that AST-only `zero-inbound` queries can miss; cross-verify `knip` findings against `query_graph` / `search_code` before classifying them as confirmed dead code.
6. Run `check_index_coverage(project=..., paths=[...], scopes=[...])` on all audited scopes.

## 4. Verification Gate

- Read every P0/P1 candidate with `get_code_snippet(project=..., qualified_name=..., source_mode="full")` or local `read_file` before reporting it as confirmed.
- Direct-read/grep all `partial`, `skipped`, `excluded`, `stale`, or `coverage_unavailable` paths.

## 5. Output & Next Steps

- Fill `example/audit-report.md`, compute health score and CI gate via `scripts/score_and_gate.py` (scoring rubric in `references/workflow-details.md` §4), and validate `--output` artifacts via `scripts/validate_report.py`.
- **Next Steps** (`references/action-handoffs.md`): hand off confirmed dead code via **Action A5** (host edit tools + `no-comments`, re-checking zero inbound callers before deleting), long/complex/high-param functions, `fan_in=1` inlineable wrappers, and clone hotspots via **Action A2** (`simplify` + `no-comments` -> `impact` with split/inline/parameter-object guidance and behavior invariants; pair with `tdd` via **A8** when test coverage is missing), weak-typing/type-convergence gaps via **Action A6**, shared-lib/legacy modernization via **Action A11** (`gstack-router` `deslop-shared-libs` / `modernize`, or `modern-web-guidance` `legacy-scan` -> `retrieve` for frontend APIs), and suspected pure-logic bugs to `code-review` / `pstack-router (interrogate)`.
