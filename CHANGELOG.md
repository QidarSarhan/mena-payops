# Changelog

All notable changes are listed here. Format follows Keep a Changelog; versions follow Semantic Versioning.

## [0.1.1] - 2026-12-08

- Reworded the install status now that the project is published: a live registry install is described as not yet verified in a live agent session, instead of 'unverified until publication'.

## [0.1.0] - unreleased

First public candidate.

- Added generated Agent Plugins 1.0.0 root manifest and layout documentation; live client installation is unverified.

- Renamed from mena-payments to mena-payops before first public release.

- Skill structured for the Agent Skills open standard; validator execution was not verified in the supplied evidence.
- One folder per AI tool in `vendors/`: Claude.ai, Claude Code, ChatGPT, Codex, Gemini, Gemini CLI, OpenCode, GitHub Copilot, skills CLI, Antigravity.
- Windows invocation guidance (`py -3`) and console-safe output; Windows execution was not tested in the supplied evidence.
- Release bundle tooling includes SHA256SUMS; reproducibility was not verified in the supplied evidence.
- Hardened after an independent review: refunds are tracked as child operations by their own id, the reference ledger writes an outbox row in the same transaction as each state change, Fawry verification rejects missing fields and amounts that would change when rounded, and both verifiers return a clean error for unencodable text.
