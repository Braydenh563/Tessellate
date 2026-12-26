"""Verify an agent answer against its sources before it is final (H2).

AGENT_SKILLS_REFORM, "Harness robustness", phase H2: a numeric or named claim
in the answer that no tool result, quoted note or the user's own words
contain is flagged the way an unsupported act is (`agent.unsupported_claims`
is the shape copied). No second model round: a small model asked "are you
sure?" agrees with whatever it said, and the check is the one thing in the
turn that cannot hallucinate, because it only ever looks for a string.

**Precision over recall, deliberately.** A false flag tells the user a true
answer may be wrong, which costs more trust than a missed one, so a claim is
only what can be checked mechanically: a number (a count, a time, a date, an
amount) and a capitalised name in the middle of a sentence. A sentence-initial
word, a month, a weekday and the app's own nouns are never names. A number is
backed by the same number anywhere in the sources, by the length of a list a
tool returned ("3 notes" from three results), or by a month the sources name.
`tests/fixtures/chat/source_check_cases.json` is the measure (twenty answers,
twelve true): see `tests/test_source_check.py`.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, time

from tessellate.ai import figure_match, recognise, utilities
from tessellate.ai.recognise_units import without_clock_style
from tessellate.core.config import loaded_user_now
from tessellate.core.calendar_words import MONTHS_LOWER, MONTHS_SHORT_LOWER, WEEKDAYS_LOWER

_MONTH_ABBR = {m[:3]: i + 1 for i, m in enumerate(MONTHS_LOWER)}

#: Never a claim about the notebook: calendar words, the app's own nouns and
#: words a reply capitalises for emphasis or as a heading.
_NOT_NAMES = frozenset(
    {
        *MONTHS_LOWER,
        *MONTHS_SHORT_LOWER,
        *WEEKDAYS_LOWER,
        "mon", "tue", "tues", "wed", "thu", "thur", "thurs", "fri", "sat", "sun",
        "today", "tomorrow", "yesterday", "i", "i'm", "i've", "i'll", "i'd", "ok", "okay",
        #: "Atlas's answer" is the fallback note's own name for the assistant (z69 on CI).
        "atlas's", "tessellate",
        "ai", "atlas", "memorymap", "notes", "note", "chat", "graph", "library",
        "settings", "timeline", "whiteboard", "documents", "document", "reminders",
        "reminder", "inbox", "ask", "agent", "skills", "skill", "tags", "tag",
        "categories", "category", "pinned", "favourites", "markdown", "am", "pm",
        "utc", "pdf", "url", "faq", "todo", "to-do", "dr", "mr", "mrs", "ms",
    }
)

#: A number may sit against its unit ("120kg", "10k", "5x5", "2h50"): it
#: starts after a non-word or after a digit and a letter, and ends where the
#: digits do (Brief 68: "120kg" and "10k" in a model's answer were never
#: checked, and "5x5" in a note backed no 5).
_STARTS = r"(?:(?<![\w.])|(?<=\d[a-zA-Z]))"
_NUMBER = re.compile(_STARTS + r"(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?(?:st|nd|rd|th)?(?![\d])")
_WORD = re.compile(r"[A-Za-z][A-Za-z'\-]*")
_COMPOUND = re.compile(
    _STARTS + r"\d[\d,]*(?:\.\d+)?(?:[:/\-]\d[\d,]*(?:\.\d+)?)*(?:st|nd|rd|th)?(?![\d])"
)
#: Leaked bookkeeping (H3 strips it) and markdown list numbering are not claims.
#: "the 24 hour clock" is not a figure from the notes either; `without_clock_style` takes it out (L-chat-409).
_IGNORED = re.compile(
    r"(?m)^[^\S\n]*(?:\d+[.)]|[-*+])\s+|\[\d+\]|\bnote (?:id\s*)?#?\d+\b|\bid[:=]?\s*\d+\b",
    re.IGNORECASE,
)
_SENTENCE_START = re.compile(r"(?:^|[.!?:;]\s+|\n\s*(?:[-*+]|\d+[.)])?\s*|\(\s*|[\"“]\s*)$")


#: A claim that is only figures: a day, a time, a date, a count.
_FIGURES = re.compile(r"^[\d:/\-.,]+(?:st|nd|rd|th)?$")


_CLOCK_DAY = re.compile(r"the current date and time is (\d{4}-\d\d-\d\d)")
_ISO_DAY = re.compile(r"(?<!\d)(\d{4}-\d\d-\d\d)(?!\d)")
#: A clock time in the sources, on either clock: "3:30 pm" and "15:30" are one time.
_TIME12 = re.compile(r"(?<![\d:])(1[0-2]|0?[1-9])(?::[0-5]\d)?\s?([ap])\.?m\b")
_TIME24 = re.compile(r"(?<![\d:])(1[3-9]|2[0-3]|00?):[0-5]\d(?![\d:])")


def _number_key(whole: str, fraction: str | None) -> str:
    whole = whole.replace(",", "").lstrip("0") or "0"
    fraction = (fraction or "").rstrip("0")
    return f"{whole}.{fraction}" if fraction else whole


class Sources:
    """Everything an answer may draw on this turn: lower-cased text and the
    numbers in it, with each tool result's list lengths."""

    def __init__(self, texts: list[str], question: str = ""):
        self.computed = recognise.asks_computed(question or "")
        self.texts = texts
        self._held: figure_match.Held | None = None
        self.text = "\n".join(texts).lower()
        self.words = set(re.findall(r"[a-z][a-z'\-]*", self.text))
        self.numbers = {_number_key(w, f) for w, f in _NUMBER.findall(self.text)}
        #: "2026-10-30T17:00:00" holds 30, 10 and 17 as their own figures.
        self.numbers.update(_number_key(part, None) for part in recognise.iso_figures(self.text))
        for word in self.words:
            month = _MONTH_ABBR.get(word[:3]) if word in MONTHS_LOWER or word in _MONTH_ABBR else None
            if month:
                self.numbers.add(str(month))
        self.numbers |= utilities.numbers_in_words(self.text)
        for text in texts:
            self._list_lengths(text)
        self._day_gaps()
        self._other_clock()

    def _day_gaps(self) -> None:
        """"in 5 days" and "2 weeks ago" are the date's own figures: the days between the clock's today and a
        date the sources hold are said, so they are not unbacked (W8 found-not-fixed)."""
        clock = _CLOCK_DAY.search(self.text)
        if not clock:
            return
        try:
            today = date.fromisoformat(clock.group(1))
            days = {date.fromisoformat(d) for d in _ISO_DAY.findall(self.text)}
        except ValueError:
            return
        for day in days:
            gap = abs((day - today).days)
            self.numbers.add(str(gap))
            if gap and gap % 7 == 0:
                self.numbers.add(str(gap // 7))

    def _other_clock(self) -> None:
        """A time the sources hold backs its hour on the other clock: the question's "3:30 pm" backs "15:30"
        (a held "24 hour time" asks the model to say it so, and the check threw the right answer away,
        L-chat-409), and a note's "19:00" backs "7pm"."""
        for hour, mark in _TIME12.findall(self.text):
            self.numbers.add(str(int(hour) % 12 + (12 if mark == "p" else 0)))
        for hour in _TIME24.findall(self.text):
            self.numbers.add(str(int(hour) % 12 or 12))

    def names(self, word: str) -> bool:
        """Whether they hold a name, its possessive aside ("Heatwise's")."""
        return word in self.words or word.removesuffix("'s") in self.words

    def in_another_form(self, text: str, start: int, end: int) -> bool:
        """Whether the figure at `start` to `end` of an answer says what they hold in other words ("30k", £30,000)."""
        if self._held is None:
            clock = _CLOCK_DAY.search(self.text)
            self._now = datetime.combine(date.fromisoformat(clock[1]), time(12)) if clock else loaded_user_now()
            self._held = figure_match.Held(self.texts, self._now)
        said = [f for f in figure_match.figures(text, self._now) if f.start < end and start < f.end]
        return bool(said) and all(self._held.backs(f) for f in said)

    def _list_lengths(self, text: str) -> None:
        try:
            value = json.loads(text)
        except (TypeError, ValueError):
            return
        stack = [value]
        while stack:
            item = stack.pop()
            if isinstance(item, list):
                self.numbers.add(str(len(item)))
                stack.extend(item)
            elif isinstance(item, dict):
                stack.extend(item.values())


def sources_from_messages(messages: list[dict]) -> Sources:
    """The user's words, the notes in the prompt and every tool result; never
    the system prompt (its numbers are the app's) nor the model's own replies
    (a claim cannot back itself)."""
    texts = [
        str(m.get("content") or "")
        for m in messages[1:]
        if m.get("role") in ("user", "tool")
    ]
    texts += prompt_clock(messages)
    asked = next((str(m.get("content") or "") for m in reversed(messages) if m.get("role") == "user"), "")
    return Sources(texts, asked)


def prompt_clock(messages) -> list[str]:  # noqa: ANN001
    """The date the prompt's clock gave the model, the app's own fact: "today, 4 November" is backed, where the
    rest of the system prompt is not (W8 B16, "I could not find 4")."""
    if not messages or messages[0].get("role") != "system":
        return []
    return [m.group(0) for m in _PROMPT_CLOCK.finditer(str(messages[0].get("content") or ""))]


#: Only today's date, not the week list: its figures (10, 15 ...) would back an invented "10:15" on some days of the month.
_PROMPT_CLOCK = re.compile(r"The current date and time is \d{4}-\d\d-\d\d")
_APP_LINK = re.compile(r"\[[^\]\n]{1,120}\]\(#/[^)\s]*\)")
#: An address is no figure: "My%20Manual.pdf" was read as a 20. Whether it was read is `own_facts.without_made_up_links`.
_ADDRESS = re.compile(r"\bhttps?://[^\s<>()\[\]\"`]+", re.IGNORECASE)


def _unbacked_numbers(text: str, sources: Sources) -> list[str]:
    """The compound figures ("10:15", "3/3", "2026-10-06") with a part the sources lack."""
    found: list[str] = []
    # "10:15", "3/3" and "2026-10-06" are one claim of several numbers: said
    # as written, flagged when any part is not in the sources.
    for match in _COMPOUND.finditer(text):
        parts = [_number_key(w, f) for w, f in _NUMBER.findall(match.group(0))]
        if any(key not in ("0", "1") and key not in sources.numbers for key in parts) and not sources.in_another_form(text, match.start(), match.end()):
            found.append(match.group(0))
    return found


def names(text: str, sources: Sources) -> list[str]:
    """The runs of capitalised words (a name) with a word the sources lack."""
    found: list[str] = []
    run: list[str] = []
    prev_end = -1

    def close() -> None:
        missing = [w for w in run if not sources.names(w.lower())]
        if missing:
            found.append(" ".join(run))
        run.clear()

    for match in _WORD.finditer(text):
        word = match.group(0).strip("'-")
        joined = text[prev_end:match.start()] == " "
        prev_end = match.end()
        if run and not joined:
            close()
        if not word[:1].isupper() or word.lower() in _NOT_NAMES or len(word) < 3:
            if run:
                close()
            continue
        if word.isupper() and len(word) <= 4:
            continue
        if not run and _SENTENCE_START.search(text[max(0, match.start() - 6):match.start()]):
            continue
        run.append(word)
    if run:
        close()
    return found


def plain(answer: str) -> str:
    """An answer without what is no claim: its marks, its list numbers, the clock's style, and the app's own links
    ("[Open your notes](#/notes)": "Open" was flagged as a name, owner, 2026-10-12)."""
    return without_clock_style(_IGNORED.sub(" ", _ADDRESS.sub(" ", _APP_LINK.sub(" ", answer)).replace("**", "").replace("__", "")))


def unbacked_claims(answer: str, sources: Sources) -> list[str]:
    """Numbers and names in `answer` that `sources` does not contain, in order."""
    text = plain(answer)
    found = _unbacked_numbers(text, sources) + names(text, sources)
    return _without_computed(list(dict.fromkeys(found)), sources)


def _without_computed(found: list[str], sources: Sources) -> list[str]:
    """`found` less the claims that are only figures, when the question asked
    for a computed date or count."""
    if not sources.computed:
        return found
    return [c for c in found if not all(_FIGURES.match(part) for part in c.split())]


def heads_up(claims: list[str]) -> str:
    """The line appended under an answer, in the voice of the act heads-up. It says only what was checked: this
    turn's sources, not the whole notebook, which may well hold the name (a README picture, 2026-12-24)."""
    named = ", ".join(claims[:4]) + (" and more" if len(claims) > 4 else "")
    return (
        f"\n\nHeads up: I did not see {named} in what I read for this answer, "
        "so check that before relying on it."
    )
