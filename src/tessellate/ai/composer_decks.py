"""Quiz and flashcard decks with no model (split from composer_study, L624).

The state of a run rides in the dialogue (decision 77): see composer_study's
docstring for the quiz header it writes and reads, and composer_cards for the
flashcard run. `_flashcards` is the deck builder composer_cards steps through.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import replace
from itertools import zip_longest

from tessellate.ai import composer_compose as compose
from tessellate.ai import composer_frame, composer_quiz_set as quiz_set, study
from tessellate.ai.composer_study_base import (
    _FILLER,
    _THIS,
    CARDS_SHOWN,
    MAX_QUIZ,
    MIX,
    QUIZ_LENGTH,
    Ctx,
    Reply,
    _bare,
    _link,
    _newest_with_cards,
    _nothing_named,
    _target,
    _titled_as,
    _which_note,
    _which_source,
    _nothing_askable,
    askable,
    category_notes,
    match,
    pick,
    too_thin,
    topic_notes,
)
from tessellate.core.lazyre import lazy_compile


def _kept(kind: str, name: str, retake: str, deck: list[study.Card], notes: list[dict]) -> dict:
    """The Library's record of a quiz or deck made this turn (L-chat-285); its source notes keep a set whose
    note turns private out of the review queue (L-chat-3668)."""
    ids = [n["id"] for n in notes if n.get("id") is not None]
    return {"kind": kind, "name": name, "retake": retake.strip(), "cards": [(c.q, c.a) for c in deck], "notes": ids}


def deck_text(note: dict, deck: list[study.Card]) -> str:
    return deck_text_titled(composer_frame.note_title(note), deck)


def deck_text_titled(title: str, deck: list[study.Card]) -> str:
    out = [f"# Flashcards: {title}", ""]
    for card in deck:
        out += [f"**Q:** {card.q}", f"**A:** {card.a}", ""]
    return "\n".join(out).rstrip() + "\n"


def _pooled_deck(topic: str, group: list[dict], limit: int = 24, spec: str = "") -> list[study.Card]:
    """A few of the best cards from each note of a category, interleaved so
    no one note fills the deck."""
    decks = []
    facts = study.pool_needs_facts([str(n.get("content") or "") for n in group])
    for note in group:
        cards = [c for c in study.cards(str(note.get("content") or ""), facts=facts) if c.kind != "pair"] or study.cards(str(note.get("content") or ""), facts=facts)
        decks.append(quiz_set.deck(cards, spec, composer_frame.note_title(note), max(6, -(-limit // len(group)))))
    out: list[study.Card] = []
    for row in zip_longest(*decks):
        out += [c for c in row if c is not None]
    return out[:limit]


def _category_flashcards(ctx: Ctx, topic: str, group: list[dict], name: str | None = None, limit: int = 24, spec: str = "") -> Reply | None:
    """A deck pooled from several notes: a category's, a subject's ("my golf notes") or a mix ("your notes",
    named so, never after the first note's category: L-chat-758)."""
    deck = _pooled_deck(topic, group, limit, spec)
    if len(deck) < 2:
        return None
    name = str(group[0].get("category") or topic) if name is None else name
    notes = f"your {name} notes" if name else "your notes"
    label = "Save these as a note"
    shown = deck[:CARDS_SHOWN]
    sources = "; ".join(_link(n) for n in group[:4])
    lines = [pick(ctx.seed, "catflash", (
        f"I made {len(deck)} flashcards from {notes} ({len(group)} of them). The first {len(shown)}:",
        f"{len(deck)} cards across {len(group)} of {notes}, each in its note's own words. A few to start:",
        f"Here are {len(deck)} flashcards from {notes}, a few from every note. The first {len(shown)}:",
    )), ""]
    for card in shown:
        lines += [f"**Q:** {card.q}", f"**A:** {card.a}", ""]
    lines += [f"From: {sources}.", "", DECK_SAVE_LINE, "", label]
    return Reply("\n".join(lines), offer={"kind": "note", "label": label, "text": deck_text_titled(name, deck), "items": []},
                 asks=[f"Study flashcards from {topic}", f"Quiz me on {composer_frame.note_title(group[0])}"],
                 study=_kept("deck", f"{name} notes" if name else "your notes", f"Study flashcards from {topic}", deck, group), cites=_sources(group))


_SUBJECT_WORDS = re.compile(r"^(?:my|the|all)\s+|\s+notes?$")
#: A deck is kept only when asked (L-chat-758): the builders' `study` record is what a "save them" keeps.
DECK_SAVE_LINE = "Say “save them” to keep the deck in your Library, or save them as a note."


def _mixed_flashcards(ctx: Ctx) -> Reply | str:
    """"make flashcards from your notes": a pooled deck, or the one askable note's title to carry on with (L-chat-686)."""
    mixed = askable(ctx)
    if not mixed:
        return _nothing_askable(ctx, "make flashcards from")
    if len(mixed) >= 2 and (pooled := _category_flashcards(ctx, "your notes", mixed, "")):
        return pooled
    return composer_frame.note_title(mixed[0])


def _flashcards(ctx: Ctx, topic: str, limit: int = 24, spec: str = "") -> Reply:
    if MIX.match(_FILLER.sub(" ", topic or "").strip(" ,")):
        got = _mixed_flashcards(ctx)
        if isinstance(got, Reply):
            return got
        topic = got
    if _bare(ctx, topic):
        return _which_source(ctx, "make flashcards from", "Make flashcards from")
    pooled = _pooled_flashcards(ctx, topic, limit, spec)
    if pooled:
        return pooled
    notes, reply = _target(ctx, topic, "Make flashcards from", "make flashcards from", strict=False)
    if not notes:
        return reply or _which_note(ctx, "make flashcards from", "Make flashcards from")
    return _note_flashcards(ctx, topic, notes[0], limit, spec)


def _pooled_flashcards(ctx: Ctx, topic: str, limit: int = 24, spec: str = "") -> Reply | None:
    """A category's notes, else every note about a subject ("my golf notes"), pooled as the quiz pools them
    (L-chat-696), never the first note alone (L-chat-758)."""
    group = category_notes(topic, ctx)
    if len(group) >= 2 and (pooled := _category_flashcards(ctx, topic, group, None, limit, spec)):
        return pooled
    about = topic_notes(topic, ctx, limit=6)
    if len(about) >= 2 and not _titled_as(_FILLER.sub(" ", topic or "").strip(" ,"), ctx, False):
        return _category_flashcards(ctx, topic, about, _SUBJECT_WORDS.sub("", topic.strip().lower()), limit, spec)
    return None


_DECK_SAVE = lazy_compile(
    r"^(?:ok(?:ay)?[, ]+|please[, ]+|yes[, ]+)*(?:save|keep|store)\s+(?:them|these|it|this|those|(?:the|this|these|those|that|my)\s+(?:deck|flash ?cards|cards))"
    r"(?:\s+(?:to|in) (?:my |the )?library)?(?:\s+please)?\W*$", re.I)


def saving_deck(question: str, last_answer: str) -> bool:
    """"Save them", said after a deck was shown: the only way a deck reaches the Library (L-chat-758)."""
    return DECK_SAVE_LINE in last_answer and bool(_DECK_SAVE.match(question.strip()))


def save_deck(ctx: Ctx) -> Reply:
    """The deck just shown, made again from the ask that made it, and kept with its study record."""
    asked = str((ctx.history or [{}])[-1].get("question") or "")
    found = match(asked)
    made = _flashcards(replace(ctx, question=asked, asked=asked), found[1]) if found and found[0] == "flash" else None
    if made is None or not made.study:
        return Reply("Your notes changed since those flashcards, so there is nothing left to save. Ask for them again to make a new deck.")
    return Reply(f"Keeping the {len(made.study['cards'])} flashcards from {made.study['name']} to study from the Library.", study=made.study)


def _note_flashcards(ctx: Ctx, topic: str, note: dict, limit: int = 24, spec: str = "") -> Reply:
    deck = [c for c in study.cards(str(note.get("content") or ""), facts=True) if c.kind != "pair"] or study.cards(str(note.get("content") or ""), facts=True)
    if not deck:
        return too_thin(ctx, _link(note), [note], "make flashcards from", "Make flashcards from")
    deck = quiz_set.deck(deck, spec, composer_frame.note_title(note), limit)
    label = "Save these as a note"
    shown = deck[:CARDS_SHOWN]
    count, first = "one flashcard" if len(deck) == 1 else f"{len(deck)} flashcards", f". The first {len(shown)}" if len(deck) > 1 else ""
    lines = [pick(ctx.seed, "flashhead", (
        f"I made {count} from {_link(note)}{first}:",
        f"{count[:1].upper() + count[1:]} from {_link(note)}, straight from its own words{first}:",
        f"Here are {len(deck)} cards from {_link(note)}. A few to start:" if first else f"Here is one card from {_link(note)}:",
    )), ""]
    for card in shown:
        lines += [f"**Q:** {card.q}", f"**A:** {card.a}", ""]
    lines += [DECK_SAVE_LINE, "", label]
    return Reply("\n".join(lines), offer={"kind": "note", "label": label, "text": deck_text(note, deck), "items": []},
                 asks=[f"Study flashcards from {topic}", f"Quiz me on {composer_frame.note_title(note)}"],
                 study=_kept("deck", composer_frame.note_title(note), f"Study flashcards from {topic}", deck, [note]), cites=_sources([note]))



# --- the quiz ----------------------------------------------------------------------

_HEADER = lazy_compile(r"\*\*Quiz on (?P<topic>.+?)\*\* · question (?P<n>\d+) of (?P<total>\d+)(?: · score (?P<score>\d+(?:\.5)?) of (?P<done>\d+))?(?: · missed questions? (?P<missed>\d+(?:, \d+)*))?(?: · retry (?P<retry>\d+(?:, \d+)*))?(?: · round (?P<round>\d+))?(?: · set (?P<set>[a-z,]+))?")


def _points(score: float) -> str:
    """A score in whole and half points: "2", "2.5" (a near miss is half a point, L-chat-1101)."""
    return f"{score:g}"


def _kept_score(score: float) -> float:
    """A whole score kept as an integer, so the Library says "1 of 3", not "1.0 of 3"."""
    return int(score) if float(score).is_integer() else score


def _header(topic: str, n: int, total: int, score: float, done: int, rounds: int, retry: list[int] | None = None, missed: list[int] | None = None, spec: str = "") -> str:
    """The quiz's state line; `retry` names the missed questions a retry asks, by their place in the round's deck;
    `missed` the questions this run got wrong so far, by number (L-chat-301: the page sends only the last few
    turns, so a finish cannot replay the run from its start)."""
    return (f"**Quiz on {topic}** · question {n} of {total}" + (f" · score {_points(score)} of {done}" if done else "")
            + (f" · missed question{'s' if len(missed) > 1 else ''} {', '.join(map(str, missed))}" if missed else "")
            + (f" · retry {', '.join(map(str, retry))}" if retry else "") + (f" · round {rounds}" if rounds > 1 else "") + (f" · set {spec}" if spec else ""))


def _group_source(topic: str, ctx: Ctx) -> tuple[str, list[dict]] | None:
    """(name, notes) for a quiz over several notes (L-chat-284): a category or
    tag ("my Uni notes", "#exam"), or notes named together ("lecture 5 and
    lecture 6"). The name goes in the quiz header and reads back to the same
    notes on the next turn. None for one note's quiz."""
    cleaned = _FILLER.sub(" ", topic or "").strip(" ,")
    if not cleaned or _titled_as(cleaned, ctx, False):
        return None
    return _filed_group(cleaned.lstrip("#"), ctx) or _named_group(cleaned, ctx)


def _filed_group(tag: str, ctx: Ctx) -> tuple[str, list[dict]] | None:
    """A category's or tag's notes, named "<Category> notes" or "<tag> notes"."""
    group = category_notes(tag, ctx)
    if len(group) < 2:
        return None
    wanted = re.sub(r"^(?:my|the|all)\s+|\s+notes?$", "", tag.lower()).strip()
    named = next((str(n.get("category")) for n in group if str(n.get("category") or "").lower().startswith(wanted)), "")
    return f"{named or wanted} notes", group


def _named_group(cleaned: str, ctx: Ctx) -> tuple[str, list[dict]] | None:
    """Notes named together: "lecture 5 and lecture 6", "a, b and c"."""
    parts = [p for p in re.split(r"\s*(?:,|\band\b|&)\s*", cleaned) if p]
    if len(parts) < 2:
        return None
    notes = list({n["id"]: n for p in parts for n in topic_notes(p, ctx, limit=1)}.values())
    return (" and ".join(composer_frame.note_title(n) for n in notes), notes) if len(notes) >= 2 else None


def _quiz_set(ctx: Ctx, topic: str) -> tuple[str, list[dict]] | None:
    """(name, notes) a quiz's topic reads as: a mix, a group, or one note."""
    if MIX.match(_FILLER.sub(" ", topic or "").strip(" ,")):
        mixed = askable(ctx)
        return ("your notes", mixed) if mixed else None
    if group := _group_source(topic, ctx):
        return group
    #: "my golf notes" is every note about golf, pooled, one fact each, never a quiz over the first one alone (L-chat-696).
    if len(about := topic_notes(topic, ctx, limit=6)) >= 2 and not _titled_as(_FILLER.sub(" ", topic or "").strip(" ,"), ctx, False):
        return f"{_SUBJECT_WORDS.sub('', topic.strip().lower())} notes", about
    group = [] if topic_notes(topic, ctx, limit=1) else category_notes(topic.lstrip("#"), ctx)
    notes = [max(group, key=lambda n: len(study.cards(str(n.get("content") or ""), facts=True)))] if group else topic_notes(topic, ctx, limit=1)
    return (composer_frame.note_title(notes[0]), notes) if notes else None


def _set_cards(name: str, notes: list[dict], total: int, rounds: int, spec: str = "") -> list[study.Card]:
    key = name if rounds <= 1 else f"{name}#{rounds}"
    if len(notes) > 1:
        return quiz_set.deck(_pooled_deck(name, notes), spec, key, total)
    return quiz_set.deck(study.cards(str(notes[0].get("content") or ""), facts=True), spec, key, total)


def _where(name: str, notes: list[dict]) -> str:
    """How a reply names a quiz's source: the note's link, or the group by
    name with its first notes linked."""
    if len(notes) == 1:
        return _link(notes[0])
    return f"**{name}** ({', '.join(_link(n) for n in notes[:3])}{', and more' if len(notes) > 3 else ''})"


def _deck(topic: str, ctx: Ctx, total: int, rounds: int = 1, retry: list[int] | None = None, spec: str = "") -> tuple[dict | None, list[study.Card]]:
    """The quiz's note and deck: the round's first `total` cards, or for a
    retry the cards at its places in the round's whole deck (a stable order,
    so a place names the same card on every turn)."""
    found = _quiz_set(ctx, topic)
    if not found:
        return None, []
    if not retry:
        return found[1][0], _set_cards(topic, found[1], total, rounds, spec)
    whole = _set_cards(topic, found[1], MAX_QUIZ, rounds, spec)
    return found[1][0], [whole[i - 1] for i in retry if 0 < i <= len(whole)]


def _quiz_notes(ctx: Ctx, topic: str) -> list[dict]:
    return (_quiz_set(ctx, topic) or ("", []))[1]


def _quiz_note(ctx: Ctx, topic: str) -> tuple[tuple[str, list[dict]] | None, Reply | None]:
    cleaned = _FILLER.sub(" ", topic or "").strip(" ,")
    if cleaned and MIX.match(cleaned):
        found = _quiz_set(ctx, topic)
        return (found, None) if found else (None, _nothing_askable(ctx, "quiz you on"))
    if _bare(ctx, topic):
        return None, _which_source(ctx, "quiz you on", "Quiz me on")
    found = _quiz_set(ctx, topic)
    if found:
        return found, None
    if not cleaned or _THIS.match(cleaned):
        notes = _newest_with_cards(ctx, count=1, need=3)
        if not notes:
            return None, _which_note(ctx, "quiz you on", "Quiz me on")
        return (composer_frame.note_title(notes[0]), notes), None
    return None, _nothing_named(ctx, topic, "Quiz me on")


def _worded(opener: str, style: str) -> tuple[str, str]:
    """The opener and the how-to-answer line, for the run's style."""
    if not style:
        return opener, "_Answer in your own words. Say “hint”, “skip” or “stop” at any time, or change the quiz: “10 more”, “harder”, “only fill the gap”._"
    how = "Pick a number" if style == "choice" else "Say true or false"
    return (f"{opener}\n\nThis one is {quiz_set.STYLE_NAMES[style]}.",
            f"_{how}, or say “skip” or “stop”. “No multiple choice” or “no true or false” changes it back._")


def _start_quiz(ctx: Ctx, topic: str, count: int | None, spec: str = "", lead: str = "") -> Reply:
    found, reply = _quiz_note(ctx, topic)
    if found is None:
        return reply
    name, notes = found
    total = max(1, min(MAX_QUIZ, count or QUIZ_LENGTH))
    rounds = 1 + sum(1 for t in ctx.history if f"**Quiz on {name}**" in str(t.get("answer") or "") and "question 1 of" in str(t.get("answer") or ""))
    deck = _set_cards(name, notes, total, rounds, spec)
    where = _where(name, notes)
    if len(deck) < 2:
        return too_thin(ctx, where, notes, "quiz you on", "Quiz me on")
    opener = pick(ctx.seed, f"quizopen{rounds}", (
        f"Quiz on {where}, {len(deck)} questions, from your own notes.",
        f"Let's go: {len(deck)} questions from {where}.",
        f"{len(deck)} questions on {where}. Answer in your own words.",
        f"Ready? {len(deck)} questions drawn from {where}.",
        f"Here come {len(deck)} questions on {where}, all from what you wrote.",
        f"Round {rounds} on {where}: {len(deck)} questions." if rounds > 1 else f"First round on {where}: {len(deck)} questions.",
    ))
    opener, tip = _worded(opener, quiz_set.style_in(spec))
    #: Fewer well-formed questions than asked for is said first, never padded from another note (L-chat-696, 697).
    if count and len(deck) < total:
        own = name if name.startswith("your ") else f"your {name}"
        opener = f"{own[0].upper()}{own[1:]} hold {len(deck)} good questions, not {total}; here they are.\n\n{opener}"
    if lead:
        opener = f"{lead}\n\n{opener}"
    #: Nothing is written at the start: the finish offers "Save this quiz" (L-chat-691).
    return Reply(f"{opener}\n\n{_header(name, 1, len(deck), 0, 0, rounds, spec=spec)}\n\n{_put(deck[0], deck, spec)}\n\n{tip}", asks=_chips(deck[0], deck, spec), cites=_sources(notes))


def _sources(notes: list[dict]) -> list[dict]:
    """The notes a quiz or deck is built from, as its grounding, so Matching records lists them (L-chat-690)."""
    return [{"note_id": n["id"], "sentence": (label := composer_frame.link_text(n).replace("**", "").strip("“”")), "label": label}
            for n in notes[:MAX_SOURCES] if n.get("id") is not None]


_STOP = lazy_compile(r"^(?:stop|quit|end|exit|finish|enough|done|cancel|that'?s enough|i'?m done|no more|stop the quiz|end quiz|end the quiz|that will do)\W*$", re.I)
_SKIP = lazy_compile(r"^(?:skip|pass|next|i (?:don'?t|do not) know|idk|no idea|dunno|don'?t know|not sure|give up|show me|show answer|answer|what is it|what'?s the answer|tell me|reveal)\W*$", re.I)
_HINT = lazy_compile(r"^(?:hint|a hint|clue|a clue|give me a hint|help|help me|i need a hint|any hints?)\W*$", re.I)
_AGAIN = lazy_compile(r"^(?:repeat|again|say that again|what was the question|what was that|repeat the question|pardon)\W*$", re.I)


def _last_header(answer: str) -> re.Match | None:
    found = None
    for found in _HEADER.finditer(answer or ""):
        pass
    return found


def _asked_question(answer: str, header: re.Match) -> str:
    rest = answer[header.end():].lstrip("\n")
    return rest.split("\n\n", 1)[0].strip()


def _quiz_place(ctx: Ctx, header: re.Match) -> tuple | None:
    """(topic, n, total, score, done, rounds, note, deck, card) for the question the last answer asked, or None when the notes changed."""
    topic, n, total = header.group("topic"), int(header.group("n")), int(header.group("total"))
    score, done, rounds = float(header.group("score") or 0), int(header.group("done") or 0), int(header.group("round") or 1)
    retry = _retry_of(header)
    spec = header.group("set") or ""
    note, deck = _deck(topic, ctx, total, rounds, retry, spec)
    asked = _asked_question(ctx.last_answer, header)
    index = next((i for i, c in enumerate(deck) if c.q == asked), None)
    if note is None or index is None:
        return None
    return topic, n, total, score, done, (rounds, retry, _numbers(header, "missed"), spec), note, deck, deck[index]


def _retry_of(header: re.Match) -> list[int] | None:
    return _numbers(header, "retry") or None


def _numbers(header: re.Match, group: str) -> list[int]:
    return [int(x) for x in header.group(group).split(", ")] if header.group(group) else []


def _quiz_command(ctx: Ctx, reply: str, place: tuple) -> Reply | None:
    topic, n, total, score, done, (rounds, retry, missed, spec), note, deck, card = place
    head = _header(topic, n, total, score, done, rounds, retry, missed, spec)
    #: The chips stay under a repeat or a hint too: they lost them (L-chat-301).
    shown, chips = _put(card, deck, spec), _chips(card, deck, spec)
    if _AGAIN.match(reply):
        return Reply(f"{head}\n\n{shown}", asks=chips)
    if _HINT.match(reply):
        return Reply(f"Hint: {study.hint(card)}\n\n{head}\n\n{shown}", asks=chips)
    if _STOP.match(reply):
        return _finish(ctx, topic, (rounds, retry), score, done)
    mid = _MID.match(reply)
    if mid is None:
        return None
    if mid.group("next"):
        return _continue_quiz(replace(ctx, question="skip", asked="skip"))
    if mid.group("score"):
        so_far = f"So far you have {_points(score)} of {done}, with {total - n + 1} to go." if done else f"No answers yet; {total} questions to go."
        return Reply(f"{so_far}\n\n{head}\n\n{shown}", asks=chips)
    if mid.group("save"):
        return Reply(f"{head}\n\n{shown}", asks=chips, study=_kept("quiz", topic, _retake(topic, spec), deck, _quiz_notes(ctx, topic)))
    if mid.group("choice"):
        options = _options(card, deck)
        if len(options) < 2:
            return Reply(f"This question has no other answers to choose from, so answer in your own words.\n\n{head}\n\n{card.q}", asks=QUIZ_CHIPS)
        return Reply(f"{head}\n\n{card.q}\n\n{_listed(options)}", asks=QUIZ_CHIPS)
    return Reply(f"Back to the quiz.\n\n{head}\n\n{shown}", asks=chips)


_REQUESTISH = lazy_compile(
    r"^(?:ok(?:ay)?[, ]+|so[, ]+|and[, ]+|please[, ]+|thanks?(?: you)?[, ]+)*(?:what|how|why|when|where|who|which|tell|show|open|list|find|search|remind|add|create|make|write|give|can|could|would|will|please|"
    r"thanks?|thank|hello|hi|hey|summari[sz]e|plan|quiz|flash|outline|compare|delete|set|turn|start|go|do you|are you|is there|i want|i need|i'd like|let'?s)\b", re.I)


def _off_topic(reply: str, card: study.Card) -> bool:
    """A message that is a request or a greeting and shares no word with the
    question or its answer: not an attempt, so it ends the quiz."""
    if not _REQUESTISH.match(reply) or _SKIP.match(reply) or _HINT.match(reply) or _STOP.match(reply) or _AGAIN.match(reply):
        return False
    said = reply.split(None, 1)[1] if " " in reply else ""  # the opening verb ("list") is the request, not the answer
    return not set(study.content_stems(said)) & set(study.content_stems(f"{card.q} {card.a}"))


MAX_SOURCES = 8
QUIZ_CHIPS = ["Hint", "Skip", "Stop the quiz"]


def _grade(ctx: Ctx, reply: str, card: study.Card, picked: str | None = None) -> tuple[str, str]:
    """The verdict on an answer (or a skip) and the composed line saying it."""
    verdict = picked or ("skip" if _SKIP.match(reply) else study.grade(reply, card))
    said = compose.frame(f"quiz_{verdict}", ctx.mood, **({"a": card.a} if verdict != "right" else {}))
    #: A gap answer is shown in its sentence, whole (L-chat-689).
    sentence = study.whole(card) if verdict in ("close", "wrong", "skip") else ""
    said = f"{said} Half a point." if verdict == "close" else said
    return verdict, f"{said} In full: {sentence}" if sentence else said


def _continue_quiz(ctx: Ctx) -> Reply | None:
    reply = " ".join((ctx.asked or ctx.question).split())
    ctx = _resumed(ctx, reply)
    header = _last_header(ctx.last_answer)
    if header is None or not ctx.history or not reply:
        return None
    place = _quiz_place(ctx, header)
    if _aside(reply, place):
        return None
    if place is None:
        return Reply(pick(ctx.seed, "changed", (
            "Your notes changed since that question, so I have lost my place. Ask me to quiz you again and I will start fresh.",
            "I can no longer find that question because your notes have changed. Say “quiz me” to start over.",
        )))
    command = _quiz_command(ctx, reply, place)
    if command:
        return command
    topic, n, total, score, done, (rounds, retry, missed, spec), note, deck, card = place
    picked = _picked(reply, card, deck, spec)
    verdict, feedback = _grade(ctx, _chosen(reply, ctx.last_answer), card, picked)
    if picked == "right" and quiz_set.style_in(spec) == "truefalse" and _claim(card, deck) != card.a:
        feedback = f"{feedback} It is {card.a.rstrip('.')}."
    score += {"right": 1, "close": 0.5}.get(verdict, 0)
    missed = missed + ([] if verdict in ("right", "close") else [n])
    done += 1
    if n >= len(deck):
        return _finish(ctx, topic, (rounds, retry), score, done, lead=feedback)
    return Reply(f"{feedback}\n\n{_header(topic, n + 1, total, score, done, rounds, retry, missed, spec)}\n\n{_put(deck[n], deck, spec)}", asks=_chips(deck[n], deck, spec))


def _aside(reply: str, place) -> bool:
    """A question or an off-topic line mid-quiz: the older readers answer it, and the quiz waits for "back to
    the quiz" (L-chat-757). A mid-run command ("how did I do?") is never an aside."""
    if _MID.match(reply):
        return False
    if reply.endswith("?") and len(reply.split()) >= 4 and not _AGAIN.match(reply):
        return True
    return place is not None and _off_topic(reply, place[-1])


#: What a running quiz is told mid-run, never an answer (L-chat-757): its score so far, the next card, a save,
#: the question as a choice of answers, and the way back after an aside.
_SCORE_ASK = r"(?:so[, ]+|and[, ]+)?(?:how (?:did|am|have) i (?:do|doing|done|did)(?: so far)?|what'?s my score(?: so far)?|what is my score(?: so far)?|my score|score so far)"
_NEXT_ASK = r"(?:(?:show|give) me |go to |on to |ask me )?(?:the )?next (?:one|card|question)(?: please)?"
_SAVE_ASK = r"(?:ok(?:ay)?[, ]+|please[, ]+)*(?:save|keep|store) (?:them|these|it|this|the questions|these questions|this quiz|the quiz)(?: please)?"
_CHOICE_ASK = r"(?:give me |show me )?(?:some |the )?(?:options|choices)(?: please)?"
_RESUME_ASK = r"(?:ok(?:ay)?[, ]+)?(?:back to|continue|resume|carry on with|go on with|return to)(?: the| my| our)? quiz(?: please)?"
_MID = lazy_compile(rf"^(?:(?P<score>{_SCORE_ASK})|(?P<next>{_NEXT_ASK})|(?P<save>{_SAVE_ASK})|(?P<choice>{_CHOICE_ASK})|(?P<resume>{_RESUME_ASK}))\W*$", re.I)


def _resumed(ctx: Ctx, reply: str) -> Ctx:
    """The quiz an aside interrupted ("what is on friday?" mid-quiz), when this turn speaks to it: the dialogue
    less the aside, so the question it was on is asked from (L-chat-757: the quiz is kept until "stop")."""
    if _last_header(ctx.last_answer) is not None or len(ctx.history) < 2:
        return ctx
    if not (_MID.match(reply) or _STOP.match(reply) or _HINT.match(reply) or _AGAIN.match(reply)):
        return ctx
    before = str(ctx.history[-2].get("answer") or "")
    return replace(ctx, history=ctx.history[:-1]) if _last_header(before) is not None and "Quiz finished" not in before else ctx


def resumes(question: str, history: list[dict]) -> bool:
    """Whether this turn speaks to a quiz the turn before interrupted (`composer_study.owns`)."""
    if len(history or []) < 2 or _last_header(str(history[-1].get("answer") or "")) is not None:
        return False
    reply = " ".join((question or "").split())
    return bool(_MID.match(reply) or _STOP.match(reply)) and _last_header(str(history[-2].get("answer") or "")) is not None


def _options(card: study.Card, deck: list[study.Card], wrong: int = 3) -> list[str]:
    """The answer and up to `wrong` others of its sort from the same quiz (a term among terms, an explanation
    among explanations), in a fixed order per question."""
    sort = _WORDY.get(card.kind, card.kind)
    rest = [c for c in deck if c.a.lower() != card.a.lower()]
    others = list(dict.fromkeys(c.a for c in rest if _WORDY.get(c.kind, c.kind) == sort)) or list(dict.fromkeys(c.a for c in rest))
    return sorted([card.a, *others[:wrong]], key=lambda a: hashlib.sha1(f"{card.q}|{a}".encode()).hexdigest())


def _listed(options: list[str]) -> str:
    return "Pick one, by its number or its words:\n\n" + "\n".join(f"{i}. {a}" for i, a in enumerate(options, 1))


def _choices_of(card: study.Card, deck: list[study.Card]) -> list[str]:
    """A multiple choice question's options: three, so the numbers and "Skip" fit the Next row's four."""
    return _options(card, deck, 2)


def _claim(card: study.Card, deck: list[study.Card]) -> str:
    """The answer a true or false question offers: the right one or another from the quiz, fixed per question."""
    #: Never the question's own words, which nobody would call true.
    wrong = [a for a in _options(card, deck) if a != card.a and a.casefold() not in card.q.casefold()]
    return wrong[0] if wrong and hashlib.sha1(card.q.encode()).digest()[0] % 2 else card.a


def _put(card: study.Card, deck: list[study.Card], spec: str) -> str:
    """The question as the run's style puts it; its first paragraph is always the question itself."""
    style = quiz_set.style_in(spec)
    if style == "choice" and len(options := _choices_of(card, deck)) > 1:
        return f"{card.q}\n\n{_listed(options)}"
    if style == "truefalse":
        return f"{card.q}\n\nTrue or false: the answer is “{_claim(card, deck).rstrip('.')}”."
    return card.q


def _chips(card: study.Card, deck: list[study.Card], spec: str) -> list[str]:
    style = quiz_set.style_in(spec)
    if style == "choice" and len(options := _choices_of(card, deck)) > 1:
        return [*(str(i) for i in range(1, len(options) + 1)), "Skip"]
    return ["True", "False", "Skip", "Stop the quiz"] if style == "truefalse" else QUIZ_CHIPS


_SAID_TRUE = lazy_compile(r"^(?:(?P<yes>t|true|yes|y)|f|false|no|n)\W*$", re.I)


def _picked(reply: str, card: study.Card, deck: list[study.Card], spec: str) -> str | None:
    """"right" or "wrong" for a pick in the run's style; None for an answer in words, graded as usual."""
    style = quiz_set.style_in(spec)
    if style == "truefalse" and (said := _SAID_TRUE.match(reply.strip())):
        return "right" if bool(said.group("yes")) == (_claim(card, deck) == card.a) else "wrong"
    if style == "choice":
        options = _choices_of(card, deck)
        found = re.fullmatch(r"\s*(?:option |number )?([1-9a-d])[.)]?\s*", reply, re.I)
        if found and len(options) > 1:
            at = int(found.group(1), 36)
            at = at - 10 if at >= 10 else at - 1
            return "right" if 0 <= at < len(options) and options[at] == card.a else "wrong"
    return None


def _retake(topic: str, spec: str) -> str:
    style = quiz_set.style_in(spec)
    return f"Quiz me on {topic}" + (f", {quiz_set.STYLE_NAMES[style]}" if style else "")


_WORDY = {"term": "word", "gap": "word", "define": "explain", "about": "explain", "pair": "explain"}


_OPTION = lazy_compile(r"^(\d)\. (.+)$", re.M)


def _chosen(reply: str, last: str) -> str:
    """A choice given by its number ("2") read as that option's words, when the question was put as options."""
    found = re.fullmatch(r"\s*(?:option |number )?(\d)[.)]?\s*", reply)
    options = dict(_OPTION.findall(last)) if found and "Pick one" in last else {}
    return options.get(found.group(1), reply) if found else reply


def _finish(ctx: Ctx, topic: str, run: tuple, score: float, answered: int, *, lead: str = "") -> Reply:
    """The score line; a quiz with misses offers to retry them (L-chat-286).
    `run` is (round, retry places); a retry's score is not the quiz's, so the
    Library keeps the first run's."""
    missed = _missed(ctx, topic, run[0], [*ctx.history, {"question": ctx.asked or ctx.question, "answer": ""}])
    lines = [*([lead, ""] if lead else []), _score_line(ctx, topic, score, answered)]
    again = [f"Retry the {len(missed)} I missed"] if missed else []
    keep = [SAVE_CHIP] if answered and not run[1] else []
    if answered:
        #: What a yes does next, said where the score is (L-chat-301).
        lines += ["", f"Say yes to retry the {len(missed)} you missed." if missed else f"Say yes for another round on “{topic}”."]
    return Reply("\n".join(lines), asks=[*again, *keep, f"Quiz me on {topic}", f"Make flashcards from {topic}"],
                 study={"kind": "quiz", "name": topic, "score": _kept_score(score), "answered": answered} if answered and not run[1] else None)


def _score_line(ctx: Ctx, topic: str, score: float, answered: int) -> str:
    if not answered:
        return "Stopped before any answer, so no score."
    note = (_quiz_set(ctx, topic) or ("", [{}]))[1][0]
    pct = round(100 * score / answered)
    verdict = "Strong." if pct >= 85 else "Solid." if pct >= 60 else "Worth another go."
    named = _link(note) if composer_frame.note_title(note) == topic else f"**{topic}**"
    return f"Quiz finished on {named}: you got {_points(score)} of {answered} ({pct} percent). {verdict}"


def _missed(ctx: Ctx, topic: str, rounds: int, history: list[dict]) -> list[int]:
    """The places, in the round's whole deck, of the questions the latest run
    missed: those its last question's header names (`· missed questions 2, 4`)
    and that question itself, graded again from the reply after it. Nothing new
    is stored, and the page's last few turns are enough (L-chat-301: a replay
    from "question 1 of" found no start past four turns, so no retry)."""
    at = next((i for i in range(len(history) - 1, -1, -1) if _last_header(str(history[i].get("answer") or ""))), None)
    if at is None:
        return []
    answer = str(history[at]["answer"])
    head = _last_header(answer)
    spec = head.group("set") or ""
    deck = _deck(topic, ctx, int(head.group("total")), rounds, _retry_of(head), spec)[1]
    reply = " ".join(str(history[at + 1].get("question") or "").split()) if at + 1 < len(history) else ""
    card = next((c for c in deck if c.q == _asked_question(answer, head)), None)
    numbers = _numbers(head, "missed") + ([int(head.group("n"))] if card and _missed_last(reply, card, deck, spec, answer) else [])
    return _places(ctx, topic, rounds, [deck[k - 1] for k in numbers if 0 < k <= len(deck)], spec)


def _places(ctx: Ctx, topic: str, rounds: int, cards: list[study.Card], spec: str = "") -> list[int]:
    """Where `cards` sit in the round's whole deck, which a retry header names."""
    found = _quiz_set(ctx, topic)
    place = {c.q: i + 1 for i, c in enumerate(_set_cards(topic, found[1], MAX_QUIZ, rounds, spec) if found else [])}
    return sorted({place[c.q] for c in cards if c.q in place})


def _missed_last(reply: str, card: study.Card, deck: list[study.Card], spec: str, asked: str) -> bool:
    """Whether the reply after the run's last question missed it: a stop, a
    repeat or a hint is not an answer, so not a miss."""
    if not reply or _STOP.match(reply) or _AGAIN.match(reply) or _HINT.match(reply):
        return False
    #: Graded as the run graded it: a pick by its number or by true or false, else the words.
    verdict = _picked(reply, card, deck, spec) or study.grade(_chosen(reply, asked), card)
    return bool(_SKIP.match(reply)) or verdict not in ("right", "close")


_RETRY = lazy_compile(r"^(?:ok(?:ay)?[, ]+|please[, ]+)*(?:retry|redo|try again|go over|quiz me (?:again )?on|ask me)\b.*\b(?:missed|wrong)\b", re.I)
__all__ = ["_RETRY"]  # composer_study reads it


def _retry_quiz(ctx: Ctx) -> Reply:
    """"Retry the ones I missed" after a quiz's finish: those questions again,
    in the order the quiz asked them."""
    head = next((h for t in reversed(ctx.history) if (h := _last_header(str(t.get("answer") or ""))) is not None), None)
    if head is None:
        return Reply("There is no quiz in this chat to retry. Say “quiz me on” a topic to start one.")
    topic, rounds = head.group("topic"), int(head.group("round") or 1)
    spec = head.group("set") or ""
    missed = _missed(ctx, topic, rounds, ctx.history)
    note, deck = _deck(topic, ctx, MAX_QUIZ, rounds, missed, spec)
    if not missed or not deck:
        return Reply(f"You missed none in that quiz on **{topic}**, so there is nothing to retry.", asks=[f"Quiz me on {topic}"])
    opener = pick(ctx.seed, "quizretry", (
        f"The {len(deck)} you missed on **{topic}**, once more.",
        f"Back to the {len(deck)} that got away on **{topic}**.",
        f"Another go at the {len(deck)} you missed on **{topic}**.",
    ))
    return Reply(f"{opener}\n\n{_header(topic, 1, len(deck), 0, 0, rounds, missed, spec)}\n\n{_put(deck[0], deck, spec)}", asks=_chips(deck[0], deck, spec))


SAVE_CHIP = "Save this quiz"
_SAVE = lazy_compile(r"^(?:ok(?:ay)?[, ]+|please[, ]+|yes[, ]+)*(?:save|keep|store)\s+(?:(?:this|the|that|my)\s+quiz|them|these|it)(?:\s+please)?\W*$", re.I)
_SCORED = lazy_compile(r"you got (\d+(?:\.5)?) of (\d+)")


def saving(question: str, last_answer: str) -> bool:
    """"Save this quiz", said after a quiz's finish (L-chat-691)."""
    return "Quiz finished" in last_answer and bool(_SAVE.match(question.strip()))


def _save_quiz(ctx: Ctx) -> Reply:
    """The quiz just finished, kept in the Library as the person asked: its questions to retake and its score."""
    head = next((h for t in reversed(ctx.history) if (h := _last_header(str(t.get("answer") or ""))) is not None), None)
    if head is None:
        return Reply("There is no quiz in this chat to save. Say “quiz me on” a topic to start one.")
    topic, rounds = head.group("topic"), int(head.group("round") or 1)
    deck = _deck(topic, ctx, int(head.group("total")), rounds, _retry_of(head), head.group("set") or "")[1]
    if not deck:
        return Reply(f"Your notes changed since that quiz on **{topic}**, so there is nothing left to save.", asks=[f"Quiz me on {topic}"])
    scored = _SCORED.search(ctx.last_answer)
    record = _kept("quiz", topic, _retake(topic, head.group("set") or ""), deck, _quiz_notes(ctx, topic))
    if scored:
        record |= {"score": _kept_score(float(scored.group(1))), "answered": int(scored.group(2))}
    return Reply(f"Keeping the quiz on **{topic}**, {len(deck)} questions, to retake from the Library.", study=record)


# --- settings follow-ons (L-chat-702) -----------------------------------------------

_FLASH_LIST = lazy_compile(r"Save (?:these|them) as a note")
_DEFAULT_STYLES = "Mine are short answers, fill the gap and list questions."


def over(answer: str) -> bool:
    """Whether a quiz's last answer ended it: a score, or a stop before any answer."""
    return "Quiz finished" in answer or "Stopped before any answer" in answer


def _running_header(ctx: Ctx) -> re.Match | None:
    """The quiz header a settings change applies to: the question still showing, or the finished run's last."""
    if (head := _last_header(ctx.last_answer)) is not None and not over(ctx.last_answer):
        return head
    if over(ctx.last_answer):
        return next((h for t in reversed(ctx.history) if (h := _last_header(str(t.get("answer") or ""))) is not None), None)
    return None


def _count_of(change: quiz_set.Change, total: int) -> int | None:
    if change.count is not None:
        return change.count
    if change.more:
        return total + change.more
    return total + change.step if change.step else None


def settings(ctx: Ctx, match) -> Reply | None:  # noqa: ANN001  (composer_study.match, passed in: that module imports this one)
    """A settings change to the quiz running or just finished, or to the flashcards just shown; None when the message is not one."""
    change = quiz_set.parse(ctx.asked or ctx.question)
    if change is None:
        return None
    head = _running_header(ctx)
    if head is None:
        return _flash_settings(ctx, change, match)
    topic, total, spec = head.group("topic"), int(head.group("total")), head.group("set") or ""
    if change.style and not over(ctx.last_answer) and (place := _quiz_place(ctx, head)):
        return _restyled(place, quiz_set.merged(spec, change))
    if change.unsupported:
        return Reply(f"I do not write {change.unsupported} questions. {_DEFAULT_STYLES} Say “only fill the gap” or “harder” to change what you get.", asks=[f"Quiz me on {topic}"])
    if change.topic:
        if _quiz_set(ctx, change.topic) is None or change.topic.lower() == topic.lower():
            return None  # not a topic of the notes: it was an answer
        topic = change.topic
    count = _count_of(change, total)
    if count is not None:
        count = max(2, min(MAX_QUIZ, count))
    spec = quiz_set.merged(spec, change)
    lead = quiz_set.say(change, topic, count or total, spec)
    return _start_quiz(ctx, topic, count or total, spec, lead)


def _restyled(place: tuple, spec: str) -> Reply:
    """The question showing, put the new way; the score and the place in the run stay."""
    topic, n, total, score, done, (rounds, retry, missed, _old), _note, deck, card = place
    style = quiz_set.style_in(spec)
    lead = f"Switched to {quiz_set.STYLE_NAMES[style]}." if style else "Back to answering in your own words."
    head = _header(topic, n, total, score, done, rounds, retry, missed, spec)
    return Reply(f"{lead}\n\n{head}\n\n{_put(card, deck, spec)}", asks=_chips(card, deck, spec))


def _flash_settings(ctx: Ctx, change: quiz_set.Change, match) -> Reply | None:  # noqa: ANN001
    """The same changes after a flashcard list: the deck is rebuilt for the topic asked before it."""
    if not _FLASH_LIST.search(ctx.last_answer) or not ctx.history:
        return None
    found = match(str(ctx.history[-1].get("question") or ""))
    if not found or found[0] != "flash":
        return None
    topic = change.topic or found[1]
    if change.style not in ("", "plain"):  # cards have no choices to pick from: the same subject, as a quiz
        return _start_quiz(ctx, topic, None, quiz_set.merged("", change))
    if change.unsupported:
        return Reply(f"I do not write {change.unsupported} cards. {_DEFAULT_STYLES.replace('questions', 'cards')} Say “only fill the gap” to change what you get.")
    shown = re.search(r"(\d+) (?:flash)?cards", ctx.last_answer)
    base = int(shown.group(1)) if shown else 24
    count = _count_of(change, base)
    spec = quiz_set.merged("", change)
    made = _flashcards(ctx, topic, max(2, min(24, count or base)), spec)
    return Reply(f"{quiz_set.say(change, topic, max(2, min(24, count or base)), spec).replace('questions', 'cards')}\n\n{made.text}", offer=made.offer, asks=made.asks, study=made.study, cites=made.cites)
