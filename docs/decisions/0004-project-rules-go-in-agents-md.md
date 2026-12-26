# 0004: Project rules go in AGENTS.md, and CLAUDE.md imports it

- Status: Accepted
- Date: 2026-12-26

## Context

Codex, OpenCode and other tools read `AGENTS.md`. Rules about Claude Code agents mean nothing to them.

## Decision

Project rules go in `AGENTS.md`, and `CLAUDE.md` imports it. Rules about Claude Code agents stay in `CLAUDE.md`, inside our own markers.

## Consequences

- Other tools get the project rules.
- In this repository the file is [`.claude/CLAUDE.md`](../../.claude/CLAUDE.md), because `claude plugin validate --strict` rejects one at the root of a plugin. Do not move it to the root.
- Unconfirmed: that Codex and OpenCode read `AGENTS.md` is what those projects state. We have not tested it.
