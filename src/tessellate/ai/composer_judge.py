"""Yes or no and judgement asks, answered from the figures and lines the notes hold (L-chat-943).

"did I apply to pwc" leads Yes, or "Your notes do not say"; "can I afford the corolla" sets the price
against the budget line; "is my golf getting better" gives the difference between the first and last
figure, with their days; "who owes me money" reads lent, owes and borrowed lines; "should I cover the
thursday shift" says the notes do not decide, then shows the line. Each reads only what a note says: with
no matching line the reply is left as the composer wrote it."""

from __future__ import annotations

import re

from tessellate.ai import realise
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import SENTENCE_END

_DID = lazy_compile(r"^(?:did|have|has)\s+(?:i|we)\s+(?P<verb>[a-z]+?)(?:ed|d)?\s+(?:to|for|with|at|on|from)?\s*(?:the\s+|a\s+|my\s+)?(?P<what>[^?]+?)\s*\??$", re.I)
_AFFORD = lazy_compile(r"^(?:can|could|do|will)\s+(?:i|we)\s+(?:really\s+)?afford\s+(?:the\s+|a\s+|my\s+)?(?P<what>[^?]+?)\s*\??$", re.I)
_TREND = lazy_compile(r"^(?:is|are)\s+(?:my|the|our)\s+(?P<what>[a-z][a-z ]*?)\s+(?:getting|going|looking|trending)?\s*(?P<dir>better|worse|up|down|improving|slipping|increasing|decreasing)\s*\??$", re.I)
_OWES = lazy_compile(r"^who\s+(?:still\s+)?(?:owes|owe)\s+(?:me|us)(?:\s+(?:any\s+)?(?:money|cash))?\s*\??$", re.I)
_SHOULD = lazy_compile(r"^should\s+(?:i|we)\s+(?P<rest>[^?]+?)\s*\??$", re.I)
_NUM = lazy_compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(?![\w])")
_DAY = lazy_compile(r"\b(\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2})\b", re.I)
_LENT = lazy_compile(r"\b(?:lent|loaned)\s+(?P<who>[A-Z][a-z]+)\s+(?P<amt>[$£€]?\d[\d,.]*(?:\s*(?:dollars|pounds|euros|bucks|usd|gbp|eur))?)", re.I)
_OWE = lazy_compile(r"\b(?P<who>[A-Z][a-z]+)\s+owes\s+(?:me|us)\s+(?P<amt>[$£€]?\d[\d,.]*(?:\s*(?:dollars|pounds|euros|bucks|usd|gbp|eur))?)", re.I)
_HOWMUCH = lazy_compile(r"^how much (?:is|are|does|do|was|will)\s+(?:my\s+|the\s+|our\s+)?(?P<what>[^?]+?)(?:\s+(?:cost|come to|come in at))?\s*\??$", re.I)
_GIFT = lazy_compile(r"^what should\s+(?:i|we)\s+(?:get|buy|give|bring)\s+(?P<who>[^?]+?)\s*\??$", re.I)
_DOING = lazy_compile(r"^what(?:'s|\s+is|\s+has)\s+(?P<who>[A-Za-z]+)\s+(?:doing|up to)\s*\??$", re.I)
_WISH = lazy_compile(r"\b(?:wants?|wish(?:es)?|likes?|loves?|would like|needs?|is into|asked for)\b", re.I)
_DATEISH = lazy_compile(r"\d+(?:st|nd|rd|th)\b|\b(?:on|by|until|before)\s+the\s+\d+|\b\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)", re.I)
_NOT_DONE = lazy_compile(r"\b(?:not|never|no|if|would|might|maybe|will|plan(?:s|ning)?|going to|want to|need to|should|to do|todo|yet)\b|n't\b|\[ \]", re.I)
_STOP = frozenset("the a an my our to of for in on at and or is are was i we it this that do did can should would".split())


#: The fixed words this module writes; `composer_phrases` adds them to the closed list the traceability test holds every template to.
PHRASES = {
    "judge_yes": "Yes. ", "judge_no": "No. ", "judge_unsaid": "Your notes do not say.", "judge_undecided": "Your notes do not decide that. They say: ",
    "judge_from": " From your ", "judge_bold": "**", "judge_note": " note.", "judge_stop": ".", "judge_space": " ",
}


def _t(key: str) -> tuple:
    return ("template", PHRASES[key])


def _q(note: dict, line: str) -> list[tuple]:
    """The note's own line as a quote (a full stop is added as a template when it has none)."""
    return [("quote", line, note["id"])] + ([] if line[-1:] in ".!?" else [_t("judge_stop")])


def _source(note: dict) -> list[tuple]:
    return [_t("judge_from"), _t("judge_bold"), ("title", _name(note), note["id"]), _t("judge_bold"), _t("judge_note")]


def _lines(notes: list[dict]) -> list[tuple[dict, str]]:
    out = []
    for note in notes or ():
        for raw in str(note.get("content") or "").splitlines():
            out.extend((note, line) for line in re.split(SENTENCE_END + r"\s+", raw.strip().lstrip("-*• ").lstrip("#").strip()) if line)
    return out


def _words(text: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9']+", text.lower()) if w not in _STOP and len(w) > 1}


def _number(text: str) -> float | None:
    found = _NUM.search(text)
    return float(found.group(1).replace(",", "")) if found else None


def _fmt(value: float) -> str:
    return f"{value:,.0f}" if value == int(value) else f"{value:,.2f}"


def _name(note: dict) -> str:
    from tessellate.ai import composer_frame

    return composer_frame.name_of(note)


def _head(note: dict) -> str:
    from tessellate.ai import composer_frame

    return composer_frame.note_title(str(note.get("content") or "")) or ""


def _did(question: str, notes: list[dict]) -> list:
    found = _DID.match(question)
    if not found:
        return []
    stem, what = found.group("verb").lower()[:4], found.group("what").strip().lower()
    held = [(n, ln) for n, ln in _lines(notes) if what in ln.lower()]
    if any(_NOT_DONE.search(ln) for _n, ln in held):
        return []  # a negated or planned line is the composer's to word ("Not that I can see", "only a plan")
    for note, line in held:
        if stem and stem in line.lower():
            return [_t("judge_yes"), *_q(note, line)]
    return [_t("judge_unsaid")] if held else []


def _afford(question: str, notes: list[dict]) -> list:
    found = _AFFORD.match(question)
    if not found:
        return []
    what = found.group("what").strip().lower()
    lines = _lines(notes)
    price = next((_number(ln) for _n, ln in lines if what in ln.lower() and "budget" not in ln.lower() and _number(ln) is not None), None)
    budget = next((_number(ln) for _n, ln in lines if "budget" in ln.lower() and _number(ln) is not None), None)
    if price is None or budget is None:
        return []
    name, gap = realise.opening(what), abs(price - budget)
    if price <= budget:
        return [_t("judge_yes"), ("measure", f"{name} is {_fmt(price)}, {_fmt(gap)} under your budget of {_fmt(budget)}." if gap else f"{name} is {_fmt(price)}, exactly your budget.")]
    return [_t("judge_no"), ("measure", f"{name} is {_fmt(price)}, {_fmt(gap)} over your budget of {_fmt(budget)}.")]


def _trend(question: str, notes: list[dict]) -> list:
    found = _TREND.match(question)
    if not found or not (subject := _words(found.group("what"))):
        return []
    points = []
    for note, line in _lines(notes):
        if (subject & _words(_head(note)) or subject & _words(line)) and (value := _number(_DAY.sub("", line))) is not None:
            day = _DAY.search(line)
            points.append((value, day.group(1) if day else ""))
    if len(points) < 2:
        return []
    (first, first_day), (last, last_day) = points[0], points[-1]
    if first == last:
        return [("measure", f"No change: {_fmt(last)} both times.")]
    when = lambda v, d: f"{_fmt(v)} on {d}" if d else _fmt(v)  # noqa: E731
    return [("measure", f"It is {_fmt(abs(last - first))} {'higher' if last > first else 'lower'}: {when(first, first_day)}, then {when(last, last_day)}.")]


def _owes(question: str, notes: list[dict]) -> list:
    if not _OWES.match(question):
        return []
    owed = []
    for _note, line in _lines(notes):
        for pattern in (_OWE, _LENT):
            if hit := pattern.search(line):
                owed.append(f"{hit.group('who')} owes you {hit.group('amt').strip()}")
                break
    return [("measure", "; ".join(dict.fromkeys(owed)) + ".")] if owed else []


def _should(question: str, notes: list[dict]) -> list:
    found = _SHOULD.match(question)
    if not found or len(want := _words(found.group("rest"))) < 2:
        return []
    best = max(((n, ln) for n, ln in _lines(notes)), key=lambda pair: len(want & _words(pair[1])), default=None)
    if best is None or len(want & _words(best[1])) < 2:
        return []
    return [_t("judge_undecided"), *_q(*best)]


def _howmuch(question: str, notes: list[dict]) -> list:
    """An amount line first: "how much is rent" is "Rent 210 a week.", not the day it falls due."""
    found = _HOWMUCH.match(question)
    if not found or not (want := _words(found.group("what"))):
        return []
    hits = [(n, ln) for n, ln in _lines(notes) if want <= _words(ln) and _number(_DATEISH.sub("", ln)) is not None]
    return [*_q(*hits[0]), *_source(hits[0][0])] if hits else []


def _gift(question: str, notes: list[dict]) -> list:
    """The wish line of the note about the person, ahead of their birthday."""
    found = _GIFT.match(question)
    if not found or not (who := _words(found.group("who")) - {"for"}):
        return []
    for note in notes or ():
        if who & _words(_head(note)) or who & _words(str(note.get("content") or "")[:80]):
            if wishes := [ln for _n, ln in _lines([note]) if _WISH.search(ln)]:
                return [*_q(note, wishes[0]), *_source(note)]
    return []


def _doing(question: str, notes: list[dict]) -> list:
    """The sentences that say what the person does, up to three; a sentence that only names them is left out."""
    found = _DOING.match(question)
    if not found:
        return []
    who = found.group("who")
    pattern = re.compile(rf"(?:^|(?<=\n)|(?<=[.!?]\s))({re.escape(who)}\s+(?!'s)(?!is\b)[a-z]+[^.!?]*[.!?]?)", re.I)
    for note in notes or ():
        text = str(note.get("content") or "")
        said = [m.group(1).strip() for m in pattern.finditer(text) if "'s " not in m.group(1)[: len(who) + 3]] if who.lower() in text.lower() else []
        if said:
            out: list = []
            for sentence in said[:3]:
                out += [*(_q(note, sentence)), _t("judge_space")]
            return [*out[:-1], *_source(note)]
    return []


_READERS = (_did, _afford, _trend, _owes, _should, _howmuch, _gift, _doing)


def _grounding(parts: list, notes: list[dict]) -> list[dict]:
    by_id = {n["id"]: n for n in notes}
    rows = []
    for part in parts:
        if part[0] != "quote":
            continue
        note = by_id[part[2]]
        start = str(note.get("content") or "").find(part[1])
        rows.append({
            "sentence": part[1], "note_id": part[2], "start": max(start, 0), "end": max(start, 0) + len(part[1]), "score": 1.0, "chunk_ordinal": 0,
            "signals": {"bm25": 1.0, "cosine": None, "graph": None}, "verdict": "supported", "terms": [], "label": _name(note), "title": _name(note), "kind": "note", "said": "quoted",
        })
    return rows


def lead(question: str, result: dict, notes: list[dict]) -> dict:
    """`result` with its text replaced by the judgement the notes support, or as it was."""
    said = " ".join(str(question or "").split())
    for reader in _READERS:
        if parts := reader(said, notes):
            text = "".join(part[1] for part in parts)
            return {**result, "text": text, "parts": parts, "grounding": _grounding(parts, notes), "missed": False}
    return result
