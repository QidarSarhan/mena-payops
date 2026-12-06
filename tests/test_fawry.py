import hashlib
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "skills", "mena-payops", "scripts")
sys.path.insert(0, SCRIPTS)

import fawry_signature as fw  # noqa: E402

KEY = "test_secure_key_not_real"


def payload():
    return {
        "fawryRefNumber": "970177",
        "merchantRefNumber": "ORDER-1001",
        "paymentAmount": 152,
        "orderAmount": "150.0",
        "orderStatus": "PAID",
        "paymentMethod": "PAYATFAWRY",
        "paymentRefrenceNumber": "",
    }


class Fawry(unittest.TestCase):
    def test_money_two_decimals(self):
        self.assertEqual(fw.money(152), "152.00")
        self.assertEqual(fw.money("150.0"), "150.00")
        self.assertEqual(fw.money(""), "")
        self.assertEqual(fw.money("152.00"), "152.00")

    def test_string_layout(self):
        s = fw.build_string(payload(), KEY)
        self.assertEqual(
            s,
            "970177" "ORDER-1001" "152.00" "150.00" "PAID" "PAYATFAWRY" "" + KEY,
        )

    def test_signature_is_plain_sha256_not_hmac(self):
        expected = hashlib.sha256(fw.build_string(payload(), KEY).encode()).hexdigest()
        self.assertEqual(fw.compute_signature(payload(), KEY), expected)

    def test_verify_roundtrip_and_aliases(self):
        p = payload()
        p["messageSignature"] = fw.compute_signature(p, KEY)
        self.assertTrue(fw.verify(p, KEY))
        alias = dict(p)
        alias["merchantRefNum"] = alias.pop("merchantRefNumber")
        alias["paymentReferenceNumber"] = alias.pop("paymentRefrenceNumber")
        self.assertTrue(fw.verify(alias, KEY))

    def test_amount_formatting_does_not_change_signature(self):
        a, b = payload(), payload()
        b["paymentAmount"] = "152.00"
        self.assertEqual(fw.compute_signature(a, KEY), fw.compute_signature(b, KEY))

    def test_tamper_each_signed_field(self):
        p = payload()
        p["messageSignature"] = fw.compute_signature(p, KEY)
        for field in fw.DEFAULT_ORDER:
            t = dict(p)
            t[field] = "999" if field != "paymentAmount" else 1.0
            self.assertFalse(fw.verify(t, KEY), field)

    def test_bad_inputs_fail_closed(self):
        p = payload()
        self.assertFalse(fw.verify(p, KEY))  # no signature
        p["messageSignature"] = "abc"
        self.assertFalse(fw.verify(p, KEY))  # wrong length
        p["messageSignature"] = "0" * 64
        self.assertFalse(fw.verify(p, ""))  # empty key
        self.assertFalse(fw.verify(p, KEY))

    def test_amount_that_changes_when_rounded_is_rejected(self):
        for bad in (152.004, "152.004", 1.005, "0.001"):
            with self.assertRaises(fw.FawryError, msg=repr(bad)):
                fw.money(bad)
        p = payload()
        p["paymentAmount"] = 152.004
        p["messageSignature"] = "0" * 64
        self.assertFalse(fw.verify(p, KEY))
        for bad in (True, [], {}, float("nan"), float("inf")):
            with self.assertRaises(fw.FawryError, msg=repr(bad)):
                fw.money(bad)

    def test_missing_core_fields_rejected_but_reference_number_optional(self):
        p = payload()
        del p["paymentRefrenceNumber"]  # absent on order-creation notifications
        p["messageSignature"] = fw.compute_signature(p, KEY)
        self.assertTrue(fw.verify(p, KEY))
        for field in fw.DEFAULT_ORDER:
            if field in fw.OPTIONAL_FIELDS:
                continue
            q = payload()
            del q[field]
            with self.assertRaises(fw.FawryError, msg=field):
                fw.compute_signature(q, KEY)
            q["messageSignature"] = "0" * 64
            self.assertFalse(fw.verify(q, KEY), field)

    def test_values_cannot_move_between_adjacent_fields(self):
        p = payload()
        p["messageSignature"] = fw.compute_signature(p, KEY)
        moved = dict(p)
        moved["orderStatus"], moved["paymentMethod"] = "", "PAIDPAYATFAWRY"
        self.assertFalse(fw.verify(moved, KEY))

    def test_nested_values_rejected(self):
        p = payload()
        p["orderStatus"] = {"x": 1}
        with self.assertRaises(fw.FawryError):
            fw.compute_signature(p, KEY)

    def test_lone_surrogate_fails_closed(self):
        p = payload()
        p["merchantRefNumber"] = "\ud800"
        p["messageSignature"] = "0" * 64
        self.assertFalse(fw.verify(p, KEY))

    def test_custom_order(self):
        order = ("fawryRefNumber", "orderStatus")
        p = payload()
        sig = fw.compute_signature(p, KEY, order)
        self.assertTrue(fw.verify(p, KEY, order, received=sig))
        self.assertFalse(fw.verify(p, KEY, fw.DEFAULT_ORDER, received=sig))

    def test_custom_order_missing_field_rejected(self):
        order = ("fawryRefNumber", "orderStatus", "customField")
        p = payload()
        with self.assertRaises(fw.FawryError):
            fw.compute_signature(p, KEY, order)
        p["customField"] = ""
        with self.assertRaises(fw.FawryError):
            fw.compute_signature(p, KEY, order)
        p["customField"] = "present"
        self.assertEqual(len(fw.compute_signature(p, KEY, order)), 64)

    def test_custom_order_optional_field_may_be_empty(self):
        order = ("fawryRefNumber", "paymentRefrenceNumber")
        p = {"fawryRefNumber": "970177"}
        self.assertEqual(len(fw.compute_signature(p, KEY, order)), 64)

    def test_non_hex_signatures_rejected(self):
        p = payload()
        p["messageSignature"] = fw.compute_signature(p, KEY)
        self.assertTrue(fw.verify(p, KEY))
        p["messageSignature"] = "g" * 64
        self.assertFalse(fw.verify(p, KEY))
        p["messageSignature"] = "0" * 63 + "z"
        self.assertFalse(fw.verify(p, KEY))
        p["messageSignature"] = "0" * 64 + "x"
        self.assertFalse(fw.verify(p, KEY))


class CLI(unittest.TestCase):
    def run_cli(self, *args, secret=KEY, stdin=None):
        env = dict(os.environ, FAWRY_SECURE_KEY=secret)
        return subprocess.run(
            [sys.executable, "-I", os.path.join(SCRIPTS, "fawry_signature.py"), *args],
            input=stdin, capture_output=True, text=True, env=env,
        )

    def test_sign_then_verify_via_stdin(self):
        body = json.dumps(payload())
        sig = self.run_cli("sign", "--payload", "-", stdin=body).stdout.strip()
        self.assertEqual(len(sig), 64)
        signed = payload()
        signed["messageSignature"] = sig
        r = self.run_cli("verify", "--payload", "-", stdin=json.dumps(signed))
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_order_override_via_cli(self):
        order = "fawryRefNumber,orderStatus"
        body = json.dumps(payload())
        sig = self.run_cli("sign", "--payload", "-", "--order", order, stdin=body).stdout.strip()
        signed = payload()
        signed["messageSignature"] = sig
        r = self.run_cli("verify", "--payload", "-", "--order", order, stdin=json.dumps(signed))
        self.assertEqual(r.returncode, 0, r.stdout)
        r = self.run_cli("verify", "--payload", "-", stdin=json.dumps(signed))
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_reads_payload_file(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
            json.dump(payload(), fh)
            path = fh.name
        self.addCleanup(os.remove, path)
        r = self.run_cli("sign", "--payload", path)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertEqual(len(r.stdout.strip()), 64)

    def test_missing_secret_exit_2(self):
        r = self.run_cli("verify", "--payload", "-", secret="", stdin="{}")
        self.assertEqual(r.returncode, 2)

    def test_decimal_amount_preserved(self):
        body = '{"fawryRefNumber":"970177","merchantRefNumber":"ORDER-1001","paymentAmount":100.50,"orderAmount":"150.00","orderStatus":"PAID","paymentMethod":"PAYATFAWRY","paymentRefrenceNumber":""}'
        sig = self.run_cli("sign", "--payload", "-", stdin=body).stdout.strip()
        self.assertEqual(len(sig), 64)
        signed = json.loads(body)
        signed["messageSignature"] = sig
        r = self.run_cli("verify", "--payload", "-", stdin=json.dumps(signed))
        self.assertEqual(r.returncode, 0, r.stdout)
        bad = body.replace("100.50", "100.5", 1)
        signed_bad = json.loads(bad)
        signed_bad["messageSignature"] = sig
        r2 = self.run_cli("verify", "--payload", "-", stdin=json.dumps(signed_bad))
        # Fawry money() normalizes both spellings to the same two-decimal string, so 100.50 and 100.5 sign identically.
        self.assertEqual(r2.returncode, 0, r2.stdout)
        tampered = body.replace("100.50", "100.51", 1)
        signed_t = json.loads(tampered)
        signed_t["messageSignature"] = sig
        r3 = self.run_cli("verify", "--payload", "-", stdin=json.dumps(signed_t))
        self.assertEqual(r3.returncode, 1, r3.stdout)

    def test_duplicate_key_rejected(self):
        body = '{"fawryRefNumber":"970177","fawryRefNumber":"x","merchantRefNumber":"ORDER-1001","paymentAmount":152,"orderAmount":"150.0","orderStatus":"PAID","paymentMethod":"PAYATFAWRY","paymentRefrenceNumber":""}'
        r = self.run_cli("sign", "--payload", "-", stdin=body)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("duplicate key", r.stdout)


if __name__ == "__main__":
    unittest.main()
