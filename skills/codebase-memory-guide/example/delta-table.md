# Delta Comparison Template (Follow-Up / Re-check)

> Prerequisite: **Before** and **After** scans must use identical `--scope`, `--tier`, and `--format` (otherwise mark incomparable). `Delta = After - Before` (negative = improved). Follow-up delta tables omit `CBM-REVIEW-SUMMARY`.

| Category | Before | After | Delta | Status |
|---|---|---|---|---|
| P0 Findings | `N` | `N` | `-N / 0 / +N` | Resolved / Remaining / Regressed |
| P1 Findings | `N` | `N` | `-N / 0 / +N` | Resolved / Remaining / Regressed |
| P2 Findings | `N` | `N` | `-N / 0 / +N` | Resolved / Remaining / Unchanged / Regressed |
| Cycles (`get_architecture`) | `N` | `N` | `-N / 0 / +N` | Clean / Resolved / Remaining / New Cycles |
| Snapshot Regressions (`compare_graphs`) | `N` | `N` | `-N / 0 / +N` | Clean / Resolved / Remaining / Regressed |

## Resolved / Remaining / New (Reference `#` IDs from Prior Report)

- **Resolved**: `<#ID symbol/issue fixed>`
- **Remaining**: `<#ID symbol/issue still open>`
- **New**: `<new findings introduced by edits, or none>`
