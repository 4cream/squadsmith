"""Look at a project and guess its stack, folders and test commands.

Read-only. The result is a starting point for a conversation, not a decision.
"""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

IGNORED = {
    "node_modules", "vendor", "dist", "build", "out", "target", "coverage", "venv", "env",
    "bin", "obj", "__pycache__",
}
TEST_FOLDERS = ("tests", "test", "spec", "__tests__", "e2e")
SOURCE_SUFFIXES = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".go", ".rs",
    ".java", ".kt", ".cs", ".rb", ".php", ".dart", ".swift", ".c", ".cpp", ".h",
}
COLOCATED_TEST = re.compile(r".+\.(test|spec)\.[cm]?[jt]sx?")
MAX_FILES = 4000


def read(path):
    try:
        return path.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return ""


def folders(root):
    try:
        entries = sorted(root.iterdir())
    except OSError:
        return []
    return [entry for entry in entries
            if entry.is_dir() and not entry.is_symlink()
            and not entry.name.startswith(".") and entry.name not in IGNORED]


def walk(root):
    """Yield up to MAX_FILES project files, skipping dependencies and hidden folders."""
    count = 0
    for current, names, files in os.walk(root):
        names[:] = sorted(n for n in names if n not in IGNORED and not n.startswith("."))
        for name in sorted(files):
            count += 1
            if count > MAX_FILES:
                return
            yield Path(current) / name


def python_stack(root):
    markers = ("pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "Pipfile")
    has_marker = any((root / name).is_file() for name in markers)
    if not has_marker and not any(root.glob("*/__init__.py")):
        return None
    declared = "".join(read(p) for p in [root / n for n in markers] + list(
        root.glob("requirements*.txt")))
    has_pytest = (root / "pytest.ini").is_file() or (root / "conftest.py").is_file() \
        or (root / "tests/conftest.py").is_file() or re.search(r"\bpytest\b", declared)
    has_tests = any((root / name).is_dir() for name in TEST_FOLDERS)
    command = "python -m pytest" if has_pytest else "python -m unittest" if has_tests else ""
    return "Python", command


def node_stack(root):
    if not (root / "package.json").is_file():
        return None
    try:
        package = json.loads(read(root / "package.json"))
    except ValueError:
        package = {}
    scripts = package.get("scripts") if isinstance(package, dict) else None
    script = scripts.get("test", "") if isinstance(scripts, dict) else ""
    manager = "npm"
    for lockfile, name in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"),
                           ("bun.lock", "bun"), ("bun.lockb", "bun")):
        if (root / lockfile).is_file():
            manager = name
    command = ""
    # npm init writes a placeholder script that always fails.
    if isinstance(script, str) and script and "no test specified" not in script:
        command = "bun run test" if manager == "bun" else f"{manager} test"
    language = "TypeScript" if (root / "tsconfig.json").is_file() else "JavaScript"
    return language, command


def marker_stack(root):
    gradle = "./gradlew test" if (root / "gradlew").is_file() else "gradle test"
    for pattern, language, command in (
        ("go.mod", "Go", "go test ./..."),
        ("Cargo.toml", "Rust", "cargo test"),
        ("pom.xml", "Java", "mvn test"),
        ("build.gradle*", "Java/Kotlin", gradle),
        ("*.sln*", "C#", "dotnet test"),
        ("*.csproj", "C#", "dotnet test"),
        ("pubspec.yaml", "Dart", "flutter test" if "flutter:" in read(
            root / "pubspec.yaml") else "dart test"),
        ("composer.json", "PHP", ""),
        ("Gemfile", "Ruby", "bundle exec rspec" if (root / "spec").is_dir() else ""),
    ):
        if any(path.is_file() for path in root.glob(pattern)):
            return language, command
    return None


def stacks(root):
    found = []
    nested = [child for name in ("apps", "packages", "services") for child in folders(root / name)]
    for folder in [root] + folders(root) + nested:
        for probe in (python_stack, node_stack, marker_stack):
            # A Python package is not a project of its own.
            if probe is python_stack and folder != root and not any(
                    (folder / name).is_file() for name in ("pyproject.toml", "requirements.txt")):
                continue
            result = probe(folder)
            if result:
                relative = folder.relative_to(root).as_posix()
                found.append({"path": relative, "language": result[0], "test_command": result[1]})
    return found


def code_paths(root):
    sources, tests = [], []
    for path in walk(root):
        relative = path.relative_to(root)
        folder_names = relative.parts[:-1]
        test_folder = next((i for i, n in enumerate(folder_names) if n in TEST_FOLDERS), None)
        if test_folder is not None:
            candidate = "/".join(folder_names[:test_folder + 1])
            if candidate not in tests:
                tests.append(candidate)
        elif COLOCATED_TEST.fullmatch(path.name):
            candidate = "*." + ".".join(path.name.rsplit(".", 2)[1:])
            if candidate not in tests:
                tests.append(candidate)
        elif path.suffix.lower() in SOURCE_SUFFIXES and folder_names:
            if folder_names[0] not in sources:
                sources.append(folder_names[0])
    return sources, tests


def find_command(name):
    """Full path of a command. Never one in the current folder, which Windows also searches."""
    found = shutil.which(name)
    if not found or os.path.dirname(os.path.abspath(found)) == os.getcwd():
        return None
    return found


def run_git(root, *args):
    git = find_command("git")
    if not git:
        return None
    try:
        result = subprocess.run([git, *args], cwd=root, capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.decode("utf-8", "replace").strip() if result.returncode == 0 else None


def git_state(root):
    top = run_git(root, "rev-parse", "--show-toplevel")
    return {
        "is_repository": top is not None,
        "is_root": top is not None and Path(top).resolve() == root,
        "has_commits": run_git(root, "rev-parse", "--verify", "HEAD") is not None,
    }


def find_python():
    """Name of a Python command that really runs (Windows ships a fake python3)."""
    names = ("python", "python3") if os.name == "nt" else ("python3", "python")
    for name in names:
        command = find_command(name)
        if not command:
            continue
        try:
            check = "import sys; sys.exit(sys.version_info < (3, 6))"
            result = subprocess.run([command, "-c", check], capture_output=True, timeout=10)
            if result.returncode == 0:
                return name
        except (OSError, subprocess.SubprocessError):
            continue
    return None


def detect(root):
    sources, tests = code_paths(root)
    agents = root / ".claude/agents"
    return {
        "project_name": root.name,
        "stacks": stacks(root),
        "source_paths": sources,
        "test_paths": tests,
        "git": git_state(root),
        "existing_agents": sorted(p.stem for p in agents.glob("*.md")) if agents.is_dir() else [],
        "instruction_files": [name for name in ("CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md")
                              if (root / name).is_file()],
    }
