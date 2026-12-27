"""The margin reader: a second reader in the editor, from your own notes
(WORLD_CLASS_PLAN 15, I2; 18, H8).

Every editor's AI writes *for* the person. This one reads *with* them,
against what they wrote before: given the paragraph under the caret, at most
three cards, each typed and each pinned to a sentence in another note:

- ``repeats``: the paragraph says again what a note already says;
- ``contradicts``: the same thing with a different number or a "not" (no
  model needed), or what the model judges a disagreement;
- ``answers``: the paragraph answers an unanswered question the night shift found
  (`DerivedFact` kind ``question``);
- ``date``: a time phrase in the paragraph, read by the same date reader
  that fills a note's dates, offered as a reminder;
- ``related``: a note about the same thing, when nothing sharper holds: two
  telling words in one of its sentences or its title (`_bearing`), or a
  meaning as close as a link asks for.

**Computed, never stored.** Nothing here writes: the cards are a reading,
and a link or a reminder is made only when the person presses its button,
through the routes that already make them.

**Quiet.** It is on by itself (L-ui-modernisation-8508), so a card has to earn
its place: "better than expected" in two notes is no subject in common, and a
note the paragraph already links is not news.

**Fast without a model.** The candidates come from the keyword index and,
when the embedding backend is up, the meaning matrix with each long note's
best paragraph (row 6's chunk vectors), so the answer is a few milliseconds
of lookups. `judge=True` with a model up adds one short call per candidate
(at most three), which the editor asks for as a second request after the
fast one has drawn, so a slow model never holds the margin empty.
"""

from __future__ import annotations

import logging
import math
import re
from datetime import datetime

from sqlalchemy import func, select, text as sql_text
from sqlalchemy.orm import Session

from tessellate.core import clock, first_line, text_memo
from tessellate.ai import facts, filing_noise, lexical_filing
from tessellate.ai import presets
from tessellate.ai.fence import FENCE_RULE, fence
from tessellate.core.listing import listed
from tessellate.core.database import DerivedFact, Entry
from tessellate.core.logbuffer import safe_value

logger = logging.getLogger("tessellate.ai.margin")

MAX_CARDS = 3
#: How many notes are read closely for one paragraph.
CANDIDATES = 6
#: A paragraph shorter than this has nothing to compare (a heading, "Yes.").
MIN_CHARS = 12
MAX_CHARS = 4000
#: Word overlap at or above which a sentence is the same sentence again.
REPEAT_AT = 0.7
#: How close in meaning a note must be to be shown for its meaning alone: the bar a deduced link has.
MEANING_AT = 0.55
#: Telling words of a paragraph looked up in the index, and the share of the notebook (or the count, in a small
#: one) past which a word finds everything and so says nothing.
MAX_WORDS = 32
COMMON_SHARE, COMMON_FLOOR = 0.15, 40

#: A note the paragraph names: `[[Soil test results]]`, `[[Soil test results|the test]]`.
_LINKED = re.compile(r"\[\[([^\[\]|#]+)")

#: The paragraph's vector, by text: the editor asks again for the same
#: paragraph whenever the caret comes back to it.
_VECTORS = text_memo.Rows(128)

JUDGE_SYSTEM = (
    "Two passages from the user's own notes. Say how the first relates to "
    "the second. Reply with one word, contradicts, repeats, answers or "
    "unrelated, then a dash and one short line saying why."
)
_JUDGED = {"contradicts", "repeats", "answers", "unrelated"}


#: Words for how a thing went or what somebody means to do: two notes can share any number of them and be about
#: nothing in common ("went better than expected").
_SAYING = frozenset(
    """
    able accept actually agree agreed almost already amount another anyone anything away back bad best better bit bother came certain certainly chance come
    coming decide decided different difficult easy enough expect expected everyone everybody everything far find found get getting
    glad gone great guess half happen happened hard hope hoped hoping instead know known leave left likely little lot maybe mostly
    move need needed needs never nice nobody nothing often people perhaps place plan possible possibly pretty probably quick quickly quite
    rather ready right seem seems set several since slow slowly somebody someone something soon stop stopped sure talk talked
    talking tell think thinking thought together told tried try trying usual usually wait waiting walk weather well went without
    won work worked working worse worst worth wrong
    """.split()
)
#: A first line of this many words or fewer names its note; a longer one is a remark.
NAME_WORDS = 7


def _vector(embeddings, text: str):  # noqa: ANN001, ANN202
    held = _VECTORS.get(text)
    return held if held is not None else _VECTORS.put(text, embeddings.embed_text(text))


def _alike(a: str, b: str) -> float:
    return facts._words_alike(facts._terms(a), facts._terms(b))


def _best_sentence(content: str, paragraph: str, span: tuple[int, int] | None = None) -> tuple[str, int, int, float]:
    """The sentence of `content` closest to `paragraph` by words, inside
    `span` when the meaning search named a paragraph."""
    lo, hi = span if span else (0, len(content))
    best = ("", lo, hi, 0.0)
    for text, start, end in facts.sentences(content):
        if start < lo or end > hi:
            continue
        score = _alike(paragraph, text)
        if score > best[3]:
            best = (text, start, end, score)
    if not best[0]:
        text = content[lo:hi].strip()
        best = (text[:300], lo, min(hi, lo + 300), _alike(paragraph, text))
    return best


def _telling(text: str) -> list[str]:
    words = [word for word in lexical_filing.tokens(text) if word not in _SAYING]
    return filing_noise.telling_shared(words, set(words))


def _names(content: str) -> set[str]:
    """The words a note is named by: its heading, or the first sentence of a first line that is the note itself, when
    that is short enough to be a name ("Tomato blight came in August."), not a remark in the middle of one."""
    head = first_line.of(content)
    said = next(iter(facts.sentences(head)), (head, 0, 0))[0]
    return set(lexical_filing.tokens(said)) if head.startswith("#") or len(said.split()) <= NAME_WORDS else set()


def _by_words(session: Session, words: list[str]) -> list[int]:
    """The notes that share the most, and the rarest, of `words`, best first. `keyword_search` ranks a whole
    paragraph by any word of it, so the note about its subject sat under ten that only shared "month"."""
    total = session.scalar(select(func.count(Entry.id))) or 0
    cap = max(COMMON_FLOOR, int(total * COMMON_SHARE))
    held: dict[int, float] = {}
    for word in words[:MAX_WORDS]:
        rows = session.execute(
            sql_text("SELECT rowid FROM entries_fts WHERE entries_fts MATCH :word LIMIT :n"), {"word": f'"{word}"', "n": cap + 1}
        ).scalars().all()
        if len(rows) <= cap:
            weight = 1 + math.log((total + 1) / (len(rows) + 1))
            for rowid in rows:
                held[rowid] = held.get(rowid, 0.0) + weight
    return sorted(held, key=lambda rowid: (-held[rowid], -rowid))[: CANDIDATES * 3]


def _bearing(words: list[str], content: str) -> tuple[list[str], tuple[str, int, int]] | None:
    """The words a note shares with the paragraph's, and the sentence that shows it, or None when it is not about the
    same thing: two telling words in one sentence (or in it and the title), or one that the title is about."""
    title = _names(content)
    named = filing_noise.telling_shared(words, title)
    best: tuple[int, int, str, int, int] | None = None
    for said, start, end in facts.sentences(content):
        heading = not content[:start].strip(" #\n")
        shared = filing_noise.telling_shared(words, set(lexical_filing.tokens(said)))
        #: The title is on the card already, so of two that say as much the one under it is quoted.
        if best is None or (len(shared), not heading) > best[:2]:
            best = (len(shared), not heading, said, start, end)
    if best is None:
        return None
    shared = filing_noise.telling_shared(words, title | set(lexical_filing.tokens(best[2])))
    if len(shared) < filing_noise.PAIR_WORDS and not named:
        return None
    return shared, best[2:]


def _said_alike(session: Session, paragraph: str, words: list[str], exclude: set[int]) -> dict[int, dict]:
    """The notes the paragraph's own words find: ranked by the search, and by its rare words."""
    from tessellate.search import search_manager

    found: dict[int, dict] = {}
    try:
        for entry in search_manager.keyword_search(session, paragraph, limit=CANDIDATES + len(exclude)):
            if entry.id not in exclude and not entry.is_private:
                found.setdefault(entry.id, {"score": 0.0, "span": None, "entry": entry})
    except Exception:  # noqa: BLE001  # a broken index must not break the editor
        logger.debug("margin: keyword search failed", exc_info=True)
    try:
        near = [rowid for rowid in _by_words(session, words) if rowid not in found and rowid not in exclude]
        live = (Entry.is_deleted.is_(False), Entry.is_private.is_(False), Entry.is_board.is_(False))
        for entry in session.scalars(select(Entry).where(*live, Entry.id.in_(near))):
            found[entry.id] = {"score": 0.0, "span": None, "entry": entry}
    except Exception:  # noqa: BLE001
        logger.debug("margin: word index failed", exc_info=True)
    return found


def _add_meaning(session: Session, paragraph: str, found: dict[int, dict], exclude: set[int], embeddings) -> None:  # noqa: ANN001
    """The notes close in meaning, and how close every note in `found` is."""
    from tessellate.search import chunks, engine, search_manager

    vector = _vector(embeddings, paragraph)
    if vector is None:
        return
    backend = embeddings.backend_id()
    for entry, score in search_manager.semantic_search(session, paragraph, embeddings, limit=CANDIDATES) or []:
        if entry.id in exclude or entry.is_private:
            continue
        row = found.setdefault(entry.id, {"score": 0.0, "span": None, "entry": entry})
        row["score"] = max(row["score"], float(score))
    matrix = engine.current_matrix(session, backend)
    for entry_id, best in chunks.best_paragraphs(session, vector, backend, matrix, only=set(found)).items():
        found[entry_id]["span"] = (best.start, best.end)
        found[entry_id]["score"] = max(found[entry_id]["score"], best.score)


def _candidates(session: Session, paragraph: str, words: list[str], exclude: set[int], embeddings) -> dict[int, dict]:  # noqa: ANN001
    """`{entry_id: {"score", "span"}}` from words and, when it is up, meaning."""
    found = _said_alike(session, paragraph, words, exclude)
    if embeddings is not None and getattr(embeddings, "is_ready", lambda: False)():
        try:
            _add_meaning(session, paragraph, found, exclude, embeddings)
        except Exception:  # noqa: BLE001  # meaning refines the margin, never fails it
            logger.debug("margin: meaning search failed", exc_info=True)
    return found


def _open_questions(session: Session, exclude: set[int]) -> list[DerivedFact]:
    rows = session.scalars(
        facts._visible(select(DerivedFact).where(DerivedFact.kind == "question")).limit(500)
    ).all()
    return [row for row in rows if row.entry_id not in exclude]


def _date_card(paragraph: str, now: datetime) -> dict | None:
    from tessellate.entry import timewords

    try:
        mentions = timewords.find(paragraph, now)
    except Exception:  # noqa: BLE001
        logger.debug("_date_card: fell back", exc_info=True)
        return None
    #: "Last year" is a date with nothing left to be reminded of.
    ahead = ((one, one.at if isinstance(one.at, datetime) else datetime(one.at.year, one.at.month, one.at.day, 9)) for one in mentions)
    mention, at = next(((one, at) for one, at in ahead if at.replace(tzinfo=None) > now.replace(tzinfo=None)), (None, None))
    if mention is None:
        return None
    return {
        "kind": "date",
        "text": f"A date: {mention.phrase}. Make a reminder?",
        "when": at.isoformat(timespec="minutes"),
        "phrase": mention.phrase,
        "confidence": 0.6,
        "reason": "A time phrase in this paragraph.",
    }


def _judge(provider, model: str, paragraph: str, source: str) -> tuple[str, str] | None:  # noqa: ANN001
    try:
        reply = provider.chat(model, [
            {"role": "system", "content": f"{JUDGE_SYSTEM} {FENCE_RULE}"},
            {"role": "user", "content": f"First: {fence('paragraph', paragraph[:1200])}\n\nSecond: {fence('note', source[:600])}"},
        ], mode=presets.BACKGROUND_MODE)
    except Exception as exc:  # noqa: BLE001  # a model that fails leaves the local reading
        logger.info("margin: the model could not judge (%s)", safe_value(str(exc), 160))
        return None
    text = (reply.get("content") or "").strip()
    word = re.split(r"[\s\-:,.]+", text.lower(), maxsplit=1)[0] if text else ""
    if word not in _JUDGED:
        return None
    reason = text.split("-", 1)[1].strip() if "-" in text else ""
    return word, reason[:200]


def _candidate_card(entry_id_: int, row: dict, paragraph: str, telling: list[str]) -> dict | None:
    """The card one earlier note earns against the paragraph, or None."""
    entry: Entry = row["entry"]
    content = entry.content or ""
    sentence, start, end, words = _best_sentence(content, paragraph, row["span"])
    if not sentence:
        return None
    title = first_line.unmarked(content)[:80]
    base = {
        "source_entry_id": entry_id_,
        "source_title": title,
        "source_span": [start, end],
        "source_text": sentence[:300],
    }
    disagreement = None
    for mine, _s, _e in facts.sentences(paragraph) or [(paragraph, 0, len(paragraph))]:
        disagreement = facts._local_disagreement(mine, sentence)
        if disagreement:
            break
    if disagreement:
        return {**base, "kind": "contradicts", "confidence": 0.75, "reason": disagreement,
                "text": f"You wrote something different: “{sentence[:160]}”"}
    if words >= REPEAT_AT or _alike(paragraph, content) >= REPEAT_AT:
        return {**base, "kind": "repeats", "confidence": round(max(words, 0.7), 2),
                "reason": "Most of the same words.", "text": f"This repeats your note “{title}”"}
    bearing = _bearing(telling, content)
    if bearing is None and row["score"] < MEANING_AT:
        return None
    reason = "Close in meaning."
    if bearing:
        shared, (sentence, start, end) = bearing
        reason = f"Both mention {listed([filing_noise.said_as(word, paragraph) for word in shared[:3]])}."
    return {**base, "source_span": [start, end], "source_text": sentence[:300], "kind": "related",
            "confidence": round(min(0.55, max(row["score"], 0.1 * len(bearing[0]) if bearing else 0)), 2),
            "reason": reason, "text": f"Related: “{sentence[:160]}”"}


def _answer_cards(session: Session, skip: set[int], paragraph: str) -> list[dict]:
    return [{
        "kind": "answers",
        "source_entry_id": question.entry_id,
        "source_span": [question.span_start, question.span_end],
        "source_text": question.text[:300],
        "fact_id": question.id,
        "confidence": 0.65,
        "reason": "Holds most of what the question asks about.",
        "text": f"Answers your open question: “{question.text[:160]}”",
    } for question in _open_questions(session, skip) if facts._local_answer(question.text, paragraph)]


def _judge_cards(cards: list[dict], provider, model: str, paragraph: str) -> None:  # noqa: ANN001
    """The model's verdict on the related and repeating cards, written onto them."""
    for card in [c for c in cards if c["kind"] in ("related", "repeats")][:MAX_CARDS]:
        verdict = _judge(provider, model, paragraph, card["source_text"])
        if verdict is None:
            continue
        kind, reason = verdict
        card["judged_by"] = model
        if kind == "unrelated":
            card["kind"] = "dropped"
            continue
        card["kind"] = kind
        card["confidence"] = max(card["confidence"], 0.7)
        if reason:
            card["reason"] = reason
        if kind == "contradicts":
            card["text"] = f"You wrote something different: “{card['source_text'][:160]}”"
        elif kind == "answers":
            card["text"] = f"This answers something in “{card['source_title']}”"


def _best_cards(cards: list[dict]) -> list[dict]:
    """At most `MAX_CARDS`, strongest first, one per note and one per sentence."""
    order = {"contradicts": 0, "answers": 1, "repeats": 2, "date": 3, "related": 4}
    out: list[dict] = []
    seen: set[int] = set()
    #: The same sentence in two notes (a note pasted twice, an import of what
    #: was already here) is one card, not three: measured in the sweep, three
    #: identical Differs cards filled the margin and said one thing.
    said: set[tuple[str, str]] = set()
    for card in sorted(
        (c for c in cards if c["kind"] in order),
        key=lambda c: (-c["confidence"], order[c["kind"]]),
    ):
        source = card.get("source_entry_id")
        words = (card["kind"], " ".join(str(card.get("source_text", card["text"])).lower().split()))
        if (source is not None and source in seen) or words in said:
            continue
        said.add(words)
        if source is not None:
            seen.add(source)
        out.append(card)
        if len(out) == MAX_CARDS:
            break
    return out


def read(
    session: Session,
    paragraph: str,
    *,
    entry_id: int | None = None,
    exclude: list[int] | None = None,
    embeddings=None,  # noqa: ANN001
    provider=None,  # noqa: ANN001
    model: str = "",
    now: datetime | None = None,
) -> dict:
    """At most `MAX_CARDS` cards for one paragraph; see the module docstring."""
    paragraph = (paragraph or "").strip()[:MAX_CHARS]
    if len(paragraph) < MIN_CHARS:
        return {"cards": [], "judged": False}
    skip = set(exclude or ())
    if entry_id:
        skip.add(int(entry_id))
    telling = _telling(paragraph)
    linked = {name.strip().lower() for name in _LINKED.findall(paragraph)}
    cards = [
        card
        for entry_id_, row in _candidates(session, paragraph, telling, skip, embeddings).items()
        if first_line.unmarked(row["entry"].content).lower() not in linked and (card := _candidate_card(entry_id_, row, paragraph, telling))
    ]
    cards.extend(_answer_cards(session, skip, paragraph))
    dated = _date_card(paragraph, now or clock.wall())
    if dated:
        cards.append(dated)

    judged = provider is not None and bool(model)
    if judged:
        _judge_cards(cards, provider, model, paragraph)
    return {"cards": _best_cards(cards), "judged": judged}
