---
name: video-script-checker
description: Use when a video or narration script is drafted or revised and the user wants its sentence rhythm, repetition, overlap with earlier scripts, copying from a reference text or call-to-action placement measured by code instead of guessed.
---

# video-script-checker

The principle: anything that can be counted is counted by Python. The model never estimates a number, and a pass is never presented as a quality verdict.

Language: English only (Turkish text gives false alarms, see the README).

## Setup check (first run)

| Tool | Check command | If missing |
|---|---|---|
| Python 3 | `python --version` | Install it from python.org (try `python3` on macOS or Linux) |
| The linter passes its own tests | `python ~/.claude/skills/video-script-checker/scripts/selftest.py` ends with `SELFTEST OK` | Do not use the results until it does |
| Limits that belong to this user | A JSON file in the folder you run from, for example `limits.json` | See step 2 |

## Steps

1. **Collect the inputs.** The draft, the folder of earlier scripts, any text the draft must not copy (your source pages, a transcript you studied), and the lines the user repeats on purpose. Do not invent a missing file. If there are no earlier scripts and this is not the first one, stop and ask for them. A reference text under 500 words is too short to give a verdict: say so.
2. **Agree the limits.** Without a config the defaults apply, and they come from one writer's channel. If the user has approved scripts, run:

   ```
   python ~/.claude/skills/video-script-checker/scripts/check_script.py --calibrate <approved scripts folder>
   ```

   Show the suggestion. **Gate:** the user approves the limits before they are saved.
3. **Run the check.**

   ```
   python ~/.claude/skills/video-script-checker/scripts/check_script.py <draft> --previous <folder> --reference <folder> --config limits.json --wpm <narrator speed> --allow "<line repeated on purpose>"
   ```

4. **Show the raw output**, including the `NOT CHECKED` line. Do not summarise numbers from memory. Then read the opening, closing and images against the earlier scripts yourself and mark that reading as unverified.
5. **Propose fixes only where a rule failed.** List each place and the suggested change. **Gate:** the user approves before the script file is edited. Lines the user wrote as their hook, title or signature are theirs: report, do not rewrite.
6. **Run the same command again** to confirm the fix is really in the file. After two rounds, stop and ask the user.

## Never

- Never loosen a limit to turn a FAIL into a PASS without the user asking for it.
- Never call a passing script good, original or plagiarism free. The copy check only finds identical word runs against the files it was given.
- Never fabricate an earlier script or a reference text.
- Never paste someone else's sentences into the draft.
