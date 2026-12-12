# Known limits and verification scope

Based on the supplied documentation review and local verification log dated 2026-11-14; this edit did not rerun tests.

- **Gateway verification:** Paymob field order agrees with public documentation and local Python hmac calculations. No real Paymob/Fawry merchant payloads or sandbox accounts were tested. The unreproduced Paymob documentation sample is unresolved, not proof that the gateway agrees with the implementation (V1–V2; verification log §3).
- **Fawry:** V2 field order and amount formatting have one reviewed secondary source, appssquare/payment-validator 1.1.0. No official notification documentation was reached. The reviewed validator does not establish PARTIAL_REFUNDED as a provider status or document whether the 3DS returnUrl is signed. Confirm with merchant documentation and sandbox; --order can override field order (V10–V14; E12–E16).
- **Ledger:** SQLite reference oriented to Paymob, not a production guarantee. Raw Fawry states such as PAID need mapping. Fixed ranks reject conflicting equal-rank states as stale; failed can advance to paid. Child capture is recorded but does not promote its authorized parent. Adapt database locking, mappings and reconciliation (V28; gap analysis §4).
- **Delivery:** No provider-specific retry schedule or ordering guarantee was established. Duplicate and stale-event handling are defensive design recommendations (V15–V16; E9–E10).
- **RTL:** 13 internal regex rules cover selected physical CSS/Tailwind patterns, not numerals, bidi isolation or missing dir/lang. They may flag intentional ltr:ml-4, JS objects or ordinary text, and miss shorthand margins, background-position and transform-origin. Suggestions need review; there is no autofix. Logical Tailwind replacements require 3.3+ (V20, V24, V32; gap analysis §4).
- **Installation and platforms.** The local test log covers Python 3.8, 3.12 and 3.13 (V21, V30). CI defines Windows and macOS jobs. Use the vendor guide and the bundled checkout demo to test discovery in your client.
- **Scope:** The scripts run offline. Check ETA credit and debit note linkage by submitting sample notes in the authority test environment (V33–V34).
