# 0002: A missing Python command does not block edits

- Status: Accepted
- Date: 2026-12-26

## Context

The edit guard runs with the Python command of the machine that generated it. A teammate's machine may have `python3` but not `python`. Blocking there would stop every edit.

## Decision

A missing Python command does not block edits. Claude Code shows a "hook failed" notice instead.

## Consequences

- A teammate can keep working.
- The edit limits do not apply on that machine. The [README](../../README.md) lists this limit.
- This covers only a hook that cannot start. [The guard](../../skills/squadsmith/templates/hooks/path_guard.py) itself blocks the edit when it fails, so do not loosen that.
- The notice is Claude Code behavior, so the unit tests do not cover it. It was seen in a real session.
