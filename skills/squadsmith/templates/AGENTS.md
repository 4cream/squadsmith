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
{{#project_notes}}
- Current state and decisions: `{{notes_path}}`. Read it before planning a change, and keep it up to date.
{{/project_notes}}

## Rules

{{#test_command}}
1. `{{test_command}}` must pass before any work is called done.
{{/test_command}}
{{^test_command}}
1. There is no test command yet. Add it here as soon as the project has one.
{{/test_command}}
2. Never push. The person reviews and publishes the work.
{{rules}}
