# squadsmith

A Claude Code skill and plugin that sets up a team of subagents in any project. A script generates and checks every file; the model only holds the conversation.

## Stack

- Python 3.10+ (standard library only), Markdown
- Application code: `skills/squadsmith`
- Tests: `tests`
- Current state and decisions: `docs/project-notes.md`. Read it before planning a change, and keep it up to date.

## Rules

1. `python -m unittest discover -s tests` must pass before any work is called done.
2. Never push. The person reviews and publishes the work.
3. Write everything in the repository in English.
4. No dependencies. The script must run on Windows, macOS and Linux.
5. Never overwrite or delete a file of the person without an explicit yes. Every new kind of write needs a test for that.
6. A change in behavior needs a test, and an update of `README.md`, `SKILL.md` and `references/config.md` if they describe it.
7. Unit tests cannot show whether agents follow a prompt. After changing a template or `SKILL.md`, try it in a real Claude Code session in a scratch project outside this repository.
8. Keep `SKILL.md` short. Ask the person four questions at most.
9. Do not edit the files in `.claude/agents` or the Squadsmith section of `CLAUDE.md` by hand. Change the templates and run the script again.
