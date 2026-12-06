# Launch kit (generated)

Use after the repository is public. Replace `QidarSarhan/mena-payops` with the real repository first. Every number below comes from `product.json`.

## One-line tagline

Paymob and Fawry webhook checks plus Arabic RTL lint

## Show HN or forum title (under 80 characters)

Show HN: MENA PayOps - Paymob and Fawry webhook checks plus Arabic RTL lint

## X / short post (under 280 characters)

MENA PayOps: Paymob and Fawry webhook checks plus Arabic RTL lint Open source, Apache-2.0. github.com/QidarSarhan/mena-payops

## LinkedIn post (English)

Payment handlers need signature checks and duplicate-event guards; stale-event handling is a defensive design, not a verified Paymob or Fawry delivery guarantee.

Paymob publishes HMAC guidance and an official skill covering verification and idempotency; Hookdeck also provides verification code. This package combines local verifiers, a reference ledger and RTL lint.

MENA PayOps: mena-payops gives your agent 4 standard-library scripts: Paymob and Fawry signature verifiers, a reference ledger with an outbox, and 13 RTL lint rules.

Facts: 4 standard-library scripts; 13 RTL lint rules; 0 runtime dependencies. Apache-2.0, open source.

github.com/QidarSarhan/mena-payops

## منشور بالعربية

تحتاج معالجات الدفع إلى فحص التوقيع ومنع التكرار؛ التعامل مع الأحداث القديمة تصميم احترازي وليس ضمانًا موثّقًا لتسليم Paymob أو Fawry.

تنشر Paymob إرشادات HMAC ومهارة رسمية للتحقق ومنع التكرار، وتوفر Hookdeck شيفرة تحقق أيضًا. تجمع هذه الحزمة فاحصات محلية ودفترًا مرجعيًا وفحص RTL.

يوفر mena-payops لوكيلك 4 سكربتات تستخدم المكتبة القياسية: فاحصا توقيع Paymob وFawry، ودفتر مرجعي (ledger) مع صندوق صادر (outbox)، و13 قاعدة لفحص الواجهات من اليمين إلى اليسار (RTL).

تكتسب شيفرة التعامل مع المال الثقة بالتحقق من كل إشعار على حدة.

github.com/QidarSarhan/mena-payops

## Talking points

- **Forged callbacks fail closed**: Verifiers reject a missing secret, a missing required field or a malformed signature.
- **Reference duplicate-event guard**: The Paymob-oriented reference ledger dedupes operations and ignores lower-rank updates and conflicting equal-rank updates as stale. Adapt state mappings for Fawry.
- **Physical RTL layout checks**: 13 regex rules flag selected physical CSS and Tailwind utilities; numerals and bidi need manual review.

## Rules for posting

- Show real output from the scripts, never invented screenshots.
- Say what it does not do. The limits section of the README is part of the pitch.
- No comparison claims against other projects unless you ran the comparison and can show it.
