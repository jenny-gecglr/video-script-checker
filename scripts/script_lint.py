#!/usr/bin/env python3
"""Measure the craft of a spoken video script: rhythm, repetition, overlap with your earlier
scripts, copying against a reference text, and where the calls to action sit.

It measures form only. A pass does not mean the script is good.

Exit codes: 0 every rule passed, 1 at least one rule failed, 2 input error.
Text rules: blank lines end a sentence, lines starting with '#' are ignored, English is assumed.
"""
import argparse
import json
import re
import sys
from pathlib import Path

# Starting values come from one long-video channel. Other channels differ a lot, so treat them as a starting point: set your own with --config,
# or derive them from scripts you already approved with --calibrate. null switches a rule off.
DEFAULTS = {
    "words_per_minute": 150,
    "rhythm": {
        "average_max": 12.0,
        "short_words": 8, "short_share_min": 35.0,
        "long_words": 21, "long_share_max": 10.0,
        "longest_max": 30,
        "same_first_word_run_max": 3,
    },
    "repetition": {
        "phrase_words": 7, "repeated_phrases_per_1000_max": 6.0,
        "sentence_min_words": 6, "identical_sentences_max": 5,
    },
    "earlier": {
        "shared_8_words_max_pct": 3.0,
        "shared_6_words_max_pct": 2.0,
        "shared_openings_max_pct": 12.0,
        "identical_sentences_max": 1,
        "closing_overlap_below": 0.5,
        "cta_overlap_below": 0.5,
    },
    "reference": {"copy_words": 8, "shared_passages_max": 0},
    "cta": {
        "patterns": {
            "subscribe": r"\bsubscrib\w*",
            "comment": r"\bcomments?\b",
            "like": r"\blike button\b|\bthumbs up\b|\blike this video\b|\b(?:leave|give|hit|drop|tap) (?:this |the |it |us )?(?:video )?a like\b",
            "share": r"\bshare (?:this|the) (?:video|one)\b|\bshare it\b|\bsend this to\b",
        },
        "none_in_first_seconds": 30,
        "first_position_pct": {"subscribe": [8, 12], "comment": [25, 35]},
        "last_position_pct": {"comment": [85, 94]},
        "moments": [3, 4],
        "last_sentence_is_not_cta": True,
    },
}

WORD = re.compile(r"[^\W_]+(?:['-][^\W_]+)*")
ABBREVIATIONS = ("mr.", "mrs.", "ms.", "dr.", "prof.", "st.", "vs.", "etc.", "e.g.", "i.e.", "approx.")
DOT = "․"  # stand-in for a dot that does not end a sentence


class InputError(Exception):
    pass


def read_text(path):
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        raise InputError(f"cannot read {path}: {e}")
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return "\n".join(l for l in text.replace("\r\n", "\n").split("\n") if not l.lstrip().startswith("#"))


def words(text):
    return [w.lower() for w in WORD.findall(text)]


def sentences(text):
    out = []
    for block in re.split(r"\n\s*\n", text):
        block = " ".join(block.split())
        for abbr in ABBREVIATIONS:
            block = re.sub(r"(?<![a-z])" + re.escape(abbr), lambda m: m.group(0).replace(".", DOT), block, flags=re.I)
        for part in re.split(r"(?<=[.!?])[\"')\]]*\s+", block):
            if WORD.search(part):
                out.append(part.replace(DOT, ".").strip())
    return out


class Script:
    def __init__(self, path):
        self.path = Path(path)
        self.name = self.path.name
        self.text = read_text(path)
        self.sents = sentences(self.text)
        self.tokens = [words(s) for s in self.sents]
        self.words = [w for t in self.tokens for w in t]
        if not self.words:
            raise InputError(f"{path} has no words")
        self.starts = []
        total = 0
        for t in self.tokens:
            self.starts.append(total)
            total += len(t)


def grams(tokens, n):
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def overlap(a, b):
    """Jaccard overlap of the words longer than three letters."""
    x = {w for w in words(a) if len(w) > 3}
    y = {w for w in words(b) if len(w) > 3}
    return len(x & y) / max(1, len(x | y))


def short(text, limit=90):
    return text if len(text) <= limit else text[:limit - 3] + "..."


def cta_sentences(script, patterns):
    """{sentence index: set of CTA names}"""
    found = {}
    for i, s in enumerate(script.sents):
        for name, pattern in patterns.items():
            if re.search(pattern, s, flags=re.I):
                found.setdefault(i, set()).add(name)
    return found


def lint(draft, earlier, references, config, allow=()):
    results = []

    def rule(rid, label, value, ok, limit, evidence=()):
        results.append({"rule": rid, "label": label, "value": value, "ok": bool(ok), "limit": limit,
                        "evidence": list(evidence)})

    lengths = [len(t) for t in draft.tokens]
    n = len(lengths)
    total = len(draft.words)

    # ---- rhythm
    r = config["rhythm"] or {}
    if r.get("average_max") is not None:
        avg = total / n
        rule("rhythm.average", "average sentence length (words)", round(avg, 1), avg <= r["average_max"],
             f"<= {r['average_max']}")
    if r.get("short_share_min") is not None:
        share = 100 * sum(x <= r["short_words"] for x in lengths) / n
        rule("rhythm.short", f"sentences of {r['short_words']} words or fewer (%)", round(share, 1),
             share >= r["short_share_min"], f">= {r['short_share_min']}")
    if r.get("long_share_max") is not None:
        longs = [i for i, x in enumerate(lengths) if x >= r["long_words"]]
        share = 100 * len(longs) / n
        rule("rhythm.long", f"sentences of {r['long_words']} words or more (%)", round(share, 1),
             share <= r["long_share_max"], f"<= {r['long_share_max']}",
             [short(draft.sents[i]) for i in longs[:3]])
    if r.get("longest_max") is not None:
        top = max(range(n), key=lengths.__getitem__)
        rule("rhythm.longest", "longest sentence (words)", lengths[top], lengths[top] <= r["longest_max"],
             f"<= {r['longest_max']}", [short(draft.sents[top])])
    if r.get("same_first_word_run_max") is not None:
        best, run, end = 1, 1, 0
        for i in range(1, n):
            run = run + 1 if draft.tokens[i][0] == draft.tokens[i - 1][0] else 1
            if run > best:
                best, end = run, i
        rule("rhythm.same_start", "sentences in a row with the same first word", best,
             best <= r["same_first_word_run_max"], f"<= {r['same_first_word_run_max']}",
             [short(draft.sents[i]) for i in range(end - best + 1, end + 1)] if best > 1 else [])

    # ---- repetition inside the draft
    allowed = [" ".join(words(a)) for a in allow if words(a)]
    cta_cfg = config.get("cta") or {}
    ctas = cta_sentences(draft, cta_cfg.get("patterns") or {})

    def is_allowed(i):
        line = " " + " ".join(draft.tokens[i]) + " "
        return any(f" {a} " in line for a in allowed)

    rep = config["repetition"] or {}
    skip, kept = set(), set()
    for i in range(n):
        if i in ctas or is_allowed(i):
            skip.update(range(draft.starts[i], draft.starts[i] + lengths[i]))
        if is_allowed(i):
            kept.update(range(draft.starts[i], draft.starts[i] + lengths[i]))
    if rep.get("repeated_phrases_per_1000_max") is not None:
        k = rep["phrase_words"]
        seen, again = set(), []
        for i in range(total - k + 1):
            if any(j in skip for j in range(i, i + k)):
                continue
            g = tuple(draft.words[i:i + k])
            if g in seen:
                again.append(" ".join(g))
            seen.add(g)
        rate = 1000 * len(again) / total
        rule("repetition.phrases", f"repeated {k}-word sequences per 1000 words", round(rate, 1),
             rate <= rep["repeated_phrases_per_1000_max"], f"<= {rep['repeated_phrases_per_1000_max']}",
             list(dict.fromkeys(again))[:3])
    if rep.get("identical_sentences_max") is not None:
        seen, again = set(), []
        for i in range(n):
            if lengths[i] < rep.get("sentence_min_words", 6) or is_allowed(i):
                continue
            key = " ".join(draft.tokens[i])
            if key in seen:
                again.append(draft.sents[i])
            seen.add(key)
        rule("repetition.sentences", "sentences said again, word for word", len(again),
             len(again) <= rep["identical_sentences_max"], f"<= {rep['identical_sentences_max']}",
             [short(s) for s in again[:3]])

    # ---- overlap with your earlier scripts (worst file counts)
    ea = config["earlier"] or {}
    if earlier:
        def worst(measure):
            return max((measure(old), old.name) for old in earlier)

        for k, key in ((8, "shared_8_words_max_pct"), (6, "shared_6_words_max_pct")):
            if ea.get(key) is None:
                continue
            mine = {tuple(draft.words[i:i + k]) for i in range(total - k + 1)
                    if not any(j in kept for j in range(i, i + k))}
            pct, name = worst(lambda old: 100 * len(mine & grams(old.words, k)) / max(1, len(mine)))
            old = next(o for o in earlier if o.name == name)
            rule(f"earlier.shared_{k}", f"{k}-word sequences shared with an earlier script (%)", round(pct, 1),
                 pct <= ea[key], f"<= {ea[key]}",
                 [f"{name}: {p}" for p in shared_passages([w if j not in kept else "\0" for j, w in enumerate(draft.words)], old.words, k)[:3]] if pct else [])
        if ea.get("shared_openings_max_pct") is not None:
            def openings(old):
                theirs = {tuple(t[:3]) for t in old.tokens}
                return 100 * sum(tuple(t[:3]) in theirs and not is_allowed(i) for i, t in enumerate(draft.tokens)) / n
            pct, name = worst(openings)
            rule("earlier.openings", "sentences that open with the same 3 words as an earlier script (%)",
                 round(pct, 1), pct <= ea["shared_openings_max_pct"], f"<= {ea['shared_openings_max_pct']}",
                 [f"worst file: {name}"])
        if ea.get("identical_sentences_max") is not None:
            theirs = {" ".join(t): o.name for o in earlier for t in o.tokens}
            same = [f"{theirs[' '.join(t)]}: {short(draft.sents[i])}" for i, t in enumerate(draft.tokens)
                    if len(t) >= rep.get("sentence_min_words", 6) and " ".join(t) in theirs and not is_allowed(i)]
            rule("earlier.sentences", "sentences copied from your earlier scripts", len(same),
                 len(same) <= ea["identical_sentences_max"], f"<= {ea['identical_sentences_max']}", same[:3])
        if ea.get("closing_overlap_below") is not None:
            last = draft.sents[-1]
            score, name = worst(lambda old: 0.0 if is_allowed(n - 1) else 1.0 if words(old.sents[-1]) == words(last) else overlap(last, old.sents[-1]))
            rule("earlier.closing", "closing sentence overlap with an earlier closing (0 to 1)", round(score, 2),
                 score < ea["closing_overlap_below"], f"< {ea['closing_overlap_below']}",
                 [f"yours: {short(last)}", f"worst file: {name}"])
        if ea.get("cta_overlap_below") is not None and cta_cfg.get("patterns"):
            hits = []
            top = 0.0
            for old in earlier:
                for j, names in cta_sentences(old, cta_cfg["patterns"]).items():
                    for i, mine in ctas.items():
                        if not names & mine or is_allowed(i):
                            continue
                        score = overlap(draft.sents[i], old.sents[j])
                        same_open = draft.tokens[i][:4] == old.tokens[j][:4]
                        top = max(top, score)
                        if score >= ea["cta_overlap_below"] or same_open:
                            hits.append(f"{old.name}: {short(draft.sents[i])}")
            rule("earlier.cta", "calls to action reused from an earlier script", len(set(hits)), not hits,
                 f"word overlap < {ea['cta_overlap_below']} and a different first four words",
                 list(dict.fromkeys(hits))[:3])

    # ---- copying against a reference text
    ref = config["reference"] or {}
    if references and ref.get("shared_passages_max") is not None:
        k = ref["copy_words"]
        found = []
        for other in references:
            found += [f"{other.name}: {p}" for p in shared_passages(draft.words, other.words, k)]
        rule("reference.copy", f"passages of {k} or more words shared with a reference text", len(found),
             len(found) <= ref["shared_passages_max"], f"<= {ref['shared_passages_max']}", found[:5])

    # ---- calls to action
    if cta_cfg.get("patterns"):
        pos = {i: 100 * draft.starts[i] / total for i in ctas}
        seconds = cta_cfg.get("none_in_first_seconds")
        if seconds is not None:
            limit = int(seconds * config["words_per_minute"] / 60)
            early = [short(draft.sents[i]) for i in sorted(ctas) if draft.starts[i] < limit]
            rule("cta.early", f"calls to action in the first {seconds} seconds (about {limit} words)", len(early),
                 not early, "0", early[:3])
        for key, pick, label in (("first_position_pct", min, "first"), ("last_position_pct", max, "last")):
            for name, window in (cta_cfg.get(key) or {}).items():
                if window is None:
                    continue
                where = [i for i in ctas if name in ctas[i]]
                if where:
                    i = pick(where)
                    rule(f"cta.{label}.{name}", f"{label} '{name}' call to action, position (%)", round(pos[i], 1),
                         window[0] <= pos[i] <= window[1], f"{window[0]} to {window[1]}", [short(draft.sents[i])])
                else:
                    rule(f"cta.{label}.{name}", f"{label} '{name}' call to action, position (%)", "none found",
                         False, f"{window[0]} to {window[1]}")
        if cta_cfg.get("moments") is not None:
            moments = [i for i in sorted(ctas) if i - 1 not in ctas]
            lo, hi = cta_cfg["moments"]
            rule("cta.moments", "call to action moments (sentences in a row count once)", len(moments),
                 lo <= len(moments) <= hi, f"{lo} to {hi}", [f"at {pos[i]:.0f}%: {short(draft.sents[i], 70)}" for i in moments])
        if cta_cfg.get("last_sentence_is_not_cta"):
            bad = (n - 1) in ctas
            rule("cta.closing", "last sentence is a call to action", "yes" if bad else "no", not bad, "no",
                 [short(draft.sents[-1])] if bad else [])
    return results


def shared_passages(mine, theirs, k):
    """Maximal stretches of `mine` whose every k-word window also occurs in `theirs`."""
    other = grams(theirs, k)
    spans = []
    for i in range(len(mine) - k + 1):
        if tuple(mine[i:i + k]) in other:
            if spans and i <= spans[-1][1]:
                spans[-1][1] = i + k
            else:
                spans.append([i, i + k])
    spans.sort(key=lambda s: s[0] - s[1])
    return [short(" ".join(mine[a:b]), 110) for a, b in spans]


def merge_config(user):
    config = json.loads(json.dumps(DEFAULTS))
    for key, value in user.items():
        if key not in config:
            raise InputError(f"unknown config key: {key}")
        if isinstance(config[key], dict) and isinstance(value, dict):
            unknown = set(value) - set(config[key])
            if unknown:
                raise InputError(f"unknown config key under {key}: {', '.join(sorted(unknown))}")
            config[key].update(value)
        else:
            config[key] = value
    return config


def collect(paths, exclude=None):
    files = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(x for x in p.iterdir() if x.suffix.lower() in (".txt", ".md"))
        elif p.is_file():
            files.append(p)
        else:
            raise InputError(f"not found: {p}")
    if exclude:
        files = [f for f in files if f.resolve() != Path(exclude).resolve()]
    return [Script(f) for f in files]


def calibrate(scripts, config):
    """The widest rhythm and CTA values seen in scripts you already approved."""
    r = config["rhythm"]
    rows = []
    for s in scripts:
        lengths = [len(t) for t in s.tokens]
        n = len(lengths)
        run = best = 1
        for i in range(1, n):
            run = run + 1 if s.tokens[i][0] == s.tokens[i - 1][0] else 1
            best = max(best, run)
        ctas = cta_sentences(s, config["cta"]["patterns"])
        rows.append({
            "average": len(s.words) / n,
            "short": 100 * sum(x <= r["short_words"] for x in lengths) / n,
            "long": 100 * sum(x >= r["long_words"] for x in lengths) / n,
            "longest": max(lengths),
            "run": best,
            "cta": {name: [100 * s.starts[i] / len(s.words) for i in sorted(ctas) if name in ctas[i]]
                    for name in config["cta"]["patterns"]},
            "moments": len([i for i in ctas if i - 1 not in ctas]),
        })
    out = {"rhythm": {
        "average_max": round(max(x["average"] for x in rows) + 0.05, 1),
        "short_share_min": int(min(x["short"] for x in rows)),
        "long_share_max": int(max(x["long"] for x in rows)) + 1,
        "longest_max": max(x["longest"] for x in rows),
        "same_first_word_run_max": max(x["run"] for x in rows),
    }, "cta": {"first_position_pct": {}, "last_position_pct": {}}}
    for key, index in (("first_position_pct", 0), ("last_position_pct", -1)):
        for name in config["cta"]["patterns"]:
            seen = [x["cta"][name][index] for x in rows if x["cta"][name]]
            if seen and len(seen) == len(rows):
                out["cta"][key][name] = [int(min(seen)), int(max(seen)) + 1]
            else:
                out["cta"][key][name] = None
    out["cta"]["moments"] = [min(x["moments"] for x in rows), max(x["moments"] for x in rows)]
    return out


def report(draft, results, earlier, references):
    print(f"{draft.name}: {len(draft.words)} words, {len(draft.sents)} sentences; "
          f"earlier scripts: {len(earlier)}, reference texts: {len(references)}")
    for x in results:
        print(f"{'PASS' if x['ok'] else 'FAIL'}  {x['rule']:<22} {x['label']}: {x['value']}  (limit {x['limit']})")
        if not x["ok"]:
            for line in x["evidence"]:
                print(f"        - {line}")
    failed = sum(not x["ok"] for x in results)
    skipped = []
    if not earlier:
        skipped.append("earlier-script overlap (--previous not given)")
    if not references:
        skipped.append("copy check (--reference not given)")
    print(f"RESULT {'FAIL' if failed else 'PASS'}: {len(results) - failed}/{len(results)} rules passed")
    if skipped:
        print("NOT CHECKED: " + "; ".join(skipped))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("draft", nargs="?", help="the script to check (.txt or .md)")
    ap.add_argument("--previous", nargs="+", default=[], metavar="PATH", help="your earlier scripts: files or folders")
    ap.add_argument("--reference", nargs="+", default=[], metavar="PATH", help="texts you must not copy from: files or folders")
    ap.add_argument("--config", help="JSON file that overrides the default limits")
    ap.add_argument("--allow", action="append", default=[], metavar="LINE", help="a line you repeat on purpose (repeatable)")
    ap.add_argument("--wpm", type=float, help="your narrator's words per minute")
    ap.add_argument("--json", action="store_true", help="print the results as JSON")
    ap.add_argument("--print-config", action="store_true", help="print the default limits and stop")
    ap.add_argument("--calibrate", nargs="+", metavar="PATH", help="suggest limits from approved scripts and stop")
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        if a.print_config:
            print(json.dumps(DEFAULTS, indent=2))
            return 0
        user = {}
        if a.config:
            try:
                user = json.loads(Path(a.config).read_text(encoding="utf-8-sig"))
            except (OSError, ValueError) as e:
                raise InputError(f"cannot read the config: {e}")
        config = merge_config(user)
        if a.wpm:
            config["words_per_minute"] = a.wpm
        if a.calibrate:
            scripts = collect(a.calibrate)
            if not scripts:
                raise InputError("no .txt or .md files to calibrate from")
            print(json.dumps(calibrate(scripts, config), indent=2))
            if len(scripts) < 3:
                print(f"note: only {len(scripts)} script(s); these ranges are too narrow to trust", file=sys.stderr)
            return 0
        if not a.draft:
            ap.error("give a draft to check, or use --calibrate or --print-config")
        draft = Script(a.draft)
        earlier = collect(a.previous, exclude=a.draft)
        references = collect(a.reference)
        if a.previous and not earlier:
            raise InputError("--previous holds no earlier script")
        if a.reference and not references:
            raise InputError("--reference holds no text")
        results = lint(draft, earlier, references, config, a.allow)
    except InputError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except re.error as e:
        print(f"error: bad CTA pattern in the config: {e}", file=sys.stderr)
        return 2
    except (TypeError, ValueError, KeyError, AttributeError, IndexError) as e:
        print(f"error: bad value in the config or input ({type(e).__name__}: {e})", file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(results, indent=2, ensure_ascii=False))
    else:
        report(draft, results, earlier, references)
    return 1 if any(not x["ok"] for x in results) else 0


if __name__ == "__main__":
    sys.exit(main())
