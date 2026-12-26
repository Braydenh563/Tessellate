"""The realiser's last check on a sentence the composer built from a note's clause (L-chat-478).

The composer audit 2026-12-12 found templates that took a raw clause and cut or wrapped it into a broken
sentence: "send the report to Dana by, from your note", "a cloud computing: 24 November", "you wrote that what
if ...", "systems.\".", "no amounts spent on will Japan", "a temperature for about lasagne". A sentence either
passes `broken` or its caller says the note's own words, quoted whole (`quoted`).
"""

from __future__ import annotations

import re

#: Each pattern names the fault it finds, for the test that reads them aloud.
_FAULTS: tuple[tuple[str, re.Pattern[str]], ...] = (
    #: A preposition left with nothing after it: "draft to Dana by, from your note".
    ("dangling preposition", re.compile(r"\b(?:by|to|for|with|from|of|at|about|into|than)\s*[,;](?:\s|$)|\b(?:by|with|from|of|into|than)\s*\.(?:\s|$)", re.I)),
    #: An article on a label the note wrote with a colon: "has a cloud computing: 24 November".
    ("article before a label", re.compile(r"\bhas\s+an?\s+[a-z][\w ]{0,40}:\s+\S", re.I)),
    #: A question or a clause of its own put after "that": "you wrote that what if voice memos ...".
    ("that before a question word", re.compile(r"\bthat\s+(?:what|how|why|whether|which)\b", re.I)),
    #: A stop after a stop: "your systems.\"." or "Done..": an ellipsis is three.
    ("doubled stop", re.compile(r"(?<!\.)[.!?][\"”’']?\.(?!\.)")),
    #: A helping verb or a second preposition where the thing should be: "spent on will Japan", "for about lasagne".
    ("no thing after a preposition", re.compile(
        r"\b(?:on|for|about)\s+(?:will|would|did|does|do|could|should|can|cook|make|bake)\b"
        r"|\bfor\s+about\s+(?![\d$£€]|a\b|an\b|one\b|two\b|three\b|four\b|five\b|six\b|seven\b|eight\b|nine\b|ten\b|half\b)", re.I)),
)


def faults(sentence: str) -> list[str]:
    """The names of the faults in `sentence`, an empty list when it reads whole."""
    text = sentence or ""
    found = [name for name, pattern in _FAULTS if pattern.search(text)]
    if text.count('"') % 2 or text.count("“") != text.count("”"):
        found.append("stray quote mark")
    return found


def broken(sentence: str) -> bool:
    """Whether `sentence` has one of the faults a clause cut into a template leaves."""
    return bool(faults(sentence))


def quoted(words: str, lead: str = "you wrote") -> str:
    """The note's own words quoted whole after `lead`, its end stop and any stray quote mark off:
    the plain line a broken one falls back to."""
    said = re.sub(r"[\"“”]", "", (words or "").strip()).rstrip(" .")
    return f"{lead} “{said}”"


#: Lines a mend leaves alone: a list item, a heading, a table row or a link, whose marks are not prose.
_NOT_PROSE = re.compile(r"^\s*(?:[-*#|>]|\d+\.\s)|\]\(#")
_LABEL = re.compile(r"^(\*\*[^*\n]{1,40}:\*\*\s*)")


def _words(text: object) -> set[str]:
    return set(re.findall(r"[a-z0-9']+", str(text or "").lower()))


def _source_for(line: str, rows: list[dict]) -> tuple[dict, str] | None:
    """The cited row a broken line was built from (the one sharing most of its words, three at least) and the
    words of every row of that note the line holds, in the note's order: a quote is the note's words whole."""
    words = _words(line)
    scored = [(len(words & _words(r.get("source"))), i) for i, r in enumerate(rows) if r.get("source")]
    best = max(scored, default=(0, -1))
    if best[0] < 3:
        return None
    row = rows[best[1]]
    same = [r for r in rows if r.get("source") and r.get("note_id") == row.get("note_id") and len(words & _words(r["source"])) >= 3]
    same.sort(key=lambda r: r.get("start") or 0)
    source = " ".join(dict.fromkeys(str(r["source"]).strip() for r in same or [row]))
    #: The line may say more of the note than its rows cite ("... goals. You fall to ... systems."): from the cited words on.
    plain = re.sub(r"[\"“”]", "", line)
    at = plain.find(re.sub(r"[\"“”]", "", source).rstrip(" ."))
    return row, (plain[at:] if at >= 0 else source)


def _lead(note_id: object, notes: dict) -> str:
    """"Your Legs day note says", or "Your note “Go to the gym…” says": the note named, never bare (L-chat-620)."""
    from tessellate.ai import composer_digest_sentences, composer_frame

    note = notes.get(note_id)
    if note is None:
        return "Your note says"
    title = composer_frame._title_of(str(note.get("content") or "").strip())  # noqa: SLF001
    said = composer_digest_sentences._note_called(title) if title else "your note " + composer_frame.name_of(note).replace('"', "")  # noqa: SLF001
    return f"{said[:1].upper()}{said[1:]} says"


def _mended(line: str, rows: list[dict], notes: dict) -> str | None:
    """`line` said as the note's own words when it is broken and its row is known, else None."""
    if not line.strip() or _NOT_PROSE.search(line) or not broken(line):
        return None
    found = _source_for(line, rows)
    if found is None:
        return None
    row, source = found
    label = (_LABEL.match(line) or [""])[0]
    said = label + quoted(source, _lead(row.get("note_id"), notes)) + ("" if source.rstrip(" \"”").endswith(("?", "!")) else ".")
    if broken(said):
        return None
    row["sentence"] = said[len(label):]
    return said


def mend(result: dict, notes: list[dict] | None = None) -> dict:
    """Each broken prose line of a composed answer said as the note's words it was cut from, quoted whole:
    a sentence is quoted whole or rebuilt from typed slots, never a template around a raw clause (L-chat-478)."""
    text, rows = result.get("text"), result.get("grounding") or []
    if not isinstance(text, str) or not rows:
        return result
    by_id = {n.get("id"): n for n in notes or () if isinstance(n, dict)}
    lines = text.split("\n")
    for i, line in enumerate(lines):
        if (said := _mended(line, rows, by_id)) is not None:
            lines[i] = said
    result["text"] = "\n".join(lines)
    return result
