# Fawry: Server Notification V2 signature

Status: **corroborated by third-party code, not by a Fawry page we could fetch.** The field order below matches one reviewed PHP validator (appssquare/payment-validator 1.1.0) implements (seven fields, plain SHA-256, secure key appended; `paymentRefrenceNumber` absent on order-creation notifications and then signed as empty). We could not fetch Fawry's own merchant documentation, and the sample signatures published by community libraries could not be reproduced (they were made with a real secure key). Confirm against your merchant documentation before relying on it, and override with `--order` if it differs.

## Layout used by `scripts/fawry_signature.py`

Plain SHA-256 (not HMAC) of the following text, delivered as `messageSignature`:

```
fawryRefNumber + merchantRefNumber + paymentAmount + orderAmount
  + orderStatus + paymentMethod + paymentRefrenceNumber + secureKey
```

- Amounts are two-decimal strings: `152` becomes `152.00`. A value that would change when rounded (`152.004`) is rejected, not rounded.
- `paymentRefrenceNumber` may be absent and then contributes an empty string. Every other field must be present and a string or number; a missing field is rejected, because concatenation alone cannot tell which of two adjacent empty fields held a value.
- The field is spelled `paymentRefrenceNumber` in Fawry's payloads. The script also accepts `paymentReferenceNumber`.
- Some endpoints use `merchantRefNum` and `referenceNumber`. The script accepts those aliases.

This layout appends the secure key rather than using HMAC; no comparative cryptographic assessment was established by the review. Keep the key server-side only, compare in constant time, and never put it in client code.

## Related signatures (outgoing requests, not notifications)

Charge requests (card or wallet, without 3-D Secure) sign `merchantCode + merchantRefNum + customerProfileId + paymentMethod + amount + secureKey`. Other flows add fields: the reviewed evidence did not verify which fields a 3-D Secure charge adds (including whether it signs `returnUrl`), and refund requests use their own layout. Use the formula for your flow from Fawry's documentation. Status queries sign `merchantCode + merchantRefNumber + secureKey`. These are separate from the notification signature and are not implemented here.

## Order status values partially documented by secondary sources

`NEW`, `PAID`, `UNPAID`, `CANCELED`, `REFUNDED`, `EXPIRED`, `FAILED`. The review found no source confirming `PARTIAL_REFUNDED`; do not assume it is a provider status. Confirm the list for your integration and map unknown values to "do nothing and alert".

## Recommended practice

Treat the notification as a trigger, then confirm with Fawry's payment-status inquiry before fulfilling an order.
