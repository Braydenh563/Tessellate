"""A question set against another, and one that goes on from the last (L-chat-3660).

"More work notes or garden notes" is two plans read by the same reader, the second filled in from the first. "And which
is the longest?" is a plan read with nothing but its own words, laid over the plan before it (`_over`)."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import replace

from tessellate.ai import query_read as qr
from tessellate.ai import query_tell
from tessellate.ai.query_kinds import KINDS, Book
from tessellate.ai.query_read import Cond, Plan

_CUE = re.compile(r"\b(?:compare[ds]?|comparison|versus|vs|more|fewer|less|against|longer|bigger|larger|shorter|smaller|which (?:is|has|do i have)|difference between|better)\b")
_JOINS = re.compile(r" (?:compare[ds]? (?:to|with|against)|versus|vs|against|or|than|and|with|to) ")
_ASIDE = re.compile(r"^(?:how (?:does|do|did) |compare[ds]? |(?:do|did|have|are|is|has) (?:i|there|we) (?:have |got |write |wrote |written |made |make )?|(?:what is )?(?:the )?(?:number|count) of |(?:what is )?(?:the )?difference (?:between|in) |which (?:is|has|do i have) (?:the )?(?:more|most|longer|bigger|larger|shorter|smaller|less|fewer)?|what is (?:the )?(?:more|longer|bigger|larger|shorter|smaller|difference between)|(?:more|fewer|less|longer|bigger|larger|shorter|smaller) |(?:of |in |for |,|\|) ?)+")
#: What the kinds of place a thing can be in are: a new one said takes the place of the last.
_PLACES = frozenset({"about", "category", "tags", "space", "group_name", "folder", "", "file_type", "mime", "priority"})
_BY_WORDS = re.compile(r"\b(?:more|fewer|less|the most|(?:how many|(?:total )?(?:number|amount) of)) words\b|\b(?:the )?word ?counts?(?: of| for| in)?\b")
_BIGGER = re.compile(r"^(?:is|are) (?:my |the )|\b(?:bigger|larger|smaller|longer|shorter)(?= than\b)")
#: How a follow-on opens, and the words that say it goes on from the last.
_LEAD = re.compile(r"^\W*(?:and |but |also |now |ok(?:ay)? |no[, ]+|nah[, ]+|actually |sorry |wait )*(?:i (?:meant|mean) |what about |how about |and |the |only |just )*")
_GO_ON = re.compile(r"^\W*(?:and|what about|how about|now|no\b(?! \w+s\b)|i mean|i meant|only|just|which (?:one|of|is|ones)|out of|of (?:those|them|these)|actually|sorry|but|also|same|sort|order|group|split)\b|\b(?:those|them|these|that|it|ones?|they|the rest|others?)\b")
_THOSE = re.compile(r"\b(?:those|them|these|of which|which of|ones? (?:that|with|in|from)|only|just the|out of)\b")
_INSTEAD = re.compile(r"^\W*(?:and |ok |sorry |actually |no[, ]+)*(?:what about|how about|and|no\b|i (?:meant|mean)|sorry|actually|now)\b|\binstead\b")
_SPLIT = re.compile(r"^\W*(?:and |now |then |ok )*(?:(?:split|group|break|sort)(?:ed)?(?: (?:it|them|that|those))?(?: up| down)? )?(?:by|per) \w+(?: \w+)?$")
_SHOW = re.compile(r"\b(?:list|show|which|name|what are|see|who|give)\b")


def _names_two(text: str, book: Book) -> Plan | None:
    """"Which is longer, Deep Work or Atomic Habits": two things by name, measured by their own size."""
    found = {row["_open"]: (kind, row, text.find(title), title) for kind, row, title in _all_whole(text, book)}
    if len(found) != 2:
        return None
    (a, one, at, first), (b, two, then, second) = found.values()
    words = qr._Words(text)
    for title in (first, second):
        words.take(re.compile(re.escape(title)))
    words.take(r"which (?:one )?is|what is")
    words.take(r"longer|bigger|larger|shorter|smaller|the longest|the biggest|heavier")
    sizes = KINDS[a].size, KINDS[b].size
    if words.left() or not all(sizes) or book.fields(a)[sizes[0]].type != book.fields(b)[sizes[1]].type:
        return None
    least = bool(re.search(r"\b(?:shorter|smaller|less)\b", text))
    sides = [Plan(kind, agg="tell", tells=(KINDS[kind].size,), name=row["_open"]) for kind, row, _ in sorted(((a, one, at), (b, two, then)), key=lambda s: s[2])]
    return Plan(a, agg="against", sides=tuple(sides), measure=sizes[0], down=not least)


def _all_whole(text: str, book: Book) -> list:
    taken, out = text, []
    for title, kind, row in query_tell._titles(book):
        if title in taken and re.search(rf"(?<!\w){re.escape(title)}(?!\w)", taken):
            taken = re.sub(rf"(?<!\w){re.escape(title)}(?!\w)", "|", taken)
            out.append((kind, row, title))
    return out


def _side(text: str, book: Book, kind: str) -> tuple[Plan, bool] | None:
    """(the side as a plan, whether it named its kind), or None where it is not all read."""
    said = [key for _, key in qr._kinds_said(text)]
    if kind and set(said) <= {"tag", "category", "space"}:
        said = [kind, *said]
    best, _ = qr._best(qr.dated(text), book, [*said, kind] if kind else said)
    if best is None:
        return None
    plan = best.plan
    return (plan, best.named) if plan.conds or plan.part or best.named else None


#: "Which space has more notes, Studio or Personal": the two are places the things are in.
_WHICH_HOLDS = re.compile(r"\bwhich (?:one |space|categor(?:y|ies)|tag|folder|group)s? ?(?:(?:has|have|holds?|got) (?:got )?(?:the )?(?P<more>more|most|fewer|fewest|less|least) (?P<what>\w+)|is (?:the )?(?:bigger|larger|smaller|fuller)(?: one)?)[ ,:]+(?P<a>[^ ,:][^,]*?),? or (?P<b>.+)")


def _body(text: str) -> tuple[str, bool]:
    """What is compared, with the asking taken off it, and whether it is by words: "more words in", "the word count of"."""
    words = bool(_BY_WORDS.search(text))
    body = _ASIDE.sub("", _BIGGER.sub(" ", _BY_WORDS.sub(" ", text) if words else text).strip()).strip()
    if named := _WHICH_HOLDS.search(body):
        what = named["what"] or "notes"
        body = f"{what} in {named['a']} or {what} in {named['b']}"
    return re.sub(r"\b(?:did i (?:write|make) (?:more|fewer|less)|write more|the most|more often|total number of|how many|(?:do|did) i have|are there)\b", " ", body), words


def against(text: str, book: Book, before: Plan | None) -> Plan | None:
    """Two sides set against each other, or two kinds counted together."""
    if not _CUE.search(text):
        both = re.search(r"\bhow many|number of|total|count\b", text) and " and " in text
        return _added_up(text, book) if both else None
    if (named := _names_two(text, book)) is not None:
        return named
    if re.search(r"\b(?:more|fewer|less|longer|bigger|larger|shorter|smaller) than (?:\w+ )?(?:\d|a |an |one|two|three)", text):
        return None
    body, words = _body(text)
    listed = re.search(r"\bcompare|difference|comparison|better", text)
    for a, b in _split_sides(body, book, () if listed else ("and", "with", "to")):
        if (a.kind, a.part, a.conds) != (b.kind, b.part, b.conds):
            by_words = (words or "longer" in text.split()) and a.kind == b.kind and "words" in book.fields(a.kind)
            shape = {"agg": "sum" if by_words else "count", "measure": "words" if by_words else "", "sort": "", "limit": None}
            return Plan(a.kind, agg="against", sides=(replace(a, **shape), replace(b, **shape)), down=not re.search(r"\b(?:fewer|less)\b", text))
    return None


def _added_up(text: str, book: Book) -> Plan | None:
    """"How many notes and reminders": two kinds, each counted."""
    for a, b in _split_sides(_body(text)[0], book):
        if a.kind != b.kind and not a.conds and not b.conds:
            return Plan(a.kind, agg="both", sides=(replace(a, agg="count"), replace(b, agg="count")))
    return None


def _split_sides(body: str, book: Book, but: tuple[str, ...] = ()) -> Iterator[tuple[Plan, Plan]]:
    """Every way the words part into two sides that are both read."""
    for joint in _JOINS.finditer(body):
        if joint.group(0).strip() not in but and (sides := _both_sides(body[: joint.start()], body[joint.end():], book)) is not None:
            yield sides


def _both_sides(left: str, right: str, book: Book) -> tuple[Plan, Plan] | None:
    """Each side read, the kind and the place said once going for both: "notes in Kitchen" and "Reading"."""
    said = [key for _, key in qr._kinds_said(f"{left} | {right}")]
    kind = next((k for k in said if k not in ("tag", "category", "space")), "note")
    a, b = _side(left, book, kind), _side(right, book, kind)
    if a is None or b is None:
        return None
    (one, a_named), (two, b_named) = a, b
    if one.conds and not two.conds and not b_named:
        return None
    if not a_named and b_named and two.kind != one.kind:
        one = replace(one, kind=two.kind)
    #: "Notes in Kitchen this month and Reading": what the second side leaves unsaid is the first's.
    return one, two if b_named else _filled(two, one)


def _filled(plan: Plan, first: Plan) -> Plan:
    have = {c.key for c in plan.conds}
    if have & _PLACES:
        have |= _PLACES
    return replace(plan, conds=(*(c for c in first.conds if c.key not in have), *plan.conds))


#: "What is pinned" is a whole question, short as it is, and no part of the last one's answer.
_WHOLE = re.compile(r"^what(?: is|s|'s| are)(?: still)? (?:pinned|favou?rited|overdue|late|due|archived|untagged|uncategori[sz]ed)$")


def _follows(text: str, said: list[str], own: list[str]) -> bool:
    """Whether the question leans on the one before it: a short one naming no kind, or one that says "those" or "what about"."""
    if not said:
        return bool(_GO_ON.search(text)) or len(text.split()) <= 5
    leans = _THOSE.search(text) or not own and _INSTEAD.search(text) or _LEAD.match(text).group(0).strip()
    return bool(leans and _GO_ON.search(text))


def go_on(text: str, book: Book, before: Plan, said: list[str]) -> Plan | None:
    """The question laid over the one before it, or None where it starts afresh."""
    if _WHOLE.match(text):
        return None
    if _SPLIT.match(text):
        said = []  # "by category" names how to split the last answer, not a kind of thing
    base = before.sides[0] if before.sides else before
    own = [k for k in said if k != base.kind]
    if not _follows(text, said, own):
        return None
    if own and not _THOSE.search(text) and re.search(r"^\W*(?:and |what about |how about |ok )*(?:the |my )?\w+$", text):
        return _of_another(text, book, before, own[0])
    trimmed = re.sub(r"\b(?:those|them|these|the rest|instead|again|the ones?|ones?|is that|are they|of which|which of|out of)\b", " ", _LEAD.sub("", text)).strip()
    trimmed = qr.dated(trimmed)
    one = qr._Reading(trimmed, KINDS[base.kind], book, base)
    plan = one.read()
    if one.words.left() or one.unknown is not None:
        return None
    if plan == Plan(base.kind):
        return replace(base, agg="", group="", measure="", tells=(), name="") if _SHOW.search(text) and base.agg != "tell" else None
    return _over(base, plan, text)


def _of_another(text: str, book: Book, before: Plan, kind: str) -> Plan:
    """"How many notes" then "and documents": the same figure of another kind."""
    fields = book.fields(kind)
    return Plan(kind, conds=tuple(c for c in before.conds if c.key in fields), agg=before.agg if before.agg in ("count", "sum", "average", "median") else "", measure=before.measure if before.measure in fields else "")


def _conds(base: Plan, plan: Plan, text: str) -> tuple[Cond, ...]:
    """What was asked before with what is asked now: a new place or date takes the last one's place, unless it is "of those"."""
    if not plan.conds:
        return base.conds
    if _THOSE.search(text) and not re.search(r"\bi mean", text):
        same = {(c.key, c.op) for c in plan.conds if c.op in ("true", "false", "within")}
        return (*(c for c in base.conds if (c.key, c.op) not in same), *plan.conds)
    return (*_not_replaced(base, plan, text), *plan.conds)


def _not_replaced(base: Plan, plan: Plan, text: str) -> Iterator[Cond]:
    keys = {c.key for c in plan.conds}
    placed = any(c.key in _PLACES and c.op in ("is", "any", "says", "quotes") for c in plan.conds)
    if placed and (_INSTEAD.search(text) or len(text.split()) <= 3):
        keys |= _PLACES
    dated = any(c.op == "within" for c in plan.conds)
    return (c for c in base.conds if c.key not in keys and not (dated and c.op == "within"))


def _days_tells(plan: Plan) -> tuple[str, ...]:
    """Which days were asked for (listed, missed, all, a share), which only a count of days carries on."""
    return plan.tells if plan.agg == "days" else ()


def _over(base: Plan, plan: Plan, text: str) -> Plan:
    out = replace(base, conds=_conds(base, plan, text), part=plan.part or base.part, tells=_days_tells(base), name="", sides=())
    if base.agg == "tell":
        out = replace(out, agg="", conds=plan.conds)
    if plan.group:
        return _grouped(out, base, plan)
    if plan.sort:
        out = replace(out, sort=plan.sort, down=plan.down, limit=plan.limit, skip=plan.skip)
        return out if base.group else replace(out, agg="", measure=plan.measure if plan.measure != "notes" else "")
    if plan.agg:
        same = plan.agg == "average" and base.agg in ("sum", "average", "median") and base.measure
        return replace(out, agg=plan.agg, tells=_days_tells(plan), measure=same or plan.measure, group="", sort="", limit=None, skip=0)
    if _SHOW.search(text) or not _INSTEAD.search(text) and _THOSE.search(text):
        out = replace(out, agg="", group="", measure="")
        return replace(out, sort="", limit=None) if base.limit == 1 else out
    return out


def _grouped(out: Plan, base: Plan, plan: Plan) -> Plan:
    """"By month": the figure of the last split goes on, and a list is counted."""
    out = replace(out, group=plan.group, sort="", limit=None, skip=0)
    if plan.measure:
        return replace(out, agg=plan.agg, measure=plan.measure)
    return replace(out, agg=base.agg, measure=base.measure) if base.group else replace(out, agg="count", measure="")
