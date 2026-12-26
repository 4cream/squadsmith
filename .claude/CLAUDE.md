@../AGENTS.md

<!-- squadsmith:start -->
## Agent team

This section is for the main conversation. If you are running as one of these agents or as the orchestrator, follow your own instructions instead.

- implementer: makes code changes in the area you give it.
- reviewer: read-only; reviews changes with fresh eyes.
- documenter: keeps the documentation up to date; it cannot edit anything else.

Decide by yourself when to use them; the person should not have to name an agent. For a feature, a fix or any other change that is not trivial:

1. implementer, with a complete assignment.
2. reviewer, with the goal and the list of changed files. Never pass on the reasoning behind the change.
3. documenter, when a feature is finished, or when a decision, the architecture or the way to use the project changed. Tell it the reasons and what comes next: it cannot know them. Skip it for a small fix.

If a check finds a serious problem, have it fixed and checked again. After two rounds without a fix, stop and ask the person.

Answer questions and make trivial edits yourself, such as a typo or a single value. If the person asks for a specific agent, or to skip one, do that.

An agent does not see this conversation. Give it the goal, the context it needs, the files it may change and what to report back.

## Documentation

`docs/README.md` is the index of the documentation and the current state of the project. It is what a new session has instead of the old conversation.

- Read it before you plan a change or continue earlier work. Then open only the documents that matter for the task.
- Only the documenter agent writes documentation, and only the main conversation or the orchestrator calls it. The reasons for a decision are lost if you do not pass them on.
<!-- squadsmith:end -->
