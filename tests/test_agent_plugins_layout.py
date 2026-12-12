"""Offline contract tests for the Agent Plugins 1.0.0 package."""
import copy
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
import build


class AgentPluginsLayoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace = tempfile.TemporaryDirectory(prefix="apm-tests-", dir=REPO)
        cls.root = Path(cls.workspace.name) / "package"
        shutil.copytree(REPO, cls.root, ignore=shutil.ignore_patterns(
            "apm-tests-*", ".git", "__pycache__", "dist"))
        cls.source = build.load_sources(str(cls.root))
        result = cls.run_build()
        if result.returncode:
            cls.workspace.cleanup()
            raise RuntimeError(result.stdout + result.stderr)
        cls.manifest = json.loads((cls.root / "plugin.json").read_text(encoding="utf-8"))

    @classmethod
    def tearDownClass(cls):
        cls.workspace.cleanup()

    @classmethod
    def run_build(cls, *args):
        return subprocess.run([sys.executable, "-I", str(cls.root / "tools/build.py"), *args],
                              capture_output=True, text=True, encoding="utf-8")

    def test_apm_root_manifest_exists_after_build(self):
        self.assertTrue((self.root / "plugin.json").is_file())

    def test_apm_manifest_has_only_requested_closed_schema_fields(self):
        allowed = {"$schema", "name", "version", "description", "author", "homepage",
                   "repository", "license", "keywords", "extensions"}
        self.assertLessEqual(set(self.manifest), allowed)
        expected = ["$schema", "name", "version", "description", "license", "keywords"]
        if build.repo_is_real(self.source):
            expected.append("repository")
        self.assertEqual(list(self.manifest), expected)

    def test_apm_schema_uri_is_exact(self):
        self.assertEqual(self.manifest["$schema"],
                         "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json")

    def test_apm_name_matches_skill_directory_rules(self):
        name = self.manifest["name"]
        self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(name), 64)
        self.assertEqual(name, self.source["product"]["name"])
        self.assertEqual([p.name for p in (self.root / "skills").iterdir()], [name])

    def test_apm_version_matches_existing_metadata_and_changelog(self):
        version = self.manifest["version"]
        self.assertEqual(version, self.source["version"])
        product = self.source["product"]
        if "version" in product:
            self.assertEqual(version, product["version"])
        changelog = (self.root / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertRegex(changelog, r"(?m)^## \[" + re.escape(version) + r"\] - (?:initial tag|[0-9]{4}-[0-9]{2}-[0-9]{2})$")

    def test_apm_autodiscovered_skill_is_present(self):
        self.assertTrue((self.root / "skills" / self.manifest["name"] / "SKILL.md").is_file())

    def test_apm_package_has_no_mcp_manifest(self):
        self.assertFalse((self.root / "mcp.json").exists())

    def test_apm_metadata_and_repository_follow_sources(self):
        for key in ("description", "license"):
            self.assertEqual(self.manifest[key], self.source[key])
        self.assertEqual(self.manifest["keywords"], self.source["product"]["keywords"])
        source = copy.deepcopy(self.source)
        source["product"]["repo"] = "<owner>/example"
        self.assertNotIn("repository", json.loads(build.gen_agent_plugins_manifest(source)))
        source["product"]["repo"] = "example-org/example-project"
        self.assertEqual(json.loads(build.gen_agent_plugins_manifest(source))["repository"],
                         "https://github.com/example-org/example-project")

    def test_apm_two_builds_are_byte_identical(self):
        self.assertEqual(self.run_build().returncode, 0)
        paths = build.generated(self.source)
        before = {rel: (self.root / rel).read_bytes() for rel in paths}
        result = self.run_build()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(before, {rel: (self.root / rel).read_bytes() for rel in paths})

    def test_apm_check_detects_modified_root_manifest(self):
        path = self.root / "plugin.json"
        original = path.read_bytes()
        try:
            path.write_bytes(original + b" ")
            result = self.run_build("--check")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("plugin.json", result.stderr)
        finally:
            path.write_bytes(original)
        result = self.run_build("--check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_apm_readme_sections_are_generated_in_both_languages(self):
        for language in ("en", "ar"):
            block = build.gen_install_block(self.source, language)
            self.assertIn("### Agent Plugins 1.0 layout", block)
            self.assertIn("`plugin.json`", block)
            self.assertIn("skills/%s/SKILL.md" % self.manifest["name"], block)
            self.assertLess(block.index("### Agent Plugins 1.0 layout"), block.index(build.INSTALL_END))


if __name__ == "__main__":
    unittest.main()
