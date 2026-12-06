"""Webhook-chaos tests: every hostile case is generated at run time from a
valid payload, so no malicious fixture is stored in the repository."""
import copy
import os
import re
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(HERE, "..", "skills", "mena-payops", "scripts")
sys.path.insert(0, SCRIPTS)
sys.path.insert(0, HERE)

import paymob_hmac as pm  # noqa: E402
from ledger import Ledger, derive_state  # noqa: E402
from test_paymob import SECRET, sample_obj  # noqa: E402


def _set(obj, dotted, value):
    cur = obj
    parts = dotted.split(".")
    for p in parts[:-1]:
        cur = cur[p]
    cur[parts[-1]] = value


def _get(obj, dotted):
    cur = obj
    for p in dotted.split("."):
        cur = cur[p]
    return cur


class Tamper(unittest.TestCase):
    def test_changing_any_signed_field_invalidates(self):
        good = sample_obj()
        sig = pm.compute_hmac(SECRET, good)
        for field in pm.FIELDS:
            bad = copy.deepcopy(good)
            old = _get(bad, field)
            _set(bad, field, (not old) if isinstance(old, bool) else str(old) + "9")
            self.assertFalse(pm.verify(SECRET, bad, sig), "field not covered: " + field)

    def test_unsigned_fields_are_not_trusted_but_do_not_break_verification(self):
        good = sample_obj()
        sig = pm.compute_hmac(SECRET, good)
        extra = copy.deepcopy(good)
        extra["refunded_amount_cents"] = 999999  # not covered by the HMAC
        self.assertTrue(pm.verify(SECRET, extra, sig))
        # Lesson encoded as a test: anything outside the 20 fields is attacker-controlled.
        self.assertNotIn("refunded_amount_cents", pm.FIELDS)

    def test_malformed_signatures(self):
        good = sample_obj()
        sig = pm.compute_hmac(SECRET, good)
        for bad in ("", " ", "0" * 128, sig[:-1], sig + "0", sig[:-1] + ("0" if sig[-1] != "0" else "1"),
                    None, 12345, ["x"], "\u0000" * 128):
            self.assertFalse(pm.verify(SECRET, good, bad), repr(bad)[:30])

    def test_type_confusion_does_not_forge(self):
        good = sample_obj()
        sig = pm.compute_hmac(SECRET, good)
        bad = copy.deepcopy(good)
        bad["success"] = "true"  # string instead of bool renders identically: allowed
        self.assertTrue(pm.verify(SECRET, bad, sig))
        bad["success"] = "True"  # different bytes: must fail
        self.assertFalse(pm.verify(SECRET, bad, sig))

    def test_garbage_payloads_never_raise(self):
        for junk in (None, [], "x", 5, {}, {"obj": 5}):
            self.assertFalse(pm.verify(SECRET, junk, "0" * 128))

    def test_comparison_is_constant_time(self):
        for name in ("paymob_hmac.py", "fawry_signature.py"):
            with open(os.path.join(SCRIPTS, name), encoding="utf-8") as fh:
                src = fh.read()
            self.assertIn("compare_digest", src)
            code = "\n".join(l for l in src.splitlines() if not l.strip().startswith("#"))
            self.assertIsNone(re.search(r"(expected|received|signature)\w*\s*(==|!=)\s", code), name)


class ReplayAndOrdering(unittest.TestCase):
    def test_duplicate_delivery_applies_once_under_concurrency(self):
        ledger = Ledger()
        self.addCleanup(ledger.close)
        with ThreadPoolExecutor(max_workers=32) as pool:
            results = list(pool.map(lambda _: ledger.advance("txn-1", "paid"), range(200)))
        self.assertEqual(results.count("applied"), 1)
        self.assertEqual(results.count("duplicate"), 199)

    def test_out_of_order_never_moves_backwards(self):
        ledger = Ledger()
        self.addCleanup(ledger.close)
        self.assertEqual(ledger.advance("t", "refunded"), "applied")
        self.assertEqual(ledger.advance("t", "paid"), "stale")
        self.assertEqual(ledger.advance("t", "pending"), "stale")
        self.assertEqual(ledger.state_of("t"), "refunded")

    def test_later_void_for_same_id_is_not_dropped_as_duplicate(self):
        ledger = Ledger()
        self.addCleanup(ledger.close)
        self.assertEqual(ledger.advance("t", "paid"), "applied")
        self.assertEqual(ledger.advance("t", "voided"), "applied")
        self.assertEqual(ledger.state_of("t"), "voided")

    def test_derive_state(self):
        o = sample_obj()
        self.assertEqual(derive_state(o), "paid")
        o["pending"] = True
        self.assertEqual(derive_state(o), "pending")
        o["pending"], o["is_refunded"] = False, True
        self.assertEqual(derive_state(o), "refunded")
        o["is_refunded"], o["success"] = False, False
        self.assertEqual(derive_state(o), "failed")

    def test_refund_child_is_not_a_new_payment(self):
        ledger = Ledger()
        self.addCleanup(ledger.close)
        parent = sample_obj()
        parent["id"] = 500
        self.assertEqual(ledger.handle(parent), "applied")
        child = sample_obj()
        child.update(id=501, has_parent_transaction=True, parent_transaction=500)
        self.assertEqual(ledger.handle(child), "applied")
        self.assertEqual(ledger.handle(child), "duplicate")
        self.assertIsNone(ledger.state_of(501))  # the refund never becomes a payment row
        self.assertEqual(ledger.state_of(500), "paid")

    def test_partial_refunds_are_counted_by_child_id(self):
        ledger = Ledger()
        self.addCleanup(ledger.close)
        results = []
        for child_id in (601, 602, 601):
            child = sample_obj()
            child.update(id=child_id, has_parent_transaction=True, parent_transaction=600)
            results.append(ledger.handle(child))
        self.assertEqual(results, ["applied", "applied", "duplicate"])

    def test_parent_refunded_callback_repeats_but_children_do_not(self):
        ledger = Ledger()
        self.addCleanup(ledger.close)
        parent = sample_obj()
        parent.update(id=700, is_refunded=True)
        self.assertEqual(ledger.handle(parent), "applied")
        self.assertEqual(ledger.handle(parent), "duplicate")  # why child ids are needed

    def test_outbox_row_written_with_state_change(self):
        ledger = Ledger()
        self.addCleanup(ledger.close)
        ledger.advance("o1", "paid")
        ledger.advance("o1", "paid")  # duplicate: no second row
        ledger.advance("o1", "pending")  # stale: no row
        ledger.advance("o1", "refunded")
        rows = ledger.pending_outbox()
        self.assertEqual([(r["ref"], r["state"]) for r in rows], [("o1", "paid"), ("o1", "refunded")])
        ledger.mark_sent(rows[0]["seq"])
        self.assertEqual(len(ledger.pending_outbox()), 1)

    def test_outbox_rolls_back_with_state(self):
        ledger = Ledger()
        self.addCleanup(ledger.close)
        ledger._enqueue = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom"))
        with self.assertRaises(RuntimeError):
            ledger.advance("o2", "paid")
        self.assertIsNone(ledger.state_of("o2"))  # state change and outbox are one transaction

    def test_outbox_and_state_access_take_the_lock(self):
        ledger = Ledger()
        self.addCleanup(ledger.close)
        ledger.advance("l1", "paid")

        class SpyLock:
            def __init__(self):
                self.entered = 0

            def __enter__(self):
                self.entered += 1

            def __exit__(self, *exc):
                return False

        spy = SpyLock()
        ledger._lock = spy
        self.assertEqual(ledger.state_of("l1"), "paid")
        rows = ledger.pending_outbox()
        ledger.mark_sent(rows[0]["seq"])
        self.assertEqual(spy.entered, 3)


if __name__ == "__main__":
    unittest.main()
