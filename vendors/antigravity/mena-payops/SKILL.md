---
name: mena-payops
description: Build and review payment-webhook handlers for MENA gateways (Paymob Accept, Fawry) with signature verification, replay/idempotency and out-of-order protection, plus Arabic RTL UI linting. Use when integrating or auditing Paymob or Fawry callbacks, debugging an HMAC or signature mismatch, or checking a checkout for RTL problems. راجع webhook الدفع في Paymob أو Fawry، شوف سبب فشل HMAC، امنع تكرار إشعار الدفع، وافحص مشاكل RTL في صفحة الدفع العربية. Not for migration lock reviews, architecture specs, local file masking, schema compatibility proofs, or spreadsheet conversion.
license: Apache-2.0
compatibility: Scripts need Python 3.8+ and the standard library only. No network access required.
metadata:
  version: "0.1.1"
  author: Qidar Sarhan
---

# MENA PayOps

The repository tests signature handling with local fixtures. For merchant coverage, capture a signed callback in each merchant sandbox and run the matching verifier. Every script is standard-library Python; source checks live in the repository in `tests/test_paymob.py`, outside the skill bundle, alongside `tests/test_fawry.py`, `tests/test_chaos.py` and `tests/test_rtl_lint.py`. See `product.json` for fixture and test scope.

## When to use

- Writing or reviewing a Paymob or Fawry callback endpoint.
- A signature or HMAC check fails and you need to find out why.
- Reviewing a handler for double-processing, replay, or out-of-order events.
- Checking an Arabic checkout UI for left/right (non-RTL-safe) CSS.

Not covered: Tap, Moyasar, ZATCA and Egypt ETA signing. See `references/e-invoicing.md` for what is only guidance.

## Workflow for a webhook endpoint

1. **Pick the callback kind.** This package covers two Paymob transaction callback shapes: *processed* (server POST, JSON, nested `obj.*`) and *response* (browser GET, flat query params). Both carry `hmac` as a query parameter. Fawry sends a JSON notification with `messageSignature`.
2. **Verify before anything else.** Read the raw secret from an environment variable. Reject with 401 on failure. Do no database work, no logging of the payload, and no side effects before this passes.
3. **Make processing idempotent and monotonic.** Derive a state from the payload, then advance the stored state only forward, inside one transaction or row lock. Dedupe on *(transaction id, state)*, not on transaction id alone, because a void or refund legitimately arrives later for the same id. Refunds are separate transactions with a parent: key them by their own id, not as payments. Write an outbox row in the same transaction as each state change. Pattern: `scripts/ledger.py`. This SQLite example is Paymob-oriented: map Fawry states before use, review conflicting equal ranks, and reconcile child capture with its parent (the child does not promote the parent).
4. **Return 200 fast.** Put slow work (invoicing, emails, fulfilment) on a queue. Design defensively for duplicate delivery; the review did not establish Paymob or Fawry retry schedules or ordering guarantees.
5. **Reconcile.** As a conservative design recommendation, confirm status with the gateway inquiry API before fulfilment. Check your current merchant documentation for when callbacks or inquiry should authorize fulfilment; this package does not establish that provider policy.

## Scripts

Run with `python3 -I` so a stray module in the working directory cannot shadow the standard library. On Windows use `py -3 -I` (or `python -I`) in place of `python3 -I`.

| Script | Purpose |
|---|---|
| `scripts/paymob_hmac.py` | `verify` / `sign` a Paymob callback (HMAC-SHA512, 20 fields in fixed order) |
| `scripts/fawry_signature.py` | `verify` / `sign` a Fawry Server Notification V2 (plain SHA-256, key appended) |
| `scripts/ledger.py` | Reference idempotency and ordering guard (SQLite); partial: equal-rank conflicts are treated as stale and a child capture does not promote its parent, see limits.md |
| `scripts/rtl_lint.py` | Flag physical CSS and Tailwind utilities that break RTL |

Examples:

```bash
PAYMOB_HMAC_SECRET="$SECRET" python3 -I scripts/paymob_hmac.py verify \
  --kind processed --hmac "$HMAC_FROM_QUERY" --payload body.json

FAWRY_SECURE_KEY="$KEY" python3 -I scripts/fawry_signature.py verify --payload body.json

python3 -I scripts/rtl_lint.py src/
```

On Windows PowerShell, set the secret first: `$env:PAYMOB_HMAC_SECRET = "..."`, then run `py -3 -I scripts/paymob_hmac.py verify ...`.

Secrets are read from the environment only, never from arguments. Exit code 0 means valid, 1 invalid or malformed, 2 configuration error.

## Rules that prevent the usual incidents

- Compare signatures with a constant-time function (`hmac.compare_digest`, `crypto.timingSafeEqual`, `hash_equals`). Never `==`.
- An empty secret makes the HMAC computable by anyone. Fail closed when the secret is missing.
- Verify against the **raw values received**. Do not re-serialize, round, or re-format amounts before signing, except for the local Fawry verifier's two-decimal formatting (see `references/fawry.md`; official confirmation remains unavailable).
- Only the 20 Paymob fields are covered by the HMAC. Every other field in the body (for example refund amounts) is unauthenticated input.
- Never log the secret, the `hmac`, or full card-related fields.
- Keep the HMAC secret per environment. Test and live integrations use different integration IDs. Separate HMAC secrets where supported as a security practice; the reviewed provider documentation does not establish secret separation.
- Do not call tax authorities (ZATCA, ETA) inside the webhook request. Record an outbox row in the same transaction as the state change and let a worker submit it.
- Signature checks do not enforce a replay window: deduplicate callbacks yourself (the reference ledger does) and check `created_at` age; Fawry V2 notifications carry no signed timestamp.

## Testing a handler

The source repository's `tests/` folder holds the reference checks. For your own endpoint, generate hostile cases at test time from one valid payload instead of storing them as fixtures:

- change each signed field one at a time, expecting rejection;
- truncated, empty, upper-case, and wrong-type signatures;
- the same event delivered 100 times concurrently, expecting one effect;
- `refunded` delivered before `paid`, expecting the refund to stand;
- a valid payload with an extra unsigned field, expecting that field to be ignored.

The repository's `tests/test_chaos.py` checks signed-field tampering, malformed signatures, concurrent duplicates, refund-before-paid ordering and unsigned extra fields against the reference code. Upper-case signatures are accepted and checked in `tests/test_paymob.py`. These checks do not validate your endpoint or live gateway behavior.

## References (load only when needed)

- `references/limits.md`: verification scope, ledger, RTL and installation gaps.

- `references/paymob.md`: field list, the two callback shapes, status mapping, what is verified.
- `references/fawry.md`: signature layout, status values, and what is still unconfirmed.
- `references/e-invoicing.md`: ZATCA Phase 2 and Egypt ETA architecture guidance (not certified).
- `references/arabic-rtl.md`: logical properties, numerals, bidi isolation.
