# Squadsmith

Set up a team of Claude Code subagents in any project, with one command.

`/squadsmith` looks at your project, recommends the smallest team that fits, shows you every file it wants to create, and writes nothing until you approve. Each agent gets only the tools its job needs.

After that, ask for what you need in plain words. Claude decides which agent does what.

## Install

In Claude Code:

```text
/plugin install squadsmith --marketplace 4cream/squadsmith
```

Or with the [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add 4cream/squadsmith
```

You need Python 3.10 or later, and a recent version of Claude Code. There is nothing else to install.

## Use

Open your project in Claude Code and run:

```text
/squadsmith
```

You can also say what you want: `/squadsmith small team, no orchestrator`. Run it again later to add or change agents.

Then start a new session and work as usual:

```text
Add a discount code to the checkout
```

## The team

| Agent | Job | Can edit | Default model |
|---|---|---|---|
| implementer | Makes one concrete change | Yes | Sonnet |
| tester | Writes and runs tests, reports bugs | Test files only | Haiku |
| reviewer | Reviews with fresh eyes | No | Sonnet |
| documenter (optional) | Keeps the state, decisions and guides up to date | Documentation only | Sonnet |
| orchestrator (optional) | Plans, delegates, checks | No | Opus |
| integrator (parallel work) | Merges worktree branches, tests each merge | Yes | Sonnet |
| your own roles | Whatever the project needs | Only the folders you name | Your choice |

Each agent is a plain text file in `.claude/agents/`. Change its instructions, model or color as you like: Squadsmith keeps your version, and asks only when it has something new for that file. To get the original back, delete the file and run `/squadsmith` again.

There are two ways to lead the team:

| | Main conversation (default) | Orchestrator |
|---|---|---|
| Who delegates | Claude, following a section in `CLAUDE.md` | A lead agent that cannot edit code |
| Small edits | Done directly | Always go through another agent |
| Good for | Most projects | Several areas, parallel work |

With an orchestrator, `claude` starts as the orchestrator. Use `claude --agent claude` for a normal session, for example to run `/squadsmith` again.

This is a team with an orchestrator and parallel work:

```mermaid
flowchart LR
    You --> O[orchestrator]
    O --> I1[implementer<br>worktree A]
    O --> I2[implementer<br>worktree B]
    I1 --> G[integrator]
    I2 --> G
    G --> T[tester]
    T --> R[reviewer]
    R --> O
```

## What it writes

```text
.claude/agents/*.md            the agents
.claude/hooks/path_guard.py    blocks edits outside an agent's folders
.claude/settings.json          merged with yours, never replaced
.claude/squadsmith.json        your choices, so you can change the team later
AGENTS.md                      project rules, only if you have no instructions yet
CLAUDE.md                      the Squadsmith section; a new one also imports AGENTS.md
docs/README.md                 with a documenter: index and current state
.gitignore                     missing lines are added
```

## Documentation that grows with the project

If you say yes to documentation, the documenter starts with one index and adds the rest only when there is something to write:

```text
docs/
  README.md        index and current state, always short
  decisions/       one file for each decision, with its reasons
  architecture.md  becomes a folder when it grows
  guides/          how to do one thing: set up, deploy...
  reference/       facts to look up: settings, API, data model
```

It follows known practices: [architecture decision records](https://adr.github.io/), [Diátaxis](https://diataxis.fr/) to keep guides, reference and explanations apart, and docs as code. If your project already has its own way, or uses another folder, it follows that instead: `docs_paths` in the [config](skills/squadsmith/references/config.md) sets where it may write, and a new index links the Markdown files already there.

## Design decisions

- **A script writes the files, not the model.** The same choices always give the same files, and the behavior can be tested.
- **Your edits are safe.** Squadsmith records a hash of each file it generates. If you changed one and it has a new version, it stops and asks. It never deletes files. An agent you take out of the team keeps its edit limits for as long as its file exists.
- **Limits are enforced, not suggested.** The tester's folder limit is a hook that runs before each edit. It lives in `settings.json` and not in the agent file, because Claude Code silently skips an agent file's hooks when you have only trusted a parent folder.
- **Your instructions stay yours.** In an existing `CLAUDE.md`, Squadsmith only touches the section between its own markers. Project rules live in `AGENTS.md`, which Codex, OpenCode and other tools also read. The agents themselves are for Claude Code.
- **The project remembers, not the chat.** A long conversation is sent again with every message, and a new one starts from zero. With a documenter, a new session reads a short index instead and opens only the documents it needs.
- **Parallel work has an owner.** Implementers work in separate git worktrees, and the integrator brings their branches together and tests after each merge.
- **Agents do not publish.** They are told not to push, and `git push` is denied in the project settings. So is reading `.env` and `.env.*` files, which includes `.env.example`.

## Limits

- Without an orchestrator, delegation is an instruction, so Claude can still decide to do something itself. Name an agent when you want to be sure.
- The edit guard covers Claude's edit tools. An agent with shell access could still change a file through a command. For a hard boundary, use Claude Code's [sandboxing](https://code.claude.com/docs/en/sandboxing).
- More agents do not mean fewer tokens. Each one starts from zero. The savings come from cheaper models for simple work and a clean main conversation, so start small.
- The hooks use the Python command found on the machine that generated them (`python` on Windows, `python3` elsewhere). On a machine without that command the edit limits do not apply, and Claude Code shows a "hook failed" notice. Running `/squadsmith` there fixes it.

## Development

```bash
python -m unittest discover -s tests
claude --plugin-dir .
```

## License

[MIT](LICENSE)
