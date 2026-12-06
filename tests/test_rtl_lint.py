import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "mena-payops", "scripts"))

import rtl_lint as rl  # noqa: E402


def fixes(text):
    return [(f["found"], f["replace"]) for f in rl.scan_text(text)]


class RtlLint(unittest.TestCase):
    def test_physical_css_gets_exact_logical_replacement(self):
        cases = {
            ".a { margin-left: 4px; }": ("margin-left", "margin-inline-start"),
            ".b { padding-right: 1rem; }": ("padding-right", "padding-inline-end"),
            ".c { text-align: right; }": ("text-align: right", "text-align: end"),
            ".d { float: left; }": ("float: left", "float: inline-start"),
            ".e { left: 0; }": ("left", "inset-inline-start"),
            ".f { border-right: 1px solid; }": ("border-right", "border-inline-end"),
            ".g { border-left-width: 2px; }": ("border-left-width", "border-inline-start-width"),
            ".h { border-top-right-radius: 4px; }": ("border-top-right-radius", "border-start-end-radius"),
        }
        for css, expected in cases.items():
            self.assertEqual(fixes(css), [expected], css)

    def test_no_unformatted_templates_in_messages(self):
        text = ".a{margin-left:1px;border-right:1px solid;left:0}\n<i class='ml-2 text-left rounded-tl-lg'>"
        for f in rl.scan_text(text):
            self.assertNotIn("{", f["replace"])

    def test_accepts_logical_css(self):
        css = """
.a { margin-inline-start: 4px; padding-inline-end: 1rem; }
.b { text-align: start; inset-inline-start: 0; border-inline-end: 1px solid; }
.c { margin: 0 auto; padding: 4px 8px; }
"""
        self.assertEqual(rl.scan_text(css), [])

    def test_tailwind_physical_utilities_with_replacements(self):
        cases = {
            "ml-4": "ms-4", "pr-2": "pe-2", "-mr-2": "-me-2", "pl-[10px]": "ps-[10px]",
            "text-left": "text-start", "left-0": "start-0", "-right-4": "-end-4",
            "rounded-l-lg": "rounded-s-lg", "rounded-tr": "rounded-se", "border-l-2": "border-s-2",
            "border-r": "border-e", "float-right": "float-end", "md:ml-8": "ms-8",
        }
        for cls, expected in cases.items():
            found = rl.scan_text('<div class="%s">' % cls)
            self.assertEqual([f["replace"] for f in found], [expected], cls)

    def test_reports_every_problem_on_a_line(self):
        found = fixes('<div class="ml-2 pr-4 text-left">')
        self.assertEqual([r for _, r in found], ["ms-2", "pe-4", "text-start"])

    def test_accepts_tailwind_logical_utilities(self):
        for cls in ("ms-4", "pe-2", "text-start", "start-0", "rounded-s-lg", "border-s-2",
                    "float-start", "space-x-4", "mx-auto", "px-3", "inset-x-0"):
            self.assertEqual(rl.scan_text('<div class="%s">' % cls), [], cls)

    def test_css_and_html_comments_ignored_and_positions_kept(self):
        text = "/* margin-left: 1px;\n padding-left: 2px; */\n.a { margin-left: 1px; }\n<!-- ml-4 -->"
        found = rl.scan_text(text)
        self.assertEqual([(f["line"], f["col"]) for f in found], [(3, 6)])


class Cli(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rl.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def write(self, name, text):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path

    def test_exit_codes_and_json(self):
        self.write("ok.css", ".a { margin-inline-start: 1px }")
        self.assertEqual(self.run_cli(self.dir)[0], 0)
        bad = self.write("bad.html", '<p class="ml-2">الإجمالي</p>')
        code, out, _ = self.run_cli("--json", bad)
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["findings"][0]["replace"], "ms-2")

    def test_missing_path_is_a_usage_error(self):
        code, _, err = self.run_cli(os.path.join(self.dir, "nope"))
        self.assertEqual(code, 2)
        self.assertIn("no such file", err)
        self.assertEqual(self.run_cli()[0], 2)

    def test_skips_vendor_dirs(self):
        os.makedirs(os.path.join(self.dir, "node_modules"))
        self.write(os.path.join("node_modules", "x.css"), ".a { margin-left: 1px }")
        self.assertEqual(self.run_cli(self.dir)[0], 0)


if __name__ == "__main__":
    unittest.main()
