# 0001: A script writes the files, not the model

- Status: Accepted
- Date: 2026-12-26

## Context

A team is a set of files in the person's project. Either the model writes them or a script does.

## Decision

A [script](../../skills/squadsmith/scripts/squadsmith.py) generates and checks the files. The model only holds the conversation.

## Consequences

- The same choices give the same files.
- Conflicts are found with hashes.
- All of it can be tested.
- Do not let [SKILL.md](../../skills/squadsmith/SKILL.md) fall back to writing the files by hand.
