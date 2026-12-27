"""What Atlas last offered, and what the reply to it asks for (L-chat-8501).

An answer often ends with an offer ("Save it as a note?", "Want me to open “Kiln times”, or pull out its dates?"). The
offer is the proposal and the yes is the consent, so a yes in any words does it at once, with Undo when it changes
something; "yes but call it Pottery", "no, the dates" and "not that one" are read as what they say.

`yes_no.reply` reads the yes or no. `standing` reads the offer from the answer's own last lines, the only state a turn
sends back; a note offer that holds other notes' words is kept on the server under an id (`held`). Every wording the app
offers something in is read here and nowhere else: `tests/test_offer_yes_1226.py` walks the phrase banks for one
that is not.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime

from tessellate.ai import composer_long, composer_shift, consent_store, follow_items, realise, recognise, yes_no
from tessellate.core import task_line

NOT_SAVED, NOT_SET, LEFT = "Not saved.", "No reminder set.", "Left as it is."
WHICH_NOTE = "Which note, then?"
CAN_CHANGE = "I can save it under a name, a tag or a category: say “call it …”, “tag it …” or “put it in …”. Or say yes to keep it as it is."


@dataclass(frozen=True)
class Offer:
    """One offer: the sentence a yes stands for, or the act it runs; the other choices it named; what a no is told."""

    said: str = ""
    act: dict | None = None
    #: (words that name the choice, the sentence it stands for or the act it runs), in the order the offer names them.
    choices: tuple[tuple[re.Pattern, str | dict], ...] = ()
    no: str = LEFT
    #: The offer said back as an order: "save it", "open it", "remind me".
    echo: re.Pattern | None = None
    #: What "yes but ..." makes of it.
    amend: Callable[[str], Taken | None] | None = field(default=None, compare=False)
    #: A reply that is such a change with no yes in it ("only the first").
    part: re.Pattern | None = None


@dataclass(frozen=True)
class Taken:
    """What the reply asks for: a sentence to read in place of it, an act to run, or a line to answer with."""

    said: str = ""
    act: dict | None = None
    line: str = ""


def read(question: str, history: list[dict] | None, now: datetime | None = None, as_note: Callable[[str], str] = str) -> Taken | None:
    """What `question` asks of the offer the answer before ended with, or None when it is no reply to one. `as_note` puts
    the words an offer keeps the way a note says them (`task_acts.done_note`, given by the caller)."""
    if not history or len(question or "") > 300:
        return None
    offer = standing(history, as_note)
    if offer is None:
        return None
    taken = _taken(offer, question)
    if taken and taken.act and taken.act["intent"] != "new_note":
        #: What the answer named goes with the act, so it reaches that and nothing else (`told_done.offered`).
        return replace(taken, act={**taken.act, "offered": str(history[-1].get("answer") or "")})
    return taken


def _taken(offer: Offer, question: str) -> Taken | None:
    verdict, rest = yes_no.reply(question)
    if rest:
        return _with_more(offer, verdict, _plain(rest))
    if verdict == "yes":
        return _yes(offer)
    if verdict == "no":
        return Taken(line=WHICH_NOTE if offer.choices and _NOT_THAT.search(question) else offer.no)
    return None


_NOT_THAT = re.compile(r"\bnot (?:that|this)(?: one)?\b", re.I)
_SECOND = re.compile(r"^(?:the )?(?:second|other|latter|last)(?: one)?$", re.I)
_FIRST = re.compile(r"^(?:the )?(?:first|former)(?: one)?$", re.I)


def _yes(offer: Offer) -> Taken:
    return Taken(said=offer.said, act=offer.act)


def _chosen(choice: str | dict) -> Taken:
    return Taken(act=choice) if isinstance(choice, dict) else Taken(said=choice)


def _plain(rest: str) -> str:
    return re.sub(r"[\s,]*\b(?:please|pls|thanks|thank you|for me)\W*$", "", rest, flags=re.I).strip(" .!")


def _with_more(offer: Offer, verdict: str | None, rest: str) -> Taken | None:
    """The reply names a choice, says the offer back as an order, or changes it first."""
    if offer.echo and offer.echo.match(rest):
        return _yes(offer) if verdict != "no" else Taken(line=offer.no)
    if offer.part and offer.part.match(rest):
        return offer.amend(rest)
    if len(offer.choices) > 1 and _SECOND.match(rest):
        return _chosen(offer.choices[1][1])
    if _FIRST.match(rest):
        return _yes(offer)
    if (len(rest.split()) <= 8 or verdict) and (picked := _picked(offer, rest)):
        return picked
    return offer.amend(rest) if verdict and offer.amend else None


def _picked(offer: Offer, rest: str) -> Taken | None:
    """The choice the reply names by one of its words."""
    return None if rest.endswith("?") else next((_chosen(choice) for words, choice in offer.choices if words.search(rest)), None)


# --- what was offered ---------------------------------------------------------------

#: An offer is one of the answer's last sentences; a note's own words, quoted or listed above it, are not one.
_LAST_SENTENCES = 3
_LINK = re.compile(r"\[\**([^\]*]+)\**\]\(#/notes/\d+\)")


def _lines(answer: str) -> list[str]:
    return [ln.strip(" *_") for ln in _LINK.sub(r"“\1”", realise.items_unlinked(answer)).splitlines() if ln.strip()]


def standing(history: list[dict], as_note: Callable[[str], str] = str) -> Offer | None:
    """The offer the last answer ended with, or None."""
    turn = history[-1] or {}
    lines = _lines(str(turn.get("answer") or ""))
    if not lines:
        return None
    if whole := _line_offer(lines, lines[-1]):
        return whole
    before = _before(history)
    sentences = [s.strip() for ln in lines[-2:] if not ln.startswith(("- ", "|", ">")) for s in composer_long.units(ln)]
    for sentence in reversed(sentences[-_LAST_SENTENCES:]):
        for reader in _READERS:
            if (offer := reader(sentence, " ".join(lines), as_note(before) if reader is _keep_it else before)) is not None:
                return offer
    return None


def _before(history: list[dict]) -> str:
    """The person's words the last answer replied to; after "what can be changed", the ones before that."""
    turns = [t for t in history if CAN_CHANGE not in str(t.get("answer") or "")] or history
    return " ".join(str(turns[-1].get("question") or "").split()) if turns[-1] is history[-1] else str(history[-1].get("question") or "")


# A line of its own: the reminder, note and study offers a composed answer closes with ("Gather them into one note?").

#: A reminder, said as the prose asks it or as its button does.
_REMIND = re.compile(
    r"^(?:shall i remind you|remind you|set a reminder|want a nudge|should i remind you|want me to remind you)(?: (?P<every>(?:each|every) \w+))? to (?P<action>.+?)\??$", re.I
)
_CHECKLIST = re.compile(r"^save it as a checklist note\??$", re.I)
_PICK = re.compile(r"^note the (?P<side>.+?) as your pick\??$", re.I)
_LIST = re.compile(r"^start a list of (?P<what>.+?) to (?P<verb>[\w ]+?) next\??$", re.I)
_OPENING_COUNT = re.compile(r"^(?:\w+) (?P<what>.+?), from ", re.I)
_SAVE_IT = re.compile(
    r"^(?:to )?(?:save|keep|note|record|write|jot|store|add|log|make|put)(?: (?:it|that|this|one))?(?: down)?(?: (?:as|in|to|into) (?:an? |my |one )?(?:new )?(?:notes?|notebook))?(?: a note(?: of (?:it|that))?)?$",
    re.I)
_REMIND_ME = re.compile(r"^(?:remind me|set (?:it|a reminder|the reminder|one))(?: (?:to|about|of) (?:do )?(?:it|that))?$", re.I)


def _line_offer(lines: list[str], last: str) -> Offer | None:
    from tessellate.ai import composer_study_base  # lazy: the study readers load on first use

    if studied := composer_study_base.yes_taken(last):
        return Offer(studied)
    if remind := _REMIND.match(last):
        return _remind(remind)
    if said := _note_sentence(lines, last):
        return Offer(said, no=NOT_SAVED, echo=_SAVE_IT)
    return Offer("turn on web search", echo=_TURN_IT_ON) if _WEB_OFF.search(last) else None


#: The button's own words, or an answer that ends by pointing at the switch ("... to look it up.").
_WEB_OFF = re.compile(r"^turn on web search$|\bturn on web search in (?:\[?settings\b)[^.]*\.$", re.I)
_TURN_IT_ON = re.compile(r"^(?:turn|switch) (?:it|that|web search) on$|^(?:turn|switch) on (?:it|web search|the web)$", re.I)


def _remind(found: re.Match) -> Offer:
    action = found["action"].strip().rstrip("?.")
    for theirs, mine in (("your", "my"), ("yourself", "myself"), ("yours", "mine")):
        action = re.sub(rf"\b{theirs}\b", mine, action, flags=re.I)
    every = f" {found['every'].replace('each', 'every')}" if found["every"] else ""

    def another_time(rest: str) -> Taken | None:
        """"yes but on Monday at 5pm": the same reminder at that time, its own day given up for the one said."""
        when = re.sub(r"^(?:make it|set it|do it|for|say) ", "", rest, flags=re.I)
        if recognise.resolve(when, datetime(2026, 1, 1, 9)) is None:
            return None
        return Taken(said=f"remind me to {_undated(action)} {when}")

    return Offer(f"remind me to {action}{every}", no=NOT_SET, echo=_REMIND_ME, amend=another_time)


def _undated(action: str) -> str:
    """`action` without the day it names: "call the plumber by Friday" is "call the plumber"."""
    days = [s for s in recognise.recognise(action, now=datetime(2026, 1, 1, 9)) if s.kind in ("date", "datetime", "time")]
    for span in reversed(days):
        action = re.sub(rf"\s*(?:\b(?:by|on|at|before|for)\s+)?{re.escape(span.text)}", "", action, count=1)
    return action.strip()


def _note_sentence(lines: list[str], last: str) -> str | None:
    """"Save it as a checklist note?" is the list lines above it, "Note the first as your pick?" the pick, "Start a list
    of films to watch next?" an empty list. Rebuilt from the answer's own text; gathering and a table hold notes' words
    the text no longer has, so those are the server's (`held`)."""
    if _CHECKLIST.match(last):
        items = [m.group(2).strip() for ln in lines if (m := re.match(task_line.named(task_line.OPEN), ln)) and ln.startswith("-")]
        if not items:
            return None
        what = _OPENING_COUNT.match(lines[0])
        title = (what.group("what") if what else "").strip()
        called = f" called {title[:1].upper() + title[1:]}" if title and not re.search(r"\b(?:of|for|with|containing|including)\b", title, re.I) else ""
        quoted = ", ".join(f'"{i}"' if re.search(r"\band\b|[,;&]", i) else i for i in items)
        return f"make a checklist note{called} of {quoted}"
    if pick := _PICK.match(last):
        return f"make a note: My pick: the {pick.group('side').strip()}"
    if start := _LIST.match(last):
        return f"make a checklist for {start.group('what')} to {start.group('verb')} next"
    return None


# A sentence of the prose. Each reader takes (the sentence, the whole answer, what the person had said).

_ASKS = (r"(?:do you )?want (?:me to |to )?|shall i |should i |(?:would|do) you like (?:me to |to )?|would you like |i can (?:also )?|next, i can |i could |i will |fancy |"
         r"should you wish(?: to [^,]+)?, i can |its |there is more in |in |“")
_LEAD = re.compile(rf"^(?:{_ASKS})", re.I)

#: "Want it kept as a note?", "Shall I save a note about it?": what the person said, kept in their own words.
_KEEP = re.compile(r"^(?:save it as a note|want it kept as a note|shall i save (?:a note about it|it as a note)|would you like to record a note about it|want to note it down\b.*)\?$", re.I)


def _keep_it(sentence: str, answer: str, before: str) -> Offer | None:  # noqa: ARG001
    if not (_KEEP.match(sentence) and before):
        return None
    return Offer(act={"intent": "new_note", "content": before}, no=NOT_SAVED, echo=_SAVE_IT, amend=lambda rest: _changed_note(before, rest))


_CALL = re.compile(r"\b(?:call|name|title) it (?P<x>.+?)(?=,? and (?:tag|put|file|add)\b|$)|\b(?:called|titled|named) (?P<y>.+?)(?=,? and (?:tag|put|file|add)\b|$)", re.I)
_TAG = re.compile(r"\btag(?:ged)?(?: (?:it|that))?(?: (?:as|with))? (?P<x>[#\w, -]+?)(?=,? and (?:call|name|title|put|file|add)\b|$)", re.I)
_PUT = re.compile(r"\b(?:put|file|save|keep) it (?:in|into|under) (?:the |my )?(?P<x>[\w&' -]+?)(?: category)?(?=,? and (?:call|name|title|tag|add)\b|$)", re.I)
_ADD = re.compile(r"^(?:also )?(?:add|say|mention|include)(?: (?:that|to it|to it that))? (?P<x>.+)$", re.I)


def _changed_note(text: str, rest: str) -> Taken:
    """The note as "yes but ..." wants it: a name, tags, a category or a line more. Anything else is told what can be changed."""
    act: dict = {"intent": "new_note", "content": text}
    if added := _ADD.match(rest):
        said = added["x"].strip().strip("“”\"")
        return Taken(act={**act, "content": f"{text}\n\n{said}"})
    if called := _CALL.search(rest):
        act["content"] = f"# {(called['x'] or called['y']).strip().strip('“”' + chr(34))}\n\n{text}"
    if tagged := _TAG.search(rest):
        act["tags"] = [t.strip().lstrip("#").lower() for t in re.split(r",| and ", tagged["x"]) if t.strip(" #")]
    if put := _PUT.search(rest):
        act["in"] = put["x"].strip()
    return Taken(act=act) if called or tagged or put else Taken(line=CAN_CHANGE)


#: The offers `told_facts.offer` makes: the older note a fact changes updated, or the facts kept as notes.
_TOLD = re.compile(r"^(?:(?:update it to .+|add it there), or save this as a new note linked to it|save them as (?P<many>two|three|four) notes|(?P<all>do (?:both|it|all of them)))\?$", re.I)
_NEW_ONE = re.compile(r"\bnew\b|\bseparate\b|\bits own\b|\b(?:two|three|four) notes\b", re.I)
_THE_OLD_ONE = re.compile(r"\bupdate\b|\bchange (?:it|that)\b|\badd (?:it|that)\b|\bto that note\b|\bthe old", re.I)
_AS_ONE = re.compile(r"\b(?:as|into|in) (?:one|a single|1)\b|\bone note\b|\btogether\b", re.I)
_PART = re.compile(r"^(?:(?:but )?(?:only|just|not|except)\b|(?:the )?(?:first|second|third|last)\b)(?!.*\bnotes?$)", re.I)


def _told(sentence: str, answer: str, before: str) -> Offer | None:  # noqa: ARG001
    found = _TOLD.match(sentence)
    if not (found and before):
        return None

    def act(how: str, only: str = "") -> dict:
        return {"intent": "told", "content": before, "how": how, "only": only}

    first = "new" if found["many"] else "update"
    several = bool(found["many"] or found["all"])
    choices = ((_AS_ONE, act("one")),) if several else ((_THE_OLD_ONE, act("update")),)
    return Offer(act=act(first), choices=(*choices, (_NEW_ONE, act("new"))), no=NOT_SAVED if found["many"] else LEFT, echo=_SAVE_THEM,
                 amend=(lambda rest: Taken(act=act(first, rest))) if several else None, part=_PART if several else None)


#: The offers `told_done.offer` makes: the jobs a message says are done, marked done.
_DONE = re.compile(r"^(?:mark (?P<all>it|both|them all) done|which one is done)\?$", re.I)
_MARK_IT = re.compile(r"^(?:mark|tick|check|cross)(?: (?:it|them|that|both|all|off))*(?: (?:as )?(?:done|off))?$", re.I)
_AS_NOTE = re.compile(r"^(?!.*\b(?:both|and|mark|tick)\b).*\b(?:save|keep|note)\b", re.I)
_AND_NOTE = re.compile(r"\b(?:and|both)\b.*\bnote\b|^(?:do )?both$", re.I)
_WHICH = re.compile(r"^(?:.*\b(?:first|second|third|fourth|last|both|all|every ?one|each|\d)\b.*|(?:but )?(?:only|just|not|except|the)\b.*|\S+(?: \S+){0,3})$", re.I)


def _done(sentence: str, answer: str, before: str) -> Offer | None:  # noqa: ARG001
    found = _DONE.match(sentence)
    if not (found and before):
        return None

    def act(**more) -> dict:  # noqa: ANN003
        return {"intent": "told_done", "content": before, **more}

    keep = {"intent": "new_note", "content": before}
    if found["all"] == "it":
        return Offer(act=act(), choices=((_AND_NOTE, act(note=True)), (_AS_NOTE, keep)), echo=_MARK_IT)
    one = lambda rest: Taken(act=keep if _AS_NOTE.search(rest) else act(only=rest))  # noqa: E731
    if found["all"]:
        return Offer(act=act(), echo=_MARK_IT, amend=one, part=_WHICH)
    return Offer(act=act(only="?"), amend=one, part=_WHICH)


_REOPEN = re.compile(r"^(?:open it again|which one is still to do)\?$", re.I)
_OPEN_AGAIN = re.compile(r"^(?:open|reopen|put|untick)(?: (?:it|that|them|both|all))*(?: (?:again|back|up|done|off))*$", re.I)


def _undone(sentence: str, answer: str, before: str) -> Offer | None:  # noqa: ARG001
    """The offers `told_undone.offer` makes: the jobs it named, which are marked done, open again."""
    if not (found := _REOPEN.match(sentence)):
        return None
    names = _TITLE.findall(answer)
    #: `asks` is the act in the words the app reads as one, for the readers that go by the sentence.
    act = {"intent": "told_undone", "asks": f"untick “{names[0]}”" if names else "untick it"}
    if found[0].lower().startswith("open"):
        return Offer(act=act, echo=_OPEN_AGAIN)
    return Offer(act={**act, "only": "?"}, amend=lambda rest: Taken(act={**act, "only": rest}), part=_WHICH)


_CALLED_OFF = re.compile(r"^(?:skip this one|take it off (?P<how>your list|for good)|which one is off)\?$", re.I)
_SKIP_IT = re.compile(r"^(?:just )?(?:skip|this)(?: (?:it|this|that|one|once|time|just|only))*$", re.I)
_FOR_GOOD = re.compile(r"\bfor good\b|^(?:take|remove|delete|cancel)\b.*\b(?:off|it|all)\b", re.I)


def _called_off(sentence: str, answer: str, before: str) -> Offer | None:  # noqa: ARG001
    """The offers `told_off.offer` makes: the job it named skipped this once, or taken off."""
    if not (found := _CALLED_OFF.match(sentence)):
        return None
    names = _TITLE.findall(answer)
    act = {"intent": "told_off", "how": "off" if found["how"] else "skip", "asks": f"cancel the {names[0] if names else 'first'} reminder"}
    if sentence.lower().startswith("which"):
        return Offer(act={**act, "only": "?"}, amend=lambda rest: Taken(act={**act, "only": rest}), part=_WHICH)
    return Offer(act=act, choices=((_FOR_GOOD, {**act, "how": "off"}), (_SKIP_IT, {**act, "how": "skip"})))


_SAVE_THEM = re.compile(r"^(?:save|keep|do|update) (?:them|both|all|it|all of them|both of them)$", re.I)

#: "Should I look in your notes, or the web?" after words the app could not place: those words, looked for.
_LOOK = re.compile(
    r"^(?:should i (?:look in|search) your notes|(?:do you want|would you like) your notes (?:on it|searched)|would you like me to search (?:your notes|on it)|shall i use your notes)\b(?P<tail>.*)\?$", re.I)
_LOOK_ELSEWHERE = re.compile(r"\bweb\b", re.I)
_NOTES_WORD = re.compile(r"\b(?:my|the) notes\b|^notes$", re.I)
_SEARCH_IT = re.compile(r"^(?:look|search|find|check)(?: (?:it|that|them|in them|there|my notes|for it))?(?: up)?$", re.I)


def _look(sentence: str, answer: str, before: str) -> Offer | None:  # noqa: ARG001
    found = _LOOK.match(sentence)
    if not (found and before):
        return None
    before = before.rstrip("?.! ")
    choices = [(_NOTES_WORD, f"search my notes for {before}")]
    if _LOOK_ELSEWHERE.search(found["tail"]):
        choices.append((_LOOK_ELSEWHERE, f"search the web for {before}"))
    return Offer(choices[0][1], choices=tuple(choices), echo=_SEARCH_IT)


#: Fixed offers, whatever the turn was about.
_FIXED: tuple[tuple[re.Pattern, str], ...] = tuple((re.compile(p, re.I), said) for p, said in (
    (r"\blist your latest notes\b", "list my latest notes"),
    (r"\b(?:list|pull up) today's (?:plans|reminders)\b|\blook at what's on today\b", "what's on today?"),
    (r"^want to see what i can do\b|^want to try (?:me|one)\?|^shall i demonstrate\b|\ba list of what can be done\b", "what can you do?"),
    (r"\b(?:search|rummage|find)(?: (?:your notes|them))? for (?:a joke|one)\b", "search my notes for a joke"),
    (r"\bpull out just one (?:small )?thing\b|\blist your next small thing\b|\bkeep it to one task\b", "what should I do next?"),
))
#: "Want me to dig further?", "Shall I check the notebook?": more on what the talk is about.
_MORE = re.compile(
    r"^(?:want me to (?:dig (?:further|deeper)|check the notebook|go into it)|shall i (?:dig|go rummage|look into your notes on it|check the notebook|search your notes|find further detail in your notes)|"
    r"i can expand on any of these|say (?:the word )?if you want more|say the word if you want more(?: on that)?|ask if you want the details|tell me if (?:i should look deeper|you want me to look further))\b[^?.]*[?.]$", re.I)
_GO_ON = re.compile(r"^(?:dig|look|search|check|find|show me)(?: (?:it|that|them|further|deeper|more|on))*$", re.I)


def _fixed(sentence: str, answer: str, before: str) -> Offer | None:  # noqa: ARG001
    said = next((said for words, said in _FIXED if words.search(sentence)), "") if _LEAD.match(sentence) else ""
    if said:
        return Offer(said)
    return Offer("tell me more", echo=_GO_ON) if _MORE.match(sentence) else None


#: "I can bring up your notes on them", "Shall I show what your notes say about Priya?".
_ON_PERSON = re.compile(r"\b(?:what (?:your notes say|you have written) about (?P<who>[^?.]+?)(?: if that would help)?|(?:bring up|pull up) your notes on them\b.*)[?.]$", re.I)
_MISSED = re.compile(r"\bmiss(?:ing)? (?P<who>[^,.!?]+)", re.I)


def _person(sentence: str, answer: str, before: str) -> Offer | None:
    found = _ON_PERSON.search(sentence) if _LEAD.match(sentence) else None
    if not found:
        return None
    named = found["who"] or next((m["who"] for text in (before, answer) if (m := _MISSED.search(text))), "")
    who = re.sub(r"\s+(?:so much|a lot|loads|today|tonight|terribly|already)$", "", named.strip(), flags=re.I)
    return Offer(f"what do my notes say about {who}?", echo=_GO_ON) if who else None


#: What can be done with a note an offer names: how the offer or the reply says it, and the sentence it stands for.
_WITH_A_NOTE: tuple[tuple[re.Pattern, str], ...] = tuple((re.compile(p, re.I), said) for p, said in (
    (r"\bdates?\b", "what dates are in the {t} note?"),
    (r"\bopen items\b|\bwhat (?:is|'s|remains) (?:still )?(?:open|left|outstanding)\b|\btasks\b|\boutstanding\b|\bleft to do\b|\bstill to do\b", "what is left to do in the {t} note?"),
    (r"\bsummar\w+|\bhighlights\b|\bgo through\b|\bcloser look\b|\bthe gist\b|^want a look\?|\ba second look\b", "summarise the {t} note"),
    (r"\bopen(?:ed)?\b(?! items)|\bpick up\b.*\bwhere you left it\b", "open the {t} note"),
))
_TITLE = re.compile(r"“([^“”]{1,120})”")
_ITS = re.compile(r"\b(?:it|its)\b|^want (?:a look\?|the (?:open items|dates|highlights|gist)\b)|^shall i dig out\b|^(?:dates|open|a summary)\b.*\?$", re.I)
_OPEN_IT = re.compile(r"^(?:open|show|see|read|look|do)(?: (?:it|that|me|at it|them))*(?: up)?$", re.I)


def _with_note(sentence: str, answer: str, before: str) -> Offer | None:  # noqa: ARG001
    """"Want me to open “X”, or pull out its dates?": the first thing it names, the others when they are asked for."""
    if not (_LEAD.match(sentence) and not sentence.endswith("”") or _ITS.search(sentence) and sentence.endswith("?")):
        return None
    own = _TITLE.findall(sentence)
    titles = own or (_TITLE.findall(answer.partition(sentence)[0])[-1:] if _ITS.search(sentence) else [])
    if not titles:
        return None
    bare = _TITLE.sub("", sentence)
    named = sorted((m.start(), words, said.format(t=titles[0])) for words, said in _WITH_A_NOTE if (m := words.search(bare)))
    named = [(words, said) for _at, words, said in sorted(named, key=lambda n: n[0])]
    if not named:
        return None
    return Offer(named[0][1], choices=tuple(named), echo=_OPEN_IT)


#: "I can look up the latest on “X”", "Want to know when you last wrote about “X”?" (`composer_smalltalk.NEXT_STEPS`).
_ABOUT: tuple[tuple[re.Pattern, str], ...] = tuple((re.compile(p, re.I), said) for p, said in (
    (r"\b(?:latest(?: entry)?|most recent update) on “", "what is the latest on {x}?"),
    (r"\bwhen you last wrote about “", "when did I last write about {x}?"),
    (r"\bdates for “", "what dates are there about {x}?"),
))


def _next_step(sentence: str, answer: str, before: str) -> Offer | None:  # noqa: ARG001
    from tessellate.ai import composer_smalltalk

    subject = composer_smalltalk.offered_subject(sentence)
    if not subject:
        return None
    said = next((said for words, said in _ABOUT if words.search(sentence)), "tell me more about {x}")
    return Offer(said.format(x=subject), echo=_GO_ON)


#: "Say “restore the X note” to bring it back.": the words it gives, when they are an order that is whole as it stands.
_SAY = re.compile(r"^say “(?P<x>restore the [^“”]+|save them|more|tell me more|what else|quiz me|got it|remind me the day before|what can you do)”", re.I)


def _say(sentence: str, answer: str, before: str) -> Offer | None:  # noqa: ARG001
    found = _SAY.match(sentence)
    return Offer(found["x"], echo=re.compile(r"^(?:restore|save|keep|bring) (?:it|them)(?: back)?$", re.I)) if found else None


_REMIND_ON = re.compile(r"^shall i remind you on (?P<day>[^?]+)\?$", re.I)


def _remind_on(sentence: str, answer: str, before: str) -> Offer | None:  # noqa: ARG001
    """"Shall I remind you on Friday? Tell me what it is about.": a yes still has to say what."""
    found = _REMIND_ON.match(sentence)
    return Offer(f"remind me on {found['day']}", no=NOT_SET) if found else None


_READERS = (_keep_it, _told, _done, _undone, _called_off, _look, _next_step, _say, _person, _fixed, _with_note, _remind_on)


# --- the two callers' doors ---------------------------------------------------------

def listed(question: str, history: list[dict] | None, now: datetime | None) -> str | None:
    """An instruction after a list or an act ("remove milk", "make it 6") is the act on what that answer showed."""
    return follow_items.read(question, history, now, composer_shift.moves)[0] if history else None


def held(question: str, history: list[dict] | None) -> str | None:
    """The text of the note a yes makes when the answer before it ended with an offer the server holds (Gather them into
    one note, Track your lifts in a table): their words are the notes', which the turn sent back no longer has. The id is
    spent by the yes; it is taken only while the offer is still the answer's last line, so a yes to another question
    reaches nothing."""
    last = (history or [{}])[-1] if history else {}
    key = str(last.get("offer_id") or "")
    if not key or not yes_no.is_yes(question):
        return None
    kept = (consent_store.peek(key) or {}).get("offer")
    lines = _lines(str(last.get("answer") or ""))
    if not kept or not lines or lines[-1] != str(kept.get("line") or "").strip(" *_"):
        return None
    consent_store.take(key)
    return str(kept["text"])
