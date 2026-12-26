"""The one-line gist on a long note's card, with no model (CHAT_PLAN B22).

A note of a few paragraphs shows its first lines clamped; the gist says what
it is about in under 90 characters, taken from the note's own first sentence
of prose (a heading, a list item or a quoted block is not the gist). Never a
word the note does not hold. A short note returns "": its card shows it whole.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

from tessellate.core import note_marks


#: A note shorter than this is read whole on its card; it needs no gist.
MIN_CHARS = 280
#: The line stays under this many characters, the plan's gate ("under 90").
MAX_CHARS = 89

_NOT_PROSE = re.compile(r"^\s*(?:#|[-*+]\s|\d+[.)]\s|>|```|!?\[|\|)")


def _prose_sentences(text: str) -> Iterator[str]:
    """Each sentence, never run on over a heading, a list or a blank line: "Serves 4" and the tip under the last
    step read as one sentence, "Serves 4 Wet your hands first."
    """
    from tessellate.ai import composer_tidy

    run: list[str] = []
    for line in [*text.split("\n"), ""]:
        if line.strip() and not _NOT_PROSE.match(line):
            run.append(line)
        elif run:
            yield from composer_tidy.sentences("\n".join(run))
            run = []


def gist(content: str) -> str:
    """The first sentence of prose, cut to `MAX_CHARS` on a word; "" for a note too short to need one."""
    text = note_marks.FRONT_MATTER.sub("", str(content or "").replace("\r\n", "\n"))
    if len(text) < MIN_CHARS:
        return ""
    for sentence in _prose_sentences(text):
        words = sentence.split()
        if len(words) < 4:
            continue
        line = " ".join(words)
        if len(line) <= MAX_CHARS:
            return line
        cut = line[: MAX_CHARS - 1].rsplit(" ", 1)[0].rstrip(",;:- ")
        return f"{cut}…"
    return ""
