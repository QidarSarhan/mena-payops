# Security policy

## Reporting a vulnerability

Please do not open a public issue. Use GitHub's private reporting: open the **Security** tab of
https://github.com/QidarSarhan/mena-payops and choose **Report a vulnerability**. Include the tool you used (Claude Code, Codex,
Gemini CLI, OpenCode, Copilot, ...), your operating system and Python version, and the smallest input that shows the problem.

We aim to acknowledge a report within 7 days and to publish a fix and a note in `CHANGELOG.md` for confirmed issues.
Only the latest release is supported.

## What this skill does and does not do

- The scripts under `skills/mena-payops/scripts/` use only the Python standard library.
- They make no network calls, start no processes and run no dynamic code (`eval`, `exec`, `subprocess`).
  `tests/test_quality.py` fails the build if that changes.
- They write files only to paths you pass on the command line.
- A skill is instructions plus scripts that your agent follows. Read `SKILL.md` before installing any skill, ours included.

## Verifying a download

Every release carries a `SHA256SUMS` file. After downloading, compare:

```bash
sha256sum -c SHA256SUMS            # Linux
shasum -a 256 -c SHA256SUMS        # macOS
```

On Windows PowerShell: `Get-FileHash .\mena-payops-skill.zip -Algorithm SHA256` and compare with the matching line.

## Out of scope

Weaknesses in the AI tool that runs the skill, in the third-party service the skill discusses, or in code that you
generated with the help of the skill. Review generated code yourself before production use.
