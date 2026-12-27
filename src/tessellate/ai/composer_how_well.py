"""How well a thing was done, asked as a yes or no: "did I sleep well this week" over "Slept badly, skipped the run" is a
no, with the line that says it. The word after the verb is how it went, never a thing to look for in the notes ("nothing in
your notes about well")."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import composer, composer_lists, factgraph, realise
from tessellate.ai import composer_doings as doings
from tessellate.core.lazyre import lazy_compile

_WELL = frozenset({"well", "great", "good", "fine", "ok", "okay", "soundly", "brilliantly", "nicely", "properly", "deeply", "better", "healthily"})
_BADLY = frozenset({"badly", "poorly", "terribly", "awfully", "horribly", "worse", "rough", "terrible", "bad", "awful"})
_NOT = frozenset({"not", "never", "didn't", "didnt", "hardly", "barely", "haven't", "wasn't"})
#: Hoped or meant, and so no word on how it went.
_WISHED = frozenset({"hope", "hoping", "want", "wish", "need", "should", "if", "will", "to", "might", "could", "tomorrow"})
#: "How have I been sleeping", "how did I sleep this week": how it went over the notes, not in one of them.
_HOW = lazy_compile(
    r"^how (?:(?:have|'ve) i been|(?:am|was) i|did i) (?P<v>[a-z]+)"
    r"(?: (?:lately|recently|these days|so far|overall|in general|at night|(?:for |over |in )?(?:the |this |last |past )+[a-z]+))?$")
#: The most lines shown under the count.
_SHOWN = 6
#: How far past the verb its word may stand: "slept really very badly".
_NEAR = 4


def asked(words: list[str]) -> bool | None:
    """True for "sleep well", False for "sleep badly", None when the ask names a thing ("sleep in the tent")."""
    said = next((w for w in (w.lower() for w in words[1:]) if w not in ("really", "very", "too", "at", "all", "so")), "")
    return True if said in _WELL else False if said in _BADLY else None


def _went(text: str, verb: frozenset[str]) -> bool | None:
    """How the sentence says the doing went, or None when it does not say."""
    words = re.findall(r"[a-z']+", text.lower().replace("\u2019", "'"))
    for i, word in enumerate(words):
        if word not in verb and not verb & set(composer._words(word)):  # noqa: SLF001  # `verb` is held as stems
            continue
        if _WISHED & set(words[max(0, i - 3):i]):
            continue
        for said in words[i + 1:i + 1 + _NEAR]:
            if said in ("better", "worse") and "never" in words[max(0, i - 2):i]:
                return said == "better"  # "never slept better" is as well as it gets
            if said in _WELL or said in _BADLY:
                return (said in _WELL) != bool(_NOT & set(words[max(0, i - 2):i + _NEAR]))
    return None


def find(words: list[str], verb: frozenset[str], views: list):  # noqa: ANN201
    """`(yes, view, sentence)` from the newest note that says how it went, or None; `(None, view, sentences)` when that note
    says both."""
    if (well := asked(words)) is None:
        return None
    for view in sorted(views, key=lambda v: (v.written is None, -(v.written.toordinal() if v.written else 0), v.rank)):
        told = [(went, sentence) for sentence in view.sentences if (went := _went(sentence.text, verb)) is not None]
        if len({went for went, _ in told}) > 1:
            return None, view, [next(s for went, s in told if went == way) for way in dict.fromkeys(went for went, _ in told)]
        if told:
            return told[0][0] == well, view, told[0][1]
    return None


def _count(told: list[tuple]) -> str:
    """"Badly in both notes that say", "Mostly badly: 2 notes say so and 1 says well", "Mixed: ..."."""
    well = sum(went for went, *_ in told)
    badly = len(told) - well
    if not well or not badly:
        return f"{'Well' if well else 'Badly'}, in {'both' if len(told) == 2 else f'all {realise.count_word(len(told))}'} notes that say how it went:"
    if well == badly:
        return f"Mixed: {realise.counted(well, 'note')} {'says' if well == 1 else 'say'} well and {realise.count_word(badly)} badly."
    (most, more), (least, fewer) = sorted((("well", well), ("badly", badly)), key=lambda way: -way[1])
    return f"Mostly {most}: {realise.counted(more, 'note')} say so and {realise.count_word(fewer)} {'says' if fewer == 1 else 'say'} {least}."


def answer(out, text: str, views: list, today: date) -> bool:  # noqa: ANN001
    """How a doing went over the notes that say so, counted, with their lines newest first. False with fewer than two such
    notes, which the ordinary answer quotes."""
    if (m := _HOW.match(text.lower().replace("\u2019", "'").strip(" ?.!"))) is None:
        return False
    verb = next((lemma for lemma, past, been in factgraph._IRREGULAR if m["v"] in (lemma, f"{lemma}ing")), m["v"].removesuffix("ing"))  # noqa: SLF001
    forms = doings._forms(verb)[2]  # noqa: SLF001
    told = []
    for view in sorted(views, key=lambda v: (v.written is None, -(v.written.toordinal() if v.written else 0), v.rank)):
        #: "Slept badly" is a whole note of two words: a title with no sentence under it.
        lines = [(s.text, s) for s in view.sentences] or [(view.title or "", None)]
        said = next(((went, view, text, s) for text, s in lines if (went := _went(text, forms)) is not None), None)
        if said is not None:
            told.append(said)
    if len(told) < 2:
        return False
    out.lines.append(_count(told))
    for _, view, text, sentence in told[:_SHOWN]:
        when = f" ({composer_lists._day(view.written, today)})" if view.written else ""  # noqa: SLF001
        line = f"- {text.strip()}{when}"
        out.lines.append(line)
        if sentence is not None:
            composer_lists._cite(out, view, sentence, line)  # noqa: SLF001
        else:
            out.rows.append({"sentence": line, "note_id": view.note.get("source_id", view.id), "source": view.title,
                             "start": 0, "end": 0, "score": 1.0, "digest": True})
    return True
