#!/usr/bin/env python3
"""Generate and validate a Claude Code agent team. Standard library only.

    squadsmith.py detect   --root DIR
    squadsmith.py plan     --root DIR --config JSON|FILE|-
    squadsmith.py apply    --root DIR --config JSON|FILE|- [--overwrite P] [--keep P]
    squadsmith.py validate --root DIR
    squadsmith.py config-help

Only "apply" writes to the project. Run config-help for the config.
"""

import argparse
import difflib
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # Keep the installed skill folder clean.

import detect as detection  # noqa: E402

SKILL = Path(__file__).resolve().parent.parent
TEMPLATES = SKILL / "templates"
MANIFEST = ".claude/squadsmith.json"
SETTINGS = ".claude/settings.json"
GUARD = ".claude/hooks/path_guard.py"
MAX_DOCUMENTS = 60
INSTRUCTIONS = ("CLAUDE.md", ".claude/CLAUDE.md")
DOCS_PATHS = ["docs", "README.md"]
MANIFEST_VERSION = 1

BUILT_IN = {
    "implementer": {
        "model": "sonnet",
        "description": "Implements a specific code change in the area it is given. Use it "
        "proactively for any change that is not trivial, once it is clear what has to change and "
        "where. Do not use it to review.",
        "summary": "makes code changes in the area you give it.",
    },
    "tester": {
        "model": "haiku",
        "description": "Writes and runs tests for the behavior it is asked about. Use it "
        "proactively after a change in behavior, or to reproduce a bug. It only edits test files "
        "and reports bugs instead of fixing them.",
        "summary": "writes and runs tests; it only edits test files.",
    },
    "reviewer": {
        "model": "sonnet",
        "description": "Independent, read-only code reviewer. Use it proactively after a change "
        "to look for bugs before the work is accepted. Returns a verdict and findings by "
        "severity.",
        "summary": "read-only; reviews changes with fresh eyes.",
    },
    "integrator": {
        "model": "sonnet",
        "description": "Merges finished worktree branches into the current branch and runs the "
        "tests after each merge. Use it for a preflight before parallel work and to integrate "
        "the results. It never pushes.",
        "summary": "merges finished worktree branches and tests each merge; it never pushes.",
    },
    "documenter": {
        "model": "sonnet",
        "description": "Keeps the project documentation up to date: the index, the current state, "
        "the decisions and the guides. Use it proactively when a feature is finished, or when a "
        "decision, the architecture or the way to use the project changed. Always tell it the "
        "reasons. It cannot edit code.",
        "summary": "keeps the documentation up to date; it cannot edit anything else.",
    },
}
ORCHESTRATOR = {
    "model": "opus",
    "description": "Team lead, for the main conversation only. It plans, delegates to the other "
    "agents and checks the result. It does not write code. Never call it as a subagent.",
}
SELECTABLE = ("implementer", "tester", "reviewer")
RESERVED = set(BUILT_IN) | {
    "orchestrator", "explore", "plan", "general-purpose", "claude", "fork",
    "con", "prn", "aux", "nul",
}
ACCESS = {
    "read": "Read, Grep, Glob",
    "run": "Read, Grep, Glob, Bash",
    "write": "Read, Grep, Glob, Edit, Write, Bash",
}
CONFIG_KEYS = {
    "project_name", "project_description", "language", "source_paths", "test_paths",
    "test_command", "rules", "reply_language", "orchestrator", "default_agent", "parallel",
    "team_rules", "documentation", "docs_paths", "agents", "custom_agents", "models",
}
CUSTOM_KEYS = {
    "name", "description", "role", "access", "write_paths", "instructions", "model",
}

NAME = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")
MODEL = re.compile(r"[a-z0-9][a-z0-9.\-\[\]]*")
SAFE_PATH = re.compile(r"[\w.\-/ *?@+]+")
GUARD_ARGUMENT = "${CLAUDE_PROJECT_DIR}/" + GUARD
GUARD_RULE = re.compile(NAME.pattern + "=" + SAFE_PATH.pattern)
SHELL_SYNTAX = re.compile(r"[;&|<>$`()*]")
TEAM_MARKER = re.compile(r"^<!-- squadsmith:(start|end) -->$", re.M)
TEAM_SECTION = re.compile(
    r"^<!-- squadsmith:start -->\n.*?^<!-- squadsmith:end -->(?:\n|\Z)", re.M | re.S
)


class SquadsmithError(Exception):
    """A problem the person can fix. Shown without a traceback."""


# --- Configuration ---------------------------------------------------------


def text(config, key, default="", required=False):
    value = config.get(key, default)
    if value is None:
        value = default
    if not isinstance(value, str):
        raise SquadsmithError(f"{key} must be text")
    value = value.strip()
    if required and not value:
        raise SquadsmithError(f"{key} is required")
    if "\n" in value or "\r" in value:
        raise SquadsmithError(f"{key} must be a single line")
    if "{{" in value:
        raise SquadsmithError(f"{key} cannot contain '{{{{'")
    return value


def text_list(config, key):
    values = config.get(key) or []
    if not isinstance(values, list):
        raise SquadsmithError(f"{key} must be a list")
    return [text({key: value}, key, required=True) for value in values]


def flag(config, key, default=False):
    value = config.get(key, default)
    if not isinstance(value, bool):
        raise SquadsmithError(f"{key} must be true or false")
    return value


def path_list(config, key, writable=False):
    paths = []
    for value in text_list(config, key):
        path = value.replace("\\", "/")
        while path.startswith("./"):
            path = path[2:]
        path = path.rstrip("/") if path.strip("/") else path
        if not SAFE_PATH.fullmatch(path) or path.startswith("/") or ".." in path.split("/"):
            raise SquadsmithError(f"{key}: '{value}' must be a simple path inside the project")
        if writable and not path.strip("*?./ "):
            raise SquadsmithError(f"{key}: '{value}' would allow edits everywhere")
        if path not in paths:
            paths.append(path)
    return paths


def model_name(value, where):
    if not isinstance(value, str) or not MODEL.fullmatch(value):
        raise SquadsmithError(f"{where}: '{value}' is not a valid model name")
    return value


def reject_unknown(config, known, where):
    if not isinstance(config, dict):
        raise SquadsmithError(f"{where} must be a JSON object")
    unknown = sorted(set(config) - known)
    if unknown:
        raise SquadsmithError(f"{where}: unknown keys: {', '.join(unknown)}")


def normalize_custom_agent(raw):
    reject_unknown(raw, CUSTOM_KEYS, "custom_agents")
    name = text(raw, "name", required=True)
    if not NAME.fullmatch(name):
        raise SquadsmithError(f"custom agent '{name}': use lowercase letters, digits and hyphens")
    if name in RESERVED:
        raise SquadsmithError(f"custom agent '{name}': that name is reserved")
    access = raw.get("access", "read")
    if not isinstance(access, str) or access not in ACCESS:
        raise SquadsmithError(f"custom agent '{name}': access must be read, run or write")
    write_paths = path_list(raw, "write_paths", writable=True)
    if access == "write" and not write_paths:
        raise SquadsmithError(f"custom agent '{name}': write access needs write_paths")
    if access != "write" and write_paths:
        raise SquadsmithError(f"custom agent '{name}': write_paths needs access 'write'")
    return {
        "name": name,
        "description": text(raw, "description", required=True),
        "role": text(raw, "role", required=True),
        "access": access,
        "write_paths": write_paths,
        "instructions": text_list(raw, "instructions"),
        "model": model_name(raw.get("model", "sonnet"), name),
    }


def normalize_config(raw):
    reject_unknown(raw, CONFIG_KEYS, "config")
    config = {
        "project_name": text(raw, "project_name", required=True),
        "project_description": text(raw, "project_description"),
        "language": text(raw, "language", required=True),
        "source_paths": path_list(raw, "source_paths"),
        "test_paths": path_list(raw, "test_paths", writable=True),
        "test_command": text(raw, "test_command"),
        "rules": text_list(raw, "rules"),
        "reply_language": text(raw, "reply_language", "English", required=True),
        "orchestrator": flag(raw, "orchestrator"),
        "parallel": flag(raw, "parallel"),
        "team_rules": flag(raw, "team_rules", default=True),
        "documentation": flag(raw, "documentation"),
    }
    if config["documentation"]:
        config["docs_paths"] = path_list(raw, "docs_paths", writable=True) or list(DOCS_PATHS)
        if re.search(r"[*?]|\.\w+$", config["docs_paths"][0]):
            raise SquadsmithError("docs_paths must start with the documentation folder")
    elif raw.get("docs_paths"):
        raise SquadsmithError("docs_paths needs documentation")
    # Saved only next to the orchestrator, so adding one later still gets the default.
    if config["orchestrator"]:
        config["default_agent"] = flag(raw, "default_agent", default=True)
    elif flag(raw, "default_agent"):
        raise SquadsmithError("default_agent needs the orchestrator")
    if "`" in config["test_command"]:
        raise SquadsmithError("test_command cannot contain backticks")
    chosen = text_list(raw, "agents")
    unknown = [name for name in chosen if name not in SELECTABLE]
    if unknown:
        raise SquadsmithError(
            f"agents: {', '.join(unknown)} not available; use {', '.join(SELECTABLE)} "
            "or custom_agents"
        )
    config["agents"] = [name for name in SELECTABLE if name in chosen]
    custom = raw.get("custom_agents") or []
    if not isinstance(custom, list):
        raise SquadsmithError("custom_agents must be a list")
    config["custom_agents"] = [normalize_custom_agent(agent) for agent in custom]
    names = [agent["name"] for agent in config["custom_agents"]]
    if len(names) != len(set(names)):
        raise SquadsmithError("custom_agents: names must be unique")
    if not config["agents"] and not names and not config["documentation"]:
        raise SquadsmithError("choose at least one agent")
    if "tester" in config["agents"] and not config["test_paths"]:
        raise SquadsmithError("the tester needs test_paths")
    can_edit = "implementer" in chosen or any(a["access"] == "write" for a in
                                              config["custom_agents"])
    if config["orchestrator"] and not can_edit:
        raise SquadsmithError("the orchestrator cannot edit, so the team needs the implementer "
                              "or a custom agent with access 'write'")
    if config["parallel"] and "implementer" not in config["agents"]:
        raise SquadsmithError("parallel work needs the implementer")
    models = raw.get("models") or {}
    reject_unknown(models, set(BUILT_IN) | {"orchestrator"}, "models")
    config["models"] = {name: model_name(value, "models") for name, value in models.items()}
    return config


# --- Rendering -------------------------------------------------------------

SECTION = re.compile(r"^\{\{([#^])(\w+)\}\}\n(.*?)^\{\{/\2\}\}\n", re.M | re.S)
LONE_PLACEHOLDER = re.compile(r"^\{\{(\w+)\}\}\n", re.M)
PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


def render(template, values):
    """Fill a template: {{x}}, {{#x}}if set{{/x}} and {{^x}}if not set{{/x}}.

    Sections can hold other sections with a different name.
    """
    source = (TEMPLATES / template).read_text(encoding="utf-8")
    while SECTION.search(source):
        source = SECTION.sub(
            lambda m: m.group(3) if bool(values[m.group(2)]) == (m.group(1) == "#") else "",
            source,
        )
    source = LONE_PLACEHOLDER.sub(lambda m: m.group(0) if values[m.group(1)] else "", source)
    return PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), source)


def quoted(value):
    """A JSON string is also a valid YAML string."""
    return json.dumps(value, ensure_ascii=False)


def guard_rules(config):
    """The edit limits as path guard arguments: agent=path."""
    limits = [("tester", config["test_paths"])] if "tester" in config["agents"] else []
    if config["documentation"]:
        limits.append(("documenter", config["docs_paths"]))
    limits += [(agent["name"], agent["write_paths"]) for agent in config["custom_agents"]]
    return [f"{name}={path}" for name, paths in limits for path in paths]


def is_guard_hook(hook):
    """True only for a hook that Squadsmith generated, never for one the person wrote."""
    args = hook.get("args") if isinstance(hook, dict) else None
    return (isinstance(args, list) and len(args) > 1 and args[0] == GUARD_ARGUMENT
            and all(isinstance(rule, str) and GUARD_RULE.fullmatch(rule) for rule in args[1:]))


def find_guards(settings):
    """All our hooks in the settings, as (entry, hook)."""
    hooks = settings.get("hooks")
    entries = hooks.get("PreToolUse") if isinstance(hooks, dict) else None
    return [(entry, hook)
            for entry in (entries if isinstance(entries, list) else [])
            if isinstance(entry, dict) and isinstance(entry.get("hooks"), list)
            for hook in entry["hooks"] if is_guard_hook(hook)]


def guard_hook(rules, python):
    return {
        "matcher": "Edit|Write|NotebookEdit",
        "hooks": [{
            "type": "command",
            "command": python,
            "args": [GUARD_ARGUMENT] + rules,
            "timeout": 10,
        }],
    }


def team_flow(config):
    """The usual steps of a change. The lead is the orchestrator or the main conversation."""
    agents = config["agents"]
    steps = []
    if config["parallel"]:
        steps += [
            "integrator, preflight only. Worktrees start from the last commit: if there is "
            "uncommitted work, ask the person to commit it first.",
            "One implementer per independent area, at the same time, each with a complete "
            "assignment. Use a single implementer when the areas depend on each other.",
            "integrator, with the branches the implementers reported.",
        ]
    elif "implementer" in agents:
        steps.append("implementer, with a complete assignment.")
    elif not config["orchestrator"]:
        steps.append("Make the change yourself.")
    if "tester" in agents:
        steps.append("tester, to cover the edges of the requested behavior.")
    if config["custom_agents"]:
        steps.append("The specialists above, only when the task needs what they do.")
    if "reviewer" in agents:
        steps.append("reviewer, with the goal and the list of changed files. Never pass on the "
                     "reasoning behind the change.")
    if config["documentation"]:
        steps.append("documenter, when a feature is finished, or when a decision, the "
                     "architecture or the way to use the project changed. Tell it the reasons and "
                     "what comes next: it cannot know them. Skip it for a small fix.")
    return "\n".join(f"{number}. {step}" for number, step in enumerate(steps, 1))


def team_names(config):
    names = list(config["agents"])
    if config["parallel"]:
        names.insert(names.index("implementer") + 1, "integrator")
    if config["documentation"]:
        names.append("documenter")
    return names + [agent["name"] for agent in config["custom_agents"]]


def docs_index(config):
    return config["docs_paths"][0] + "/README.md" if config["documentation"] else ""


def render_docs_index(root, config):
    """The first index, with a link to each document that is already there."""
    folder = root / config["docs_paths"][0]
    found = sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*.md")
                   if path.is_file() and "node_modules" not in path.parts)
    return render("docs_index.md", {
        "project_name": config["project_name"],
        "documents": "\n".join(f"- [{name}](<{name}>)" for name in found[:MAX_DOCUMENTS]),
    })


def team_roster(config):
    lines = [f"- {name}: {BUILT_IN[name]['summary']}"
             for name in team_names(config) if name in BUILT_IN]
    lines += [f"- {agent['name']}: {agent['description']}" for agent in config["custom_agents"]]
    return "\n".join(lines)


def render_files(config, rules):
    """Files owned by Squadsmith: {relative path: content}. The rules are the edit limits."""
    def joined(paths):
        return ", ".join(f"`{path}`" for path in paths)

    base = {
        key: config[key]
        for key in ("project_name", "test_command", "reply_language", "parallel")
    }
    base["source_paths"] = joined(config["source_paths"])
    base["test_paths"] = joined(config["test_paths"])
    base["docs_paths"] = joined(config.get("docs_paths", []))
    base["docs"] = config.get("docs_paths", [""])[0]
    files = {}

    for name in team_names(config):
        if name not in BUILT_IN:
            continue
        values = dict(
            base,
            description=quoted(BUILT_IN[name]["description"]),
            model=config["models"].get(name, BUILT_IN[name]["model"]),
        )
        files[f".claude/agents/{name}.md"] = render(f"agents/{name}.md", values)

    for agent in config["custom_agents"]:
        files[f".claude/agents/{agent['name']}.md"] = render("agents/custom.md", dict(
            base,
            name=agent["name"],
            description=quoted(agent["description"]),
            tools=ACCESS[agent["access"]],
            model=agent["model"],
            role=agent["role"],
            write_paths=joined(agent["write_paths"]),
            read_only=agent["access"] == "read",
            instructions="\n".join(f"- {line}" for line in agent["instructions"]),
        ))

    if config["orchestrator"]:
        files[".claude/agents/orchestrator.md"] = render("agents/orchestrator.md", dict(
            base,
            description=quoted(ORCHESTRATOR["description"]),
            model=config["models"].get("orchestrator", ORCHESTRATOR["model"]),
            agent_names=", ".join(team_names(config)),
            roster=team_roster(config),
            flow=team_flow(config),
        ))

    if rules:
        files[GUARD] = (TEMPLATES / "hooks/path_guard.py").read_text(encoding="utf-8")
    return files


def render_instructions(config):
    rules = "\n".join(f"{number}. {rule}" for number, rule in enumerate(config["rules"], 3))
    return render("AGENTS.md", {
        "project_name": config["project_name"],
        "project_description": config["project_description"],
        "language": config["language"],
        "source_paths": ", ".join(f"`{path}`" for path in config["source_paths"]),
        "test_paths": ", ".join(f"`{path}`" for path in config["test_paths"]),
        "test_command": config["test_command"],
        "rules": rules,
        "documentation": config["documentation"],
        "docs_index": docs_index(config),
        "docs": config.get("docs_paths", [""])[0],
    })


def render_claude_section(config):
    """Our section of CLAUDE.md: when to use each agent, and how to use the documentation."""
    if not config["team_rules"] and not config["documentation"]:
        return ""
    return render("claude_section.md", {
        "team_rules": config["team_rules"],
        "documentation": config["documentation"],
        "separator": config["team_rules"] and config["documentation"],
        "docs_index": docs_index(config),
        "roster": team_roster(config),
        "flow": team_flow(config),
        "checked": "tester" in config["agents"] or "reviewer" in config["agents"],
    })


# --- Planning --------------------------------------------------------------


def read_text(path):
    try:
        return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    except UnicodeDecodeError:
        raise SquadsmithError(f"{path} is not UTF-8 text") from None


def fingerprint(content):
    return hashlib.sha256(content.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def read_json(path):
    try:
        data = json.loads(read_text(path))
    except ValueError as error:
        raise SquadsmithError(f"{path} is not valid JSON ({error}); fix it first") from None
    if not isinstance(data, dict):
        raise SquadsmithError(f"{path} must contain a JSON object")
    return data


def read_manifest(root):
    path = root / MANIFEST
    if not path.exists():
        return {"version": MANIFEST_VERSION, "config": None, "files": {}}
    manifest = read_json(path)
    if manifest.get("version") != MANIFEST_VERSION:
        raise SquadsmithError(f"{MANIFEST} was written by another version of Squadsmith")
    if not isinstance(manifest.get("files"), dict):
        raise SquadsmithError(f"{MANIFEST} is damaged: 'files' is missing")
    manifest.setdefault("config", None)
    return manifest


def check_target(root, relative):
    """Refuse to write through a link that leaves the project."""
    target = root / relative
    if not target.resolve().is_relative_to(root):
        raise SquadsmithError(f"{relative} points outside the project; not touching it")
    for folder in target.relative_to(root).parents:
        if (root / folder).exists() and not (root / folder).is_dir():
            raise SquadsmithError(f"{folder.as_posix()} is a file, so {relative} cannot be made")
    if target.exists() and not target.is_file():
        raise SquadsmithError(f"{relative} exists and is not a file")
    return target


def retired_rules(root, config, settings, recorded):
    """Old limits to keep, because the agent's file is still there and may still allow edits.

    That is an agent that left the team, or one edited by hand that is now read-only in the config.
    """
    team = team_names(config)
    limited = {rule.split("=", 1)[0] for rule in guard_rules(config)}
    kept = []
    for _, hook in find_guards(settings):
        for rule in hook["args"][1:]:
            name = rule.split("=", 1)[0]
            path = f".claude/agents/{name}.md"
            if name in limited or rule in kept or not (root / path).is_file():
                continue
            if name not in team or fingerprint(read_text(root / path)) != recorded.get(path):
                kept.append(rule)
    return kept


def merge_settings(current, config, previous, rules, python, warnings):
    settings = json.loads(json.dumps(current))
    permissions = settings.setdefault("permissions", {})
    if not isinstance(permissions, dict):
        raise SquadsmithError(f"{SETTINGS}: 'permissions' must be an object")

    allow = []
    command = config["test_command"]
    if command and SHELL_SYNTAX.search(command):
        warnings.append("The test command uses shell syntax, so it was not pre-approved. "
                        "Claude Code will ask before running it.")
    elif command:
        allow.append(f"Bash({command} *)")
    old_command = previous.get("test_command")
    old_rule = f"Bash({old_command} *)"
    if old_command and old_rule not in allow and old_rule in (permissions.get("allow") or []):
        permissions["allow"].remove(old_rule)
    deny = ["Bash(git push *)", "Read(./.env)", "Read(./.env.*)"]
    for key, additions in (("allow", allow), ("deny", deny)):
        if not additions:
            continue
        present = permissions.setdefault(key, [])
        if not isinstance(present, list):
            raise SquadsmithError(f"{SETTINGS}: 'permissions.{key}' must be a list")
        present.extend(rule for rule in additions if rule not in present)

    hooks = settings.setdefault("hooks", {})
    entries = hooks.setdefault("PreToolUse", []) if isinstance(hooks, dict) else None
    if not isinstance(entries, list):
        raise SquadsmithError(f"{SETTINGS}: 'hooks.PreToolUse' must be a list")
    for entry, hook in find_guards(settings):
        entry["hooks"].remove(hook)  # Other hooks in the same entry belong to the person.
        if not entry["hooks"]:
            entries.remove(entry)
    if rules:
        entries.append(guard_hook(rules, python))
    if not entries:
        del hooks["PreToolUse"]
    if not hooks:
        del settings["hooks"]

    if config.get("default_agent"):
        if settings.setdefault("agent", "orchestrator") != "orchestrator":
            warnings.append(f"{SETTINGS} already starts with agent '{settings['agent']}'. "
                            "It was kept.")
    elif settings.get("agent") == "orchestrator" and previous.get("default_agent"):
        del settings["agent"]
    elif settings.get("agent") == "orchestrator" and not config["orchestrator"]:
        warnings.append(f"{SETTINGS} still starts with the orchestrator, which is not in this "
                        "team. Remove its 'agent' line.")
    if config["parallel"]:
        worktree = settings.setdefault("worktree", {})
        if not isinstance(worktree, dict):
            raise SquadsmithError(f"{SETTINGS}: 'worktree' must be an object")
        if worktree.setdefault("baseRef", "head") != "head":
            warnings.append(f"{SETTINGS} sets worktree.baseRef to '{worktree['baseRef']}'. It was "
                            "kept, so worktrees will not include unpushed commits.")
    return settings


def find_team_section(path, content):
    """Return the Squadsmith section of an instructions file, or None."""
    markers = TEAM_MARKER.findall(content)
    if not markers:
        return None
    if markers != ["start", "end"]:
        raise SquadsmithError(f"{path}: the squadsmith:start and squadsmith:end lines do not "
                              "match; fix or remove them first")
    return TEAM_SECTION.search(content).group(0).rstrip("\n") + "\n"


def instructions_file(root):
    """The CLAUDE.md to use: the one with our section, or else the first that exists."""
    existing = [name for name in INSTRUCTIONS if (root / name).is_file()]
    marked = [name for name in existing if TEAM_MARKER.search(read_text(root / name))]
    return (marked or existing or [INSTRUCTIONS[0]])[0]


def plan_instructions(root, config, recorded, add):
    """Plan AGENTS.md and CLAUDE.md. In an existing file only our own section changes."""
    path = instructions_file(root)
    target = root / path
    has_agents = (root / "AGENTS.md").exists()
    if has_agents:
        add("AGENTS.md", "keep", note="your project instructions are never changed")
    elif not target.exists():
        check_target(root, "AGENTS.md")
        add("AGENTS.md", "create", render_instructions(config))

    section = render_claude_section(config)
    if not target.exists():
        if section or not has_agents:
            check_target(root, path)
            content = "@AGENTS.md\n" + (f"\n{section}" if section else "")
            add(path, "create", content, section=section)
        return

    current = read_text(target)
    found = find_team_section(path, current)
    if (found or "") == section:
        add(path, "keep", note="your project instructions are never changed", section=section)
        return
    if found and fingerprint(section) == recorded:
        add(path, "keep", note="you edited the Squadsmith section, and there is nothing new to add")
        return
    if target.is_symlink():
        raise SquadsmithError(f"{path} is a link. Replace it with a file that contains "
                              "'@AGENTS.md', or set team_rules and documentation to false")
    check_target(root, path)
    if found:
        before, after = TEAM_SECTION.split(current)
        merged = before + section + after if section else before.rstrip("\n") + "\n" + after
    else:
        merged = f"{current.rstrip(chr(10))}\n\n{section}" if current.strip() else section
    if found and fingerprint(found) != recorded:
        add(path, "conflict", merged, "its Squadsmith section was edited by hand; only that "
            "section would be replaced", section=section)
    else:
        add(path, "merge", merged, "only the Squadsmith section", section=section)


def merge_gitignore(current, config):
    wanted = [".claude/settings.local.json"]
    if config["parallel"]:
        wanted.append(".claude/worktrees/")
    present = {line.strip().lstrip("/") for line in current.splitlines()}
    missing = [line for line in wanted if line not in present]
    if not missing:
        return current
    separator = "" if not current or current.endswith("\n") else "\n"
    return current + separator + "\n".join(missing) + "\n"


def dump_json(data):
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def build_plan(root, config, python):
    """Work out every change without writing. Returns (items, warnings)."""
    manifest = read_manifest(root)
    warnings = []
    items = []

    def add(path, action, content=None, note="", section=None):
        items.append({"path": path, "action": action, "content": content, "note": note,
                      "section": section})

    settings_target = check_target(root, SETTINGS)
    settings = read_json(settings_target) if settings_target.exists() else {}
    rules = guard_rules(config) + retired_rules(root, config, settings, manifest["files"])
    files = render_files(config, rules)
    recorded = dict(manifest["files"])
    for path, content in sorted(files.items()):
        target = check_target(root, path)
        if not target.exists():
            add(path, "create", content)
            continue
        current = read_text(target)
        if current == content:
            add(path, "unchanged", content)
        elif recorded.get(path) == fingerprint(current):
            add(path, "update", content)
        elif path != GUARD and recorded.get(path) == fingerprint(content):
            add(path, "keep", content, "edited by you, and nothing new to add")
        elif path in recorded:
            add(path, "conflict", content, "edited by hand since it was generated")
        else:
            add(path, "conflict", content, "already exists and was not made by Squadsmith")

    for path in sorted(set(recorded) - set(files)):
        # The manifest is a project file: only look at paths inside the project.
        if check_target(root, path).exists():
            add(path, "stale", note="no longer in the team, but Claude can still use it; delete "
                "it yourself if unused")
        else:
            del recorded[path]

    recorded_section = manifest.get("team_section")
    plan_instructions(root, config, recorded_section, add)
    if config["documentation"]:
        index = docs_index(config)
        if check_target(root, index).exists():
            add(index, "keep", note="your documentation is never changed by this script")
        else:
            add(index, "create", render_docs_index(root, config))

    merged = merge_settings(settings, config, manifest["config"] or {}, rules, python, warnings)
    action = ("create" if not settings_target.exists()
              else "unchanged" if merged == settings else "merge")
    add(SETTINGS, action, dump_json(merged))
    items[-1]["changes"] = [
        line for line in difflib.unified_diff(
            dump_json(settings).splitlines(), dump_json(merged).splitlines(), lineterm="", n=0)
        if not line.startswith(("---", "+++", "@@"))  # No context: it may hold secrets.
    ]

    target = check_target(root, ".gitignore")
    current = read_text(target) if target.exists() else ""
    merged = merge_gitignore(current, config)
    action = "unchanged" if merged == current else "merge" if target.exists() else "create"
    add(".gitignore", action, merged)

    check_target(root, MANIFEST)
    manifest = {"version": MANIFEST_VERSION, "config": config, "files": recorded,
                "team_section": recorded_section}

    if config["parallel"]:
        git = detection.git_state(root)
        if not git["has_commits"]:
            warnings.append("Parallel work needs a git repository with at least one commit.")
        elif not git["is_root"]:
            warnings.append("This folder is not the root of its git repository. Worktrees are "
                            "created at the root, so run Squadsmith there instead.")
    if not config["test_command"]:
        warnings.append("There is no test command, so agents cannot prove their changes work.")
    return items, warnings, manifest


def print_plan(items, warnings):
    for action in ("create", "update", "merge", "conflict", "keep", "stale", "unchanged"):
        for item in items:
            if item["action"] == action:
                note = f"  ({item['note']})" if item["note"] else ""
                print(f"{action.upper():<10}{item['path']}{note}")
    for item in items:
        if item["section"] and item["action"] != "keep":
            print(f"\nSquadsmith section for {item['path']}:\n\n{item['section']}")
        if item.get("changes"):
            print(f"\nChanges in {item['path']}:\n\n" + "\n".join(item["changes"]) + "\n")
    for warning in warnings:
        print(f"WARNING   {warning}")


def write_file(root, relative, content):
    target = check_target(root, relative).resolve()  # A link inside the project stays a link.
    target.parent.mkdir(parents=True, exist_ok=True)
    data = content.encode("utf-8")
    exists = target.exists()
    if exists:
        # Keep the line endings and the byte order mark the file had.
        current = target.read_bytes()
        if current.count(b"\r\n") * 2 > current.count(b"\n"):
            data = data.replace(b"\n", b"\r\n")
        if current.startswith(b"\xef\xbb\xbf"):
            data = b"\xef\xbb\xbf" + data
    temporary = target.with_name(f"{target.name}.{secrets.token_hex(8)}.tmp")
    try:
        with open(temporary, "xb") as file:  # Never follows or replaces an existing file.
            file.write(data)
        if exists:
            shutil.copymode(target, temporary)
        os.replace(temporary, target)
    finally:
        temporary.unlink(missing_ok=True)


def apply_plan(root, items, manifest, overwrite, keep):
    conflicts = {item["path"] for item in items if item["action"] == "conflict"}
    kept = {item["path"] for item in items if item["action"] == "keep"}
    unknown = sorted((overwrite - conflicts) | (keep - conflicts - kept))
    if unknown:
        raise SquadsmithError(f"not a conflict: {', '.join(unknown)}")
    if overwrite & keep:
        raise SquadsmithError("the same file cannot be both overwritten and kept")
    unresolved = sorted(conflicts - overwrite - keep)
    if unresolved:
        raise SquadsmithError(
            "nothing was written. Decide what to do with: " + ", ".join(unresolved)
            + ". Use --overwrite PATH or --keep PATH for each one."
        )
    changing = [item["path"] for item in items
                if item["action"] in ("create", "update", "merge") or item["path"] in overwrite]
    for path in changing + [MANIFEST]:
        target = check_target(root, path)
        if target.exists() and not os.access(target, os.W_OK):
            raise SquadsmithError(f"nothing was written. {path} is read-only")
    written = []
    generated = (".claude/agents/", ".claude/hooks/")
    # The limits go first, so an agent never exists without its guard if a later write fails.
    first = (GUARD, SETTINGS)
    for item in sorted(items, key=lambda item: first.index(item["path"])
                       if item["path"] in first else len(first)):
        path, action = item["path"], item["action"]
        if path in changing:
            write_file(root, path, item["content"])
            written.append(path)
        # Also for a kept file: the person has seen this version, so it is not asked again.
        if path.startswith(generated) and action != "stale":
            manifest["files"][path] = fingerprint(item["content"])
        if item["section"] is not None:
            manifest["team_section"] = fingerprint(item["section"])
    write_file(root, MANIFEST, dump_json(manifest))
    return written


# --- Validation ------------------------------------------------------------


def frontmatter(content):
    match = re.match(r"---\n(.*?)\n---\n(.+)", content, re.S)
    return dict(re.findall(r"^(\w+):[ ]*(.*)$", match.group(1), re.M)) if match else None


def probe_guard(root, command, agent, rules, relative):
    payload = {"cwd": str(root), "agent_type": agent,
               "tool_input": {"file_path": str(root / relative)}}
    return subprocess.run(
        [command, "-I", str(TEMPLATES / "hooks/path_guard.py"), *rules],
        input=json.dumps(payload).encode("utf-8"),
        env=dict(os.environ, CLAUDE_PROJECT_DIR=str(root)), capture_output=True, timeout=20,
    ).returncode


def validate_guard(root, config, settings):
    """Run the installed guard against one allowed and one forbidden path per agent.

    The project may come from someone else and this command is pre-approved, so nothing runs
    unless both the hook and the script are the ones Squadsmith generates. Even then it runs
    the identical copy in this skill, because Python also imports modules next to a script.
    """
    expected = guard_rules(config)
    guards = find_guards(settings)
    if not expected and not guards:
        return []
    if settings.get("disableAllHooks"):
        return [f"{SETTINGS}: disableAllHooks turns the edit guard off"]
    if len(guards) != 1:
        return [f"{SETTINGS}: the edit guard is missing or was changed"]
    entry, hook = guards[0]
    rules = hook["args"][1:]
    name = hook.get("command")
    if name not in ("python", "python3") or entry != dict(
            guard_hook(rules, name), hooks=entry["hooks"]) or hook != guard_hook(
            rules, name)["hooks"][0]:
        return [f"{SETTINGS}: the edit guard is missing or was changed"]
    limited = {rule.split("=", 1)[0] for rule in expected}
    if [rule for rule in rules if rule.split("=", 1)[0] in limited] != expected:
        return [f"{SETTINGS}: the edit guard does not match the team"]
    script = root / GUARD
    if not script.is_file() or read_text(script) != read_text(TEMPLATES / "hooks/path_guard.py"):
        return [f"{GUARD}: missing, or not the current Squadsmith guard; it was not run"]
    command = detection.find_command(name)
    if not command:
        return [f"{SETTINGS}: the edit guard needs the command '{name}', which is not here"]
    problems = []
    for agent, path in dict(reversed([rule.split("=", 1) for rule in rules])).items():
        if "*" in path or "?" in path:
            inside = path.replace("*", "probe").replace("?", "x")
        else:
            inside = path + "/squadsmith-probe"
        try:
            if probe_guard(root, command, agent, rules, inside) != 0:
                problems.append(f"{agent}: the guard blocks its own allowed path ({path})")
            if probe_guard(root, command, agent, rules, "0/0") != 2:
                problems.append(f"{agent}: the guard does not block edits outside its paths")
        except (OSError, subprocess.SubprocessError) as error:
            problems.append(f"{agent}: the guard cannot run ({error})")
    return problems


def validate_project(root):
    """Return (problems, notes) about the generated files."""
    manifest = read_manifest(root)
    if not manifest["config"]:
        raise SquadsmithError(f"{MANIFEST} not found; generate a team first")
    config = normalize_config(manifest["config"])
    problems, notes = [], []
    expected = team_names(config) + (["orchestrator"] if config["orchestrator"] else [])

    for name in expected:
        path = f".claude/agents/{name}.md"
        target = root / path
        if not target.is_file():
            problems.append(f"{path}: missing")
            continue
        content = read_text(target)
        if name == "orchestrator":
            listed = re.search(r"^tools:.*?\bAgent\(([^)]*)\)", content, re.M)
            names = {n.strip() for n in listed.group(1).split(",")} if listed else set()
            missing = sorted(set(team_names(config)) - names)
            if missing:
                problems.append(f"{path}: cannot call {', '.join(missing)}")
        if fingerprint(content) != manifest["files"].get(path):
            notes.append(f"{path}: written or edited by the person, so it was not checked")
            continue
        fields = frontmatter(content)
        if not fields:
            problems.append(f"{path}: the frontmatter is missing or broken")
            continue
        for field in ("name", "description", "tools", "model"):
            if not fields.get(field):
                problems.append(f"{path}: '{field}' is missing")
        if fields.get("name") != name:
            problems.append(f"{path}: the name should be '{name}'")
        if PLACEHOLDER.search(content):
            problems.append(f"{path}: has an unfilled placeholder")

    if config["documentation"] and not (root / docs_index(config)).is_file():
        problems.append(f"{docs_index(config)}: missing")
    if config["team_rules"] or config["documentation"]:
        path = instructions_file(root)
        content = read_text(root / path) if (root / path).is_file() else ""
        if not find_team_section(path, content):
            problems.append(f"{path}: the Squadsmith section is missing")

    settings = root / SETTINGS
    if not settings.is_file():
        problems.append(f"{SETTINGS}: missing")
    else:
        settings = read_json(settings)
        problems += validate_guard(root, config, settings)
        permissions = settings.get("permissions")
        deny = permissions.get("deny") if isinstance(permissions, dict) else None
        if not isinstance(deny, list) or "Bash(git push *)" not in deny:
            problems.append(f"{SETTINGS}: git push is not denied")
    return problems, notes


# --- Command line ----------------------------------------------------------


def project_root(value):
    root = Path(value).resolve()
    if not root.is_dir():
        raise SquadsmithError(f"{root} is not a folder")
    if root in (Path.home().resolve(), root.parent):
        raise SquadsmithError(f"{root} is not a project folder")
    return root


def load_config(source):
    try:
        if not source.lstrip().startswith("{"):
            raw = sys.stdin.buffer.read() if source == "-" else Path(source).read_bytes()
            source = raw.decode("utf-8-sig")
        return normalize_config(json.loads(source))
    except OSError as error:
        raise SquadsmithError(f"cannot read the config: {error}") from None
    except ValueError as error:
        raise SquadsmithError(f"the config is not valid JSON: {error}") from None


def parse_args(argv):
    parser = argparse.ArgumentParser(prog="squadsmith", description="Claude Code agent teams.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, summary in (
        ("detect", "describe the project as JSON"),
        ("plan", "preview the changes without writing"),
        ("apply", "write the files"),
        ("validate", "check a generated team"),
    ):
        command = commands.add_parser(name, help=summary)
        command.add_argument("--root", default=".", help="project folder")
        if name in ("plan", "apply"):
            command.add_argument("--config", required=True,
                                 help="JSON text, a JSON file, or - for stdin")
        if name == "apply":
            command.add_argument("--overwrite", action="append", default=[], metavar="PATH")
            command.add_argument("--keep", action="append", default=[], metavar="PATH")
    commands.add_parser("config-help", help="explain the config")
    return parser.parse_args(argv)


def posix(paths):
    return {path.replace("\\", "/") for path in paths}


def run(args):
    if args.command == "config-help":
        print((SKILL / "references/config.md").read_text(encoding="utf-8"), end="")
        return 0
    root = project_root(args.root)
    if args.command == "detect":
        report = detection.detect(root)
        manifest = read_manifest(root)
        report["squadsmith_config"] = manifest["config"]
        print(dump_json(report), end="")
        return 0
    if args.command == "validate":
        problems, notes = validate_project(root)
        for note in notes:
            print(f"NOTE      {note}")
        for problem in problems:
            print(f"PROBLEM   {problem}")
        if not problems:
            print("OK        the team is valid")
        return 1 if problems else 0

    config = load_config(args.config)
    python = detection.find_python()
    if not python:
        raise SquadsmithError("no working 'python3' or 'python' command found for the hooks")
    items, warnings, manifest = build_plan(root, config, python)
    if args.command == "plan":
        print_plan(items, warnings)
        return 0
    written = apply_plan(root, items, manifest, posix(args.overwrite), posix(args.keep))
    for path in written:
        print(f"WROTE     {path}")
    if not written:
        print("Nothing to change.")
    for warning in warnings:
        print(f"WARNING   {warning}")
    return 0


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        return run(parse_args(argv))
    except (SquadsmithError, OSError, RuntimeError) as error:  # RuntimeError: a looping link.
        print(f"ERROR     {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
