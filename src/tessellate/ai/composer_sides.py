"""The things a comparison names (composer5-1031, the owner's "fix the class").

"Which is the soonest, the dentist, the Lisbon trip or the Tokyo trip" names
three; "compare the dentist with the Lisbon trip in a table" names two and a
wish about the shape of the answer, which is not part of a name. Two readings
live here, both pure text: the format words a side never keeps, and the list of
sides inside the two spans a comparison pattern cuts. `composer.compare_sides`
asks both. Nothing here imports the composer.
"""

from __future__ import annotations

import functools
import re

from tessellate.ai import realise
from tessellate.ai.composer_stem import _stem
from tessellate.core.lazyre import lazy_compile
from tessellate.search import query as query_understanding

#: The most sides one comparison ranks or heads (the answer stays readable).
MAX_SIDES = 6
MIN_SIDES = 2

_LEADS = ("in", "as", "into", "using", "with")
_ARTICLES = ("a", "an", "the", "")
_ADJECTIVES = ("", "comparison", "simple", "quick", "short", "small", "little", "side by side", "neat", "clear")
_NOUNS = (
    "table", "list", "chart", "grid", "bullets", "bullet points", "bulleted list", "numbered list", "summary", "paragraph",
    "sentence", "sentences", "nutshell", "matrix", "columns",
)
_SUFFIXES = ("", "form", "format")
#: Said alone, at either end of a side.
_ALONE = (
    "side by side", "side-by-side", "for me", "please", "pls", "plz", "thanks", "thank you", "briefly", "quickly",
    "in short", "in brief", "if you can", "if possible", "if you would",
)


def _phrases() -> tuple[tuple[str, ...], ...]:
    found = {tuple(a.split()) for a in _ALONE}
    for lead in _LEADS:
        for article in _ARTICLES:
            for adjective in _ADJECTIVES:
                for noun in _NOUNS:
                    for suffix in _SUFFIXES:
                        found.add(tuple(" ".join(w for w in (lead, article, adjective, noun, suffix) if w).split()))
    #: The longest first, so "in a table form" goes whole, not as "form".
    return tuple(sorted(found, key=len, reverse=True))


@functools.cache
def _phrase_sets() -> tuple[tuple[tuple[str, ...], ...], tuple[tuple[str, ...], ...]]:
    """The closing phrases and the opening ones, built on the first comparison:
    the 9,000 combinations cost 13 ms of the composer's cold import otherwise
    (`test_engine_budgets`, 0.21 s on a loaded CI runner against 0.2)."""
    phrases = _phrases()
    #: What may open a side as well as close it ("in a table, the dentist and the
    #: Lisbon trip"); a "with a list ..." at the front is part of a name.
    return phrases, tuple(p for p in phrases if p[0] not in ("with", "using"))


def _plain(word: str) -> str:
    return word.strip(",.;:!?").lower()


def _cut(words: list[str], phrases: tuple[tuple[str, ...], ...], end: bool) -> bool:
    plain = [_plain(w) for w in words]
    for phrase in phrases:
        n = len(phrase)
        if len(words) > n and tuple(plain[-n:] if end else plain[:n]) == phrase:
            if end:
                del words[-n:]
            else:
                del words[:n]
            return True
    return False


def strip_format(side: str) -> str:
    """The side without a format wish or a courtesy at either end: "the Lisbon
    trip in a table, please" is "the Lisbon trip". Word steps, not a pattern
    anchored at the end (CodeQL py/polynomial-redos)."""
    words = side.split()
    closing, opening = _phrase_sets()
    while _cut(words, closing, True) or _cut(words, opening, False):
        pass
    return " ".join(words).strip(" ,")


def _split_words(text: str, joiners: frozenset[str]) -> list[str]:
    """`text` cut at each of the words in `joiners` (and at no other)."""
    parts: list[list[str]] = [[]]
    for word in text.split():
        if _plain(word) in joiners:
            parts.append([])
        else:
            parts[-1].append(word)
    return [" ".join(p) for p in parts]


def _commas(text: str) -> list[str]:
    """"the dentist, the Lisbon trip, and the Tokyo trip" as three pieces: a
    comma cuts, and the "and" or "or" after it goes with the cut."""
    pieces = [p.split() for p in text.split(",")]
    for words in pieces[1:]:
        if len(words) > 1 and _plain(words[0]) in ("and", "or"):
            del words[0]
    return [" ".join(p) for p in pieces]


def listed(raw: str, joiner: str) -> list[str]:
    """The sides one span of a comparison names: cut at commas, and at the
    word that joins the sides when it is "and", "or", "vs" or "versus" (a
    "with" or a "to" joins a side to its partner, never two names in one)."""
    word = joiner.lower().strip(" ,.")
    pieces = _commas(raw)
    if word in ("and", "or", "vs", "versus"):
        pieces = [q for p in pieces for q in _split_words(p, frozenset({word}))]
    return [p.strip(" ,") for p in pieces if p.strip(" ,")]


def _title_words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", (text or "").lower())


def named_by_title(sides: tuple[str, ...], own: list[list], views: list) -> list[list]:
    """A side that is a note's whole title ("gym progress") is that note, though a common word
    ("progress") dropped from its stems left it sharing "gym" with the other side (L-chat-337)."""
    out = list(own)
    for i, label in enumerate(sides):
        words = _title_words(label)
        if out[i] or len(words) < 2:
            continue
        taken = {id(v) for j, mine in enumerate(out) if j != i for v in mine}
        out[i] = [v for v in views if _title_words(v.title) == words and id(v) not in taken][:1]
    return out


#: An ask that compares, as against a bare pair of names ("tom and sara"), whose counts say how the notes write them (w7 1110 B5).
_COMPARING = lazy_compile(r"\b(?:compare|comparing|comparison|versus|vs|difference|differ|between|which)\b", re.I)


def whole_titles(own: list[list], sides: tuple[str, ...], question: str) -> bool:
    """Whether a comparison's every side is one note, named by its whole title (L-chat-337)."""
    return bool(_COMPARING.search(question)) and all(len(mine) == 1 and _title_words(mine[0].title) == _title_words(label) for mine, label in zip(own, sides))


def _shared_words(first, second) -> list[str]:  # noqa: ANN001  (two NoteViews)
    """The words both notes' bodies say, as the first one writes them, in its order; never a title word."""
    stems = (first.words & second.words) - first.title_words - second.title_words
    said: list[str] = []
    for s in first.sentences:
        for word in re.findall(r"[A-Za-z][a-z']{2,}", s.text):
            if (got := [_stem(w) for w in query_understanding.search_terms(word)]) and got[0] in stems and word.lower() not in said:
                said.append(word.lower())
    return said[:3]


def _day(view) -> str:  # noqa: ANN001
    return f"{view.written.day} {view.written.strftime('%B')}" if view.written else ""


def two_notes(out, own: list[list], sides: tuple[str, ...], question: str) -> bool:  # noqa: ANN001  (the composer's answer)
    """"Compare A and B", each a note named by its whole title: what both speak of (or that they share no
    subject) and which is the older, from the notes themselves (L-chat-337)."""
    if len(own) != 2 or not whole_titles(own, sides, question):
        return False
    a, b = own[0][0], own[1][0]
    shared = _shared_words(a, b)
    out.name(a, cap=True).t("and").name(b)
    if shared:
        out.m(" both speak of " + (" and ".join(shared) if len(shared) < 3 else f"{shared[0]}, {shared[1]} and {shared[2]}"))
    elif common := [w for w in _title_words(a.title) if w in _title_words(b.title)]:
        #: "Spanish" and "Spanish verbs" share their subject; they are not strangers (audit 1221 C-08).
        out.m(" share the subject " + " ".join(w for w in re.findall(r"[A-Za-z0-9']+", a.title) if w.lower() in common))
    else:
        out.m(" have no subject in common")
    old = None
    if a.written and b.written and a.written != b.written:
        old, new = (a, b) if a.written < b.written else (b, a)
        out.m("; ").name(old).m(f" is the older ({_day(old)} against {_day(new)})")
    #: Word count is no verdict on two notes (L-chat-487): "which is longer" asks it, and `_length_lead` answers that.
    return True


#: "Rent 1800.", "Groceries: 420", "Eating out 160": a label and the amount it is given, one a line or sentence.
_AMOUNT = re.compile(r"(?m)^[^\S\n]*(?:[-*]\s+)?([A-Za-z][A-Za-z ]{1,30}?):?\s+[$£€]?(\d[\d,]*(?:\.\d+)?)\.?\s*$")


def amounts(out, own: list[list]) -> bool:  # noqa: ANN001  (the composer's answer)
    """"Compare November and October" over "Budget November" and "Budget October": each label both notes give an
    amount, side by side ("groceries 380 against 420"), the shared measure (L-chat-487); False when the two sides are
    not one note each with two or more labels in common."""
    if len(own) != 2 or len(own[0]) != 1 or len(own[1]) != 1:
        return False
    a, b = own[0][0], own[1][0]
    first, second = ({k.strip().lower(): v for k, v in _amounts(view)} for view in (a, b))
    shared = [k for k in first if k in second]
    if len(shared) < 2:
        return False
    said = [f"{k} {first[k]} in both" if first[k] == second[k] else f"{k} {first[k]} against {second[k]}" for k in shared]
    out.name(a, cap=True).m(" against ").name(b).m(": " + realise.listed(said))
    return True


def _amounts(view) -> list[tuple[str, str]]:  # noqa: ANN001
    text = re.sub(r"(?<=\.)\s+(?=[A-Z])", "\n", str(view.note.get("content") or ""))
    return _AMOUNT.findall(text)


def under_the_side_named(only: list[list], stems: list[set[str]]) -> list[list]:
    """Among three or more sides, a line that names one other side and not its own ("pasteis in Lisbon" in the
    Food note) is listed there, so each heading holds the notes the lead counted for it (L-chat-2421). Two sides
    keep it: "cheaper than Lisbon" is about Porto."""
    for i, side in enumerate(only if len(only) > 2 else []):
        for s in list(side):
            named = [j for j in range(len(stems)) if stems[j] & set(s.words)]
            if len(named) == 1 and named[0] != i and len(side) > 1:
                side.remove(s)
                only[named[0]].append(s)
    return only


def of_several(picks: list[list], others: list[set[str]], said: set[int]) -> list:
    """Sentences, under three or more sides, that mention another side than
    the one they were picked for."""
    seen: list = []
    for i, side in enumerate(picks):
        seen += [s for s in side if others[i] & set(s.words) and id(s) not in said and s not in seen]
    return seen[:2]


_LEADING_ARTICLE = lazy_compile(r"^(?:the|a|an|my|our|your)\s+(?=\S)", re.I)


def heading_name(label: str) -> str:
    """A side's name where a sentence or a heading starts with it: "the Lisbon
    trip" is "Lisbon trip" there (mid-sentence it keeps its "the")."""
    return _LEADING_ARTICLE.sub("", label.strip(), count=1)


def held_by(views: list, stems: list[set[str]], holds) -> list[list]:  # noqa: ANN001
    """The notes that name each side (a two-word side where a note holds both words)."""
    return [[v for v in views if all(holds(t, v.words | v.title_words) for t in st)] for st in stems]


def lead_counts(out, sides: tuple[str, ...], held: list[list], say) -> None:  # noqa: ANN001
    """Each side's note count, and why the counts can exceed the notes: one naming two sides is counted for each (L-chat-2421)."""
    counts = [len(side) for side in held]
    say(out, sides, counts)
    ids = [v.id for side in held for v in side]
    shared = len({i for i in ids if ids.count(i) > 1})
    if shared and all(counts):
        word = out.count(shared)
        out.t("stop", "gap").m(word[:1].upper() + word[1:]).t("side_note" if shared == 1 else "side_notes")
        out.t(("overlap_one_" if shared == 1 else "overlap_many_") + ("two" if len(sides) == 2 else "more"))


def told_away(sides: tuple[str, ...], only: list[list], held: list[list]) -> list[list[tuple]]:
    """For each side, (a note the lead counted for it, the other side its line is told under): with these each
    heading holds as many notes as the lead says, however few lines there are (L-chat-2421)."""
    told: dict[int, str] = {}
    for label, side in zip(sides, only):
        for s in side:
            told.setdefault(s.note_id, label)
    return [[(v, told[v.id]) for v in mine if v.id in told and v.id not in {s.note_id for s in side}] for side, mine in zip(only, held)]
