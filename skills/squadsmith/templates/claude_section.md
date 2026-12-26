<!-- squadsmith:start -->
{{#team_rules}}
## Agent team

This section is for the main conversation. If you are running as one of these agents or as the orchestrator, follow your own instructions instead.

{{roster}}

Decide by yourself when to use them; the person should not have to name an agent. For a feature, a fix or any other change that is not trivial:

{{flow}}

{{#checked}}
If a check finds a serious problem, have it fixed and checked again. After two rounds without a fix, stop and ask the person.

{{/checked}}
Answer questions and make trivial edits yourself, such as a typo or a single value. If the person asks for a specific agent, or to skip one, do that.

An agent does not see this conversation. Give it the goal, the context it needs, the files it may change and what to report back.
{{/team_rules}}
{{#separator}}

{{/separator}}
{{#documentation}}
## Documentation

`{{docs_index}}` is the index of the documentation and the current state of the project. It is what a new session has instead of the old conversation.

- Read it before you plan a change or continue earlier work. Then open only the documents that matter for the task.
- Only the documenter agent writes documentation, and only the main conversation or the orchestrator calls it. The reasons for a decision are lost if you do not pass them on.
{{/documentation}}
<!-- squadsmith:end -->
