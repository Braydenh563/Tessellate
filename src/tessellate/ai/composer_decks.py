"""Quiz and flashcard decks with no model (split from composer_study, L624).

The state of a run rides in the dialogue (decision 77): see composer_study's
docstring for the quiz header it writes and reads, and composer_cards for the
flashcard run. `_flashcards` is the deck builder composer_cards steps through.
"""

from __future__ import annotations

import re
from itertools import zip_longest

from tessellate.ai import composer_compose as compose
from tessellate.ai import composer_frame, study, composer_study_settings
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
    pick,
    too_thin,
    topic_notes,
)
from tessellate.core.lazyre import lazy_compile


def _kept(kind: str, name: str, retake: str, deck: list[study.Card]) -> dict:
    """The Library's record of a quiz or deck made this turn (L-chat-285)."""
    return {"kind": kind, "name": name, "retake": retake.strip(), "cards": [(c.q, c.a) for c in deck]}


def deck_text(note: dict, deck: list[study.Card]) -> str:
    return deck_text_titled(composer_frame.note_title(note), deck)


def deck_text_titled(title: str, deck: list[study.Card]) -> str:
    out = [f"# Flashcards: {title}", ""]
    for card in deck:
        out += [f"**Q:** {card.q}", f"**A:** {card.a}", ""]
    return "\n".join(out).rstrip() + "\n"


def _pooled_deck(topic: str, group: list[dict]) -> list[study.Card]:
    """A few of the best cards from each note of a category, interleaved so
    no one note fills the deck."""
    decks = []
    facts = study.pool_needs_facts([str(n.get("content") or "") for n in group])
    for note in group:
        cards = [c for c in study.cards(str(note.get("content") or ""), facts=facts) if c.kind != "pair"] or study.cards(str(note.get("content") or ""), facts=facts)
        decks.append(study.ordered(cards, composer_frame.note_title(note), limit=6))
    out: list[study.Card] = []
    for row in zip_longest(*decks):
        out += [c for c in row if c is not None]
    return out[:24]


def _tuned(deck: list[study.Card], name: str, settings: composer_study_settings.Settings, *, mixed: bool = False) -> list[study.Card]:
    """A deck as the settings ask for it: the kind kept, then the order and length (L-chat-702); with none said, the default deck."""
    deck = composer_study_settings.apply(deck, settings)
    limit = settings.count or 24
    if settings.order == "note":
        return deck[:limit]
    if settings.more or settings.order or settings.count or settings.level or settings.only:
        return study.ordered(deck, composer_study_settings.key(name, settings), limit=limit)
    return deck if mixed else study.ordered(deck, name, limit=24)


def _led(lines: list[str], whole: list[study.Card], settings: composer_study_settings.Settings) -> list[str]:
    """`lines` with the line for a setting the notes could not meet first."""
    said = composer_study_settings.lead(whole, settings)
    return [said, "", *lines] if said else lines


def _category_flashcards(ctx: Ctx, topic: str, group: list[dict]) -> Reply | None:
    settings = _settings(ctx)
    deck = _tuned(_pooled_deck(topic, group), topic, settings, mixed=True)
    if len(deck) < 2:
        return None
    name = str(group[0].get("category") or topic)
    label = "Save these as a note"
    shown = deck[:CARDS_SHOWN]
    sources = "; ".join(_link(n) for n in group[:4])
    lines = [pick(ctx.seed, "catflash", (
        f"I made {len(deck)} flashcards from your {name} notes ({len(group)} of them). The first {len(shown)}:",
        f"{len(deck)} cards across {len(group)} {name} notes, each in its note's own words. A few to start:",
        f"Here are {len(deck)} flashcards from {name}, a few from every note. The first {len(shown)}:",
    )), ""]
    for card in shown:
        lines += [f"**Q:** {card.q}", f"**A:** {card.a}", ""]
    lines += [f"From: {sources}.", "", label]
    return Reply("\n".join(_led(lines, _pooled_deck(topic, group), settings)), offer={"kind": "note", "label": label, "text": deck_text_titled(name, deck), "items": []},
                 asks=[f"Study flashcards from {topic}", f"Quiz me on {composer_frame.note_title(group[0])}", *composer_study_settings.row(settings)],
                 study=_kept("deck", f"{name} notes", f"Study flashcards from {topic}", deck), cites=_sources(group))


_SUBJECT_WORDS = re.compile(r"^(?:my|the|all)\s+|\s+notes?$")


def _mixed_flashcards(ctx: Ctx) -> Reply | str:
    """"make flashcards from your notes": a pooled deck, or the one askable note's title to carry on with (L-chat-686)."""
    mixed = askable(ctx)
    if not mixed:
        return _nothing_askable(ctx, "make flashcards from")
    if len(mixed) >= 2 and (pooled := _category_flashcards(ctx, "your notes", mixed)):
        return pooled
    return composer_frame.note_title(mixed[0])


def _flashcards(ctx: Ctx, topic: str) -> Reply:
    if MIX.match(_FILLER.sub(" ", topic or "").strip(" ,")):
        got = _mixed_flashcards(ctx)
        if isinstance(got, Reply):
            return got
        topic = got
    if _bare(ctx, topic):
        return _which_source(ctx, "make flashcards from", "Make flashcards from")
    group = category_notes(topic, ctx)
    if len(group) >= 2:
        pooled = _category_flashcards(ctx, topic, group)
        if pooled:
            return pooled
    notes, reply = _target(ctx, topic, "Make flashcards from", "make flashcards from", strict=False)
    if not notes:
        return reply or _which_note(ctx, "make flashcards from", "Make flashcards from")
    return _note_flashcards(ctx, topic, notes[0])


def _note_flashcards(ctx: Ctx, topic: str, note: dict) -> Reply:
    deck = [c for c in study.cards(str(note.get("content") or ""), facts=True) if c.kind != "pair"] or study.cards(str(note.get("content") or ""), facts=True)
    if not deck:
        return too_thin(ctx, _link(note), [note], "make flashcards from", "Make flashcards from")
    settings = _settings(ctx)
    whole = deck
    deck = _tuned(deck, composer_frame.note_title(note), settings)
    label = "Save these as a note"
    shown = deck[:CARDS_SHOWN]
    lines = [pick(ctx.seed, "flashhead", (
        f"I made {len(deck)} flashcards from {_link(note)}. The first {len(shown)}:",
        f"{len(deck)} flashcards from {_link(note)}, straight from its own words. The first {len(shown)}:",
        f"Here are {len(deck)} cards from {_link(note)}. A few to start:",
    )), ""]
    for card in shown:
        lines += [f"**Q:** {card.q}", f"**A:** {card.a}", ""]
    lines += ["Save them as a note and I can quiz you from them any time.", "", label]
    return Reply("\n".join(_led(lines, whole, settings)), offer={"kind": "note", "label": label, "text": deck_text(note, deck), "items": []},
                 asks=[f"Study flashcards from {topic}", f"Quiz me on {composer_frame.note_title(note)}", *composer_study_settings.row(settings)],
                 study=_kept("deck", composer_frame.note_title(note), f"Study flashcards from {topic}", deck), cites=_sources([note]))



# --- the quiz ----------------------------------------------------------------------

_HEADER = lazy_compile(r"\*\*Quiz on (?P<topic>.+?)\*\* · question (?P<n>\d+) of (?P<total>\d+)(?: · score (?P<score>\d+) of (?P<done>\d+))?(?: · missed questions? (?P<missed>\d+(?:, \d+)*))?(?: · retry (?P<retry>\d+(?:, \d+)*))?(?: · round (?P<round>\d+))?")


def _header(topic: str, n: int, total: int, score: int, done: int, rounds: int, retry: list[int] | None = None, missed: list[int] | None = None) -> str:
    """The quiz's state line; `retry` names the missed questions a retry asks, by their place in the round's deck;
    `missed` the questions this run got wrong so far, by number (L-chat-301: the page sends only the last few
    turns, so a finish cannot replay the run from its start)."""
    return (f"**Quiz on {topic}** · question {n} of {total}" + (f" · score {score} of {done}" if done else "")
            + (f" · missed question{'s' if len(missed) > 1 else ''} {', '.join(map(str, missed))}" if missed else "")
            + (f" · retry {', '.join(map(str, retry))}" if retry else "") + (f" · round {rounds}" if rounds > 1 else ""))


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


def _settings(ctx: Ctx) -> composer_study_settings.Settings:
    """What the dialogue has said about the run's kind, difficulty and order (L-chat-702)."""
    return composer_study_settings.of(ctx.history, ctx.asked or ctx.question)


def _set_cards(name: str, notes: list[dict], total: int, rounds: int, settings: composer_study_settings.Settings | None = None) -> list[study.Card]:
    settings = settings or composer_study_settings.Settings()
    key = name if rounds <= 1 else f"{name}#{rounds}"
    key = composer_study_settings.key(key, settings)
    cards = _pooled_deck(name, notes) if len(notes) > 1 else study.cards(str(notes[0].get("content") or ""), facts=True)
    cards = composer_study_settings.apply(cards, settings)
    return cards[:total] if settings.order == "note" else study.ordered(cards, key, limit=total)


def _where(name: str, notes: list[dict]) -> str:
    """How a reply names a quiz's source: the note's link, or the group by
    name with its first notes linked."""
    if len(notes) == 1:
        return _link(notes[0])
    return f"**{name}** ({', '.join(_link(n) for n in notes[:3])}{', and more' if len(notes) > 3 else ''})"


def _deck(topic: str, ctx: Ctx, total: int, rounds: int = 1, retry: list[int] | None = None) -> tuple[dict | None, list[study.Card]]:
    """The quiz's note and deck: the round's first `total` cards, or for a
    retry the cards at its places in the round's whole deck (a stable order,
    so a place names the same card on every turn)."""
    found = _quiz_set(ctx, topic)
    if not found:
        return None, []
    settings = _settings(ctx)
    if not retry:
        return found[1][0], _set_cards(topic, found[1], total, rounds, settings)
    whole = _set_cards(topic, found[1], MAX_QUIZ, rounds, settings)
    return found[1][0], [whole[i - 1] for i in retry if 0 < i <= len(whole)]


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


def _length_open(count: int | None, rounds: int, whole: list[study.Card]) -> bool:
    """Whether a first round with no count said has notes enough to fill the longest quiz."""
    return count is None and rounds == 1 and len(whole) >= MAX_QUIZ


def _all_cards(name: str, notes: list[dict]) -> list[study.Card]:
    return study.cards(str(notes[0].get("content") or ""), facts=True) if len(notes) == 1 else _pooled_deck(name, notes)


def _start_quiz(ctx: Ctx, topic: str, count: int | None) -> Reply:
    found, reply = _quiz_note(ctx, topic)
    if found is None:
        return reply
    name, notes = found
    total = max(1, min(MAX_QUIZ, count or QUIZ_LENGTH))
    rounds = 1 + sum(1 for t in ctx.history if f"**Quiz on {name}**" in str(t.get("answer") or "") and "question 1 of" in str(t.get("answer") or ""))
    settings = _settings(ctx)
    whole = _set_cards(name, notes, MAX_QUIZ, rounds, settings)
    #: Notes that could fill the longest quiz leave the length a real choice, so it is asked once, never guessed (L-chat-701).
    if _length_open(count, rounds, whole):
        return _ask_count(name, len(whole))
    deck = _set_cards(name, notes, total, rounds, settings)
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
    tip = "_Answer in your own words. Say “hint”, “skip” or “stop” at any time._"
    #: Fewer well-formed questions than asked for is said first, never padded from another note (L-chat-696, 697).
    if count and len(deck) < total:
        own = name if name.startswith("your ") else f"your {name}"
        opener = f"{own[0].upper()}{own[1:]} hold {len(deck)} good questions, not {total}; here they are.\n\n{opener}"
    opener = "\n".join(_led([opener], _all_cards(name, notes), settings))
    #: Nothing is written at the start: the finish offers "Save this quiz" (L-chat-691).
    return Reply(f"{opener}\n\n{_header(name, 1, len(deck), 0, 0, rounds)}\n\n{deck[0].q}\n\n{tip}", asks=QUIZ_CHIPS, cites=_sources(notes))


_COUNT_ASK = lazy_compile(r"How many questions on \*\*(?P<name>.+?)\*\*\?")
_COUNT_SAID = lazy_compile(r"^(?:make it |do |let'?s do |just |about )?(?:(?P<n>\d{1,2})(?:\s+questions?)?|(?P<all>all(?: of (?:them|it))?|everything|the lot|as many as (?:you can|there are)))\W*$", re.I)


def _ask_count(name: str, held: int) -> Reply:
    """The one question a quiz over many notes needs answered: how long (L-chat-701). The chips say the whole ask, so a tap is a typed ask."""
    sizes = [n for n in (QUIZ_LENGTH, 10) if n < held] + [held]
    return Reply(f"How many questions on **{name}**? Your notes hold {held}. Pick a number or type one.",
                 asks=[f"Quiz me on {name} with {n} questions" for n in sizes])


def count_reply(ctx: Ctx) -> Reply | None:
    """A typed number after the count question: the quiz, that long."""
    asked = _COUNT_ASK.search(ctx.last_answer or "")
    said = _COUNT_SAID.match(" ".join((ctx.asked or ctx.question or "").split()))
    if not asked or not said:
        return None
    return _start_quiz(ctx, asked["name"], int(said["n"]) if said["n"] else MAX_QUIZ)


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
    score, done, rounds = int(header.group("score") or 0), int(header.group("done") or 0), int(header.group("round") or 1)
    retry = _retry_of(header)
    note, deck = _deck(topic, ctx, total, rounds, retry)
    asked = _asked_question(ctx.last_answer, header)
    index = next((i for i, c in enumerate(deck) if c.q == asked), None)
    if note is None or index is None:
        return None
    return topic, n, total, score, done, (rounds, retry, _numbers(header, "missed")), note, deck, deck[index]


def _retry_of(header: re.Match) -> list[int] | None:
    return _numbers(header, "retry") or None


def _numbers(header: re.Match, group: str) -> list[int]:
    return [int(x) for x in header.group(group).split(", ")] if header.group(group) else []


def _quiz_command(ctx: Ctx, reply: str, place: tuple) -> Reply | None:
    topic, n, total, score, done, (rounds, retry, missed), note, deck, card = place
    head = _header(topic, n, total, score, done, rounds, retry, missed)
    #: The chips stay under a repeat or a hint too: they lost them (L-chat-301).
    if _AGAIN.match(reply):
        return Reply(f"{head}\n\n{card.q}", asks=QUIZ_CHIPS)
    if _HINT.match(reply):
        return Reply(f"Hint: {study.hint(card)}\n\n{head}\n\n{card.q}", asks=QUIZ_CHIPS)
    if _STOP.match(reply):
        return _finish(ctx, topic, (rounds, retry), score, done)
    return None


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


def _grade(ctx: Ctx, reply: str, card: study.Card) -> tuple[str, str]:
    """The verdict on an answer (or a skip) and the composed line saying it."""
    verdict = "skip" if _SKIP.match(reply) else study.grade(reply, card)
    said = compose.frame(f"quiz_{verdict}", ctx.mood, **({"a": card.a} if verdict != "right" else {}))
    #: A gap answer is shown in its sentence, whole (L-chat-689).
    sentence = study.whole(card) if verdict in ("close", "wrong", "skip") else ""
    return verdict, f"{said} In full: {sentence}" if sentence else said


def _continue_quiz(ctx: Ctx) -> Reply | None:
    header = _last_header(ctx.last_answer)
    reply = " ".join((ctx.asked or ctx.question).split())
    if header is None or not ctx.history or not reply:
        return None
    if reply.endswith("?") and len(reply.split()) >= 4 and not _AGAIN.match(reply):
        return None
    place = _quiz_place(ctx, header)
    if place is not None and _off_topic(reply, place[-1]):
        return None  # not an answer: the quiz ends and the older readers take the message
    if place is None:
        return Reply(pick(ctx.seed, "changed", (
            "Your notes changed since that question, so I have lost my place. Ask me to quiz you again and I will start fresh.",
            "I can no longer find that question in your notes, they have changed. Say “quiz me” to start over.",
        )))
    command = _quiz_command(ctx, reply, place)
    if command:
        return command
    topic, n, total, score, done, (rounds, retry, missed), note, deck, card = place
    verdict, feedback = _grade(ctx, reply, card)
    score += 1 if verdict in ("right", "close") else 0
    missed = missed + ([] if verdict in ("right", "close") else [n])
    done += 1
    if n >= len(deck):
        return _finish(ctx, topic, (rounds, retry), score, done, lead=feedback)
    return Reply(f"{feedback}\n\n{_header(topic, n + 1, total, score, done, rounds, retry, missed)}\n\n{deck[n].q}", asks=QUIZ_CHIPS)


def _finish(ctx: Ctx, topic: str, run: tuple, score: int, answered: int, *, lead: str = "") -> Reply:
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
    return Reply("\n".join(lines), asks=[*again, *keep, f"Quiz me on {topic}", f"Make flashcards from {topic}", *composer_study_settings.row(_settings(ctx))],
                 study={"kind": "quiz", "name": topic, "score": score, "answered": answered} if answered and not run[1] else None)


def _score_line(ctx: Ctx, topic: str, score: int, answered: int) -> str:
    if not answered:
        return "Stopped before any answer, so no score."
    note = (_quiz_set(ctx, topic) or ("", [{}]))[1][0]
    pct = round(100 * score / answered)
    verdict = "Strong." if pct >= 85 else "Solid." if pct >= 60 else "Worth another go."
    named = _link(note) if composer_frame.note_title(note) == topic else f"**{topic}**"
    return f"Quiz finished on {named}: you got {score} of {answered} ({pct} percent). {verdict}"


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
    deck = _deck(topic, ctx, int(head.group("total")), rounds, _retry_of(head))[1]
    reply = " ".join(str(history[at + 1].get("question") or "").split()) if at + 1 < len(history) else ""
    card = next((c for c in deck if c.q == _asked_question(answer, head)), None)
    numbers = _numbers(head, "missed") + ([int(head.group("n"))] if card and _missed_last(reply, card) else [])
    return _places(ctx, topic, rounds, [deck[k - 1] for k in numbers if 0 < k <= len(deck)])


def _places(ctx: Ctx, topic: str, rounds: int, cards: list[study.Card]) -> list[int]:
    """Where `cards` sit in the round's whole deck, which a retry header names."""
    found = _quiz_set(ctx, topic)
    place = {c.q: i + 1 for i, c in enumerate(_set_cards(topic, found[1], MAX_QUIZ, rounds, _settings(ctx)) if found else [])}
    return sorted({place[c.q] for c in cards if c.q in place})


def _missed_last(reply: str, card: study.Card) -> bool:
    """Whether the reply after the run's last question missed it: a stop, a
    repeat or a hint is not an answer, so not a miss."""
    if not reply or _STOP.match(reply) or _AGAIN.match(reply) or _HINT.match(reply):
        return False
    return bool(_SKIP.match(reply)) or study.grade(reply, card) not in ("right", "close")


_RETRY = lazy_compile(r"^(?:ok(?:ay)?[, ]+|please[, ]+)*(?:retry|redo|try again|go over|quiz me (?:again )?on|ask me)\b.*\b(?:missed|wrong)\b", re.I)
__all__ = ["_RETRY"]  # composer_study reads it


def _retry_quiz(ctx: Ctx) -> Reply:
    """"Retry the ones I missed" after a quiz's finish: those questions again,
    in the order the quiz asked them."""
    head = next((h for t in reversed(ctx.history) if (h := _last_header(str(t.get("answer") or ""))) is not None), None)
    if head is None:
        return Reply("There is no quiz in this chat to retry. Say “quiz me on” a topic to start one.")
    topic, rounds = head.group("topic"), int(head.group("round") or 1)
    missed = _missed(ctx, topic, rounds, ctx.history)
    note, deck = _deck(topic, ctx, MAX_QUIZ, rounds, missed)
    if not missed or not deck:
        return Reply(f"You missed none in that quiz on **{topic}**, so there is nothing to retry.", asks=[f"Quiz me on {topic}"])
    opener = pick(ctx.seed, "quizretry", (
        f"The {len(deck)} you missed on **{topic}**, once more.",
        f"Back to the {len(deck)} that got away on **{topic}**.",
        f"Another go at the {len(deck)} you missed on **{topic}**.",
    ))
    return Reply(f"{opener}\n\n{_header(topic, 1, len(deck), 0, 0, rounds, missed)}\n\n{deck[0].q}", asks=QUIZ_CHIPS)


SAVE_CHIP = "Save this quiz"
_SAVE = lazy_compile(r"^(?:ok(?:ay)?[, ]+|please[, ]+|yes[, ]+)*(?:save|keep|store)\s+(?:this|the|that|my)\s+quiz\W*$", re.I)
_SCORED = lazy_compile(r"you got (\d+) of (\d+)")


def saving(question: str, last_answer: str) -> bool:
    """"Save this quiz", said after a quiz's finish (L-chat-691)."""
    return "Quiz finished" in last_answer and bool(_SAVE.match(question.strip()))


def _save_quiz(ctx: Ctx) -> Reply:
    """The quiz just finished, kept in the Library as the person asked: its questions to retake and its score."""
    head = next((h for t in reversed(ctx.history) if (h := _last_header(str(t.get("answer") or ""))) is not None), None)
    if head is None:
        return Reply("There is no quiz in this chat to save. Say “quiz me on” a topic to start one.")
    topic, rounds = head.group("topic"), int(head.group("round") or 1)
    deck = _deck(topic, ctx, int(head.group("total")), rounds, _retry_of(head))[1]
    if not deck:
        return Reply(f"Your notes changed since that quiz on **{topic}**, so there is nothing left to save.", asks=[f"Quiz me on {topic}"])
    scored = _SCORED.search(ctx.last_answer)
    record = {**_kept("quiz", topic, f"Quiz me on {topic}", deck), **({"score": int(scored.group(1)), "answered": int(scored.group(2))} if scored else {})}
    return Reply(f"Keeping the quiz on **{topic}**, {len(deck)} questions, to retake from the Library.", study=record)
