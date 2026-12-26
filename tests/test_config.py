import unittest

from tests.helpers import config
import squadsmith


class ConfigTest(unittest.TestCase):
    def rejected(self, message, **changes):
        with self.assertRaisesRegex(squadsmith.SquadsmithError, message):
            squadsmith.normalize_config(config(**changes))

    def custom(self, **changes):
        agent = {"name": "docs", "description": "Writes docs.", "role": "Write docs."}
        agent.update(changes)
        return [agent]

    def test_valid_config_is_stable(self):
        once = squadsmith.normalize_config(config(custom_agents=self.custom()))
        self.assertEqual(squadsmith.normalize_config(once), once)

    def test_defaults_for_who_leads(self):
        plain = squadsmith.normalize_config(config())
        self.assertTrue(plain["team_rules"])
        self.assertNotIn("default_agent", plain)
        with_lead = squadsmith.normalize_config(dict(plain, orchestrator=True))
        self.assertTrue(with_lead["default_agent"])
        by_hand = squadsmith.normalize_config(config(orchestrator=True, default_agent=False))
        self.assertFalse(by_hand["default_agent"])

    def test_paths_that_leave_the_project_are_rejected(self):
        for path in ("../other", "/etc", "C:/Windows", "tests/../../x", 'a"b', "$(id)"):
            with self.subTest(path):
                self.rejected("simple path", test_paths=[path])

    def test_write_paths_that_cover_everything_are_rejected(self):
        for path in ("*", "**", ".", "./", "**/*", "*.*"):
            with self.subTest(path):
                self.rejected("test_paths", test_paths=[path])

    def test_windows_separators_are_accepted(self):
        result = squadsmith.normalize_config(config(test_paths=[".\\src\\tests\\"]))
        self.assertEqual(result["test_paths"], ["src/tests"])

    def test_bad_values_are_rejected(self):
        self.rejected("unknown keys", colour="red")
        self.rejected("true or false", parallel="yes")
        self.rejected("single line", project_name="a\nb")
        self.rejected("not available", agents=["wizard"])
        self.rejected("at least one agent", agents=[])
        self.rejected("needs test_paths", test_paths=[])
        self.rejected("needs the implementer", agents=["reviewer"], parallel=True)
        self.rejected("needs the orchestrator", default_agent=True)
        self.rejected("cannot edit", agents=["tester", "reviewer"], orchestrator=True)
        self.rejected("valid model", models={"tester": "haiku\ntools: Bash"})

    def test_documentation_folder(self):
        self.assertEqual(squadsmith.normalize_config(config(documentation=True))["docs_paths"],
                         ["docs", "README.md"])
        self.rejected("needs documentation", docs_paths=["doc"])
        for path in ("README.md", "*.md"):
            self.rejected("must start with", documentation=True, docs_paths=[path, "docs"])
        self.rejected("edits everywhere", documentation=True, docs_paths=["docs", "*.*"])

    def test_bad_custom_agents_are_rejected(self):
        self.rejected("lowercase", custom_agents=self.custom(name="../evil"))
        self.rejected("reserved", custom_agents=self.custom(name="tester"))
        self.rejected("access must be", custom_agents=self.custom(access=[]))
        self.rejected("needs write_paths", custom_agents=self.custom(access="write"))
        self.rejected("needs access", custom_agents=self.custom(write_paths=["docs"]))
        self.rejected("unique", custom_agents=self.custom() + self.custom())


if __name__ == "__main__":
    unittest.main()
