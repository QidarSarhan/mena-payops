<!-- Paste into your project's AGENTS.md. For tools that read AGENTS.md but not agent skills. -->
## MENA PayOps

When the task matches the following, read `.agents/skills/mena-payops/SKILL.md` first and follow it:
Build and review payment-webhook handlers for MENA gateways (Paymob Accept, Fawry) with signature verification, replay/idempotency and out-of-order protection, plus Arabic RTL UI linting. Use when integrating or auditing Paymob or Fawry callbacks, debugging an HMAC or signature mismatch, or checking a checkout for RTL problems. راجع webhook الدفع في Paymob أو Fawry، شوف سبب فشل HMAC، امنع تكرار إشعار الدفع، وافحص مشاكل RTL في صفحة الدفع العربية. Not for migration lock reviews, architecture specs, local file masking, schema compatibility proofs, or spreadsheet conversion.

Copy the `mena-payops` skill folder to `.agents/skills/mena-payops/` so the paths above resolve. Run its scripts with `python3 -I` (on Windows: `py -3 -I`); never report a check as passed without the script output.
