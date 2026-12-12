# Security policy

## Reporting a vulnerability

Use [GitHub private vulnerability reporting](https://github.com/QidarSarhan/mena-payops/security/advisories/new).
Include the tool you used, your operating system and Python version, and the smallest input that shows the problem.

We aim to acknowledge a report within 7 days and to publish a fix and a note in `CHANGELOG.md` for confirmed issues.
Only the latest release is supported.

## What this skill does and does not do

- The scripts under `skills/mena-payops/scripts/` use only the Python standard library.
- They make no network calls, start no processes and run no dynamic code (`eval`, `exec`, `subprocess`).
  `tests/test_quality.py` checks for known source patterns, including disallowed imports and direct calls.
- Scan directories whose contents you control. The RTL linter checks resolved paths before opening files, so concurrent directory changes can invalidate those checks.
- A skill is instructions plus scripts that your agent follows. Read `SKILL.md` before installing any skill, ours included.

## Verifying a download

The release build writes a `SHA256SUMS` file. Compare it with the downloaded bundles.

```bash
sha256sum -c SHA256SUMS            # Linux
shasum -a 256 -c SHA256SUMS        # macOS
```

On Windows PowerShell: `Get-FileHash .\mena-payops-skill.zip -Algorithm SHA256` and compare with the matching line.

## Out of scope

Weaknesses in the AI tool that runs the skill, in the third-party service the skill discusses, or in code that you
generated with the help of the skill. Review generated code yourself before production use.
