# {{project_name}}

{{#project_description}}
{{project_description}}

{{/project_description}}
## Stack

- {{language}}
{{#source_paths}}
- Application code: {{source_paths}}
{{/source_paths}}
{{#test_paths}}
- Tests: {{test_paths}}
{{/test_paths}}
{{#documentation}}
- Documentation: start at `{{docs_index}}`, which has the index and the current state. Read it before planning a change. One topic for each file, and one file in `{{docs}}/decisions/` for each important decision.
{{/documentation}}

## Rules

{{#test_command}}
1. `{{test_command}}` must pass before any work is called done.
{{/test_command}}
{{^test_command}}
1. There is no test command yet. Add it here as soon as the project has one.
{{/test_command}}
2. Never push. The person reviews and publishes the work.
{{rules}}
