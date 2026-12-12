# Changelog

All notable changes are listed here. Format follows Keep a Changelog; versions follow Semantic Versioning.

## [0.1.1] - 2026-12-08

- Updated installation documentation for the public repository.

## [0.1.0] - initial tag

Initial tagged version.

- Added generated Agent Plugins 1.0.0 root manifest and layout documentation.

- Renamed from mena-payments to mena-payops before first public release.

- Added Agent Skills layout. CI defines an Agent Skills validator job.
- One folder per AI tool in `vendors/`: Claude.ai, Claude Code, ChatGPT, Codex, Gemini, Gemini CLI, OpenCode, GitHub Copilot, skills CLI, Antigravity.
- Windows invocation guidance (`py -3`) and console-safe output.
- Added release bundle generation with SHA256SUMS.
- Hardened after an independent review: refunds are tracked as child operations by their own id, the reference ledger writes an outbox row in the same transaction as each state change, Fawry verification rejects missing fields and amounts that would change when rounded, and both verifiers return a clean error for unencodable text.
