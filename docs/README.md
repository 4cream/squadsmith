# Documentation

What the code cannot tell you: where squadsmith stands, and why it is the way it is. To install and use it, see the [main README](../README.md).

## Current state

As of 2026-12-26:

- Working: v1.0.0 is [published on GitHub](https://github.com/4cream/squadsmith) (public, MIT). Both install methods in the main README were tested against it.
- CI: unit tests pass on Linux and Windows with Python 3.10 and 3.14, and on macOS with 3.14. No result yet for macOS with 3.10, which is waiting in GitHub's queue.
- In progress: nothing.
- Next:
  1. Confirm the macOS job with Python 3.10.
  2. Record a short demo for the main README.
  3. Add a plugin icon, needed only to submit to Anthropic's plugin directory.

## Documents

- [Architecture](architecture.md): the parts, the flow and how conflicts are found.

### Guides

- [Test a change](guides/testing.md): unit tests and real sessions.

### Decisions

- [0001: A script writes the files, not the model](decisions/0001-a-script-writes-the-files.md)
- [0002: A missing Python command does not block edits](decisions/0002-missing-python-does-not-block-edits.md)
- [0003: The edit guard is one hook in settings.json](decisions/0003-edit-guard-is-one-hook-in-settings.md)
- [0004: Project rules go in AGENTS.md](decisions/0004-project-rules-go-in-agents-md.md)
- [0005: The orchestrator is optional](decisions/0005-orchestrator-is-optional.md)
- [0006: The person never has to name an agent](decisions/0006-person-never-names-an-agent.md)
- [0007: A small team for this repository](decisions/0007-small-team-for-this-repository.md)
- [0008: Project notes are one optional file](decisions/0008-project-notes-are-one-optional-file.md) (superseded by 0011)
- [0009: An agent that leaves keeps its edit limits](decisions/0009-agent-that-leaves-keeps-its-limits.md)
- [0010: `validate` never runs unrecognized code](decisions/0010-validate-never-runs-unrecognized-code.md)
- [0011: A documenter agent writes the documentation](decisions/0011-documenter-agent-writes-documentation.md)
- [0012: Hand-edited files are kept](decisions/0012-hand-edited-files-are-kept.md)
- [0013: The skill does not ask which language to use](decisions/0013-the-skill-does-not-ask-about-language.md)
