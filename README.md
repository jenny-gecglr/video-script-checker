# video-script-checker

<img src="assets/banner.jpg" alt="video-script-checker" width="770">

**Find the measurable problems in a video script before you record it: flat rhythm, repeated phrases, lines reused from your earlier scripts, copied passages and misplaced calls to action.**

*Python CLI and Claude Code skill*

**Language:** English only. The sentence splitter, the abbreviation list and the call-to-action patterns assume English. With Turkish text it miscounts: `vb.` splits a sentence, `3,5` becomes two words, `İstanbul` and `istanbul` count as different words, and with the default patterns none of the call-to-action lines are found.

Give it a draft and, if you have them, your earlier scripts and the texts you must not copy. It prints PASS or FAIL for each rule, and the sentence or passage behind a failure.

**Needs:** Python 3. Nothing else: standard library only.

## See it in ten seconds

```
python scripts/check_script.py examples/draft_02.txt --previous examples/earlier_01.txt --reference examples/reference.txt
```

```
draft_02.txt: 376 words, 49 sentences; earlier scripts: 1, reference texts: 1
PASS  rhythm.average         average sentence length (words): 7.7  (limit <= 12.0)
PASS  rhythm.short           sentences of 8 words or fewer (%): 75.5  (limit >= 35.0)
PASS  rhythm.long            sentences of 21 words or more (%): 4.1  (limit <= 10.0)
FAIL  rhythm.longest         longest sentence (words): 41  (limit <= 30)
        - A notebook that only takes good thoughts gets no thoughts at all, because nobody has a ...
PASS  rhythm.same_start      sentences in a row with the same first word: 3  (limit <= 3)
PASS  repetition.phrases     repeated 7-word sequences per 1000 words: 0.0  (limit <= 6.0)
PASS  repetition.sentences   sentences said again, word for word: 0  (limit <= 5)
PASS  earlier.shared_8       8-word sequences shared with an earlier script (%): 1.6  (limit <= 3.0)
FAIL  earlier.shared_6       6-word sequences shared with an earlier script (%): 2.7  (limit <= 2.0)
        - earlier_01.txt: if this is useful subscribe so the next one finds you
        - earlier_01.txt: a clear desk is a kind note to tomorrow
PASS  earlier.openings       sentences that open with the same 3 words as an earlier script (%): 6.1  (limit <= 12.0)
FAIL  earlier.sentences      sentences copied from your earlier scripts: 2  (limit <= 1)
        - earlier_01.txt: If this is useful, subscribe so the next one finds you.
        - earlier_01.txt: A clear desk is a kind note to tomorrow.
FAIL  earlier.closing        closing sentence overlap with an earlier closing (0 to 1): 1.0  (limit < 0.5)
        - yours: A clear desk is a kind note to tomorrow.
        - worst file: earlier_01.txt
FAIL  earlier.cta            calls to action reused from an earlier script: 2  (limit word overlap < 0.5 and a different first four words)
        - earlier_01.txt: If this is useful, subscribe so the next one finds you.
        - earlier_01.txt: Tell me in the comments.
FAIL  reference.copy         passages of 8 or more words shared with a reference text: 1  (limit <= 0)
        - reference.txt: the cheapest notebook you will actually open beats the beautiful one
PASS  cta.early              calls to action in the first 30 seconds (about 75 words): 0  (limit 0)
FAIL  cta.first.subscribe    first 'subscribe' call to action, position (%): 34.6  (limit 8 to 12)
        - If this is useful, subscribe so the next one finds you.
FAIL  cta.first.comment      first 'comment' call to action, position (%): 57.7  (limit 25 to 35)
        - Tell me in the comments.
PASS  cta.last.comment       last 'comment' call to action, position (%): 93.6  (limit 85 to 94)
PASS  cta.moments            call to action moments (sentences in a row count once): 3  (limit 3 to 4)
PASS  cta.closing            last sentence is a call to action: no  (limit no)
RESULT FAIL: 12/20 rules passed
```

The three files in `examples/` were written for this demo.

![License: MIT](https://img.shields.io/badge/License-MIT-green) ![Claude Code skill](https://img.shields.io/badge/Claude%20Code-skill-8A2BE2) ![Language: Python](https://img.shields.io/badge/language-Python-blue) ![Self-test](https://github.com/jenny-gecglr/video-script-checker/actions/workflows/selftest.yml/badge.svg)

## Try it

```bash
git clone https://github.com/jenny-gecglr/video-script-checker
cd video-script-checker
python scripts/check_script.py examples/draft_02.txt --previous examples/earlier_01.txt --reference examples/reference.txt
```

The last command prints the report shown above and exits with code 1, because 8 of the 20 rules fail on the example draft.

For your own work, `--previous` and `--reference` take files or folders (`.txt` and `.md`).

## Options

| Option | Meaning |
|---|---|
| `draft` | The script to check |
| `--previous PATH...` | Your earlier scripts. The draft itself is skipped if it is in the folder |
| `--reference PATH...` | Texts you must not copy from |
| `--config FILE` | JSON that overrides the defaults; `null` switches a rule off |
| `--allow LINE` | A line you repeat on purpose; repeatable |
| `--wpm N` | Your narrator's words per minute, used for the 30-second rule. Default 150, a placeholder |
| `--json` | Results as JSON |
| `--print-config` | Print all default limits |
| `--calibrate PATH...` | Suggest limits from approved scripts |

Exit codes: 0 passed, 1 failed, 2 input error.

A config only needs the groups you change. Merging is one level deep: a nested object such as `first_position_pct` replaces the whole default object, so list every name you still want.

```json
{"rhythm": {"average_max": 14, "longest_max": 40}, "cta": {"first_position_pct": {"subscribe": [15, 25]}}}
```

## Use it as a Claude Code skill

```
git clone https://github.com/jenny-gecglr/video-script-checker ~/.claude/skills/video-script-checker
```

Then ask Claude Code to check your script. `SKILL.md` tells it to show the raw output, to ask before it edits your script or changes a limit, and to stop after two rounds.

## Why this exists

A script written with the help of a language model can read well once and still be a near copy of last week's: the same closing line, the same request to subscribe, the same sentence shapes. A reader rarely catches that, because the two scripts are never side by side. A model asked "is this repetitive?" answers from impression. These are counting questions, so this tool counts them and, where one sentence or passage is to blame, prints it.

## How it works

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#1F3026","primaryTextColor":"#C7B3A3","primaryBorderColor":"#8F8E66","lineColor":"#8F8E66","edgeLabelBackground":"#1F3026","tertiaryTextColor":"#C7B3A3"}}}%%
flowchart LR
    D["Your draft"]:::cBase --> L["check_script.py"]:::cTool
    E["Your earlier scripts"]:::cBase --> L
    R["Reference texts you must not copy"]:::cBase --> L
    C["limits.json"]:::cBase --> L
    L --> O["PASS or FAIL per rule, with the sentence"]:::cOut
    O --> H{"Fix, or keep on purpose?"}:::cGate
    H -->|"fix"| D
    H -->|"keep"| A["--allow or a changed limit"]:::cBase
    classDef cBase fill:#1F3026,stroke:#8F8E66,color:#C7B3A3,stroke-width:1.5px
    classDef cGate fill:#582377,stroke:#A3787B,color:#E6D9CC,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#8F8E66,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
```

Where the limits come from:

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Georgia, serif","primaryColor":"#1F3026","primaryTextColor":"#C7B3A3","primaryBorderColor":"#8F8E66","lineColor":"#8F8E66","edgeLabelBackground":"#1F3026","tertiaryTextColor":"#C7B3A3"}}}%%
flowchart LR
    S["Scripts you already approved"]:::cBase --> K["check_script.py --calibrate"]:::cTool
    K --> J["Suggested ranges"]:::cOut
    J --> Y{"Do you accept them?"}:::cGate
    Y -->|"yes"| F["Save as limits.json"]:::cBase
    Y -->|"no"| M["Edit the numbers by hand"]:::cBase
    classDef cBase fill:#1F3026,stroke:#8F8E66,color:#C7B3A3,stroke-width:1.5px
    classDef cGate fill:#582377,stroke:#A3787B,color:#E6D9CC,stroke-width:1.5px
    classDef cTool fill:#C7B3A3,stroke:#8F8E66,color:#1D0C15,stroke-width:1.5px
    classDef cOut fill:#77732C,stroke:#C7B3A3,color:#F2E8DD,stroke-width:1.5px
```

The five groups of rules:

| Group | What is measured |
|---|---|
| `rhythm` | Average sentence length, share of short and of long sentences, longest sentence, sentences in a row that start with the same word |
| `repetition` | Phrases and whole sentences that come back inside the draft. Repeated phrases leave out lines with a call to action; lines given to `--allow` are left out of phrases and sentences |
| `earlier` | 8-word and 6-word sequences, sentence openings, copied sentences, the closing sentence and the calls to action. Shared sequences, openings and the closing are measured against the worst matching earlier file, copied sentences and calls to action against all of them |
| `reference` | Every stretch of 8 or more words that also appears in a reference text |
| `cta` | No request in the first 30 seconds, where the first and last request sit, how many there are, and that the script does not end on one |

The default limits are not universal. They come from one long-video channel, and other channels differ a lot in sentence length. Use `--calibrate` or set your own.

## What makes it different

- It compares the draft with **your own** back catalogue, not only with itself.
- A failure that can be traced to a sentence or passage prints it, so you can act on it. Shares and averages print the number.
- It can derive limits from scripts you already liked instead of asking you to trust someone else's.
- The output says what was not checked.
- Standard library only; your script never leaves your machine when you run it directly. If an AI agent runs it for you, the agent reads the text under its own terms.

## How it compares

| Kind of tool | Stronger than this at | What this adds |
|---|---|---|
| Prose style checkers such as Vale | Style guides, word lists, editor integration, many file formats | Script position rules and comparison with your earlier scripts |
| Readability libraries such as textstat | Many standard readability formulas, more languages | Rhythm and repetition findings tied to sentences |
| Plagiarism services | Searching the web and large databases | Offline check against files you choose |
| Asking a language model | Judging meaning, paraphrase, whether the script is interesting | The same numbers on every run |

## Requirements

| Tool | Needed for | How to get it |
|---|---|---|
| Python 3 | Everything | python.org |
| Claude Code | Only the skill use | Anthropic |

## Test it yourself

```
python scripts/selftest.py
```

It builds its own scripts at run time, checks that a clean one passes, breaks each rule once on purpose, and ends with `SELFTEST OK 31/31`.

## FAQ

**Does a pass mean the script is good?**
No. It means these counts are inside your limits.

**Why did a very short script fail the position rules?**
The position limits were written for long videos. In a short script, one sentence moves the percentage a lot. Set them to `null` or to your own ranges.

**My channel does not ask for comments. What now?**
Set `"first_position_pct": {}` and `"last_position_pct": {}` under `cta`, or set single names to `null`.

**Can it find a paraphrase?**
No. Only identical word sequences, ignoring case and punctuation.

## Limitations

- There is no separate opening rule. One reused hook sentence can pass, so read your opening against earlier ones yourself.

- English only: the sentence splitter, the abbreviation list and the call-to-action patterns assume it.
- Sentence splitting is simple. Unusual abbreviations and lists can split a sentence wrongly.
- Positions are counted in words, so they are estimates of time.
- Tested on Python 3.12 on Windows 11 with the selftest and the example files.
- The limits have no research behind them as predictors of views or watch time.

## Related repositories

This skill is also part of the [check-ai-writing-kit](https://github.com/jenny-gecglr/check-ai-writing-kit) kit. It works on its own; the kit is not needed.

## License

MIT. See [LICENSE](LICENSE).
