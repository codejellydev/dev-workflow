# dev-workflow

[한국어](README.md)

Procedures for the work that comes up again and again when developing with an AI coding tool. There is one workflow so far, comment review, and it installs as a Claude Code plugin.

Rules, such as how comments should be written, stay in each project's own documents. This repository has the steps and scripts that apply them. Several projects can share one procedure, and changing AI tools does not mean editing project documents.

## Workflows

| Name | What it does |
|---|---|
| [Comment review](core/comment-review/README.en.md) | Finds every new or edited comment, checks it against the project's rules and suggests alternatives. The user picks the wording |

While the plugin is on, the project's comment rules and commit message rules are given to the AI when a session starts and after the conversation is compacted.

## Install

Run these commands in Claude Code.

```
/plugin marketplace add codejellydev/dev-workflow
/plugin install dev-workflow@dev-workflow --scope local
```

`--scope local` turns the plugin on for the current project only. If you have no GitHub SSH key, set the environment variable `CLAUDE_CODE_PLUGIN_PREFER_HTTPS` to `1` before installing.

## Use

Run `/dev-workflow:comment-review` in a project where the plugin is installed. The project needs the settings file below first.

Comments are shown for review on a web page (an artifact), so you need a Claude Code environment that can publish artifacts.

## Project settings

Create `.conventions.json` at the project root and say where the rules are written.

```json
{
  "comments": {
    "document": "docs/conventions.md",
    "section": "Comments",
    "vocabulary": "docs/vocabulary.json",
    "decisions": "docs/decisions.json",
    "checks": { "summaryPeriod": true }
  },
  "commits": {
    "document": "docs/git.md",
    "section": "Commit messages"
  }
}
```

- `document` is the document with the rules, and `section` is text in the `##` heading to read from it.
- Leave out what you do not need. No rules are read in a project without this file.
- `vocabulary`, `decisions` and `checks` are explained in the [comment review document](core/comment-review/README.en.md#what-the-host-project-provides).

## Layout

| Location | Contents |
|---|---|
| `core/<workflow>/` | The procedure, prompts and scripts. Does not depend on any AI tool |
| `core/session-rules/` | The script that gives a session the project's rules |
| `core/conventions.py` | Shared code that reads `.conventions.json` |
| `claude/` | The skills, agents, hooks and review page that run the workflows in Claude Code |
| `projects/<name>/` | Features for a single project. Empty for now |

The part that connects workflows to an AI tool, such as `claude/`, is called an adapter. The repository also serves as a Claude Code plugin marketplace.

## Adding to it

### A workflow

1. Write the procedure in `core/<name>/procedure.md`. Leave out tool names and tool-specific features.
2. Turn work that needs no judgment into scripts under `scripts/`.
3. List the files a project needs, and the workflow's limitations, in `README.md`.
4. Add a command or skill that runs the workflow to each adapter.

### An adapter

1. Create a folder at the repository root, named after the tool.
2. For each workflow, make a command or skill that follows `procedure.md` as written.
3. Build the screen that shows items and collects answers in whatever way suits the tool.

Rules that differ between projects do not go in this repository; they are read from the project.

### Trying it locally

`claude --plugin-dir <path to this repo>` runs the plugin as you are editing it. Use `/reload-plugins` to pick up later changes.

Run the script tests from the repository root with `python -m unittest discover -s tests`.

## License

[MIT](LICENSE)
