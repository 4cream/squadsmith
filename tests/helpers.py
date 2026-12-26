import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "skills/squadsmith/scripts"
SCRIPT = SCRIPTS / "squadsmith.py"
GUARD = REPO / "skills/squadsmith/templates/hooks/path_guard.py"
sys.path.insert(0, str(SCRIPTS))


def config(**changes):
    base = {
        "project_name": "demo",
        "language": "Python",
        "source_paths": ["app"],
        "test_paths": ["tests"],
        "test_command": "python -m unittest",
        "agents": ["implementer", "tester", "reviewer"],
    }
    base.update(changes)
    return base


class ProjectTest(unittest.TestCase):
    """Gives each test an empty project folder. The name has a space on purpose."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="squad smith ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "project"
        self.root.mkdir()

    def write(self, path, content=""):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content.encode("utf-8"))
        return target

    def read(self, path):
        return (self.root / path).read_text(encoding="utf-8")

    def cli(self, command, *args, settings=None):
        extra = ["--config", "-"] if settings is not None else []
        result = subprocess.run(
            [sys.executable, str(SCRIPT), command, "--root", str(self.root), *extra, *args],
            input=json.dumps(settings or {}).encode("utf-8"), capture_output=True, timeout=60,
        )
        result.out = result.stdout.decode("utf-8")
        result.err = result.stderr.decode("utf-8")
        return result

    def apply(self, *args, **changes):
        result = self.cli("apply", *args, settings=config(**changes))
        self.assertEqual(result.returncode, 0, result.err)
        return result

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file()}
