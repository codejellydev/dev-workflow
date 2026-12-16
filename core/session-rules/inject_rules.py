# -*- coding: utf-8 -*-
"""Print the host project's rules so that a session starts with them.

Meant for a hook that runs when a session starts and after its context is
compacted. Which documents to read comes from .conventions.json at the project
root. Prints nothing for a project that has no such file.

usage: inject_rules.py --project <dir>
"""
import argparse, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import conventions

# section of .conventions.json -> how to apply the rules found there
NOTES = {
    "comments": "Comment review runs through the comment review workflow; do not review comments from memory.",
    "commits": "When asked for a commit message, read the recent log first. Offer at least two candidates with different "
               "numbers of bullets, each in its own code block. Do not commit or stage unless the user asks.",
}


def section_text(markdown, heading_substring):
    lines = markdown.replace("\r\n", "\n").split("\n")
    start = None
    for i, line in enumerate(lines):
        if line.startswith("## ") and heading_substring in line:
            start = i
            break
    if start is None:
        return ""
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].startswith("## "):
            end = j
            break
    return "\n".join(lines[start:end]).strip().removesuffix("---").strip()


def rules(project):
    data = conventions.load(project) or {}
    blocks = []
    for name, note in NOTES.items():
        section = data.get(name, {})
        if "document" not in section or "section" not in section:
            continue
        path = conventions.inside(project, section["document"])
        if not os.path.isfile(path):
            raise conventions.ConventionsError(f"{conventions.FILE_NAME}: {section['document']} does not exist")
        with open(path, encoding="utf-8-sig") as f:
            text = section_text(f.read(), section["section"])
        if not text:
            raise conventions.ConventionsError(f"{conventions.FILE_NAME}: no heading with \"{section['section']}\" in {section['document']}")
        blocks.append(f"Source: {section['document']}\n\n{text}\n\n{note}")
    return blocks


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--project", required=True)
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        blocks = rules(a.project)
    except conventions.ConventionsError as e:
        # A session must still start; say what is wrong instead of failing
        print(f"The project's rules could not be loaded. Tell the user: {e}")
        return 0
    if blocks:
        print("Rules of this project. Follow them in this session.\n")
        print("\n\n".join(blocks))
    return 0


if __name__ == "__main__":
    sys.exit(main())
