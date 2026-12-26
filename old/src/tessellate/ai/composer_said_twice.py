"""One thing said once in an answer (audit c1, 2026-12-22): "Rent is $2,150 a month, due on the 1st, written today.
Also: Rent is $2,150 a month, due on the 1st." and "You wrote “Worth rereading”." three times running.

Two notes that hold the same words are one line, cited to both. Lines are compared by the words they show, less the
frame the app put round them, and only as a run in the same order: "Sam paid Priya" is not "Priya paid Sam", and
"the gate code is not 4471" is not "the gate code is 4471"."""

from __future__ import annotations

from tessellate.core.lazyre import lazy_compile

_LINK = lazy_compile(r"\[([^\]\n]*)\]\(#/[^)\n]*\)")
#: What the app says before a note's words ("You wrote that", "**Also:**", "From your rent note:").
_FRAME = lazy_compile(
    r"^\W*(?:also\W+)?(?:you (?:wrote|noted|mentioned|put|said|jotted)(?: down)?(?: that)?\b|(?:from )?your [^:“”\n]{1,60}? note(?: says)?\b|it also says\b)?")
_STAMP = lazy_compile(r",? written (?:today|yesterday|on [^,.\n]{3,24})\W*$")
_TOKEN = lazy_compile(r"[^\W_]+(?:[.,:'’-][^\W_]+)*")
#: Words a rewrite adds or swaps; "was", "not" and "no" change what is said, so they stay.
_LIGHT = frozenset("a an the is are and that i you my your".split())
#: The longer line says the opposite, or takes it back: both stay.
_TURNS = frozenset("not no never none without cancelled canceled except unless".split())
#: Two words held alike by both are the same line; a line inside a longer one needs three to be more than a name.
_ENOUGH = 3


def shown(line: str) -> tuple[str, ...]:
    """The words of `line` that came from a note, in order."""
    text = _LINK.sub(r"\1", line).lower()
    text = _STAMP.sub("", _FRAME.sub("", text, count=1))
    return tuple(w for w in _TOKEN.findall(text) if w not in _LIGHT)


def _within(short: tuple[str, ...], long: tuple[str, ...]) -> bool:
    """Whether `long` says `short` word for word, and nothing in it turns that round."""
    if short == long:
        return len(short) > 1
    n = len(short)
    at = next((i for i in range(len(long) - n + 1) if long[i : i + n] == short), -1) if n >= _ENOUGH else -1
    return at >= 0 and not _TURNS & set(long[:at] + long[at + n :]) and not any(w.endswith(("n't", "n’t")) for w in long)


def _bullets_once(line: str) -> str:
    """A list whose bullets say the same thing twice, with the repeat gone."""
    seen: list[tuple[str, ...]] = []
    kept = []
    for row in line.split("\n"):
        words = shown(row) if row.startswith("- ") and "](#/" not in row else ()
        if words and any(words == s and len(s) > 1 for s in seen):
            continue
        seen.append(words)
        kept.append(row)
    return "\n".join(kept)


def _cite_kept(rows: list[dict], gone: str, kept: str) -> None:
    """The dropped line's notes stand behind the line that stayed."""
    held = next((str(r["sentence"]) for r in rows if r.get("sentence") and str(r["sentence"]) in kept), kept)
    for row in rows:
        said = str(row.get("sentence") or "")
        if said and said in gone and said not in kept:
            row["sentence"] = held


def once(shelves: list[list[str]], rows: list[dict]) -> None:
    """Drop from `shelves` (lists of lines, in the order told) each line another one already says. The first line of
    an answer stays whatever follows it; between two later ones the fuller stays."""
    told: list[tuple[list[str], str, tuple[str, ...]]] = []
    for lines in shelves:
        for line in list(lines):
            lines[lines.index(line)] = _bullets_once(line)
        for line in list(lines):
            words = shown(line) if "\n" not in line else ()
            by = next((t for t in told if words and _within(words, t[2])), None)
            if by:
                lines.remove(line)
                _cite_kept(rows, line, by[1])
                continue
            for old in [t for t in told[1:] if t[2] and _within(t[2], words)]:
                old[0].remove(old[1])
                told.remove(old)
                _cite_kept(rows, old[1], line)
            told.append((lines, line, words))
