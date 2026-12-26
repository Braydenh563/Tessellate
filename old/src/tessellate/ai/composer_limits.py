"""A price held against a limit the notes state, worked out by the app (L-chat-953).

"Can I afford the Corolla" over "the Corolla is $15,200 ... my car budget is $15,000" went to a 1.5B model as
two figures, and it answered "$15,000, which is exactly what you need. So, you can afford the Corolla" (real
inference, 2026-12-21). The sum is the app's to do: this reads the asked thing's price and the stated limit
from the same notes and says the difference, and the composer
answers with it, model or none (decision 75), before a model words it: handed the line in its prompt, the
model still said "you can afford it" under "$200 over" in 1 of 2 runs. Only figures the notes hold;
nothing when the ask is not about affording, or a price or a limit is missing.
"""

from __future__ import annotations

import re

from tessellate.ai.composer_study import Ctx, Reply, _link
from tessellate.core.lazyre import lazy_compile
from tessellate.core.sentence_end import NOT_ABBREVIATED

_ASKS = lazy_compile(
    r"\b(?:afford|within (?:my |the )?budget|over (?:my |the )?budget|under (?:my |the )?budget|"
    r"(?:fit|fits|stay|stays) (?:in|within|under) (?:my |the )?budget|too expensive|enough (?:money|cash|saved|savings))\b",
    re.I,
)
_MONEY = lazy_compile(r"([$€£])\s?(\d[\d,]*(?:\.\d+)?)\s?(k\b)?", re.I)
_LIMIT = lazy_compile(r"\b(budget|limit|max(?:imum)?|cap|can spend|up to)\b", re.I)
_SENTENCE = lazy_compile(r"(?<=[.!?;\n])" + NOT_ABBREVIATED + r"\s+")
#: Words of the question that never name the thing priced.
_STOP = frozenset(
    "a an the i me my we our you your can could should would will do does is it its this that to for of in on at "
    "with and or if afford affordable budget within over under fit fits stay stays too expensive enough money cash "
    "saved savings buy get really still".split()
)
#: How far after the thing's name its price may sit ("the Corolla is $15,200").
_NEAR = 40


def asks(question: str) -> bool:
    return bool(_ASKS.search(question or ""))


def _value(m: re.Match) -> float:
    return float(m.group(2).replace(",", "")) * (1000 if m.group(3) else 1)


def _said(symbol: str, value: float) -> str:
    return f"{symbol}{value:,.2f}".replace(".00", "") if value != int(value) else f"{symbol}{int(value):,}"


def _things(question: str) -> list[str]:
    """The asked thing's words, a run of them first ("dell xps", then "dell" and "xps"), so a name of two words is
    one thing priced once."""
    words = re.findall(r"[a-z][a-z0-9'-]+", (question or "").lower())
    runs, run = [], []
    for word in [*words, ""]:
        if word and word not in _STOP and len(word) > 2:
            run.append(word)
            continue
        if len(run) > 1:
            runs.append(" ".join(run))
        run = []
    return runs + [w for w in words if w not in _STOP and len(w) > 2]


def _limit(text: str) -> tuple[str, str, float] | None:
    """(label, symbol, value) of the first stated limit: "my car budget is $15,000" is ("car budget", "$", 15000)."""
    for sentence in _SENTENCE.split(text):
        word = _LIMIT.search(sentence)
        money = _MONEY.search(sentence)
        if not word or not money:
            continue
        before = re.findall(r"[A-Za-z]+", sentence[: word.start()])[-1:]
        noun = word.group(1).lower()
        label = f"{before[0].lower()} {noun}" if noun == "budget" and before and before[0].lower() not in _STOP else noun
        return label, money.group(1), _value(money)
    return None


def _price(text: str, thing: str) -> tuple[str, float, str] | None:
    """(symbol, value, name as written) of the first amount just after `thing`, in a sentence that states no limit."""
    for sentence in _SENTENCE.split(text):
        if _LIMIT.search(sentence) and not re.search(rf"\b{re.escape(thing)}\b", sentence[: _LIMIT.search(sentence).start()], re.I):
            continue
        for named in re.finditer(rf"\b{re.escape(thing)}\b", sentence, re.I):
            money = _MONEY.search(sentence, named.end(), named.end() + _NEAR)
            limit = _LIMIT.search(sentence, named.end())
            if money and not (limit and limit.start() < money.start()):
                return money.group(1), _value(money), named.group(0)
    return None


def worked(question: str, notes: list[dict]) -> list[dict]:
    """One row a priced thing: `{"line", "note_id"}`, the line saying the difference against the stated limit."""
    if not asks(question):
        return []
    texts = [(note.get("id"), str(note.get("content") or "")) for note in notes]
    limits = [(nid, found) for nid, text in texts if (found := _limit(text))]
    if not limits:
        return []
    out, priced = [], set()
    for thing in _things(question):
        price = next(((nid, found) for nid, text in texts if (found := _price(text, thing))), None)
        if price is None:
            continue
        nid, (symbol, value, name) = price
        limit = _limit_for(limits, nid)
        if limit is None or symbol != limit[1] or (nid, value) in priced:
            continue
        priced.add((nid, value))
        label, lsym, cap = limit
        name = name[:1].upper() + name[1:]
        out.append({"line": f"The {name} at {_said(symbol, value)} is {_verdict(symbol, value - cap)} your {label} of {_said(lsym, cap)}.",
                    "note_id": nid, "over": value > cap})
    return out


def _limit_for(limits: list, nid: object) -> tuple[str, str, float] | None:
    """The limit the priced note states ("my car budget"), else the one the notes hold: the Japan trip's budget
    is not the Corolla's, so with several elsewhere there is none."""
    same = [found for lid, found in limits if lid == nid]
    return same[0] if same else limits[0][1] if len(limits) == 1 else None


def _verdict(symbol: str, gap: float) -> str:
    return f"{_said(symbol, gap)} over" if gap > 0 else f"{_said(symbol, -gap)} under" if gap < 0 else "exactly"


def answer(ctx: Ctx) -> Reply | None:
    """The worked lines as the answer, model or none: the app says the sum it did, cited to the priced note."""
    rows = worked(ctx.question or "", ctx.notes)
    if not rows:
        return None
    by_id = {note.get("id"): note for note in ctx.notes}
    lines = [f"{row['line'][:-1]}, from {_link(by_id[row['note_id']])}." for row in rows]
    return Reply("\n".join(lines), cites=[{"note_id": row["note_id"], "sentence": row["line"]} for row in rows])
