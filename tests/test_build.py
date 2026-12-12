"""Adapter and packaging tests. Shared verbatim across OmniMesh skill repos."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(REPO, "tools"))

import build  # noqa: E402

SRC = build.load_sources(REPO)
NAME = SRC["name"]
SKILL = SRC["skill_dir"]


def _read(rel):
    with open(os.path.join(REPO, rel), encoding="utf-8") as fh:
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


class GeneratedFilesTest(unittest.TestCase):
    def test_generated_files_are_in_sync(self):
        out = subprocess.run([sys.executable, "-I", os.path.join(REPO, "tools", "build.py"), "--check"],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_description_has_arabic_and_is_yaml_plain_scalar_safe(self):
        description = SRC["description"]
        self.assertRegex(description, r"[\u0621-\u064A\u066E-\u06D3]")
        self.assertNotIn(": ", description)
        self.assertNotIn(" #", description)
        self.assertFalse(description.endswith(":"))
        self.assertLessEqual(len(description), 1024)
        self.assertLessEqual(len(description), 700)

    def test_one_skill_per_repo_named_like_its_folder(self):
        self.assertEqual(os.listdir(os.path.join(REPO, "skills")), [NAME])
        self.assertTrue(build.NAME_RE.match(NAME))

    def test_claude_plugin_manifest(self):
        plugin = json.loads(_read(".claude-plugin/plugin.json"))
        self.assertEqual(plugin["name"], NAME)
        self.assertEqual(plugin["version"], SRC["version"])
        self.assertEqual(plugin["author"]["name"], SRC["author"])
        self.assertNotIn("skills", plugin, "default skills/ scan already finds the skill; listing it again could load it twice")
        market = json.loads(_read(".claude-plugin/marketplace.json"))
        self.assertEqual(market["plugins"][0]["name"], plugin["name"], "entry name must equal manifest name")
        self.assertEqual(market["plugins"][0]["source"], "./")
        self.assertIn("name", market["owner"])

    def test_gemini_extension(self):
        ext = json.loads(_read("gemini-extension.json"))
        self.assertEqual(ext["name"], NAME)
        self.assertEqual(ext["contextFileName"], "GEMINI.md")
        self.assertIn("skills/%s/" % NAME, _read("GEMINI.md"))

    def test_codex_metadata(self):
        text = _read("skills/%s/agents/openai.yaml" % NAME)
        short = re.search(r'short_description: "(.*)"', text).group(1)
        self.assertTrue(25 <= len(short) <= 64)
        self.assertIn("$" + NAME, text)
        self.assertRegex(text, r"allow_implicit_invocation: (true|false)\n")

    def test_chat_prompt_carries_the_full_skill_body(self):
        prompt = _read("adapters/chat-prompt.md")
        self.assertIn(SRC["body"].strip()[:200], prompt)
        self.assertIn("Never say a script check passed", prompt)

    def test_readme_lists_every_tool(self):
        readme = _read("README.md")
        for tool in ("Claude Code", "Claude.ai", "Codex", "Gemini CLI", "OpenCode", "GitHub Copilot", "AGENTS.md", "ChatGPT", "Antigravity", "Gemini"):
            self.assertIn(tool, readme)

    def test_validation_rejects_mismatched_name(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        shutil.copytree(os.path.join(REPO, "skills"), os.path.join(tmp, "skills"))
        prod = json.loads(_read("product.json"))
        prod["name"] = "other-name"
        os.rename(os.path.join(tmp, "skills", NAME), os.path.join(tmp, "skills", "other-name"))
        with open(os.path.join(tmp, "product.json"), "w", encoding="utf-8") as fh:
            json.dump(prod, fh)
        with self.assertRaises(build.BuildError):
            build.load_sources(tmp)


class VendorFoldersTest(unittest.TestCase):
    TOOLS = ("claude", "claude-code", "chatgpt", "codex", "gemini", "gemini-cli",
             "opencode", "github-copilot", "skills-cli", "antigravity")

    def _tree(self, base):
        out = {}
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for f in filenames:
                if f.endswith((".pyc", ".pyo")):
                    continue
                full = os.path.join(dirpath, f)
                with open(full, "rb") as fh:
                    out[os.path.relpath(full, base).replace(os.sep, "/")] = fh.read()
        return out

    def test_every_tool_has_a_folder_with_install_steps(self):
        for tool in self.TOOLS:
            text = _read("vendors/%s/INSTALL.md" % tool)
            self.assertIn(NAME, text, tool)
            self.assertRegex(text, r"(?m)^1\. ", tool)
            self.assertIn("Status:", text, tool)
        self.assertIn("| Tool | Folder | Checked |", _read("vendors/README.md"))

    def test_skill_folders_are_identical_copies_of_the_source(self):
        source = self._tree(SKILL)
        places = ["claude/%s", "codex/%s", "gemini/%s", "chatgpt/%s", "opencode/%s", "github-copilot/%s",
                  "antigravity/%s", "claude-code/skill/%s", "claude-code/plugin/skills/%s",
                  "gemini-cli/extension/skills/%s"]
        for place in places:
            copy = self._tree(os.path.join(REPO, "vendors", place % NAME))
            self.assertEqual(sorted(copy), sorted(source), place)
            for rel in source:
                self.assertEqual(copy[rel], source[rel], place + "/" + rel)

    def test_each_copy_is_a_valid_skill_folder(self):
        for place in ("codex", "antigravity", "claude", "opencode", "github-copilot"):
            skill_md = os.path.join(REPO, "vendors", place, NAME, "SKILL.md")
            self.assertTrue(os.path.isfile(skill_md), place)

    def test_plugin_and_extension_trees_are_complete(self):
        base = os.path.join(REPO, "vendors")
        for rel in ("claude-code/plugin/.claude-plugin/plugin.json",
                    "claude-code/plugin/.claude-plugin/marketplace.json",
                    "gemini-cli/extension/gemini-extension.json",
                    "gemini-cli/extension/GEMINI.md"):
            self.assertTrue(os.path.isfile(os.path.join(base, rel)), rel)
        plugin = json.loads(_read("vendors/claude-code/plugin/.claude-plugin/plugin.json"))
        self.assertEqual(plugin["name"], NAME)

    def test_chat_folders_carry_the_prompt(self):
        for tool in ("chatgpt", "gemini"):
            self.assertEqual(_read("vendors/%s/chat-prompt.md" % tool), _read("adapters/chat-prompt.md"))

    def test_antigravity_paths_are_documented(self):
        text = _read("vendors/antigravity/INSTALL.md")
        self.assertIn(".agents/skills/%s" % NAME, text)
        self.assertIn(".gemini/config/skills", text)

    def test_only_tested_tools_claim_to_be_tested(self):
        for tool in ("claude", "chatgpt", "gemini", "antigravity"):
            self.assertIn("not run", _read("vendors/%s/INSTALL.md" % tool), tool)
        for tool in ("claude-code", "codex", "gemini-cli", "opencode", "github-copilot", "skills-cli"):
            self.assertIn("tested locally against the vendor documentation; live registry install not yet verified in a live agent session", _read("vendors/%s/INSTALL.md" % tool), tool)


class SkillSelfContainedTest(unittest.TestCase):
    """The skill folder is what users install; everything SKILL.md points to must be inside it."""

    def test_every_referenced_path_ships_with_the_skill(self):
        body = SRC["body"]
        refs = set(re.findall(r"`((?:scripts|references|assets|examples|agents)/[^`\s]+)`", body))
        self.assertTrue(refs, "SKILL.md should point to its bundled files")
        missing = [r for r in sorted(refs) if not _exists_with_exact_case(SKILL, r.rstrip("/"))]
        self.assertEqual(missing, [])

    def test_skill_never_tells_the_agent_to_run_repo_only_files(self):
        for line in SRC["body"].splitlines():
            if re.search(r"`(?:\.\./)?tests/", line):
                self.assertIn("repository", line, "tests/ is not in the skill bundle: " + line)

    def test_windows_invocation_is_documented(self):
        if "python3" in SRC["body"]:
            self.assertIn("py -3", SRC["body"])

    def test_skill_md_is_under_500_lines(self):
        with open(os.path.join(SKILL, "SKILL.md"), encoding="utf-8") as fh:
            self.assertLess(len(fh.read().splitlines()), 500)


class DistTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out = tempfile.mkdtemp()
        cls.names = build.build_dist(SRC, cls.out)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.out, True)

    def _names(self, fname):
        with zipfile.ZipFile(os.path.join(self.out, fname)) as zf:
            return zf.namelist()

    def test_skill_zip_layout(self):
        names = self._names("%s-skill.zip" % NAME)
        self.assertIn("%s/SKILL.md" % NAME, names)
        self.assertIn("%s/agents/openai.yaml" % NAME, names)
        self.assertFalse([n for n in names if "__pycache__" in n or n.endswith(".pyc")])

    def test_plugin_and_extension_zip_layout(self):
        plugin = self._names("%s-claude-plugin.zip" % NAME)
        self.assertIn("%s/.claude-plugin/plugin.json" % NAME, plugin)
        self.assertIn("%s/skills/%s/SKILL.md" % (NAME, NAME), plugin)
        gem = self._names("%s-gemini-extension.zip" % NAME)
        self.assertIn("%s/gemini-extension.json" % NAME, gem)
        self.assertIn("%s/skills/%s/SKILL.md" % (NAME, NAME), gem)

    def test_bundles_are_reproducible_and_summed(self):
        other = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, other, True)
        build.build_dist(SRC, other)
        for fname in self.names:
            with open(os.path.join(self.out, fname), "rb") as a, open(os.path.join(other, fname), "rb") as b:
                self.assertEqual(a.read(), b.read(), fname)
        sums = _sums(os.path.join(self.out, "SHA256SUMS"))
        for fname in self.names:
            with open(os.path.join(self.out, fname), "rb") as fh:
                self.assertEqual(sums[fname], hashlib.sha256(fh.read()).hexdigest())


def _sums(path):
    out = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            digest, fname = line.split()
            out[fname] = digest
    return out


if __name__ == "__main__":
    unittest.main()
