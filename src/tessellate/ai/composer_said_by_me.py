"""Whether a line says the writer did the thing asked ("did I ..."): somebody else's doing, a doubt of it, and what a
later note says has undone it. `composer_slots._did` asks all three."""

from __future__ import annotations

import re
from dataclasses import replace

from tessellate.core.lazyre import lazy_compile
from tessellate.core import task_line
from tessellate.core.calendar_words import WEEKDAYS_LOWER

#: "Gym: ran 5k": the label is no name of whoever did it.
_LABEL = lazy_compile(r"^(?:[^:.]{2,40}:\s+)")
_WORD = lazy_compile(r"[^\W_]+(?:'[^\W\d_]+)?")
#: A capital that only opens the sentence: "Haven't sent it", "Almost finished" name nobody.
_OPENS = lazy_compile(r"^(?:\w+n['’]t|never|not|almost|nearly|meant|forgot|need(?:s|ed)?|still|might|should|want(?:ed)?|planning|thinking)\b", re.I)
#: Said before the verb, it leaves the doing undone ("Might quit", "Thinking of selling", "I haven't finished").
_DOUBT = lazy_compile(r"\b(?:might|thinking (?:of|about)|considering|hoping to|planning to|going to|want(?:s|ed)? to|meant to|need(?:s|ed)?|almost|nearly|should|wondering (?:whether|if)|tempted to)\b", re.I)
#: What undoes a doing, said of the same thing by a later note: what is lost is found, what is fixed breaks.
_UNDOES = {
    "lose": lazy_compile(r"\b(?:found|turned up)\b", re.I),
    "find": lazy_compile(r"\blost\b", re.I),
    **dict.fromkeys(("fix", "repair", "mend"), lazy_compile(r"\b(?:broken|broke|leaking|leaks|stopped working)\b", re.I)),
}


#: Who else does things, said without a name.
_SOMEBODY = frozenset("he she they his her their you mum mom dad sister brother son daughter friend friends neighbour neighbours who cousin aunt uncle "
                      "gran nan grandma grandpa boss colleague flatmate".split())
#: Words that may stand between me and the doing, and a capital that names nobody.
_BETWEEN = frozenset("have has had just got then also all both today yesterday now already we i morning afternoon evening it the a an my our this that "
                     "finally at on in".split()) | frozenset(WEEKDAYS_LOWER)


def of_another(text: str, forms: frozenset[str], thing: list[str], stems) -> bool:  # noqa: ANN001
    """"Sam passed his piano exam" is no pass of mine; `stems` is the composer's own reading of a word."""
    said = _LABEL.sub("", task_line.LEAD.sub("", text).strip())
    if _OPENS.match(said):
        return False
    words = _WORD.findall(said)
    at = next((i for i, w in enumerate(words) if forms & set(stems(w))), 0)
    if not at:
        opening = [w.lower() for w in words[:3] if w.lower() not in ("my", "our", "the")][:1]
        return bool(_SOMEBODY & set(opening))
    return _others_subject(words[:at], words[at], thing, stems)


def _others_subject(subject: list[str], verb: str, thing: list[str], stems) -> bool:  # noqa: ANN001
    """Whether the words before the doing name somebody or something other than me."""
    before = [w.lower() for w in subject]
    if {"i", "we", "i've", "we've"} & set(before):
        return False
    #: "The plumber called" is the plumber's call, not mine to the plumber.
    if before[0] in ("the", "a", "an") and {s for w in before for s in stems(w)} & set(thing):
        return True
    if _SOMEBODY & set(before):
        return True
    named = [w for w in subject if w.lower() not in _BETWEEN and not w.endswith("ly")][-1:]
    #: "Quit smoking": the word that opens on an "-ing" doing is a verb, whatever its capital.
    return any(w[:1].isupper() for w in named) and not (len(before) == 1 and verb.lower().endswith("ing"))


def doubted(text: str, forms: frozenset[str], stems) -> bool:  # noqa: ANN001
    """A doubt or a plan stands before the verb; `stems` is the composer's own reading of a word."""
    words = _WORD.finditer(text)
    at = next((m.start() for m in words if forms & set(stems(m[0]))), len(text))
    return _DOUBT.search(text[:at]) is not None


def undone_since(views: list, view, sentence, forms: frozenset[str], holds):  # noqa: ANN001, ANN202
    """The (view, sentence) of a later note that says the doing was undone, or None. `holds`: whether a sentence has the thing."""
    pattern = next((p for base, p in _UNDOES.items() if base in forms), None)
    if pattern is None or not view.written:
        return None
    then = (view.written, view.note.get("source_id", view.id))
    later = [(v, s) for v in views if v.written and (v.written, v.note.get("source_id", v.id)) > then
             for s in v.sentences if s is not sentence and holds(s) and pattern.search(s.text)]
    return max(later, key=lambda got: (got[0].written, got[0].note.get("source_id", got[0].id))) if later else None


def mine(views: list, forms: frozenset[str], thing: list[str], stems) -> list:  # noqa: ANN001
    """The views without the lines that say somebody else did it (a to-do stays)."""
    return [replace(v, sentences=[s for s in v.sentences if s.kind == "task" or not of_another(s.text, forms, thing, stems)]) for v in views]
