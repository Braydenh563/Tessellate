"""Clarifying a short question and fitting its words to the notes: the
"did you mean" and numbered readings, and the typo fit that scores a word no
note holds against the notes' own words.

Moved whole from `composer.py` (L-chat-928), code unchanged; `composer`
re-exports every name here, so `composer._fit_terms` and
`composer.CLARIFY_RATIO` still work. Imports run one way: this module never
imports `composer`.
"""

from __future__ import annotations

from tessellate.ai import composer_tables, question_noise, spelling
from tessellate.ai.composer_answer import _Answer
from tessellate.ai.composer_ask import _holds, _stem, asked_whole
from tessellate.ai.composer_read import NoteView, Sentence
from tessellate.ai.composer_select import _Meaning


#: Two notes this close in score, on different topics, both named for what
#: was asked, and a question this short: it could mean either.
CLARIFY_RATIO = 0.85


def _best_sentences(views: list[NoteView]) -> dict[int, Sentence]:
    best: dict[int, Sentence] = {}
    for view in views:
        for sentence in view.sentences:
            if sentence.score and (view.id not in best or sentence.score > best[view.id].score):
                best[view.id] = sentence
    return best


def _clarify(out: _Answer, shape: str, terms: list[str], lead: Sentence, meaning: _Meaning, views: list[NoteView]) -> None:
    """"Did you mean **Boiler service** or **House**?" after an answer to a
    short question two notes answer about equally and differently. The
    likelier is answered first, so the question is never all the reply."""
    if shape not in ("what", "yesno", "when", "where", "who") or not 1 <= len(terms) <= 2:
        return
    best = _best_sentences(views)
    top = best.get(lead.note_id)
    if not top or not out.views[lead.note_id].titled:
        return
    stems = {_stem(t) for t in terms}
    rivals = [
        s for note_id, s in best.items()
        if note_id != lead.note_id
        and out.views[note_id].titled
        and not out.views[note_id].note.get("connected")
        and s.score >= CLARIFY_RATIO * top.score
        and not meaning.same_topic(s, top)
        and stems & out.views[note_id].title_words
    ]
    #: The lead's heading holding more of the words asked than the rival's
    #: settles it: that note is the one called what was asked about.
    lead_hits = len(stems & out.views[lead.note_id].title_words)
    if len(rivals) != 1 or lead_hits > len(stems & out.views[rivals[0].note_id].title_words):
        return
    out.t("para", "clarify_a").name(out.views[lead.note_id]).t("clarify_or").name(out.views[rivals[0].note_id]).t("qmark")
    out.readings = [lead.note_id, rivals[0].note_id]


#: A question that is only a name ("the meeting", "harbor"), at most this
#: many words, that two or more notes are called: it could mean any of them.
READINGS_WORDS = 4
MAX_READINGS = 4


def _called(view: NoteView, stems: set[str]) -> bool:
    return view.titled and not view.note.get("connected") and stems <= {w for t in view.title_words for w in (t, _stem(t))}


def _readings(out: _Answer, question: str, terms: list[str], views: list[NoteView]) -> None:
    """The numbered readings of a question that only names something two or
    more notes are called (decision 45): "Which do you mean: 1. **Meeting
    with Sam**; 2. **Meeting notes, Thursday**?" With a model running it
    picks one (or asks); with none, the person does. Never added when
    `_clarify` already asked."""
    if out.readings or not terms or len((question or "").split()) > READINGS_WORDS or asked_whole(question):
        return
    stems = {_stem(t) for t in terms}
    named = [v for v in views if _called(v, stems)]
    if len(named) < 2:
        return
    out.readings = [v.id for v in named[:MAX_READINGS]]
    out.t("para", "readings_a")
    for i, view in enumerate(named[:MAX_READINGS], 1):
        if i > 1:
            out.t("semicolon")
        out.m(str(i)).t("reading_dot").name(view)
    out.t("qmark")


def _meant(term: str, stem: str, vocabulary: set[str]) -> bool:
    """A word the notes hold, or a dictionary word, is what was meant:
    "rust" is not "rest" (it once quoted a soup recipe for "what do I know
    about rust")."""
    return _holds(stem, vocabulary) or term.lower() in spelling.english()


def _near_words(stem: str, vocabulary: set[str], allowed: float) -> list[tuple[float, str]]:
    fits = (w for w in vocabulary if w[:1] == stem[:1] and len(w) >= max(4, len(stem)) and len(w) - len(stem) <= allowed)
    return sorted((question_noise.distance(stem, word), word) for word in fits)


def _fit_terms(terms: list[str], views: list[NoteView], report: list | None = None) -> list[str]:
    """The question's words, each one no note holds put right against the
    notes' own words ("lisbn" is "lisbon" when a note says Lisbon): one
    edit for a short word, two for a long one, and only to a single nearest
    word. For scoring only: the answer never prints a word the person did
    not type."""
    vocabulary: set[str] = set()
    for view in views:
        vocabulary |= view.words | view.title_words | view.filed_words
    return [_fitted_term(term, vocabulary, report) for term in composer_tables.concepts(terms, vocabulary, _stem)]


def _fitted_term(term: str, vocabulary: set[str], report: list | None) -> str:
    stem = _stem(term)
    #: Four letters at least, never to a shorter word: "peru" is not a typo of "per".
    if len(stem) < 4 or _meant(term, stem, vocabulary):
        return term
    allowed = question_noise.allowance(stem)
    near = _near_words(stem, vocabulary, allowed)
    best = [word for d, word in near if d <= near[0][0] + 0.1]
    chosen = best[0] if near and near[0][0] <= allowed and len(best) == 1 else term
    if chosen != term and report is not None:
        #: A second word nearly as near makes it unsure: "Did you mean “hostel”?" is offered.
        others = [w for d, w in near if w != chosen and d <= allowed and d - near[0][0] <= question_noise.UNSURE_GAP]
        if others:
            report.append({"typed": term, "chosen": chosen, "alternative": others[0]})
    return chosen
