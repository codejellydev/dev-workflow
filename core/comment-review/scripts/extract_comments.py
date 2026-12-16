# -*- coding: utf-8 -*-
"""Extract every new or changed comment from a git diff of C# files.

Compares the working tree (or a commit range) against a base ref and lists
XML summaries, // comments and [Tooltip] strings that were added or whose text
changed. The previous text is attached when the comment existed
before, matched by the declaration or code line it belongs to.

usage: extract_comments.py --project <dir> [--base HEAD | --range A..B] [--include <glob>] --out items.json
"""
import argparse, json, os, re, subprocess, sys

SUMMARY_OPEN = "/// <summary>"


def run_git(project, args):
    r = subprocess.run(["git"] + args, cwd=project, capture_output=True)
    if r.returncode != 0:
        return None
    return r.stdout.decode("utf-8", "replace")


def top_level_separator(d):
    """Position and kind of the first "=>" or "=" outside parentheses and brackets, or (None, None)."""
    depth = 0
    for i, c in enumerate(d):
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
        elif c == "=" and depth == 0:
            if d[i:i + 2] == "=>":
                return i, "=>"
            if d[i:i + 2] != "==" and d[i - 1:i] not in ("=", "!", "<", ">"):
                return i, "="
    return None, None


def classify_decl(decl):
    d = decl.strip()
    if re.search(r"\b(class|struct|interface|enum|delegate)\s+\w+", d.split("(")[0]):
        return "type"
    if re.match(r"^[A-Z][A-Za-z0-9_]*\s*(=\s*-?\w+)?,?$", d):
        return "enum-member"
    # The part before a body or an initializer decides the kind: a method's ends with its parameter list.
    index, separator = top_level_separator(d)
    head = (d[:index] if index is not None else d).rstrip(" ;{")
    if not d.startswith("[") and (head.endswith(")") or head.endswith("(") or re.search(r"\)\s*where\b", head)):
        return "method"
    if separator == "=" and "{" not in d[:index]:
        return "field"
    if "{" in d or separator == "=>":
        return "property"
    if re.search(r"\b(const|readonly|private|protected|internal|public)\b", d) and d.endswith(";"):
        return "field"
    return "other"


def norm(s):
    return re.sub(r"\s+", " ", s.strip())


def without_attributes(line):
    """A declaration line without the attributes written before it."""
    s = line.strip()
    while s.startswith("["):
        depth, in_string = 0, False
        for i, c in enumerate(s):
            if c == '"' and s[i - 1:i] != "\\":
                in_string = not in_string
            elif not in_string and c in "[]":
                depth += 1 if c == "[" else -1
                if depth == 0:
                    break
        else:
            return s
        s = s[i + 1:].strip()
    return s


def declaration_after(lines, i):
    """The first declaration at or after line i, skipping doc comments and attributes."""
    while i < len(lines):
        if not lines[i].strip().startswith("///"):
            s = without_attributes(lines[i])
            if s:
                return s
        i += 1
    return ""


def split_trailing(line):
    """(code, comment) for a line that has a // comment after code, or None."""
    quote, i = None, 0
    while i < len(line) - 1:
        c = line[i]
        if quote:
            if c == "\\" and not quote[1]:
                i += 1
            elif c == quote[0]:
                quote = None
        elif c in "\"'":
            quote = (c, c == '"' and "@" in line[max(0, i - 2):i])
        elif line.startswith("//", i):
            code = line[:i].strip()
            return (code, line[i + 2:].strip()) if code and not code.startswith("#") else None
        i += 1
    return None


def parse(text):
    """Return a dict key -> item for every comment in a C# source text."""
    lines = text.replace("\r\n", "\n").split("\n")
    items, seen = {}, {}

    def add(kind, member, decl, body, line):
        # Equal declarations in one file are told apart by their order
        base = kind + "|" + norm(decl)
        seen[base] = seen.get(base, 0) + 1
        items[f"{base}|{seen[base]}"] = {"kind": kind, "member": member, "decl": decl[:120], "text": body, "line": line}

    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if s.startswith(SUMMARY_OPEN):
            body, j = [], i
            rest = s[len(SUMMARY_OPEN):]
            while "</summary>" not in rest and j + 1 < len(lines) and lines[j + 1].strip().startswith("///"):
                body.append(rest.strip())
                j += 1
                rest = lines[j].strip()[3:]
            body.append(rest.split("</summary>")[0].strip())
            decl = declaration_after(lines, j + 1)
            add("summary", classify_decl(decl), decl, "\n".join(body).strip("\n"), i + 1)
            i = j
        elif s.startswith("//") and not s.startswith("///"):
            j = i
            while j < len(lines) and lines[j].strip().startswith("//") and not lines[j].strip().startswith("///"):
                j += 1
            nxt = lines[j].strip() if j < len(lines) else ""
            body = [lines[n].strip()[2:].strip() for n in range(i, j)]
            is_field = nxt.startswith("[") or (re.match(r"^(private|public|protected|internal)\b", nxt) and nxt.endswith(";"))
            add("inline", "field" if is_field else "statement", nxt, "\n".join(body), i + 1)
            i = j - 1
        elif not s.startswith("///"):
            m = re.search(r'\[Tooltip\("((?:[^"\\]|\\.)+)"\)\]', s)
            if m:
                add("tooltip", "field", declaration_after(lines, i), m.group(1), i + 1)
            trailing = split_trailing(lines[i])
            if trailing:
                add("inline", "trailing", trailing[0], trailing[1], i + 1)
        i += 1
    return items


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--project", required=True)
    p.add_argument("--base", default="HEAD")
    p.add_argument("--range", dest="rng", default=None, help="A..B instead of working tree vs base")
    p.add_argument("--include", default="*.cs")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    if a.rng:
        old_ref, new_ref = a.rng.split("..", 1)
        names = run_git(a.project, ["diff", "--name-only", "--diff-filter=AM", a.rng, "--", a.include]) or ""
    else:
        old_ref, new_ref = a.base, None
        names = run_git(a.project, ["diff", "--name-only", "--diff-filter=AM", a.base, "--", a.include]) or ""
        untracked = run_git(a.project, ["ls-files", "--others", "--exclude-standard", "--", a.include]) or ""
        names = names + "\n" + untracked

    files = sorted(set(n.strip().replace("\\", "/") for n in names.split("\n") if n.strip()))
    items = []
    for rel in files:
        if new_ref:
            new_text = run_git(a.project, ["show", f"{new_ref}:{rel}"])
            if new_text is None:
                continue
        else:
            path = os.path.join(a.project, rel)
            if not os.path.isfile(path):
                continue
            new_text = open(path, encoding="utf-8-sig").read()
        old_text = run_git(a.project, ["show", f"{old_ref}:{rel}"]) or ""
        new_items, old_items = parse(new_text), parse(old_text)
        for key, it in new_items.items():
            prev = old_items.get(key)
            if prev is not None and prev["text"] == it["text"]:
                continue
            items.append({"id": len(items) + 1, "file": rel, "line": it["line"], "kind": it["kind"], "member": it["member"],
                          "decl": it["decl"], "text": it["text"], "prev": prev["text"] if prev else None, "findings": []})

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump({"base": a.rng or a.base, "files": files, "items": items}, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"{len(items)} comment(s) in {len(files)} file(s) -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
