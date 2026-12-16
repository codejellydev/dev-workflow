# -*- coding: utf-8 -*-
"""Deterministic checks over extracted comments.

Reads items.json from extract_comments.py, and the host project's checks and
vocabulary through .conventions.json. Emits findings with severity "auto" (safe
to apply mechanically) or "flag" (attach to the item for the reviewer). Also
attaches findings into items.json so the reviewer sees them.

A check runs only when the project turns it on (comments.checks):
- vocabulary: entries that have a "pattern" (regex over the comment text)          -> flag
- summaryPeriod: whether a summary ends with "."                                   -> auto
- inlinePeriod: whether // comments and Tooltip text end with "."                  -> auto
- methodSummaryEnding: ending of the first sentence of a method summary;
  methodSummaryExceptions lists other endings that are accepted                    -> flag
- phraseForbiddenEnding: ending that the first sentence of any other comment
  must not have                                                                    -> flag
- fieldSummaryOnly: a // comment above a field should be /// <summary>             -> auto
- requireClassSummary: a class in a changed file needs a summary; nested static
  classes in files matching constantFiles are exempt                               -> flag

usage: check_comments.py --project <dir> --items items.json --out findings.json
"""
import argparse, fnmatch, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import conventions

CLASS_DECL = re.compile(r"^\s*(public|internal|private|protected)?\s*(static |abstract |sealed |partial )*class\s+\w+")
TAGS = re.compile(r"</?para>")


def vocabulary_rules(vocab):
    rules = []
    for e in vocab.get("entries", []):
        if not e.get("pattern"):
            continue
        rules.append({"regex": re.compile(e["pattern"]), "avoid": e["avoid"], "use": e.get("use"), "when": e.get("when", "")})
    return rules


def is_constant_group(file, decl, checks):
    """A nested static class inside a constants container. Its summary is optional."""
    pattern = checks.get("constantFiles")
    return bool(pattern) and fnmatch.fnmatch(os.path.basename(file), pattern) and "static class" in decl and "partial" not in decl


def plain_lines(text):
    return [l.strip() for l in TAGS.sub("", text).splitlines() if l.strip()]


def first_sentence(line):
    m = re.match(r"(.+?[.])(\s|$)", line)
    return m.group(1) if m else line


def period_finding(last, wanted):
    if wanted is None or last.endswith(".") == wanted:
        return []
    return [{"rule": "period", "severity": "auto", "fix": "append '.'" if wanted else "drop trailing '.'"}]


def check_item(it, rules, checks):
    out = []
    text = it["text"]
    lines = plain_lines(text)
    if not lines:
        return out
    sentence, last = first_sentence(lines[0]).rstrip("."), lines[-1]
    for r in rules:
        m = r["regex"].search(text)
        if m:
            out.append({"rule": "vocabulary", "severity": "flag", "match": m.group(0), "avoid": r["avoid"], "use": r["use"], "when": r["when"]})
    if checks.get("fieldSummaryOnly") and it["kind"] == "inline" and it["member"] == "field":
        out.append({"rule": "field-inline-comment", "severity": "auto", "fix": "convert to /// <summary>"})
    out += period_finding(last, checks.get("summaryPeriod" if it["kind"] == "summary" else "inlinePeriod"))
    if it["kind"] == "summary" and it["member"] == "method":
        ending = checks.get("methodSummaryEnding")
        accepted = [ending] + checks.get("methodSummaryExceptions", []) if ending else []
        if accepted and not sentence.endswith(tuple(accepted)):
            out.append({"rule": "method-first-sentence", "severity": "flag", "expected": accepted})
    else:
        forbidden = checks.get("phraseForbiddenEnding")
        if forbidden and sentence.endswith(forbidden):
            out.append({"rule": "phrase-first-sentence", "severity": "flag", "forbidden": forbidden})
    return out


def missing_class_summaries(project, files, checks):
    out = []
    if not checks.get("requireClassSummary"):
        return out
    for rel in files:
        path = os.path.join(project, rel)
        if not os.path.isfile(path):
            continue
        with open(path, encoding="utf-8-sig") as f:
            lines = f.read().split("\n")
        for i, line in enumerate(lines):
            if CLASS_DECL.match(line) is None or is_constant_group(rel, line, checks):
                continue
            k = i - 1
            while k >= 0 and lines[k].strip().startswith("["):
                k -= 1
            if k < 0 or "</summary>" not in lines[k]:
                out.append({"rule": "missing-class-summary", "severity": "flag", "file": rel, "line": i + 1, "decl": line.strip()[:100]})
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--project", required=True)
    p.add_argument("--items", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    try:
        comments = conventions.require(a.project, "comments")
    except conventions.ConventionsError as e:
        raise SystemExit(str(e))
    checks = comments.get("checks", {})
    vocab = {"entries": []}
    if "vocabulary" in comments:
        with open(conventions.inside(a.project, comments["vocabulary"]), encoding="utf-8-sig") as f:
            vocab = json.load(f)
    rules = vocabulary_rules(vocab)

    with open(a.items, encoding="utf-8") as f:
        data = json.load(f)
    findings = []
    for it in data["items"]:
        fs = check_item(it, rules, checks)
        it["findings"] = fs
        for f in fs:
            findings.append(dict(f, item=it["id"], file=it["file"], line=it["line"]))
    findings += missing_class_summaries(a.project, data["files"], checks)

    with open(a.items, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump({"findings": findings}, f, ensure_ascii=False, indent=2)
    auto = sum(1 for f in findings if f["severity"] == "auto")
    print(f"{auto} auto, {len(findings) - auto} flag -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
