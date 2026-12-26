"""The general answerer's turn: a request about anything, answered by the app itself with no model (L-chat-8402).

`ai/composer_general.py` writes the answer. Here the notes come first: a note on the very subject asked is the better
answer, so the turn is left to the notebook's own readers; one that only mentions it is offered after the answer.
"""

from __future__ import annotations

import re

from tessellate.ai import act_registry, acts, app_howto, composer_general, find_it, intent, parity_reads, personal, question_source, said_where, task_acts
from tessellate.api import chat_extra, typed_line
from tessellate.api.chat_cited import _closing_name
from tessellate.repo import chat_pool as chat_pool_repo

typed_line.AS_TYPED[0] = composer_general.complete_as_typed
typed_line.AS_SPELT[0] = composer_general.composer_known.prose
#: Kinds a note could answer better; a sum, a rewrite or a letter is the same whatever the notes hold.
_NOTES_COULD = frozenset({"teach", "advice", "article", "sides", "near"})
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
        return len(words) > 1 and any(set(words) <= set(composer_general.note_words(line)) for line in text.splitlines())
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


def _elsewhere(req, general: composer_general.General, follow, web: bool) -> bool:  # noqa: ANN001
    """Whether another reader has the better claim: the web when it is on, what is attached or open, the talk so far."""
    body = req.body
    if general.kind in _WHATEVER:
        return False
    if web and composer_general.WEB in general.text:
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
    return [{"type": "answer", "delta": reply["text"], "read_by": APP_STEP}, *([{"type": "offer", "offer": reply["offer"]}] if reply["offer"] else [])]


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
    """"what should i eat": a favourite their notes name comes before a card of ideas."""
    return bool(personal.asked(question) and personal.answer(question, lambda: personal.notes_of(session)))


#: The notebook's own shape: "what are the clusters" are its clusters, not the word's meaning.
_ITS_SHAPE = re.compile(r"^(?:what|which|show|list|where)\b.*\bthe (?:clusters|orphans|hubs)\W*$", re.I)


def _to_make(general: composer_general.General, question: str, now) -> bool:  # noqa: ANN001
    """"create a checklist for the kitchen: a, b" is a note to make, not a list to write out; "make a new category Hobbies" and
    "make a sheet called Budget" name the thing to make."""
    if general.kind == "reword" and task_acts.read_checklist_note(question) is not None or _ITS_SHAPE.match(question):
        return True
    asked = (acts.parse(question, now) or {}).get("intent")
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


def beside_the_point(req, result: dict, missed: bool, today, seed: str) -> list[dict] | None:  # noqa: ANN001
    """A general question the notes were read for and do not hold: said plainly, or the nearest card there is, with a press that
    searches the notes, in place of a note that only shares a word ("chicken"). Read after the notebook's own readers, never before."""
    question = req.body.question or req.question or ""
    words = composer_general.looked_for(question)
    if len(words) < 2 or _attached(req.body) or _COUNTED.match(question):
        return None
    held = {w for w in words if _saying(req.session, w, 1)}
    if not (missed or _only_shares_a_word(result, words, held)):
        return None
    asks = [f"What do my notes say about {max(held, key=len)}"] if held else []
    near = composer_general.answer(question, today, seed)
    if near is not None and near.kind == "near":
        return _said(near.text, asks)
    return _said(composer_general.unknown(question, seed), [*asks, *composer_general.near_asks(question)])


def _only_shares_a_word(result: dict, words: list[str], held: set[str]) -> bool:
    """A sentence lifted from a note when no note says the word that says most: one with only "first" and "time" is not on
    moving out for the first time."""
    return bool(_NEITHER.match(result.get("text") or "")) or result.get("shape") in _LIFTED and max(words, key=len) not in held


def events(req, now, seed: str = "", *, follow=None, web: bool = False, at_once: bool = False) -> list[dict] | None:  # noqa: ANN001
    """The turn's events, or None when it is the notebook's. `at_once`: only what comes before the app's other readers."""
    if (app := _about_the_app(req, at_once)) is not None or req.history and _BARE_SLOT.match(req.body.question or ""):
        return app
    question, held = _with_its_day(req.session, req.body.question or req.question or "", now.date())
    general = composer_general.answer(question, now.date(), seed)
    if general is None or general.kind == "near":  # a guess at what was meant: their notes are read first (`beside_the_point`)
        return None
    if at_once and general.kind in _LATER or _elsewhere(req, general, follow, web) or _to_make(general, question, now):
        return None
    if general.kind in _NOTES_COULD and intent.classify(question) == intent.SMALLTALK:  # "tell me about yourself" is said to it, not to an interviewer
        return None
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
    """A note whose own name holds every one of the words."""
    return bool(words) and any(set(words) <= set(composer_general.note_words(_closing_name(row.content or ""))) for row in _holding(session, words))


def _on_their_own(session, question: str, kind: str) -> bool:  # noqa: ANN001
    """Whether the words point at a thing of theirs that a note is named after, or at a list they keep."""
    if kind == "teach":
        return False
    if (shelf := _FROM_A_SHELF.match(question)) is not None:
        return any(_named_after(session, composer_general.note_words(name)) for name in _SHELVES[shelf["verb"].lower()])
    if kind == "draft" and re.match(r"how (?:do|did|can|should) (?:i|we)\b", question, re.I):  # a note on the very thing, before a piece of code for anyone
        words = composer_general.looked_for(question)
        rows = _holding(session, [max(words, key=len)]) if len(words) > 1 else []
        return any(sum(w in composer_general.note_words(row.content or "") for w in words) * 2 > len(words) for row in rows)
    found = _POINTED.search(question)
    return bool(found) and _named_after(session, composer_general.note_words(found["x"] or found["y"]))


def _unless_theirs(req, general: composer_general.General, question: str, held: str, now) -> list[dict] | None:  # noqa: ANN001
    """The general answer, or None when a note of theirs answers it better."""
    if _INTERESTING.match(question) and chat_pool_repo.containing_text(req.session, "", 1) or _on_their_own(req.session, question, general.kind):
        return None
    about, mentioned = _own_notes(req.session, general)
    if about or general.kind == "advice" and _own_choice(req.session, question) or _A_QUOTE.search(question) and any(chat_pool_repo.category_note_ids(req.session, name, 1) for name in ("quote", "quotes")):
        return None
    if general.kind == "advice" and (due := said_where.to_do(question, now, False)):  # "I need to renew my passport" is to be done, and here is how
        return _said(f"{general.text}\n\n{due[0]['delta']}", general.asks)
    asks = general.kind == "feeling" and chat_extra.felt_about(req.session, question) or general.asks
    return _said(general.text + held + _mentions(mentioned), asks)


def _said(text: str, asks) -> list[dict]:  # noqa: ANN001
    return [{"type": "answer", "delta": text, "read_by": STEP}, *([{"type": "offer", "offer": {"kind": "ask", "label": "", "asks": asks}}] if asks else [])]


def with_act(question: str, now) -> tuple[str, str]:  # noqa: ANN001
    return composer_general.with_general(question, now.date())
