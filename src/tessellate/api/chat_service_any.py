"""The general answerer's turn: a request about anything, answered by the app itself with no model (L-chat-8402).

`ai/composer_general.py` writes the answer. Here the notes come first: a note on the very subject asked is the better
answer, so the turn is left to the notebook's own readers; one that only mentions it is offered after the answer.
"""

from __future__ import annotations

from typing import NamedTuple

import re

from tessellate.ai import act_registry, acts, app_howto, ask_for_whom, ask_meals, composer_general, day_pinned, find_it, intent, parity_reads, personal, query_kinds, question_source, recognise, said_where, task_acts, composer_study, told_facts
from tessellate.api import chat_extra, typed_line
from tessellate.api.chat_cited import _closing_name
from tessellate.core.calendar_words import WEEKDAY_ANY
from tessellate.repo import chat_pool as chat_pool_repo, documents, references

typed_line.AS_TYPED[0] = composer_general.complete_as_typed
typed_line.AS_SPELT[0] = composer_general.composer_known.prose
typed_line.NAMES[0] = composer_general.composer_known.names
#: Kinds a note could answer better; a sum, a rewrite or a letter is the same whatever the notes hold.
_NOTES_COULD = frozenset({"teach", "advice", "article", "sides", "near", "cannot"})
#: Kinds that hold whatever is attached or open: help in an emergency, a feeling, work on text that came with the ask.
_WHATEVER = frozenset({"urgent", "reword", "feeling"})
#: Kinds that wait for the app's other readers: only an opening of the encyclopedia, a card near the words, or a reply to very little.
_LATER = frozenset({"article", "near", "sides", "vague", "cannot"})


def _answered_by(rows: list, words: list[str], sides: list[list[str]], general: composer_general.General) -> bool:
    """A pair is theirs when one note weighs both: a note called "Coffee" does not settle tea or coffee."""
    both = {w for side in sides for w in side} if general.kind == "sides" else set(words)
    return any(_settles(row.content or "", words, both, general) or len(sides) > 1 and _weighs(row.content or "", both) for row in rows)


def _own_notes(session, general: composer_general.General) -> tuple[bool, list]:  # noqa: ANN001
    """(whether the notes answer this better, the notes that only mention it)."""
    if general.kind not in _NOTES_COULD:
        return False, []
    held: list = []
    named: list[bool] = []
    sides = composer_general.subject_words(general)
    for words in (side for side in sides if len(side) < 6):
        rows = _holding(session, words)
        named.append(bool(rows))
        held += rows
        if _answered_by(rows, words, sides, general):
            return True, held[:2]
    return general.loose and any(named) or _each_a_note(sides, held), held[:2]


def _each_a_note(sides: list[list[str]], held: list) -> bool:
    """ "The tide pass or the moor pass", each the name of a note; a side of one word ("tea") is too little to go on."""
    names = [set(composer_general.note_words(_closing_name(row.content or ""))) for row in held]
    return len(sides) > 1 and all(len(side) > 1 and any(set(side) <= name for name in names) for side in sides)


def _saying(session, word: str, limit: int) -> list:  # noqa: ANN001
    """Notes with the word's letters in them; "berry" stands for "berries" too."""
    return chat_pool_repo.containing_text(session, word[:-1] if len(word) > 4 and word.endswith("y") else word, limit)


def _holding(session, words: list[str]) -> list:  # noqa: ANN001
    """Notes with every one of the words, whole: "tie" is not in "tiers"."""
    rows = _saying(session, max(words, key=len), 30)
    return [row for row in rows if set(words) <= set(composer_general.note_words(row.content or ""))]


def _settles(text: str, words: list[str], both: set[str], general: composer_general.General) -> bool:
    if not both <= set(composer_general.note_words(text)):
        return False
    name = composer_general.note_words(_closing_name(text))
    if general.kind == "advice" and len(words) == 1:  # "Pancakes" is how they make them; "Rice and beans to buy on Friday" is not
        return words[0] in name and len(name) < 3
    return set(words) <= set(name) or _tells(text, words, general)


def _weighs(text: str, both: set[str]) -> bool:
    """A sentence of the note has both sides in it, and is a sentence: "tea, coffee, milk" is a shopping list."""
    said = re.split(r"(?<=[.!?])\s|\n", text)
    return any(both <= set(words := composer_general.note_words(line)) and len(words) > len(both) + 2 and line.count(",") * 3 < len(line.split()) for line in said)


def _tells(text: str, words: list[str], general: composer_general.General) -> bool:
    """A line of the note that is on the subject: "Espresso is a strong coffee", or the whole of what a "how to" asks."""
    if general.kind == "advice":
        lines = [set(composer_general.note_words(line)) for line in text.splitlines()]
        #: "Gift for mum?": the line "Mum: a good apron" of the note called "Gift ideas".
        name = set(composer_general.note_words(_closing_name(text)))
        return len(words) > 1 and any(set(words) <= (line | name) and set(words) & line - name for line in lines)
    text = re.sub(r"[*_`]{1,3}", "", text)  # "A **process** is a program in execution"
    said = r"\W+(?:\w+\W+)?".join(re.escape(w) for w in words)
    return bool(re.search(rf"(?:^|[.!?]\s|[-*]\s)(?:the |an? )?{said}s?(?: (?:is|are|means|was|were)\b|: | - )", text, re.I | re.M))


def _mentions(rows: list) -> str:
    names = [f"[{name}](#/notes/{row.id})" for row in rows if (name := _closing_name(row.content or ""))]
    return f"\n\nYour notes mention it too: {' and '.join(names)}." if names else ""


#: The Why trail's step, in place of "searched your notes".
STEP = "Answered from what is built into the app, not from your notes."


APP_STEP = "Answered from the app's own Guide."


def _attached(body) -> bool:  # noqa: ANN001
    return bool(body.note_ids or body.document_ids or body.file_ids or body.media_file_ids or body.board_ids or body.thing_refs)


def _of_one_place(question: str, general: composer_general.General) -> bool:
    """Whether it names something the card does not ("what causes the double tides in the Solent"): the web can be asked about that one."""
    return general.kind in ("advice", "teach", "article") and any(w not in general.text.lower() for w in typed_line.typed_as_names(question))


def _elsewhere(req, general: composer_general.General, follow, web: bool) -> bool:  # noqa: ANN001
    """Whether another reader has the better claim: the web when it is on, what is attached or open, the talk so far."""
    body = req.body
    if general.kind in _WHATEVER:
        return False
    if web and (composer_general.WEB in general.text or _of_one_place(req.body.question or "", general)):
        return True
    if general.kind in ("maths", "draft"):
        return False
    return bool(_attached(body) or follow or general.kind == "vague" and (body.open_note_id or body.open_document_id or req.history))


def _about_the_app(req, at_once: bool) -> list[dict] | None:  # noqa: ANN001
    """The Guide's answer to a question about the app, with the button that opens the place, unless a note is about it."""
    question = req.body.question or req.question or ""
    if not at_once or _attached(req.body) or (held := composer_general.about_the_app(question)) is None:
        return None
    if app_howto.answer(question) is not None or find_it.answer(question) is not None or question_source.of_the_notebook_itself(question):
        return None  # steps with buttons that run them, the place itself, or the figures: each says more than the topic
    found, subject = held
    if _own_notes(req.session, composer_general.General("", "app", subject))[0] or parity_reads.answer(req.session, question) is not None:
        return None
    reply = app_howto.shown([found["content"]], found["badges"])
    return [{"type": "answer", "delta": reply["text"], "read_by": APP_STEP, "from": question_source.APP}, *([{"type": "offer", "offer": reply["offer"]}] if reply["offer"] else [])]


def _with_its_day(session, question: str, today) -> tuple[str, str]:  # noqa: ANN001
    """A study plan for an exam the notes give a day to is laid out up to that day, and says which note it came from."""
    subject = composer_general.study_subject(question)
    words = composer_general.note_words(subject)
    if not words:
        return question, ""
    for row in chat_pool_repo.containing_text(session, max(words, key=len), 30):
        text = row.content or ""
        if set(words) <= set(composer_general.note_words(text)) and (day := composer_general.study_day(text, today)):
            return f"{question.rstrip(' ?.!')} on {day}", f"\n\nThe day, {day}, is from [{_closing_name(text)}](#/notes/{row.id})."
    return question, ""


def _own_choice(session, question: str) -> bool:  # noqa: ANN001
    """"what should i eat": the recipes they keep, or a favourite their notes name, come before a card of ideas."""
    return ask_meals.keeps_recipes(session, question) or bool(personal.asked(question) and personal.answer(question, lambda: personal.notes_of(session)))


#: The notebook's own shape: "what are the clusters" are its clusters, not the word's meaning.
_ITS_SHAPE = re.compile(r"^(?:what|which|show|list|where)\b.*\bthe (?:clusters|orphans|hubs)\W*$", re.I)


def _to_make(general: composer_general.General, question: str, now) -> bool:  # noqa: ANN001
    """"create a checklist for the kitchen: a, b" is a note to make, not a list to write out; "make a new category Hobbies" and
    "make a sheet called Budget" name the thing to make."""
    if general.kind == "reword" and task_acts.read_checklist_note(question) is not None or _ITS_SHAPE.match(question):
        return True
    asked = (acts.parse(question, now) or {}).get("intent")
    if asked and composer_general.a_guess(general):  # "start a meeting" is done, not advised on
        return True
    #: "edit the wifi note: the network is ..." names one of theirs before the text.
    return general.kind == "reword" and asked == "edit_text" or general.kind in ("draft", "advice", "article") and asked in _MADE_HERE


_MADE_HERE = act_registry.BOARD_INTENTS | {"create_category"}


#: "what temperature", "how much flour" after an answer: a detail of what was just said, not a lesson on temperature.
_BARE_SLOT = re.compile(r"^(?:and |so )?(?:what|which|how much|how many|how long|how hot) ?(?!is|are|does|do|was|were|about)\w*(?: \w+)?\W*$", re.I)
_COUNTED = re.compile(r"^(?:how (?:many|much|far|often)|which|what happens)\b", re.I)
#: The answers that are a sentence or two lifted from a note. A count, a checklist, a comparison or a plan is worked out, so its notes need not say the words.
_LIFTED = frozenset({"yesno", "explain", "open", "digest:fact", "fact", "topic", "why", "how"})


#: Two things compared that no note names.
_NEITHER = re.compile(r"No notes mention .+ and none mention ")


#: "What books do i want to read", "do i have any allergies": theirs, so no card stands in.
_OF_THEIR_OWN = re.compile(r"^(?:(?:what|which) \w+ (?:do|did) i|do i have|how (?:much|many|often|far)(?: \w+){0,2} (?:did|have) i)\b", re.I)


def beside_the_point(req, result: dict, missed: bool, today, seed: str) -> list[dict] | None:  # noqa: ANN001
    """A general question the notes were read for and do not hold: said plainly, or the nearest card there is, with a press that
    searches the notes, in place of a note that only shares a word ("chicken"). Read after the notebook's own readers, never before."""
    question = req.body.question or req.question or ""
    exact = personal.never_the_apps(question)
    words = composer_general.looked_for(question, exact)
    if len(words) < 2 - exact or _attached(req.body) or _counts_their_own(question, exact) or _OF_THEIR_OWN.match(question) or _own_choice(req.session, question):
        return None
    held = {w for w in words if _saying(req.session, w, 1)}
    if not missed and (_asks_of_a_name(req.session, question) or not _off_the_point(result, words, held, exact)):
        return None
    asks = [f"What do my notes say about {word}" for word in sorted(held, key=len)[-1:]]
    return _beside(question, today, seed, asks, exact)


def _beside(question: str, today, seed: str, asks: list[str], exact: bool) -> list[dict]:  # noqa: ANN001
    """What is said where no note answers: what was meant, the card there is, or that it is not known."""
    if (meant := composer_general.meant(question, today, seed)) is not None:
        return _said(meant.text, [*asks, *meant.asks])
    near = composer_general.answer(question, today, seed)
    if near is not None and (exact or near.kind == "near"):  # exact: the card on just that, "john" in its plant or not
        return _said(near.text, asks)
    return _said(composer_general.unknown(question, seed), [*asks, *composer_general.near_asks(question)])


def _counts_their_own(question: str, exact: bool) -> bool:
    """"How many", "what happens after lunch": worked out from the notes, unless it is on health, safety or the law."""
    return bool(_COUNTED.match(question)) and not exact


#: When it is done or how it stands, which a note says its own way ("after 2pm" for "late").
_OF_THE_TIME = frozenset("late early today tonight now still ok okay after before".split())


def _off_the_point(result: dict, words: list[str], held: set[str], exact: bool) -> bool:
    """`exact`: on health, safety or the law, a note that lacks a word of what is asked about is no answer."""
    return exact and bool(set(words) - held - _OF_THE_ASKING - _OF_THE_TIME) or _only_shares_a_word(result, words, held)


#: What a yes or no question is asked of: "is biscuit overweight", "does Lena eat fish".
_ASKED_OF = re.compile(r"^(?:is|was|are|does|did|has|can|should|will) (?P<name>[a-z]{3,})\b", re.I)


def _asks_of_a_name(session, question: str) -> bool:  # noqa: ANN001
    """"Is biscuit overweight": a word their notes only ever write with a capital is a name, and the note on it answers, or
    comes nearest to it. "Chicken" is written small somewhere, and is food."""
    said = _ASKED_OF.match(question.strip())
    if not said or not (rows := _saying(session, said["name"], 30)):
        return False
    written = re.findall(rf"\b{re.escape(said['name'])}\b", " ".join(row.content or "" for row in rows), re.I)
    return bool(written) and all(word[0].isupper() for word in written)


def _only_shares_a_word(result: dict, words: list[str], held: set[str]) -> bool:
    """A sentence lifted from a note when no note says the word that says most: one with only "first" and "time" is not on
    moving out for the first time."""
    return bool(_NEITHER.match(result.get("text") or "")) or result.get("shape") in _LIFTED and max(words, key=len) not in held


#: "im bored": said of themselves, which ideas answer better than a hello.
_OF_THEMSELVES = re.compile(r"^(?:i'?m|i am|i feel|feeling) (?!(?:back|here|home|done|ready)\b)\w+", re.I)


def _is_chat(general: composer_general.General, question: str) -> bool:
    """"tell me about yourself" is said to it, not to an interviewer."""
    return general.kind in _NOTES_COULD and not _OF_THEMSELVES.match(question) and intent.classify(question) == intent.SMALLTALK


def _a_kind_alone(question: str) -> bool:
    """"Photos", "my files": what they keep of it, and not a card on taking them."""
    said = re.sub(r"^my ", "", question.strip(" ?.!").lower())
    return any(said in part.called for kind in query_kinds.KINDS.values() for part in (kind, *kind.parts))


def _waits(general: composer_general.General, question: str, at_once: bool) -> bool:
    """A library kind named alone, a card found by its wording, an encyclopedia opening or a reply to very little lets the app's other readers go first."""
    return at_once and (general.kind in _LATER or _a_kind_alone(question) or general.loose and not composer_general.in_code(question) or composer_general.a_guess(general))


def events(req, now, seed: str = "", *, follow=None, web: bool = False, at_once: bool = False) -> list[dict] | None:  # noqa: ANN001
    """The turn's events, or None when it is the notebook's. `at_once`: only what comes before the app's other readers."""
    if (app := _about_the_app(req, at_once)) is not None or req.history and _BARE_SLOT.match(req.body.question or ""):
        return app
    question, held = _with_its_day(req.session, req.body.question or req.question or "", now.date())
    general = composer_general.answer(question, now.date(), seed)
    if general is not None and general.kind == "game":
        return _said(general.text, general.asks)
    if general is None or general.kind == "near":  # a guess at what was meant: their notes are read first (`beside_the_point`)
        return None
    if _waits(general, question, at_once) or _elsewhere(req, general, follow, web) or _to_make(general, question, now):
        return None
    if _is_chat(general, question):
        return None
    general = composer_general.with_their_notes(general, question, now.date(), seed, lambda name: [r.content or "" for r in _holding(req.session, [name])])
    return _unless_theirs(req, general, question, held, now)


#: "tell me a quote": one they kept comes before one of the app's.
_A_QUOTE = re.compile(r"\b(?:a|another|one) quote\W*$", re.I)


#: "what do I need for the guitar", "tell me about chores", "any news on sourdough": one named thing, which a note of that name is on.
_POINTED = re.compile(r"\b(?:the|my|our) (?P<x>[a-z]+(?: [a-z]+)?)\W*$|^(?:tell me about|(?:is there )?any news (?:on|about|of)|what'?s new with|(?:the )?latest (?:on|about)) (?P<y>[a-z]+(?: [a-z]+)?)\W*$", re.I)
#: "what should I watch": what the notes that keep such a list are called.
_SHELVES = {"watch": ("movies", "films", "film", "movie", "watchlist", "shows", "tv"), "read": ("books", "reading", "book"), "listen": ("music", "albums", "podcasts"), "play": ("games", "game")}
_FROM_A_SHELF = re.compile(r"^what (?:should|can|could|shall|do) (?:i|we) (?P<verb>watch|read|listen|play)(?: to)?(?: next| tonight| now)*\W*$", re.I)
_INTERESTING = re.compile(r"^(?:tell|show|give) me (?:something|anything) interesting\W*$", re.I)


def _named_after(session, words: list[str]) -> bool:  # noqa: ANN001
    """A note or a document whose own name holds every one of the words."""
    if not words:
        return False
    names = [*(_closing_name(row.content or "") for row in _holding(session, words)), *documents.titles_holding(session, max(words, key=len))]
    return any(set(words) <= set(composer_general.note_words(name or "")) for name in names)


#: "which is the cheapest trip": of the trips their notes are named after.
_THE_MOST = re.compile(r"^which (?:\w+ ){0,3}the (?:\w+est|(?:most|least) \w+) (?P<x>[a-z]+?)s?\W*$", re.I)


#: "tell me about courses & study": a category of theirs by its whole name.
_TOLD_OF = re.compile(r"^(?:tell me about|what (?:do|have) i (?:know|have|got|written) (?:about|on|in)) (?P<x>.+?)\W*$", re.I)


def _reminded_of(session, general: composer_general.General, question: str) -> bool:  # noqa: ANN001
    """A bare name ("boiler", "tell me about the boiler") one of their reminders holds is about theirs, not boilers at large."""
    words = [w for side in composer_general.subject_words(general) for w in side]
    bare = general.kind in _NOTES_COULD and words and not re.match(r"(?:how|why|what|when|explain|define|describe)\b", question, re.I)
    if not words or not bare and not composer_general.a_guess(general):
        return False
    if (not composer_general.asked(question) or composer_general.a_guess(general)) and _called_part_of(session, words):
        return True
    return bool(bare) and any(set(words) <= set(composer_general.note_words(r.text)) for r in references.reminders_holding(session, f"%{max(words, key=len)}%"))


def _called_part_of(session, words: list[str]) -> bool:  # noqa: ANN001
    """A name alone ("gym routine"), or a card that is only near, when a note is called by part of it ("Gym"): theirs before a routine for anyone."""
    if not 1 < len(words) < 5:
        return False
    names = (set(composer_general.note_words(_closing_name(row.content or ""))) for word in words for row in _holding(session, [word]))
    return any(name and name <= set(words) for name in names)


def _held_as_a_method(session, question: str) -> bool:  # noqa: ANN001
    """A note on the very thing comes before a piece of code for anyone."""
    words = composer_general.looked_for(question)
    rows = _holding(session, [max(words, key=len)]) if len(words) > 1 else []
    return any(sum(w in composer_general.note_words(row.content or "") for w in words) * 2 > len(words) for row in rows)


#: "what should I study for the stats exam": the subject is in their notes, when they have any on it.
_TO_STUDY = re.compile(r"^what (?:should|do|must) (?:i|we) (?:need to )?(?:study|revise|review|go over) (?:for|before) (?:the|my|our) (?P<x>[a-z]+)\b(?= (?:\w+ )?(?:exam|test|quiz|midterm|final))", re.I)


def _on_their_own(session, question: str, kind: str) -> bool:  # noqa: ANN001
    """Whether the words point at a thing of theirs that a note or a category is named after, or at a list they keep."""
    if (told := _TOLD_OF.match(question)) and chat_pool_repo.category_note_ids(session, told["x"], 1):
        return True
    if (exam := _TO_STUDY.match(question)) and _saying(session, exam["x"].lower().rstrip("s"), 1):
        return True
    if kind == "draft" and composer_general.to_somebody(question):  # "text rhys asking about the tap" is a text, not the note on the tap
        return False
    if kind in ("teach", "feeling", "reword", "maths"):  # "nobody remembered my birthday" and "bullet points: milk, and book the dentist" ask for no note
        return False
    if (shelf := _FROM_A_SHELF.match(question)) is not None:
        return any(_named_after(session, composer_general.note_words(name)) for name in _SHELVES[shelf["verb"].lower()])
    if kind == "draft" and re.match(r"how (?:do|did|can|should) (?:i|we)\b", question, re.I):
        return _held_as_a_method(session, question)
    #: "the cheapest trip" is one of the notes named after a trip; "the guitar" is the note called that.
    pointed = _THE_MOST.match(question), _POINTED.search(question)
    return any(m and _named_after(session, composer_general.note_words(next(filter(None, m.groupdict().values()), ""))) for m in pointed)


def _own_quote(session, question: str) -> bool:  # noqa: ANN001
    return bool(_A_QUOTE.search(question)) and any(chat_pool_repo.category_note_ids(session, name, 1) for name in ("quote", "quotes"))


#: "why is my bread dense": their own bread, when a note says "dense".
_WHY_MINE = re.compile(r"^why (?:is|are|was|were|does|do|did) (?:my|our) (?:\w+ ){1,3}(?:so |too |always )*(?P<how>\w{4,})\W*$", re.I)


def _nearer_than_a_guess(session, question: str) -> bool:  # noqa: ANN001
    """Whether a note comes before a card found only by its wording: one whose whole name is in the question ("Banana bread")."""
    if (mine := _WHY_MINE.match(question)) and _saying(session, mine["how"].lower(), 1):
        return True
    words = composer_general.note_words(question)
    names = (composer_general.note_words(_closing_name(row.content or "")) for word in words for row in _saying(session, word, 30))
    return any(len(set(name)) > 1 and set(name) <= set(words) for name in names)


#: "How many invoices do I have" counts what they keep: how an invoice is written is no answer to it.
_HOW_MANY_MINE = re.compile(r"^(?:how (?:many|much)|which|what) (?:\w+ ){1,4}(?:do|have) (?:i|we) (?:have|got|own|keep|kept)\W*$", re.I)


#: "When does the rent go up": the note that says "next month", before advice on a rise in rent.
_WHICH_DAY = re.compile(r"^(?:when|(?:what|which) (?:day|date|time|week|month)|how soon)\b", re.I)
#: "Put the bins out on Monday nights": the day a thing comes round on, which no date reader gives a date.
_ITS_WEEKDAY = re.compile(rf"\b(?:{WEEKDAY_ANY})s?\b", re.I)
_NO_SUBJECT = frozenset("day out off get are the how for due next last when what which does will have been time date week month soon with from that this they your".split())


def _its_day_is_noted(session, question: str) -> bool:  # noqa: ANN001
    words = [w for w in composer_general.note_words(question) if len(w) > 2 and w not in _NO_SUBJECT] if _WHICH_DAY.match(question) else []
    return bool(words) and any(day_pinned.says_when(row.content or "", None) or recognise.date_mentions((row.content or "").lower()) or _ITS_WEEKDAY.search(row.content or "") for row in _holding(session, words))


def _changes_a_note(session, question: str, now) -> bool:  # noqa: ANN001
    """"The pottery class is cancelled" changes what a note says, and is no ask for a card on pottery."""
    return any(change.note_id for change in told_facts.changes(session, question, now))


def _asks_of_the_app(question: str) -> bool:
    """A card written in the very words asked beats a help topic that only holds one of them ("how do i get rid of hiccups")."""
    return app_howto.answer(question) is not None and not composer_general.composer_known.written("advice", question.lower().strip(" ?.!"))


def _claimed(session, general: composer_general.General, question: str, now) -> bool:  # noqa: ANN001
    """Whether the question is about something of theirs, whatever the card says: what they keep ("python files"), or the
    app itself ("what keyboard shortcuts are there")."""
    if general.loose and general.kind == "advice" and _nearer_than_a_guess(session, question) or _INTERESTING.match(question) and chat_pool_repo.containing_text(session, "", 1):
        return True
    if general.kind in _NOTES_COULD and (_HOW_MANY_MINE.search(question) or _its_day_is_noted(session, question) or _asks_of_the_app(question) or chat_extra.keeps_any(session, question, now)):
        return True
    if general.kind in ("draft", "reword") and chat_extra.composer_kinds.composer_note_into.answer(session, question):
        return True  # "draft an email to the team about my standup note" is written from the note
    return _changes_a_note(session, question, now) or _on_their_own(session, question, general.kind) or _reminded_of(session, general, question)


def _unless_theirs(req, general: composer_general.General, question: str, held: str, now) -> list[dict] | None:  # noqa: ANN001
    """The general answer, or None when a note of theirs answers it better."""
    if _claimed(req.session, general, question, now):
        return None
    about, mentioned = _own_notes(req.session, general)
    if about or _OF_THEIR_OWN.match(question) or general.kind in ("advice", "list") and _own_choice(req.session, question) or _own_quote(req.session, question):
        return None
    if general.kind == "advice" and (due := said_where.to_do(question, now, False)):  # "I need to renew my passport" is to be done, and here is how
        return _said(f"{general.text}\n\n{due[0]['delta']}", general.asks)
    asks = general.kind == "feeling" and chat_extra.felt_about(req.session, question) or composer_general.next_asks(general, question)
    whose = ask_for_whom.known(req.session, question, now.date(), composer_general.day_named) if general.kind in ("advice", "draft", "list") else ""
    theirs = _their_word(req.session, question)
    if theirs is not None:
        #: Their note has every word of it: the notebook answers, in their words. "Should I" asks advice too, so the card follows.
        if theirs.whole and not re.search(r"\bshould\b", question, re.I):
            return None
        whose = theirs.line + "\n\n"
    return _said(whose + general.text + held + _mentions(mentioned), asks)


class _Theirs(NamedTuple):
    whole: bool
    line: str


#: Of the asking and not of what is asked about.
_OF_THE_ASKING = frozenset("take takes taking much many should safe eat drink give have get long often need".split())


def _their_word(session, question: str) -> _Theirs | None:  # noqa: ANN001
    return _what_they_wrote(session, question) if personal.must_be_exact(question) else None


def _what_they_wrote(session, question: str) -> _Theirs | None:  # noqa: ANN001
    """Their own note on a question of health, money or law leads: a card never stands in for "I take one tablet on Sundays"."""
    words = composer_general.note_words(" ".join(composer_general.looked_for(question, True)))
    subject = [w for w in words if w not in _OF_THE_ASKING]
    if not subject or not (rows := _holding(session, subject)):
        return None
    text = rows[0].content or ""
    lines = [line.strip(" #-*") for line in text.splitlines() if line.strip(" #-*")]
    #: The line under the one that names it says more than a title does.
    at = next((i for i, line in enumerate(lines) if set(subject) & set(composer_general.note_words(line))), 0)
    said = " ".join(lines[at: at + 2])[:200]
    return _Theirs(set(words) <= set(composer_general.note_words(text)), f"From your notes: “{said}”")


def _of_their_notes(body, last: dict) -> bool:  # noqa: ANN001
    return bool(body.skill or body.note_ids or body.document_ids or (last.get("frame") or {}).get("note_ids"))


def _whole_ask(body, turns: list[dict], today) -> tuple[str, int]:  # noqa: ANN001
    if game := composer_general.game_goes_on(body.question or "", str(turns[-1].get("answer") or "")):
        return game, 0
    if _of_their_notes(body, turns[-1]) or composer_study.owns(body.question or "", turns):  # "1" picks an option of the quiz
        return "", 0
    return composer_general.stands_for(body.question or "", [str(t.get("question") or "") for t in turns], today)


def carry_on(body, today, by_model: bool) -> None:  # noqa: ANN001
    """"And Italy", "another one", "more formal" after an answer that came from no note, put as the whole question it stands
    for (`ai/composer_follow_general.py`). After one from their notes it is the notebook's own follow-on (`composer_dialogue`)."""
    turns = [turn.model_dump() for turn in body.history or []]
    if not turns or by_model and not body.composer_only:
        return
    whole, times = _whole_ask(body, turns, today)
    if whole:
        body.raw_question, body.question = body.raw_question or body.question, whole
        body.attempt += times  # the same ask once more is told another one


def _said(text: str, asks) -> list[dict]:  # noqa: ANN001
    return [{"type": "answer", "delta": text, "read_by": STEP, "from": question_source.NEITHER}, *([{"type": "offer", "offer": {"kind": "ask", "label": "", "asks": list(asks)}}] if asks else [])]


def with_act(question: str, now) -> tuple[str, str]:  # noqa: ANN001
    return composer_general.with_general(question, now.date())
