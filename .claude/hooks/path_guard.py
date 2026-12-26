"""PreToolUse hook: limit the files that some agents may edit.

Usage: path_guard.py <agent>=<path> [<agent>=<path> ...]

Agents that are not listed, and the main session, are not limited. A path
without wildcards is a file or folder relative to the project root. A path with
* or ? is matched against the whole relative path, and * also matches "/", so
"*.test.js" covers every folder.

This runs from settings.json and not from the agent file, because Claude Code
skips the hooks of an agent file when only a parent folder has been trusted.

Exit code 2 blocks the edit. If the script itself fails, it blocks the edit too.
Shell commands are outside its reach.
"""

import fnmatch
import json
import os
import sys

WORKTREES = (".claude", "worktrees")


def relative_parts(target, root):
    """Path of target inside root (or inside one of its agent worktrees)."""
    target = os.path.normcase(os.path.realpath(target))
    root = os.path.normcase(os.path.realpath(root))
    # relpath raises ValueError when the paths are on different drives.
    parts = os.path.relpath(target, root).split(os.sep)
    if len(parts) > 3 and tuple(parts[:2]) == WORKTREES:
        parts = parts[3:]
    return parts


def is_allowed(parts, allowed_paths):
    if os.pardir in parts or parts == [os.curdir]:
        return False
    path = "/".join(parts)
    for allowed in allowed_paths:
        allowed = os.path.normcase(allowed).replace(os.sep, "/").rstrip("/")
        if "*" in allowed or "?" in allowed:
            if fnmatch.fnmatchcase(path, allowed):
                return True
        elif path == allowed or path.startswith(allowed + "/"):
            return True
    return False


def main(rules):
    data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    agent = data.get("agent_type")
    rules = [rule.split("=", 1) for rule in rules]
    allowed_paths = [path for name, path in rules if name == agent]
    if not allowed_paths:
        return 0
    tool_input = data["tool_input"]
    target = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not target:
        raise ValueError("the tool call has no file path")
    root = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    target = os.path.join(data.get("cwd") or root, target)
    if is_allowed(relative_parts(target, root), allowed_paths):
        return 0
    print(
        "Blocked: " + agent + " may only edit " + ", ".join(allowed_paths) + ". "
        "Tried to edit " + target + ". Report the problem instead of fixing it here.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    try:
        code = main(sys.argv[1:])
    except Exception as error:
        print("Blocked: path guard failed: {}".format(error), file=sys.stderr)
        code = 2
    sys.exit(code)
