# -*- coding: utf-8 -*-
"""Print the host project's rules so that a session starts with them.

Meant for a hook that runs when a session starts and after its context is
compacted. Each entry in RULES names a section of a project document. A section
that does not exist is skipped, so a project only gets the rules it has.

usage: inject_rules.py --project <dir>
"""
import argparse, os, sys

# (document, text in the "## " heading, how to apply the rules)
RULES = [
    ("Documents/Development/Conventions/CodingConvention.md", "주석",
     "Comment review runs through the comment review workflow; do not review comments from memory."),
    ("Documents/Development/GitWorkflow.md", "커밋 메시지",
     "When asked for a commit message, read the recent log first. Offer at least two candidates with different "
     "numbers of bullets, each in its own code block. Do not commit or stage unless the user asks."),
]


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


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--project", required=True)
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    blocks = []
    for document, heading, note in RULES:
        path = os.path.join(a.project, document)
        if not os.path.isfile(path):
            continue
        text = section_text(open(path, encoding="utf-8").read(), heading)
        if text:
            blocks.append(f"Source: {document}\n\n{text}\n\n{note}")
    if blocks:
        print("Rules of this project. Follow them in this session.\n")
        print("\n\n".join(blocks))
    return 0


if __name__ == "__main__":
    sys.exit(main())
