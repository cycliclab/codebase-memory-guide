# Action Scenarios & Downstream Skill Handoffs

`codebase-memory-guide` is strictly read-only. Complete the Inspection Scenario first, verify findings with `get_code_snippet` and `check_index_coverage`, then recommend matching Actions below under `Next Steps`.

**Notation**: `[in-session ...]` runs inside this skill (`use-base/`, read-only); everything else is a downstream handoff. `host edit tools` means the host agent's native editing tools.

**Missing downstream skills fallback**: If any external downstream skill (`simplify`, `prior-art`, `archify`, `md-review`, `project-cairn`, `openspec-sync-specs`, `openspec-update-change`, `open-code-review-delegate`, `reverse-skill-router`, `tdd`, `ask-matt`, `gstack-router`, UI skills, etc.) is missing, do **not** emulate its rules here; name the missing skill and emit a self-contained handoff block (verified `file:line`, symbols, invariants, verification commands).

**AGY Dispatch Protocol (User Slash vs. Agent JIT/MOUNT)**:
- **User-facing (`Next Steps`)**: slash commands (`/md-review <path> ...`, `/codebase-memory-guide impact`, `/tdd`, `/openspec-sync-specs`) are user-only shortcuts — emit them for confirmation, never execute them directly.
- **Hot-enabled global skills** (`tdd`, `md-review`, `open-code-review-delegate`, `openspec-sync-specs`, `openspec-update-change`, `prior-art`, `reverse-skill-router`, `dev-quick-test`): after approval, `read_file` the target `SKILL.md` directly.
- **Routers**: `ask-matt (<subskill>)` via `helper ask-matt <subskill>`; `gstack-router (<subskill>)` via `helper gstack-router <subskill>`.
- **Cold JIT/MOUNT skills** (`simplify`, `ponytail`, `ponytail-review`, `archify`, `project-cairn`, `ui-ux-pro-max`, `oil-ui`, `impeccable`, `design-taste-frontend`, `modern-web-guidance`, `chrome-extensions`): invoke `helper <name>` (`helper reset` unmounts afterward).
- **External CLIs (not skills)**: `rpa-wsl devtools` (via `rpa-wsl-cli` skill) and `knip` (optional JS/TS unused-code CLI). If unavailable, note the gap and suggest Playwright E2E / manual source checks instead.

## Action Routing Table

| ID | Action Scenario | Prerequisite | Downstream Chain |
|---|---|---|---|
| **A1** | Directory cleanup, monolith file splits & architecture alignment | `arch` | [in-session `use-base`] [opt: `prior-art`] -> host edit tools / `git mv` -> `impact` |
| **A2** | Function polish (long split, tiny `fan_in=1` inline, params, clones) | `audit` / `impact` | `simplify` / `ponytail` -> `impact` |
| **A3** | Hardcoded constants (`const.*`/`config.*`) & `.env` extraction | `coverage` + `trace` | host edit tools -> `simplify` -> `impact` |
| **A4** | UI / CSS token / copy redesign | `coverage` / `arch` | Routed UI skill (`references/a4-ui-rules.md` §4) -> `simplify` -> `impact` |
| **A5** | Dead code removal & semantic bug review | `audit` / `pattern` | host edit tools / `open-code-review-delegate` / `ponytail-review` |
| **A6** | Deep-module refactoring, decoupling & type convergence | `arch` / `audit` | [in-session `use-base`] -> `ask-matt` -> `tdd` -> `impact` |
| **A7** | Complex bug triage & root-cause fix | `trace` / `pattern` | `ask-matt` (`diagnosing-bugs`) -> `tdd` -> `open-code-review-delegate` |
| **A8** | Test-gap closure & runtime QA | `test-gap` / `impact` | `gstack-router` (`test-audit` / `qa`) / `tdd` / `rpa-wsl devtools` [+ `dev-quick-test`] |
| **A9** | Documentation & spec sync | `doc-drift` / `arch` | `md-review` + host edit tools [+ `openspec-sync-specs` / `openspec-update-change`] -> `doc-drift` |
| **A10** | Security hardening & exploit/protocol review | `security` / `pattern` | `reverse-skill-router` + `gstack-router` (`careful` / `guard`) |
| **A11** | Shared-lib deduplication & modernization | `audit` | `gstack-router` (`deslop-shared-libs` / `modernize`) / `modern-web-guidance` -> `simplify` / `ponytail` -> `impact` |
| **A12** | Live architecture diagramming & project memory | `arch` / `doc-drift` | `archify` + `project-cairn` |

## Handoff Contracts

- **A1 (Directory moves & monolith file splits)**: Carry stack, depth/cycles, `Current -> Target` (or `Monolith -> Split Modules` + compat facade), `lines`/`DEFINES`/`IMPORTS`/`change_count`, and trade-offs. Separate **directory moves** (`git mv`) from **in-place monolith splits** keeping public/CLI facades intact. When multiple layouts exist, run `use-base/demand-shaping-grill.md` first (optionally benchmarked via `prior-art`). Finish with `impact`.
- **A2 (Function polish)**: Carry `file:line`, `lines`/`CC`/`cognitive`/`param_count`/`fan_in`, and behavior invariants. Classify each target:
  - Long / complex / deep-nesting -> extract cohesive stage helpers (keep orchestration flat).
  - Tiny (`lines <= 3`): `fan_in=0` -> route to `A5`; `fan_in=1` pass-through -> inline & remove; `fan_in=2` -> keep if reused across modules, else inline when single-expression pass-through; `fan_in>=3` reused helper -> keep.
  - Excess params (`>= 5`) -> typed parameter object / `dataclass` / interface.
  - Clones (`SIMILAR_TO`) -> shared helper (or `A11` across shared libs).
  - If high `fan_in` lacks tests, lock behavior via `tdd` (`A8`) first. Close with `simplify` (or `helper ponytail`) -> `impact`.
- **A3 (Constants & `.env` extraction)**: Carry live `trace_path` callers classified into business constants (`const.*`/`config.*`) vs. runtime/env params (`.env` + `.env.example` + typed loader; never commit real secrets), extract via host edit tools, clean with `simplify`, finish with `impact`.
- **A4 (UI redesign)**: Settle scope trimming, `A1` splits, `A6` gateways, `A5` dead UI, and `DESIGN.md` conflicts **before** `A4` to avoid CSS/DOM churn (skip `A4` for `<= 2`-line copy/spacing tweaks with no layout or token changes). Pass only live UI components (dead UI excluded; prioritize high-fan-in first) plus verified gaps from `references/a4-ui-rules.md` §1–§3, pick **ONE** primary UI workflow + orthogonal Web/extension layer per `references/a4-ui-rules.md` §4, then prune dead CSS/DOM via `simplify` -> `impact`.
- **A5 (Dead code & semantic review)**: Delete verified zero-inbound symbols (and `knip`-confirmed unused files/exports/deps in JS/TS) with host edit tools after re-checking inbound callers; send diff/rule scope to `open-code-review-delegate` or `helper ponytail-review` for untouched-file breakage checks.
- **A6 (Deep modules, decoupling & type convergence)**: Run `use-base/demand-shaping-grill.md` first using `IMPORTS` `Ca`/`Ce`, `FILE_CHANGES_WITH`, `Feature Envy`, cycles, boundaries, and type-convergence targets (duplicate `Interface`/`Type`/`TypedDict`/`dataclass`, bare `dict`/`any`, `cast`/`type: ignore`, magic-string enums). Hand off to `ask-matt` (`improve-codebase-architecture` / `codebase-design` / `domain-modeling`) -> `tdd` -> `impact`.
- **A7 (Bug triage & root-cause fix)**: Pass exact `trace_path` call chain and `pattern` omission site (strict-schema/nullable traps, retry amplification, resource leaks, missing idempotency) to `ask-matt` (`diagnosing-bugs`) -> `tdd` -> `open-code-review-delegate`.
- **A8 (Test-gap closure & runtime QA)**: Pass ranked zero-test hotspots (dead code excluded), `impact` `HIGH` callers, and lifecycle contract E2E baselines (`docs/lifecycle.md` if present). For `scan_ui_elements.py` runtime checks (computed occlusion `getBoundingClientRect`/`getComputedStyle`, live HTTP API status), pass selectors/endpoints to `rpa-wsl devtools` (`take_snapshot` / `get_css_styles` / `list_network_requests` / `evaluate_script` / `lighthouse_audit` via `rpa-wsl-cli`), `gstack-router` (`qa`), or Playwright E2E (no always-on `chrome-devtools` MCP required).
- **A9 (Docs & spec sync)**: Pass verified doc-drift findings (`file:line` in doc + code evidence, lifecycle chain/policy drift) to `md-review` (read-only), apply verified doc edits via host edit tools (route `openspec/` drift to `openspec-sync-specs` / `openspec-update-change`), and re-run `/codebase-memory-guide doc-drift`.
  - **Per-Document `md-review` Handoff** (one document per invocation; emit commands only, never run inside a subagent):

    | Document | Command | Scenario mapping | Input carried |
    |---|---|---|---|
    | `<doc path>` | `/md-review <path> [scenario] --dimensions <n,...> --format summary` | `docs/adr/*` -> `adr`; API -> `api`; tech design -> `tdd`; arch -> `add`; `README`/other -> omit | verified stale claims (`file:line` + code evidence) |

  - De-duplicate `md-review` dimension 4 (`References`) via `--dimensions` (e.g. `1,2,3,5,6`) unless broken-link checks are wanted. Recommend `--format summary` or `full` only (never `--format fix`). If `md-review` is missing, output the table noting it is required.
- **A10 (Security hardening)**: Pass `Entry -> Auth/RateLimit/Validation -> Sink` traces (injection, upload/parser caps, privileged config boundaries, DoS/OOM guards) to `reverse-skill-router` and wrap edits under `gstack-router` (`careful` / `guard`).
- **A11 (Shared-lib dedup & modernization)**: Route Web DOM/CSS/legacy APIs to `modern-web-guidance` (`legacy-scan` -> `retrieve`), and shared-lib `SIMILAR_TO` clones/wrappers/non-frontend upgrades to `gstack-router` (`deslop-shared-libs` / `modernize`). Close with `simplify` / `ponytail` -> `impact`.
- **A12 (`archify` + `project-cairn`)**: Pass verified module topology, `boundaries`/`layers`, and `HTTP_CALLS` edges to `archify` for code-backed interactive HTML diagrams, and enduring architectural rules/cross-session findings to `project-cairn` (excludes `md-review` and `grill-with-docs`).
