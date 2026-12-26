# How to test a change

There are two kinds of check. Unit tests cover the scripts. They cannot show whether agents follow a prompt, so a change to a template or to [`SKILL.md`](../../skills/squadsmith/SKILL.md) also needs a real session.

## Run the unit tests

You need Python 3.10 or later, and `git` on the path. From the repository root:

```bash
python -m unittest discover -s tests
```

Use `python3` where `python` is missing. All tests must pass before any work is done. Some tests skip when the system or account cannot do what they need, such as creating links. [CI](../../.github/workflows/ci.yml) is set up to run them on Linux, macOS and Windows with Python 3.10 and 3.14.

## Check agent behavior in a real session

Work in a scratch project **outside this repository**, so that this repository's own agents and instructions do not affect the result. In the commands below, `<repo>` is the full path of this repository.

1. Make an empty folder, run `git init` in it, and add a little code and a test. Commit if you are testing parallel work.
2. Start Claude Code there with the local plugin:

   ```bash
   claude --plugin-dir <repo>
   ```

3. Accept the trust dialog. Run `/squadsmith` and follow the conversation. This checks `SKILL.md`: at most four questions, a preview, approval before anything is written, and a `validate` that prints OK.
4. Start new sessions and ask for work in plain words, without naming an agent. For one request at a time, use:

   ```bash
   claude -p "Add a function that ..."
   ```

To test templates without the conversation, generate the team with the script and then do step 4. Write a config as described in the [config reference](../../skills/squadsmith/references/config.md):

```bash
python <repo>/skills/squadsmith/scripts/squadsmith.py apply --root <scratch> --config config.json
```

With `-p` nobody can answer permission prompts, so add `--permission-mode acceptEdits` to let the session edit. To see which agents ran, add `--output-format stream-json --verbose`.

## What to look for

| Ask for | Expected |
|---|---|
| A feature or a fix | The implementer makes it, then the other checking agents run |
| A typo | Fixed directly, without an agent |
| A finished feature, with a documenter | The documenter is called and is given the reasons |
| An edit outside an agent's folders | The guard blocks it |

A session can behave differently each time, so repeat a check before you trust it.
