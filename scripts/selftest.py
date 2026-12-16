#!/usr/bin/env python3
"""Self test: builds a clean script and, for every rule, one deliberately broken case."""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("check_script", Path(__file__).with_name("check_script.py"))
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)

OPENERS = ["Every", "Most", "Some", "Each", "That", "One", "Good", "Old", "New", "Small"]


def filler(start, count, tag="alpha"):
    """Distinct short sentences: different first words, no shared phrases."""
    return [f"{OPENERS[i % 10]} {tag}{i} stands near {tag}x{i}." for i in range(start, start + count)]


def clean():
    """100 sentences with calls to action at about 10, 30 and 90 percent."""
    s = filler(0, 100)
    s[10] = "Please subscribe before we move."
    s[30] = "Tell me in the comments."
    s[90] = "Write your answer as a comment."
    return s


def main():
    total = passed = 0
    tmp = Path(tempfile.mkdtemp())

    def write(name, sents):
        p = tmp / name
        p.write_text(" ".join(sents) if isinstance(sents, list) else sents, encoding="utf-8")
        return p

    old = filler(0, 60, "beta")
    old[6] = "Do subscribe if this helped you today."
    old[-1] = "Beta ending closes with quiet harbour lights."
    old_path = write("old.txt", old)
    ref_path = write("ref.txt", "The lighthouse keeper counted seven grey boats before the morning tide arrived.")

    def run(sents, cfg=None, allow=()):
        draft = L.Script(write("draft.txt", sents))
        # the fixture is short, so a slow narrator keeps its 10 percent mark after the first 30 seconds
        res = L.lint(draft, [L.Script(old_path)], [L.Script(ref_path)],
                     L.merge_config({"words_per_minute": 60, **(cfg or {})}), allow)
        return {r["rule"]: r["ok"] for r in res}

    def check(name, condition):
        nonlocal total, passed
        total += 1
        passed += bool(condition)
        if not condition:
            print(f"FAILED: {name}")

    base = run(clean())
    check("clean script passes every rule: " + str([k for k, v in base.items() if not v]), all(base.values()))

    def broken(rule, edit, cfg=None):
        s = clean()
        s = edit(s) or s
        got = run(s, cfg)
        check(f"broken case for {rule}", got.get(rule) is False)

    long_one = "Some " + " ".join(f"w{i}" for i in range(34)) + "."

    broken("rhythm.average", lambda s: [x[:-1] + " and also one more long quiet tail of extra words here." if i not in (10, 30, 90) else x for i, x in enumerate(s)])
    broken("rhythm.short", lambda s: [x[:-1] + " beside the far wooden door today." if i % 10 < 8 else x for i, x in enumerate(s)])
    broken("rhythm.long", lambda s: [f"Some k{i} " + " ".join(f"v{i}x{j}" for j in range(22)) + "." if 40 <= i < 55 else x for i, x in enumerate(s)])
    broken("rhythm.longest", lambda s: s.__setitem__(50, long_one))
    broken("rhythm.same_start", lambda s: s.__setitem__(slice(50, 55), [f"Again the q{i} moves." for i in range(5)]))
    broken("repetition.phrases", lambda s: s.__setitem__(slice(50, 56), ["The red kite flew over the silent green hill."] * 6))
    broken("repetition.sentences", lambda s: s.__setitem__(slice(50, 58), ["Nobody ever opens the blue cupboard twice."] * 8))
    broken("earlier.shared_8", lambda s: s.__setitem__(slice(50, 56), old[12:18]))
    broken("earlier.shared_6", lambda s: s.__setitem__(slice(50, 56), old[12:18]))
    broken("earlier.openings", lambda s: s.__setitem__(slice(40, 60), [" ".join(o.split()[:3]) + f" elsewhere{i}." for i, o in enumerate(old[12:32])]))
    broken("earlier.sentences", lambda s: s.__setitem__(slice(50, 53), [old[10], old[20], old[30]]),
           {"repetition": {"sentence_min_words": 4}})
    broken("earlier.closing", lambda s: s.__setitem__(-1, old[-1]))
    broken("earlier.cta", lambda s: s.__setitem__(10, "Do subscribe if this helped you."))
    broken("reference.copy", lambda s: s.__setitem__(50, "The lighthouse keeper counted seven grey boats before the morning tide arrived."))
    broken("cta.early", lambda s: s.__setitem__(1, "Subscribe right now."))
    broken("cta.first.subscribe", lambda s: (s.__setitem__(10, "Quiet q1 rests."), s.__setitem__(60, "Please subscribe before we move.")) and None)
    broken("cta.first.comment", lambda s: (s.__setitem__(30, "Quiet q2 rests."), s.__setitem__(60, "Tell me in the comments.")) and None)
    broken("cta.last.comment", lambda s: (s.__setitem__(90, "Quiet q3 rests."), s.__setitem__(60, "Write your answer as a comment.")) and None)
    broken("cta.moments", lambda s: (s.__setitem__(50, "Subscribe for more."), s.__setitem__(70, "Share this video.")) and None)
    broken("cta.closing", lambda s: s.__setitem__(-1, "Now subscribe."))

    check("an allowed line may repeat", run(clean()[:50] + ["Nobody ever opens the blue cupboard twice."] * 8 + clean()[58:],
                                            allow=["Nobody ever opens the blue cupboard twice."])["repetition.sentences"])
    check("null switches a rule off", "rhythm.average" not in run(clean(), {"rhythm": {"average_max": None}}))
    check("abbreviation does not end a sentence", len(L.sentences("Dr. Smith came, e.g. today. He left.")) == 2)
    check("headings are ignored", "heading" not in L.read_text(write("h.txt", "# heading\nBody text.")))
    check("blank line ends a sentence", len(L.sentences("No full stop here\n\nNext block.")) == 2)

    def quiet(args):
        with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()):
            code = L.main(args)
        return code, out.getvalue()

    good = write("good.txt", clean())
    check("exit 0 on a clean script", quiet([str(good), "--wpm", "60", "--previous", str(old_path), "--reference", str(ref_path)])[0] == 0)
    check("exit 1 on findings", quiet([str(write("bad.txt", [long_one]))])[0] == 1)
    check("exit 2 on a missing file", quiet([str(tmp / "nope.txt")])[0] == 2)
    bad_cfg = write("cfg.json", json.dumps({"rhytm": {}}))
    check("exit 2 on an unknown config key", quiet([str(good), "--config", str(bad_cfg)])[0] == 2)
    code, out = quiet(["--calibrate", str(good)])
    cal = write("cal.json", out)
    check("calibrated limits pass the script they came from", code == 0 and quiet([str(good), "--wpm", "60", "--config", str(cal)])[0] == 0)

    print(f"SELFTEST {'OK' if passed == total else 'FAILED'} {passed}/{total}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
