# Fawry: Server Notification V2 signature

**The V2 field order comes from one third-party PHP validator, `appssquare/payment-validator` 1.1.0.** It uses seven fields followed by the secure key. For order-creation notifications, a missing `paymentRefrenceNumber` contributes an empty string. The layout lacks official confirmation and a gateway sandbox test. The community samples require a real secure key and their signatures could not be reproduced. Check your merchant documentation and test a signed callback. Override the field order with `--order` if needed.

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

This layout appends the secure key to the fields before hashing. It does not use HMAC. Keep the key server-side only, compare in constant time, and never put it in client code.

## Related signatures (outgoing requests, not notifications)

Charge requests (card or wallet, without 3-D Secure) sign `merchantCode + merchantRefNum + customerProfileId + paymentMethod + amount + secureKey`. The additional fields for a 3-D Secure charge, including whether the signature covers `returnUrl`, are unconfirmed. Refund requests use their own layout. Use the formula for your flow from Fawry's documentation. Status queries sign `merchantCode + merchantRefNumber + secureKey`. These are separate from the notification signature and are not implemented here.

## Order status values partially documented by secondary sources

`NEW`, `PAID`, `UNPAID`, `CANCELED`, `REFUNDED`, `EXPIRED`, `FAILED`. Treat `PARTIAL_REFUNDED` as unconfirmed unless your provider documents it. Confirm the list for your integration and map unknown values to "do nothing and alert".

## Recommended practice

Treat the notification as a trigger, then confirm with Fawry's payment-status inquiry before fulfilling an order.
