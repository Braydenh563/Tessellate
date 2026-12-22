"""How often a thing should be done, by the rate a note states (audit 1222 b2).

"How often should I feed the starter" asks what the notes advise, not how many
there are: it was answered "You have 2 notes titled or tagged feed starter".
The answer is the line that gives the rate ("Feed the starter every 12 hours"),
the way "how often do I" reads a habit (`composer_doings`). When only another
thing's rate is written, it is offered as that and not said as the answer.
"""

from __future__ import annotations

from datetime import date

from tessellate.ai import composer_doings as doings
from tessellate.ai import composer_lists, factgraph
from tessellate.core.lazyre import lazy_compile

#: "how often should I feed the starter", "how often do I need to feed it", "how often ought I to".
_I = lazy_compile(r"^how often (?:(?:should|must|shall|ought|can|could) (?:i|we|you)(?: to)?|(?:do|does|did|will) (?:i|we|you) (?:need|have|ought) to) (?P<v>[a-z]+)\b(?P<r>.*)$")
#: "how often should the starter be fed", "how often does the plant need to be watered", "how often does it need watering".
_IT = lazy_compile(r"^how often (?:should|must|do|does|can|could|is|are|will) (?P<r>.+?) (?:(?:(?:need|needs|have|has) to )?be|need|needs|get|supposed to be|meant to be) (?P<v>[a-z]+)(?P<t>.*)$")


def asked(text: str) -> tuple[str, str] | None:
    """`(verb, the thing)` of a question that asks how often a thing should be done."""
    low = text.lower().strip(" ?.!")
    if m := _I.match(low):
        return (m["v"], m["r"]) if m["v"] != "be" else None
    m = _IT.match(low)
    return (_lemma(m["v"]), f"{m['r']} {m['t']}") if m else None


def _lemma(verb: str) -> str:
    """The plain verb of "fed", "taken", "watered" and "watering"."""
    for lemma, past, participle in factgraph._IRREGULAR:  # noqa: SLF001
        if verb in (lemma, participle, *past.split()):
            return lemma
    for end in ("ing", "ed"):
        if verb.endswith(end) and len(verb) > len(end) + 2:
            stem = verb[: -len(end)]
            whole = stem[:-1] if stem[-1] == stem[-2] else stem
            return next((w for w in (stem, stem + "e", whole) if factgraph.is_verb(w)), stem)
    return verb


def _rated(views: list, forms: frozenset[str], obj: list[str]):  # noqa: ANN202
    """`_rule`, or its line under a title that names the thing ("Fiddle leaf fig: water every ten days")."""
    if got := doings._rule(views, forms, obj):  # noqa: SLF001
        return got
    return doings._rule([v for v in views if doings._names(composer_lists._title(v), obj)], forms, [])  # noqa: SLF001


def answer(out, text: str, views: list, today: date) -> bool:  # noqa: ANN001
    """Say the stated rate, or whose rate the notes do state; False when they state none, for the ordinary answer."""
    got = asked(text)
    if got is None:
        return False
    verb, rest = got
    forms, obj = doings._forms(verb)[2], doings._object(rest)  # noqa: SLF001
    found = _rated(views, forms, obj)
    near = None if found or _held(views, forms, obj) else doings._rule(views, forms, [])  # noqa: SLF001
    if found:
        doings.say_rate(out, found, doings.doings(views, forms, obj, today))
    elif near:
        view, s, _rate = near
        where = doings.going_by(view, s, " is in ")
        line = f"None of your notes say how often to {verb}{rest}. The nearest{where}: {s.text.strip()}"
        out.lines.append(line)
        composer_lists._cite(out, view, s, line)  # noqa: SLF001
    return bool(found or near)


def _held(views: list, forms: frozenset[str], obj: list[str]) -> bool:
    """Whether a line speaks of doing this very thing, whose words the ordinary answer quotes ("Feed it at breakfast")."""
    return any(forms & set(s.text.lower().split()) and doings._names(s.text, obj) for v in views for s in v.sentences)  # noqa: SLF001
