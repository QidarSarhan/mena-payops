import copy
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "skills", "mena-payops", "scripts")
sys.path.insert(0, SCRIPTS)

import paymob_hmac as pm  # noqa: E402

SECRET = "test_secret_not_a_real_key"

# Field values from Paymob's published sample callback. Only the *concatenated
# string* is asserted against the docs; the docs' sample HMAC could not be
# reproduced with the key printed beside it, so it is not used as a vector.
DOC_STRING = (
    "1002020-03-25T18:39:44.719228OMRfalsefalse25567066741truefalsefalsefalse"
    "truefalse47782394705false2346MasterCardcardtrue"
)


def sample_obj():
    return {
        "id": 2556706,
        "pending": False,
        "amount_cents": 100,
        "success": True,
        "is_auth": False,
        "is_capture": False,
        "is_standalone_payment": True,
        "is_voided": False,
        "is_refunded": False,
        "is_3d_secure": True,
        "integration_id": 6741,
        "has_parent_transaction": False,
        "order": {"id": 4778239},
        "created_at": "2020-03-25T18:39:44.719228",
        "currency": "OMR",
        "source_data": {"pan": "2346", "type": "card", "sub_type": "MasterCard"},
        "error_occured": False,
        "owner": 4705,
    }


def flat_obj():
    o = sample_obj()
    return {
        **{k: v for k, v in o.items() if k not in ("order", "source_data")},
        "order": str(o["order"]["id"]),
        "source_data.pan": "2346",
        "source_data.type": "card",
        "source_data.sub_type": "MasterCard",
    }


class StringBuilding(unittest.TestCase):
    def test_matches_documented_concatenation(self):
        self.assertEqual(pm.build_string(sample_obj()), DOC_STRING)

    def test_twenty_fields_in_lexicographic_order(self):
        # Paymob docs: sort the keys lexicographically. Pinned as a constant.
        self.assertEqual(len(pm.FIELDS), 20)
        self.assertEqual(list(pm.FIELDS), sorted(pm.FIELDS))

    def test_booleans_lowercase_and_null_is_empty(self):
        o = sample_obj()
        o["source_data"]["pan"] = None
        s = pm.build_string(o)
        self.assertIn("false", s)
        self.assertNotIn("False", s)
        self.assertNotIn("None", s)

    def test_missing_field_fails_closed(self):
        o = sample_obj()
        del o["owner"]
        with self.assertRaises(pm.PaymobError):
            pm.build_string(o)

    def test_response_and_processed_forms_agree(self):
        self.assertEqual(pm.build_string(flat_obj(), "response"), DOC_STRING)

    def test_flat_underscore_aliases(self):
        o = flat_obj()
        o["order_id"] = o.pop("order")
        for k in ("pan", "type", "sub_type"):
            o["source_data_" + k] = o.pop("source_data." + k)
        self.assertEqual(pm.build_string(o, "response"), DOC_STRING)


class Verification(unittest.TestCase):
    def test_roundtrip(self):
        o = sample_obj()
        sig = pm.compute_hmac(SECRET, o)
        self.assertEqual(len(sig), 128)
        self.assertTrue(pm.verify(SECRET, o, sig))
        self.assertTrue(pm.verify(SECRET, flat_obj(), sig, "response"))

    def test_hex_case_and_whitespace_tolerated(self):
        o = sample_obj()
        sig = pm.compute_hmac(SECRET, o)
        self.assertTrue(pm.verify(SECRET, o, " " + sig.upper() + "\n"))

    def test_non_hex_signature_rejected(self):
        o = sample_obj()
        sig = pm.compute_hmac(SECRET, o)
        self.assertTrue(pm.verify(SECRET, o, sig))
        for bad in ("g" * 128, "0" * 127 + "z", "0" * 128 + "x", "0" * 127 + "-", "\u0000" * 128):
            self.assertFalse(pm.verify(SECRET, o, bad), repr(bad[:3]))

    def test_empty_secret_rejected(self):
        with self.assertRaises(pm.PaymobError):
            pm.compute_hmac("", sample_obj())
        self.assertFalse(pm.verify("", sample_obj(), "0" * 128))

    def test_wrong_secret(self):
        sig = pm.compute_hmac(SECRET, sample_obj())
        self.assertFalse(pm.verify("another_secret", sample_obj(), sig))

    def test_full_body_accepted_by_extract(self):
        self.assertEqual(pm.extract_obj({"type": "TRANSACTION", "obj": sample_obj()}), sample_obj())

    def test_extract_obj_rejects_non_transaction_type(self):
        with self.assertRaises(pm.PaymobError):
            pm.extract_obj({"type": "TOKEN", "obj": sample_obj()})

    def test_extract_obj_allows_missing_type(self):
        self.assertEqual(pm.extract_obj({"obj": sample_obj()}), sample_obj())


class CLI(unittest.TestCase):
    def run_cli(self, *args, secret=SECRET, stdin=None):
        env = dict(os.environ, PAYMOB_HMAC_SECRET=secret)
        return subprocess.run(
            [sys.executable, "-I", os.path.join(SCRIPTS, "paymob_hmac.py"), *args],
            input=stdin, capture_output=True, text=True, env=env,
        )

    def test_sign_then_verify_via_stdin(self):
        body = json.dumps({"obj": sample_obj()})
        sig = self.run_cli("sign", "--payload", "-", stdin=body).stdout.strip()
        r = self.run_cli("verify", "--payload", "-", "--hmac", sig, stdin=body)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_tampered_payload_exit_1(self):
        body = json.dumps({"obj": sample_obj()})
        sig = self.run_cli("sign", "--payload", "-", stdin=body).stdout.strip()
        bad = copy.deepcopy(sample_obj())
        bad["amount_cents"] = 1
        r = self.run_cli("verify", "--payload", "-", "--hmac", sig, stdin=json.dumps({"obj": bad}))
        self.assertEqual(r.returncode, 1)

    def test_missing_secret_exit_2(self):
        r = self.run_cli("verify", "--payload", "-", "--hmac", "x", secret="", stdin="{}")
        self.assertEqual(r.returncode, 2)

    def test_decimal_amount_preserved(self):
        obj = sample_obj()
        obj["amount_cents"] = 100.50
        body = '{"obj": {"id": 2556706, "pending": false, "amount_cents": 100.50, "success": true, "is_auth": false, "is_capture": false, "is_standalone_payment": true, "is_voided": false, "is_refunded": false, "is_3d_secure": true, "integration_id": 6741, "has_parent_transaction": false, "order": {"id": 4778239}, "created_at": "2020-03-25T18:39:44.719228", "currency": "OMR", "source_data": {"pan": "2346", "type": "card", "sub_type": "MasterCard"}, "error_occured": false, "owner": 4705}}'
        sig = self.run_cli("sign", "--payload", "-", stdin=body).stdout.strip()
        self.assertEqual(len(sig), 128)
        r = self.run_cli("verify", "--payload", "-", "--hmac", sig, stdin=body)
        self.assertEqual(r.returncode, 0, r.stdout)
        # float parsing would turn 100.50 into 100.5 and break the signature
        bad = body.replace("100.50", "100.5", 1)
        r2 = self.run_cli("verify", "--payload", "-", "--hmac", sig, stdin=bad)
        self.assertEqual(r2.returncode, 1, r2.stdout)

    def test_duplicate_key_rejected(self):
        body = '{"obj":{"id":1,"id":2,"pending":false,"amount_cents":100,"success":true,"is_auth":false,"is_capture":false,"is_standalone_payment":true,"is_voided":false,"is_refunded":false,"is_3d_secure":true,"integration_id":1,"has_parent_transaction":false,"order":{"id":1},"created_at":"t","currency":"EGP","source_data":{"pan":"1","type":"card","sub_type":"Visa"},"error_occured":false,"owner":1}}'
        r = self.run_cli("sign", "--payload", "-", stdin=body)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("duplicate key", r.stdout)



class SurrogateInput(unittest.TestCase):
    def test_lone_surrogate_fails_closed(self):
        obj = sample_obj()
        obj["currency"] = "\ud800"
        self.assertFalse(pm.verify(SECRET, obj, "0" * 128))
        with self.assertRaises(UnicodeError):
            pm.compute_hmac(SECRET, obj)  # sign path reports, verify path never raises

    def test_cli_reports_surrogate_as_error_not_traceback(self):
        import tempfile
        obj = sample_obj()
        obj["currency"] = "\ud800"
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
            json.dump(obj, fh)  # ensure_ascii writes the escape, so the file is valid JSON text
            path = fh.name
        self.addCleanup(os.remove, path)
        env = dict(os.environ, PAYMOB_HMAC_SECRET=SECRET)
        for cmd in ("sign", "verify"):
            args = [sys.executable, "-I", os.path.join(SCRIPTS, "paymob_hmac.py"), cmd, "--payload", path]
            if cmd == "verify":
                args += ["--hmac", "0" * 128]
            r = subprocess.run(args, capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertNotIn("Traceback", r.stderr)

if __name__ == "__main__":
    unittest.main()
