"""Every number in product.json `facts` must be true."""
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))
sys.path.insert(0, os.path.join(REPO, "skills", "mena-payops", "scripts"))
import build  # noqa: E402
import rtl_lint  # noqa: E402


def _rd(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


class Facts(unittest.TestCase):
    CASE = (os.path.join(REPO, "skills", "mena-payops", "scripts", "rtl_lint.py"), ["docs/demo/checkout.html"], "ml-4 -> ms-4")
    def test_numbers(self):
        facts = build.load_sources(REPO)["product"]["facts"]
        scripts = [f for f in os.listdir(os.path.join(REPO, "skills", "mena-payops", "scripts")) if f.endswith(".py")]
        self.assertEqual(facts["scripts"]["value"], len(scripts))
        self.assertEqual(facts["rtl_rules"]["value"], len(rtl_lint.RULES))
        self.assertEqual(facts["dependencies"]["value"], 0)

    def test_demo_output_is_real(self):
        out = subprocess.run([sys.executable, "-I", os.path.join("skills", "mena-payops", "scripts", "rtl_lint.py"), "docs/demo/checkout.html"],
                             cwd=REPO, capture_output=True, text=True, encoding="utf-8").stdout
        saved = _rd(os.path.join(REPO, "docs", "demo", "rtl-output.txt"))
        self.assertEqual(out.replace("\r\n", "\n"), saved)
        readme = _rd(os.path.join(REPO, "README.md"))
        for line in readme.split("```text\n")[1].split("```")[0].splitlines():
            self.assertIn(line, saved)


    def test_output_is_utf8_even_when_the_pipe_defaults_to_cp1252(self):
        """Windows pipes default to cp1252 and `-I` ignores PYTHONIOENCODING; Arabic must still come out readable."""
        code = ("import io, runpy, sys\n"
                "sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='cp1252')\n"
                "sys.argv = %r\n"
                "try:\n    runpy.run_path(%r, run_name='__main__')\nexcept SystemExit:\n    pass\n"
                "sys.stdout.flush()\n")
        import subprocess
        script, args, needle = self.CASE
        out = subprocess.run([sys.executable, "-I", "-c", code % ([script] + args, script)], cwd=REPO,
                             capture_output=True).stdout.decode("utf-8")
        self.assertIn(needle, out)


if __name__ == "__main__":
    unittest.main()
