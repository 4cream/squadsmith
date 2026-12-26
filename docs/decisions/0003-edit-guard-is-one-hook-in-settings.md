# 0003: The edit guard is one hook in settings.json

- Status: Accepted
- Date: 2026-12-26

## Context

A hook can be declared in an agent file or in `settings.json`. Claude Code silently skips hooks in an agent file when only a parent folder was trusted.

## Decision

The edit guard is one hook in `.claude/settings.json`, with the limits of every agent as its arguments.

## Consequences

- The hook runs, also in worktrees and with `claude -p`.
- The [guard](../../skills/squadsmith/templates/hooks/path_guard.py) has to tell the agents apart itself.
- Do not move the hook into the agent files.
- When Claude Code runs or skips hooks is its own behavior, so the unit tests do not cover it. The skipping and the runs above were tested in real sessions.
