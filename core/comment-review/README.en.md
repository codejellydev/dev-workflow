# Comment review

[한국어](README.md)

A workflow that checks whether new and edited comments follow the project's coding convention.

When an AI reviews comments, it starts missing some as the conversation grows. It may ask again about wording that was already settled, or say it fixed a comment that it did not. To reduce this, a script finds the comments to review, a separate agent that has not seen the earlier conversation suggests alternatives, and each fix is confirmed by searching the file.

## Steps

1. **Extract**: A script finds every new or edited comment in the diff.
2. **Check**: A script checks the fixed rules. Problems that need no judgment are fixed right away.
3. **Suggest**: An agent reads the project's convention, vocabulary and past decisions, then gives alternatives and a recommendation for each comment. Keeping the current text and deleting the comment are also offered.
4. **Choose**: The user picks one while looking at the previous text and the surrounding code, and can also leave a note.
5. **Apply**: The chosen text is written to the file, and a search confirms that it is there.
6. **Record**: Comments where the user chose something other than the original text, or left a note, are recorded in the project. The next review refers to this record.

The record also counts the comments that were fixed automatically, the ones the user was asked about, and the ones where the user chose against the recommendation. The goal is to ask about fewer comments over time while the recommendations stay accurate.

## What the host project provides

The `comments` entry of `.conventions.json` at the project root.

| Entry | Contents |
|---|---|
| `document`, `section` | The document with the comment rules, and the `##` heading to read |
| `vocabulary` | A JSON file with words to use and words to avoid |
| `decisions` | A JSON file that collects decisions from past reviews |
| `checks` | The rules that the scripts check |

### Checks

List only the rules you want in `checks`. A rule that is not listed is not checked.

| Name | What it checks | Example |
|---|---|---|
| `summaryPeriod` | Whether a summary ends with a period | `true` |
| `inlinePeriod` | Whether `//` comments and Tooltip text end with a period | `false` |
| `methodSummaryEnding` | How the first sentence of a method summary ends | `"니다"` |
| `methodSummaryExceptions` | Other endings allowed in a method summary | `[" Implementation"]` |
| `phraseForbiddenEnding` | How the first sentence of any other comment must not end | `"다"` |
| `fieldSummaryOnly` | Whether a field uses a summary instead of `//` | `true` |
| `requireClassSummary` | Whether every class in a changed file has a summary | `true` |
| `constantFiles` | Files where nested static classes may go without a summary | `"*Constants.cs"` |

### Vocabulary and decisions

Write the `vocabulary` file as follows. A script looks for words that have a `pattern`; for the others, the agent decides from context.

```json
{
  "entries": [
    { "use": "return", "avoid": ["give back"], "pattern": "gives? back|gave back" },
    { "use": "fetch", "avoid": ["get"], "when": "remote data" }
  ]
}
```

Start the `decisions` file with `{ "rounds": [] }`. Each review adds to it automatically.

Git and Python 3 are also required. Python must run as `python`, and 3.14 is the version it has been tested with.

## Files

| File | Contents |
|---|---|
| `procedure.md` | The review procedure |
| `reviewer-prompt.md` | The prompt for the agent that suggests alternatives |
| `scripts/extract_comments.py` | Extracts comments |
| `scripts/check_comments.py` | Checks the rules |
| `scripts/record_decisions.py` | Records decisions |

## Limitations

- Only C# is supported. XML summaries, `//` comments and `[Tooltip]` strings are found.
- `/* */` comments and other documentation tags such as `<param>` are not found.
- The text on the review page is in Korean.
