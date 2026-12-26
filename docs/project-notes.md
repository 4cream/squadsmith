# Project notes

What the code cannot tell you: where the project stands and why it is the way it is. Keep this file under 100 lines. Correct or remove what is no longer true instead of adding to it.

## Current state

- Working: v1.0.0, tested on Windows with Python 3.14 and in real Claude Code sessions.
- In progress: first release on GitHub.
- Next: see CI pass on macOS and Linux, test a real install from GitHub, record a demo, add a plugin icon.

## Decisions

Newest first. One entry for each choice that someone could undo by accident.

### 2026-12-26: `validate` never runs code it does not recognize
Why: `validate` is pre-approved in `SKILL.md`, and a cloned project may contain a hostile hook or script. It runs the guard only when the hook and the script are exactly what Squadsmith generates, and then it runs the skill's own copy with `python -I`. A planted `json.py` next to the script would run otherwise.

### 2026-12-26: An agent that leaves the team keeps its edit limits
Why: Squadsmith never deletes files, so Claude can still call that agent. Its limit goes away only when its file does.

### 2026-12-26: Project notes are one optional file, read on demand
Why: a new session needs the state and the reasons, not the old conversation. The file is not imported in `CLAUDE.md`, because then every session would pay for it. It is one yes or no question, so the setup stays short.

### 2026-12-26: This repository uses a small team made by Squadsmith itself
Why: most of the code is in one script, so parallel agents would edit the same file. An implementer and a reviewer are enough.

### 2026-12-26: The person never has to name an agent
Why: without written rules, Claude did feature work itself in 2 of 2 real sessions. With the section in `CLAUDE.md` it delegated in 4 of 4, and still fixed typos directly in 2 of 2.

### 2026-12-26: The orchestrator is optional, but starts by itself when chosen
Why: it cannot edit, so even a typo needs another agent. That is too much for a small project. It also has no shell, so this skill has to run in a normal session (`claude --agent claude`).

### 2026-12-26: Project rules go in AGENTS.md, and CLAUDE.md imports it
Why: Codex, OpenCode and other tools read `AGENTS.md`. Rules about Claude Code agents stay in `CLAUDE.md`, inside our own markers. In this repository it is `.claude/CLAUDE.md`, because `claude plugin validate --strict` rejects one at the root of a plugin.

### 2026-12-26: The edit guard is one hook in settings.json
Why: Claude Code silently skips hooks in an agent file when only a parent folder was trusted. In `settings.json` they run, also in worktrees and with `claude -p`.

### 2026-12-26: A missing Python command does not block edits
Why: blocking would stop every edit for a teammate whose machine has `python3` but not `python`. Claude Code shows a "hook failed" notice instead. The README lists this limit.

### 2026-12-26: A script writes the files, not the model
Why: the same choices give the same files, conflicts are found with hashes, and all of it can be tested.
