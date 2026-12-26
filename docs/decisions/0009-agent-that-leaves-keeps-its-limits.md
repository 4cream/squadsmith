# 0009: An agent that leaves the team keeps its edit limits

- Status: Accepted
- Date: 2026-12-26

## Context

Squadsmith never deletes files, so Claude can still call an agent that left the team.

## Decision

An agent that leaves the team keeps its edit limits. The limit goes away only when its file does.

## Consequences

- A leftover agent cannot edit more than it could before.
- The guard can list agents that are not in the team. Do not clean those rules up while the agent file exists (`retired_rules` in [the script](../../skills/squadsmith/scripts/squadsmith.py)).
