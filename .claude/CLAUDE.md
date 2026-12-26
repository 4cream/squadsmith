@../AGENTS.md

<!-- squadsmith:start -->
## Agent team

This section is for the main conversation. If you are running as one of these agents or as the orchestrator, follow your own instructions instead.

- implementer: makes code changes in the area you give it.
- reviewer: read-only; reviews changes with fresh eyes.

Decide by yourself when to use them; the person should not have to name an agent. For a feature, a fix or any other change that is not trivial:

1. implementer, with a complete assignment.
2. reviewer, with the goal and the list of changed files. Never pass on the reasoning behind the change.

If a check finds a serious problem, have it fixed and checked again. After two rounds without a fix, stop and ask the person.

Answer questions and make trivial edits yourself, such as a typo or a single value. If the person asks for a specific agent, or to skip one, do that.

An agent does not see this conversation. Give it the goal, the context it needs, the files it may change and what to report back.

## Project notes

`docs/project-notes.md` holds the current state and the decisions behind the project. It is what a new session has instead of the old conversation.

- Read it before you plan a change or continue earlier work.
- When a piece of work is finished or a decision is made, the main conversation has it updated, in a few lines. The other agents only read it, unless that update is their assignment.
<!-- squadsmith:end -->
