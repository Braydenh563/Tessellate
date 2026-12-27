"""Whether a line says the writer did the thing asked ("did I ..."): somebody else's doing, a doubt of it, and what a
later note says has undone it. `composer_slots._did` asks all three."""

from __future__ import annotations

import re

from tessellate.ai import told_when
from tessellate.core.lazyre import lazy_compile

#: "Gym: ran 5k": the label is no name of whoever did it.
_LABEL = lazy_compile(r"^\s*(?:[-*]\s*)?(?:\[[ xX]\]\s*)?(?:[^:.]{2,40}:\s+)?")
#: Said before the verb, it leaves the doing undone ("Might quit", "Thinking of selling", "I haven't finished").
_DOUBT = lazy_compile(r"\b(?:might|thinking (?:of|about)|considering|hoping to|planning to|going to|want(?:s|ed)? to|wondering (?:whether|if)|tempted to)\b", re.I)
#: What undoes a doing, said of the same thing by a later note: what is lost is found, what is fixed breaks.
_UNDOES = {
    "lose": lazy_compile(r"\b(?:found|turned up)\b", re.I),
    "find": lazy_compile(r"\blost\b", re.I),
    **dict.fromkeys(("fix", "repair", "mend"), lazy_compile(r"\b(?:broken|broke|leaking|leaks|stopped working)\b", re.I)),
}


def _ask(verb: str, thing: list[str]) -> told_when.Ask:
    return told_when.Ask(frozenset((told_when._key(verb),)), tuple(map(told_when._key, thing)), mine=True)  # noqa: SLF001


def of_another(text: str, verb: str, thing: list[str]) -> bool:
    """"Sam passed his piano exam" is no pass of mine."""
    said = _LABEL.sub("", text)
    words = told_when._words(said)  # noqa: SLF001
    return told_when._anothers(_ask(verb, thing), words, words)  # noqa: SLF001


def doubted(text: str, forms: frozenset[str], stems) -> bool:  # noqa: ANN001
    """A doubt or a plan stands before the verb; `stems` is the composer's own reading of a word."""
    words = re.finditer(r"[^\W_]+(?:'[^\W\d_]+)?", text)
    at = next((m.start() for m in words if forms & set(stems(m[0]))), len(text))
    return _DOUBT.search(text[:at]) is not None


def undone_since(views: list, view, sentence, verb: str, holds):  # noqa: ANN001, ANN202
    """The (view, sentence) of a later note that says the doing was undone, or None. `holds`: whether a sentence has the thing."""
    pattern = _UNDOES.get(told_when.promises_deeds.plain(verb))
    if pattern is None or not view.written:
        return None
    then = (view.written, view.note.get("source_id", view.id))
    later = [(v, s) for v in views if v.written and (v.written, v.note.get("source_id", v.id)) > then
             for s in v.sentences if s is not sentence and holds(s) and pattern.search(s.text)]
    return max(later, key=lambda got: (got[0].written, got[0].note.get("source_id", got[0].id))) if later else None
