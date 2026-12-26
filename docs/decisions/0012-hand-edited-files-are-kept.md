# 0012: A file edited by hand is kept while there is nothing new for it

- Status: Accepted
- Date: 2026-12-26

## Context

People are expected to adapt the agents, and being asked on every run would punish that.

## Decision

A file edited by hand is kept without asking while Squadsmith has nothing new for it. If the generated text did change, it is a conflict and the person decides.

## Consequences

- People can edit their agents and run Squadsmith again.
- The same applies to the Squadsmith section of `CLAUDE.md`.
- The guard script is the only exception: an edited one is always a conflict (`build_plan` in [the script](../../skills/squadsmith/scripts/squadsmith.py)).
- A conflict answered with `--keep` is asked once for each new version, not on every run: `apply` records the hash of the new generated text. This includes keeping an edited `CLAUDE.md` section that the config would remove.
- Do not record the hash of the file on disk for a kept file: it would look unedited and be overwritten later.
