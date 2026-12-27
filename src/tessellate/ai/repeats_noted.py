"""What your notes say comes round again, with nothing set to ring for it.

"Rent is due on the 1st of every month" names no day, so nothing kept it: not the Timeline, not the days ahead. The
reminder box reads the same words, so they are read by it here and offered beside those days (`ai/dates_ahead.py`),
each as the repeating reminder it says. By rule, no model, and offered only: never made.

A line counts when it says which day ("every Tuesday", "the 5th of each month") or at what time ("every day at 8am")
and tells of a thing rather than of somebody: "I run every morning" and "Mum rings every Sunday" are a diary.
"""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from tessellate.ai import recognise, reminder_parser, reminder_suggest
from tessellate.ai.recognise_repeats import says_repeat
from tessellate.ai.recognise_rules import next_occurrence
from tessellate.core import text_memo
from tessellate.core.sentence_end import LINE_MARK, SENTENCE_END
from tessellate.repo import reminders as reminder_repo
from tessellate.repo import timeline as timeline_repo

#: What the SQL looks for, so a notebook is not read through for the few notes that hold one.
WORDS = ("every ", "each ", "mondays", "tuesdays", "wednesdays", "thursdays", "fridays", "saturdays", "sundays", "day of the month")
_CUE = re.compile("|".join(map(re.escape, WORDS)), re.IGNORECASE)
#: An arrangement in a note nobody has touched for a year is as likely over as not.
_FRESH_DAYS = 365
_LINE_MOST = 300
_MARK_MOST = 60
#: Somebody's habit, a rule with no turn to be ready for, or something over.
_SOMEBODY = re.compile(
    r"\b(?:i|we|he|she|they|it|you)(?:['\u2019]\w+)?\b|^(?:my |our )?(?:mum|mom|dad|everyone|everybody|people|someone|nobody)\b(?!['\u2019]s)",
    re.IGNORECASE)
_NO_TURN = re.compile(r"\b(?:used to|no longer|stopped|cancelled|canceled|closed|shut|not|never|n['\u2019]t|except|nearly|almost)\b", re.IGNORECASE)


def _is_no_plan(sentence: str) -> bool:
    """A question, what is over or called off, and what somebody else does are nothing to be reminded of."""
    if sentence.endswith("?") or _NO_TURN.search(sentence) or reminder_suggest.over(sentence):
        return True
    return bool(_SOMEBODY.search(sentence)) and not reminder_suggest.intends(sentence)


def _turn(spans: list) -> bool | None:
    """Whether the repeat these spans state says its time of day; None when they state none, or none with a day to start on."""
    turn = next((span for span in spans if span.kind == "recurrence"), None)
    if turn is None or not (says_repeat(turn.text) or "BYMONTHDAY=" in turn.value or "of" in turn.text.split()):
        return None
    clock = "BYHOUR=" in turn.value or any(span.kind in ("time", "datetime") for span in spans)
    dated = "BYDAY=" in turn.value or "BYMONTHDAY=" in turn.value or any(span.kind == "date" for span in spans)
    return clock if clock or dated else None


@text_memo.lru(maxsize=2048)
def _read(sentence: str, morning: datetime) -> dict | None:
    """The repeating reminder a sentence states, from the start of the day `morning`, or None. Kept by the day: a line
    says the same thing each time the page is opened, and reading one takes about a millisecond."""
    if _is_no_plan(sentence):
        return None
    spans = [span for span in recognise.recognise(sentence, now=morning, tense="future") if span.rank == 0]
    clock = _turn(spans)
    if clock is None:
        return None
    said = reminder_parser.read_by_rule(sentence, morning)
    if said is None or said.get("due_at") is None or said.get("recurring", "none") == "none" or not said["text"].strip():
        return None
    return {"text": said["text"].strip(), "due": said["due_at"].replace(tzinfo=None), "recurring": said["recurring"], "clock": clock}


def _sentences(content: str):  # noqa: ANN202
    """Each sentence with a repeat's words in it, its bullet and marks taken off; a ticked line is done with."""
    for line in content.split("\n"):
        if len(line) <= _LINE_MOST and _CUE.search(line) and (LINE_MARK.match(line).group("box") or " ") == " ":
            plain = re.sub(r"[*_`]{1,3}|\[\[|\]\]", "", LINE_MARK.sub("", line, count=1)).strip()
            yield from (part.strip() for part in re.split(SENTENCE_END + r"\s+", plain) if _CUE.search(part))


def _next(said: dict, wall: datetime) -> datetime:
    due = said["due"]
    while due <= wall:
        due = next_occurrence(said["recurring"], due, due.day)
    return due


def noted(session: Session, now: datetime, kept_back: set[str]) -> list[dict]:
    """Each with its note and its next turn (`dates_ahead` lists them). One a reminder already repeats for, or that was said
    no to, is not `open`: its next turn is no day to offer on its own either."""
    wall = now.replace(tzinfo=None)
    entries = timeline_repo.plans_saying(session, WORDS, wall - timedelta(days=_FRESH_DAYS))
    if not entries:
        return []
    ringing = {mark[:_MARK_MOST] if isinstance(mark, str) else mark for mark in reminder_repo.repeating(session)}
    morning = wall.replace(hour=0, minute=0, second=0, microsecond=0)
    out: list[dict] = []
    for entry in entries:
        content = entry.content or ""
        for sentence in _sentences(content):
            said = _read(sentence, morning)
            if said is None:
                continue
            mark = said["text"].casefold()[:_MARK_MOST]
            #: Of the words and not the note, so "Not this one" holds for the same line in another; hashed, as a no keeps no words.
            key = f"repeat:{hashlib.sha256(mark.encode()).hexdigest()[:20]}"
            is_open = not (key in kept_back or mark in ringing or (entry.id, said["recurring"]) in ringing)
            ringing.add(mark)
            out.append({**said, "open": is_open, "key": key, "entry": entry, "sentence": sentence, "due": _next(said, wall)})
    return out
