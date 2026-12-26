"""A question set against another, and one that goes on from the last (L-chat-3660).

"More work notes or garden notes" is two plans read by the same reader, the second filled in from the first. "And which
is the longest?" is a plan read with nothing but its own words, laid over the plan before it (`_over`)."""

from __future__ import annotations

import re
from dataclasses import replace

from tessellate.ai import query_read as qr
from tessellate.ai.query_kinds import KINDS, Book
from tessellate.ai.query_read import Cond, Plan

_CUE = re.compile(r"\b(?:compare[ds]?|comparison|versus|vs|more|fewer|less|against|longer|bigger|larger|shorter|smaller|which (?:is|has|do i have)|difference between|better)\b")
_JOINS = re.compile(r" (?:compare[ds]? (?:to|with|against)|versus|vs|against|or|than|and|with|to) ")
_ASIDE = re.compile(r"^(?:how (?:does|do|did) |compare[ds]? |(?:do|did|have|are|is|has) (?:i|there|we) (?:have |got |write |wrote |written |made |make )?|(?:what is )?(?:the )?(?:number|count) of |(?:what is )?(?:the )?difference (?:between|in) |which (?:is|has|do i have) (?:the )?(?:more|most|longer|bigger|larger|shorter|smaller|less|fewer)?|what is (?:the )?(?:more|longer|bigger|larger|shorter|smaller|difference between)|(?:more|fewer|less|longer|bigger|larger|shorter|smaller) |(?:of |in |for |,|\|) ?)+")
#: What the kinds of place a thing can be in are: a new one said takes the place of the last.
_PLACES = frozenset({"about", "category", "tags", "space", "group_name", "folder", "", "file_type", "mime", "priority"})
_BY_WORDS = re.compile(r"\b(?:more|fewer|less|the most|(?:how many|(?:total )?(?:number|amount) of)) words\b|\b(?:the )?word ?counts?(?: of| for| in)?\b")
_BIGGER = re.compile(r"^(?:is|are) (?:my |the )|\b(?:bigger|larger|smaller|longer|shorter)(?= than\b)")
_THOSE = re.compile(r"\b(?:those|them|these|of which|which of|ones? (?:that|with|in|from)|only|just the|out of)\b")
_INSTEAD = re.compile(r"^\W*(?:and |ok |sorry |actually |no[, ]+)*(?:what about|how about|and|no\b|i (?:meant|mean)|sorry|actually|now)\b|\binstead\b")
_SPLIT = re.compile(r"^\W*(?:and |now |then |ok )*(?:(?:split|group|break|sort)(?:ed)?(?: (?:it|them|that|those))?(?: up| down)? )?(?:by|per) \w+(?: \w+)?$")
_SHOW = re.compile(r"\b(?:list|show|which|name|what are|see|who|give)\b")


def _names_two(text: str, book: Book) -> Plan | None:
    """"Which is longer, Deep Work or Atomic Habits": two things by name, measured by their own size."""
    from tessellate.ai import query_tell

    found = {row["_open"]: (kind, row, text.find(title), title) for kind, row, title in _all_whole(text, book, query_tell)}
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


def _all_whole(text: str, book: Book, query_tell) -> list:  # noqa: ANN001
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
_WHICH_HOLDS = re.compile(r"\bwhich (?:one |space|categor(?:y|ies)|tag|folder|group)s? ?(?:(?:has|have|holds?|got) (?:got )?(?:the )?(?P<more>more|most|fewer|fewest|less|least) (?P<what>\w+)|is (?:the )?(?:bigger|larger|smaller|fuller)(?: one)?)[ ,:]+(?P<a>[^,]+?),? or (?P<b>.+)$")


def against(text: str, book: Book, before: Plan | None) -> Plan | None:
    """Two sides set against each other, or two kinds counted together."""
    cue = _CUE.search(text)
    both = re.search(r"\bhow many|number of|total|count\b", text) and " and " in text and not cue
    if not cue and not both:
        return None
    if cue and (named := _names_two(text, book)) is not None:
        return named
    if cue and re.search(r"\b(?:more|fewer|less|longer|bigger|larger|shorter|smaller) than (?:\w+ )?(?:\d|a |an |one|two|three)", text):
        return None
    #: What is compared, said once for both sides: "more words in", "the word count of".
    words = bool(_BY_WORDS.search(text))
    body = _ASIDE.sub("", _BIGGER.sub(" ", _BY_WORDS.sub(" ", text) if words else text).strip()).strip()
    if named := _WHICH_HOLDS.search(body):
        what = named["what"] or "notes"
        body = f"{what} in {named['a']} or {what} in {named['b']}"
    body = re.sub(r"\b(?:did i (?:write|make) (?:more|fewer|less)|write more|the most|more often|total number of|how many|(?:do|did) i have|are there)\b", " ", body)
    for joint in _JOINS.finditer(body):
        if joint.group(0).strip() in ("and", "with", "to") and cue and not re.search(r"\bcompare|difference|comparison|better", text):
            continue
        sides = _both_sides(body[: joint.start()], body[joint.end():], book)
        if sides is None:
            continue
        a, b = sides
        if both:
            if a.kind == b.kind or a.conds or b.conds:
                continue
            return Plan(a.kind, agg="both", sides=(replace(a, agg="count"), replace(b, agg="count")))
        if (a.kind, a.part, a.conds) != (b.kind, b.part, b.conds):
            least = bool(re.search(r"\b(?:fewer|less)\b", text))
            measure = "words" if (words or re.search(r"\blonger\b", text)) and a.kind == b.kind and "words" in book.fields(a.kind) else ""
            agg = "sum" if measure else "count"
            return Plan(a.kind, agg="against", sides=(replace(a, agg=agg, measure=measure, sort="", limit=None), replace(b, agg=agg, measure=measure, sort="", limit=None)), down=not least)
    return None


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
    if not b_named:
        have = {c.key for c in two.conds} | (_PLACES if any(c.key in _PLACES for c in two.conds) else set())
        two = replace(two, conds=(*(c for c in one.conds if c.key not in have), *two.conds))
    return one, two


def go_on(text: str, book: Book, before: Plan, said: list[str]) -> Plan | None:
    """The question laid over the one before it, or None where it starts afresh."""
    if _SPLIT.match(text):
        said = []  # "by category" names how to split the last answer, not a kind of thing
    follows = qr._GO_ON.search(text) or len(text.split()) <= 5 and not said
    base = before.sides[0] if before.sides else before
    own = [k for k in said if k != base.kind]
    if not follows or said and not _THOSE.search(text) and not (own == [] and _INSTEAD.search(text)) and not qr._LEAD.match(text).group(0).strip():
        return None
    if own and not _THOSE.search(text) and re.search(r"^\W*(?:and |what about |how about |ok )*(?:the |my )?\w+$", text):
        return _of_another(text, book, before, own[0])
    trimmed = re.sub(r"\b(?:those|them|these|the rest|instead|again|the ones?|ones?|is that|are they|of which|which of|out of)\b", " ", qr._LEAD.sub("", text)).strip()
    trimmed = qr.dated(trimmed)
    one = qr._Reading(trimmed, KINDS[base.kind], book, base)
    plan = one.read()
    if one.words.left() or one.unknown is not None:
        return None
    if not (plan.conds or plan.agg or plan.sort or plan.group or plan.part):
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
    keys = {c.key for c in plan.conds}
    if _THOSE.search(text) and not re.search(r"\bi mean", text):
        same = {(c.key, c.op) for c in plan.conds if c.op in ("true", "false", "within")}
        return (*(c for c in base.conds if (c.key, c.op) not in same), *plan.conds)
    gone = set(keys)
    if any(c.key in _PLACES and c.op in ("is", "any", "says", "quotes") for c in plan.conds):
        gone |= _PLACES if _INSTEAD.search(text) or len(text.split()) <= 3 else set()
    if any(c.op == "within" for c in plan.conds):
        gone |= {c.key for c in base.conds if c.op == "within"}
    return (*(c for c in base.conds if c.key not in gone), *plan.conds)


def _over(base: Plan, plan: Plan, text: str) -> Plan:
    out = replace(base, conds=_conds(base, plan, text), part=plan.part or base.part, tells=(), name="", sides=())
    if base.agg == "tell":
        out = replace(out, agg="", conds=plan.conds)
    if plan.group:
        return replace(out, group=plan.group, agg=plan.agg if plan.measure else base.agg if base.group else "count", measure=plan.measure or (base.measure if base.group else ""), sort="", limit=None, skip=0)
    if plan.sort and base.group:
        return replace(out, sort=plan.sort, down=plan.down, limit=plan.limit, skip=plan.skip)
    if plan.sort:
        measured = plan.measure != "notes"
        return replace(out, agg="", group="", sort=plan.sort, down=plan.down, limit=plan.limit, skip=plan.skip, measure=plan.measure if measured else "")
    if plan.agg:
        measure = plan.measure
        if plan.agg == "average" and base.agg in ("sum", "average", "median") and base.measure:
            measure = base.measure
        return replace(out, agg=plan.agg, measure=measure, group="", sort="", limit=None, skip=0)
    if _SHOW.search(text) or not _INSTEAD.search(text) and _THOSE.search(text):
        return replace(out, agg="", group="", measure="", sort="" if base.limit == 1 else base.sort, limit=None if base.limit == 1 else base.limit)
    return out
