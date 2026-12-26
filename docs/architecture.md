# Architecture

Squadsmith is a skill that holds a conversation and a script that does the work ([why](decisions/0001-a-script-writes-the-files.md)). It uses only the Python standard library. It runs `git`, if present, to inspect the project.

## Parts

All in [`skills/squadsmith`](../skills/squadsmith). The repository is also a plugin and its own marketplace ([`.claude-plugin`](../.claude-plugin)).

| Part | Job |
|---|---|
| [`SKILL.md`](../skills/squadsmith/SKILL.md) | The conversation: detect, choose, preview, generate, verify, hand over. Pre-approves every command except `apply` |
| [`scripts/squadsmith.py`](../skills/squadsmith/scripts/squadsmith.py) | Commands `detect`, `plan`, `apply`, `validate`, `config-help`. Only `apply` writes to the project |
| [`scripts/detect.py`](../skills/squadsmith/scripts/detect.py) | Read-only guesses about stack, folders, test commands and git. Also finds the Python command for the hook |
| [`references/config.md`](../skills/squadsmith/references/config.md) | The config format. `config-help` prints it |
| [`templates/`](../skills/squadsmith/templates) | Agent files, `AGENTS.md`, the `CLAUDE.md` section, the docs index and the guard. Filled by `render` in the script |
| [`templates/hooks/path_guard.py`](../skills/squadsmith/templates/hooks/path_guard.py) | The edit guard, copied into the project |

The config is the only input to generation, apart from what is already in the project. The model builds it; `normalize_config` rejects unknown keys and unsafe values.

## The manifest

`.claude/squadsmith.json` in the target project holds:

- `config`: the choices, so a later run can start from them.
- `files`: for each file in `.claude/agents/` and `.claude/hooks/`, a hash of the text Squadsmith last generated for it. For a kept file this differs from what is on disk.
- `team_section`: the same for the Squadsmith section of `CLAUDE.md`.

Hashes ignore the difference between CRLF and LF line endings.

## The edit guard

One hook in `.claude/settings.json` runs before `Edit`, `Write` and `NotebookEdit` ([why there](decisions/0003-edit-guard-is-one-hook-in-settings.md)). Its arguments are `agent=path` rules for the tester, the documenter and custom agents with write access. The guard reads the calling agent from the hook input and blocks an edit outside that agent's paths. Agents without a rule, and the main session, are not limited. Shell commands are outside its reach.

The guard and its hook are installed only when there is at least one rule. Rules of agents that left the team [stay](decisions/0009-agent-that-leaves-keeps-its-limits.md), and so do those of a hand-edited agent that is now read-only in the config.

## Flow

1. **detect** prints a JSON description of the project, plus the saved config if there is one.
2. The skill agrees on a team with the person and builds the config.
3. **plan** works out every change (`build_plan`) and prints it. Nothing is written.
4. **apply** builds the plan again and writes nothing while a conflict has no `--overwrite` or `--keep`. It writes the guard and `settings.json` first, so that no agent exists without its limit, and the manifest last.
5. **validate** checks the agent files, the docs index, the `CLAUDE.md` section, the guard hook and the `git push` deny rule. A hand-edited agent file gets a note instead of being checked, except that an orchestrator, edited or not, is reported if it cannot call every agent of the team. It runs the guard against one allowed and one forbidden path for each limited agent, [only if it recognizes it](decisions/0010-validate-never-runs-unrecognized-code.md).

Each file is written to a temporary file and then moved into place. Existing line endings and byte order marks are kept, and a path that leads outside the project is refused.

## How conflicts are found

For agent files and the guard, `build_plan` compares the file on disk, the new text and the hash in the manifest. The first matching row wins.

| Situation | Action |
|---|---|
| No file | `create` |
| Disk equals the new text | `unchanged` |
| Disk matches the recorded hash (not edited) | `update` |
| New text matches the recorded hash (edited, nothing new), not the guard | `keep` ([why](decisions/0012-hand-edited-files-are-kept.md)) |
| Anything else: edited and changed, or not made by Squadsmith | `conflict` |

A recorded file that is no longer generated is `stale`: it is reported, never deleted.

A conflict answered with `--keep` records the hash of the new generated text, so the person is asked once for each new version ([why](decisions/0012-hand-edited-files-are-kept.md)). This includes a hand-edited `CLAUDE.md` section that the config would now remove. The only exception is the guard script, which is asked on every run.

Files that belong to the person are handled differently:

| File | Rule |
|---|---|
| `AGENTS.md` | Created only if neither it nor a `CLAUDE.md` exists. Never changed |
| `CLAUDE.md` | Only the section between the `squadsmith:start` and `squadsmith:end` lines changes. A section edited by hand is kept or is a conflict, as above |
| Docs index (`docs/README.md`, or `README.md` in the first of `docs_paths`) | Created only if missing, with links to the Markdown files already in that folder. Never changed by the script ([why the folder is configurable](decisions/0011-documenter-agent-writes-documentation.md)) |
| `.claude/settings.json` | Merged: permissions, the guard hook, and if chosen the default agent and worktree base. The plan shows the changed lines |
| `.gitignore` | Missing lines are appended |

`CLAUDE.md` means the root file or `.claude/CLAUDE.md`: the one that has the section, or else the first that exists.
