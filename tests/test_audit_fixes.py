"""Regression checks for input boundaries, packaging and security documentation."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "mena-payops"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(ROOT / "tools"))

import build
import fawry_signature
import paymob_hmac


class AuditFixTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.workspace = Path(workspace.name)

    def run_cli(self, script, *args, stdin=None):
        env = dict(os.environ, AUDIT_TEST_KEY="fictional-demo-key")
        return subprocess.run(
            [sys.executable, "-I", str(SKILL / "scripts" / (script + ".py")), *args],
            input=stdin, capture_output=True, env=env, cwd=ROOT, timeout=15,
        )

    def test_verifier_byte_limit_on_files_and_stdin(self):
        path = self.workspace / "callback.json"
        payloads = (
            ("fawry_signature", {"demo": "خيالي"}, ("--order", "demo")),
            ("paymob_hmac", dict.fromkeys(paymob_hmac.FIELDS, "خيالي"),
             ("--kind", "response")),
        )
        for script, payload, options in payloads:
            base = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            at_limit = base.ljust(1024 * 1024, b" ")
            for extra, expected in ((b"", 0), (b" ", 1)):
                data = at_limit + extra
                path.write_bytes(data)
                for source in (str(path), "-"):
                    with self.subTest(script=script, source=source, size=len(data)):
                        result = self.run_cli(
                            script, "sign", "--secret-env", "AUDIT_TEST_KEY",
                            "--payload", source, *options, stdin=data if source == "-" else None,
                        )
                        self.assertEqual(result.returncode, expected, result.stderr)
                        if expected:
                            self.assertIn("exceeds 1048576 bytes", json.loads(result.stdout)["error"])
                            verify_options = ("--hmac", "0" * 128) if script == "paymob_hmac" else ()
                            result = self.run_cli(
                                script, "verify", "--secret-env", "AUDIT_TEST_KEY", "--payload",
                                source, *options, *verify_options,
                                stdin=data if source == "-" else None,
                            )
                            self.assertEqual(result.returncode, 1, result.stderr)
                            self.assertIn("exceeds 1048576 bytes", json.loads(result.stdout)["error"])

    def test_paymob_response_rejects_conflicting_signed_aliases(self):
        key = "fictional-demo-key"
        payload = dict.fromkeys(paymob_hmac.FIELDS, "fictional")
        digest = paymob_hmac.compute_hmac(key, payload, "response")
        payload["order_id"] = payload["order.id"]
        self.assertTrue(paymob_hmac.verify(key, payload, digest, "response"))
        for value in ("different", None):
            payload["order_id"] = value
            self.assertFalse(paymob_hmac.verify(key, payload, digest, "response"))
            with self.assertRaisesRegex(paymob_hmac.PaymobError, "conflicting aliases"):
                paymob_hmac.compute_hmac(key, payload, "response")

    def test_fawry_rejects_conflicting_signed_aliases(self):
        key = "fictional-demo-key"
        order = ("merchantRefNumber",)
        payload = {"merchantRefNumber": "fictional"}
        payload["messageSignature"] = fawry_signature.compute_signature(payload, key, order)
        payload["merchantRefNum"] = payload["merchantRefNumber"]
        self.assertTrue(fawry_signature.verify(payload, key, order))
        alternate_order = ("merchantRefNum",)
        self.assertTrue(fawry_signature.verify(payload, key, alternate_order))
        for value in ("different", None):
            payload["merchantRefNum"] = value
            self.assertFalse(fawry_signature.verify(payload, key, order))
            self.assertFalse(fawry_signature.verify(payload, key, alternate_order))
            with self.assertRaisesRegex(fawry_signature.FawryError, "conflicting aliases"):
                fawry_signature.compute_signature(payload, key, order)

    def test_rtl_source_byte_limit(self):
        path = self.workspace / "checkout.css"
        path.write_bytes("أ".encode("utf-8") * (512 * 1024))
        self.assertEqual(self.run_cli("rtl_lint", str(path)).returncode, 0)
        with path.open("ab") as stream:
            stream.write(b" ")
        result = self.run_cli("rtl_lint", str(self.workspace))
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"source exceeds 1048576 bytes", result.stderr)

    def test_rtl_rejects_escaping_link_and_accepts_internal_file_link(self):
        scan = self.workspace / "scan"
        scan.mkdir()
        external = self.workspace / "external.css"
        external.write_bytes(b"margin-left: 1px")
        link = scan / "link.css"
        try:
            link.symlink_to(external)
        except (OSError, NotImplementedError) as exc:
            self.skipTest("file symlinks unavailable: %s" % exc)
        for path in (scan, link):
            result = self.run_cli("rtl_lint", str(path))
            self.assertEqual(result.returncode, 2)
            self.assertIn(b"resolves outside input directory", result.stderr)
        link.unlink()
        internal = scan / "source.txt"
        internal.write_bytes(b"margin-left: 1px")
        link.symlink_to(internal)
        result = self.run_cli("rtl_lint", str(scan))
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"margin-inline-start", result.stdout)

    def test_skill_examples_declare_inputs_and_signing_status(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("user's project directory", skill)
        for name in ("paymob_hmac", "fawry_signature"):
            self.assertIn(f"/opt/skills/mena-payops/scripts/{name}.py verify", skill)
        self.assertIn("PAYMOB_HMAC_SECRET", skill)
        self.assertIn("FAWRY_SECURE_KEY", skill)
        self.assertIn('--hmac "$HMAC_FROM_QUERY" --payload callbacks/paymob.json', skill)
        self.assertIn("set `$HMAC_FROM_QUERY` from `$env:HMAC_FROM_QUERY`", skill)
        self.assertIn("0 after successful verification or signing", skill)
        demo = "/opt/skills/mena-payops/scripts/rtl_lint.py checkout.html"
        self.assertIn(demo, skill)
        script, page = demo.split()
        self.assertTrue(Path(script.replace("/opt/skills/mena-payops", str(SKILL))).is_file())
        self.assertTrue((ROOT / "docs/demo" / page).is_file())

    def test_generated_copy_limits_claims_to_local_evidence(self):
        generated = build.generated(build.load_sources(str(ROOT)))
        launch = generated["docs/launch-kit.md"].decode("utf-8")
        self.assertIn("Public repository:", launch)
        self.assertNotIn("Use after the repository is public", launch)
        security = generated["SECURITY.md"].decode("utf-8")
        self.assertIn("checks for known source patterns", security)
        self.assertIn("The release build writes a `SHA256SUMS` file", security)
        for name in ("README.md", "README.ar.md"):
            doc = generated[name].decode("utf-8")
            self.assertIn("v0.1.1", doc)
            self.assertNotIn("automatic skill discovery", doc)
            self.assertNotIn("اكتشاف المهارة تلقائياً", doc)

    def test_no_inactive_funding_placeholder(self):
        self.assertFalse((ROOT / ".github" / "FUNDING.yml.template").exists())
