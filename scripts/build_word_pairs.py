"""Builds `src/tessellate/data/word_pairs.json`: which words stand beside which, for `ai/line_reading.py` (L-chat-3247).

    PYTHONPATH=src python scripts/build_word_pairs.py eng_sentences.tsv.bz2

Two sources: Tatoeba's English sentences (CC BY 2.0, https://tatoeba.org, the weekly export
https://downloads.tatoeba.org/exports/per_language/eng/eng_sentences.tsv.bz2), and this app's own words, the Help
topics and what each act is asked with, counted `APP_WEIGHT` times over so "tick off" and "shopping list" are known.
Only counts are kept, never a sentence. A pair a sentence writes in one spelling ("favorite", "mom") counts for the
other one too, so neither side of the Atlantic is corrected towards the other.

The file: `{"after": {word: "k the a;h my"}}`, for each word the words written after it, grouped by how often
(a letter for twice the base-2 logarithm of the count). `""` holds how often each word is written at all, `<s>` a
sentence's start, `</s>` its end and `<num>` any figure.
"""

from __future__ import annotations

import bz2
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "src" / "tessellate" / "data" / "word_pairs.json"
#: A pair met less often than this in two million sentences says nothing a word's own count does not.
MIN_PAIR, MIN_WORD, APP_WEIGHT, OPENING_WEIGHT = 20, 25, 12, 30_000
_TOKEN = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?|\d[\d:.,/]*|[.?!;:,()]")
LEVELS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOP"
#: Always written with a capital, and typed without one by a person in a hurry.
CALENDAR = frozenset(
    "monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december "
    "christmas easter english i i'm i'll i've i'd".split())
TWINS = {"mom": "mum", "mom's": "mum's", "moms": "mums", "mommy": "mummy"}


def _twins() -> dict[str, str]:
    from tessellate.ai import variants

    twins = dict(TWINS)
    for a, b in variants.pairs().items():
        if isinstance(b, str):
            twins.setdefault(a, b)
    return twins | {b: a for a, b in twins.items()}


def _count(text: str, words: Counter, low: Counter, pairs: Counter, weight: int = 1) -> None:
    before = "<s>"
    for token in _TOKEN.findall(text):
        if token in ".?!;:,()":
            if before != "<s>":
                pairs[before, "</s>"] += weight
                before = "<s>"
            continue
        word = "<num>" if token[0].isdigit() else token.lower().replace("’", "'")
        if before == "<s>":
            words["<s>"] += weight
        else:
            low[word, token[0].isupper()] += weight
        words[word] += weight
        pairs[before, word] += weight
        before = word
    if before != "<s>":
        pairs[before, "</s>"] += weight


def _sentences(path: Path) -> tuple[Counter, Counter, Counter]:
    words, low, pairs = Counter(), Counter(), Counter()
    with bz2.open(path, "rt", encoding="utf-8") as lines:
        for line in lines:
            _count(line.rstrip("\n").split("\t")[-1], words, low, pairs)
    return words, low, pairs


def _app_texts() -> list[str]:
    from tessellate.ai import act_registry, spelling
    from tessellate.ai.help_topics_core import HELP_TOPICS

    out = [f"{t.get('title') or ''}. {t['body']} {'. '.join(t.get('keywords') or [])}." for t in HELP_TOPICS]
    out += [f"{act.label}. {act.example}. {act.verb}." for act in act_registry.ACTS.values()]
    #: The help quotes typos the app puts right: a quoted phrase with a word that is none is left out.
    quoted = re.compile(r'"([^"\n]{1,80})"')
    return [quoted.sub(lambda m: f". {m[1]}. " if all(spelling.is_word(w) for w in re.findall(r"[a-z]+", m[1].lower())) else ". ", text) for text in out]


def _opening_words() -> set[str]:
    """What a line typed here begins with far oftener than a sentence in a book: an asking word or an act's verb."""
    from tessellate.ai import act_registry, question_noise

    first = {(act.example or act.verb).split(" ")[0].lower() for act in act_registry.ACTS.values() if act.example or act.verb}
    return {w for w in first | set(question_noise.ASKING) if w.isalpha()}


def _short_forms(words: Counter, pairs: Counter) -> set[str]:
    """Units and the app's own words that no word list has ("oz", "km", "ollama"), and short forms seldom met in prose."""
    from tessellate.ai import recognise_units, spelling

    units = {n for n in recognise_units.UNITS if n.isalpha() and n.isascii() and 1 < len(n) < 5}
    listed = {w for w in units if spelling.is_word(w) or w in spelling.short_english()}
    short = {w for w in units - listed | spelling.KNOWN_SHORT if words[w] < 5000}
    own = {w for w, n in spelling._app_counts().items() if n >= 3 and w not in spelling.english() and w not in words.keys() - {w for w, c in words.items() if c < 1000}}
    #: "btu" is oftener "but" with two letters swapped than a unit of heat.
    slips = {w for w in short if any(words[w[:i] + w[i + 1] + w[i] + w[i + 2:]] > 50_000 for i in range(len(w) - 1))}
    #: A command run together ("/thisweek") is two words anywhere else.
    slips |= {w for w in own if any(pairs[w[:i], w[i:]] > 500 for i in range(1, len(w)))}
    return (short | own) - slips


def _rare_names(words: Counter, low: Counter) -> set[str]:
    """Words no list has and nobody wrote small, met three times or more ("Theo", "Liam"; ten for three letters), but the likely slips of a common one."""
    from tessellate.ai import line_reading, question_noise, spelling

    said = set(spelling.CONTRACTION_STEMS) | set(question_noise.SLANG)

    def slip(word: str) -> bool:
        return any(cost < 9.0 and words[made] > 5000 for made, cost in line_reading._one_slip(word))

    met = {w for w, n in words.items() if n >= (3 if len(w) > 3 else 10) and len(w) > 2 and w.isalpha() and w.isascii() and 20 * low[w, False] <= low[w, True]}
    return {w for w in met - CALENDAR - said if not spelling.is_word(w) and not slip(w)}


def build(path: Path) -> dict:
    from tessellate.ai import spelling

    words, low, pairs = _sentences(path)
    for text in _app_texts():
        _count(text, words, low, pairs, APP_WEIGHT)
    for word in _opening_words():
        for key in (words, low):
            key["<s>" if key is words else (word, False)] += OPENING_WEIGHT
        words[word] += OPENING_WEIGHT
        pairs["<s>", word] += OPENING_WEIGHT
    twins = _twins()
    for word in [w for w in words if w in twins]:
        words[twins[word]] = max(words[twins[word]], words[word])
        low[twins[word], False] = max(low[twins[word], False], low[word, False])
    for (a, b), n in list(pairs.items()):
        for x, y in ((twins.get(a), b), (a, twins.get(b)), (twins.get(a), twins.get(b))):
            if x and y:
                pairs[x, y] = max(pairs[x, y], n)
    #: A word nearly always written with a capital is a name ("Tom"): never what a slip is read as.
    named = {w for w in words if low[w, True] > 4 * low[w, False]} - CALENDAR
    listed = spelling.short_english() | spelling.KNOWN_SHORT | {"a", "i"}  # `is_word` knows no word of three letters
    kept = {w for w, n in words.items() if n >= MIN_WORD and w not in named and ("'" in w or w in listed or spelling.is_word(w))} | {"<s>", "<num>"}
    rows: dict[str, dict[int, list[str]]] = defaultdict(lambda: defaultdict(list))
    for (a, b), n in pairs.items():
        if n >= MIN_PAIR and a in kept and (b in kept or b == "</s>"):
            rows[a][round(2 * math.log2(n))].append(b)
    for word in kept:
        rows[""][round(2 * math.log2(words[word]))].append(word)
    after = {a: ";".join(f"{LEVELS[level]} {' '.join(sorted(row[level]))}" for level in sorted(row, reverse=True)) for a, row in sorted(rows.items())}
    stands = {w for w in named - spelling.KNOWN_SHORT if words[w] >= 2 * MIN_WORD and w.isalpha()} | _short_forms(words, pairs)
    stands |= _rare_names(words, low)
    #: Two letters ("ow", "um", "id") are oftener a common word with one missed.
    names = sorted(w for w in stands if len(w) > 2 or not any(words[w[:i] + c + w[i:]] > 5_000 for i in range(3) for c in "abcdefghijklmnopqrstuvwxyz"))
    return {"source": "Tatoeba English sentences (CC BY 2.0, tatoeba.org) and this app's help; built by scripts/build_word_pairs.py", "names": " ".join(names), "after": after}


if __name__ == "__main__":
    made = build(Path(sys.argv[1]))
    OUT.write_text(json.dumps(made, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(OUT, OUT.stat().st_size, "bytes;", len(made["after"]), "words")
