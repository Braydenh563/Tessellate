"""A superlative over a table, a count of what a list holds, and a distance on a named day, worked out from
the lines (R9-10, composer audit round 9). "Which builder was cheapest" names the smallest quote beside the
others, "how many quotes did I get" counts the table's rows, "how many books do I want to read" counts the
list after "Want to read:", and "how far did I run on 8 November" is that day's line, not the whole log."""

from __future__ import annotations

import re

from tessellate.ai import composer, composer_lists, realise, recognise
from tessellate.ai import recognise_questions

_MONEY = re.compile(r"([$£€¥])\s?(\d[\d,]*(?:\.\d+)?)")
_SIZE = {"cheapest": min, "lowest": min, "smallest": min, "dearest": max, "highest": max, "biggest": max, "largest": max, "most expensive": max}
_SUPERLATIVE = re.compile(
    r"^(?:which|what|who)\s+(?:was\s+|is\s+|were\s+|are\s+)?(?:my\s+|the\s+)?(?P<noun>[a-z]+)\s+(?:was|is|were|are)\s+(?:the\s+)?(?P<size>cheapest|dearest|most expensive|lowest|highest|smallest|biggest|largest)$"
)
_HOW_MANY_ROWS = re.compile(r"^how many (?P<noun>[a-z]+) (?:did i get|have i got|have i had|do i have|did i receive|have i collected)$")
_HOW_MANY_WANTED = re.compile(r"^how many (?P<noun>[a-z]+) do i want to (?P<verb>[a-z]+)$")
_HOW_FAR = re.compile(r"^how far did i (?:run|walk|cycle|ride|swim|jog)(?: on (?P<day>\d{1,2}(?:st|nd|rd|th)? [a-z]+|[a-z]+ \d{1,2}(?:st|nd|rd|th)?))?$")
_OUTING_NOUN = {"runs": "run", "run": "run", "walks": "walk", "walk": "walk", "rides": "ride", "ride": "ride", "swims": "swim", "swim": "swim", "jogs": "jog", "jog": "jog"}
_FASTEST = re.compile(r"^(?:what|which) (?:was|is) (?:my|the) (?P<size>fastest|quickest|slowest|longest|shortest|faster|quicker|slower|longer|shorter) (?P<noun>run|walk|ride|swim|jog)$")
#: "which was my faster run" of two is the fastest (L-chat-980).
_SUPER_OF = {"faster": "fastest", "quicker": "quickest", "slower": "slowest", "longer": "longest", "shorter": "shortest"}
_COMPARE_OUTINGS = re.compile(r"^compare (?:my|the) (?:two|2) (?P<noun>runs|walks|rides|swims|jogs)$")
_BEST_IN = re.compile(r"^which (?P<noun>[a-z]+) (?:is|was|would be) (?:the )?(?:best|better|good|nicest|ideal|great) in (?P<month>[a-z]+)$")
_BEST_CUE = re.compile(r"\b(?:best|better|good|nicest|ideal|great|perfect)\b", re.I)
#: "what's my best golf score": the number a note says was shot or scored (L-chat-1894: it answered with golf spending).
_BEST_SCORE = re.compile(
    r"^(?:what(?:'s| is| was| were| are)|whats) (?:my|the) (?P<size>best|top|highest|lowest|worst) (?:(?P<subject>[a-z]+) )?(?P<noun>score|result|round|mark|grade)s?(?: (?:so far|ever|now))?$"
)
_SCORED = re.compile(r"\b(?:shot|scored|carded|score (?:of|was)|got|finished on)\s+(?:an?\s+|a score of\s+)?(?P<n>\d+(?:\.\d+)?)\b(?!\s*(?:%|am|pm|percent))", re.I)
#: In these a lower number is the better one.
_LOW_IS_BEST = frozenset("golf".split())


_SUM_ROW = re.compile(r"\b(?:total|sum|subtotal|grand total)\b", re.IGNORECASE)
_VERBS = {
    "run": ("run", "ran", "running", "jog"), "jog": ("jog", "run", "ran"), "walk": ("walk",), "cycle": ("cycl", "ride", "rode", "bike"),
    "ride": ("ride", "rode", "cycl", "bike"), "swim": ("swim", "swam"),
}


def _blocks(view) -> list[list]:  # noqa: ANN001
    """The list or table lines of a note that carry exactly one amount, in the runs they sit in (a blank line or
    a line of prose ends a run), without a total row: a superlative is taken inside one table or list."""
    content = str(view.note.get("content") or "")
    blocks: list[list] = []
    last = None
    for s in sorted((s for s in view.sentences if s.kind == "item"), key=lambda s: s.start):
        if last is None or content[last.end:s.start].count("\n") > 1:
            blocks.append([])
        blocks[-1].append(s)
        last = s
    return [[s for s in b if len(_MONEY.findall(s.text)) == 1 and not _SUM_ROW.search(_MONEY.sub("", s.text))] for b in blocks]


def _rows(view) -> list:  # noqa: ANN001
    """The rows of the first run in the note with two amounts or more in one currency."""
    for block in _blocks(view):
        if len(block) >= 2 and len({_MONEY.search(s.text).group(1) for s in block}) == 1:
            return block
    return []


def _label(text: str) -> str:
    return _MONEY.sub("", text).strip(" |:-,")


def _superlative(out, q: str, views: list) -> bool:  # noqa: ANN001
    found = _SUPERLATIVE.match(q)
    if not found:
        return False
    noun, pick = found["noun"], _SIZE[found["size"]]
    for view in views:
        rows = _rows(view)
        if len(rows) >= 2 and re.search(rf"\b{re.escape(noun)}s?\b", str(view.note.get("content") or ""), re.I):
            break
    else:
        return False
    best = pick(rows, key=lambda s: float(_MONEY.search(s.text).group(2).replace(",", "")))
    others = ", ".join(s.text.replace("|", "").strip() for s in rows if s is not best)
    sign, amount = _MONEY.search(best.text).groups()
    line = f"{_label(best.text)}, at {sign}{amount} ({others})."
    out.lines.append(line)
    composer_lists._cite(out, view, best, line)  # noqa: SLF001
    return True


def _count_rows(out, q: str, views: list) -> bool:  # noqa: ANN001
    found = _HOW_MANY_ROWS.match(q)
    if not found:
        return False
    stem = composer._stem(found["noun"])  # noqa: SLF001
    for view in views:
        rows = [s for s in view.sentences if s.kind == "item"]
        if len(rows) >= 2 and view.titled and composer._holds(stem, view.title_words):  # noqa: SLF001
            names = [_label(s.text) or s.text for s in rows]
            line = f"{realise.count_word(len(rows)).capitalize()} {found['noun']}, in {composer_lists._title(view)}: {realise.join_items(names)}."  # noqa: SLF001
            out.lines.append(line)
            composer_lists._cite(out, view, rows[0], line)  # noqa: SLF001
            return True
    return False


def _count_wanted(out, q: str, views: list) -> bool:  # noqa: ANN001
    found = _HOW_MANY_WANTED.match(q)
    if not found:
        return False
    label = re.compile(rf"\bwant to {re.escape(found['verb'])}\s*:\s*(?P<list>[^.]+)", re.I)
    for view in views:
        for s in view.sentences:
            if m := label.search(s.text):
                items = [re.sub(r"^and\s+", "", part.strip()) for part in m["list"].split(",") if part.strip()]
                if len(items) >= 2:
                    line = f"{realise.count_word(len(items)).capitalize()} {found['noun']} to {found['verb']}, in {composer_lists._title(view)}: {realise.join_items(items)}."  # noqa: SLF001
                    out.lines.append(line)
                    composer_lists._cite(out, view, s, line)  # noqa: SLF001
                    return True
    return False


def _beside(sentence: str, wanted: re.Match):  # noqa: ANN202
    """The distance in `sentence` nearest the asked day: "Ran 5 km on 7 November and 10 km on 8 November" is
    10 km for the 8th. The one before the day wins a tie. (start, end, figure, unit), or None."""
    near = [(abs(wanted.start() - d[1]) if d[1] <= wanted.start() else d[0] - wanted.end() + 0.5, d) for d in recognise_questions.distances(sentence)]
    return min(near, key=lambda pair: pair[0])[1] if near else None


def _says_verb(sentence: str, title: str, verb: str) -> bool:
    return any(stem in f"{sentence} {title}".lower() for stem in _VERBS.get(verb, (verb,)))


def _how_far(out, q: str, views: list) -> bool:  # noqa: ANN001
    found = _HOW_FAR.match(q)
    if not found or not found["day"]:
        return False
    parts = re.sub(r"(?<=\d)(?:st|nd|rd|th)", "", found["day"]).split()
    wanted = re.compile(rf"\b{re.escape(parts[0])}\s+{re.escape(parts[1])}\b", re.I)
    verb = q.split()[4]
    dated = False
    for view in views:
        for s in view.sentences:
            hit = wanted.search(s.text)
            dated = dated or bool(hit and recognise_questions.distances(s.text))
            d = _beside(s.text, hit) if hit and _says_verb(s.text, str(view.title or ""), verb) else None
            if d:
                line = f"{d[2]} {d[3]} on {found['day']} ({composer_lists._title(view)})."  # noqa: SLF001
                out.lines.append(line)
                composer_lists._cite(out, view, s, line)  # noqa: SLF001
                return True
    if dated:
        #: A distance is on that day, but not for this verb: said, not borrowed from the other one.
        out.lines.append(f"Your notes do not say how far you {verb} on {found['day']}.")
    return dated

def _pace(seconds: float, metres: float) -> str:
    minutes, rest = divmod(round(seconds / (metres / 1000)), 60)
    return f"{minutes}:{rest:02d} a km"


def _outings(views: list, verb: str) -> list[tuple]:
    """Each sentence that says one distance and one time for `verb`: (label, distance, time, pace, metres, seconds,
    view, sentence). The label is the words between them ("on 1 November in" is "1 November")."""
    found = []
    for view in views:
        for s in view.sentences:
            made = recognise.measures(s.text)
            lengths, times = [m for m in made if m[0] == "length"], [m for m in made if m[0] == "time"]
            if len(lengths) != 1 or len(times) != 1 or lengths[0].end > times[0].at or not _says_verb(s.text, str(view.title or ""), verb):
                continue
            label = s.text[lengths[0].end:times[0].at].strip().removeprefix("on ").removesuffix(" in").strip()
            #: "Ran 5 km in 26 minutes on 17 December": the day after the time names it (L-chat-980).
            label = s.text[times[0].end:].strip(" .").removeprefix("on ").strip() if label in ("", "in") else label
            found.append((label or str(view.title or ""), s.text[lengths[0].at:lengths[0].end], s.text[times[0].at:times[0].end],
                          _pace(times[0][1], lengths[0][1]), lengths[0][1], times[0][1], view, s))
    return found


def _fastest(out, q: str, views: list) -> bool:  # noqa: ANN001
    found = _FASTEST.match(q)
    runs = _outings(views, found["noun"]) if found else []
    if len(runs) < 2:
        return False
    size = _SUPER_OF.get(found["size"], found["size"])
    pick = {"fastest": lambda r: r[5] / r[4], "quickest": lambda r: r[5] / r[4], "slowest": lambda r: -r[5] / r[4],
            "longest": lambda r: -r[4], "shortest": lambda r: r[4]}[size]
    label, dist, took, pace, _m, _s, view, s = min(runs, key=pick)
    quick = size in ("fastest", "quickest", "slowest")
    line = f"{label}: {dist} in {took}" + (f" ({pace}), the {'faster' if size != 'slowest' else 'slower'} pace." if quick else ".")
    out.lines.append(line)
    composer_lists._cite(out, view, s, line)  # noqa: SLF001
    return True


def _compare_outings(out, q: str, views: list) -> bool:  # noqa: ANN001
    found = _COMPARE_OUTINGS.match(q)
    runs = _outings(views, _OUTING_NOUN[found["noun"]]) if found else []
    if len(runs) != 2:
        return False
    for label, dist, took, pace, _m, _s, view, s in runs:
        line = f"{label}: {dist} in {took} ({pace})."
        out.lines.append(line)
        composer_lists._cite(out, view, s, line)  # noqa: SLF001
    quicker, longer = min(runs, key=lambda r: r[5] / r[4]), max(runs, key=lambda r: r[4])
    out.lines.append(
        f"The {quicker[0]} {found['noun'][:-1]} was both faster and longer." if quicker is longer
        else f"The {quicker[0]} {found['noun'][:-1]} was faster; the {longer[0]} {found['noun'][:-1]} was longer."
    )
    return True


def _best_in(out, q: str, views: list) -> bool:  # noqa: ANN001
    """"Which holiday is better in April": the line of a note about holidays that says it is best that month."""
    found = _BEST_IN.match(q)
    month = recognise_questions.months_named(found["month"].capitalize()) if found else []
    if not month:
        return False
    noun = re.compile(rf"\b{re.escape(found['noun'])}s?\b", re.I)
    cued = [(v, s) for v in views if noun.search(str(v.note.get("content") or "")) for s in v.sentences if _BEST_CUE.search(s.text) and recognise_questions.months_named(s.text)]
    if not cued:
        return False
    for view, s in cued:
        if month[0] in recognise_questions.months_named(s.text):
            head = s.text.split(":", 1)[0].strip() if ":" in s.text[:30] else ""
            line = f"{head or composer_lists._title(view)} is best in {found['month'].capitalize()} ({composer_lists._title(view)})."  # noqa: SLF001
            out.lines.append(line)
            composer_lists._cite(out, view, s, line)  # noqa: SLF001
            return True
    out.lines.append(f"No {found['noun']} in your notes is said to be best in {found['month'].capitalize()}.")
    composer_lists._cite(out, cued[0][0], cued[0][1], out.lines[-1])  # noqa: SLF001
    return True


def _best_score(out, q: str, views: list) -> bool:  # noqa: ANN001
    """"What's my best golf score": every score a note on the subject says, the best one said first with the line
    that holds it; golf's best is its lowest."""
    found = _BEST_SCORE.match(q)
    if not found:
        return False
    subject = found["subject"] or ""
    about = re.compile(rf"\b{re.escape(subject)}\b", re.I) if subject else None
    scored = [(float(m["n"]), v, s) for v in views if not about or about.search(str(v.note.get("content") or "")) for s in v.sentences for m in [_SCORED.search(s.text)] if m]
    if not scored:
        return False
    #: The lowest is the best golf score and the worst of any other.
    low = (subject in _LOW_IS_BEST) != (found["size"] in ("lowest", "worst"))
    n, view, s = (min if low else max)(scored, key=lambda row: row[0])
    said = f"{n:g}"
    what = f"{subject} {found['noun']}".strip()
    head = f"Your {found['size']} {what} is {said}" if len(scored) > 1 else f"The only {what} in your notes is {said}"
    line = f"{head}: “{s.text.strip().rstrip('.')}” ({composer_lists._title(view)})."  # noqa: SLF001
    out.lines.append(line)
    composer_lists._cite(out, view, s, line)  # noqa: SLF001
    return True


_MOST_OF = re.compile(r"^(?:what|which)(?:'s| is| was)? (?:my |the )?(?P<size>cheapest|dearest|most expensive|lowest|highest|smallest|biggest|largest) (?P<noun>[a-z]{3,})$")
_FIGURE = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?(?![\w.]*\d)")


def _most_of_note(out, q: str, views: list) -> bool:  # noqa: ANN001
    """"what is my cheapest subscription": the note titled for the noun, whose lines each say one figure
    with no currency sign ("iCloud is 4.50 a month"), ranked (L-chat-980)."""
    found = _MOST_OF.match(q)
    if not found:
        return False
    noun = found["noun"].rstrip("s")
    for view in views:
        units = [(t, s) for s in view.sentences for t in re.split(r"(?<=[.!?])\s+", s.text)]
        rows = [(float(f[0].replace(",", "")), t, s) for t, s in units if len(f := _FIGURE.findall(t)) == 1]
        if len(rows) >= 2 and re.match(rf"{re.escape(noun)}s?\b", str(view.title or ""), re.I):
            value, said, best = _SIZE[found["size"]](rows, key=lambda r: r[0])
            if sum(1 for r in rows if r[0] == value) == 1:
                line = f"{said.strip().rstrip('.')}, the {found['size']} in your {view.title} note."
                out.lines.append(line)
                composer_lists._cite(out, view, best, line)  # noqa: SLF001
                return True
    return False


def answer(out, asked: str, views: list) -> bool:  # noqa: ANN001
    """Say the superlative, the count or the day's distance; False when `asked` is none of these."""
    q = " ".join(composer_lists._q(asked).lower().split())  # noqa: SLF001
    return _superlative(out, q, views) or _most_of_note(out, q, views) or _count_rows(out, q, views) or _count_wanted(out, q, views) or _how_far(out, q, views) or _fastest(out, q, views) or _compare_outings(out, q, views) or _best_in(out, q, views) or _best_score(out, q, views)
