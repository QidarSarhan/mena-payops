"""Guard the documented scope of review evidence and repository tests."""
import ast
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "mena-payops"
sys.path.insert(0, str(SKILL / "scripts"))
import paymob_hmac as pm
import fawry_signature as fw


class ClaimEvidence(unittest.TestCase):
    def setUp(self):
        self.evidence = json.loads((ROOT / "product.json").read_text(encoding="utf-8"))["evidence"]
        self.body = (SKILL / "SKILL.md").read_text(encoding="utf-8")

    def test_evidence_sources_exist(self):
        for entry in self.evidence.values():
            for source in entry["sources"]:
                self.assertTrue((ROOT / source).is_file(), source)

    def test_paymob_field_order_matches_code_and_reference(self):
        entry = self.evidence["paymob_signed_fields"]
        fields = entry["field_order"]
        self.assertEqual(len(fields), 20)
        self.assertEqual(fields, list(pm.FIELDS))
        self.assertEqual(fields, sorted(fields))
        reference = (SKILL / "references" / "paymob.md").read_text(encoding="utf-8")
        documented = reference.split("```", 2)[1]
        self.assertEqual([f.strip() for f in documented.split(",")], fields)

    def test_callback_policy_remains_unestablished(self):
        self.assertNotIn("Paymob documents callbacks as primary", self.body)
        self.assertIn("does not establish that provider policy", self.body)
        self.assertIn("Check your current merchant documentation", self.body)

    def test_fawry_format_is_local_and_caveated(self):
        claim = self.evidence["fawry_amount_format"]["claim"]
        self.assertIn("not official Fawry confirmation", claim)
        self.assertEqual(fw.money(152), "152.00")
        with self.assertRaises(fw.FawryError):
            fw.money("152.004")
        self.assertIn("local Fawry verifier's two-decimal formatting", self.body)
        self.assertIn("official confirmation remains unavailable", self.body)

    def test_coverage_mapping_and_fixture_scope(self):
        checks = {
            "tests/test_chaos.py": [
                "test_changing_any_signed_field_invalidates",
                "test_malformed_signatures",
                "test_unsigned_fields_are_not_trusted_but_do_not_break_verification",
                "test_duplicate_delivery_applies_once_under_concurrency",
                "test_out_of_order_never_moves_backwards",
            ],
            "tests/test_paymob.py": ["test_hex_case_and_whitespace_tolerated"],
        }
        for source, expected in checks.items():
            self.assertIn(source, self.evidence["reference_checks"]["sources"])
            tree = ast.parse((ROOT / source).read_text(encoding="utf-8"))
            names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
            self.assertTrue(set(expected).issubset(names), source)
        self.assertNotIn("implements all of these", self.body)
        self.assertIn("Upper-case signatures are accepted and checked in `tests/test_paymob.py`", self.body)
        self.assertIn("not a test run result", self.evidence["reference_checks"]["claim"])
        body = " ".join(self.body.split())
        self.assertIn("The repository tests signature handling with local fixtures.", body)
        self.assertIn(
            "For merchant coverage, capture a signed callback in each merchant sandbox "
            "and run the matching verifier.",
            body,
        )


if __name__ == "__main__":
    unittest.main()
