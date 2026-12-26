"""A one-fact question a note half answers (L-chat-1906).

"when is tom's birthday" over a note that holds "birthday" (Mum's) while others hold "tom": each word is
met somewhere and the lead answers about someone else. A fact is asked of one subject, so the note that
leads must hold every word asked (two or three of them), else the notebook has not said it. Read by the
composer's empty path and by the digest, which answers before the composer does.
"""

from __future__ import annotations

import re

from tessellate.ai.composer_answer import _Answer
from tessellate.ai.composer_ask import _holds, _stem, user_today
from tessellate.ai.composer_read import NoteView
from tessellate.ai.composer_intent import _ACT_VERBS, _RECALL_VERBS
from tessellate.ai.composer_unfound import _is_unfound, _seen, topic_word
from tessellate.core.lazyre import lazy_compile


def _act_verb(word: str) -> bool:
    """An act's verb in any ending: "added", "removing", "pinned"."""
    word = word.lower()
    bases = {word} | {word[: -len(end)] for end in ("ed", "d", "ing", "s", "es") if word.endswith(end)}
    bases |= {b[:-1] for b in bases if len(b) > 2 and b[-1] == b[-2]} | {b + "e" for b in bases}
    return bool(bases & _ACT_VERBS.keys())


def _says(stem: str, term: str, words: set[str]) -> bool:
    """The word as the person wrote it, in any ending ("agreed" for "agree"), not by a synonym."""
    return stem in words or _seen(term, words)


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


#: The asks one note's sentence answers: a fact, not a list or a reason.
_ONE_FACT = frozenset({"when", "where", "who", "count", "status"})
#: The digest's own kinds for the same asks, and only for a possessive subject ("tom's birthday"): a verb the note
#: words differently ("when does uni start") is not a gap, and the digest cannot tell them apart.
_DIGEST_KINDS = frozenset({"when", "where", "who", "count", "amount"})
_POSSESSIVE = lazy_compile(r"\b(?!(?:when|what|who|where|how|why|which|it|that|there|here|he|she|let|whens|whats)['\u2019]s\b)\w+['\u2019]s\b", re.I)
#: How a thing is asked for, not a thing the notes must hold ("my next dentist appointment").
_STATUS_WORDS = frozenset("latest newest update updates news status next last first previous upcoming current new old recent final".split())


def lead_gap(out: _Answer, question: str, shape: str, terms: list[str], views: list[NoteView], chosen: list) -> list[str]:
    """The span of the question the lead's own note does not say, as typed, or nothing.
    Words a quoted sentence stands in for (`_is_unfound`) are not missing."""
    if shape not in _ONE_FACT or not chosen:
        return []
    lead = next((v for v in views if v.id == chosen[0].note_id), None)
    quoted = [s for s in chosen if s.note_id == chosen[0].note_id]
    return note_gap(out, question, terms, views, lead, {w for s in quoted for w in s.words}, " ".join(s.text for s in quoted))


def held(kind: str, question: str, views: list[NoteView], members: list) -> list:
    """The digest's `members`, or none when its defining note lacks a word asked of its possessive subject."""
    if kind not in _DIGEST_KINDS or not members or not _POSSESSIVE.search(question):
        return members
    out = _Answer({}, user_today())
    out.question = question
    return [] if note_gap(out, question, [], views, members[0], set(), "") else members


def _asked(question: str, terms: list[str]) -> list[tuple[str, str]]:
    """(stem, word) of the content words; "tom's" asks about tom, other contractions are not subjects."""
    words = ((_stem(w[:-2]), w[:-2]) if w.endswith("'s") else (s, w) for s, w in _content_words(question, terms))
    return [(s, t) for s, t in words if t not in _STATUS_WORDS and "'" not in t]


def _lacks(out: _Answer, word: tuple[str, str], held: set[str], quoted: set[str], quoted_text: str) -> bool:
    """The note's words do not say this one (a word it only extends, "tutor" for "tutorial", is said)."""
    stem, term = word
    if term in _VALUE_NOUNS or _holds(stem, held) or _says(stem, term, held) or (len(term) >= 4 and any(h.startswith(term) for h in held)):
        return False
    return _is_unfound(out, term, held, quoted, quoted_text, framed=False)


def note_gap(out: _Answer, question: str, terms: list[str], views: list[NoteView], lead, quoted: set[str], quoted_text: str) -> list[str]:  # noqa: ANN001
    """`lead_gap` for the note that leads."""
    asked = _asked(question, terms)
    if lead is None or not 2 <= len({s for s, _ in asked}) <= 3:
        return []
    have = lead.words | lead.title_words | lead.filed_words
    missing = [w for w in asked if _lacks(out, w, have, quoted, quoted_text)]
    if not missing or len(missing) == len(asked) or not _scattered_here(asked, views):
        return []
    if not (_of_another(missing, lead, views) or _is_the_ask(question, missing)):
        return []
    return [_span(question, [t for _, t in asked])]


def _of_another(missing: list[tuple[str, str]], lead, views: list[NoteView]) -> bool:  # noqa: ANN001
    """The missing word is another note's ("tom" has notes, and the lead is Mum's birthday). A word no note holds is
    only the person's name for the thing: "car maintenance" is the Car service note's, so the lead answers."""
    others = [v.words | v.title_words | v.filed_words for v in views if v.id != lead.id]
    return any(_holds(s, have) or _says(s, t, have) for s, t in missing for have in others)


#: Who holds a role, or where someone lives: the last word is the fact asked for, so a note without it has no answer.
_ASKED_FOR = lazy_compile(r"\b(?:who(?: is|['\u2019]s) .*['\u2019]s|where (?:does|do|did) .+) (?P<fact>[\w-]+)[?.!\s]*$", re.I)


def _is_the_ask(question: str, missing: list[tuple[str, str]]) -> bool:
    found = _ASKED_FOR.search(question or "")
    return bool(found) and found["fact"].lower() in {t for _, t in missing}


def _scattered_here(asked: list[tuple[str, str]], views: list[NoteView]) -> bool:
    """No note holds every word asked."""
    return not any(all(_holds(s, v.words | v.title_words | v.filed_words) or _says(s, t, v.words | v.title_words | v.filed_words) for s, t in asked) for v in views)


def _span(question: str, words: list[str]) -> str:
    """The stretch of the question from its first asked word to its last, as typed ("tom's birthday")."""
    low = (question or "").lower()
    at = [(low.find(w.lower()), w) for w in words if low.find(w.lower()) >= 0]
    if not at:
        return " ".join(words)
    start = min(i for i, _ in at)
    end = max(i + len(w) for i, w in at)
    return re.sub(r"\s+", " ", (question or "")[start:end]).strip(" ?.!,")
