import json
import subprocess
import unittest

from tests.helpers import ProjectTest
import detect


class DetectTest(ProjectTest):
    def stack(self):
        found = detect.detect(self.root)["stacks"]
        return [(s["path"], s["language"], s["test_command"]) for s in found]

    def package(self, script=None):
        self.write("package.json", json.dumps({"scripts": {"test": script}} if script else {}))

    def test_empty_project(self):
        report = detect.detect(self.root)
        self.assertEqual((report["stacks"], report["source_paths"], report["test_paths"]),
                         ([], [], []))

    def test_python_with_unittest_and_with_pytest(self):
        self.write("app/__init__.py")
        self.write("tests/test_app.py")
        self.assertEqual(self.stack(), [(".", "Python", "python -m unittest")])
        self.write("requirements-dev.txt", "pytest==9.0\n")
        self.assertEqual(self.stack(), [(".", "Python", "python -m pytest")])

    def test_node_package_managers(self):
        self.package("vitest run")
        self.assertEqual(self.stack(), [(".", "JavaScript", "npm test")])
        self.write("tsconfig.json", "{}")
        self.write("pnpm-lock.yaml")
        self.assertEqual(self.stack(), [(".", "TypeScript", "pnpm test")])

    def test_npm_placeholder_is_not_a_test_command(self):
        self.package('echo "Error: no test specified" && exit 1')
        self.assertEqual(self.stack(), [(".", "JavaScript", "")])

    def test_broken_package_json_does_not_crash(self):
        for content in ("{ nope", "[]", '{"scripts": {"test": 1}}'):
            self.write("package.json", content)
            self.assertEqual(self.stack(), [(".", "JavaScript", "")])

    def test_monorepo(self):
        self.write("apps/web/package.json", "{}")
        self.write("api/go.mod", "module api\n")
        self.assertEqual(self.stack(), [("api", "Go", "go test ./..."),
                                        ("apps/web", "JavaScript", "")])

    def test_folders_and_tests_next_to_the_code(self):
        self.write("src/cart.ts")
        self.write("src/cart.test.ts")
        self.write("e2e/buy.spec.ts")
        self.write("node_modules/lib/tests/x.js")
        report = detect.detect(self.root)
        self.assertEqual(report["source_paths"], ["src"])
        self.assertEqual(sorted(report["test_paths"]), ["*.test.ts", "e2e"])

    def test_git_state(self):
        self.assertFalse(detect.git_state(self.root)["is_repository"])
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.assertEqual(detect.git_state(self.root),
                         {"is_repository": True, "is_root": True, "has_commits": False})


if __name__ == "__main__":
    unittest.main()
