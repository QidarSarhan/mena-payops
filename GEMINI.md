# MENA PayOps

This extension bundles the `mena-payops` agent skill in `skills/mena-payops/`.

Activate the skill when: Build and review payment-webhook handlers for MENA gateways (Paymob Accept, Fawry) with signature verification, replay/idempotency and out-of-order protection, plus Arabic RTL UI linting. Use when integrating or auditing Paymob or Fawry callbacks, debugging an HMAC or signature mismatch, or checking a checkout for RTL problems. راجع webhook الدفع في Paymob أو Fawry، شوف سبب فشل HMAC، امنع تكرار إشعار الدفع، وافحص مشاكل RTL في صفحة الدفع العربية. Not for migration lock reviews, architecture specs, local file masking, schema compatibility proofs, or spreadsheet conversion.

Its scripts live in `skills/mena-payops/scripts/` inside this extension's directory. Run them with `python3 -I` from the skill directory (on Windows: `py -3 -I`). They need Python 3.8+ and the standard library only, and make no network calls.

Never report a check as passed unless the script printed that result for the current files.
