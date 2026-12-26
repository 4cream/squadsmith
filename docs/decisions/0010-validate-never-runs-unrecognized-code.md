# 0010: `validate` never runs code it does not recognize

- Status: Accepted
- Date: 2026-12-26

## Context

`validate` is pre-approved in [SKILL.md](../../skills/squadsmith/SKILL.md), and a cloned project may contain a hostile hook or script.

## Decision

`validate` runs the guard only when the hook and the script are exactly what Squadsmith generates, and then it runs the skill's own copy with `python -I`.

## Consequences

- Validating a project from someone else does not run its code.
- A hand-edited or older guard is reported as a problem and not tested.
- Do not run the script inside the project: a planted `json.py` next to it would run otherwise.
- Do not drop `-I` (`validate_guard` and `probe_guard` in [the script](../../skills/squadsmith/scripts/squadsmith.py)).
