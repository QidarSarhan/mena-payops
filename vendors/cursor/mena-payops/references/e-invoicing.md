# E-invoicing: ZATCA Phase 2 and Egypt ETA

Status: **architecture guidance only.** This package ships no signing or submission code for either authority and has not been checked against their current SDKs or certification rules. Use it to plan, then follow the official documentation and sandbox.

## Shared architecture (applies to both)

- Never call the authority inside the payment webhook. Write an **outbox** row in the same database transaction as the payment state change; a background worker submits and retries.
- Make submission idempotent. Store the authority's returned identifier and the exact bytes you submitted.
- Keep the private signing key in an HSM, KMS, or token. Never in the repository or the app image.
- Invoices are immutable once submitted. Corrections are credit and debit notes, not edits.
- Persist authority responses (status, warnings, errors) for audit.

## Saudi Arabia: ZATCA (Fatoora) Phase 2

Points to confirm against the current ZATCA developer documentation and SDK:

- Invoices are UBL 2.1 XML with a digital signature and a QR code.
- Each invoice carries a sequential counter and the hash of the previous invoice, so ordering and gap handling matter. Serialize invoice creation per device or unit.
- Devices are onboarded with a compliance certificate, then a production certificate.
- Standard (B2B) invoices go through clearance before being issued; simplified (B2C) invoices are reported after issuance within the authority's time window.
- Validate every invoice with ZATCA's SDK validator before submission.

## Egypt: Egyptian Tax Authority (ETA) e-invoice

Points to confirm against the ETA SDK documentation:

- Documents are submitted as JSON, signed with a certificate (typically held on a hardware token), using the authority's signing scheme.
- Items use the authority's item coding standard (GS1 or EGS).
- Submission returns identifiers per document; poll for the final status and keep the long identifier for later references.
- Confirm original-document reference fields for credit and debit notes in current ETA documentation and submit a sample of each in the ETA test environment.

## What to ask a user before writing code here

Which authority and phase, B2B or B2C, how signing keys are held, and whether the sandbox account exists yet.
