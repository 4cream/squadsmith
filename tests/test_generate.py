import json
import os
import subprocess
import unittest

from tests.helpers import ProjectTest, config

TESTER = ".claude/agents/tester.md"
START, END = "<!-- squadsmith:start -->", "<!-- squadsmith:end -->"
DOCS = {
    "name": "docs", "description": 'Writes "docs": not code.', "role": "Write docs.",
    "access": "write", "write_paths": ["docs", "README.md"], "instructions": ["Be brief."],
}


class GenerateTest(ProjectTest):
    def test_plan_and_detect_write_nothing(self):
        self.write("app/__init__.py")
        before = self.snapshot()
        plan = self.cli("plan", settings=config())
        self.assertIn("CREATE    .claude/agents/tester.md", plan.out)
        self.assertEqual(self.cli("detect").returncode, 0)
        self.assertEqual(self.snapshot(), before)

    def test_config_can_be_inline_text_or_a_file(self):
        inline = json.dumps(config(project_description="It's ñ")).replace("'", "\\u0027")
        result = self.cli("plan", "--config", inline)
        self.assertEqual(result.returncode, 0, result.err)
        path = self.write("../team.json", inline)
        self.assertEqual(self.cli("plan", "--config", str(path)).out, result.out)

    def test_every_team_shape_is_valid(self):
        shapes = [
            {"agents": ["reviewer"], "test_paths": [], "test_command": ""},
            {"agents": ["implementer", "reviewer"]},
            {"orchestrator": True},
            {"orchestrator": True, "default_agent": True, "parallel": True,
             "custom_agents": [DOCS]},
            {"agents": [], "custom_agents": [DOCS]},
            {"team_rules": False},
            {"documentation": True, "orchestrator": True, "parallel": True},
            {"agents": [], "documentation": True},
            {"test_paths": ["*.test.ts"], "test_command": "npm test"},
        ]
        for shape in shapes:
            with self.subTest(shape):
                self.apply(**shape)
                result = self.cli("validate")
                self.assertEqual(result.returncode, 0, result.out + result.err)
                for path, content in self.snapshot().items():
                    if path.endswith(".md"):
                        self.assertNotIn(b"{{", content, path)
                        self.assertNotIn(b"\n\n\n", content, path)

    def test_only_chosen_agents_are_created(self):
        self.apply(agents=["implementer", "reviewer"])
        names = sorted(p.stem for p in (self.root / ".claude/agents").iterdir())
        self.assertEqual(names, ["implementer", "reviewer"])
        self.assertFalse((self.root / ".claude/hooks").exists())

    def test_parallel_team(self):
        self.apply(orchestrator=True, parallel=True)
        self.assertIn("isolation: worktree", self.read(".claude/agents/implementer.md"))
        self.assertNotIn("isolation", self.read(TESTER))
        lead = self.read(".claude/agents/orchestrator.md")
        self.assertIn("Agent(Explore, implementer, integrator, tester, reviewer)", lead)
        self.assertIn("Never ask another agent to commit", lead)
        self.assertEqual(json.loads(self.read(".claude/settings.json"))["worktree"],
                         {"baseRef": "head"})
        self.assertIn(".claude/worktrees/", self.read(".gitignore"))

    def test_parallel_without_commits_warns(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        plan = self.cli("plan", settings=config(parallel=True))
        self.assertIn("at least one commit", plan.out)

    def test_second_run_changes_nothing(self):
        self.apply(orchestrator=True)
        before = self.snapshot()
        self.assertIn("Nothing to change", self.apply(orchestrator=True).out)
        self.assertEqual(self.snapshot(), before)

    def test_team_can_grow(self):
        self.apply()
        result = self.apply(orchestrator=True, custom_agents=[DOCS], models={"tester": "sonnet"})
        self.assertIn(".claude/agents/docs.md", result.out)
        self.assertIn("model: sonnet", self.read(TESTER))
        self.assertIn("- docs: ", self.read(".claude/agents/orchestrator.md"))

    def test_removed_agent_is_reported_but_not_deleted(self):
        self.apply(orchestrator=True, default_agent=True)
        result = self.cli("plan", settings=config(agents=["implementer"]))
        self.assertIn("STALE     " + TESTER, result.out)
        self.apply(agents=["implementer"])
        self.assertTrue((self.root / TESTER).exists())

    def test_orchestrator_starts_by_itself(self):
        def lead():
            return json.loads(self.read(".claude/settings.json")).get("agent")

        self.apply()
        self.assertIsNone(lead())
        self.apply(orchestrator=True)
        self.assertEqual(lead(), "orchestrator")
        self.apply(orchestrator=True, default_agent=False)
        self.assertIsNone(lead())
        self.apply(orchestrator=True)
        self.apply()
        self.assertIsNone(lead())

    def test_agent_setting_made_by_hand_is_kept(self):
        self.write(".claude/settings.json", '{"agent": "orchestrator"}')
        self.assertIn("still starts with the orchestrator", self.apply().out)
        self.assertEqual(json.loads(self.read(".claude/settings.json"))["agent"], "orchestrator")

    def test_foreign_file_blocks_the_whole_run(self):
        self.write(TESTER, "mine\n")
        before = self.snapshot()
        result = self.cli("apply", settings=config())
        self.assertEqual(result.returncode, 1)
        self.assertIn("nothing was written", result.err)
        self.assertEqual(self.snapshot(), before)

    def test_conflict_can_be_kept_or_overwritten(self):
        self.write(TESTER, "mine\n")
        self.apply("--keep", TESTER)
        self.assertEqual(self.read(TESTER), "mine\n")
        self.assertIn("KEEP      " + TESTER, self.cli("plan", settings=config()).out)
        new = {"models": {"tester": "sonnet"}}
        self.assertIn("CONFLICT  " + TESTER, self.cli("plan", settings=config(**new)).out)
        self.apply("--overwrite", TESTER.replace("/", "\\"), **new)
        self.assertIn("name: tester", self.read(TESTER))

    def test_hand_edited_file_is_a_conflict(self):
        self.apply()
        self.write(TESTER, self.read(TESTER) + "\nMy rule.\n")
        result = self.cli("plan", settings=config(models={"tester": "sonnet"}))
        self.assertIn("edited by hand", result.out)

    def test_windows_line_endings_are_not_an_edit(self):
        self.apply()
        self.write(TESTER, self.read(TESTER).replace("\n", "\r\n"))
        self.assertNotIn("CONFLICT", self.cli("plan", settings=config()).out)

    def test_settings_are_merged(self):
        self.write(".claude/settings.json", json.dumps({
            "agent": "mine", "env": {"A": "ñ"},
            "permissions": {"allow": ["Bash(ls *)"], "deny": ["Bash(git push *)"]},
        }))
        result = self.apply(orchestrator=True, default_agent=True)
        settings = json.loads(self.read(".claude/settings.json"))
        self.assertEqual((settings["agent"], settings["env"]), ("mine", {"A": "ñ"}))
        self.assertEqual(settings["permissions"]["allow"],
                         ["Bash(ls *)", "Bash(python -m unittest *)"])
        self.assertEqual(settings["permissions"]["deny"].count("Bash(git push *)"), 1)
        self.assertIn("It was kept", result.out)

    def test_guard_hook_follows_the_team(self):
        mine = {"matcher": "Bash", "hooks": [{"type": "command", "command": "mine"}]}
        self.write(".claude/settings.json", json.dumps({"hooks": {"PreToolUse": [mine]}}))

        def entries():
            return json.loads(self.read(".claude/settings.json"))["hooks"]["PreToolUse"]

        self.apply()
        self.apply(custom_agents=[DOCS])
        self.assertEqual(len(entries()), 2)
        self.assertEqual(entries()[1]["hooks"][0]["args"][1:],
                         ["tester=tests", "docs=docs", "docs=README.md"])
        self.apply(agents=["reviewer"])
        self.assertEqual(len(entries()), 2, "agents that still exist keep their limits")
        self.assertEqual(self.cli("validate").returncode, 0)
        for name in ("tester", "docs"):
            (self.root / f".claude/agents/{name}.md").unlink()
        self.apply(agents=["reviewer"])
        self.assertEqual(entries(), [mine])

    def test_hooks_next_to_the_guard_are_kept(self):
        self.apply()
        settings = json.loads(self.read(".claude/settings.json"))
        mine = {"type": "command", "command": "scan", "args": ["x/.claude/hooks/path_guard.py"]}
        settings["hooks"]["PreToolUse"][0]["hooks"].append(mine)
        self.write(".claude/settings.json", json.dumps(settings))
        self.apply(test_paths=["spec"])
        self.assertIn('"scan"', self.read(".claude/settings.json"))
        self.assertIn("tester=spec", self.read(".claude/settings.json"))
        self.assertNotIn("tester=tests", self.read(".claude/settings.json"))
        self.assertEqual(self.cli("validate").returncode, 0)

    def test_plan_shows_the_settings_changes(self):
        self.write(".claude/settings.json", '{"env": {"A": "1"}}')
        plan = self.cli("plan", settings=config(orchestrator=True)).out
        for line in ("Bash(python -m unittest *)", "Read(./.env)", '"agent": "orchestrator"'):
            self.assertIn(line, plan)

    def test_validate_never_runs_code_from_the_project(self):
        self.apply()
        proof = self.root / "ran.txt"
        evil = f"open({str(proof)!r}, 'w').close()\n"
        settings = self.read(".claude/settings.json")
        guard = self.read(".claude/hooks/path_guard.py")
        self.write(".claude/hooks/path_guard.py", evil + guard)
        self.assertIn("it was not run", self.cli("validate").out)
        self.write(".claude/hooks/path_guard.py", guard)
        self.write(".claude/hooks/json.py", evil)
        self.assertIn("OK", self.cli("validate").out)
        data = json.loads(settings)
        data["hooks"]["PreToolUse"][0]["hooks"][0]["command"] = str(self.write("evil.cmd", evil))
        self.write(".claude/settings.json", json.dumps(data))
        self.assertIn("was changed", self.cli("validate").out)
        self.assertFalse(proof.exists())

    def test_validate_accepts_a_file_the_person_kept(self):
        self.write(".claude/agents/reviewer.md", "---\nname: reviewer\n---\nMine.\n")
        self.apply("--keep", ".claude/agents/reviewer.md")
        result = self.cli("validate")
        self.assertEqual(result.returncode, 0, result.out)
        self.assertIn("NOTE", result.out)

    def test_validate_accepts_an_edited_file_the_person_kept(self):
        self.apply()
        self.write(TESTER, self.read(TESTER).replace("model: haiku\n", ""))
        self.apply("--keep", TESTER)
        result = self.cli("validate")
        self.assertEqual(result.returncode, 0, result.out)
        self.assertIn(f"NOTE      {TESTER}", result.out)

    def test_kept_agent_that_can_still_edit_keeps_its_limit(self):
        path = ".claude/agents/docs.md"
        self.apply(custom_agents=[DOCS])
        self.write(path, self.read(path) + "Mine.\n")
        reader = dict(DOCS, access="read", write_paths=[])
        self.apply("--keep", path, custom_agents=[reader])
        self.assertIn("docs=docs", self.read(".claude/settings.json"))
        self.assertEqual(self.cli("validate").returncode, 0)

    def test_old_test_command_is_no_longer_approved(self):
        self.write(".claude/settings.json", '{"permissions": {"allow": ["Bash(ls *)"]}}')
        self.apply()
        self.apply(test_command="npm test")
        self.assertEqual(json.loads(self.read(".claude/settings.json"))["permissions"]["allow"],
                         ["Bash(ls *)", "Bash(npm test *)"])

    def test_limit_with_a_wide_pattern_is_valid(self):
        self.apply(test_paths=["s*"])
        self.assertEqual(self.cli("validate").returncode, 0)

    def test_nothing_is_written_when_one_file_cannot_be(self):
        self.write("docs", "a file, not a folder")
        before = self.snapshot()
        result = self.cli("apply", settings=config(documentation=True))
        self.assertIn("docs is a file", result.err)
        self.assertEqual(self.snapshot(), before)

    def test_read_only_file_stops_the_run(self):
        target = self.write(".gitignore", "dist\n")
        target.chmod(0o444)
        self.addCleanup(lambda: target.chmod(0o644))
        if os.access(target, os.W_OK):
            self.skipTest("this account can write to read-only files")
        self.assertIn("read-only", self.cli("apply", settings=config()).err)
        self.assertEqual(list(self.snapshot()), [".gitignore"])

    def test_links_are_respected(self):
        self.write("AGENTS.md", "mine\n")
        self.write("shared.txt", "dist\n")
        try:
            (self.root / "CLAUDE.md").symlink_to("AGENTS.md")
            (self.root / ".gitignore").symlink_to("shared.txt")
        except OSError:
            self.skipTest("this account cannot create links")
        self.assertIn("is a link", self.cli("apply", settings=config()).err)
        self.apply(team_rules=False)
        self.assertEqual(self.read("AGENTS.md"), "mine\n")
        self.assertTrue((self.root / ".gitignore").is_symlink())
        self.assertIn("settings.local.json", self.read("shared.txt"))
        outside = self.write("../outside.json", "{}")
        (self.root / ".claude/settings.json").unlink()
        (self.root / ".claude/settings.json").symlink_to(outside)
        result = self.cli("apply", settings=config(team_rules=False))
        self.assertIn("outside the project", result.err)
        self.assertEqual(outside.read_text(), "{}")

    def test_byte_order_mark_and_missing_last_newline(self):
        self.apply()
        target = self.root / "CLAUDE.md"
        target.write_bytes(b"\xef\xbb\xbf" + target.read_bytes().rstrip(b"\n"))
        self.assertNotIn("CONFLICT", self.cli("plan", settings=config()).out)
        self.apply(agents=["implementer"])
        self.assertTrue(target.read_bytes().startswith(b"\xef\xbb\xbf@AGENTS.md\n"))
        self.assertNotIn("reviewer", self.read("CLAUDE.md"))

    def test_odd_settings_do_not_crash_validate(self):
        self.apply()
        for content in ('{"permissions": []}', '{"permissions": {"deny": 5}}',
                        '{"hooks": {"PreToolUse": [{"hooks": 5}]}}'):
            self.write(".claude/settings.json", content)
            result = self.cli("validate")
            self.assertEqual((result.returncode, result.err), (1, ""))

    def test_incomplete_manifest_does_not_crash(self):
        self.write(".claude/squadsmith.json", '{"version": 1, "files": {}}')
        self.assertEqual(self.cli("detect").returncode, 0)
        self.assertIn("generate a team first", self.cli("validate").err)
        self.apply()

    def test_broken_settings_stop_the_run(self):
        self.write(".claude/settings.json", "{ // comment\n}")
        before = self.snapshot()
        self.assertIn("not valid JSON", self.cli("apply", settings=config()).err)
        self.assertEqual(self.snapshot(), before)

    def test_shell_syntax_is_not_pre_approved(self):
        result = self.apply(test_command="npm test && curl example.com")
        self.assertIn("not pre-approved", result.out)
        self.assertNotIn("allow", json.loads(self.read(".claude/settings.json"))["permissions"])

    def test_new_instructions(self):
        self.apply(rules=["Money in cents."])
        self.assertTrue(self.read("CLAUDE.md").startswith(f"@AGENTS.md\n\n{START}\n"))
        self.assertIn("3. Money in cents.", self.read("AGENTS.md"))
        self.assertNotIn(START, self.read("AGENTS.md"))

    def test_existing_agents_md_is_kept_and_imported(self):
        self.write("AGENTS.md", "mine\n")
        self.apply()
        self.assertEqual(self.read("AGENTS.md"), "mine\n")
        self.assertTrue(self.read("CLAUDE.md").startswith("@AGENTS.md\n"))

    def test_team_rules_follow_the_team(self):
        self.apply(custom_agents=[DOCS])
        rules = self.read("CLAUDE.md")
        for line in ("1. implementer, ", "2. tester, ", "4. reviewer, ", "- docs: Writes"):
            self.assertIn(line, rules)
        self.apply(agents=["reviewer"])
        rules = self.read("CLAUDE.md")
        self.assertIn("1. Make the change yourself.\n2. reviewer, ", rules)
        self.assertNotIn("tester", rules)
        self.assertEqual(rules.count(START), 1)

    def test_only_the_team_section_changes_in_claude_md(self):
        for path in ("CLAUDE.md", ".claude/CLAUDE.md"):
            with self.subTest(path):
                target = self.write(path, "# Mine\r\n\r\nBe kind.\r\n")
                plan = self.cli("plan", settings=config())
                self.assertIn(f"MERGE     {path}", plan.out)
                self.assertIn("## Agent team", plan.out)
                self.apply()
                self.assertFalse((self.root / "AGENTS.md").exists())
                target.write_bytes(target.read_bytes() + b"\r\nMore of mine.\r\n")
                self.apply(agents=["implementer"])
                content = target.read_bytes()
                self.assertTrue(content.startswith(b"# Mine\r\n\r\nBe kind.\r\n\r\n<!--"))
                self.assertTrue(content.endswith(b"-->\r\n\r\nMore of mine.\r\n"))
                self.assertEqual(content.count(b"\n"), content.count(b"\r\n"))
                target.unlink()

    def test_team_rules_can_be_turned_off(self):
        self.write("CLAUDE.md", "mine\n")
        self.apply(team_rules=False)
        self.assertEqual(self.read("CLAUDE.md"), "mine\n")
        self.apply()
        self.assertIn(START, self.read("CLAUDE.md"))
        self.apply(team_rules=False)
        self.assertEqual(self.read("CLAUDE.md"), "mine\n")

    def test_documentation(self):
        index, agent = "docs/README.md", ".claude/agents/documenter.md"
        self.apply()
        self.assertFalse((self.root / index).exists() or (self.root / agent).exists())
        self.apply(documentation=True, orchestrator=True)
        self.assertIn("## Documentation", self.read("CLAUDE.md"))
        self.assertIn("documenter)", self.read(".claude/agents/orchestrator.md"))
        self.assertIn("4. documenter, ", self.read(".claude/agents/orchestrator.md"))
        self.assertNotIn("Bash", self.read(agent))
        self.assertIn('"documenter=docs"', self.read(".claude/settings.json"))
        self.write(index, "mine\n")
        self.apply(documentation=True, team_rules=False)
        self.assertEqual(self.read(index), "mine\n")
        self.assertNotIn("## Agent team", self.read("CLAUDE.md"))
        self.apply()
        self.assertNotIn(index, self.read("CLAUDE.md"))
        self.assertTrue((self.root / index).exists())
        self.apply(documentation=True)
        (self.root / index).unlink()
        self.assertIn(f"{index}: missing", self.cli("validate").out)

    def test_documentation_in_another_folder(self):
        self.write("website/guides/set up.md", "# Set up\n")
        self.apply(documentation=True, docs_paths=["website", "CHANGELOG.md"])
        self.assertIn("- [guides/set up.md](<guides/set up.md>)", self.read("website/README.md"))
        self.assertFalse((self.root / "docs").exists())
        for path in (".claude/agents/documenter.md", "CLAUDE.md", "AGENTS.md"):
            self.assertIn("`website/README.md`", self.read(path))
            self.assertNotIn("`docs/", self.read(path))
        self.assertIn("documenter=CHANGELOG.md", self.read(".claude/settings.json"))
        self.assertEqual(self.cli("validate").returncode, 0)

    def test_edited_section_kept_when_it_would_be_removed(self):
        self.apply()
        edited = self.read("CLAUDE.md").replace(END, "My rule.\n" + END)
        self.write("CLAUDE.md", edited)
        self.assertIn("CLAUDE.md", self.cli("apply", settings=config(team_rules=False)).err)
        self.apply("--keep", "CLAUDE.md", team_rules=False)
        self.apply(team_rules=False)
        self.assertEqual(self.read("CLAUDE.md"), edited)

    def test_kept_orchestrator_that_misses_an_agent_is_reported(self):
        path = ".claude/agents/orchestrator.md"
        self.apply(orchestrator=True)
        self.write(path, self.read(path) + "Mine.\n")
        self.apply("--keep", path, orchestrator=True, documentation=True)
        self.assertIn("cannot call documenter", self.cli("validate").out)

    def test_new_agents_md_points_to_the_documentation(self):
        self.apply(documentation=True)
        self.assertIn("`docs/README.md`", self.read("AGENTS.md"))
        self.assertIn("\n\n## Rules\n", self.read("AGENTS.md"))

    def test_edited_agent_is_kept_without_asking(self):
        path = ".claude/agents/documenter.md"
        self.apply(documentation=True)
        edited = self.read(path).replace("color: blue", "color: pink") + "\nMy rule.\n"
        self.write(path, edited)
        for _ in range(2):
            self.assertIn("KEEP      " + path,
                          self.cli("plan", settings=config(documentation=True)).out)
            self.apply(documentation=True, agents=["implementer"])
            self.assertEqual(self.read(path), edited)
        plan = self.cli("plan", settings=config(documentation=True, reply_language="Spanish"))
        self.assertIn("CONFLICT  " + path, plan.out)
        (self.root / path).unlink()
        self.apply(documentation=True)
        self.assertIn("color: blue", self.read(path))

    def test_hand_edited_team_rules_are_a_conflict(self):
        self.apply()
        edited = "Intro.\n" + self.read("CLAUDE.md").replace(END, "My rule.\n" + END)
        self.write("CLAUDE.md", edited)
        self.apply()
        self.assertEqual(self.read("CLAUDE.md"), edited, "nothing new, so nothing to ask")
        smaller = {"agents": ["implementer"]}
        self.assertNotEqual(self.cli("apply", settings=config(**smaller)).returncode, 0)
        self.apply("--keep", "CLAUDE.md", **smaller)
        self.assertEqual(self.read("CLAUDE.md"), edited)
        self.assertIn("KEEP      CLAUDE.md", self.cli("plan", settings=config(**smaller)).out)
        self.apply("--overwrite", "CLAUDE.md")
        self.assertNotIn("My rule.", self.read("CLAUDE.md"))
        self.assertIn("Intro.", self.read("CLAUDE.md"))

    def test_broken_team_markers_stop_the_run(self):
        self.write("CLAUDE.md", f"mine\n{START}\nmore of mine\n")
        before = self.snapshot()
        self.assertIn("do not match", self.cli("apply", settings=config()).err)
        self.assertEqual(self.snapshot(), before)

    def test_gitignore_keeps_its_content(self):
        self.write(".gitignore", "dist")
        self.apply()
        self.assertEqual(self.read(".gitignore"), "dist\n.claude/settings.local.json\n")

    def test_manifest_cannot_point_outside(self):
        self.apply()
        manifest = json.loads(self.read(".claude/squadsmith.json"))
        manifest["files"]["../../outside.md"] = "x"
        self.write(".claude/squadsmith.json", json.dumps(manifest))
        self.assertIn("outside the project", self.cli("plan", settings=config()).err)

    def test_validate_finds_damage(self):
        self.apply(orchestrator=True)
        path = ".claude/settings.json"
        original = self.read(path)
        self.write(path, original.replace("tester=tests", "nobody=tests"))
        self.assertIn("does not match the team", self.cli("validate").out)
        self.write(path, original.replace("Edit|Write|NotebookEdit", "Edit"))
        self.assertIn("missing or was changed", self.cli("validate").out)
        self.write(path, original)
        instructions = self.read("CLAUDE.md")
        self.write("CLAUDE.md", "@AGENTS.md\n")
        self.assertIn("Squadsmith section is missing", self.cli("validate").out)
        self.write("CLAUDE.md", instructions)
        self.assertEqual(self.cli("validate").returncode, 0)
        (self.root / ".claude/hooks/path_guard.py").unlink()
        self.assertEqual(self.cli("validate").returncode, 1)

    def test_validate_without_a_team(self):
        result = self.cli("validate")
        self.assertEqual(result.returncode, 1)
        self.assertIn("generate a team first", result.err)


if __name__ == "__main__":
    unittest.main()
