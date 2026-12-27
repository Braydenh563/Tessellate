"""The asked slot's span, not the whole cited line (composer audit 2026-12-12
row 14, L-chat-483).

"how much can I squat" over "Gym maxes: squat 80kg, bench 60kg, deadlift
110kg." is "You can squat 80kg."; "how many nights in Kyoto" is the one
"Kyoto 3 nights", and "in total" adds the line's nights up; "where does Jonas
climb" is the clause the verb opens; "is Jonas moving" opens on Yes. "who
wrote Deep Work" is `composer_credit`'s and "am I free on 18 December"
`composer_free`'s. A slot the notes do not hold is not this module's: the
ordinary shapes answer. No model, and the
facts it says reach a model too (`composer_digest.exact`).
"""

from __future__ import annotations

import re

from tessellate.ai import realise, recognise
from tessellate.core.calendar_words import MONTH_ALT_LOWER
from tessellate.core.lazyre import lazy_compile

#: "how much can I squat", "how heavy is my squat", "what is my bench".
_LIFT = lazy_compile(r"^(?:how (?:much|heavy)|what)\s+(?:(can) i (\w+)|(?:is|was) my (\w+)(?: max)?)$")
#: "how many nights in Kyoto", "how many nights in total in Japan", "how many nights in Japan in total".
_COUNT = lazy_compile(r"^how many (\w+) (?:(?:in total|altogether) )?(?:in|at|for) (?:the )?([\w' ]+?)(?: (in total|altogether))?$")
_TOTAL = lazy_compile(r"\b(?:in total|altogether|total)\b")
#: "where does Jonas climb", "where is Jonas moving".
_WHERE = lazy_compile(r"^where (does|did|is|was) ([a-z][\w'-]+(?: [a-z][\w'-]+)?) (\w+)$")
#: "is Jonas moving", "is Jonas moving to Berlin".
_IS_DOING = lazy_compile(r"^(is|was) ([a-z][\w'-]+(?: [a-z][\w'-]+)?) (\w+ing)\b ?(.*)$")
#: "compare rent now and rent in January", "rent now vs rent in January".
_NOW_THEN = lazy_compile(r"^(?:compare )?(?:my |the )?(\w+) now (?:and|vs|versus|with|to) (?:my |the )?\1 (?:in|from) (" + MONTH_ALT_LOWER + r")$")
_MONEY = re.compile(r"([$£€])(\d[\d,]*(?:\.\d+)?)")
#: Where a clause ends: a comma, a stop, "and" before another clause, a dash.
_CLAUSE_END = re.compile(r"\s*(?:[,;.!?]|\s+and\s+|\s+-\s+|$)")


def answer(out, question: str, views: list) -> bool:  # noqa: ANN001
    """Say the asked slot's span and cite its sentence; False when `question`
    asks no slot this reads or no sentence holds it."""
    from tessellate.ai import composer_lists

    q = " ".join((question or "").strip().lower().rstrip("?!.").split())
    for say in (_lift, _count, _where, _is_doing, _now_then):
        if got := say(q, views):
            line, view, sentence = got
            out.lines.append(line)
            composer_lists._cite(out, view, sentence, line)  # noqa: SLF001
            return True
    return False


def quotes(question: str) -> bool:
    """Whether `question` asks a slot answered by quoting the note ("where does book club meet", "is Jonas
    moving"), not one a figure settles: not `composer_digest.exact`'s, so a model reads the notes for it."""
    q = " ".join((question or "").strip().lower().rstrip("?!.").split())
    return bool(_WHERE.match(q) or _IS_DOING.match(q))


def now_and_then(question: str) -> bool:
    """Whether `question` sets an amount now against a month's ("compare rent now and rent in January")."""
    return bool(_NOW_THEN.match(" ".join((question or "").strip().lower().rstrip("?!.").split())))


def _sentences(views: list):  # noqa: ANN202, ANN001
    for view in views:
        for s in view.sentences:
            yield view, s


def _lift(q: str, views: list):  # noqa: ANN202
    m = _LIFT.match(q)
    if not m:
        return None
    word = m.group(2) or m.group(3)
    #: "squat 80kg", "deadlift PR today: 110kg": the weight after the lift's name, within its clause.
    near = re.compile(rf"\b{re.escape(word)}\w*\b", re.I)
    for view, s in _sentences(views):
        if (found := near.search(s.text)) and (weight := _weight_after(s.text, found.end())):
            line = f"You can {word} {weight}." if m.group(1) else f"Your {word} {_verb(q)} {weight}."
            return line, view, s
    return None


def _weight_after(text: str, start: int) -> str:
    """The first mass the recogniser reads within a clause after `start`, as written ("110kg"); "" when none, or when
    masses follow each other bare ("Bench 55 kg 67.5 kg 70 kg" is a table row: the newest column is not the first)."""
    found = [m for m in recognise.measures(text) if m.at >= start]
    for i, m in enumerate(found):
        gap = text[start : m.at]
        if m[0] == "mass" and len(gap) <= 24 and not re.search(r"[\d.,;]", gap):
            bare = i + 1 < len(found) and not text[m.end : found[i + 1].at].strip()
            return "" if bare else text[m.at : m.end].replace(" ", "")
    return ""


def _verb(q: str) -> str:
    return "was" if " was my " in f" {q} " else "is"


def counts(question: str) -> bool:
    """"How many nights in total in Japan": the place's own count, said here."""
    return _COUNT.match(question.lower().strip(" ?.!")) is not None


def _count(q: str, views: list):  # noqa: ANN202
    m = _COUNT.match(q)
    if not m:
        return None
    unit, place = m.group(1), m.group(2).strip()
    total = bool(m.group(3)) or bool(_TOTAL.search(q))
    place = _TOTAL.sub("", place).replace(" in ", " ").strip()
    each = re.compile(rf"\b([A-Z][\w'-]+(?: [A-Z][\w'-]+)?)\W{{0,3}}(\d+)\s+{re.escape(unit.removesuffix('s'))}s?\b")
    own = re.compile(rf"\b{re.escape(place)}\W{{0,3}}(\d+)\s+{re.escape(unit)}\b|\b(\d+)\s+{re.escape(unit)}\s+(?:in|at)\s+{re.escape(place)}\b", re.I)
    for view, s in _sentences(views):
        pairs = each.findall(s.text)
        if not total and (found := own.search(s.text)):
            n = found.group(1) or found.group(2)
            name = next((p for p, _n in pairs if p.lower() == place), place.title())
            return f"You have {n} {unit} in {name}.", view, s
        if len(pairs) > 1 and (place in s.text.lower() or place in (view.title or "").lower()):
            listed = [f"{p} {n}" for p, n in pairs]
            said = realise.listed(listed)
            return f"You have {sum(int(n) for _p, n in pairs)} {unit} in total: {said}.", view, s
    return None


def _clause(text: str, at: int) -> str:
    end = _CLAUSE_END.search(text, at)
    return text[at:end.start()].strip() if end else text[at:].strip()


def _where(q: str, views: list):  # noqa: ANN202
    m = _WHERE.match(q)
    if not m:
        return None
    aux, name, verb = m.groups()
    for view, s in _sentences(views):
        if not re.search(rf"\b{re.escape(name)}\b", s.text, re.I):
            continue
        stem = verb[:-1] if verb.endswith("e") else verb
        if (found := re.search(rf"\b{'is ' if aux in ('is', 'was') else ''}{re.escape(stem)}\w*\b", s.text, re.I)) is None:
            continue
        clause = _clause(s.text, found.start())
        #: A place word after the verb, or it says no where.
        if not re.search(r"\b(?:at|in|to|from|near|on)\b", clause):
            continue
        return f"{_proper(name, s.text)} {clause}.", view, s
    return None


def _is_doing(q: str, views: list):  # noqa: ANN202
    m = _IS_DOING.match(q)
    if not m:
        return None
    aux, name, verb, rest = m.groups()
    for view, s in _sentences(views):
        if not re.search(rf"\b{re.escape(name)}\b", s.text, re.I):
            continue
        if (found := re.search(rf"\b{aux} {re.escape(verb)}\b", s.text, re.I)) is None:
            continue
        clause = _clause(s.text, found.start())
        #: "is Jonas moving to Berlin": every asked word is in the clause, or this is not the yes.
        if not set(rest.split()) <= set(clause.lower().split()):
            continue
        return f"Yes, {_proper(name, s.text)} {clause}.", view, s
    return None


def _now_then(q: str, views: list):  # noqa: ANN202
    """"Rent is $1,800 now and $1,950 from January, $150 more.": the amount a
    line dated by the month gives against the newest one that names no month."""
    m = _NOW_THEN.match(q)
    if not m:
        return None
    word, month = m.groups()
    then, now = _then_and_now(word, month, views)
    if then is None or now is None:
        return None
    a, b = (float(x.group(2).replace(",", "")) for x in (now, then[2]))
    gap = f"{now.group(1)}{abs(b - a):,.0f} {'more' if b > a else 'less'}" if a != b else "the same"
    return f"{word.capitalize()} is {now.group(0)} now and {then[2].group(0)} from {month.capitalize()}, {gap}.", then[0], then[1]


def _then_and_now(word: str, month: str, views: list) -> tuple:
    """The line naming the month with its amount, and the newest amount for
    the word on a line that names no month."""
    said = [(v, s, found) for v, s in _sentences(views) if re.search(rf"\b{re.escape(word)}\b", s.text, re.I) and (found := _MONEY.search(s.text))]
    then = next(((v, s, f) for v, s, f in said if re.search(rf"\b{month}\b", s.text, re.I)), None)
    rest = sorted((x for x in said if x is not then and not _MONTHS.search(x[1].text)), key=lambda x: str(x[0].note.get("created_at") or ""), reverse=True)
    return then, (rest[0][2] if rest else None)


_MONTHS = re.compile(r"\b(?:" + MONTH_ALT_LOWER + r")\b", re.I)


def _proper(name: str, text: str) -> str:
    """The name as the note writes it ("Jonas" for "jonas")."""
    found = re.search(rf"\b{re.escape(name)}\b", text, re.I)
    return found.group(0) if found else name.title()


#: "compare the two X notes", "what changed between the two X notes",
#: "the difference between my two X notes" (2026-10-30 sweep).
_PAIR_LEAD = lazy_compile(
    r"^(?:compare|what(?:'s| is| are)? (?:changed|different|the differences?) between|(?:the )?differences? between) (?:the |my )?two "
)

_PAIR_TAIL = lazy_compile(r"^(?:how (?:do|does) (?:the |my )?two (.+?) (?:differ|compare)|(?:show me )?(?:the |my )?two (.+?) side by side)$")


def pair_subject(q: str) -> str | None:
    """What the two notes are about in "compare the two X notes", else None (composer_slots asks)."""
    said = " ".join(q.lower().split())
    #: "how do my two voice memo ideas differ" is the same pair asked the other way round (L-chat-562).
    if tail := _PAIR_TAIL.match(said):
        return tail.group(1) or tail.group(2)
    lead = _PAIR_LEAD.match(said)
    if not lead:
        return None
    low = lead.string[lead.end():]
    for tail in (" notes", " note", " ones"):
        if low.endswith(tail):
            return low[: -len(tail)]
    return low
