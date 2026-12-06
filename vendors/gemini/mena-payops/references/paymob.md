# Paymob Accept: callbacks and HMAC

Status: **verified against Paymob's public documentation** (field list and the documented concatenated string are reproduced exactly by the test suite). The documentation's sample HMAC could not be reproduced with the key printed next to it, so it is not used as a test vector. Its validity is unresolved; local agreement with Python hmac does not prove agreement with the live gateway.

## Algorithm

1. Take the 20 fields below from the transaction object, in this order (lexicographic by key path).
2. Render each value as text: booleans as `true` / `false`, null as empty string, numbers as plain decimal text.
3. Concatenate with no separator.
4. HMAC-SHA512 with the HMAC secret from the Accept dashboard (not the API key). Lower-case hex.
5. Compare with the `hmac` query parameter in constant time.

Fields:

```
amount_cents, created_at, currency, error_occured, has_parent_transaction,
id, integration_id, is_3d_secure, is_auth, is_capture, is_refunded,
is_standalone_payment, is_voided, order.id, owner, pending,
source_data.pan, source_data.sub_type, source_data.type, success
```

Note the gateway's own spelling `error_occured`.

## Two transaction callback shapes covered here

| | Processed callback | Response callback |
|---|---|---|
| Transport | Server to server POST, JSON | Browser redirect GET |
| Keys | Nested: `obj.id`, `obj.order.id`, `obj.source_data.pan` | Flat query params |
| Trust | Use for fulfilment | Display only; the user can replay or edit the URL |

`scripts/paymob_hmac.py` accepts both through `--kind`. For the flat form it tolerates several spellings of the nested keys (`order`, `order_id`; `source_data.pan`, `source_data_pan`). If your integration sends something else, add it to `_FLAT_ALIASES` and a test.

When a processed callback is wrapped as `{"type": ..., "obj": ...}`, `extract_obj()` accepts only `type == "TRANSACTION"`; other present types such as `TOKEN` are rejected. Payloads with no `type` key keep working.

## Status mapping

This package handles Paymob transaction callbacks (`TRANSACTION`); token, subscription and payout callbacks are outside its scope. State is read from booleans:

| Flags | Meaning |
|---|---|
| `success` true, `pending` false | Paid (or authorized if `is_auth` true and `is_capture` false) |
| `pending` true | Awaiting completion, for example 3-D Secure |
| `success` false, `error_occured` true | Failed |
| `is_voided` true | Voided |
| `is_refunded` true | Refunded |

`scripts/ledger.py:derive_state` encodes this as a heuristic. Check it against your integration (wallets, installments and auth/capture flows differ).

## Idempotency

A refund creates its own transaction: it has its own `id`, `has_parent_transaction` true and a `parent_transaction` that holds the original id (Paymob's refund documentation). The parent's callback separately carries `is_refunded` true. So:

- Never treat a callback with a parent as a new payment. Record it as a child operation keyed by its **own** id (`Ledger.handle` does this); a parent relationship alone does not identify a refund, since void and capture may also be child operations.
- A second partial refund repeats the parent's *(id, refunded)* pair but has a new child id, so the child id is what tells partial refunds apart.
- The reviewed Paymob void documentation shows a child transaction with its own id and `parent_transaction`, plus a separate parent callback with `is_voided` true. This is one documentation example, not a sandbox test: capture a void callback in your sandbox before relying on it. `Ledger.handle` treats anything with a parent as a child operation and anything without one as a state change of that id.
- Other callback `type` values exist (for example `TOKEN` for saved-card tokens). They are not transaction callbacks: do not run them through the transaction state logic or this HMAC.

Dedupe parents on *(id, derived state)* and write the outbox row in the same transaction as the change. The reference ledger orders states by fixed ranks, rejecting conflicting equal ranks as stale. A child capture does not promote its parent from authorized to paid; reconcile the parent separately.

## Source

Paymob developer documentation, "HMAC" and "HMAC Transaction Callback" pages, and the regional documentation for Oman. Re-check there before shipping; gateways change field sets.
