"""scan_ui_elements.py 交互触发器、表单控件与词法边界测试。"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

_TESTS_DIR = str(Path(__file__).resolve().parent)
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from _helpers import FIXTURES_DIR, run_cli  # noqa: E402


class TestScanUiElements(unittest.TestCase):
    def test_dashboard_fixture_categories(self) -> None:
        frontend = FIXTURES_DIR / "defect-repo" / "src" / "frontend"
        res = run_cli("scan_ui_elements.py", str(frontend))
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["scanned_files"], 1)
        self.assertEqual(data["total_elements"], 6)
        self.assertEqual(data["interactive_total"], 3)
        self.assertEqual(data["a11y_label_gaps"], 1)
        self.assertEqual(data["non_button_async_gaps"], 2)
        self.assertFalse(data["truncated"])
        cats = data["categories"]
        self.assertEqual(cats["no_interaction_hidden_or_disabled"], 1)
        self.assertEqual(cats["no_interaction_conditional"], 1)
        self.assertEqual(cats["no_interaction_visible_static"], 1)
        self.assertEqual(cats["interactive_no_api_ref"], 1)
        self.assertEqual(cats["interactive_with_api_ref"], 1)
        self.assertEqual(cats["interactive_potential_bug"], 1)
        self.assertTrue(data["runtime_verification_required"])
        self.assertEqual(run_cli("scan_ui_elements.py", "/nonexistent/ui/dir").returncode, 2)

    def test_jsx_arrow_aschild_link_and_async_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tsx = Path(tmp) / "CustomUi.tsx"
            tsx.write_text(
                'const removeRule = async (id: string) => fetch("/api/rules/" + id);\n'
                'export function Panel({ pending }: { pending: boolean }) {\n'
                '  return (\n'
                '    <div>\n'
                '      <Button asChild size="sm"><Link to="/home">Home</Link></Button>\n'
                '      <Button type="submit" disabled={pending}>Save</Button>\n'
                '      <Button onClick={() => void removeRule("1")}>Delete</Button>\n'
                '    </div>\n'
                '  );\n'
                '}\n',
                encoding="utf-8",
            )
            data = json.loads(run_cli("scan_ui_elements.py", str(tsx)).stdout)
            self.assertEqual(data["total_elements"], 4)
            self.assertEqual(data["interactive_total"], 4)
            self.assertEqual(data["async_guard_missing_gaps"], 1)
            self.assertEqual(data["elements"][3]["handler_name"], "removeRule")
            self.assertTrue(data["elements"][3]["async_guard_missing"])

    def test_form_controls_fixture(self) -> None:
        forms_dir = FIXTURES_DIR / "defect-repo" / "src" / "forms"
        default_data = json.loads(run_cli("scan_ui_elements.py", str(forms_dir)).stdout)
        self.assertEqual(default_data["total_elements"], 0)
        self.assertEqual(default_data["detected_input_tags"], 5)
        self.assertNotIn("form_controls", default_data)

        fc = json.loads(run_cli("scan_ui_elements.py", str(forms_dir), "--include-inputs").stdout)["form_controls"]
        self.assertEqual(fc["total_inputs"], 5)
        self.assertEqual(fc["interactive_inputs"], 4)
        self.assertEqual(fc["missing_label_gaps"], 2)
        self.assertEqual(fc["placeholder_only_gaps"], 2)
        self.assertEqual(fc["finite_set_select_candidates"], 1)
        self.assertEqual(fc["validation_or_error_gaps"], 2)
        self.assertEqual(fc["categories"]["hidden_or_disabled"], 1)
        self.assertEqual(fc["categories"]["bound_with_constraints"], 2)
        self.assertEqual(fc["categories"]["bound_no_validation"], 2)
        self.assertFalse(fc["truncated"])

    def test_control_types_and_multiline_rules(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tsx = Path(tmp) / "Controls.tsx"
            tsx.write_text(
                'export const X = () => (<form>\n'
                '<input type="submit" value="Go" />\n'
                '<input type="checkbox" name="agree" onChange={f} />\n'
                '<input name="role" aria-label="Role" value={r} onChange={f} />\n'
                '<input type="text" name="q" />\n'
                '<div role="textbox" />\n'
                '</form>);\n',
                encoding="utf-8",
            )
            plain = json.loads(run_cli("scan_ui_elements.py", str(tsx)).stdout)
            self.assertEqual(plain["detected_input_tags"], 5)
            ctl = json.loads(run_cli("scan_ui_elements.py", str(tsx), "--include-inputs").stdout)["form_controls"]
            self.assertEqual(ctl["categories"]["non_text_control"], 1)
            self.assertEqual(ctl["categories"]["uncontrolled_or_unbound"], 2)
            self.assertEqual(ctl["categories"]["bound_no_validation"], 2)
            self.assertEqual(ctl["finite_set_select_candidates"], 0)
            self.assertEqual(ctl["missing_label_gaps"], 3)
            self.assertEqual(ctl["validation_or_error_gaps"], 2)

            multi = Path(tmp) / "Multiline.tsx"
            filler = "\n".join(f"  const step{i} = '{i}';" for i in range(70))
            multi.write_text(
                "const longSubmit = async () => {\n"
                f"{filler}\n"
                '  return fetch("/api/long");\n'
                "};\n"
                "export const M = ({ ok }: { ok: boolean }) => (\n"
                "  <div>\n"
                "    {ok && (\n"
                '      <button type="button">Conditional</button>\n'
                "    )}\n"
                '    <button type="button" onClick={longSubmit}>Submit</button>\n'
                "    <label>\n"
                "      <span>Email</span>\n"
                '      <input type="email" name="email" value="" onChange={() => {}} />\n'
                "    </label>\n"
                "  </div>\n"
                ");\n",
                encoding="utf-8",
            )
            m_data = json.loads(run_cli("scan_ui_elements.py", str(multi), "--include-inputs").stdout)
            self.assertEqual(m_data["categories"]["no_interaction_conditional"], 1)
            self.assertEqual(m_data["async_guard_missing_gaps"], 1)
            self.assertEqual(m_data["form_controls"]["missing_label_gaps"], 0)

    def test_comments_script_style_skipped_and_member_tags_matched(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tsx = Path(tmp) / "LexerEdge.tsx"
            tsx.write_text(
                "export function Demo() {\n"
                "  return (\n"
                "    <div>\n"
                "      {/* <button onClick={ghost}>Commented JSX</button> */}\n"
                '      {/* <input name="dead" /> */}\n'
                "      <!-- <button>Commented HTML</button> -->\n"
                '      <script>const x = "<button>in script</button>";</script>\n'
                '      <style>.a::before { content: "<input>"; }</style>\n'
                "      <Foo.I>Not icon</Foo.I>\n"
                "      <UI.Button onClick={() => { /* > */ save(); }}>Save</UI.Button>\n"
                '      <Form.Input name="title" aria-label="Title" value={t} onChange={onT} />\n'
                "    </div>\n"
                "  );\n"
                "}\n",
                encoding="utf-8",
            )
            data = json.loads(run_cli("scan_ui_elements.py", str(tsx), "--include-inputs").stdout)
            self.assertEqual([e["tag"] for e in data["elements"]], ["UI.Button"])
            self.assertEqual(data["elements"][0]["line"], 10)
            self.assertEqual([e["tag"] for e in data["form_controls"]["elements"]], ["Form.Input"])
            self.assertEqual(data["form_controls"]["elements"][0]["line"], 11)

    def test_truncation_flags_and_zero_denominators(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            many = Path(tmp) / "Many.tsx"
            many.write_text(
                "".join(f'<button type="button">B{i}</button>\n' for i in range(3))
                + "".join(f'<input type="text" name="f{i}" aria-label="f{i}" />\n' for i in range(3)),
                encoding="utf-8",
            )
            capped = json.loads(run_cli("scan_ui_elements.py", str(many), "--include-inputs", "--max-elements", "2").stdout)
            self.assertTrue(capped["truncated"])
            self.assertEqual(len(capped["elements"]), 2)
            self.assertTrue(capped["form_controls"]["truncated"])
            self.assertEqual(len(capped["form_controls"]["elements"]), 2)

            exact = json.loads(run_cli("scan_ui_elements.py", str(many), "--include-inputs", "--max-elements", "3").stdout)
            self.assertFalse(exact["truncated"])
            self.assertFalse(exact["form_controls"]["truncated"])

            empty = Path(tmp) / "Empty.tsx"
            empty.write_text("export const Empty = () => <div />;\n", encoding="utf-8")
            empty_data = json.loads(run_cli("scan_ui_elements.py", str(empty), "--include-inputs").stdout)
            # 锁定零分母语义：interactive_rate=0.0（占比），accessible_label_coverage=1.0（合规通过率）
            self.assertEqual(empty_data["interactive_rate"], 0.0)
            self.assertEqual(empty_data["form_controls"]["accessible_label_coverage"], 1.0)

    def test_unified_test_file_filtering_and_opt_in(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tests").mkdir()
            (root / "tests" / "Demo.tsx").write_text("<button>T1</button>\n", encoding="utf-8")
            (root / "Demo.spec.vue").write_text("<template><button>T2</button></template>\n", encoding="utf-8")
            (root / "Demo.test.tsx").write_text("<button>T3</button>\n", encoding="utf-8")

            skipped = json.loads(run_cli("scan_ui_elements.py", str(root)).stdout)
            self.assertEqual(skipped["scanned_files"], 0)
            self.assertEqual(skipped["skipped_tests"], 3)
            self.assertEqual(skipped["total_elements"], 0)

            included = json.loads(run_cli("scan_ui_elements.py", str(root), "--include-tests").stdout)
            self.assertEqual(included["scanned_files"], 3)
            self.assertEqual(included["skipped_tests"], 0)
            self.assertEqual(included["total_elements"], 3)


if __name__ == "__main__":
    unittest.main()
