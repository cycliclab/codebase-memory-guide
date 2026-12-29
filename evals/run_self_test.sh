#!/usr/bin/env bash
# codebase-memory-guide self-test harness
set -u
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILL_DIR="$REPO_DIR/skills/codebase-memory-guide"
VALIDATOR="${QUICK_VALIDATE:-}"
if [ -z "$VALIDATOR" ]; then
  for cand in \
    "$HOME/.agents/skills/skill-creator/scripts/quick_validate.py" \
    "$HOME/.gemini/config/skills/skill-creator/scripts/quick_validate.py" \
    "$HOME/.claude/skills/skill-creator/scripts/quick_validate.py"; do
    if [ -f "$cand" ]; then
      VALIDATOR="$cand"
      break
    fi
  done
fi
PASS=0
FAIL=0

ok()   { PASS=$((PASS+1)); echo "  PASS  $1"; }
bad()  { FAIL=$((FAIL+1)); echo "  FAIL  $1"; }

echo "=============================================================="
echo " codebase-memory-guide self-test"
echo "=============================================================="

echo "[1/5] skill-creator quick_validate.py"
if [ -n "$VALIDATOR" ] && [ -f "$VALIDATOR" ]; then
  if OUT="$(python3 "$VALIDATOR" "$SKILL_DIR" 2>&1)"; then
    ok "quick_validate.py passed: $OUT"
  else
    bad "quick_validate.py failed: $OUT"
  fi
else
  echo "  SKIP  quick_validate.py not found (set QUICK_VALIDATE to enable)"
fi

echo "[2/5] Script verification suite (evals/scripts/verify_scripts.py)"
if python3 "$REPO_DIR/evals/scripts/verify_scripts.py" >/dev/null 2>&1; then
  ok "verify_scripts.py: all script & fixture test suites passed"
else
  bad "verify_scripts.py exited non-zero"
fi

echo "[3/5] Required files, scripts, 10 scenarios, 8 templates & evals"
MISSING=0
TOTAL=0
for f in \
  "$SKILL_DIR/SKILL.md" \
  "$SKILL_DIR/agents/openai.yaml" \
  "$SKILL_DIR/scripts/validate_scope.py" \
  "$SKILL_DIR/scripts/check_preflight.py" \
  "$SKILL_DIR/scripts/scan_literals.py" \
  "$SKILL_DIR/scripts/scan_ui_elements.py" \
  "$SKILL_DIR/scripts/scan_code_shape.py" \
  "$SKILL_DIR/scripts/triage_prompt.py" \
  "$SKILL_DIR/scripts/score_and_gate.py" \
  "$SKILL_DIR/scripts/validate_report.py" \
  "$SKILL_DIR/scripts/_internal/__init__.py" \
  "$SKILL_DIR/scripts/_internal/contracts.py" \
  "$SKILL_DIR/scripts/_internal/fs_utils.py" \
  "$SKILL_DIR/scripts/_internal/py_shape.py" \
  "$SKILL_DIR/scripts/_internal/ui_lexer.py" \
  "$SKILL_DIR/scripts/_internal/ui_classifiers.py" \
  "$SKILL_DIR/references/cypher-templates.md" \
  "$SKILL_DIR/references/guardrails-v0.11.md" \
  "$SKILL_DIR/references/subagent-handoff.md" \
  "$SKILL_DIR/references/workflow-details.md" \
  "$SKILL_DIR/references/a4-ui-rules.md" \
  "$SKILL_DIR/references/action-handoffs.md" \
  "$SKILL_DIR/references/scenarios/scout.md" \
  "$SKILL_DIR/references/scenarios/trace.md" \
  "$SKILL_DIR/references/scenarios/impact.md" \
  "$SKILL_DIR/references/scenarios/arch.md" \
  "$SKILL_DIR/references/scenarios/audit.md" \
  "$SKILL_DIR/references/scenarios/pattern.md" \
  "$SKILL_DIR/references/scenarios/coverage.md" \
  "$SKILL_DIR/references/scenarios/security.md" \
  "$SKILL_DIR/references/scenarios/test-gap.md" \
  "$SKILL_DIR/references/scenarios/doc-drift.md" \
  "$SKILL_DIR/use-base/demand-shaping-grill.md" \
  "$SKILL_DIR/use-base/LICENSE-mattpocock-skills" \
  "$SKILL_DIR/example/inspection-plan.md" \
  "$SKILL_DIR/example/report-full.md" \
  "$SKILL_DIR/example/audit-report.md" \
  "$SKILL_DIR/example/impact-report.md" \
  "$SKILL_DIR/example/summary-table.md" \
  "$SKILL_DIR/example/delta-table.md" \
  "$SKILL_DIR/example/subagent-packet.md" \
  "$SKILL_DIR/example/handoff-plan.md" \
  "$REPO_DIR/CHANGELOG.md" \
  "$REPO_DIR/evals/evals.json" \
  "$REPO_DIR/evals/trigger-eval-set.json" \
  "$REPO_DIR/evals/tests/__init__.py" \
  "$REPO_DIR/evals/tests/_helpers.py" \
  "$REPO_DIR/evals/tests/test_scope_and_triage.py" \
  "$REPO_DIR/evals/tests/test_doc_contracts.py" \
  "$REPO_DIR/evals/tests/test_preflight.py" \
  "$REPO_DIR/evals/tests/test_scan_literals.py" \
  "$REPO_DIR/evals/tests/test_scan_ui_elements.py" \
  "$REPO_DIR/evals/tests/test_scan_code_shape.py" \
  "$REPO_DIR/evals/tests/test_score_and_report.py" \
  "$REPO_DIR/evals/fixtures/clean-repo/.mcp.json" \
  "$REPO_DIR/evals/fixtures/clean-repo/src/app.py" \
  "$REPO_DIR/evals/fixtures/defect-repo/src/worker.py" \
  "$REPO_DIR/evals/fixtures/defect-repo/src/frontend/dashboard.tsx" \
  "$REPO_DIR/evals/fixtures/defect-repo/src/forms/profile_form.tsx" \
  "$REPO_DIR/evals/fixtures/defect-repo/src/blob_stub.py" \
  "$REPO_DIR/evals/fixtures/bad-reports/missing-summary.md" \
  "$REPO_DIR/evals/fixtures/bad-reports/handoff-with-summary.md" \
  "$REPO_DIR/evals/fixtures/bad-reports/valid-report.md" \
  "$REPO_DIR/evals/fixtures/bad-reports/valid-report.json"; do
  TOTAL=$((TOTAL+1))
  if [ ! -s "$f" ]; then
    echo "    missing or empty: $f"
    MISSING=$((MISSING+1))
  fi
done
[ "$MISSING" -eq 0 ] && ok "all $TOTAL required skill/script/template/use-base/fixture/eval files exist and are non-empty" || bad "$MISSING missing/empty files"

echo "[4/5] Scenario structure & eval JSON schema integrity"
SCENARIO_ERR=0
for sc in scout trace impact arch audit pattern coverage security test-gap doc-drift; do
  sf="$SKILL_DIR/references/scenarios/$sc.md"
  for h in "## 1. Intent" "## 2. Tool Boundary" "## 3. Execution Steps" "## 4. Verification Gate" "## 5. Output & Next Steps"; do
    if ! grep -q "$h" "$sf"; then
      echo "    $sc.md missing heading: $h"
      SCENARIO_ERR=$((SCENARIO_ERR+1))
    fi
  done
done
if [ "$SCENARIO_ERR" -eq 0 ]; then
  ok "all 10 scenarios contain the 5 standard sections"
else
  bad "$SCENARIO_ERR missing headings"
fi

if python3 - "$REPO_DIR/evals/evals.json" "$REPO_DIR/evals/trigger-eval-set.json" <<'EOF'
import json, sys
evals = json.load(open(sys.argv[1], encoding="utf-8"))
assert evals.get("skill_name") == "codebase-memory-guide"
assert isinstance(evals.get("evals"), list) and len(evals["evals"]) >= 18
for item in evals["evals"]:
    for key in ("id", "name", "prompt", "expected_output", "expectations"):
        assert key in item, f"missing {key} in eval {item}"
trig = json.load(open(sys.argv[2], encoding="utf-8"))
assert isinstance(trig, list) and len(trig) == 22
assert sum(1 for x in trig if x.get("should_trigger")) == 11
assert sum(1 for x in trig if not x.get("should_trigger")) == 11
EOF
then
  ok "evals.json (18+ cases) and trigger-eval-set.json (22 queries: 11+ / 11-) schemas valid"
else
  bad "evals.json or trigger-eval-set.json schema check failed"
fi

echo "[5/5] Machine-readable summary & delegate alignment"
SUMMARY_ERR=0
for tpl in "$SKILL_DIR/example/audit-report.md" "$SKILL_DIR/example/impact-report.md" "$SKILL_DIR/example/summary-table.md" "$SKILL_DIR/example/report-full.md"; do
  LAST_TWO="$(awk 'NF{lines[++n]=$0} END{if(n>=2) printf "%s\n%s\n", lines[n-1], lines[n]}' "$tpl")"
  if ! printf '%s\n' "$LAST_TWO" | head -n1 | grep -qx "CBM-REVIEW-SUMMARY" \
     || ! printf '%s\n' "$LAST_TWO" | tail -n1 | grep -q "^Project: .*| Scenario: .*| Generated: "; then
    echo "    $tpl does not end with CBM-REVIEW-SUMMARY block"
    SUMMARY_ERR=$((SUMMARY_ERR+1))
  fi
done
P_ROOT="/""root/"
P_MNT="/""mnt/"
P_GM="gemini""-multi"
P_PROF='"profiles" / "'"4"'"'
LEAK_RE="${P_ROOT}|${P_MNT}|${P_GM}|${P_PROF}"
if [ "$SUMMARY_ERR" -eq 0 ] \
   && grep -q "## Modes" "$SKILL_DIR/SKILL.md" \
   && grep -q "STOP" "$SKILL_DIR/SKILL.md" \
   && grep -q "Copyright (c) 2026 Matt Pocock" "$SKILL_DIR/use-base/LICENSE-mattpocock-skills" \
   && grep -q "LICENSE-mattpocock-skills" "$SKILL_DIR/use-base/demand-shaping-grill.md" \
   && ! grep -rq "demand-shaping-handoff" "$SKILL_DIR" \
   && ! grep -rqE "serena|cbm2serena" "$SKILL_DIR" "$REPO_DIR/README.md" "$REPO_DIR/README-zh.md" \
   && ! grep -rqE "mattpocock-skills:|gstack:|\bwizard\b|\bponytail(-review)?\b|open-code-review-delegate|design-taste-frontend|\boil-ui\b" "$SKILL_DIR" "$REPO_DIR/README.md" "$REPO_DIR/README-zh.md" \
   && ! grep -qE "11 action handoffs|11 个操作交接" "$SKILL_DIR/agents/openai.yaml" "$REPO_DIR/README.md" "$REPO_DIR/README-zh.md" \
   && grep -q "12 action handoffs" "$SKILL_DIR/agents/openai.yaml" \
   && ! grep -q "Tier 2 / Tier 3" "$REPO_DIR/README.md" "$REPO_DIR/README-zh.md" \
   && grep -q "max(0, min(100," "$SKILL_DIR/references/workflow-details.md" \
   && ! grep -qE "NOT EXISTS \{[^}]*\|" "$SKILL_DIR/references/cypher-templates.md" \
   && grep -q "fan_in=2" "$SKILL_DIR/references/action-handoffs.md" \
   && grep -q "fan_in = 2" "$SKILL_DIR/references/scenarios/audit.md" \
   && ! grep -q "chrome-devtools" "$REPO_DIR/README.md" "$REPO_DIR/README-zh.md" \
   && ! grep -rqE --exclude-dir="__pycache__" "$LEAK_RE" "$SKILL_DIR" "$REPO_DIR/README.md" "$REPO_DIR/README-zh.md" "$REPO_DIR/CHANGELOG.md" "$REPO_DIR/evals/run_self_test.sh" \
   && grep -q "## 7. File-Level Monoliths, Import Coupling & Co-Change" "$SKILL_DIR/references/cypher-templates.md" \
   && grep -q "## 8. Type Convergence & Signature Gaps" "$SKILL_DIR/references/cypher-templates.md" \
   && grep -q "scan_code_shape.py" "$SKILL_DIR/SKILL.md" \
   && grep -q "AGY Dispatch Protocol" "$SKILL_DIR/references/action-handoffs.md" \
   && grep -q "Per-Document \`md-review\` Handoff" "$SKILL_DIR/references/action-handoffs.md" \
   && grep -qE "\*\*A12\*\*.*\`archify\` \+ \`project-cairn\`" "$SKILL_DIR/references/action-handoffs.md" \
   && grep -q "Missing downstream skills fallback" "$SKILL_DIR/references/action-handoffs.md" \
   && grep -q "Pure document-quality intent" "$SKILL_DIR/SKILL.md" \
   && grep -q "use-base/demand-shaping-grill.md" "$SKILL_DIR/SKILL.md" \
   && ! grep -q "Single-Agent" "$SKILL_DIR/example/inspection-plan.md" \
   && grep -q "code-review" "$SKILL_DIR/SKILL.md" \
   && grep -q "pstack-router" "$SKILL_DIR/SKILL.md" \
   && grep -q "no-prose" "$SKILL_DIR/SKILL.md" \
   && grep -q "no-comments" "$SKILL_DIR/SKILL.md" \
   && grep -q "A4-react" "$SKILL_DIR/SKILL.md" \
   && grep -q "A4-vue" "$SKILL_DIR/SKILL.md" \
   && grep -q "frontend-design" "$SKILL_DIR/SKILL.md" \
   && grep -q "emil-design-eng" "$SKILL_DIR/SKILL.md" \
   && grep -q "web-design-guidelines" "$SKILL_DIR/SKILL.md" \
   && grep -q "react-best-practices" "$SKILL_DIR/SKILL.md" \
   && grep -q "A4-react" "$SKILL_DIR/references/a4-ui-rules.md" \
   && grep -q "A4-vue" "$SKILL_DIR/references/a4-ui-rules.md" \
   && ! grep -qE "open-code-review([^-\w]|$)" "$SKILL_DIR/SKILL.md" "$SKILL_DIR/references/action-handoffs.md" "$SKILL_DIR"/example/*.md "$SKILL_DIR"/references/scenarios/*.md; then
  ok "CBM-REVIEW-SUMMARY tail placement, Modes/STOP gate, delegate alignment, count consistency & leak scan verified"
else
  bad "summary block placement, Modes/STOP gate, delegate alignment, count consistency, or leak scan failed"
fi

SKILL_VER="$(grep -m1 -E '^  version:' "$SKILL_DIR/SKILL.md" | sed -E 's/.*"([^"]+)".*/\1/')"
if [ -n "$SKILL_VER" ] \
   && grep -q "version-$SKILL_VER-blue" "$REPO_DIR/README.md" \
   && grep -q "version-$SKILL_VER-blue" "$REPO_DIR/README-zh.md" \
   && grep -q "^## \[$SKILL_VER\]" "$REPO_DIR/CHANGELOG.md"; then
  ok "version $SKILL_VER consistent across SKILL.md, READMEs, and CHANGELOG.md"
else
  bad "version mismatch across SKILL.md, READMEs, or CHANGELOG.md"
fi

if python3 - "$SKILL_DIR" <<'EOF'
import sys
from pathlib import Path

skill_dir = Path(sys.argv[1])
errors = []

skill_md = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
if len(skill_md) > 16000:
    errors.append(f"SKILL.md exceeds 16000 chars: {len(skill_md)}")
lines = skill_md.splitlines()
in_fm = False
for i, line in enumerate(lines, 1):
    if i == 1 and line == "---":
        in_fm = True
        continue
    if in_fm:
        if line == "---":
            in_fm = False
        continue
    if len(line) > 280:
        errors.append(f"SKILL.md:{i} body line exceeds 280 chars ({len(line)})")

for p in sorted((skill_dir / "references").glob("*.md")):
    sz = len(p.read_text(encoding="utf-8"))
    if sz > 12000:
        errors.append(f"references/{p.name} exceeds 12000 chars: {sz}")
for p in sorted((skill_dir / "references" / "scenarios").glob("*.md")):
    sz = len(p.read_text(encoding="utf-8"))
    if sz > 7000:
        errors.append(f"references/scenarios/{p.name} exceeds 7000 chars: {sz}")
for p in sorted((skill_dir / "example").glob("*.md")):
    sz = len(p.read_text(encoding="utf-8"))
    if sz > 5000:
        errors.append(f"example/{p.name} exceeds 5000 chars: {sz}")

# Markdown structural hygiene gate (multiple H1s, heading skips, inverted nested backticks)
import re
for p in sorted(skill_dir.rglob("*.md")):
    text = p.read_text(encoding="utf-8")
    rel = p.relative_to(skill_dir)
    in_code = False
    h1_count = 0
    prev_level = 0
    for idx, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        hm = re.match(r"^(#{1,6})\s+", line)
        if hm:
            lvl = len(hm.group(1))
            if lvl == 1:
                h1_count += 1
            if prev_level and lvl > prev_level + 1:
                errors.append(f"{rel}:{idx} heading skip H{prev_level}->H{lvl}")
            prev_level = lvl
        if re.search(r"`<[^>`\n]*`[^>`\n]*`[^>`\n]*>`", line):
            errors.append(f"{rel}:{idx} inverted nested backtick inside angle-bracket placeholder")
    if h1_count > 1:
        errors.append(f"{rel} has {h1_count} H1 headings")

if errors:
    for e in errors:
        print("   ", e)
    sys.exit(1)
EOF
then
  ok "Markdown size & SKILL.md line-length budgets verified"
else
  bad "Markdown size or line-length budget exceeded"
fi

echo "--------------------------------------------------------------"
echo "Summary: PASS=$PASS FAIL=$FAIL"
[ "$FAIL" -eq 0 ]
