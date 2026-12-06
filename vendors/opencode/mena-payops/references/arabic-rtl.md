# Arabic UI and RTL checklist

Run `python3 -I scripts/rtl_lint.py src/` first. It flags physical properties; the items below need judgement.

## Layout

- Set `dir="rtl"` and `lang="ar"` on the document root (or per section for mixed-language pages).
- Use logical CSS: `margin-inline-start`, `margin-inline-end`, `padding-inline-*`, `inset-inline-*`, `border-inline-*`, `text-align: start`.
- In Tailwind 3.3+ use `ms-*`, `me-*`, `ps-*`, `pe-*`, `start-*`, `end-*`, `text-start`, `rounded-s-*`.
- Icons that imply direction (back arrows, chevrons, progress) must flip. Icons that do not (play, clock, checkmark, logos) must not.
- Keep numeric tables and charts readable: time axes in Arabic UIs usually still run right to left, but confirm with the design owner.

## Numerals

Decide per product whether to show Eastern Arabic digits or Western digits and set it explicitly rather than relying on the browser locale:

```js
new Intl.NumberFormat("ar-EG-u-nu-arab").format(1234.5); // Eastern digits
new Intl.NumberFormat("ar-EG-u-nu-latn").format(1234.5); // Western digits
```

Use the same choice in totals, receipts and invoices, or users will think amounts differ.

## Mixed-direction text

Order numbers, phone numbers, emails and Latin brand names inside Arabic sentences can reorder visually. Isolate them:

- `<bdi>` around user-provided values, or `dir="auto"` on inputs that may hold either script;
- `unicode-bidi: isolate` for inline elements;
- phone numbers and order codes: `dir="ltr"` on the value, inside an RTL line.

Avoid inserting invisible direction marks (LRM, RLM) into data; use markup instead so the data stays clean for comparison and signing.

## Payment-specific

- Amounts: show currency next to the number consistently (`EGP`, `SAR`, `AED`, `OMR`) and keep the amount in its own `<bdi>`.
- Card number and CVV fields are left-to-right even in an RTL form.
- Error messages from gateways arrive in English; map known codes to Arabic strings and keep the original code visible for support.
