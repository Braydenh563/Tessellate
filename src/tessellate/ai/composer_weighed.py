"""A choice settled by the figures or the facts told with it: two prices over time, two rates, a life that rules one side out."""

from __future__ import annotations

import re

_MONEY = r"[£$€] ?(\d[\d,]*(?:\.\d\d)?)"
#: "£32 a month for 24 months, or buy it for £450 and a sim at £10 a month": a monthly deal against paying up front.
_DEAL = re.compile(rf"{_MONEY} (?:a|per|each) month (?:for|over) (\d{{1,3}}) months?\b.*?\bor\b.*?{_MONEY}\b.*?{_MONEY} (?:a|per|each) month", re.I)
_DEBT = re.compile(r"\b(?:pay(?:ing)? (?:off|down)|clear(?:ing)?|overpay(?:ing)?) (?:my |the |our )?(?P<debt>credit card|card|loan|overdraft|debt|car finance)\b[^?]*?(?P<owed>\d+(?:\.\d+)?) ?%[^?]*?\b(?:sav\w+|isa|account)\b[^?]*?(?P<kept>\d+(?:\.\d+)?) ?%", re.I)


def _num(text: str) -> float:
    return float(text.replace(",", ""))


def _said(sign: str, amount: float) -> str:
    return f"{sign}{amount:,.0f}" if amount == int(amount) else f"{sign}{amount:,.2f}"


def _deal(said: str) -> str | None:
    found = _DEAL.search(said)
    if not found:
        return None
    monthly, months, upfront, then = _num(found[1]), int(found[2]), _num(found[3]), _num(found[4])
    sign = re.search(r"[£$€]", found[0])[0]
    first, second = monthly * months, upfront + then * months
    if first == second:
        return f"Both come to **{_said(sign, first)}** over {months} months, so choose on what you can change or leave early."
    cheaper = "Paying up front" if second < first else "The monthly deal"
    return (f"**{cheaper} is cheaper, by {_said(sign, abs(first - second))}** over {months} months.\n\n"
            f"- Monthly deal: {months} × {_said(sign, monthly)} = {_said(sign, first)}\n"
            f"- Up front: {_said(sign, upfront)} + {months} × {_said(sign, then)} = {_said(sign, second)}\n\n"
            "Check whether either price can rise during the term, and what leaving early costs.")


def _rates(said: str) -> str | None:
    found = _DEBT.search(said)
    if not found:
        return None
    owed, kept, debt = float(found["owed"]), float(found["kept"]), "card" if "card" in found["debt"].lower() else found["debt"].lower()
    if owed <= kept:
        return f"**Saving comes out ahead**: {found['kept']}% earned beats {found['owed']}% paid. Keep up the required payments on the {debt}, and check the savings rate after any tax."
    return (f"**Pay off the {debt} first.** It costs you {found['owed']}% and the savings earn {found['kept']}%, so each £100 left on the {debt} loses you about £{owed - kept:g} a year.\n\n"
            "Keep a small emergency fund back, say a few hundred pounds, so a surprise bill doesn't go straight back on it. Check for an early repayment fee first.")


def answer(question: str) -> tuple[str, str] | None:
    """The settled choice and its kind, or None."""
    said = " ".join(str(question or "").split())
    if len(said) > 400 or ":" in said or re.search(r"\b(?:notes?|did i|did we)\b", said, re.I):
        return None
    made = _deal(said) or _rates(said)
    return (made, "maths") if made else None
