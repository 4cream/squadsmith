# 0008: Project notes are one optional file, read on demand

- Status: Superseded by [0011](0011-documenter-agent-writes-documentation.md)
- Date: 2026-12-26

## Context

A new session needs the state and the reasons, not the old conversation.

## Decision

Project notes are one optional file, read on demand. The file is not imported in `CLAUDE.md`, because then every session would pay for it.

## Consequences

It is one yes or no question, so the setup stays short.
