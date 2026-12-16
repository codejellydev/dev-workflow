# -*- coding: utf-8 -*-
import json, os, subprocess, sys, tempfile, unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCRIPTS = os.path.join(ROOT, "core", "comment-review", "scripts")
sys.path.insert(0, SCRIPTS)
import check_comments
import extract_comments


def texts(source):
    return [(i["kind"], i["member"], i["text"]) for i in extract_comments.parse(source).values()]


class ClassifyDeclaration(unittest.TestCase):
    CASES = [
        ("public class Foo : Bar", "type"),
        ("private readonly struct Pair", "type"),
        ("public delegate void Handler(int x);", "type"),
        ("None = 0,", "enum-member"),
        ("Last", "enum-member"),
        ("public Foo(", "method"),
        ("void Release();", "method"),
        ("public int Sum(int a) => a + 1;", "method"),
        ("public T Get<T>() where T : class", "method"),
        ("public Task<T> LoadAsync<T>(string key, Token ct = default) where T : Asset", "method"),
        ("public int Count => _items.Count;", "property"),
        ("public bool IsValid => _a != null && _a.Check();", "property"),
        ("public abstract bool CanApply { get; }", "property"),
        ("public float Speed { get; set; } = 1f;", "property"),
        ("public const float MIN = 0.3f;", "field"),
        ("private Transform _target;", "field"),
        ("private readonly Action<int> _callback = x => Log(x);", "field"),
        ("public static readonly (int Divisor, string Suffix)[] UNITS =", "field"),
    ]

    def test_cases(self):
        for declaration, expected in self.CASES:
            with self.subTest(declaration):
                self.assertEqual(extract_comments.classify_decl(declaration), expected)


class ParseComments(unittest.TestCase):
    def test_equal_declarations_in_one_file_are_all_kept(self):
        source = "enum A\n{\n/// <summary>\n/// one\n/// </summary>\nNone = 0,\n}\nenum B\n{\n/// <summary>\n/// two\n/// </summary>\nNone = 0,\n}"
        self.assertEqual([t for _, _, t in texts(source)], ["one", "two"])

    def test_summary_on_one_line(self):
        self.assertEqual(texts("/// <summary>Item count.</summary>\npublic int Count => 1;"), [("summary", "property", "Item count.")])

    def test_summary_skips_other_doc_tags_and_attributes(self):
        source = "/// <summary>\n/// Runs it.\n/// </summary>\n/// <param name=\"a\">A</param>\n[Obsolete(\"use ] other\")]\npublic void Run(int a)"
        self.assertEqual(texts(source), [("summary", "method", "Runs it.")])

    def test_comment_without_a_space(self):
        self.assertEqual(texts("//note\nStep();"), [("inline", "statement", "note")])

    def test_consecutive_lines_are_one_comment(self):
        self.assertEqual(texts("// first\n// second\nStep();"), [("inline", "statement", "first\nsecond")])

    def test_comment_followed_by_a_summary(self):
        self.assertEqual(texts("// group\n/// <summary>\n/// Count.\n/// </summary>\npublic int Count => 1;"),
                         [("inline", "statement", "group"), ("summary", "property", "Count.")])

    def test_comment_above_a_field(self):
        self.assertEqual(texts("// speed\nprivate float _speed;"), [("inline", "field", "speed")])

    def test_tooltip_on_the_same_line_as_its_field(self):
        items = list(extract_comments.parse("[Tooltip(\"Speed\")] [SerializeField] private float _speed;\nprivate int _other;").values())
        self.assertEqual((items[0]["text"], items[0]["decl"]), ("Speed", "private float _speed;"))

    def test_comment_after_code(self):
        self.assertEqual(texts("Step(); // why"), [("inline", "trailing", "why")])

    def test_slashes_inside_strings_are_not_comments(self):
        self.assertEqual(texts('var a = "http://x"; var b = @"c:\\"; var c = \'"\';'), [])

    def test_preprocessor_lines_are_not_comments(self):
        self.assertEqual(texts("#endif // EDITOR"), [])


class CheckItem(unittest.TestCase):
    ALL = {
        "summaryPeriod": True, "inlinePeriod": False, "methodSummaryEnding": "니다", "methodSummaryExceptions": [" Implementation"],
        "phraseForbiddenEnding": "다", "fieldSummaryOnly": True,
    }

    def rules(self, kind, member, text, checks=None, vocabulary=()):
        found = check_comments.check_item({"kind": kind, "member": member, "text": text}, check_comments.vocabulary_rules({"entries": list(vocabulary)}),
                                          self.ALL if checks is None else checks)
        return [f["rule"] for f in found]

    def test_nothing_is_checked_unless_turned_on(self):
        for kind, member in [("summary", "method"), ("summary", "field"), ("inline", "field"), ("tooltip", "field")]:
            with self.subTest(kind=kind, member=member):
                self.assertEqual(self.rules(kind, member, "아무 말이나 쓴다", checks={}), [])

    def test_period(self):
        self.assertEqual(self.rules("summary", "field", "최솟값"), ["period"])
        self.assertEqual(self.rules("summary", "field", "최솟값."), [])
        self.assertEqual(self.rules("inline", "statement", "이유."), ["period"])
        self.assertEqual(self.rules("summary", "field", "Minimum.", checks={"summaryPeriod": False}), ["period"])

    def test_period_is_read_from_the_last_line_ignoring_para(self):
        self.assertEqual(self.rules("summary", "method", "저장합니다.\n<para>\n실패하면 무시.\n</para>"), [])

    def test_method_first_sentence(self):
        self.assertEqual(self.rules("summary", "method", "설정을 저장합니다. 실패는 무시."), [])
        self.assertEqual(self.rules("summary", "method", "IStore.Save Implementation."), [])
        self.assertEqual(self.rules("summary", "method", "설정 저장."), ["method-first-sentence"])

    def test_other_comments_are_phrases(self):
        self.assertEqual(self.rules("summary", "type", "설정을 저장합니다."), ["phrase-first-sentence"])
        self.assertEqual(self.rules("inline", "statement", "순서를 지킨다"), ["phrase-first-sentence"])

    def test_comment_above_a_field(self):
        self.assertEqual(self.rules("inline", "field", "속도"), ["field-inline-comment"])

    def test_vocabulary_needs_a_pattern(self):
        entries = [{"use": "return", "avoid": ["give back"], "pattern": "gives? back"}, {"use": "fetch", "avoid": ["get"]}]
        self.assertEqual(self.rules("inline", "statement", "gives back, get", vocabulary=entries), ["vocabulary"])


class Scripts(unittest.TestCase):
    """The scripts run in order on a small repository."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.project = os.path.join(self.dir.name, "project")
        os.makedirs(self.project)
        self.write("Sample.cs", "public class Sample\n{\n    // kept\n    private void Run()\n    {\n    }\n}\n")
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "base")

    def write(self, name, text):
        path = os.path.join(self.project, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.project, check=True, capture_output=True)

    def run_script(self, name, *args):
        return subprocess.run([sys.executable, "-B", os.path.join(SCRIPTS, name), "--project", self.project, *args], capture_output=True, text=True, encoding="utf-8")

    def out(self, name):
        return os.path.join(self.dir.name, name)

    def read(self, path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)

    def extract(self):
        result = self.run_script("extract_comments.py", "--out", self.out("items.json"))
        self.assertEqual(result.returncode, 0, result.stderr)
        return self.read(self.out("items.json"))["items"]

    def test_extract_lists_only_new_and_changed_comments(self):
        self.write("Sample.cs", "public class Sample\n{\n    // changed\n    private void Run()\n    {\n        // added\n        Step();\n    }\n}\n")
        self.write("New.cs", "// new file\npublic class New\n{\n}\n")
        self.assertEqual([(i["file"], i["text"], i["prev"]) for i in self.extract()],
                         [("New.cs", "new file", None), ("Sample.cs", "changed", "kept"), ("Sample.cs", "added", None)])

    def test_check_uses_the_project_settings(self):
        self.write("rules/words.json", json.dumps({"entries": [{"use": "new", "avoid": ["added"], "pattern": "added"}]}))
        self.write(".conventions.json", json.dumps({"comments": {"vocabulary": "rules/words.json", "checks": {"requireClassSummary": True, "constantFiles": "*Values.cs"}}}))
        self.write("Sample.cs", "public class Sample\n{\n    // added\n    private void Run()\n    {\n    }\n}\n")
        self.write("AppValues.cs", "/// <summary>\n/// Values.\n/// </summary>\npublic static partial class AppValues\n{\n    public static class Group\n    {\n    }\n}\n")
        self.extract()
        result = self.run_script("check_comments.py", "--items", self.out("items.json"), "--out", self.out("findings.json"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([(f["rule"], f["file"]) for f in self.read(self.out("findings.json"))["findings"]],
                         [("vocabulary", "Sample.cs"), ("missing-class-summary", "Sample.cs")])

    def test_check_stops_without_settings(self):
        self.extract()
        result = self.run_script("check_comments.py", "--items", self.out("items.json"), "--out", self.out("findings.json"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(".conventions.json", result.stderr)

    def test_record_appends_changed_choices_and_counts(self):
        self.write(".conventions.json", json.dumps({"comments": {"decisions": "rules/decisions.json"}}))
        self.write("rules/decisions.json", '{\r\n  "rounds": []\r\n}\r\n')
        options = [{"k": "a", "text": "as is"}, {"k": "b", "text": "other"}, {"k": "d", "text": "-"}]
        items = [{"id": n, "kind": "judge" if n < 3 else "prec", "options": options, "rec": "a"} for n in (1, 2, 3)]
        for name, data in [("items.json", {"items": [{"id": n, "kind": "inline"} for n in (1, 2, 3)]}), ("spec.json", {"items": items}),
                           ("answers.json", {"1": {"choice": "b"}, "2": {"choice": "a", "comment": "keep"}})]:
            with open(self.out(name), "w", encoding="utf-8") as f:
                json.dump(data, f)
        result = self.run_script("record_decisions.py", "--spec", self.out("spec.json"), "--items", self.out("items.json"), "--answers", self.out("answers.json"), "--auto", "4")
        self.assertEqual(result.returncode, 0, result.stderr)
        path = os.path.join(self.project, "rules", "decisions.json")
        entry = self.read(path)["rounds"][0]
        self.assertEqual((entry["auto"], entry["asked"], entry["overturned"]), (4, 2, 1))
        self.assertEqual([(i["kind"], i["chosen"], i["reason"]) for i in entry["items"]], [("inline", "other", ""), ("inline", "as is", "keep")])
        with open(path, "rb") as f:
            raw = f.read()
        self.assertEqual(raw.count(b"\n"), raw.count(b"\r\n"))


if __name__ == "__main__":
    unittest.main()
