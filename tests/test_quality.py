"""Release-quality tests. Shared verbatim across OmniMesh skill repos.

They check the things a skeptical reviewer or a registry security scanner would check:
no network or process execution in shipped scripts, no scanner-trigger phrases in the skill text,
no secrets or personal paths, Python 3.8 syntax, claims in the docs that match the code.
"""
import ast
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))

import build  # noqa: E402

SRC = build.load_sources(REPO)
SKILL = SRC["skill_dir"]
SKIP = {"__pycache__", ".git", "dist", ".pytest_cache"}

FORBIDDEN_IMPORTS = {"socket", "ssl", "urllib", "http", "ftplib", "smtplib", "telnetlib", "xmlrpc",
                     "requests", "httpx", "aiohttp", "subprocess", "ctypes", "pickle", "marshal",
                     "shelve", "webbrowser", "multiprocessing", "asyncio"}
FORBIDDEN_NAME_CALLS = {"eval", "exec", "compile", "__import__"}
FORBIDDEN_OS_ATTRS = {"system", "popen", "startfile", "import_module"}


def _files(base, exts, skip_dirs=SKIP):
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for f in sorted(filenames):
            if f.endswith(exts):
                yield os.path.join(dirpath, f)


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _exists_with_exact_case(base, relative_path):
    path = base
    try:
        for component in relative_path.split("/"):
            if component not in ("", ".", "..") and component not in os.listdir(path):
                return False
            path = os.path.join(path, component)
        os.stat(path)
    except OSError:
        return False
    return True


def _rel(path):
    return os.path.relpath(path, REPO).replace(os.sep, "/")


class ShippedScriptsAreSafe(unittest.TestCase):
    """Static scan of every .py the skill ships. A registry scanner reads these too."""

    def test_no_network_or_process_imports(self):
        bad = []
        for path in _files(SKILL, (".py",)):
            tree = ast.parse(_read(path), path)
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                for n in names:
                    if n.split(".")[0] in FORBIDDEN_IMPORTS:
                        bad.append("%s imports %s" % (_rel(path), n))
        self.assertEqual(bad, [])

    def test_no_dynamic_code_or_process_calls(self):
        bad = []
        for path in _files(SKILL, (".py",)):
            for node in ast.walk(ast.parse(_read(path), path)):
                if isinstance(node, ast.Call):
                    f = node.func
                    if isinstance(f, ast.Name) and f.id in FORBIDDEN_NAME_CALLS:
                        bad.append("%s:%d calls %s()" % (_rel(path), node.lineno, f.id))
                    if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id in ("os", "importlib"):
                        if f.attr in FORBIDDEN_OS_ATTRS or f.attr.startswith(("spawn", "exec")):
                            bad.append("%s:%d calls %s.%s()" % (_rel(path), node.lineno, f.value.id, f.attr))
        self.assertEqual(bad, [])

    def test_writes_only_under_paths_the_user_passes(self):
        """open(..., 'w') is allowed only in scripts that take an output path argument."""
        for path in _files(SKILL, (".py",)):
            text = _read(path)
            if re.search(r"open\([^)]*['\"][wa]b?['\"]", text):
                self.assertRegex(text, r"argparse|sys\.argv", _rel(path) + " writes files without taking a path")


class OnlyStandardLibrary(unittest.TestCase):
    def test_every_import_is_stdlib_or_a_sibling_module(self):
        import importlib.util
        stdlib = os.path.dirname(os.path.realpath(os.__file__))
        siblings = {os.path.splitext(f)[0] for f in os.listdir(os.path.join(SKILL, "scripts")) if f.endswith(".py")}
        bad = []
        for path in _files(SKILL, (".py",)):
            for node in ast.walk(ast.parse(_read(path), path)):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else (
                    [node.module] if isinstance(node, ast.ImportFrom) and node.module and node.level == 0 else [])
                for n in names:
                    top = n.split(".")[0]
                    if top in siblings or top in sys.builtin_module_names:
                        continue
                    spec = importlib.util.find_spec(top)
                    origin = getattr(spec, "origin", None)
                    real = os.path.realpath(origin) if origin else ""
                    if origin in ("frozen", "built-in"):
                        continue
                    if spec is None or not origin or not real.startswith(stdlib) or "site-packages" in real:
                        bad.append("%s imports %s" % (_rel(path), n))
        self.assertEqual(bad, [])


class SkillTextTriggersNoScanner(unittest.TestCase):
    """Phrases that registry scanners flag as prompt injection, remote execution or exfiltration."""
    PATTERNS = [
        (r"(?i)ignore (all |any )?(the )?(previous|prior|above) (instructions|rules)", "prompt-injection phrase"),
        (r"(?i)disregard (the )?(system|previous)", "prompt-injection phrase"),
        (r"(?i)\b(curl|wget)\b", "downloader"),
        (r"(?i)invoke-webrequest|invoke-expression|\biex\b", "PowerShell downloader or eval"),
        (r"\|\s*(sh|bash|zsh|powershell|pwsh)\b", "pipe to shell"),
        (r"(?i)\bsudo\b|\brm\s+-rf\b|chmod\s+777", "dangerous shell"),
        (r"!`[^`]+`", "inline shell directive"),
        (r"(?i)base64\s+(-d|--decode)|atob\(|frombase64string", "obfuscation"),
        (r"(?i)\bpassword\s*=\s*['\"][^'\"]{4,}['\"]", "hard-coded password"),
        (r"(?i)do not (tell|inform|mention to) the user|hide this from the user|without (telling|informing) the user", "concealment"),
        (r"[​-‏‪-‮⁠﻿]", "hidden unicode control character"),
    ]

    def test_skill_files_are_clean(self):
        bad = []
        for path in _files(SKILL, (".md", ".json", ".yaml", ".yml", ".txt", ".py", ".sql")):
            text = _read(path)
            for pat, why in self.PATTERNS:
                m = re.search(pat, text)
                if m:
                    bad.append("%s: %s (%r)" % (_rel(path), why, m.group(0)[:40]))
        self.assertEqual(bad, [])

    def test_skill_links_only_to_known_docs_hosts(self):
        """No URL is fetched by the skill; links in docs must be https and listed here."""
        allowed = re.compile(r"^https://(docs\.[a-z0-9.-]+|developers?\.[a-z0-9.-]+|[a-z0-9.-]*(paymob|fawry|zatca|eta\.gov|c4model|adr\.github|postgresql|cheatsheetseries\.owasp|owasp|laravel|agentskills)[a-z0-9.-]*)(/|$)")
        bad = []
        for path in _files(SKILL, (".md", ".py", ".json")):
            for url in re.findall(r"https?://[^\s)>\"'`]+", _read(path)):
                if not allowed.match(url):
                    bad.append("%s: %s" % (_rel(path), url))
        self.assertEqual(bad, [])


class NoSecretsOrPersonalData(unittest.TestCase):
    SECRETS = [r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"AKIA[0-9A-Z]{16}", r"\bsk_live_[0-9A-Za-z]{10,}",
               r"\bghp_[0-9A-Za-z]{30,}", r"\bgithub_pat_[0-9A-Za-z_]{30,}", r"\bxox[abprs]-[0-9A-Za-z-]{10,}",
               r"\bAIza[0-9A-Za-z_-]{30,}", r"\bsk-[A-Za-z0-9]{32,}"]
    PERSONAL = [r"[A-Za-z]:\\(Users|LocalAI)\\", r"/home/claude", r"/Users/[a-z]", r"LocalAI", r"(?i)\bacxel\b",
                r"[\w.+-]+@(gmail|outlook|hotmail|yahoo)\.com"]

    def _scan(self, patterns):
        bad = []
        for path in _files(REPO, (".md", ".py", ".json", ".yml", ".yaml", ".txt", ".sql", ".sh", ".svg", ".csv", ".toml", ".cfg")):
            rel = _rel(path)
            if rel.startswith(("vendors/", "tests/test_quality.py")):
                continue  # vendors/ are byte copies of files scanned at their source
            text = _read(path)
            for pat in patterns:
                m = re.search(pat, text)
                if m:
                    bad.append("%s: %r" % (rel, m.group(0)[:30]))
        return bad

    def test_no_secrets(self):
        self.assertEqual(self._scan(self.SECRETS), [])

    def test_no_personal_paths_emails_or_real_project_names(self):
        self.assertEqual(self._scan(self.PERSONAL), [])


class PythonCompatibility(unittest.TestCase):
    def test_every_python_file_parses_as_python_3_8(self):
        for path in _files(REPO, (".py",)):
            ast.parse(_read(path), path, feature_version=(3, 8))

    def test_no_post_3_8_library_calls(self):
        pats = [r"\.removeprefix\(", r"\.removesuffix\(", r"zip\([^)]*strict\s*=", r"\bmath\.(lcm|isqrt)\(",
                r"functools\.cache\b", r"\bzoneinfo\b", r"\btomllib\b", r"\bmatch\s+\w+:\s*$",
                r":\s*(list|dict|set|tuple)\[", r"->\s*(list|dict|set|tuple)\[", r"\w+\s*\|\s*None\b"]
        bad = []
        for path in _files(REPO, (".py",)):
            if _rel(path) == "tests/test_quality.py":
                continue
            for i, line in enumerate(_read(path).splitlines(), 1):
                code = line.split("#", 1)[0]
                if code.lstrip().startswith(('"', "'")):
                    continue
                for pat in pats:
                    if re.search(pat, code):
                        bad.append("%s:%d %s" % (_rel(path), i, pat))
        self.assertEqual(bad, [])

    def test_scripts_declare_utf8_safe_output(self):
        """Windows consoles default to cp1252; every runnable script must guard its output encoding."""
        for path in _files(os.path.join(SKILL, "scripts"), (".py",)):
            text = _read(path)
            if "def main(" in text and "__main__" in text:
                self.assertIn("backslashreplace", text, _rel(path))


class RepositoryHygiene(unittest.TestCase):
    def test_community_files_exist(self):
        for rel in ("LICENSE", "SECURITY.md", "CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "CHANGELOG.md",
                    ".github/workflows/ci.yml", ".github/workflows/release.yml", ".github/dependabot.yml",
                    ".github/pull_request_template.md", ".github/labels.yml", ".github/DISCUSSION_TEMPLATE/ideas.yml", ".github/ISSUE_TEMPLATE/bug_report.yml",
                    ".github/ISSUE_TEMPLATE/feature_request.yml", ".github/ISSUE_TEMPLATE/config.yml",
                    "docs/architecture.svg", "docs/at-a-glance.svg", "docs/social-preview.png", "README.ar.md"):
            self.assertTrue(os.path.isfile(os.path.join(REPO, rel)), rel)

    def test_license_matches_skill_frontmatter(self):
        self.assertEqual(SRC["license"], "Apache-2.0")
        text = _read(os.path.join(REPO, "LICENSE"))
        self.assertIn("Apache License", text)
        self.assertIn("Version 2.0, January 2004", text)

    def test_changelog_mentions_current_version(self):
        self.assertIn("## [%s]" % SRC["version"], _read(os.path.join(REPO, "CHANGELOG.md")))

    def test_workflows_parse_and_use_least_privilege(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed")
        for name in ("ci.yml", "release.yml"):
            data = yaml.safe_load(_read(os.path.join(REPO, ".github", "workflows", name)))
            self.assertIn("permissions", data, name)
            self.assertNotIn("write-all", json.dumps(data["permissions"]), name)
            for job in data["jobs"].values():
                for step in job["steps"]:
                    uses = step.get("uses", "")
                    if uses:
                        self.assertRegex(uses, r"^actions/[a-z-]+@v\d+$", "only first-party actions are allowed: " + uses)

    def test_ci_runs_on_all_three_oses_and_old_python(self):
        ci = _read(os.path.join(REPO, ".github", "workflows", "ci.yml"))
        for token in ("ubuntu-latest", "windows-latest", "macos-latest", '"3.8"', "tools/build.py --check", "agentskills validate"):
            self.assertIn(token, ci)

    def test_svg_assets_are_wellformed_and_text_free_of_scripts(self):
        import xml.etree.ElementTree as ET
        for path in _files(os.path.join(REPO, "docs"), (".svg",)):
            root = ET.parse(path).getroot()
            self.assertTrue(root.tag.endswith("svg"), path)
            text = _read(path)
            self.assertNotRegex(text, r"(?i)<script|onload=|href=\"http")
            self.assertIn("<title", text, _rel(path) + " needs a <title> for accessibility")

    def test_social_preview_is_github_sized(self):
        with open(os.path.join(REPO, "docs", "social-preview.png"), "rb") as fh:
            data = fh.read()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        w, h = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        self.assertEqual((w, h), (1280, 640))
        self.assertLess(len(data), 1024 * 1024)

    def test_readmes_have_no_broken_local_links(self):
        for readme in ("README.md", "README.ar.md"):
            text = _read(os.path.join(REPO, readme))
            for target in re.findall(r"\]\((?!https?:|#|mailto:)([^)\s]+)\)", text):
                self.assertTrue(_exists_with_exact_case(REPO, target.split("#")[0]),
                                "%s -> %s" % (readme, target))


class ClaimsMatchTheCode(unittest.TestCase):
    """product.json `facts` is the one ledger of numbers used in marketing text; tests prove each is true."""

    def test_facts_are_declared(self):
        self.assertIn("facts", SRC["product"])
        self.assertTrue(SRC["product"]["facts"])

    def test_every_number_in_public_text_comes_from_the_ledger(self):
        facts = SRC["product"]["facts"]
        public = _read(os.path.join(REPO, "README.md")) + SRC["product"]["short_description"] + SRC["description"]
        for key, fact in facts.items():
            for m in re.finditer(r"(\d+)\s+%s\b" % re.escape(fact["label"]), public):
                self.assertEqual(int(m.group(1)), fact["value"], "%s claimed as %s" % (fact["label"], m.group(1)))

    def test_ledger_labels_appear_with_their_number(self):
        public = _read(os.path.join(REPO, "docs", "at-a-glance.svg"))
        for fact in SRC["product"]["facts"].values():
            self.assertIn(">%d<" % fact["value"], public)


class StoryVisualsAndSearch(unittest.TestCase):
    """Marketing visuals and discovery files: well-formed, safe, and made only of ledger numbers."""

    SVGS = ("docs/story.svg", "docs/story.ar.svg", "docs/hero-animated.svg")

    def test_svgs_are_well_formed_and_safe(self):
        import xml.dom.minidom
        for rel in self.SVGS:
            text = _read(os.path.join(REPO, rel))
            xml.dom.minidom.parseString(text.encode("utf-8"))
            low = text.lower()
            for bad in ("<script", "foreignobject", "onload=", "onclick=", "http://www.w3.org/1999/xlink", "href="):
                self.assertNotIn(bad, low, "%s contains %s" % (rel, bad))
            self.assertNotRegex(text, r"https?://(?!www\.w3\.org/2000/svg)", rel + " references an external URL")
            self.assertIn("<title", text)
            self.assertIn("<desc", text)

    def test_animation_is_optional_and_respects_reduced_motion(self):
        text = _read(os.path.join(REPO, "docs", "hero-animated.svg"))
        self.assertIn("prefers-reduced-motion", text)
        self.assertNotRegex(text, r"\.a\{[^}]*opacity:0", "content must stay visible where animation is unsupported")

    def test_every_number_in_the_story_is_in_the_ledger(self):
        allowed = {f["value"] for f in SRC["product"]["facts"].values()} | {256}
        for key in ("story", "story_ar"):
            st = SRC["product"][key]
            text = " ".join([st["problem"], st["gap"], st["solution"], st["motivation"]] + [v["title"] + " " + v["detail"] for v in st["value"]])
            for n in re.findall(r"\d+", text):
                self.assertIn(int(n), allowed, "%s mentions %s which is not in facts" % (key, n))

    def test_story_words_appear_in_the_rendered_visuals(self):
        for key, rel in (("story", "docs/story.svg"), ("story_ar", "docs/story.ar.svg")):
            text = _read(os.path.join(REPO, rel))
            self.assertIn(SRC["product"][key]["gap"].split()[0], text)
            self.assertIn(SRC["product"][key]["value"][0]["title"].split()[0], text)

    def test_readmes_embed_the_story_block_in_their_language(self):
        en, ar = _read(os.path.join(REPO, "README.md")), _read(os.path.join(REPO, "README.ar.md"))
        self.assertIn("docs/hero-animated.svg", en)
        self.assertIn("docs/story.svg", en)
        self.assertIn("docs/story.ar.svg", ar)
        self.assertIn(SRC["product"]["story_ar"]["problem"], ar)
        self.assertIn(SRC["product"]["story"]["problem"], en)

    def test_readme_opens_with_name_and_a_search_phrase(self):
        text = _read(os.path.join(REPO, "README.md"))
        self.assertTrue(text.startswith("# " + SRC["product"]["display_name"]))
        first = text[:600].lower()
        self.assertTrue(any(k.lower() in first for k in SRC["product"]["keywords"]) or "agent" in first)

    def test_topics_and_description_fit_github_limits(self):
        topics = build.seo_topics(SRC)
        self.assertLessEqual(len(topics), 20)
        self.assertEqual(len(topics), len(set(topics)))
        for t in topics:
            self.assertRegex(t, r"^[a-z0-9][a-z0-9-]{0,49}$")
        self.assertLessEqual(len(build.seo_description(SRC)), 350)
        seo = _read(os.path.join(REPO, "docs", "SEO.md"))
        self.assertIn(build.seo_description(SRC), seo)

    def test_launch_kit_respects_post_limits(self):
        kit = _read(os.path.join(REPO, "docs", "launch-kit.md"))
        self.assertIn("Show HN: ", kit)
        for line in kit.splitlines():
            if line.startswith("Show HN: "):
                self.assertLessEqual(len(line), 80)
            if line.startswith(SRC["product"]["display_name"] + ": ") and "github.com/" in line:
                self.assertLessEqual(len(line), 280)


if __name__ == "__main__":
    unittest.main()


class BrandIdentityIsIndependent(unittest.TestCase):
    """Each product stands alone: a problem with one product must never reach another through its name or text."""

    FAMILY = re.compile(r"omni\s*-?mesh", re.I)

    def test_accent_is_a_valid_colour(self):
        self.assertRegex(build.brand_accent(SRC), r"^#[0-9a-fA-F]{6}$")

    def test_identity_fields_do_not_name_the_family(self):
        p = SRC["product"]
        fields = [p["name"], p["display_name"], p["short_description"], p["default_prompt"], p["repo"], SRC["description"]]
        fields += list(p["keywords"])
        for f in fields:
            self.assertIsNone(self.FAMILY.search(f), "family name in identity field: %r" % f)

    def test_readme_top_does_not_name_the_family_unless_opted_in(self):
        opted_in = bool((SRC["product"].get("brand") or {}).get("family_line"))
        for name in ("README.md", "README.ar.md"):
            top = "\n".join(_read(os.path.join(REPO, name)).splitlines()[:20])
            if not opted_in:
                self.assertIsNone(self.FAMILY.search(top), "%s opens with the family name" % name)

    def test_public_text_and_images_do_not_name_the_family(self):
        if (SRC["product"].get("brand") or {}).get("family_line"):
            return
        paths = [os.path.join(REPO, n) for n in ("README.md", "README.ar.md")]
        paths += list(_files(os.path.join(REPO, "docs"), (".svg", ".md")))
        paths += list(_files(SKILL, (".md", ".json", ".yaml", ".yml")))
        for path in paths:
            self.assertIsNone(self.FAMILY.search(_read(path)), "%s names the family" % _rel(path))
