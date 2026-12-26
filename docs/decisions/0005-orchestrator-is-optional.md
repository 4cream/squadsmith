# 0005: The orchestrator is optional, but starts by itself when chosen

- Status: Accepted
- Date: 2026-12-26

## Context

The orchestrator cannot edit, so even a typo needs another agent. That is too much for a small project.

## Decision

The orchestrator is optional. When it is chosen, sessions start as the orchestrator by default (`default_agent` in the [config](../../skills/squadsmith/references/config.md)).

## Consequences

- A small project can do small edits directly.
- The orchestrator has no shell, so the Squadsmith skill has to run in a normal session (`claude --agent claude`).
- Do not give the [orchestrator](../../skills/squadsmith/templates/agents/orchestrator.md) edit tools or a shell by accident.
