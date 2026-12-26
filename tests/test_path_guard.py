import json
import os
import subprocess
import sys
import unittest

from tests.helpers import GUARD, ProjectTest


class PathGuardTest(ProjectTest):
    def guard(self, path, *rules, cwd=None, key="file_path", agent="tester"):
        payload = {"cwd": str(cwd or self.root), "tool_input": {key: str(path)}}
        if agent:
            payload["agent_type"] = agent
        return self.run_guard(json.dumps(payload), *(rules or ("tester=tests",)))

    def run_guard(self, payload, *rules):
        return subprocess.run(
            [sys.executable, str(GUARD), *rules], input=payload.encode("utf-8"),
            env=dict(os.environ, CLAUDE_PROJECT_DIR=str(self.root)), capture_output=True,
        ).returncode

    def test_inside_and_outside(self):
        self.assertEqual(self.guard(self.root / "tests/test_a.py"), 0)
        self.assertEqual(self.guard("tests/test_a.py"), 0)
        self.assertEqual(self.guard(self.root / "tests/ñandú.ipynb", key="notebook_path"), 0)
        self.assertEqual(self.guard(self.root / "app/core.py"), 2)
        self.assertEqual(self.guard(self.root / "tests/../app/core.py"), 2)
        self.assertEqual(self.guard(self.root / "tests_backup/a.py"), 2)
        self.assertEqual(self.guard(self.root.parent / "tests/a.py"), 2)

    def test_agent_worktrees_follow_the_same_rule(self):
        worktree = self.root / ".claude/worktrees/agent-1"
        self.assertEqual(self.guard(worktree / "tests/test_a.py"), 0)
        self.assertEqual(self.guard("tests/test_a.py", cwd=worktree), 0)
        self.assertEqual(self.guard(worktree / "app/core.py"), 2)
        self.assertEqual(self.guard(self.root / ".claude/worktrees/tests/x"), 2)

    def test_wildcards(self):
        self.assertEqual(self.guard("src/deep/cart.test.ts", "tester=*.test.ts"), 0)
        self.assertEqual(self.guard("src/cart.ts", "tester=*.test.ts"), 2)

    @unittest.skipUnless(os.name == "nt", "drives only exist on Windows")
    def test_another_drive_is_blocked(self):
        drive = "D:" if self.root.drive.upper() != "D:" else "E:"
        self.assertEqual(self.guard(drive + "/tests/a.py"), 2)

    def test_a_link_out_of_the_allowed_folder_is_blocked(self):
        (self.root / "app").mkdir()
        (self.root / "tests").mkdir()
        try:
            (self.root / "tests/link").symlink_to(self.root / "app", target_is_directory=True)
        except OSError:
            self.skipTest("this account cannot create symbolic links")
        self.assertEqual(self.guard("tests/link/core.py"), 2)

    def test_anything_unexpected_is_blocked(self):
        for payload in ("", "not json", "[]", '{"agent_type": "tester"}',
                        '{"agent_type": "tester", "tool_input": {}}'):
            with self.subTest(payload):
                self.assertEqual(self.run_guard(payload, "tester=tests"), 2)

    def test_only_listed_agents_are_limited(self):
        rules = ("tester=tests", "docs=docs", "docs=README.md")
        self.assertEqual(self.guard("app/core.py", *rules, agent=None), 0)
        self.assertEqual(self.guard("app/core.py", *rules, agent="implementer"), 0)
        self.assertEqual(self.guard("README.md", *rules, agent="docs"), 0)
        self.assertEqual(self.guard("tests/a.py", *rules, agent="docs"), 2)


if __name__ == "__main__":
    unittest.main()
