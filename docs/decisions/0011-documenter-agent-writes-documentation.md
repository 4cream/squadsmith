# 0011: A documenter agent writes the optional documentation

- Status: Accepted
- Date: 2026-12-26
- Supersedes: [0008](0008-project-notes-are-one-optional-file.md)

## Context

The maintainer has seen in other projects that one file grows without end as the project grows, and the 100-line limit on the notes file forced old decisions out.

## Decision

Optional documentation is written by a documenter agent, in several files behind one short index. It is still one yes or no question.

The documenter's folders are set with `docs_paths` (default: `docs` and `README.md`; the first entry is the folder that holds the index), because everyone may organize documentation in their own way. With fixed folders, the edit guard would block an agent that was told to follow a project's own layout.

## Consequences

- Old decisions no longer have to make room for new ones.
- The documentation rules are in the agent's own [instruction file](../../skills/squadsmith/templates/agents/documenter.md). That keeps them out of the main conversation, and whoever uses the agent can edit them.
- The agent is limited to `docs_paths`. It has no shell, so its limit cannot be bypassed. Do not give it one.
- A new index links the Markdown files already in the documentation folder (`render_docs_index` in [the script](../../skills/squadsmith/scripts/squadsmith.py)). An existing index is never changed by the script.
- It cannot know why something was decided, so the [`CLAUDE.md` section](../../skills/squadsmith/templates/claude_section.md) tells the caller to pass the reasons on. Do not remove that sentence.

## Evidence

From real Claude Code sessions, 2026-12-26:

- The documenter was called after 5 of 5 finished feature requests, and not for a typo.
- In 3 of 3 fresh sessions, Claude knew from the documentation why a rule existed and what came next.
- In 2 of 2 cases, a changed decision became a new file and the old one was marked as superseded.
