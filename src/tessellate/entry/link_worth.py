"""Whether the reason two notes are linked says something a person would act on (L-chat-8506).

The rule, in full. A reason earns its line when it holds a fact, not the bare claim that there is an overlap:

1. **It is whole.** One that was cut ("...") is not shown.
2. **It holds a word of its own** ("the flour it needs"); one that claims an overlap ("both", "share", "similar", "related")
   holds a name, a number, quoted words or two of its own ("both mention Sarah" stays, "both reference a student" goes).
   Not its own: the words of the claim, linking words, kinds of thing ("student", "topic", "project"),
   the linked note's own title again. "What could move the launch date" stays, "Same subject" goes.
3. A shared tag, a shared day or category, and "similar in meaning" never count, whoever wrote them.

`line_about` finds what is better than any reason: the sentence of a note that names the other thing, in the person's
own words. `api/chat_related.py` picks and orders the links with these two; `api/chat_elsewhere.py` does the same for
what holds the words of a question no note answered, with `line_holding`.

Pure: no database, no model.
"""

from __future__ import annotations

import re

from tessellate.core.database import plain_reason
from tessellate.entry import link_wording

#: A sentence longer than this is a paragraph under a title, not a line.
LINE_CHARS = 160

_OVERLAP = re.compile(
    r"\b(?:both|shar(?:e|es|ed|ing)|similar(?:ly|ity)?|relat(?:e|es|ed|ing)|(?:in )?common|each other|overlap\w*|(?:the )?two notes"
    r"|connect(?:s|ed|ion)|link(?:s|ed)?|same (?:topic|subject|theme|idea|area|kind|thing|person|project))\b", re.I)
#: What `link_wording` writes about the notes' filing, and its two forms that `line_about` says better.
_FILING = re.compile(r"^(?:both )?tagged\b|^shares? (?:the|a) tag\b|^written .*(?:apart|same day)|^similar in meaning|^“[^”]*” names “|^says “", re.I)
_KINDS = frozenset(
    """student person people someone project task work job meeting topic subject theme idea concept document entry page file date day event
    place location information content detail reference mention discuss describe contain concern involve include cover focus talk talks
    refer deal regard regarding same similar related general various several certain specific particular study activity process method
    technique approach aspect issue matter area field item list plan goal thing something anything context use used using""".split()
)
_WORD = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
_QUOTED = re.compile(r"[“\"]([^”\"]{2,})[”\"]")
_CAPITAL = re.compile(r"[^\W\d_]\w*")


def own_words(text: str) -> set[str]:
    """The words of `text` that say something: no linking word, no kind of thing, plurals folded."""
    out = set()
    for word in _WORD.findall(text.casefold()):
        word = word.replace("’", "'").removesuffix("'s").replace("'", "")
        single = word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word
        if (len(word) > 2 or word.isdigit()) and not {word, single} & (link_wording.LINKING_WORDS | _KINDS):
            out.add(single)
    return out


def names_in(reason: str) -> list[str]:
    """The names, numbers and quoted words a reason holds; its own first capital is grammar."""
    names = [found.strip() for found in _QUOTED.findall(reason)]
    for index, match in enumerate(re.finditer(r"\S+", reason)):
        word = match.group().strip("“”\"'’.,;:!?()")
        if any(c.isdigit() for c in word) or (index and _CAPITAL.fullmatch(word) and word[0].isupper() and own_words(word)):
            names.append(word)
    return names


def _is_cut(reason: str) -> bool:
    return reason.endswith(("…", "..."))


def is_overlap(reason: str) -> bool:
    """Whether a reason says only that two notes share something."""
    return bool(_OVERLAP.search(reason))


def substance(reason: str) -> set[str]:
    """The words of its own a reason holds besides the claim that there is an overlap."""
    return own_words(_OVERLAP.sub(" ", reason))


def said(reason: str | None, title: str = "") -> str:
    """`reason` as a line to show under the note called `title`, or "" when it says nothing worth reading."""
    text = " ".join((plain_reason(reason) or "").split())
    if not text or _is_cut(text):
        return ""
    if not re.search(r"[A-Za-z]", text):  # a script this rule has no words for: taken as written
        return text.rstrip(".") if len(text) > 3 else ""
    kept = [part for part in text.rstrip(".").split("; ") if _says(part, own_words(title))]
    out = "; ".join(kept)
    return out[:1].upper() + out[1:]


def _says(part: str, title: set[str]) -> bool:
    if _FILING.search(part):
        return False
    named = set().union(*(own_words(name) for name in names_in(part))) - title
    return bool(named) or len(substance(part) - title) >= (2 if is_overlap(part) else 1)


def _lines(text: str, title: str) -> list[str]:
    """The whole sentences of `text` short enough for a line, without the heading: its own title is no sentence about anything."""
    lines = (" ".join((plain_reason(sentence) or "").split()) for sentence in link_wording.sentences(text))
    return [x for x in lines if len(x) <= LINE_CHARS and "|" not in x and "://" not in x and x.casefold() != title.strip().casefold()]


def line_about(text: str, name: str, title: str = "") -> str:
    """The first whole sentence of `text` that holds `name` and says something besides it, or "".
    `title` is what the note itself is called."""
    name = name.strip()
    if len(name) < 3:
        return ""
    holds = re.compile(rf"(?<!\w){re.escape(name)}(?!\w)", re.I)
    return next((x for x in _lines(text, title) if holds.search(x) and len(own_words(holds.sub(" ", x))) >= 2), "")


def held(text: str, words: list[str]) -> set[str]:
    """Which of `words` begin a word of `text`: "kiln" is in "kilns", "art" is not in "part"."""
    return {word for word in words if re.search(rf"(?<!\w){re.escape(word)}", text, re.I)}


def line_holding(text: str, words: list[str], title: str = "") -> str:
    """The sentence of `text` that holds the most of `words`, the first among equals, or ""."""
    best = max(_lines(text, title), key=lambda x: len(held(x, words)), default="")
    return best if held(best, words) else ""
