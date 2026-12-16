# -*- coding: utf-8 -*-
"""Read `.conventions.json`, the file where a host project says where its rules are.

The file sits at the project root. It names documents and turns checks on; it
never names this repository or the tool that reads it. Everything in it is
optional, and nothing is assumed when it is missing.
"""
import json, os

FILE_NAME = ".conventions.json"

# section -> key -> type. Paths are relative to the project root.
SECTIONS = {
    "comments": {"document": str, "section": str, "vocabulary": str, "decisions": str, "checks": dict},
    "commits": {"document": str, "section": str},
}
PATH_KEYS = ("document", "vocabulary", "decisions")
COMMENT_CHECKS = {
    "summaryPeriod": bool,
    "inlinePeriod": bool,
    "methodSummaryEnding": str,
    "methodSummaryExceptions": list,
    "phraseForbiddenEnding": str,
    "fieldSummaryOnly": bool,
    "requireClassSummary": bool,
    "constantFiles": str,
}


class ConventionsError(Exception):
    """The file exists but cannot be used as written."""


def _check_keys(value, allowed, where):
    if not isinstance(value, dict):
        raise ConventionsError(f"{FILE_NAME}: {where} must be an object")
    for key, item in value.items():
        if key not in allowed:
            raise ConventionsError(f"{FILE_NAME}: unknown key {where}.{key}")
        if not isinstance(item, allowed[key]):
            raise ConventionsError(f"{FILE_NAME}: {where}.{key} must be of type {allowed[key].__name__}")


def load(project):
    """Return the parsed file, or None when the project has none."""
    path = os.path.join(project, FILE_NAME)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except ValueError as e:
        raise ConventionsError(f"{FILE_NAME}: not valid JSON ({e})")
    if not isinstance(data, dict):
        raise ConventionsError(f"{FILE_NAME}: must be an object")
    for name, value in data.items():
        if name not in SECTIONS:
            raise ConventionsError(f"{FILE_NAME}: unknown section {name}")
        _check_keys(value, SECTIONS[name], name)
        for key in PATH_KEYS:
            if key in value:
                inside(project, value[key])
    checks = data.get("comments", {}).get("checks", {})
    _check_keys(checks, COMMENT_CHECKS, "comments.checks")
    if not all(isinstance(x, str) for x in checks.get("methodSummaryExceptions", [])):
        raise ConventionsError(f"{FILE_NAME}: comments.checks.methodSummaryExceptions must be a list of strings")
    return data


def inside(project, relative):
    """Absolute path of a project file. Refuses paths that leave the project."""
    root = os.path.realpath(project)
    path = os.path.realpath(os.path.join(root, relative))
    if os.path.isabs(relative) or os.path.commonpath([root, path]) != root:
        raise ConventionsError(f"{FILE_NAME}: {relative} is outside the project")
    return path


def require(project, section):
    """The named section for a script that cannot work without it."""
    data = load(project)
    if data is None:
        raise ConventionsError(f"{FILE_NAME} is missing in {project}")
    if section not in data:
        raise ConventionsError(f"{FILE_NAME}: section {section} is missing")
    return data[section]
