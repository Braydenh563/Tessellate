"""The promises, asked for in Ask and Chat, with no model.

"What do I owe people?", "what am I waiting on from Tom?", "what's outstanding with Priya?" are lists out of the
ledger (`ai/promises.py`), not searches: before this they matched whichever note held the word "people". "Did I ever
send Lena the case studies?" is answered yes with the sentence that says so, or not that the notes say, with the
sentence that promised it. A question about somebody the ledger has nothing on is left to the notes' own readers.

With a model up the same words are handed to it as facts (`parity_reads.answer`, which is how both paths reach this).
"""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from tessellate.ai import promises, promises_deeds, realise
from tessellate.ai.promises import Ledger, Promise, Said
from tessellate.ai.promises_read import MINE, MONEY, THEIRS, who_key, words_of
from tessellate.ai.recognise_units import NEAR_WINDOWS

#: How many an answer lists before it says how many more there are.
SHOWN = 8

_LEAD = r"^(?:(?:please|hey|ok|okay|so|and|then|also|can you tell me|tell me|remind me)[, ]+)*"
_ANYONE = r"(?:people|anyone|anybody|someone|somebody|everyone|everybody|others|other people)"
_WHO = r"(?P<who>(?:(?:my|the) )?[^\W\d_][\w'’-]*(?: [^\W\d_][\w'’-]*)??)"
_END = rf"(?: (?:right )?now| still| altogether| in total| all told| so far| overall| (?:at|for) the moment| currently| {NEAR_WINDOWS['today']}| {NEAR_WINDOWS['thisweek']})?\W*$"

#: A thing owed that is an amount: "20 for lunch", "£40", "40 dollars for the tickets".
_SUM = re.compile(r"[£$€]\s?\d|\d")

#: The two lists that are only about things to hand back.
_BORROWED, _LENT = "borrowed", "lent"
#: Only what is money.
_CASH = "cash"

#: (which side, the ways it is asked). A pattern with `who` is about one person.
_LISTS = (
    (MINE, rf"(?:what|who|which people) (?:else )?do i (?:still )?owe(?: {_ANYONE})?(?: (?:something|anything|things|a reply|an answer|stuff))?"),
    (MINE, rf"what (?:else )?do i (?:still )?owe (?:to )?{_WHO}"),
    (MINE, rf"what (?:else )?(?:do i (?:still )?(?:have|need) to do|should i (?:still )?do|have i (?:still )?got to do)(?: still)? for {_WHO}"),
    (MINE, rf"what (?:have i|did i|i(?:'ve|’ve| have)?) (?:promise(?:d)?|commit(?:ted)?(?: to)?|agree(?:d)? to do)(?: (?:to )?{_ANYONE})?(?: to do)?"),
    (MINE, r"(?:what|which) promises (?:have i made|did i make|do i have|have i got|am i yet to keep)"),
    (MINE, rf"what (?:have i|did i|i(?:'ve|’ve| have)?) promise(?:d)? (?:to (?:do for )?)?{_WHO}"),
    (MINE, rf"what did i (?:say|tell {_WHO}) i(?:'d|’d| would| was going to) do(?: for {_WHO.replace('who', 'whom')})?"),
    (MINE, r"who(?:'s|’s| is| are)?(?: still)? waiting (?:for|on) (?:me|something from me)"),
    (MINE, rf"what(?:'s|’s| is| are)? {_WHO}(?: still)? waiting (?:for|on)(?: me)?(?: for| from me)?"),
    (_BORROWED, r"(?:what (?:have|did) i borrow(?:ed)?|have i borrowed anything|what (?:do i need to|do i have to|should i) (?:give back|return))(?: from (?:people|anyone))?"),
    (THEIRS, rf"(?:what|who|whom)(?: all| else)? (?:am i|i(?:'m|’m| am))(?: still)? waiting (?:on|for)(?: from {_ANYONE})?"),
    (THEIRS, rf"what (?:am i|i(?:'m|’m| am))(?: still)? waiting (?:on|for) (?:from )?{_WHO}(?: for)?"),
    (THEIRS, r"who (?:still )?owes me(?: (?:something|anything|things|a reply|an answer|stuff))?"),
    (_CASH, r"who (?:still )?owes me (?:any )?(?:money|cash)|how much(?: money)? am i (?:still )?owed|how much (?:do people|does anyone|does everyone) owe me"),
    (THEIRS, rf"what (?:do|does) (?:{_ANYONE} )(?:still )?owe me"),
    (THEIRS, rf"what does {_WHO} (?:still )?owe me"),
    (_LENT, rf"how much(?: money)? does {_WHO} (?:still )?owe me"),
    (THEIRS, rf"what (?:did|has|have) {_WHO} promise(?:d)?(?: me)?(?: to do)?"),
    (THEIRS, rf"what did {_WHO} say (?:he|she|they)(?:'d|’d| would) do(?: for me)?"),
    (_LENT, r"(?:what(?: money)?|how much(?: money)?|who) (?:have i|did i) (?:lent|lend)(?: (?:out|(?:things |money )?to|anyone|people))?"
     r"|(?:have i lent|did i lend) (?:(?:anyone |anybody |people )?(?:anything|(?:any )?money)|money to (?:anyone|anybody|people))(?: out)?|who has (?:my things|my stuff|something of mine)"),
    (_LENT, rf"(?:what|how much)(?: money)? (?:have i|did i) (?:lent|lend) (?:to )?{_WHO}"),
    ("", rf"what(?:'s|’s| is)?(?: still)? (?:open|outstanding|unfinished|pending|between me|between us|left)(?: and| with| between me and) {_WHO}"),
    ("", rf"(?:(?:is there|do i have|have i got) )?(?:anything|something)(?: else)?(?: still)? (?:open|outstanding|unfinished|pending|left)(?: to do)? (?:with|for|between me and) {_WHO}"),
    ("", rf"what (?:do|have) {_WHO} and i (?:still )?(?:owe each other|have open|outstanding|got open)"),
    ("", r"(?:what are|show(?: me)?|list|read|do i have any|any)(?: all)? (?:my |the )?(?:open |outstanding )?(?:promises|commitments)|(?:my|open|outstanding) (?:open |outstanding )?(?:promises|commitments)"),
)
_ASKED = tuple((side, re.compile(f"{_LEAD}(?:{ways}){_END}", re.I)) for side, ways in _LISTS)

#: "Did I ever send Lena the case studies", "has Tom approved the second invoice yet".
_DID = re.compile(
    _LEAD + r"(?:(?P<mine>did i|have i|did we|have we)|(?:did|has|have) " + _WHO + r")(?: (?:ever|already|actually|finally|even|yet))* (?P<rest>[a-z].*?)(?: yet| already)?\W*$",
    re.I,
)


def _day(ledger: Ledger, at) -> str:  # noqa: ANN001  # a date or a datetime
    day = at.date() if hasattr(at, "date") else at
    return realise.say_day(day, ledger.today, weekday=False)


def _link(ledger: Ledger, said: Said) -> str:
    return f"[{ledger.title(said.entry_id)}](#/notes/{said.entry_id})"


def _thing(promise: Promise) -> str:
    """"Send two case studies" inside a sentence: "send two case studies"."""
    what = promise.told
    return what if what[1:2].isupper() else what[0].lower() + what[1:]


def _when(ledger: Ledger, promise: Promise) -> str:
    if promise.due:
        by = "likely by" if promise.guess else "by"
        return f"{'was due' if promise.due < ledger.today else by} {_day(ledger, promise.due)}"
    first, last = promise.said[0], promise.said[-1]
    if promise.notes > 1:
        return f"from {_day(ledger, first.at)}, up again on {_day(ledger, last.at)}"
    return f"from {_day(ledger, first.at)}"


def row(ledger: Ledger, promise: Promise, *, name: bool = True) -> str:
    who = f"**{ledger.names(promise.owing)}**: " if name else ""
    thing = _thing(promise) if name else promise.told
    if not name and len(promise.owing) > 1:
        thing = f"{thing} ({ledger.names(promise.owing)})"
    return f"- {who}{thing}, {_when(ledger, promise)} ({_link(ledger, promise.said[-1])})"


def _rows(ledger: Ledger, found: list[Promise], *, name: bool = True) -> str:
    lines = [row(ledger, p, name=name) for p in found[:SHOWN]]
    if len(found) > SHOWN:
        lines.append(f"\n{len(found) - SHOWN} more are in Notes, Promises.")
    return "\n".join(lines)


def _count(found: list[Promise]) -> str:
    return realise.count_noun(len(found), "thing")


_NONE = {
    MINE: "Your notes show nothing open that you owe anyone.",
    THEIRS: "Your notes show nothing open that anyone owes you.",
    "": "Your notes show no open promises, yours or anyone else's.",
}


def _handed(ledger: Ledger, side: str) -> str:
    """What was borrowed or lent and has not come back."""
    found = [p for p in ledger.of("open", side) + ledger.of("quiet", side) if p.what.startswith("Give back")]
    if not found:
        return "Your notes show nothing borrowed that has not gone back." if side == MINE else "Your notes show nothing lent that has not come back."
    head = f"You have {_count(found)} to give back:" if side == MINE else f"{_people(found).capitalize()} {'has' if _persons(found) == 1 else 'have'} {_count(found)} of yours:"
    return f"{head}\n\n{_rows(ledger, found)}"


def _in_all(found: list[Promise]) -> str:
    """"£100", or "" when they are not all sums in one currency."""
    sums = [p.money for p in found]
    if not sums or None in sums or len({mark for mark, _ in sums}) > 1:
        return ""
    return promises.money_said(sums[0][0], sum(amount for _, amount in sums) - sum(p.paid for p in found))


def _cash(ledger: Ledger) -> str:
    #: A sum may be written with no currency ("Tom owes me 50").
    found = [p for p in ledger.of("open", THEIRS) + ledger.of("quiet", THEIRS) if p.money or _SUM.match(p.what)]
    if not found:
        return "Your notes show no money that anyone owes you."
    if len(found) == 1 and _SUM.match(found[0].what):
        return _owes(ledger, found[0])
    total = _in_all(found)
    head = f"You are owed {total} in all:" if total else "You are owed:"
    return f"{head}\n\n{_rows(ledger, found)}"


def _loan(ledger: Ledger, promise: Promise) -> str:
    """"£40 for lunch, on 17 November (link)": what was lent, in the note's words for what it was for."""
    first = promise.said[0]
    money = re.search(MONEY, promise.what)
    why = re.search(re.escape(money.group(0)) + r" ((?:for|to|towards) [^.;,]+)", first.line.quote)
    on = "today" if first.at.date() == ledger.today else f"on {_day(ledger, first.at)}"
    return f"{money.group(0)}{f' {why.group(1)}' if why else ''}, {on} ({_link(ledger, first)})"


def _returned(ledger: Ledger, name: str, promise: Promise) -> str:
    """What has come back of one loan, with the sentence that says so."""
    said = promise.repaid[-1] if promise.repaid else promise.evidence
    there = f" ({_link(ledger, said)})" if said is not None else ""
    if promise.closed:
        quote = f": “{said.line.quote}”" if said is not None else ""
        return f" It has come back{quote}{there}."
    if not promise.paid:
        return ""
    mark, whole = promise.money
    return f" {name} has paid back {promises.money_said(mark, promise.paid)}{there}, so {promises.money_said(mark, whole - promise.paid)} is left."


def _several_loans(ledger: Ledger, lead: str, name: str, loans: list) -> str:
    mark = loans[0].money[0]
    total = promises.money_said(mark, sum(p.money[1] for p in loans)) if len({p.money[0] for p in loans}) == 1 else ""
    rows = "\n".join(f"- {_loan(ledger, p)}.{_returned(ledger, name, p)}" for p in loans)
    if not total:
        return f"{lead} {name}:\n\n{rows}"
    left = _in_all([p for p in loans if not p.closed])
    tail = ""
    if any(p.closed or p.paid for p in loans):
        tail = f"\n\n{left} of it is still to come back." if left else "\n\nAll of it has come back."
    return f"{lead} {name} {total} in all:\n\n{rows}{tail}"


def _lent_to(ledger: Ledger, said_name: str, today: bool) -> str | None:
    """"How much did I lend Sara": told as lent, the sum first, less what has come back. None with no money lent."""
    key = ledger.people.key(re.sub(r"['’]s$", "", said_name.strip()))
    loans = sorted((p for p in ledger.promises if p.side == THEIRS and key in p.everyone and p.money and not p.dropped), key=lambda p: p.said[0].at)
    if not loans:
        return None
    name = ledger.people.name(key)
    if today:
        loans = [p for p in loans if p.said[0].at.date() == ledger.today]
        if not loans:
            return f"Your notes show nothing lent to {name} today."
    lead = "Today you lent" if today else "You lent"
    if len(loans) == 1:
        line = _loan(ledger, loans[0])
        if today:
            line = line.replace(", today (", " (")
        return f"{lead} {name} {line}.{_returned(ledger, name, loans[0])}"
    return _several_loans(ledger, lead, name, loans)


def _everyone(ledger: Ledger, side: str) -> str:
    mine = ledger.of("open", MINE) if side != THEIRS else []
    theirs = ledger.of("open", THEIRS) if side != MINE else []
    if not mine and not theirs:
        quiet = [p for p in ledger.of("quiet") if side in ("", p.side)]
        tail = f"\n\nNobody has mentioned {'this' if len(quiet) == 1 else 'these'} for two months or more:\n\n{_rows(ledger, quiet)}" if quiet else ""
        return _NONE[side] + tail
    parts = []
    (sum_mine, mine), (sum_theirs, theirs) = _sum_first(ledger, mine), _sum_first(ledger, theirs)
    also = " also" if sum_mine else ""
    if sum_mine:
        parts.append(sum_mine)
    if mine:
        parts.append(f"You{also} owe {_people(mine)} {_count(mine)}:\n\n{_rows(ledger, mine)}")
    also = " also" if sum_theirs else ""
    if sum_theirs:
        parts.append(sum_theirs)
    if theirs:
        parts.append(f"You are{also} waiting on {_people(theirs)} for {_count(theirs)}:\n\n{_rows(ledger, theirs)}")
    return "\n\n".join(parts)


def _sum_first(ledger: Ledger, found: list[Promise]) -> tuple[str, list[Promise]]:
    """The one sum of money among what is owed, said as a sentence ahead of the list ("You owe Priya 20 for lunch"),
    and what is left. Two sums or more stay in the list, which adds nothing up."""
    sums = [p for p in found if _SUM.match(p.what)]
    if len(sums) != 1:
        return "", found
    return _owes(ledger, sums[0]), [p for p in found if p is not sums[0]]


def _owes(ledger: Ledger, promise: Promise) -> str:
    name = ledger.names(promise.owing)
    who = f"You owe {name}" if promise.side == MINE else f"{name} owes you"
    return f"{who} {promise.what}, {_when(ledger, promise)} ({_link(ledger, promise.said[-1])})."


def _people(found: list[Promise]) -> str:
    return realise.count_noun(_persons(found), "person")


def _persons(found: list[Promise]) -> int:
    return len({key for p in found for key in p.owing})


def _one(ledger: Ledger, side: str, said_name: str) -> str | None:
    """What is open with one person, else the last thing that was settled with them. None when they are not in it."""
    key = ledger.people.key(re.sub(r"['’]s$", "", said_name.strip()))
    if not any(key in p.everyone for p in ledger.promises):
        return None
    name = ledger.people.name(key)
    side = {_LENT: THEIRS}.get(side, side)
    found = {way: [*ledger.of("open", way, key), *ledger.of("quiet", way, key)] for way in (MINE, THEIRS) if side in ("", way)}
    heads = {MINE: f"You owe {name} {{}}:", THEIRS: f"{name} owes you {{}}:"}
    parts = [f"{heads[way].format(_count(rows))}\n\n{_rows(ledger, rows, name=False)}" for way, rows in found.items() if rows]
    only = [p for rows in found.values() for p in rows]
    if len(only) == 1 and _SUM.match(only[0].what):
        return _owes(ledger, only[0])
    return "\n\n".join(parts) or _nothing_open(ledger, side, key, name)


def _nothing_open(ledger: Ledger, side: str, key: str, name: str) -> str:
    """Nothing is open with this person: said plainly, with the last thing that was settled."""
    nothing = {MINE: f"Your notes show nothing open that you owe {name}.", THEIRS: f"Your notes show nothing open that {name} owes you."}
    done = next((p for p in ledger.of("settled", side or None, key) if p.evidence is not None), None)
    tail = f" The last thing was to {_thing(done)}, settled on {_day(ledger, done.settled_at)} ({_link(ledger, done.evidence)})." if done and done.settled_at else ""
    return nothing.get(side, f"Your notes show nothing open between you and {name}.") + tail


def _did(ledger: Ledger, m: re.Match) -> str | None:
    """Whether one promised thing happened, only when the notes hold the promise it asks about."""
    side = MINE if m.group("mine") else THEIRS
    rest = m.group("rest")
    asker = None if side == MINE else ledger.people.key(m.group("who"))
    for promise in reversed(ledger.promises):
        if promise.side != side or promise.dropped or (asker and asker not in promise.everyone):
            continue
        names = [name for key in promise.everyone for name in ledger.people.called(key)]
        if _meant(promise, names, rest, bool(asker)):
            return _happened(ledger, promise)
    return None


def _meant(promise: Promise, names: list[str], rest: str, named: bool) -> bool:
    """Whether the words after "did I" are this promise: the same deed, its person and enough of the thing, or,
    naming nobody ("have I written the launch email yet"), the whole of the thing."""
    verb, thing = promises_deeds.longest(rest)
    if not _same_deed(promise, verb):
        return False
    words = words_of(thing, besides=" ".join(names))
    if any(len(said.line.words) > 1 and said.line.words <= words for said in promise.said):
        return True
    if not named and not any(one in rest.casefold() for name in names for one in who_key(name).split()):
        return False
    if not words:
        return not promise.said[0].line.words or words_of(verb) == promise.said[0].line.words
    return any(promises.alike(said.line.words, words) for said in promise.said)


def _same_deed(promise: Promise, asked: str) -> bool:
    """Whether what is asked was promised, or is what the notes say was done: "did I pay the invoice" is not
    answered by the day it was sent."""
    if any(deed and promises_deeds.same(asked, deed) for deed in promise.deeds):
        return True
    if promise.evidence is not None and promise.settled_by == "note":
        return promises_deeds.same(asked, promise.evidence.line.deed)
    return "" in promise.deeds and promises_deeds.settles(asked, "")


def _happened(ledger: Ledger, promise: Promise) -> str:
    said = promise.said[-1]
    if promise.settled_by == "note" and promise.evidence is not None:
        there = promise.evidence
        return f"Yes, on {_day(ledger, there.at)}: “{there.line.quote}” ({_link(ledger, there)})"
    if promise.settled_by:
        return f"Yes, it was ticked off. It began on {_day(ledger, promise.said[0].at)}: “{promise.said[0].line.quote}” ({_link(ledger, promise.said[0])})"
    if said.line.box is False:
        return f"Not yet: “{said.line.quote}” is still open in {_link(ledger, said)}."
    return f"Not yet, from what your notes say. The last word on it is from {_day(ledger, said.at)}: “{said.line.quote}” ({_link(ledger, said)})"


def answer(session: Session, question: str) -> str | None:
    """The promises a sentence asks for, in words, or None when it asks for none."""
    text = " ".join((question or "").split())
    for side, pattern in _ASKED:
        m = pattern.match(text)
        if m is None:
            continue
        names = [g for g in (m.groupdict().get("who"), m.groupdict().get("whom")) if g]
        if side == _CASH:
            return _cash(promises.ledger(session))
        if side == _LENT and names and (lent := _lent_to(promises.ledger(session), names[0], bool(re.search(r"\btoday\W*$", text, re.I)))):
            return lent
        if not names:
            handed = {_BORROWED: MINE, _LENT: THEIRS}.get(side)
            return _handed(promises.ledger(session), handed) if handed else _everyone(promises.ledger(session), side)
        if (said := _one(promises.ledger(session), side, names[0])) is not None:
            return said
        if side == _LENT:
            return f"Your notes show nothing lent to {realise.opening(names[0])}."
    m = _DID.match(text)
    return _did(promises.ledger(session), m) if m else None
