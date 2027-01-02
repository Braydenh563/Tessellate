"""Whether a dated line IS the event asked about, or only names it on the way to something else.

"How many days to the launch" counted down to "Send the launch email to the team" because the line
held the word (audit 1222 b1). A line that opens on a chore's verb is about that verb's object: the
event as a word before another noun ("the launch email") or after "for", "before" or "about" is not
its day."""

from __future__ import annotations

import re
from datetime import date

from tessellate.ai import realise, study
from tessellate.core.lazyre import lazy_compile

IS_IT, ITS_CHORE, NOT_IT = 0, 1, 2

#: Verbs of a chore done about a thing: what they date is the chore. "Go", "fly", "meet" date the thing itself.
_CHORES = frozenset(study.stem(w) for w in (
    "send write email mail call ring phone text message reply prepare prep draft review check order buy get print share tell ask chase update "
    "finish pay book reserve confirm cancel renew submit pack collect pick bring make plan discuss practise practice study revise read sign "
    "remind invite wrap post design fix clean organise organize arrange sort find research register rsvp").split())
_SIDE = frozenset("for before about after on with of from since until regarding re ahead towards".split())
#: A noun after the event's name that still means the event ("the dentist appointment", "exam day").
_OCCASION = frozenset(study.stem(w) for w in "appointment meeting day date party trip visit exam deadline event ceremony session class lesson call flight itself".split())
_TOKEN = lazy_compile(r"[A-Za-z0-9][\w'’-]*|[,.;:!?()]")
_ARTICLE = frozenset("the a an my our your this that".split())


def fit(text: str, wanted: set) -> int:
    """`IS_IT`, `ITS_CHORE` ("call the dentist") or `NOT_IT` ("send the launch email", "buy a cake for the party")."""
    words = [w.lower() for w in _TOKEN.findall(text or "")]
    stems = [study.stem(w) for w in words]
    opens = next((s for w, s in zip(words, stems, strict=True) if w not in study.STOP or s in _CHORES), "")
    if opens not in _CHORES or opens in wanted:
        return IS_IT
    at = [i for i, s in enumerate(stems) if s in wanted]
    return NOT_IT if at and _only_names(words, stems, at) else ITS_CHORE


def _only_names(words: list, stems: list, at: list) -> bool:
    """Whether the asked words (at `at`) sit in the name of another thing: "for the launch", "the launch email"."""
    before = next((w for w in reversed(words[: at[0]]) if w not in _ARTICLE), "")
    after = at[-1] + 1
    named = after < len(words) and re.match(r"[a-z]", words[after]) and words[after] not in study.STOP and stems[after] not in _OCCASION
    return bool(before in _SIDE or named)


def best(found: list, wanted: set, text=lambda e: e.text):  # noqa: ANN001, ANN201
    """The best fit of `found`, in its own order among equals, or None when each only names the event."""
    ranked = sorted(found, key=lambda e: fit(text(e), wanted))
    return ranked[0] if ranked and fit(text(ranked[0]), wanted) < NOT_IT else None


def also(found: list, chosen, wanted: set):  # noqa: ANN001, ANN201
    """Another event of that name on another day ("Website launch" beside "Harbor launch"), or None."""
    if fit(chosen.text, wanted) != IS_IT:
        return None
    return next((e for e in found if e.day != chosen.day and e.kind == chosen.kind == "reminder" and fit(e.text, wanted) == IS_IT), None)


def _stems(text: str) -> set:
    return set(study.content_stems(text or ""))


def counting_down_to(found: list, wanted: set, today: date):  # noqa: ANN201
    """The event a countdown is to. The note titled as the subject answers first (note_rank's order) when it counts down
    to a later day: "the dentist" is the Dentist note, not a "Call the dentist" to-do that names tomorrow (audit 1029 C23)."""
    titled = next((e for e in found if e.day > today and _stems(e.title) == wanted and wanted <= _stems(e.text + " " + e.title)), None)
    named = [e for e in found if wanted <= _stems(e.text)]
    return titled or best(named, wanted) or best([e for e in found if wanted <= _stems(e.text + " " + e.title) and e not in named], wanted)


#: One end, said several ways: "until the passport runs out" of a note that says it expires.
_ENDS = lazy_compile(r"\b(?:expir(?:es?|y|ing)|runs? out|ends?|due|renew(?:s|al)?|valid until)\b", re.I)


def ending(subject: str, found: list, today: date):  # noqa: ANN201
    """The event a countdown to the end of a thing is to, where the note says that end in other words; None for another verb."""
    said = _DOES.match(subject)
    if not said or not _ENDS.search(said["does"]):
        return None
    return counting_down_to([e for e in found if _ENDS.search(e.text)], _stems(said["what"]), today)


#: "How long until my passport expires": the subject holds what will be done, which "is 39 days away" cannot follow.
_DOES = lazy_compile(
    r"^(?P<what>.+?) (?P<does>expires?|runs? out|starts?|begins?|ends?|finish(?:es)?|closes?|opens?|renews?|arrives?|leaves?|lands?|comes? back|gets? back|goes back|is due|are due|is over|is on)$", re.I)


def does_it(subject: str, days: int, away: str, day: str, asked: str) -> str:
    """"Your passport expires in 243 days (34 weeks and 5 days), on Monday 14 June.", or "" for a subject that is a thing alone."""
    found = _DOES.match(subject)
    if not found:
        return ""
    whose = next((w for w in ("my", "our", "the", "this") if re.search(rf"\b{w} {re.escape(found['what'])}", asked, re.I)), "the")
    whose = "your" if whose in ("my", "our") else whose
    #: "Harbor launch starts", "Sam arrives": a name takes no "the" it was not given.
    lead = f"{whose} {found['what']}" if whose != "the" or found["what"].islower() or re.search(rf"\bthe {re.escape(found['what'])}", asked, re.I) else found["what"]
    return f"{lead[:1].upper()}{lead[1:]} {found['does'].lower()} {'in ' + away if days > 1 else away}, on {day}."


def source(ev) -> str:  # noqa: ANN001
    """Where a countdown's day came from."""
    if ev.kind == "reminder":
        return " From your reminder."
    return f" From {('[' + (ev.shown or ev.title) + '](#/notes/' + str(ev.note_id) + ')') if ev.title else 'your note'}."


def no_day(subject: str, wanted: set, found: list, notes: list, today: date) -> str:
    """Said, not left to the search: "tax return" held by no note is a missing day, not a missing topic; "" when a
    note holds the subject, or it is a date or holiday itself ("12 Dec", "christmas"), which is the calculator's."""
    from tessellate.ai import composer_calc

    dated = composer_calc._resolve(subject, today) is not None  # noqa: SLF001
    if dated or any(wanted <= _stems(n.get("content") or "") for n in notes):
        return ""
    near = next((e for e in found if wanted <= _stems(e.text)), None)
    other = f" The nearest is “{near.text}”, {realise.say_day(near.day, today)}." if near else ""
    return f"I found no day for {subject.strip()} in your notes, so I cannot count down to it.{other}"
