"""When the notes do not answer: a constraint that kept no note, an empty
time window, and the "nothing found" answer with a did-you-mean.

Moved whole from `composer.py` (audit AR3, gods-1101): the code is unchanged,
and `composer` re-exports every name here that anything reads, so
`composer.empty_window` still works. Imports run one way, down
the layer list in `composer.py`'s docstring, never back to `composer`.
"""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer_compose, composer_flavor, composer_lines, composer_tables, grounding, personal, realise, recognise as rec
from tessellate.ai.composer_answer import _Answer, _SESSION
from tessellate.ai.composer_ask import _holds, _stem, user_today
from tessellate.ai.composer_help import _result
from tessellate.ai.composer_intent import _ACT_VERBS, _RECALL_VERBS, Plan
from tessellate.ai.composer_phrases import PHRASES
from tessellate.ai.composer_quote import _pick
from tessellate.ai.composer_read import NoteView
from tessellate.ai.composer_select import NOTE_COVERAGE
from tessellate.ai.composer_unfound import _MISSING_MIN, _NOT_A_NOUN, _is_unfound, _seen, topic_word


#: The chat's own voice (natural, professional, playful or plain, a persona's
#: cue included) while `compose` runs: the no-answer is composed in it
#: (composer8). Empty means the two registers the callers already pass.
_REGISTER = composer_flavor.REGISTER


def _filtered(views: list[NoteView], p: Plan) -> tuple[list[NoteView], tuple | None]:
    """The notes the plan's constraints keep, and, when a constraint keeps
    none, which one (to say so rather than answer from the others)."""
    tags = p.constraints.get("tags")
    if tags:
        kept = [v for v in views if {str(t).lower() for t in v.note.get("tags") or []} & set(tags)]
        if not kept:
            return [], ("none_tagged", tags[0])
        views = kept
    kind = p.source_kind
    if kind and kind != "picture":
        kept = [v for v in views if str(v.note.get("kind") or "note") == kind]
        if kept:
            views = kept
    return views, None


def _did_you_mean(unsure: list[dict]) -> list[list[tuple]]:
    """One "Did you mean “how”?" chip for the first unsure reading: pressing
    it asks the question again with that word (`follow_on`)."""
    if not unsure:
        return []
    return [[("template", PHRASES["did_you_mean_a"]), ("corrected", unsure[0]["alternative"]), ("template", PHRASES["did_you_mean_b"])]]


def _as_phrase(absent: list[str], question: str) -> list[str]:
    """Words side by side in the question said as the one phrase they are:
    “quantum chromodynamics”, not “quantum” or “chromodynamics” (INBOX
    1357, class H). "where does Sara live" names Sara alone (L-chat-993)."""
    if absent and (name := personal.where_name(question)):
        return [_as_typed(name, question)]
    if len(absent) > 1:
        joined = " ".join(absent)
        if joined.lower() in " ".join(re.findall(r"[\w'-]+", (question or "").lower())):
            return [joined]
    return absent


def _absent(terms: list[str], views: list[NoteView]) -> list[str]:
    """The question's words no note found holds, when that is all of them:
    what a no-answer can name ("No note found mentions “gym”.")."""
    found: set[str] = set()
    for view in views:
        found |= view.words | view.title_words | view.filed_words
    absent = [t for t in terms if len(t) >= _MISSING_MIN and not _holds(_stem(t), found)]
    return absent if terms and len(absent) == len(terms) else []


def window_said(phrase: str, window: tuple | None = None) -> str:
    """A time window as an adverbial, with the preposition it needs ("on 20
    October", "in the last 7 days"; "last week" and "today" as they are):
    `recognise.adverbial`, the one reader of it; said with its capitals (audit
    1030 Z45). `window` (first day, last day) lets "last Christmas" name its year."""
    return rec.with_holiday_year(rec.proper_days(rec.adverbial(phrase)), window[0] if window else None)


def _as_typed(word: str, question: str) -> str:
    """`word` as the question spelled it: "Sam", not the lowered "sam"."""
    found = re.search(rf"\b{re.escape(word)}\b", question or "", re.I)
    return found.group(0) if found else word


def _bare_title(out: _Answer, terms: list[str], views: list[NoteView]) -> NoteView | None:
    """A note that is only a title ("Work", "Gym") asked about by that name
    has no sentence to quote, so the answer used to be "your notes don't
    cover that" beside a note that plainly is it. Say what it is instead."""
    stems = {_stem(t) for t in terms}
    if not stems:
        return None
    for v in views:
        if v.sentences or not v.title:
            continue
        #: A note with more under its title (a table whose header was all it
        #: had, a picture) is not "only a title" (round 2 E1).
        if sum(1 for line in str(v.note.get("content") or "").splitlines() if line.strip()) > 1:
            continue
        named = v.title_words | v.filed_words | v.words
        if all(_holds(stem, named) for stem in stems):
            out.t("bare_a", "open_quote").asked(v.title).t("close_quote", "bare_b")
            return v
    return None


#: A window asked about that holds no note ("what did I write last month" in
#: a notebook begun this week): said as that, with where the notes are, never
#: "I couldn't find any saved notes matching that question" (O1, measured
#: 2026-10-17 on the Guide's own suggested asks).
_EMPTY_WINDOW = {
    "natural": (
        "You wrote nothing {when}.",
        "Nothing went into your notes {when}.",
        "No notes were written {when}.",
        "I can't find a note written {when}.",
        "{When}, you wrote nothing down.",
        "There's nothing written {when}.",
        "Your notebook has nothing {when}.",
        "Nothing turns up {when}.",
    ),
    "professional": (
        "No notes were recorded {when}.",
        "There are no entries {when}.",
        "The notebook holds nothing {when}.",
        "Nothing was recorded {when}.",
        "{When}, nothing was recorded.",
        "No records exist {when}.",
        "The notes contain nothing written {when}.",
        "Nothing was entered {when}.",
    ),
}


_EMPTY_WINDOW_SPAN = {
    "natural": (
        "Your notes run from {first} to {last}.",
        "Your earliest note is from {first}.",
        "Everything you have is from {first} on.",
        "Your notebook starts on {first}.",
    ),
    "professional": (
        "The notes span {first} to {last}.",
        "The earliest entry is dated {first}.",
        "Entries begin on {first}.",
        "The notebook begins on {first}.",
    ),
}


#: The terse and playful chat voices say the same two things their own way
#: (composer8): a persona that asks for either is heard on an empty window too.
_EMPTY_WINDOW["terse"] = (
    "Nothing {when}.", "No notes {when}.", "Empty {when}.", "{When}: nothing.", "Nothing written {when}.", "No entries {when}.", "Blank {when}.", "{When}: no notes.",
)


_EMPTY_WINDOW["playful"] = (
    "Not a word written {when}.", "{When}, the pages stayed blank.", "The notebook was quiet {when}.", "Crickets {when}.",
    "Nothing in the notebook {when}, not even a doodle.", "{When} left no ink behind.", "The pages are bare {when}.", "No scribbles {when}.",
)


_EMPTY_WINDOW_SPAN["terse"] = ("Notes run {first} to {last}.", "Earliest: {first}.", "Starts {first}.", "From {first}.")


_EMPTY_WINDOW_SPAN["playful"] = (
    "The ink starts on {first} and ends on {last}.", "Your first page is dated {first}.", "The notebook begins on {first}, so look there.", "Everything starts on {first}.",
)


_EMPTY_WINDOW_ONE = {
    "natural": "All your notes are from {first}.", "professional": "Every entry is dated {first}.",
    "terse": "All from {first}.", "playful": "Every page is from {first}.",
}


#: A window past the newest note (today, this week) is answered with the
#: newest note, not with where the notebook starts (audit 1029 C12).
_EMPTY_WINDOW_NEWEST = {
    "natural": ("Your newest note is from {last}.", "The last thing you wrote was {last}."),
    "professional": ("The newest entry is dated {last}.", "The latest entry is from {last}."),
    "terse": ("Newest: {last}.", "Last: {last}."),
    "playful": ("Your latest page is from {last}.", "The ink last dried {last}."),
}


def _window_voice(voice: str, register: str) -> str:
    """"natural" or "professional": the chat's own register wins over the saved voice."""
    if register:
        return {"warm": "natural", "formal": "professional"}.get(composer_compose.voice_for(register), composer_compose.voice_for(register))
    return "professional" if composer_tables.voice_of(voice) == "professional" else "natural"


#: The one line an empty notebook gets on every surface (second audit, composed list).
EMPTY_NOTEBOOK = "Nothing yet. Write a first note and I'll have something to say."


def empty_window(when: str, first: date | None, last: date | None, *, voice: str = "natural", seed: str = "",
                 today: date | None = None, register: str = "", window: tuple | None = None) -> str:
    """A time window with no note in it, said as that, and where the notes
    are (`first` and `last` written days; None for an empty notebook).
    `register` is the chat's own voice (a persona's cue included); `window`
    is the days asked, so one that starts after the newest note is answered
    with that note."""
    voice = _window_voice(voice, register)
    today = today or user_today()
    when = window_said(when, window)
    if window and window[0] > today:
        return realise.nothing_planned(when)
    lead = _pick(seed or when, "empty_window", list(_EMPTY_WINDOW[voice])).format(when=when, When=when[:1].upper() + when[1:])
    if first is None or last is None:
        return EMPTY_NOTEBOOK if voice in ("natural", "professional") else lead

    def day(d: date) -> str:
        return realise.say_day(d, today, weekday=False)

    if window and window[0] > last:
        ago = (today - last).days
        said = "yesterday" if ago == 1 else day(last)
        newest = _pick(seed or when, "empty_window_newest", list(_EMPTY_WINDOW_NEWEST.get(voice, _EMPTY_WINDOW_NEWEST["natural"])))
        return f"{lead} {newest.format(last=said)}"
    if first == last:
        span = _EMPTY_WINDOW_ONE[voice].format(first=day(first))
    else:
        span = _pick(seed or when, "empty_window_span", list(_EMPTY_WINDOW_SPAN[voice])).format(first=day(first), last=day(last))
    return f"{lead} {span}"


def _nothing(
    shape: str,
    unsure: list[dict] | None = None,
    voice: str = composer_tables.DEFAULT_VOICE,
    absent: list[str] | None = None,
    out: _Answer | None = None,
) -> dict:
    """No answer, said plainly and asked back, in one of eight wordings or
    more a voice: never one the last three answers opened with (`out`)."""
    chips = _did_you_mean(unsure or [])
    if out is None:
        out = _Answer({}, user_today())
        out.voice = composer_tables.voice_of(voice)
    parts: list[tuple] = [("template", PHRASES[out.voiced("nothing")])]
    if _REGISTER.get():
        parts = _nothing_parts(out, _REGISTER.get(), absent or [])
    elif absent:
        #: Measured over the notes found: the words asked about that none of
        #: them holds, said before the question back.
        parts = [("template", PHRASES[out.voiced("none_found")])]
        for i, word in enumerate(absent[:3]):
            if i:
                parts.append(("template", PHRASES["or"]))
            parts.append(("asked", word))
        parts += [("template", PHRASES["stop"]), ("template", PHRASES["space"]), ("template", PHRASES[out.voiced("nothing_ask")])]
    return {
        "text": "".join(part[1] for part in parts),
        "grounding": [],
        "support": grounding.support("", []),
        "shape": shape,
        "parts": parts,
        "next": ["".join(part[1] for part in chip) for chip in chips],
        "next_parts": chips,
        #: No answer in the notes: `compose` may give the app's help instead.
        "missed": True,
    }


def _nothing_parts(out: "_Answer", register: str, absent: list[str]) -> list[tuple]:
    """The no-answer composed in the chat's voice and mood (composer8): a
    head and a tail, or, naming the words no note holds, a lead, those words
    and a tail; never the opening one of the last answers used."""
    seen = [x for x in (*(out.recent or []), out.previous) if x]
    mood = composer_compose.mood_of(out.question, voice=register, seed=f"{_SESSION.get()}|{out.question}", said=seen)
    if not absent:
        text = composer_compose.pick(composer_compose.surfaces("social_nothing"), "nothing", mood)
        return [("template", text.text if text else PHRASES[out.voiced("nothing")])]
    lead = composer_compose.pick(composer_lines.NONE_FOUND_LEADS, "none_found", mood)
    tail = composer_compose.pick(composer_lines.SOCIAL_TAILS["nothing"], "nothing_ask", mood)
    parts: list[tuple] = [("template", lead.text if lead else PHRASES[out.voiced("none_found")])]
    for i, word in enumerate(absent[:3]):
        if i:
            parts.append(("template", PHRASES["or"]))
        parts.append(("asked", word))
    parts += [("template", PHRASES["stop"]), ("template", PHRASES["space"]), ("template", tail.text if tail else PHRASES[out.voiced("nothing_ask")])]
    return parts


def refusal(refused: tuple, question: str, shape: str) -> dict:
    """The answer that says the word asked about is one the notes are kept
    from (a filter refused it)."""
    key, word = refused
    return _result([("template", PHRASES[key]), ("template", PHRASES["open_quote"]), ("asked", _as_typed(word, question)),
                    ("template", PHRASES["close_quote"]), ("template", PHRASES["stop"])], shape)


def _act_verb(word: str) -> bool:
    """An act's verb in any ending: "added", "removing", "pinned"."""
    word = word.lower()
    bases = {word} | {word[: -len(end)] for end in ("ed", "d", "ing", "s", "es") if word.endswith(end)}
    bases |= {b[:-1] for b in bases if len(b) > 2 and b[-1] == b[-2]} | {b + "e" for b in bases}
    return bool(bases & _ACT_VERBS.keys())


def _says(stem: str, term: str, words: set[str]) -> bool:
    """The word as the person wrote it, in any ending ("agreed" for "agree"), not by a synonym."""
    return stem in words or _seen(term, words)


def stray_match(terms: list[str], views: list[NoteView]) -> list[str]:
    """The question's words no note holds, when the notes meet it only on an
    everyday word they use for something else; else nothing.

    "how many vacation days do I have left" over notes that say "Day trip to
    Nara" and "Water every second day": no note holds "vacation", and the
    notes meet the question only on "day" in passing. The nearest note is a
    stray then, never an answer (CHAT_PLAN, placed 2026-10-30, item 3). Not a
    stray: a note holding more than `NOTE_COVERAGE` of the words as written,
    a shared word that is not everyday ("dentist", "Harbor", "jr"), or one a
    note is about, in its name, tags or category ("the car repair" and the
    note called Car service; "the meeting" and Meeting with Priya)."""
    asked = [(_stem(t), t) for t in dict.fromkeys(terms) if len(t) >= 2]
    if len({s for s, _ in asked}) < 2:
        return []
    held = [v.words | v.title_words | v.filed_words for v in views]
    found = _met(asked, held)
    if not found or len(found) == len(asked) or not all(_everyday(s) for s, _ in found):
        return []
    if not _met_by_chance(found, held, views):
        return []
    return _unsaid(asked, held)


def _met(asked: list[tuple[str, str]], held: list[set[str]]) -> list[tuple[str, str]]:
    """The asked words some note holds. The cheap set tests first; the one-edit reading (`_seen`) runs
    once per word and note, and only for a question that got this far."""
    return [(s, t) for s, t in asked if any(_holds(s, words) for words in held)]


def _met_by_chance(found: list[tuple[str, str]], held: list[set[str]], views: list[NoteView]) -> bool:
    """Words met in different notes, no note holding two, are met by coincidence: a note's name
    that holds one of them is no more about the question than the others are."""
    heads = [v.title_words | v.filed_words | _leads(v) for v in views]
    return _scattered(found, held) or all(_in_passing(s, t, heads) for s, t in found)


def _unsaid(asked: list[tuple[str, str]], held: list[set[str]]) -> list[str]:
    """The asked words no note says, or nothing when one note says more than
    `NOTE_COVERAGE` of them."""
    says = [[_says(s, t, words) for words in held] for s, t in asked]
    if any(sum(row[i] for row in says) / len(asked) > NOTE_COVERAGE for i in range(len(held))):
        return []
    return [t for (_, t), row in zip(asked, says) if not any(row)]


def _leads(view) -> set[str]:
    """The names of a note's ledger rows: "Phone 30." in a budget is about the phone.
    Only a name and an amount; "Day trip to Nara" opening on "day" is not about days off."""
    return {_stem(s.words[0]) for s in view.sentences if 2 <= len(s.words) <= 3 and s.words[-1][:1].isdigit()}


def _scattered(found: list[tuple[str, str]], held: list[set[str]]) -> bool:
    """Two or more of the question's words are met, and no note holds two of them
    ("what day does the bin lorry come": "day" is the garden's, "come" the plumber's)."""
    if len(found) < 2:
        return False
    return all(sum(_holds(s, words) for s, _ in found) <= 1 for words in held)


def _everyday(stem: str) -> bool:
    from tessellate.ai.common_words import WORDS

    return stem in WORDS


def _in_passing(stem: str, term: str, heads: list[set[str]]) -> bool:
    """An everyday word no note is about (its name, tags or category)."""
    from tessellate.ai.common_words import WORDS

    return stem in WORDS and not any(_says(stem, term, h) for h in heads)


def _named(stray: list[str]) -> list[str]:
    """The missing words worth naming: not an everyday word ("time", "change",
    "agree") and not a verb's ending ("approved"); none, and the reply names
    nothing."""
    from tessellate.ai.common_words import WORDS

    return [w for w in stray if w.lower() not in WORDS and _stem(w) not in WORDS and not _NOT_A_NOUN.search(w)]


#: "my boss", "my landlord": a person named by who they are to the asker.
_RELATION = re.compile(
    r"\bmy (boss|manager|supervisor|mum|mom|mother|dad|father|wife|husband|partner|girlfriend|boyfriend|sister|brother|son|daughter|"
    r"teacher|tutor|coach|doctor|landlord|landlady|colleague|coworker|neighbou?r|aunt|uncle|cousin|grandma|grandpa|flatmate|roommate)\b", re.I)


def _unknown_person(question: str, views: list[NoteView]) -> list[str]:
    """"the meeting with my boss" when no note says who the boss is: the meeting note on the shared word is not
    known to be that meeting, so the person is said to be missing (CHAT_PLAN item 3, SUBJECT_WORD)."""
    found = _RELATION.search(question or "")
    if not found:
        return []
    word = found.group(1).lower()
    #: A synonym counts ("my flatmate" over "My housemate is called Sam").
    held = [v.words | v.title_words | v.filed_words for v in views]
    return [] if any(_holds(_stem(word), words) or _says(_stem(word), word, words) for words in held) else [word]


#: "i want to book tickets", "book a table": book as in reserve, never the book a note is about.
#: One space between words: the question is said with its whitespace squeezed, and a bounded
#: " ?" never backtracks over a run of tabs (CodeQL, polynomial regex).
_RESERVE = re.compile(r"(?:^|\b(?:to|you|please|me|let's|lets) )(book|reserve) (?:me )?(?:(?:an?|some|the|two|three|four) )?[a-z]", re.I)


def _reserving(question: str, terms: list[str], views: list[NoteView]) -> list[str]:
    """The things a booking asks for ("tickets", "event"), when no note says any of them; [] otherwise."""
    found = _RESERVE.search(" ".join((question or "").split()))
    if not found:
        return []
    verb = _stem(found.group(1).lower())
    rest = [t for t in dict.fromkeys(terms) if len(t) >= 2 and _stem(t) != verb and topic_word(t)]
    held = [v.words | v.title_words | v.filed_words for v in views]
    if not rest or any(_says(_stem(t), t, words) for t in rest for words in held):
        return []
    return rest


def _modifies(word: str, question: str, terms: list[str]) -> bool:
    """One word no note holds, set just before a word one does ("the spare
    key"), says which of it: a half answer, not a stray."""
    after = re.search(rf"\b{re.escape(word)}\s+([\w'-]+)", question or "", re.I)
    return bool(after) and after.group(1).lower() in {t.lower() for t in terms}


def everyday_only(out: _Answer, question: str, shape: str, terms: list[str], views: list[NoteView], chosen: list) -> list[str] | None:
    """The question's words no note holds, when every word the notes do hold is an
    everyday one ("come", "room") and no note is both about one of them and holds
    half the question; None when a note really meets it (L-chat-276).

    "what day does the bin lorry come": "day" and "come" are in notes about a
    garden and a plumber, "bin" and "lorry" in none; the nearest note is not an
    answer. Unlike `stray_match` it reads the question's own words, so a word the
    retrieval dropped ("board") still counts as missing, and a note named for one
    everyday word ("Meeting with Priya") does not rescue a question that holds
    only that word of several."""
    asked = _content_words(question, terms)
    held = [v.words | v.title_words | v.filed_words for v in views]
    says = [[_holds(s, h) or _says(s, t, h) for s, t in asked] for h in held]
    missing = _no_note_holds(out, asked, says, held, chosen) if len({s for s, _ in asked}) >= 3 else []
    if _only_everyday(missing, asked, shape):
        return None
    heads = [v.title_words | v.filed_words | _leads(v) for v in views]
    return None if any(_meets(row, head, asked) for row, head in zip(says, heads)) else missing


def _only_everyday(missing: list[str], asked: list[tuple[str, str]], shape: str) -> bool:
    """Nothing to say is missing, or all of it is, or (for a "when", which a dated sentence answers in
    other words: "repair man" for the plumber, "going live" for "ship") only everyday words are."""
    from tessellate.ai.common_words import WORDS

    return not missing or len(missing) == len(asked) or (shape == "when" and all(_stem(t) in WORDS or t in WORDS for t in missing))


#: What kind of answer is asked for, not a thing the notes must hold: "has the launch date changed" is answered by "14 December".
_VALUE_NOUNS = frozenset("date dates day days time times year week month number amount price cost name place".split())


def _content_words(question: str, terms: list[str]) -> list[tuple[str, str]]:
    """(stem, word) of the terms retrieval kept, then the question's other content
    words ("board" is dropped from the terms as a whiteboard word), typos repaired
    and greetings and filler left out."""
    from tessellate.ai.composer_compose import _STOP as compose_stop
    from tessellate.ai.composer_frame import _STOP as frame_stop

    from tessellate.ai import question_noise as noise

    #: Read as meant, not as typed: "hey wat did i write abt the garden" asks only about the garden.
    typed = noise.repair(noise.tidy(question or "")).lower()
    #: A stop word's contraction is a stop word: "who's doing the press release" was said to lack "Who's" (owner, 2026-12-07).
    said = [w for w in re.findall(r"[a-z][a-z'-]*", typed) if w.split("'")[0] not in frame_stop and w.split("'")[0] not in compose_stop and not noise.filler_subject(w) and w not in noise.SOCIAL]
    words = [w for w in dict.fromkeys([t.lower() for t in terms] + said) if topic_word(w) and w not in _RECALL_VERBS and not _act_verb(w)]
    return [(_stem(w), w) for w in words]


def _no_note_holds(out: _Answer, asked: list[tuple[str, str]], says: list[list[bool]], held: list[set[str]], chosen: list) -> list[str]:
    """The asked words no note says and no chosen sentence stands in for ("coming" for the "repair man")."""
    quoted = {w for s in chosen for w in s.words}
    quoted_text = " ".join(s.text for s in chosen)
    found = set().union(*held) if held else set()
    return [t for i, (_, t) in enumerate(asked) if t not in _VALUE_NOUNS and not any(row[i] for row in says) and _is_unfound(out, t, found, quoted, quoted_text)]


def _meets(row: list[bool], head: set[str], asked: list[tuple[str, str]]) -> bool:
    """A note that really meets the question: it holds more than half of it, a word that is
    no everyday one, or half of it with one everyday word it is about."""
    from tessellate.ai.common_words import WORDS as everyday

    mine = [(s, t) for (s, t), hit in zip(asked, row) if hit]
    if sum(row) / len(asked) > NOTE_COVERAGE or any(s not in everyday and t not in everyday for s, t in mine):
        return True
    return bool(mine) and len(mine) / len(asked) >= NOTE_COVERAGE and any(_says(s, t, head) for s, t in mine)


def _unmet_source(plan: Plan | None, question: str, views: list[NoteView]) -> list[str]:
    """The kind of source the question names ("the board") when the notebook holds none of that kind:
    the plan takes the word out of the terms, so it is put back as a word the notes do not say."""
    kind = plan.source_kind if plan else None
    if not kind or kind == "picture" or any(v.kind == kind for v in views):
        return []
    from tessellate.ai.composer_intent import _SOURCE_WORDS

    found = next((pattern.search(question or "") for k, pattern in _SOURCE_WORDS if k == kind), None)
    return [found.group(0).lower()] if found else []


def _gone(out: _Answer, question: str, shape: str, terms: list[str], views: list[NoteView], chosen: list) -> tuple[list[str], dict] | None:
    """What the notes lack of the question, and the flags its none-answer carries: only everyday words
    met, or (`composer_empty_gap`) a lead note that says half of a one-fact ask. "held": a note met the
    question, so it is the person's own and never the world's ("the gym door code")."""
    from tessellate.ai import composer_empty_gap  # lazy: the gap reads this module's word helpers

    if (everyday := everyday_only(out, question, shape, terms, views, chosen)) is not None:
        return [_as_typed(w, question) for w in _named(everyday)], {}
    gap = composer_empty_gap.lead_gap(out, question, shape, terms, views, chosen)
    return (gap, {"held": True}) if gap else None


def stray_reply(out: _Answer, question: str, shape: str, terms: list[str], views: list[NoteView], unsure: list[dict], voice: str,
                *, chosen: list, said: str, plan: Plan | None = None) -> dict | None:
    """The notes meet the question only on an everyday word (`stray_match`):
    said to be missing, never answered with the nearest note (CHAT_PLAN,
    placed 2026-10-30, item 3). None otherwise. An act's own verb no note
    holds ("i need cleaning added"), or a verb of the notebook's own ("what
    have I saved about lectures"), is not a topic the notes lack."""
    if said:
        return None
    #: Said missing whether or not a note was chosen: the stricter select finds none for "the meeting with my boss".
    if person := _unknown_person(question, views) or _reserving(question, terms, views):
        return _nothing(shape, unsure, voice, person, out)
    if not chosen:
        return None
    if gone := _gone(out, question, shape, terms, views, chosen):
        return {**_nothing(shape, unsure, voice, gone[0], out), **gone[1]}
    unmet = stray_match(terms + _unmet_source(plan, question, views), views)
    stray = [w for w in unmet if topic_word(w) and w.lower() not in _RECALL_VERBS and not _act_verb(w)]
    #: One missing word before a held one is a half answer; two missing together ("bin lorry") name a thing no note has.
    if not stray or (len(unmet) == 1 and _modifies(stray[0], question, terms)):
        return None
    #: Each word quoted on its own ("boss", never "boss scheduled"), and no feature's help: the question is about the person's own things.
    return _nothing(shape, unsure, voice, [_as_typed(w, question) for w in _named(stray)], out)
