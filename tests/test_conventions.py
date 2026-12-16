# -*- coding: utf-8 -*-
import json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "core"))
import conventions

INJECT = os.path.join(ROOT, "core", "session-rules", "inject_rules.py")


class ProjectCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.project = self.dir.name

    def write(self, name, text):
        with open(os.path.join(self.project, name), "w", encoding="utf-8") as f:
            f.write(text)

    def settings(self, data):
        self.write(conventions.FILE_NAME, json.dumps(data))


class Load(ProjectCase):
    def test_project_without_settings(self):
        self.assertIsNone(conventions.load(self.project))

    def test_mistakes_are_reported(self):
        cases = [
            ("unknown section", {"comment": {}}),
            ("unknown key", {"comments": {"doc": "a.md"}}),
            ("unknown check", {"comments": {"checks": {"summaryPeriods": True}}}),
            ("wrong type", {"comments": {"checks": {"summaryPeriod": "yes"}}}),
            ("wrong list item", {"comments": {"checks": {"methodSummaryExceptions": [1]}}}),
            ("path outside the project", {"comments": {"vocabulary": "../words.json"}}),
            ("absolute path", {"commits": {"document": os.path.abspath(__file__)}}),
        ]
        for name, data in cases:
            with self.subTest(name):
                self.settings(data)
                with self.assertRaises(conventions.ConventionsError):
                    conventions.load(self.project)

    def test_broken_json(self):
        self.write(conventions.FILE_NAME, "{")
        with self.assertRaises(conventions.ConventionsError):
            conventions.load(self.project)


class InjectRules(ProjectCase):
    def run_inject(self):
        result = subprocess.run([sys.executable, "-B", INJECT, "--project", self.project], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_prints_nothing_without_settings(self):
        self.assertEqual(self.run_inject(), "")

    def test_prints_only_the_named_section(self):
        self.write("rules.md", "# Rules\n\n## Branches\n\nbranch rule\n\n---\n\n## Commit messages\n\ncommit rule\n\n---\n\n## Other\n\nother rule\n")
        self.settings({"commits": {"document": "rules.md", "section": "Commit messages"}})
        out = self.run_inject()
        self.assertIn("commit rule", out)
        self.assertNotIn("branch rule", out)
        self.assertNotIn("other rule", out)
        self.assertNotIn("---", out)

    def test_says_what_is_wrong_and_lets_the_session_start(self):
        self.write("rules.md", "## Branches\n")
        for data in [{"commits": {"document": "missing.md", "section": "x"}}, {"commits": {"document": "rules.md", "section": "Commit"}}, {"nope": {}}]:
            with self.subTest(data):
                self.settings(data)
                self.assertIn("could not be loaded", self.run_inject())


if __name__ == "__main__":
    unittest.main()
