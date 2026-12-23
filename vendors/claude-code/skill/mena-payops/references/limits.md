# Known limits and verification scope

The repository tests use local fixtures. Verify each integration with signed callbacks from your merchant sandbox before deployment.

- **Gateway verification.** The Paymob field order matches the public documentation. Local tests check the concatenated string and compare results with Python’s `hmac` module. The sample HMAC in the documentation could not be reproduced with the printed key. Local checks alone cannot establish gateway compatibility. No real merchant payloads or gateway sandbox accounts were tested. See [Paymob](paymob.md).
- **Fawry.** The V2 field order and amount format come from one secondary source, `appssquare/payment-validator` 1.1.0. Official confirmation is missing. Check the [notification layout](fawry.md), the status `PARTIAL_REFUNDED` and whether a 3-D Secure charge signs `returnUrl` against your merchant documentation and sandbox. Use `--order` to override the field order.
- **Ledger:** SQLite reference oriented to Paymob, not a production guarantee. Raw Fawry states such as PAID need mapping. Fixed ranks reject conflicting equal-rank states as stale; failed can advance to paid. Child capture is recorded but does not promote its authorized parent. Adapt database locking, mappings and reconciliation.
- **Delivery:** No provider-specific retry schedule or ordering guarantee was established. Duplicate and stale-event handling are defensive design recommendations.
- **RTL:** 13 regex rules cover selected physical CSS/Tailwind patterns, not numerals, bidi isolation or missing dir/lang. They may flag intentional ltr:ml-4, JS objects or ordinary text, and miss shorthand margins, background-position and transform-origin. Suggestions need review; there is no autofix. Logical Tailwind replacements require 3.3+.
- **Installation and platforms.** CI targets Python 3.8, 3.10 and 3.13 on Ubuntu and Windows, and 3.10 and 3.13 on macOS. Use the vendor guide and the bundled checkout demo to test discovery in your client.
- **Scope:** The scripts run offline. Check ETA credit and debit note linkage by submitting sample notes in the authority test environment.
