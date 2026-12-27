"""The digest's facts, lines and overview, moved whole out of composer_digest.py (audit K24): the notes' facts and subjects, the dated lines, the overview and the ranked sentence helpers. Imports only composer_digest_sentences; composer_digest.py keeps the answer kinds and the polish pass."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import NOT_ABBREVIATED
from tessellate.ai import (
    composer, composer_account, composer_piece, composer_refer,
    composer_aliases,
    composer_ask, composer_digest_cues,
    composer_frame, composer_naming, composer_note_time,
    composer_overview, composer_quote, composer_rank,
    composer_read, composer_stale,
    composer_story,
    composer_threads,
    realise,
    recognise_questions,
    when as when_words,
)
from tessellate.ai.composer_lists import clean
from tessellate.ai.composer_digest_measures import _gone_quiet, _progress
from tessellate.ai.composer_jokes import context_facts as _context_facts, context_note as _context_note
from tessellate.ai.composer_digest_sentences import (
    _starts_a_title, asked_part,
    Fact, LINES, PHRASES, VOICES, _ACTION, _ASKS_WORDS, _BASE,
    _CUES, _CURRENT, _Capitals, _DAYS_PLURAL, _FRAME_WORDS, _GAPS,
    _KNOWN, _NAMES, _Out, _REGISTER, _RELATIVE, _SEED, _STILL_TO,
    _STRONG_CUES, _SUBJECT_STEMS, _TIMED, _TIME_LABEL, _TODAY, _TURN, _VOICE, _bare_gap, _clause_list, _day, _did, _fragment, _gap, _lead_day,
    _note_called, _pin, _second_person, _span, _spans, _title_only,
    _unlinked, _vary, _your_note,
)
from tessellate.ai.composer_digest_members import _subject
from tessellate.ai.composer_digest_entries import _one_item
from tessellate.ai.composer_digest_words import FUNCTION_WORDS, _a_name, _dictionary, _verb_led
from tessellate.ai.composer_digest_tense import (  # noqa: F401  (re-exported: callers and tests read them here)
    _FINITE,
    _REPORTS,
    _WE,
    _backshift,
    _clause_of_frame,
    _day_clause,
    _heading_said,
    _noted_sentence,
    _past,
    _past_verb,
    _pick,
    _reported,
    _wrote, said_as_then,
)
from tessellate.ai.composer_digest_gist import (  # noqa: F401  (re-exported: callers and tests read them here)
    _CLAUSE_HEAD,
    _Split,
    _gists,
    of_the_subject,
    _own_subject,
    _split_label,
)
from tessellate.ai.composer_digest_members import (  # noqa: F401  (re-exported: callers and tests read them here)
    _count, asks_for_a_topic, count_of, kind_of, linked, untold, with_antecedent,
    _named_category,
    _topic,
)
from tessellate.core.calendar_words import MONTHS, MONTHS_LOWER, MONTH_ALT, WEEKDAYS, WEEKDAY_ANY
__all__ = ["_DID", "_count", "asks_for_a_topic", "_CJK_ENDS", "_CJK_STOP", "_LATEST_ASK", "_NAMES_A_THING", "_WHEN_NOW", "_WHEN_LAST", "_AM_DOING", "_LAST_ONE"]  # read by the digest halves that import them

_PINNED = lazy_compile(r" \(you pinned this as true, [^)]+\)")
#: What a note's heading names, and how a paragraph opens on it (the owner,
#: 2026-10-11: "In your first psych lecture you learned that ...").
_HEARD = lazy_compile(r"\b(lecture|class|seminar|talk|tutorial|lesson|workshop|webinar|podcast|course)\b", re.I)
_DID = lazy_compile(r"\b(lab|practical|session|workout|training|game|match|meeting|appointment|trip|visit|shift|run|ride|swim)\b", re.I)
_PLANNED = lazy_compile(r"\b(plan|routine|schedule|goals?|budget|timetable|system)\b", re.I)
#: A note-to-self ("Read chapters 1 to 3 before next week"), said as the
#: task the person set: what to do, and to what.
_TASK = lazy_compile(r"^(read|watch|finish|review|revise|redo|practise|practice|learn|write|do|study|listen to)\s+(?!(?:about|for|up|out|on|to|with|at|in|of|over|through|into|down|off|from)\b)(.+?)(\s+(?:before|by|until|for|on)\s+.+)?$", re.I)
_DOING = lazy_compile(r"^(?:write|study|learn|read|ask|call|email|text|book|buy|order|check|remember to|pay|send|bring|look up|try|go|get|sort|plan|start)\b", re.I)
#: The note's own asides, dropped when its words are said back (the owner,
#: 2026-10-11: "You just bought a new gaming mouse ... haha" is "you bought a
#: gaming mouse"): laughter, emoji, and "just" or "literally" before a verb
#: in the past ("just bought"), never "just two left", which is "only".
_LAUGHED = lazy_compile(r"(?<![\s,])[\s,]*\b(?:(?:ha|he){2,}h?|lo+l+|lmf?a+o+|rofl|xd+)\b[.!]*", re.I)
_EMOJI = lazy_compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]+")
#: A typed face is an emoji too (INBOX 1483: "so it was chill :D,¹"), never
#: a time ("10:30") or a link ("https://"): it stands alone between spaces.
_FACE = lazy_compile(r"\s+(?:[:;=][-']?[)(DPpOo3/\\|\]\[]+|<3+|\^_?\^)(?=$|\s|[.,!?])")
_JUST = lazy_compile(
    r"\b(?:just|literally|finally just)\s+(?=(?:\w+ed|bought|got|went|made|found|sold|paid|spent|won|lost|had|took|saw|met|"
    r"left|came|ran|did|began|set|put|read|heard|told|gave|sent|built|broke|fell|felt|kept|wrote)\b)",
    re.I,
)


def _unfilled(text: str) -> str:
    text = _FACE.sub("", _EMOJI.sub("", _LAUGHED.sub("", text)))
    return re.sub(r"\s{2,}", " ", _JUST.sub("", text)).strip()


def _tidy(text: str, written: date | None = None) -> str:
    text = _unfilled(_unlinked(text))
    if written is not None:
        text = _pin(text, written)
    else:
        #: With no day to pin it to, "next week" is stale by now and goes;
        #: "the 14th of next month" is the date itself and stays.
        text = _RELATIVE.sub(lambda m: m.group(0) if re.search(r"\bof\s*$", text[:m.start()]) else "", text)
    #: A hashtag is filing, not something the person said: trailing ones go
    #: ("quicksort is n log n. #uni"), one inside a sentence keeps its word.
    text = re.sub(r"(?:\s*#[A-Za-z][\w-]*)+\s*$", "", text)
    text = re.sub(r"(?<![\w&/])#([A-Za-z][\w-]*)", r"\1", text)
    text = re.sub(r"\s+([,.;])", r"\1", text)
    return text.strip().rstrip(".!").strip()


def _picture_shows(subject: str, caption: str, what: str) -> str:
    """"The picture in X shows a green fox"; a caption with its own verb is
    quoted whole, not spliced after "shows" (INBOX 1599)."""
    whole, said = composer_threads.caption_form(caption)
    return f"{subject} is described as “{said}”" if whole else f"{subject} shows {_fragment(what, set())}"


def _picture_fact(view: composer.NoteView, shown: list, read: list) -> Fact:
    """A picture is one fact, what it shows and the words in it, the words
    quoted as read (INBOX 787: never run into the caption)."""
    #: A note mostly its picture ("League stats" and a screenshot): its words are what it says.
    mostly = sum(1 for s in view.sentences if s.kind not in ("picture", "picture_text")) <= 1
    what = composer_threads.caption_said(shown[0].text.strip()) if shown else ""
    words = realise.join_items([f"“{r.text.strip()}”" for r in read[:3]]) if (_ASKS_WORDS.get() or not shown or mostly) else ""
    #: Said as what it shows, past the captioner's frame, never as the
    #: person's words ("Your note says “A picture of ...”", "a picture of a
    #: photo depicts", INBOX 787, 1496, 1512): a note that is its picture by
    #: its name, a picture beside words as "its picture".
    name = _your_note(view)
    subject = "its picture" if not mostly else name if name.startswith("your picture") else f"the picture in {name}"
    body = _picture_shows(subject, shown[0].text.strip(), what) if what else ""
    if words:
        body = f"{body}, reading {words}" if body else f"{subject} reads {words}"
    return Fact(view, (shown or read)[0], "", body, "")


def _node_split(view: composer.NoteView, sentence: composer.Sentence) -> _Split | None:
    """A map's node or a board's card is its own text, whole: "IaaS: renting
    servers" is one node, not the heading "IaaS" over a sentence (the owner's
    "**Service models:**" over a mind map). None for anything else."""
    if view.kind in ("map", "board") and sentence.kind == "item":
        return _Split("", sentence.text.strip().rstrip(".!"), False, False)
    return None


#: "After making an initial connection, ask follow-up questions" is advice too: split, it left
#: "After making an initial connection." (2026-12-07). "After lunch, call mum" stays a to-do.
#: "To start a conversation, ask ..." is advice too (L-chat-480).
_CONDITION = lazy_compile(r"(?:^|,\s*)(?:(?:if|when|whenever|once|unless|in case)\b|(?:after|before|while|until)\s+\w+ing\b|to\s+[a-z]+\b)[^,]*$", re.I)


def _action_of(body: str) -> tuple[str, str]:
    """The to-do a sentence ends with, split from what it says: (action, body)."""
    acted = _ACTION.search(body)
    #: "Listen for a detail and ask about it" is one doing, its "it" is the detail (L-chat-480).
    if acted and acted.start(1) > 0 and (_CONDITION.search(body[: acted.start()].rstrip(" ,;")) or re.search(r"\b(?:it|them)$", acted.group(1).strip(), re.I)):
        #: "If she mentions a trip, ask what the best part was" is advice:
        #: split, it left "For example, if she mentions a trip." (INBOX 1420).
        return "", body
    if acted and acted.start(1) > 0:
        return acted.group(1).strip(), body[: acted.start()].rstrip(" ,;")
    if acted and acted.start(1) == 0 and re.search(r"\b(on|by|before) (mon|tues|wednes|thurs|fri|satur|sun)day\b", body, re.I):
        return body, body
    return "", body


def _pieces_of(body: str) -> list[tuple[str, str]]:
    still = _STILL_TO.search(body)
    if still and still.start() > 0 and re.search(r",\s*$", body[: still.start()]):
        #: "Hotel is booked, flights still to book": two facts, and the
        #: second is a to-do.
        return [(body[: still.start()].rstrip(" ,"), ""), (f"{still.group(2).lower()} the {still.group(1).lower()}", "Still to do")]
    return [(body, "")]


def _cue_for(piece: str, fixed: str, label: str, own: bool, note_label: str, parts: bool = True) -> str:
    """The label a fact goes under. A weak cue ("How it went") only tells the
    parts of one note apart: a note that is one event heads itself, and the
    label read as the outcome of the note before it (INBOX 1668)."""
    strong = next((name for name, cue in _CUES[:_STRONG_CUES] if cue.search(piece)), "")
    weak = next((name for name, cue in _CUES if cue.search(piece)), "") if parts else ""
    return fixed or (label if own else "") or strong or note_label or weak


def _said_piece(piece: str, cue: str, written: date | None, pinned, last: bool, asked: bool = False) -> str:  # noqa: ANN001
    #: A listed question is a line to ask someone ("I like your jacket,
    #: where is it from?"): its "I" and its "this week" are the asker's,
    #: never "you like your jacket" or "the week of 20 July" (INBOX 1420).
    said = _tidy(piece, None) if asked else _tidy(_second_person(piece, written), written)
    if cue == "Your schedule":
        said = re.sub(r"\b(?:are|is) (on|every)\b", r"\1", said)
    if cue == "What you want":
        said = re.sub(r"^you (?:want|need) (?:it|one|them) ", "", said)
    if said and pinned and last:
        said = PHRASES["pinned"].format(said=said.rstrip("."), day=realise.day_and_month(pinned))
    return said


def _only_the_subject(body: str, own: bool, subject: set[str] | None) -> bool:
    """A short sentence that is only the asked-about words restates the
    question, so it says nothing."""
    if not subject or own or len(body.split()) > 7:
        return False
    content = {composer._stem(w) for w in composer._words(body)} - _FRAME_WORDS()
    return bool(content) and all(any(composer._holds(st, {w}) for st in subject) for w in content)


def _labelled_list(split: _Split) -> bool:
    """"Q1: run a 10k, read 12 books" is a list under its label, and its last
    item is one of the list, not a to-do split off it (audit 1030 C)."""
    parts = [p for p in re.split(r",(?!\d)\s*", split.body) if p.strip()]
    return bool(split.label) and len(parts) >= 2 and all(len(p.split()) <= 5 for p in parts)


def _sentence_facts(view: composer.NoteView, s, split: _Split, note_label: str, subject: set[str] | None, pinned) -> list[Fact]:  # noqa: ANN001
    """The facts one sentence gives: its to-do split off, and a sentence of
    two halves ("booked, flights still to book") said as two."""
    if _only_the_subject(split.body, split.own, subject):
        return []
    action, body = ("", split.body) if _labelled_list(split) else _action_of(split.body)
    pieces = _pieces_of(body)
    out: list[Fact] = []
    for n, (piece, fixed) in enumerate(pieces):
        #: "Uni starts back next week." misleads said now with no day; "this week" is said as the week written (L-chat-752).
        piece = composer_digest_cues.relative_said(piece, split.own, view.written)
        if not piece:
            continue
        cue = _cue_for(piece, fixed, split.label, split.own, note_label, len(pieces) > 1 or len(view.sentences) > 1)
        asked = s.kind == "item" and str(s.text).rstrip().endswith("?")
        said = _said_piece(piece, cue, view.written, pinned, n == len(pieces) - 1, asked)
        if said:
            heading = bool(cue and ((split.own and split.headed and cue == split.label) or cue == note_label))
            out.append(Fact(view, s, cue, said, _tidy(action, view.written) if n == 0 else "", heading=heading))
    return out


def _picture_of(view: composer.NoteView) -> Fact | None:
    shown = [s for s in view.sentences if s.kind == "picture"]
    read = [s for s in view.sentences if s.kind == "picture_text"]
    return _picture_fact(view, shown, read) if shown or read else None


def _left_out(view: composer.NoteView, s, known) -> bool:  # noqa: ANN001
    """A picture's sentences are said as one fact; one the person marked wrong is not said."""
    if s.kind in ("picture", "picture_text") or bool(known and known.is_wrong(view.id, s.text)):
        return True
    #: "Diary: Saturday 24 October." is the note's day, not something it says
    #: (audit 1031 C13); a note that is only that line still says it.
    return len(view.sentences) > 1 and composer_ask.is_day_heading(s.text.strip())


_IT_IS = lazy_compile(r"^it(?:'s|’s| is)\s+", re.I)


#: "This guide covers ...": the note speaking of itself, by a document noun or its title's last word.
_THIS_ONE = lazy_compile(r"^this\s+([a-z]+)\s+(?=[a-z])", re.I)
_SELF_NOUNS = frozenset("note guide list page summary document doc article post plan checklist sheet outline write-up".split())


def _its_title(view: composer.NoteView, text: str, i: int) -> str:
    """A titled note's first "It's in four phases" said with what "it" is:
    "your Complete Social Skills Guide is in four phases" (INBOX 1420), and
    its "This guide covers ..." as "your Complete Social Skills Guide
    covers ...", never a bare "This guide" out of its note (L-chat-465)."""
    if i or not view.titled or not view.title:
        return text
    name = composer_quote.bare_title(view.title)
    if _IT_IS.match(text):
        return f"your {name} is " + text[_IT_IS.match(text).end():]
    this = _THIS_ONE.match(text)
    noun = this.group(1).lower() if this else ""
    if noun and (noun in _SELF_NOUNS or noun == name.split()[-1].lower()):
        return f"your {name} " + text[this.end():]
    return text


def _facts(view: composer.NoteView, names: set[str], subject: set[str] | None = None) -> list[Fact]:
    """A note as labelled facts. A note that names its own heading ("Study
    plan: ...") gives its facts that label, unless a fact says plainly what
    it is (a booking, a choice); otherwise each fact is labelled by what it
    says (a day of the week, a price, a verdict). A sentence that only
    names the topic ("Looking at a new gaming mouse") is the note's frame,
    not a fact, and the answer's opening already says it."""
    if _context_note(view) or _joke_shaped(view):
        return _context_facts(view)
    picture = _picture_of(view)
    out: list[Fact] = []
    note_label = ""
    #: Verdicts are on notes: a document's id is another table's.
    known = _KNOWN.get() if composer_read.source_kind(view.note) == "note" else None
    for i, s in enumerate(view.sentences):
        if _left_out(view, s, known):
            continue
        pinned = known.pinned_on(view.id, s.text) if known else None
        split = _node_split(view, s) or _split_label(_its_title(view, s.text.strip().rstrip(".!"), i))
        if i == 0 and split.titled and not view.titled:  #: a titled note's first label is that line's alone (L-chat-625)
            note_label = split.label
        out += _sentence_facts(view, s, split, note_label, subject, pinned)
    return _with_picture(out, picture)


def _with_picture(out: list[Fact], picture: Fact | None) -> list[Fact]:
    """The picture said after the note's first sentence ("You bought a new
    gaming mouse ... Its picture shows ..."), or first when the note is its
    picture (INBOX 1512)."""
    if picture is None:
        return out
    if not out:
        return [picture]
    first = out[0].sentence.key
    at = next((n for n, f in enumerate(out) if f.sentence.key != first), len(out))
    return [*out[:at], picture, *out[at:]]


def _subject_facts(members: list[composer.NoteView], names: set[str], subject: set[str], kind: str = "overview", asked: str | None = None) -> list[Fact]:
    """The members' facts. A note the subject is only mentioned in (not its
    title, its category or its tags) gives the sentences that mention it, not
    its opening ones: "what do I know about sourdough" does not end on a
    sister's birthday (audit 1031 C22). Only an overview of several notes: a
    question for one fact ("where am I flying") reads the whole note."""
    out: list[Fact] = []
    narrow = kind == "overview" and len(members) > 1
    for v in members:
        held = _facts(v, names, subject)
        about = v.title_words | v.filed_words | {composer._stem(str(t).lower()) for t in v.note.get("tags") or []}
        if narrow and subject and held and not any(composer._holds(st, about) for st in subject):
            held = of_the_subject(held, subject)
        out += asked_part(_one_item(held, about, subject, kind), about, subject, asked)
    return out


#: How many lines the More fold holds past the short answer; the rest stay
#: "N more on the right".
MORE_LINES = 8


def _group_by_label(facts: list[Fact], skip: set[tuple] | None, by_day: date | None) -> tuple[dict[str, list[Fact]], set[str]]:
    """The facts under their labels in the order met, and the labels that are days."""
    groups: dict[str, list[Fact]] = {}
    spans: dict[str, set[int]] = {}
    days: set[str] = set()
    for f in facts:
        spans.setdefault(f.label, set()).add(f.view.id)
    for f in facts:
        if skip and f.sentence.key in skip:
            continue
        label = f.label
        if by_day and (not label or len(spans[label]) > 1) and f.view.written:
            #: Facts with no label of their own, or one label over several
            #: notes ("Gym: ..." twice), read best by their day.
            label = _day(f.view.written, by_day)
            days.add(label)
        groups.setdefault(label or PHRASES["also"], []).append(f)
    return groups, days


def _told_by_day(bodies: list[str], tail: str) -> str | None:
    """A day's note in its own shorthand ("squats 80 kg for 5") said as what
    the person did that day (the owner, 2026-10-11: every paragraph gets the
    first one's treatment), or None when a body cannot be said so."""
    told = [_day_clause(b) for b in bodies]
    if not all(told):
        return None
    #: "..., going on Mondays", not "..., and you were going on Mondays".
    return told[0] + "".join(
        ", " + c.removeprefix("you were ") if c.startswith("you were going ") else ", and " + c for c in told[1:]
    ) + tail


def _recent(written: date | None, today: date | None) -> str:
    """A day of the last fortnight as a person says it (INBOX 1310, the
    owner: "saying dates and time words in sentences"): "yesterday, ",
    "on Thursday, ", "last Friday, ", "a week ago, on 12 October, ",
    "earlier this month, on 3 October, "; "" for an older day."""
    if not written or not today or not _TIMED.get():
        return ""
    ago = (today - written).days
    weekday = WEEKDAYS[written.weekday()]
    if ago < 0 or ago > 31:
        return ""
    if ago <= 1:
        return ("today, ", "yesterday, ")[ago]
    if ago <= 6:
        return f"on {weekday}, " if written.weekday() < today.weekday() else f"last {weekday}, "
    if ago <= 13 and written.weekday() < today.weekday():
        return f"last {weekday}, "
    if ago == 7:
        return f"a week ago, on {_day(written, today)}, "
    return f"earlier this month, on {_day(written, today)}, " if written.month == today.month else ""


#: A day's shorthand that opens on a thing ("golf practice after work"), not
#: on the person, a place ("at Mia's barbecue") or a time.
#: A day said first by `_when_gone` ("back in July, ...", "three weeks
#: ago, on 8 October, ...", "yesterday, ...") leads a clause, never a fragment.
_SHORTHAND = lazy_compile(
    r"^(?!(?:you|your|at|in|on|with|after|before|from|for|during|to|by|this|last|next|the day|back in|yesterday,|"
    r"[\w-]+ (?:days?|weeks?|months?|years?) ago)\b)[a-z]", re.I)


_HERE_ARE = lazy_compile(r"^here(?:'s| is| are)\s+((?:some|a few|a list of|a|an)\s+)?", re.I)
_WH_SUBJECT = lazy_compile(r"(?:what|how|why|which|who|where)\b", re.I)


#: A date a sentence says itself ("ran 6 km on 25 October"): the day the note
#: was written must not lead it.
_OWN_DATE = lazy_compile(
    rf"\b\d{{1,2}}(?:st|nd|rd|th)? (?i:{MONTH_ALT})\b"
    #: Month first needs the capital: "we may 5 of us go" is not a date.
    rf"|\b(?:{MONTH_ALT}) \d{{1,2}}\b"
)


def _dated_lead(label: str, i: int, by_day: date | None, written: date | None, before: date | None) -> str:
    """The line's lead: the time since the line before, a recent day, or its date."""
    if not _TIMED.get():
        return ""
    gap = (written - before).days if i and before and written else 0
    #: The time since the line before reads first; a run's first line, or
    #: one the same days as the last, says a recent day as a person would.
    recent = _recent(written, by_day) if not gap or (by_day and written and (by_day - written).days <= 7) else ""
    if recent or gap >= 2:
        return recent or _gap_on(gap, label)
    return _lead_day(written, by_day, capital=False) if written and by_day else f"on {label}, "


def _cleaned_body(line_body: str, label: str) -> str:
    """The note's words with its own date, a pasted "however" and a "here are" opener taken out."""
    #: A note that opens on its own day ("on 21 September, you have work")
    #: already has it in the lead: kept, it read "on 21 September, on 21
    #: September, you have work", and the present tense went unshifted.
    #: Only when the lead says it (`_dated_lead`, a question about time).
    if _TIMED.get():
        line_body = re.sub(rf"^on {re.escape(label)}(?: \([^)]*\))?,?\s*", "", line_body, flags=re.I) or line_body
    #: A pasted summary's "however" answers text that is not there (1420).
    line_body = re.sub(r",\s*however,", "", line_body)
    #: "Here are some refined ... starters" is what was saved, not said.
    return _HERE_ARE.sub(lambda m: "you saved " + (m.group(1) or ""), line_body, count=1)


_SENTENCE_BREAK = lazy_compile(r"[.!?]" + NOT_ABBREVIATED + r" [A-Z]")
#: A line with "my" or "I" in it is reported ("Sara is your sister"), so only the rest is quoted whole.
_FIRST_PERSON = lazy_compile(r"\b(?:my|me|mine|your|yours|i|i'm|i've|we|our)\b", re.I)
_LIST_HEADING = lazy_compile(r"your .+? note lists \w+ (?:items|questions to ask)\b", re.I)


def _said_as_written(line_body: str, i: int, written: date | None = None) -> str:
    """The body as reported speech: shorthand noted, a statement about something else written, else retold."""
    #: "What your notes leave out is how ...": a clause of its own, its verb late.
    if _LIST_HEADING.match(line_body) or composer_threads.said_whole(line_body):
        #: A list's heading is not speech ("You mentioned that questions to ask: ...", C32).
        return line_body
    asked_clause = bool(_WH_SUBJECT.match(line_body) and _FINITE.search(line_body))
    if _OBLIGED.match(line_body):
        #: "you wrote down need to cut eating out" (audit 1029 C13): a need
        #: is said as one, not as an object of "wrote down".
        return f"you {line_body[0].lower() + line_body[1:]}"
    if _SHORTHAND.match(line_body) and not _FINITE.search(line_body.split(",")[0]) and not asked_clause:
        #: "golf practice after work, hit a bucket ...": shorthand with no
        #: verb is what the person wrote down, never a dated fragment.
        return _wrote(line_body, i)
    if _SHORTHAND.match(line_body) and not _CLAUSE_HEAD.match(line_body):
        #: "by 20 July, Cloud computing is the delivery of ...": a statement
        #: about something else is what the person wrote (INBOX 1420). Two sentences are not one
        #: "that" clause ("you mentioned that Boiler service due in December. Engineer is ..."): quoted (R3-11).
        if _SENTENCE_BREAK.search(line_body) and not _FIRST_PERSON.search(line_body):
            return _wrote(line_body, i)
        return _REPORTS[i % len(_REPORTS)] + _fragment(line_body, _NAMES.get())
    return _reported(line_body, i, written)


def _stands(body: str) -> bool:
    """Whether `body` gives its own date and nothing that happened: "you now fly out Saturday 9 January" is true of
    today, so the day it was written does not lead it ("Today, you now fly out ...", "At the Lisbon trip on ...")."""
    return bool(_OWN_DATE.search(body)) and not _told_in_past(body)


def _dated_line(line_body: str, label: str, i: int, by_day: date | None, written: date | None, before: date | None) -> tuple[str, str]:
    """A day's line is said as that day, not under it (the owner,
    2026-10-11: no label lines), the time since the last one first."""
    lead = _dated_lead(label, i, by_day, written, before)
    lead, reported = composer_stale.dated(lead, _cleaned_body(line_body, label), written, by_day, lambda b: _said_as_written(b, i, written), _backshift)
    if _stands(reported) or _OWN_DATE.search(reported) and lead.lower().startswith(("today, ", "yesterday, ")):
        #: "Today, you ran 6 km on 25 October" reads as a run today (round 1 D9).
        lead = ""
    line_body = lead + reported
    line_body = realise.opening(line_body)
    return line_body, line_body + _relate(line_body, by_day)


def _heading_line(label: str, held: list[Fact], bodies: list[str], i: int, by_day: date | None, tail: str, before: date | None, same: bool = False) -> tuple[str, str]:
    line_body = _prose(label, held, bodies, i, by_day, same) + tail
    written = held[0].view.written
    #: A note told by its day after an earlier one says the time
    #: between (gold Q2: "a week later, you tried the Viper").
    on_day = _lead_day(written, by_day or written) if written and _TIMED.get() else ""
    if on_day and before and (written - before).days >= 2 and line_body.startswith(on_day):
        lead = _gap_on((written - before).days, _day(written, by_day or written))
        line_body = lead[0].upper() + lead[1:] + _reported(line_body[len(on_day):], i, written)
    return line_body, line_body + _relate(line_body, by_day)


def _said_body(f: Fact, label: str) -> str:
    """A fact's words as a line says them; a note that is only its title
    is named, never said as if spoken ("you noted atlas retro meeting", C2)."""
    if _title_only(f.view) and f.body.strip().rstrip(".") == f.view.title.strip():
        #: "Water the ferns every three days" is a job in the note's words, no name to start a note under (audit 1222).
        return f"you wrote “{f.view.title.strip()}”" if _verb_led(f.view.title) else f"you started {_note_called(f.view.title)}"
    #: Under that day's own label the day is said once, by the label; with
    #: no label said (a question not about time) the day stays (INBOX 1461:
    #: "had design class today" lost its day).
    body = re.sub(rf"(?:^|\s)on {re.escape(label)}(?: \([^)]*\))?,?", "", f.body).strip() if _TIMED.get() else f.body
    return _fragment(_named_pronoun(body, f.view), _NAMES.get())


_PRONOUN_START = lazy_compile(r"(she|he|her|his)\b(?P<rest>.*)", re.I | re.S)
_PERSON_TITLE = lazy_compile(r"[A-Z][a-z]+(?: [A-Z][a-z]+)?")


def _kind_of_note(title: str, view) -> bool:  # noqa: ANN001
    """A note named for what it holds ("Jokes", "Recipes"), not for a person: its "he" is a character in a joke,
    never the title (W7b B34: "Jokes was outstanding in his field")."""
    low = title.lower()
    known = _dictionary()
    return _context_note(view) or _joke_shaped(view) or bool(known and low.endswith("s") and low in known and not _a_name(low, known))


def _joke_shaped(view) -> bool:  # noqa: ANN001
    """A note that opens on a question and answers it in its next sentence ("Why did the scarecrow win an award?
    He was outstanding in his field.") is one piece, the way a tagged joke is (decision 67), tagged or not."""
    sentences = view.sentences
    return len(sentences) == 2 and sentences[0].text.strip().endswith("?") and not sentences[1].text.strip().endswith("?")


def _named_pronoun(body: str, view) -> str:  # noqa: ANN001
    """"She likes gardening" lifted out of the note titled "Mum" says nothing on its own: the pronoun is the
    note's name ("Mum likes gardening", "Mum's birthday is 4 July"; R3-25). Only a one- or two-word name."""
    title = (view.title or "").strip() if getattr(view, "titled", False) else ""
    found = _PRONOUN_START.match(body or "")
    if not found or not _PERSON_TITLE.fullmatch(title) or _kind_of_note(title, view):
        return body
    return title + ("'s" if found.group(1).lower() in ("her", "his") else "") + found.group("rest")


def _bodies_of(held: list[Fact], label: str) -> tuple[list[str], str]:
    """A line's distinct sentences, and the pinned note ending it, if any."""
    bodies = list(dict.fromkeys(composer_quote.gap_before(held, i) + _said_body(f, label) for i, f in enumerate(held)))
    #: A line made of pinned sentences says so once, at its end (B32).
    pins = [m.group(0) for b in bodies for m in [_PINNED.search(b)] if m]
    return [_PINNED.sub("", b) for b in bodies], (pins[-1] if pins else "")


def _all_headings(held: list[Fact], label: str) -> bool:
    return all(f.heading and f.label == label for f in held)


def _days_apart(before: date | None, written: date | None) -> int:
    return (written - before).days if before and written else 0


def _line_of(label: str, held: list[Fact], i: int, weave: bool, by_day: date | None, days: set[str], before: date | None, same: bool = False) -> tuple[str, str, bool]:
    """One line's words: (said, the body its row cites, said as prose)."""
    bodies, tail = _bodies_of(held, label)
    line_body = _join(bodies, weave) + tail
    said = line_body + (_relate(line_body, by_day) if weave else "")
    written = held[0].view.written
    #: How this line stands to the one before (INBOX 870): the time
    #: between them, said as a clause, when they are days apart.
    #: Only before a clause of the person's own ("you tried ..."): "a
    #: week later, tram 28, pasteis de Belem" joins nothing.
    heading = weave and _all_headings(held, label)
    mine = bool(re.match(r"you\b|you're\b|your\b", line_body))
    on_day = weave and label in days
    told = _told_by_day(bodies, tail) if on_day and not mine else None
    if told:
        line_body, mine = told, True
    if on_day:
        #: Not only a clause of the person's own: "at Mia's barbecue ..." is
        #: dated too, never a "**9 August:**" label line (2026-10-11).
        heading = True
        line_body = _own_subject(line_body)
        line_body, said = _dated_line(line_body, label, i, by_day, written, before)
    elif heading:
        line_body, said = _heading_line(label, held, bodies, i, by_day, tail, before, same)
    elif weave and mine and i and _days_apart(before, written) >= 2 and _TIMED.get():
        #: "A week later" names its day too (the owner, 2026-10-11).
        said = _gap_on(_days_apart(before, written), _day(written, by_day or written)) + _reported(line_body, i, written)
    return said, line_body, bool(heading)


def _line_row(line_body: str, held: list[Fact]) -> dict:
    row = _row(line_body, held[0])
    #: Every sentence the line was made from (B31, B32): a verdict on
    #: the line is a verdict on each of them.
    parts = list({(f.view.id, f.sentence.start): f for f in held}.values())
    if len(parts) > 1:
        row["parts"] = [{"note_id": f.view.note.get("source_id", f.view.id), "source": f.sentence.text, "start": f.sentence.start, "end": f.sentence.end} for f in parts]
    return row


ALSO_ITEMS = 3


def _also_held(held: list[Fact]) -> list[Fact]:
    """What "Also" carries: the few facts that speak to the question, in the
    note's order, not the rest of the note (audit 1030 Z15)."""
    if len(held) <= ALSO_ITEMS:
        return held
    stems = _SUBJECT_STEMS.get()
    ranked = sorted(range(len(held)), key=lambda i: (-sum(w in stems for w in composer._words(held[i].body)), i))
    return [held[i] for i in sorted(ranked[:ALSO_ITEMS])]


def _one_note_lines(groups: dict[str, list[Fact]]) -> list[tuple[str, list[Fact]]]:
    """The groups as lines, the unlabelled ones a line a note: a sentence
    never holds more than one note's words (audit 1031 C5: the words of three
    notes were glued into one sentence with commas)."""
    items: list[tuple[str, list[Fact]]] = []
    for label, held in groups.items():
        if len({f.view.id for f in held}) > 1:
            by_note: dict[int, list[Fact]] = {}
            for f in held:
                by_note.setdefault(f.view.id, []).append(f)
            items += [(label, run) for h in by_note.values() for run in _contiguous(h)]
        else:
            items += [(label, run) for run in _contiguous(held)]
    return items


def _contiguous(held: list[Fact]) -> list[list[Fact]]:
    """`held` cut where the note has a sentence between two of them: a quote
    is the note's words verbatim and unbroken, never two sentences with a
    third left out between them (bt-compcomp-1109 item 4)."""
    runs: list[list[Fact]] = [[held[0]]] if held else []
    for f in held[1:]:
        last = runs[-1][-1]
        gap = str(f.view.note.get("content") or "")[last.sentence.end:f.sentence.start] if f.view.id == last.view.id else ""
        if f.sentence.start >= last.sentence.end and re.search(r"\w", gap):
            runs.append([f])
        else:
            runs[-1].append(f)
    return runs


#: Words a clause cannot end on: a line cut after one was cut mid-sentence
#: (INBOX 1649: an "Also:" item ended "... hub-finish-ui and").
_DANGLING = frozenset("and or but nor so then the a an to of with for in on at by as from into that which who if when while because than".split())


def _sentence_ends(held: list[Fact]) -> frozenset[str]:
    """The last word of each sentence a line is made from, as the person
    wrote it ("I didnt lock in 😔" ends on "in")."""
    ends = set()
    for f in held:
        words = [w for w in (re.sub(r"(?<![^\w'])[^\w']+$", "", t) for t in f.sentence.text.split()) if w]
        if words:
            ends.add(words[-1].lower())
    return frozenset(ends)


def whole_clause(text: str, whole_ends: frozenset[str] = frozenset()) -> str:
    """The text without a dangling tail ("... the footer and" is "... the
    footer"), cut back to its last whole clause; "" when under three words
    are left, so the caller drops the item rather than quote a fragment. A
    last word that a whole sentence of the note ends on (`whole_ends`) is not
    dangling: "lock in" is the person's own phrase, not a cut one (INBOX 1665)."""
    said = text.rstrip()
    ended = said.rstrip(" ,;:-").rsplit(None, 1)
    if said.endswith((".", "!", "?", ")", "\"", "\u201d", "`")) or not ended or ended[-1].lower().strip(",;:") not in _DANGLING:
        return text
    if ended[-1].lower().strip(",;:") in whole_ends:
        return text
    words = said.rstrip(" ,;:-").split()
    while words and words[-1].lower().strip(",;:") in _DANGLING:
        words.pop()
    kept = " ".join(words).rstrip(" ,;:-")
    return kept if len(kept.split()) >= 3 else ""


def _capitalised_items(said: str) -> str:
    #: One sentence each, never "; Costs $220" (L-chat-489); three short clauses stay for `_clause_list`'s bullets (E63).
    return said if _clause_list(said) else ". ".join(realise.opening(c).rstrip(".") for c in said.split("; "))


def _as_the_note_began(said: str, held: list[Fact]) -> str:
    """A noun phrase said after its own "**Agenda:**" label keeps the capital the note wrote it with:
    "Orchard project budget" is a name, and nothing joins it to a verb frame (W7b B33)."""
    first = re.match(r"[a-z][\w'-]*", said or "")
    if not first or len(held) != 1:
        return said
    word = first.group(0)
    body = _unlinked(held[0].body or "")
    if not body.startswith(realise.opening(word)) or _verb_led(body) or _did(word) or word in FUNCTION_WORDS or _starts_a_title(body, False):
        return said
    #: Only a noun phrase (a capital word, then a small one) is restored; a clause is left as lowered.
    return body[:1] + said[1:] if re.match(r"[A-Za-z][\w'-]*\s+[a-z]", body) else said


def _lines(out: _Out, facts: list[Fact], limit: int, skip: set[tuple] | None = None, by_day: date | None = None, more: bool = False, weave: bool = False) -> int:
    """Facts grouped under their labels, oldest note first, one line a label;
    the line carries its first note for its one citation mark."""
    groups, days = _group_by_label(facts, skip, by_day)
    shown = 0
    seen_days: list[date] = []
    last = None
    for i, (label, held) in enumerate(_one_note_lines(groups)[: limit + (MORE_LINES if more else 0)]):
        held = _also_held(held) if label == PHRASES["also"] else held
        written = held[0].view.written
        #: The time since the latest note told above that came before this
        #: one (gold Q2: "a week later, you tried the Viper", though the line
        #: above it was made from the same later note).
        before = max((d for d in seen_days if written and d < written), default=None)
        said, line_body, heading = said_as_then(*_line_of(label, held, i, weave, by_day, days, before, last == held[0].view.id), label, days, written, by_day)
        last = held[0].view.id
        if written:
            seen_days.append(written)
        #: Each item of "Also" starts a capital: "phone $35" after "Groceries about $80 a week;" did not (review 1).
        said = _capitalised_items(said) if label == PHRASES["also"] else said
        if not (said := whole_clause(said, _sentence_ends(held))):
            continue
        said, line_body = composer_quote.with_referent(said, held[0].view), composer_quote.with_referent(line_body, held[0].view)
        said, line_body = with_antecedent(said, held[0].view, out.lines + out.more, _heading_said), with_antecedent(line_body, held[0].view, out.lines + out.more, _heading_said)
        listed = _clause_list(said)
        (out.lines if i < limit else out.more).append(
            (f"**{label}:**\n{listed}" if listed and not heading else listed or (f"{said}." if heading else f"**{label}:** {_as_the_note_began(said, held)}.")))
        out.rows.append(_line_row(line_body, held))
        shown += 1
    return shown


def _next_gap(days: int) -> str:
    """The gap lead for this line: the next wording round, never the one the
    line before used, and never the same words twice in an answer."""
    said = VOICES.get(_VOICE.get(), {}).get("gap") or _BASE["gap"]
    options = said if isinstance(said, tuple) else (said,)
    used = _GAPS.get()
    start = _SEED.get() + _TURN.get() + len(used)
    leads = [_Capitals(options[(start + k) % len(options)]).format(gap=_gap(days)) for k in range(len(options))]
    lead = next((x for x in leads if x not in used and not (used and _shape(x) == _shape(used[-1]))), leads[0])
    _GAPS.set(used + (lead,))
    return lead


def _shape(lead: str) -> str:
    """How a gap lead is worded, whatever the gap ("after X," / "X later,")."""
    return "after" if lead.lower().startswith("after ") else lead.rstrip(", ").rsplit(" ", 1)[-1]


def _gap_on(days: int, day: str) -> str:
    """"A week later, on 4 August, "; "three weeks on" takes "by", not a
    second "on"."""
    lead = _next_gap(days)
    return lead + ("by " if lead.endswith(" on, ") else "on ") + f"{day}, "


_OBLIGED = lazy_compile(r"(?:need|needs|needed|want|wants|wanted|have|has|got|should|must|ought|hope|hopes|forgot)\s+to\b", re.I)


def _clause(body: str, frame: str, i: int, first: bool) -> str:
    """One fact as a clause of the paragraph: a statement heard is what was
    learned, a note-to-self is the task set, a plain noun is what the plan
    has, and the person's own "you ..." stays theirs."""
    body = re.sub(r", not (a|an|the) ", r" rather than \1 ", body)
    if body.lower().startswith("still "):
        return f"you were {body}"
    said = _noted_sentence(body, first) if frame == "noted" else ""
    if said:
        return said
    if re.match(r"(?:you|your)\b", body, re.I):
        return _past(body)
    if body.lower().startswith("going to "):
        return f"{_pick('meant', i)} {body[9:]}"
    if _OBLIGED.match(body):
        #: "you wrote down need to cut eating out", "it has need to cut ..."
        #: (audit 1029 C13): a need is a clause of its own, not an object.
        return f"you {body[0].lower() + body[1:]}"
    task = _TASK.match(body)
    if task:
        verb, obj, when = task.group(1).lower(), task.group(2), task.group(3) or ""
        return _pick("set_task", i).format(obj=obj, verb=verb) + when
    if _DOING.match(body) and _verb_led(body):
        return f"{_pick('meant', i)} {body[0].lower() + body[1:]}"
    return _clause_of_frame(body, frame, i, first)


def _prose_opening(label: str, named: str, written: date | None, today: date | None, filed: bool = False, view=None) -> tuple[str, str]:  # noqa: ANN001
    """How a heading-labelled paragraph opens: (frame, opening words)."""
    if not _TIMED.get():
        written = None
    on = f" on {_day(written, today or written)}" if written else ""
    if _PLANNED.search(label):
        return "planned", f"Your {named}"
    if composer_naming.an_event(label) and not composer_digest_cues.ahead_of(view):
        return "did", f"At the {named}{on}"
    if _HEARD.search(label):
        return "heard", f"In your {named}" + (f", on {_day(written, today or written)}," if written else "")
    if re.match(r"(?:the|a|an|this|my|your)\b", named, re.I) or filed:
        #: "Your the split follows this structure note" (owner, 2026-10-12):
        #: a heading that is a sentence cannot stand between "Your" and "note".
        #: Named by its title or first clause, never "Your note of 27 July" (1441).
        name = _your_note(view) if view is not None else "your note"
        return "noted", realise.opening(name)
    if view is not None and not getattr(view, "titled", False):
        #: A title-less note is named once, by its first line, never by its label (owner 2026-11-10).
        name = _your_note(view)
        return "noted", realise.opening(name)
    return "noted", f"Your {named} note"


def _label_names(label: str, view) -> bool:  # noqa: ANN001
    """Whether a line's label is the note's own name: a title-less note's
    first "Psych lecture 1: ..." names it; a section ("Attendees:", "Pros:")
    or a label inside a titled note does not."""
    key = re.sub(r"\s+", " ", label.strip().lower())
    if key in composer_frame.SECTION_LABELS:
        return False
    if getattr(view, "titled", False):
        return key == re.sub(r"\s+", " ", (view.title or "").strip().lower())
    sentences = getattr(view, "sentences", None) or []
    return not sentences or sentences[0].text.strip().lower().startswith(key)


def _section_items(bodies: list[str]) -> str:
    if any(_FINITE.search(b) for b in bodies) or len(bodies) == 1 and len(bodies[0].split()) > 8:
        return _join(bodies, True)
    if any(re.search(r",\s*(?:he|she|it|they|we|i)\b", b, re.I) for b in bodies):
        #: "nothing, he's my boss" is one remark, not a list to join with "and" (R9-4).
        return "; ".join(b.strip().rstrip(".") for b in bodies)
    pieces = [p for b in bodies for p in re.split(r",(?!\d)\s*(?:and\s+)?", b) if p]
    # "Anna, Tom and Sara" is already a list: split on its commas and joined again it read "Anna and Tom and Sara" (R3-12).
    if any(re.search(r"\band\b", p) for p in pieces):
        return "; ".join(b.strip().rstrip(".") for b in bodies)
    return realise.join_items(pieces)


def _noted_section(head: str, items: str, view, today: date | None) -> str:  # noqa: ANN001
    """A title-less note that is one labelled thought: "On 22 October, you noted an idea: ..."."""
    article = "" if head.endswith("s") or head[:1].isupper() else ("an " if head[:1] in "aeiou" else "a ")
    written = view.written
    lead = _recent(written, today) or (_lead_day(written, today, capital=False) if written and _TIMED.get() else "")
    return f"{lead}you noted {article}{head}: {items}"


def _section_line(label: str, view, bodies: list[str], today: date | None, same: bool) -> str:  # noqa: ANN001
    """A section of one note said as that note's part, never as a note of
    its own (C8, INBOX 1301 D5): "Your Project Atlas kickoff meeting note
    has attendees: Sara, Tom and Priya." then "It also has decisions: ...";
    a title-less note that is one labelled thought ("Idea: a bike route")
    is what the person noted: "On 22 October, you noted an idea: ..."."""
    head = _fragment(label.strip(), _NAMES.get())
    items = _section_items(bodies)
    first = view.sentences[0].text.strip().lower() if view.sentences else ""
    if composer_threads.label_is_sentence(label):
        #: Its own words, said as the note's (INBOX 1512).
        #: A title-less note's name is its own first words, so "“harbor standup: Mia says…” says Mia says…" would say them twice.
        line = (f"{_your_note(view) + (' also says' if same else ' says')} " if view.titled else "") + f"{composer_threads.voiced(head)}: {items}"
    elif not view.titled and first.startswith(label.strip().lower()):
        line = _noted_section(head, items, view, today)
    elif re.search(r"\s\d+$", label.strip()):
        # A label that ends in a number ("Wedding table 4") is the note's own words:
        # "has a wedding table 4:" invented an article and rewrote its commas (R3-12).
        said = f"“{label.strip()}: {items}”"
        line = f"you wrote {said}" if not view.titled else f"{_your_note(view) + (' also says' if same else ' says')} {said}"
    elif same:
        #: Not "It also has": a line can open an answer paragraph, and "it" is then no one (R9-6).
        line = f"{_your_note(view)} also has {composer_threads.with_article(head)}: {items}"
    else:
        line = f"{_your_note(view)} has {composer_threads.with_article(head)}: {items}"
    return line[0].upper() + line[1:]


def _day_opening(written: date, today: date | None) -> str:
    recent = _recent(written, today).rstrip(", ")
    return realise.opening(recent) + "," if recent else _lead_day(written, today).rstrip()


def _prose(label: str, held: list, bodies: list[str], i: int, today: date | None, same: bool = False) -> str:
    """A heading-labelled line said as a paragraph that understands its note
    (the owner, 2026-10-11): "In your first psych lecture you learned that
    memory is reconstructive rather than a recording, and you gave yourself
    chapters 1 to 3 of the Myers textbook to read before 27 July". A
    section's label is said as the note's part (`_section_line`)."""
    if not _label_names(label, held[0].view):
        return _section_line(label, held[0].view, bodies, today, same)
    named = _heading_said(label)
    written = held[0].view.written
    #: "Hobbies: ..." filed under Hobbies names nothing the filing does not
    #: (INBOX 1310: "Your hobbies note has thinking of buying").
    filed = label.lower() == str((getattr(held[0].view, "note", None) or {}).get("category") or "").lower()
    frame, opening = _prose_opening(label, named, written, today, filed, held[0].view)
    stands = bool(re.match(r"you\b", bodies[0])) and _stands(bodies[0])
    if frame == "did" and stands:
        frame = "noted"
    clauses = [_clause(b, frame, i + n, n == 0) for n, b in enumerate(bodies)]
    if frame in ("planned", "noted") and re.match(r"you\b", clauses[0]):
        #: The person's own doing needs no heading: its day says when.
        opening = "" if stands or written and not _TIMED.get() else _day_opening(written, today) if written else f"In your {named} note,"
    line = composer_naming.line_of(frame, opening, label, clauses, bodies, _your_note(held[0].view) if held[0].view.titled else "")
    return line[0].upper() + line[1:]


#: The joins inside a line (INBOX 870): "; still shaky on big O" reads as
#: a list; ", though you're still shaky on big O" reads as a thought.
_STILL_VERB = lazy_compile(r"^still (need|have|want|haven't|hasn't|don't|to)\b", re.I)


#: A body with no subject of its own: a lower-case "-ing" word first (typed
#: case matters, so no `re.I`), or one to three words that do not open on a
#: pronoun. Two patterns, not one with an inline flag group: CodeQL read
#: the inline `(?-i:` form as an unmatchable `$`.
_GERUND_OPEN = lazy_compile(r"[a-z]+ing\b")
_SHORT_FRAGMENT = lazy_compile(r"(?!(?:you|i|we|he|she|they|it)\b)\w+(?:\s+\w+){0,2}$", re.I)


def _is_fragment(body: str) -> bool:
    return bool(_GERUND_OPEN.match(body) or _SHORT_FRAGMENT.match(body))


def _join(bodies: list[str], sentences: bool = False) -> str:
    """A line's bodies as one line; woven (`sentences`), two facts are two sentences, never a ";" run (INBOX 1301 D5)."""
    out = bodies[0] if bodies else ""
    for body in bodies[1:]:
        if body.startswith("… "):
            out = out.rstrip(" .;") + " " + body
        elif sentences and _is_fragment(body):
            #: "slicing everything but it was fun", "straighter this time":
            #: no subject of its own, so it rides on the sentence before.
            out += ", " + body
        elif sentences and not body.lower().startswith(("still ", "going to ")):
            out += ". " + realise.opening(body)
        elif _STILL_VERB.match(body):
            out += ", but you " + body
        elif body.lower().startswith("still "):
            out += ", though you're " + body
        elif body.lower().startswith("going to "):
            out += ", and you're " + body
        elif (end := _CLOSING_QUOTE.sub("", out.rstrip())).endswith(("?", "!")) or _a_sentence(out) or _a_sentence(body):
            #: "That's fascinating; What drew you to it?; ..." ran sentences together (INBOX 1420);
            #: a question closed by its quote mark ('... ever done?"; These help') ended one too (2026-12-07).
            out = out.rstrip() + ("" if end.endswith(("?", "!", ".")) else ".") + " " + realise.opening(body)
        else:
            out += "; " + body
    return out


_SUBJECT_START = lazy_compile(r"^(?:i|you|we|he|she|they|it|that|this|these|those|there|what|how|why|who|when|where)(?:'\w+|’\w+)?\b", re.I)
#: The quote marks a quoted sentence closes on, read past to see how it ends.
_CLOSING_QUOTE = lazy_compile("(?<![\"'”’])[\"'”’]+$")


def _a_sentence(body: str) -> bool:
    """A body that is a whole sentence (a subject and its verb, or a
    question), not a list entry: joined by a stop, never a ";"."""
    body = body.strip()
    return body.endswith("?") or bool(_SUBJECT_START.match(body) and (_FINITE.search(body) or re.match(r"\w+(?:'|’)\w+", body)))


#: Not "back in July", a month gone by (INBOX 1483).
_FOR_MONTH = lazy_compile(r"\b(?<![Bb]ack )(?:for|in|by|until) (" + MONTH_ALT + r")\b")


#: What a price is per: two prices on different periods ("$1,200 a month",
#: "$80 a week") have no gap between them.
_PER = lazy_compile(r"(?:\ba|\bper|\beach|\bevery|/)\s*(day|week|month|year|hour|night)\b", re.I)
#: A gap is the budget against what was spent, the ask against the offer:
#: it needs one word of each side.
#: Two things weighed against each other in one line ("The Logitech is about
#: $230 and the Razer is $200"): each is named and priced, so the gap between
#: them is true, which a budget and an unrelated amount are not.
_RIVAL_PRICES = lazy_compile(r"\b[A-Z][\w-]{0,30}(?: [\w-]{1,30}){0,6} is (?:about )?\$\d{1,9}[\d.,]{0,9} and (?:the )?[A-Z][\w-]{0,30}(?: [\w-]{1,30}){0,6} is (?:about )?\$\d")
_PLANNED_PRICE = lazy_compile(r"\b(?:budget|limit|target|goal|estimate|quote|quoted|asking|listing|listed|planned)\b", re.I)
_ACTUAL_PRICE = lazy_compile(r"\b(?:spent|spend|paid|cost|actual|offer|negotiated|saved|came to)\b", re.I)


def _price_gap(body: str) -> str:
    """The gap between two prices of one thing, a budget and what it came to
    (INBOX 870); not between rent and groceries (audit 1030 Z6): the two
    share a period, and one is the plan and the other the outcome."""
    prices = [p.replace(",", "") for p in re.findall(r"\$\s?(\d[\d,]*(?:\.\d+)?)", body)]
    if len(prices) != 2 or prices[0] == prices[1]:
        return ""
    periods = {m.group(1).lower() for m in _PER.finditer(body)}
    if len(periods) > 1 or (periods and len(_PER.findall(body)) == 1) or not ((_PLANNED_PRICE.search(body) and _ACTUAL_PRICE.search(body)) or _RIVAL_PRICES.search(body)):
        return ""
    gap = abs(float(prices[0]) - float(prices[1]))
    return PHRASES["price_gap"].format(gap=("about " if "about $" in body else "") + f"${gap:,.10g}")


def _relate(body: str, today: date | None) -> str:
    """A clause the line's own note does not say (INBOX 870): the gap
    between two prices, or how far off a month it is planned for."""
    if gap := _price_gap(body):
        return gap
    month = _FOR_MONTH.search(body)
    #: Said of a month still to come: a past-tense sentence ("Finished Piranesi
    #: in September", "Met at the conference in June") is behind, not ahead
    #: (audit 1030 Z5).
    if month and today and not _told_in_past(body):
        ahead = (MONTHS_LOWER.index(month.group(1).lower()) + 1 - today.month) % 12
        if ahead >= 2:
            return _vary("months_away").format(away=f"{realise.count_word(ahead)} months")
    return ""


_BE_PAST = frozenset({"was", "were", "had", "did"})
#: Participles that look ahead ("a trip planned for May", "booked for June"):
#: past in form, not in what they tell, so a month after them is still to come.
_AHEAD_PARTICIPLES = frozenset({"planned", "scheduled", "booked", "arranged", "expected"})


def _told_in_past(body: str) -> bool:
    """Whether `body` says something that happened ("you met", "finished")."""
    return any(
        (_did(w) or _past_verb(w)) and w.lower() not in _BE_PAST and w.lower() not in _AHEAD_PARTICIPLES
        for w in re.findall(r"[A-Za-z']+", body)
    )


def _pattern(members: list[composer.NoteView], today: date) -> str:
    """One closing sentence the notes on the right cannot show (INBOX 870):
    how the notes sit in time: stale, one burst, or a steady habit."""
    days = sorted(v.written for v in members if v.written)
    #: Jokes and quotes are kept, not kept up: "may have moved on" is no
    #: thing to say of them.
    if len(days) < 2 or any(_context_note(v) for v in members):
        return ""
    age = (today - days[-1]).days
    span = (days[-1] - days[0]).days
    #: How the notes sit in time is said only when time was asked, and how
    #: stale they are only when the question is about now (INBOX 1441).
    if age >= 21:
        return _vary("stale").format(age=_gap(age)) if _CURRENT.get() else ""
    if not _TIMED.get():
        return ""
    ago = "today" if age <= 0 else f"{_gap(age)} ago"
    if span <= 9:
        #: "Both came within a day", never "All two came" (2026-10-30).
        all_of = "Both" if len(days) == 2 else f"All {realise.count_word(len(days))}"
        return _vary("burst").format(all_of=all_of, span=_gap(max(span, 1)), ago=ago)
    if len(days) >= 3:
        every = _bare_gap(_gap(max(1, round(span / (len(days) - 1)))))
        return _vary("cadence").format(every=every, ago=ago)
    return _vary("fresh").format(ago=ago)


def _row(said: str, fact: Fact) -> dict:
    return {
        "sentence": said,
        "note_id": fact.view.note.get("source_id", fact.view.id),
        "source": fact.sentence.text,
        #: Where in the note, so the mark's peek shows the note's own
        #: sentence under the rewritten line (B5).
        "start": fact.sentence.start,
        "end": fact.sentence.end,
        "score": 1.0,
        "digest": True,
        #: The source's kind, so a closing line reads a document's id in its
        #: own table (INBOX 1357).
        "kind": getattr(fact.view, "kind", "note"),
    }


#: A note's event with a relative time ("Uni starts back next week"): said
#: from today, with its tense, rather than dropped as stale (the owner,
#: 2026-10-11: "seeing the context for uni, classes, next week (in comparison
#: to the current datetime and the datetime that note was written)").
_EVENT = re.compile(
    r"^(?P<subj>[A-Za-z][\w&' -]{1,40}?) (?P<verb>starts?|begins?|opens?|ends?|finish(?:es)?|is|are|goes|go)"
    r"(?P<adv> back| again| up)? (?P<when>[a-z ]+?)\.?$",
    re.I,
)
#: The relative times an event is said from today with: the recogniser
#: must read the whole of `when` as one day or span, opening with one of these.
_EVENT_WHEN = ("next ", "this ", "tomorrow")


def _event(text: str, written: date | None):  # noqa: ANN202
    """`_EVENT`'s match when its time is one relative day or span the
    recogniser reads ("next week", "tomorrow", "next friday"), else None."""
    m = _EVENT.match(text)
    if m is None or written is None:
        return None
    when = m.group("when")
    whole = [s for s in _spans(when, written) if s.kind in ("date", "range") and s.start == 0 and s.end == len(when)]
    return m if whole and when.lower().startswith(_EVENT_WHEN) else None
_BACK_AT = {"uni", "university", "school", "college", "work", "the gym", "training", "classes", "class"}
_PAST = {"start": "started", "starts": "started", "begin": "began", "begins": "began", "open": "opened", "opens": "opened",
         "end": "ended", "ends": "ended", "finish": "finished", "finishes": "finished", "is": "was", "are": "were",
         "go": "went", "goes": "went"}


def _when_now(when: str, written: date, today: date) -> tuple[str, bool]:
    """A note's "next week" said from today, and whether it is still ahead.
    The day it meant is the app's one resolver's (`when.span`, which also
    draws a note card's "Mentions" chip), anchored on the day it was written;
    only the saying is here: still "next week" the week it was written, the
    week of its Monday once that week has gone, in the past tense."""
    found = when_words.span(when.lower(), written, "future")
    if found is None:
        return when, True
    start, _end, unit = found
    if unit == "day":
        gap = (start - today).days
        return ({0: "today", 1: "tomorrow"}.get(gap) or f"on {_day(start, today)}"), gap >= 0
    if unit == "month":
        ahead = (start.year, start.month) >= (today.year, today.month)
        same = (start.year, start.month) == (today.year, today.month)
        return ("this month" if same else f"in {MONTHS[start.month - 1]}"), ahead
    weeks = (start - (today - timedelta(days=today.weekday()))).days // 7
    return ({0: "this week", 1: "next week"}.get(weeks) or f"the week of {_day(start, today)}"), weeks >= 0


def _event_clause(m: re.Match, written: date, today: date) -> tuple[str, bool]:
    """The event said from today, and whether it is still ahead."""
    when, ahead = _when_now(m.group("when"), written, today)
    subj, verb, adv = m.group("subj").strip(), m.group("verb").lower(), (m.group("adv") or "")
    place = subj.lower()
    if place in _BACK_AT and adv.strip() == "back" and verb.startswith(("start", "begin", "go")):
        return (f"you're back at {place} {when}" if ahead else f"you went back to {place} {when}"), ahead
    name = subj if subj[:1].isupper() and subj.split()[0].lower() not in ("the", "a", "my") else subj[:1].lower() + subj[1:]
    return f"{name} {verb if ahead else _PAST.get(verb, verb)}{adv} {when}", ahead


def _woven(own: list[Fact]) -> tuple[list[str], list[str]]:
    """The note's other facts as (said as the person's own, said after)."""
    told, trailing = [], []
    for f in own:
        body = _fragment(f.body, _NAMES.get())
        timed = f.label if _TIME_LABEL.match(f.label + " x") else ""
        if timed and timed.lower() not in body.lower():
            body = f"{body} {timed.lower()}"
        (told if re.match(r"you\b|you're\b|your\b", body) else trailing).append(body)
    return told, trailing


def _narrated_line(clause: str, told: list[str], trailing: list[str], ahead: bool) -> str:
    line = clause[0].upper() + clause[1:]
    if told:
        line += f", and {_vary('told')} {realise.join_items(told)}"
    if trailing and not ahead:
        line += f", with {realise.join_items(trailing)}"
    line += "."
    if trailing and ahead:
        weekly = " each week" if _DAYS_PLURAL.search(" ".join(trailing)) and "every" not in " ".join(trailing) else ""
        line += " " + _vary("told_future").format(np=realise.join_items(trailing) + weekly)
    return line


def _narrate(out: _Out, view, facts: list[Fact], today: date) -> set:  # noqa: ANN001
    """One note told as what happened, when it has an event with a relative
    time: the event from today ("you're back at uni next week"; months on,
    "you went back to uni the week of 24 July"), then its facts woven in
    with a reporting verb, one citation for the line. The keys of the
    sentences said, for `_lines` to skip; empty when the note has no event."""
    event = next((s for s in view.sentences if s.kind == "prose" and _event(s.text.strip(), view.written)), None)
    if event is None or not view.written:
        return set()
    clause, ahead = _event_clause(_event(event.text.strip(), view.written), view.written, today)
    own = sorted((f for f in facts if f.view.id == view.id and f.sentence.key != event.key), key=lambda f: f.sentence.start)[:3]
    line = _narrated_line(clause, *_woven(own), ahead)
    out.lines.append(line)
    said = [event, *(f.sentence for f in own)]
    row = {
        "sentence": line.rstrip("."), "note_id": view.note.get("source_id", view.id), "source": event.text,
        "start": event.start, "end": event.end, "score": 1.0, "digest": True,
    }
    if len(said) > 1:
        row["parts"] = [{"note_id": row["note_id"], "source": s.text, "start": s.start, "end": s.end} for s in said]
    out.rows.append(row)
    return {s.key for s in said}


_HAS_SUBJECT = lazy_compile(r"(?:you|we|i|they|he|she|it|you're|we're|i'm|they're)\b", re.I)


def _opening_line(members, facts: list[Fact], today: date, topic: str) -> tuple[str, list[Fact]]:  # noqa: ANN001
    """The opening of an overview, and the facts still to say. It answers in
    the person's terms (INBOX 870): where they have got to, or how much is
    left unticked, not only how many notes."""
    opening = PHRASES["overview"].format(count=count_of(members, composer_overview.pooled(len(members))), topic=topic, span=_span(members, today))
    #: The newest decision on the thread is where you landed; an older one it reversed is not (L-chat-485).
    landed = max((f for f in facts if f.label == "Where you landed"), key=lambda f: f.view.written or date.min, default=None)
    left = [f for f in facts if f.label == "Still to do"]
    if landed:
        said = _fragment(landed.body, _NAMES.get())
        key = "landed_said" if _HAS_SUBJECT.match(said) else "landed"
        if _WE.match(said):
            #: A note's "we" is the writer's and someone else's: reported, not
            #: spliced after "you're" or run on from the count (audit 1030 Z1).
            key, said = "landed_we", said[:1].lower() + said[1:]
        elif key == "landed_said" and not re.match(r"I\b", said):
            said = said[:1].lower() + said[1:]
        opening = _vary(key).format(opening=opening.rstrip("."), landed=said)
        #: Said once, up front, as the answer; not again as a line.
        return opening, [f for f in facts if f is not landed]
    if left:
        opening = _vary("open_count").format(opening=opening.rstrip("."), left="one thing" if len(left) == 1 else f"{realise.count_word(len(left))} things")
    return opening, facts


#: A line that already says when ("on Monday", "yesterday", "last week").
_SAYS_WHEN = lazy_compile(r"\b(?:(?:on )?(?:mon|tues|wednes|thurs|fri|satur|sun)day|yesterday|today|tonight|last (?:week|month|night|weekend)|this (?:week|morning)|\w+ ago)\b|^(?:back )?in \w+,|^(?:on|in the week of) \d{1,2} \w+", re.I)
#: A past-tense line that is not an event: a taste or a report ("you liked
#: pasta", "you mentioned that ...").
_NOT_AN_EVENT = lazy_compile(
    r"\b(?:liked|loved|enjoyed|wanted|needed|preferred|hated|wished|hoped|mentioned|noted|wrote|said|saved|thought|believed)\b", re.I)


_COMMON = {"that", "this", "with", "your", "have", "were", "from", "about", "then", "they", "them", "there", "back", "also", "still", "after", "before", "into", "over", "when", "what", "went", "told", "said", "note"}


def _one_activity(lines: list[str]) -> bool:
    """Two event lines share a word of their own ("golf", "run")."""
    words = [set(re.findall(r"[a-z]{4,}", x.lower())) - _COMMON for x in lines]
    return any(a & b for i, a in enumerate(words) for b in words[i + 1:])


def _is_event(line: str) -> bool:
    return recognise_questions.told_as_past(line) and not _NOT_AN_EVENT.search(line)


def _event_lines(out: _Out, members) -> list[tuple[int, object]]:  # noqa: ANN001
    """(line index, note) for each told line that is one note's event on a
    day of its own; empty unless two or more notes, on two or more days."""
    by_id = {v.note.get("source_id", v.id): v for v in members}
    told = [(at, by_id.get(row["note_id"])) for at, row in enumerate(out.rows, start=1)]
    events = [(at, v) for at, v in told if v and v.written and at < len(out.lines) and _is_event(out.lines[at])]
    separate = len({v.id for _a, v in events}) >= 2 and len({v.written for _a, v in events}) >= 2
    separate = separate and _one_activity([out.lines[a] for a, _v in events])
    return events if separate and len(out.lines) == len(out.rows) + 1 else []


_MONTHS_RE = r"(?:jan|febr)uary|march|april|may|june|july|august|(?:sept|nov|dec)ember|october"
#: "On Friday 23 October, you went": the absolute date a weekday carries (1441: relative or none).
_DATED_LEAD = lazy_compile(rf"^on {WEEKDAY_ANY},? \d{{1,2}} (?:{_MONTHS_RE}),?\s+", re.I)
_DATED_DAY = lazy_compile(rf"\b({WEEKDAY_ANY}),? (\d{{1,2}}) ({_MONTHS_RE})(?: (\d{{4}}))?\b", re.I)


def _undated_past(found: re.Match, today: date) -> str:
    """The weekday alone for a date gone by; a date still ahead ("Deadline:
    Monday 16 November 2026") is a fact and keeps its day, month and year
    (bt-compcomp-1109 item 4: it was cut to "Monday 2026")."""
    month = [m for m in MONTHS if m.lower().startswith(found.group(3).lower()[:3])]
    try:
        day = date(int(found.group(4) or today.year), MONTHS.index(month[0]) + 1, int(found.group(2)))
    except (ValueError, IndexError):
        return found.group(1)
    return found.group(0) if day >= today else found.group(1)


def _each_says_its_day(out: _Out, members, today: date) -> None:  # noqa: ANN001
    """**Separate events of one activity each say their own day** (INBOX
    1668, the narrow exception to 1441: "the how it went part is kinda
    innaccurate as they are completely separate events and time periods").
    An answer that tells two or more notes, each as something that happened
    on a different day, leads each with its day, relative ("last month", "on
    Monday"), so they read as separate occasions; a line that says its day
    already is left. Every other answer keeps 1441: no day unasked."""
    if _TIMED.get():
        return
    events = _event_lines(out, members)
    held = _REGISTER.set("casual")
    try:
        _drop_absolute_days(out, members, today)
        for at, view in events:
            line = out.lines[at]
            if not _SAYS_WHEN.search(line):
                out.lines[at] = _lead_day(view.written, today) + line[:1].lower() + line[1:]
                #: The citation's words are the line's (grounding finds them in the text).
                out.rows[at - 1]["sentence"] = out.lines[at].rstrip(".")
    finally:
        _REGISTER.reset(held)


def _drop_absolute_days(out: _Out, members, today: date) -> None:  # noqa: ANN001
    """A weekday that came with its date ("On Friday 23 October, you went")
    says its day as any other line does here: relative, or the weekday alone
    (1441: no date unasked). Review of INBOX 1668 c."""
    by_id = {v.note.get("source_id", v.id): v for v in members}
    for at in range(1, len(out.lines)):
        line = out.lines[at]
        if not (_DATED_LEAD.match(line) or _DATED_DAY.search(line)):
            continue
        view = by_id.get(out.rows[at - 1]["note_id"]) if at - 1 < len(out.rows) else None
        bare = _DATED_LEAD.sub("", line)
        if bare != line and view is not None and view.written:
            bare = _lead_day(view.written, today) + bare[:1].lower() + bare[1:]
        else:
            bare = _DATED_DAY.sub(lambda m: _undated_past(m, today), realise.opening(bare))
        if at - 1 < len(out.rows) and out.rows[at - 1].get("sentence"):
            out.rows[at - 1]["sentence"] = bare.rstrip(".")
        out.lines[at] = bare


def _told_lines(out: _Out, members, facts, today: date, kind: str, moved: str) -> None:  # noqa: ANN001
    told: set = set()
    if not moved:
        for view in members:
            told |= _narrate(out, view, facts, today)
    _lines(out, facts, LINES[kind] - (len(out.lines) - 1), skip=told, by_day=today, more=kind == "overview", weave=True)
    if kind == "overview" and not moved:
        _each_says_its_day(out, members, today)


def _overview_opening(out: _Out, question: str, members, facts, today: date, kind: str, counted=None) -> tuple[str, list[Fact]]:  # noqa: ANN001
    """The overview's first line (the change, the "likes" count or the
    opening), and the facts left to say, each note cut to its gist."""
    topic = _topic(question, members)
    moved = _progress(members, today) if _GOING.search(question) else ""
    if moved:
        out.lines.append(moved)
        quiet = _gone_quiet(members)
        if quiet:
            out.closing.append(quiet)
        return moved, facts
    if kind == "likes":
        times = {1: "once", 2: "twice"}.get(len(members)) or f"{realise.count_word(len(members))} times"
        out.lines.append(PHRASES["likes"].format(topic=topic, times=times, span=_span(members, today)))
    else:
        opening, facts = _opening_line(counted or members, facts, today, topic)
        out.lines.append(_with_loose(opening, question, members, counted))
    return moved, _gists(members, facts)


def _with_loose(opening: str, question: str, members, counted) -> str:  # noqa: ANN001
    """"You have three notes about bread, and one more only loosely related.": the notes the lead does not count but the
    answer tells under "The rest are only loosely related to" are counted beside it, so the lead and the list agree (L-chat-424).
    One with no word of the question is padding (`_below_the_floor`); a word in the text alone can be another sense."""
    stems = {composer._stem(w) for w in composer.subject_terms(clean(question))}  # noqa: SLF001
    kept = {v.id for v in counted or ()}
    loose = [v for v in members if counted and v.id not in kept and any(composer._holds(st, v.title_words | v.filed_words) for st in stems)]  # noqa: SLF001
    if not loose or not opening.endswith("."):
        return opening
    return f"{opening[:-1]}, and {realise.count_word(len(loose))} more only loosely related."


def _below_the_floor(group, by_id: dict, question: str) -> bool:  # noqa: ANN001
    """A loosely related group none of whose notes holds a word of the question is
    padding, not part of the answer: the Also column has it (INBOX 1705)."""
    stems = {composer._stem(w) for w in composer.subject_terms(clean(question))}  # noqa: SLF001
    if group.band != "loose" or group.in_topic or not stems:
        return False
    return not any(composer._holds(st, by_id[i].words | by_id[i].title_words | by_id[i].filed_words) for st in stems for i in group.ids)  # noqa: SLF001


def _framed(out: _Out, question: str, members, facts, today: date, groups: list) -> None:  # noqa: ANN001
    """An overview said by theme, closest first (INBOX 1310, the owner: "it
    just lists every entry, it has no frame of reference"): each group opens
    on one line saying why it answers and how its notes go together, then
    its notes, told oldest first; past the short answer, behind Show more."""
    out.framed = True
    by_id = {v.id: v for v in members}
    told_order = {v.id: n for n, v in enumerate(members)}
    for group in groups:
        #: Named in the order its notes are told below.
        group.ids.sort(key=told_order.get)
    notes = [v.note for v in members]
    topic = _topic(question, members)
    budget = LINES["overview"]
    lead = composer_frame.lead_line(groups, notes, len(members))
    if lead and out.lines:
        out.lines[0] = f"{out.lines[0]} {lead}"
    #: A note whose quoted name says "this week" or "tomorrow" is named by its day once that day has gone (L-general-744).
    stale = composer_note_time.stale_ids(members, today)
    for n, group in enumerate(groups):
        line = composer_frame.group_line(group, notes, topic, _heading_said, n, stale)
        if _below_the_floor(group, by_id, question):
            continue
        shelf = out.lines if budget > 0 else out.more
        shelf.append(line)
        at, from_lines, from_more = len(shelf) - 1, len(out.lines), len(out.more)
        held = [f for f in facts if f.view.id in group.ids]
        told: set = set()
        for i in group.ids:
            told |= _narrate(out, by_id[i], held, today)
        budget -= min(max(budget, 0), _lines(out, held, max(budget, 0), skip=told, by_day=today, more=True, weave=True))
        #: A quote the group's line made of a whole note is not said again.
        again = composer_frame.echoed(group, notes, " ".join(out.lines[from_lines:] + out.more[from_more:]))
        if again:
            shelf[at] = composer_frame.group_line(group, notes, topic, _heading_said, n, again | stale)


def _in_named_category(question: str, members) -> set[int]:  # noqa: ANN001
    """The members filed in the category the question names."""
    named = (_named_category(clean(question), members) or "").strip().lower()
    return {v.id for v in members if named and str(v.note.get("category") or "").strip().lower() == named}


def _not_notes(members) -> set[int]:  # noqa: ANN001
    """A document, board or stored item is in the pool because its own words hold the question: never loose (L-chat-668)."""
    return {v.id for v in members if v.note.get("kind") not in (None, "", "note")}


def _counted_groups(question: str, members, kind: str) -> tuple[list, list | None]:  # noqa: ANN001
    """The frame's groups, and the members the count is of: notes the frame
    calls "more loosely related" are listed as that and not counted, so the
    count and the list share one set (audit 1030 Z9). A note the question's
    own category holds is never loose (INBOX 1665 a: "seven notes" over eleven), nor one that names the subject
    itself ("The harbor wall walk ...", asked about harbor; L-general-3263)."""
    names = composer_rank.named_for(clean(question), members)
    held = _in_named_category(question, members) | _not_notes(members)
    groups = composer_frame.groups([v.note for v in members], composer_frame.skip_words(clean(question), [v.note for v in members if v.id in held])) if kind == "overview" and not _GOING.search(question) else []
    groups = composer_rank.split_loose(groups, held, names)
    loose = {i for g in groups if g.band == "loose" and not g.in_topic for i in g.ids}
    return groups, ([v for v in members if v.id not in loose] if loose else None)


def _overview_tail(out: _Out, kind: str, members, today: date, moved, shown: int) -> None:  # noqa: ANN001
    pattern = "" if moved else _pattern(members, today)
    if pattern:
        out.closing.append(pattern)
    hidden = untold(members, out.rows)
    if kind != "overview" or not hidden:
        return
    #: Every note the opening counts is told, named or counted (INBOX 1524:
    #: "it said 4 notes but only showed or mentioned 2"): a few untold notes
    #: by name, more than that as a count.
    if len(hidden) <= 3 and shown <= LINES[kind]:
        called = [composer_frame.short_name(v.note, _heading_said) for v in hidden]
        names = list(dict.fromkeys(linked(v, name) for v, name in zip(hidden, called)))
        #: "The other is X" for one, and each note the line names is cited, so
        #: the count, the names and the sources are one set (INBOX 1561).
        out.lines.append(PHRASES["more_named" if len(names) > 1 else "more_named_one"].format(names=realise.join_items(names)))
        for v, name in zip(hidden, called):
            out.rows.append({"sentence": name, "note_id": v.note.get("source_id", v.id), "source": name, "score": 1.0, "digest": True,
                             "kind": kind_of(v)})
    else:
        #: Behind Show more when there is one, so it ends the notes and never stands in the middle of them (audit b1).
        (out.more or out.lines).append(PHRASES["more_right"].format(count=count_of(hidden, len(hidden) + composer_overview.pooled(len(members)) - len(members)).capitalize()))


#: A name a summary line can carry: a title or a short noun phrase, never a
#: quoted sentence or "the note that starts ..." (composer-1031).
_CLEAN_NAME = lazy_compile(r"^(?!the note that starts|[“\"])")


def _summary_names(members) -> str:  # noqa: ANN001
    """"Cloud computing, Essay plan and eight more": two or three notes by a
    clean name, their own titles first, then how many more (composer-1031,
    item 3)."""
    named = [composer_frame.without_own_day(composer_frame.short_name(v.note, _heading_said)) for v in members]
    order = sorted(range(len(named)), key=lambda i: (not _CLEAN_NAME.match(named[i]), named[i].startswith(("the note", "your ")), i))
    picked = list(dict.fromkeys(named[i] for i in order))[: 3 if len(members) == 3 else 2]
    rest = len(members) - len(picked)
    return realise.join_items([*picked, f"{realise.count_word(rest)} more"] if rest > 0 else picked)


def _summarised(out: _Out, members, kind: str, framed: bool, moved: str) -> bool:  # noqa: ANN001
    """An overview of more notes than it has lines for names a few of them
    and counts the rest, under the count (INBOX 1461: "it just lists every
    entry"); a framed one names its notes by group instead."""
    if kind != "overview" or framed or moved or len(members) <= LINES["overview"]:
        return False
    out.lines.append(_vary("overview_names").format(names=_summary_names(members)))
    return True


def _fold_past_budget(out: _Out, kind: str) -> None:
    """At most LINES[kind] told lines under the opening; the rest go behind
    Show more, in the order told, ahead of what is already folded."""
    keep = 1 + LINES[kind]
    if len(out.lines) > keep:
        out.more[:0] = out.lines[keep:]
        del out.lines[keep:]


def _story_unit(v, gisted: list[Fact], today: date):  # noqa: ANN001, ANN202
    """One note as a clause of the story: its own told line (an event, else its facts), cut down by `composer_story`."""
    scratch = _Out()
    held = [f for f in gisted if f.view.id == v.id]
    _narrate(scratch, v, held, today)
    if not scratch.lines:
        _lines(scratch, held, 1, by_day=today, weave=True)
    return composer_story.clause_of(v, scratch.lines[0] if scratch.lines else "", scratch.rows[0] if scratch.rows else None)


def _story_tellable(members, facts, today: date, lead):  # noqa: ANN001
    """The dated notes, their plan, units and the lead's unit, or None when the notes do not fit the story shape."""
    planned = composer_story.plan_of(members, lead)
    if planned is None:
        return None
    dated, plan = planned
    gisted = _gists(members, facts)
    units = [_story_unit(v, gisted, today) for v in dated]
    first = _story_unit(lead, gisted, today) if lead is not None and lead.written else None
    if None in units or (lead is not None and first is None) or composer_account.only_quotes([str(u) for u in units]):
        return None
    return dated, plan, units, first


def _storied(out: _Out, question: str, members, facts, today: date) -> bool:  # noqa: ANN001
    """An overview of several dated notes written as paragraphs (INBOX 1743):
    the lead, a paragraph a stretch, the read of how it went, one insight.
    False, with `out` untouched, when the notes do not fit that shape."""
    lead = members[0] if len(members) > composer_story.MAX_NOTES else None
    told = _story_tellable(members, facts, today, lead)
    if told is None:
        return False
    dated, plan, units, first = told
    out.framed = True
    out.threads = composer_story.threads(dated)
    composer_story.story(out, count_of(members, composer_overview.pooled(len(members))), units, [v.written for v in dated], _topic(question, members), plan, composer_story.themed(dated), (first, lead.written if first else None))
    if (whole := composer_overview.pooled(len(members))) > len(dated) + (lead is not None):
        #: The lead counts every note; the story tells the pool it read, and says so.
        out.lines.append(f"That tells {realise.count_word(len(dated) + (lead is not None))} of the {whole}; ask for a month or a tag to see the rest.")
    return True


#: A question that asks for the figure ("count my notes about Hobart", "how many notes on Sara"): the count, not a story.
_COUNT_ASKED = lazy_compile(r"^\W*(?:please\s+)?(?:how many|(?:the )?number of|count|tally|check|total)\b", re.I)


def _defined(question: str, members) -> bool:  # noqa: ANN001
    """A note is titled for the subject ("Mossy the moss monster" for "mossy"): the answer is that note's facts first
    (L-chat-317); the chronology is for a topic no note defines, or a question about the course of it."""
    topic = _topic(question, members).lower()
    return bool(topic) and any(v.titled and topic in (v.title or "").lower() for v in members)


def _definer_first(question: str, members, facts):  # noqa: ANN001
    """One ranking for the lines: the note titled for the subject first, the rest as they were (L-chat-318)."""
    if _HISTORY_ASKED.search(question):  # "how has my sourdough gone": the course, oldest first (L-chat-993)
        return sorted(members, key=lambda v: v.written or date.min), sorted(facts, key=lambda f: f.view.written or date.min)
    topic = _topic(question, members).lower()
    if not topic:
        return members, facts
    rank = lambda v: 0 if v.titled and topic in (v.title or "").lower() else 1  # noqa: E731
    return sorted(members, key=rank), sorted(facts, key=lambda f: rank(f.view))


#: A question about the course of the subject, which the chronology answers (L-chat-317).
_HISTORY_ASKED = lazy_compile(r"\bhistory of\b|\bhow (?:has|have|did) .+ (?:gone|changed|developed|progressed)\b|\bover time\b|\btimeline\b", re.I)


def _as_an_account(out: _Out, kind: str, today: date, summary: str) -> None:
    """The told lines as one list where they are mostly quotes, else as they were with the summary over them: the
    names of two notes and a count say nothing the list under them does not."""
    lines = out.lines[1:] + out.more
    told = composer_account.told(lines, out.rows, lambda line: any(f.kind in ("date", "datetime") for f in _spans(line, today)))
    out.lines[1:], out.more[:] = told, []
    _fold_past_budget(out, kind)
    if told == lines:
        out.lines.insert(1, summary)


def _said_plainly(view, sentence) -> str:  # noqa: ANN001
    return _tidy(_second_person(composer_refer.resolved(view, sentence)), view.written)


def _told_as_piece(members: list, name: str, today: date) -> tuple | None:
    def said(view, sentence) -> str:  # noqa: ANN001
        if view.kind != "reminder":
            return _said_plainly(view, sentence)
        text, day = view.title.strip().rstrip("."), _day(view.written, today) if view.written else ""
        if composer_digest_cues.IMPERATIVE_LEAD.match(text):
            return f"you have a reminder to {text[:1].lower()}{text[1:]}{f', {day}' if day else ''}"
        return f"you have a reminder{f' for {day}' if day else ''}: {text}"

    return composer_piece.piece(members, name, said)


#: Up to this many notes are told as one piece whatever their form.
_FEW = 7
#: "Show me my running notes" asks for the notes, so how many there are is part of the answer.
_NOTES_ASKED = lazy_compile(r"\bnotes\b", re.I)


#: "Budget: flights 312, food 400", "Portugal reading: ...": a line that opens on its own label.
_LABEL = lazy_compile(r"\s*#*\s*[^.:!?\n]{2,40}: \S")


def _labelled(members) -> bool:  # noqa: ANN001
    """Whether many notes are mostly labelled lines: they are a list as they stand, and run together they lose what each is."""
    return len(members) > _FEW and 2 * sum(bool(_LABEL.match(str(v.note.get("content") or ""))) for v in members) > len(members)


def _filed_under(question: str, members) -> bool:  # noqa: ANN001
    """Whether many notes are a category or a tag asked for by its name ("courses & study", "pottery"): a set of notes, told
    as its story or line by line under a count (INBOX 1743, gold B5), where a name many notes mention is told as one piece."""
    stems = {composer._stem(w) for w in composer.subject_terms(clean(question))}  # noqa: SLF001
    filed = sum(bool(stems) and all(composer._holds(st, v.filed_words) for st in stems) for v in members)  # noqa: SLF001
    return len(members) > _FEW and 2 * filed > len(members)


def _overview(out: _Out, question: str, members, facts, today: date, kind: str) -> None:  # noqa: ANN001
    """An overview in the shape its notes ask for; one that would read the notes out is told as a piece instead."""
    told = _Out()
    _overview_shaped(told, question, members, facts, today, kind)
    topic = _topic(question, members)
    asked = composer_overview.topic(question) or composer_overview.named_alone(question)
    listed = _labelled(members) or _filed_under(question, members)
    told_so = any(p.search(question) for p in (_HISTORY_ASKED, _GOING, _COUNT_ASKED, _NOTES_ASKED))
    plain = kind == "overview" and asked and len(members) <= composer_piece.NOTES and not listed and not told_so and composer_piece.reads_out(told.lines + told.more)
    made = _told_as_piece(_definer_first(question, members, facts)[0], topic, today) if plain else None
    if made:
        told.lines, told.more, told.rows = made
        told.closing, told.spare, told.framed, told.piece = [], (), True, True
    for name, value in vars(told).items():
        setattr(out, name, value)


def _overview_shaped(out: _Out, question: str, members, facts, today: date, kind: str) -> None:  # noqa: ANN001
    if _HISTORY_ASKED.search(question):
        members, facts = _filed_first(question, members, facts)
    if kind == "overview" and (_HISTORY_ASKED.search(question) or not _defined(question, members)) and not _GOING.search(question) and not _COUNT_ASKED.search(question) and _storied(out, question, _chosen_members(question, members, kind), facts, today):
        return
    members, facts = _definer_first(question, members, facts)
    groups, counted = _counted_groups(question, members, kind)
    moved, facts = _overview_opening(out, question, members, facts, today, kind, counted)
    shown_notes = {f.view.id for f in facts}
    framed = bool(groups and not moved)
    summed = _summarised(out, counted or members, kind, framed, moved)
    if framed:
        _framed(out, question, members, facts, today, groups)
    else:
        #: The summary heads the lines and is not one of them: the five told
        #: lines and "Show five more" stay as they were (gold B5).
        summary = out.lines.pop() if summed else ""
        _told_lines(out, members, facts, today, kind, moved)
        if summed:
            _as_an_account(out, kind, today, summary)
    #: The pattern line counts the notes the opening counts (audit 1031 C6).
    _overview_tail(out, kind, counted or members, today, moved, len(shown_notes))


_CJK_ENDS = "。！？）」』】〕"
_CJK_STOP = re.compile(r"([。！？）」』】〕\u3040-\u30ff\u4e00-\u9fff])\.(?!\.)")
_GOING = lazy_compile(r"\bhow(?:'s| is| are) .+ going\b|\bprogress\b|\bhow am i (?:going|doing)\b", re.I)


#: "What's the latest on uni", "the most recent thing about X", "when did I
#: last ...": the newest note that fits, not the first the search ranked. Defined in composer_aliases (below the digest).
_LATEST_ASK = composer_aliases.LATEST_ASK


_PRONOUN_OPENERS = frozenset({"he", "she", "they", "his", "her", "their", "hes", "shes"})


#: "what is X", "who's X": an ask for the thing itself, where a note titled X is the answer.
_NAMES_A_THING = re.compile(r"^\s*(?:what|who)(?:'s|’s|\s+(?:is|are|was))\b", re.I)


#: "When is the dentist", "when does the term start": the day still to come, not the one that went by.
_WHEN_NOW = re.compile(r"^\s*(?:when(?:'s|\u2019s|s|\s+(?:is|are|does|will))|what\s+(?:day|date|time)\s+(?:is|are|does|will))\b", re.I)


def _ahead(fact: Fact, today: date) -> bool:
    """Whether the sentence names a day that is today or still to come (R3-18)."""
    from tessellate.ai import composer_named_days

    return any(fact.sentence.start <= at < fact.sentence.end for _day, at in composer_named_days._days_named(fact.view, today, "future"))  # noqa: SLF001


#: "When did I last see the dentist": the day that went by, never the booking still ahead.
_WHEN_LAST = re.compile(r"^\s*(?:when\s+(?:did|have)\s+(?:i|we)\s+last|when\s+was\s+the\s+last\s+time\s+(?:i|we))\b", re.I)


def _behind_if(on: bool, fact: Fact, today: date | None) -> bool:
    """Whether a "when did I last" ask is answered by a sentence naming a day that has gone by."""
    from tessellate.ai import composer_named_days

    return on and today is not None and any(fact.sentence.start <= at < fact.sentence.end for _day, at in composer_named_days._days_named(fact.view, today, "past"))  # noqa: SLF001


def _ahead_if(on: bool, fact: Fact) -> bool:
    """Whether a present-tense "when" ask is answered by a day still to come (R3-18)."""
    return on and _ahead(fact, _TODAY.get())


#: "what am I reading": the doing as it is going on, which a sentence saying it leads (R3-22).
_AM_DOING = re.compile(r"^\s*what (?:\w+ )?am i (?:\w+ )?([a-z]{3,}ing)\b", re.I)


def _says_now(going_on: re.Pattern | None, fact: Fact) -> bool:
    """Whether the sentence says the doing asked about ("Currently reading Piranesi")."""
    return bool(going_on and going_on.search(fact.sentence.text))


def _opening(fact: Fact) -> bool:
    """Whether the sentence is the first its note says."""
    return bool(fact.view.sentences) and fact.sentence is fact.view.sentences[0]


#: The verb a question asks with ("how do I feed the starter", "who teaches Spanish", "what did Hannah
#: think of it"): the sentence that holds it answers, before one that only names the subject (R9-2).
_ASK_VERB = lazy_compile(
    r"\b(?:how (?:do|can|should|would|did) (?:i|we|you|they)|what (?:did|do|does|should) (?:i |we |you |they |he |she |\w+ )?|who(?:m)?|how to) *([a-z]{3,})\b", re.I)
#: "how much flour for the starter": the thing asked for is the attribute.
_ASK_NOUN = lazy_compile(r"\bhow (?:much|many) ([a-z]{3,}) (?:for|of|do|does|did|is|are)\b", re.I)
#: "my last run", "the last one": the newest by the sentence's own day, as "latest" asks.
_LAST_ONE = re.compile(r"\b(?:my|the) last (?!week|month|year|night|weekend|time|few)\w+", re.I)
_NOT_AN_ASK_VERB = frozenset("is are was were have has had get got put find know need mention mentions write wrote the my and for did does".split())
#: What a note says in place of the ask's verb.
_ASK_VERB_SAYS = {
    "think": "think thought loved liked hated enjoyed disliked", "teach": "teach teacher taught", "love": "love loved liked",
    "like": "like liked loved", "eat": "eat eats ate", "live": "live lives lived", "feed": "feed fed",
    "say": "say says said tell tells told", "want": "want wants wanted",
}


#: "why is my bread dense": the word that says what is wrong is the point of the question (R9-2).
_ASK_PREDICATE = lazy_compile(r"^why (?:is|are|was|were) (?:my|the|our) [a-z]{3,20} (?P<word>[a-z]{4,20})$", re.I)


def _predicate_stems(question: str) -> set[str]:
    """The stem of the word a "why is my X <word>" question asks the reason of; empty for any other question."""
    found = _ASK_PREDICATE.match(" ".join(clean(question).split())[:120].rstrip("?.! ")) if question else None
    return {composer._stem(found["word"].lower())} if found else set()  # noqa: SLF001


def _ask_stems(question: str) -> set[str]:
    """The stems that say the question's own verb: empty when it has none."""
    found = _ASK_VERB.search(clean(question)) or _ASK_NOUN.search(clean(question))
    verb = (found.group(1) if found else "").lower()
    if not verb or verb in _NOT_AN_ASK_VERB:
        return set()
    stem = composer._stem(verb)  # noqa: SLF001
    return {stem, *(composer._stem(w) for w in _ASK_VERB_SAYS.get(stem, "").split())}  # noqa: SLF001


def _sentence_day(fact: Fact) -> date:
    """The latest day the sentence names itself ("ran 12 km on 8 November"), else the day it was written."""
    days = [f.value.date() if isinstance(f.value, datetime) else f.value for f in _spans(fact.sentence.text, fact.view.written) if f.kind in ("date", "datetime")]
    return max(days) if days else (fact.view.written or date.min)


def _fact_words(f: Fact) -> set:
    """"He works on the data team" in the note titled "Tom" is Tom's line (audit 1031 C1); a sentence's own words beat the note's."""
    words = set(f.sentence.words)
    return words | f.view.title_words if f.sentence.words and f.sentence.words[0] in _PRONOUN_OPENERS else words


def _says_the_ask(f: Fact, words: set, asks: set, stems: set, predicate: frozenset | set = frozenset()) -> bool:  # noqa: B008
    """The sentence that holds the ask's own verb, in a note that holds the rest of the subject (R9-2), or the
    word a "why is my bread dense" asks the reason of (R9-2)."""
    if any(composer._holds(st, words) for st in predicate):  # noqa: SLF001
        return True
    if not asks or not any(composer._holds(st, words) for st in asks):
        return False
    return all(composer._holds(st, f.view.words | f.view.title_words | f.view.filed_words) for st in stems - asks)


def _names_it(text: str, names_a_thing: bool, subject_words: list) -> bool:
    """"is called Doug", "Builder is Marek": the sentence says what the subject is (R9-3)."""
    if not (names_a_thing and subject_words):
        return False
    return bool(re.search(rf"\b(?:is|are|was) (?:called |named |known as )?(?:the )?{re.escape(' '.join(subject_words))}\b", text, re.I))


def _yes_no(question: str) -> bool:
    from tessellate.ai import composer_intent  # at the call: composer_intent reads the digest

    return bool(composer_intent._PRESENT_ASK.match(question or ""))  # noqa: SLF001


def _titled_for_yes_no(f: Fact, stems: set[str], yes_no: bool) -> bool:
    """A yes/no ask's subject is the note titled for it."""
    return bool(yes_no and stems and f.view.titled and all(composer._holds(st, f.view.title_words) for st in stems))


#: Words a heading can carry beside its subject and still be the note that defines it: "Reading list", "Budget November".
_HEADING_EXTRA = frozenset({"list", "checklist", "note", "notes", *MONTHS_LOWER})


def _title_is_subject(f: Fact, stems: set[str]) -> bool:
    """The note's heading is the subject, bar a kind or month word: the note that defines it (F8, 1110).
    "Dentist bill" is a note about a bill, so a line on the dentist can beat it."""
    return bool(stems and f.view.titled and all(composer._holds(st, f.view.title_words) for st in stems)  # noqa: SLF001
                and not {w for w in f.view.title_words if not composer._holds(w, stems)} - _HEADING_EXTRA)  # noqa: SLF001


def _filed_first(question: str, members: list, facts: list) -> tuple[list, list]:
    """A course is the notes filed under its subject when two or more are; a note that only uses the word is not in it (L-chat-993)."""
    filed = composer_overview.filed_under(set(_subject(question)), members, composer._holds)  # noqa: SLF001
    return (filed, [f for f in facts if f.view in filed]) if filed else (members, facts)


def _chosen_members(question: str, members, kind: str):  # noqa: ANN001
    """The notes an overview counts: the ones the frame does not call loosely related."""
    return _counted_groups(question, members, kind)[1] or members
