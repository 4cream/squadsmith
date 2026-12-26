# Config reference

A JSON object. Unknown keys are rejected.

| Key | Type | Notes |
|---|---|---|
| `project_name` | text, required | |
| `language` | text, required | Stack in a few words, for example `TypeScript, Next.js` |
| `project_description` | text | One sentence |
| `source_paths` | list | Application folders. Used as guidance |
| `test_paths` | list | Required with the tester, which can edit only here |
| `test_command` | text | Leave empty if there is none. It is pre-approved in the project settings, so confirm it |
| `rules` | list | Project rules for a new AGENTS.md |
| `reply_language` | text | Language of the agents' reports. Default: `English` |
| `agents` | list | Any of `implementer`, `tester`, `reviewer` |
| `orchestrator` | true/false | Adds the lead agent |
| `default_agent` | true/false | Every session in the project starts as the orchestrator. Default: `true` with an orchestrator |
| `team_rules` | true/false | Adds a section to CLAUDE.md that tells the main conversation when to use each agent. Default: `true` |
| `project_notes` | true/false | Creates `docs/project-notes.md`, for the current state and the decisions, and tells Claude to read it and keep it up to date. An existing file is never changed. Default: `false` |
| `parallel` | true/false | Isolates implementers in worktrees and adds the integrator |
| `custom_agents` | list | See below |
| `models` | object | Overrides by agent, for example `{"tester": "sonnet"}` |

## Paths

Paths are relative to the project. A plain path covers a file or folder and everything in it. A path with `*` or `?` is matched against the whole relative path, and `*` also matches `/`. For tests stored next to the code, use `*.test.ts` or `*.test.*`.

## Custom agents

| Key | Notes |
|---|---|
| `name` | Lowercase letters, digits and hyphens |
| `description` | When to use it, and when not to. Claude uses this to delegate |
| `role` | What it does, in one line |
| `access` | `read` (default), `run` (adds the shell) or `write` (adds editing) |
| `write_paths` | Required with `write`. Enforced by the edit guard |
| `instructions` | List of extra rules |
| `model` | Default: `sonnet` |

`run` includes the shell, and a shell can change files. Use `read` for anything that must not.

## Example

```json
{
  "project_name": "shop",
  "project_description": "Online store for handmade furniture.",
  "language": "TypeScript, Next.js",
  "source_paths": ["app", "lib"],
  "test_paths": ["tests", "*.test.ts"],
  "test_command": "npm test",
  "rules": ["Store money in cents, never as a float."],
  "agents": ["implementer", "tester", "reviewer"],
  "orchestrator": true,
  "parallel": false,
  "custom_agents": [
    {
      "name": "docs-writer",
      "description": "Updates the documentation after a feature is finished. Not for code.",
      "role": "Keep the documentation accurate and short.",
      "access": "write",
      "write_paths": ["docs", "README.md"]
    }
  ]
}
```
