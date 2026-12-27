"""One answer for a request about anything, with no model: read once, then handed to the writer that can really do it (L-chat-8402).

`answer` gives the reply's text and what it stands on, or None when the request is the notebook's. A writer that has
nothing says None; a thing no writer can do on this computer is said in one line, with the part that can be done and
the presses that get the rest. Nothing here reads the notes: `api/chat_service_any.py` decides when they come first.
"""

from __future__ import annotations

import datetime
import functools
import re
from dataclasses import dataclass, field, replace

from tessellate.ai import (
    composer_advise,
    composer_ask_apart,
    composer_asked,
    composer_blanks,
    composer_code_said,
    composer_code_table,
    composer_details,
    composer_draft,
    composer_figures_said,
    composer_follow_general,
    composer_known,
    composer_ledger_sums,
    composer_maths,
    composer_maths_figures,
    composer_occasion,
    composer_origins,
    composer_pieces,
    composer_reword,
    composer_reword_more,
    composer_small_asks,
    composer_story_sums,
    composer_scope,
    composer_sure,
    composer_teach,
    composer_told,
    composer_told_sums,
    composer_in_units, composer_twenty,
    composer_weighed,
    personal,
    question_noise,
    variants,
)
from tessellate.ai.composer_draft_plans import day_named
from tessellate.ai.composer_request import OPENERS, Request, choose, plainer, read, to_somebody
from tessellate.core import text_memo
from tessellate.core.lazyre import kept_rx

CREDIT = "*General knowledge, not from your notes.*"
MODEL = "Settings, [Models](#/settings/models)"
WEB = "[web search](#/settings/websearch)"


@dataclass(frozen=True)
class General:
    """A finished general answer. `kind` is which writer gave it; `subject` what a note could also be about."""

    text: str
    kind: str
    subject: str = ""
    asks: list[str] = field(default_factory=list)
    loose: bool = False  #: any note that names the subject has the better claim (`composer_teach.loose`)


#: Things the notebook holds: a request naming one is the notebook's, whatever its shape.
_HELD = re.compile(
    r"^(?:undo|redo)\W*$|^(?:please )?(?:show|find|get|give|read)(?: me| us)? (?:the|that|this|my) (?:(?:thing|stuff|one)s?|[\w' ]*\bnotes?)\W*$|^how much (?:was|were) (?:the|that|those)\b|^new (?:goal|habit|task|reminder)\b|(?:\bthe|^(?:status|state|rest) of) (?:to[ -]?do|shopping|packing) list\b|^(?:(?:add|create|make|start|set)(?: up)? )?(?:an? |another )?(?:new )?(?:goal|habit|event|board|folder|category|space)\W*$|\bshortcuts? (?:for|to) (?!.*\b(?:copy|paste|cut|screenshots?|windows|mac|word|excel|chrome|browser|vs ?code|vim)\b)|\bdo (?:i|we) still (?:need|have)\b|^how many \w+ do (?:i|we) (?:want|have|plan|mean|hope) |^(?:that|the) (?:thing|bit|one|article|idea|tip|advice) (?:about|on|i (?:wrote|saved|read))\b|\bdo (?:i|we) (?:already |even )?(?:know|have) (?:about|on|of)\b|\b(?:notes|notebook|reminders?|tasks?|flashcards?|quiz(?:zes)?|tags?|calendar|timeline|whiteboards?|library|the graph)\b"
    r"|\b(?:a|the|my|this|that|new|two|last|sticky) note\b(?! (?:to|for) (?:leave |give )?(?:(?:my|the|our|your) )?(?:neighbou?rs?|teacher|school|cleaner|postman|babysitter|next door)\b)|\bmy (?:list|to-?do|documents?|boards?|maps?|plan|day|week)\b"
    r"|^(?:please )?(?:pin|unpin|tag|untag|delete|restore|tick|untick|check off|rename|open|save|remind|add|move|archive|merge|link|star|file|remember|note) |\bagain\W*$"
    r"|^(?:(?:is|was) there |have (?:i|we) got |got |do (?:i|we) (?:have|know) )?anything (?:about|on|to do with|regarding) (?!(?:the )?(?:tv|telly|telephone)\b)|^(?:how|what) (?:do|did) i (?:really |actually )?(?:feel|think) (?:about|of)\b", re.I)
#: "what's outstanding", "how many days until new year": the lists and the calendar the app keeps.
_STANDING = re.compile(
    r"^what(?:'?s| is| are) (?:still )?(?:outstanding|related|linked|connected|due|overdue|next|pending|new|left(?: over| to do)?|unfinished|open|planned|coming up)(?: (?:today|lately|recently|this \w+))?\W*$"
    r"|^(?:what|anything|something)(?:'s| is| has| have)? (?:changed|new)(?: (?:today|lately|recently|this \w+|since \w+))?\W*$"
    r"|^(?:how many|(?:the )?number of|count (?:of )?(?:the |my )?)\s*(?:checklists?|lists?|files?|photos?|pictures?|boards?|documents?)\b"
    r"|^how (?:many|long)\b.*\b(?:until|till|since)\b", re.I)
#: The person's own record, asked for as a fact.
_RECORD = re.compile(
    rf"^(?:what|when|where|which|who|how (?:much|old|tall|high|big|heavy))(?:'?s|'?re| is| was| are| were) (?:{composer_details.KIN})'?s \w"
    r"|\b(?:my|our|mine|ours)\b|\b(?:did|have|had|was|were|am) (?:i|we)\b|(?<!why )\b(?:do|when do|where do) (?:i|we) (?:have|owe|own|weigh|earn|spend|pay|know|need|leave|keep|work|live|meet|start|go|fly)\b"
    r"|\b(?:i|we)(?:'m|m| am| are) (?:reading|visiting|going|seeing|meeting|working)\b"
    r"|\b(?:i|we) (?:wrote|saved|recorded|logged|noted|said|told you|mentioned|booked|bought|owe)\b", re.I)
_BACK = re.compile(
    r"^(?:and |so |ok |but )?(?:what|who|how|why|when|where|which|tell me|explain|is|are|was|did|does|do)\b[^,]*"
    r"\b(?:it|its|that|this|they|them|those|these|he|she|him|her|his|hers)\s*(?:\?|$|about|again|more|mean|work|too|all)", re.I)
#: A writing request or a feeling names "my boss" or "my presentation" with no note in mind.
_SAID_TO = re.compile(r"^(?:(?:ask|tell|text|email|message) (?:my|our|the) (?:boss|manager|landlord|landlady|teacher|neighbours?|flatmate|friend|colleague|team|mum|mom|dad)|i'?m|i am|im|i feel|i have|i've|i got|i passed|i failed|i lost|i can'?t|i keep|my \w+ (?:died|passed away|left me|dumped me|broke up)|should i|how (?:do|can|should) i|help me|what (?:should|can|could|do) i (?:get|buy|give|say to|tell|do about))\b", re.I)


#: "my phone battery dies by lunchtime", "my neighbour plays loud music": a trouble told, not a fact looked for.
_TROUBLE_OF_ANYONES = re.compile(r"^(?:my|our) (?:[\w-]+ ){1,3}?(?:keeps?|won'?t|can'?t|doesn'?t|isn'?t|aren'?t|dies|stopped|says|plays|leaks?|smells?|hurts?|makes|has gone|has stopped|got|gets|(?:is|are) (?:going|turning|making|not|too|so|always|constantly|broken|stuck|blocked|leaking|dying|\w+ing))\b", re.I)


def _written_fresh(request: Request) -> bool:
    """Written from the ask itself ("my grandad", "flashcards about"), or by the drafter, which knows the notebook's writing."""
    return composer_pieces.answer(request, datetime.date.min) is not None or request.act == "write" and request.opener not in ("give me", "i need")


def _a_title_for(low: str) -> bool:
    """A title is wanted for "my essay", not looked for in it."""
    return bool(re.match(r"^(?:give me|i need) (?:an? |some |\d+ )?(?:\w+ )?(?:titles?|names?|captions?|slogans?|headlines?) (?:for|about) ", low)) and not re.search(r"\b(?:notes?|notebook)\b", low)


def of_the_notebook(request: Request) -> bool:
    """The person's own record, or a question whose subject is in the talk before it."""
    if _written_fresh(request) or _a_title_for(request.low) and request.act == "write":
        return False
    if _IN_CODE.search(request.low) and not re.search(r"\b(?:notes?|notebook|my doc\w*)\b", request.low):
        return False  # "delete log files older than a week in bash"
    if _TROUBLE_OF_ANYONES.match(request.low) and not _HELD.search(request.low):
        return False
    if _HELD.search(request.low) or _STANDING.match(request.low):
        return True
    if _RECORD.search(request.low) and not _SAID_TO.match(request.low) and not re.search(r"\bfor my \w+$|\bto my \w+", request.low):
        return True
    return not request.given and len(request.low.split()) < 9 and bool(_BACK.search(request.low))


# --- the writers, by what is asked ----------------------------------------------------


def _worked(request: Request, today: datetime.date) -> General | None:
    made = composer_story_sums.answer(request) or composer_maths.answer(request) or composer_maths_figures.answer(request)
    return General(made, "maths") if made else None


_FEET = re.compile(r"\b(\d+)\s*(?:ft|foot|feet|')\s*(\d+)(?:\s*(?:inches|inch|\"|in\b(?!\s+(?:cm|m|metres?|meters?|centi\w+)\b)))?", re.I)
_UNIT_ASK = re.compile(r"^(?:how (?:tall|long|high|big|far|heavy|much) is|what is|what's|whats?|evaluate|calculate|compute|simplify|work out|solve)\s+", re.I)
_BORN = re.compile(r"\bhow old (?:is|are|would|am) .*\bborn (?:on |in )?(?P<when>.+)$", re.I)


def _reread(request: Request, today: datetime.date) -> General | None:
    """What the app's calculator can do once the asking round it is gone: "evaluate (12+8)*3-4/2", "how tall is 6ft 2 in cm"."""
    from tessellate.ai import utilities

    if born := _BORN.search(request.low):
        return _age(born["when"].strip(" ?."), today)
    plain = _UNIT_ASK.sub("", _FEET.sub(r"\1 ft \2 in", request.text)).strip(" ?.!")
    if plain == request.raw.strip(" ?.!") or not re.search(r"\d", plain):
        return None
    made = utilities.answer(re.sub(r"(\d in) in (?=\w)", r"\1 to ", plain))
    return General(made[0][1], "maths") if made and made[0][0] == "computed" else None


def _age(said: str, today: datetime.date) -> General | None:
    if re.fullmatch(r"\d{4}", said) and int(said) <= today.year:
        years = today.year - int(said)
        return General(f"They turn **{years}** in {today.year}, so {years - 1} or {years} now, depending on whether the birthday has passed.", "maths")
    born = _day(said, today)
    if born is None or born > today:
        return None
    years = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
    return General(f"**{years}**. Born {born.day} {born:%B %Y}, they turn {years + 1} on their next birthday.", "maths")


def _day(said: str, today: datetime.date) -> datetime.date | None:
    said = re.sub(r"(\d)(?:st|nd|rd|th)\b|\bof\b|,", r"\1", said)
    said = re.sub(r"\s+", " ", said).strip()
    for form in ("%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.datetime.strptime(said, form).date()
        except ValueError:
            continue
    return None


def _quick(request: Request, today: datetime.date) -> General | None:
    made = composer_small_asks.answer(request)
    return General(made, "draft") if made else None


def _piece(request: Request, today: datetime.date) -> General | None:
    made = composer_pieces.answer(request, today)
    return General(made, "draft") if made else None


def _reworded(request: Request, today: datetime.date) -> General | None:
    made = composer_reword_more.answer(request) or composer_reword.answer(request)
    return General(made, "reword") if made else None


_ASKS_A_DRAFT = re.compile(r"^(?:regexp?|regular expression|sql|css|html|bash|python|javascript|excel|git)\b.* (?:for|to|that)\b|^(?:baby|girls?'?|boys?'?|cat|dog|pet|unisex) names?\b|^(?:sing|i need|i want|can you|could you|need|want|please|a |an |\d+ )|^(?:\w+ ){0,3}(?:poem|haiku|limerick|story|checklist|outline|agenda|template)\b|^(?:\w+ ){0,3}(?:email|letter|speech|caption|message) (?:to|for|about|asking|saying|on)\b|^(?:short|quick|formal|polite|sick|resignation|thank|cover)\b.*\b(?:email|letter|speech|note)$|^(?:ask|tell|text|email|message) (?:my|our|the) \w+ (?:for|about|that|if|to|i'?m|i|we)\b|^(?:thesis|introduction|intro|conclusion)\b.* (?:about|on|for)\b|^(?:delete|remove|find|list|count|rename|move|copy|sort|reverse|read|write|loop|convert|replace|check|get|sum|merge|split|print|download)\b(?!.*\bnotes?\b).* (?:in|with|using) (?:bash|python|javascript|js|sql|excel|css|html|regex)$", re.I)


#: "what should i get my mum for christmas": a note of present ideas for them is the better answer.
_PRESENT = re.compile(r"\bwhat (?:should|can|could|do) (?:i|we) (?:get|buy|give) (?:my |our )?(?P<who>[\w' ]{2,30}?) for \w+", re.I)


_IN_CODE = re.compile(r" (?:in|with|using) (?:bash|python|javascript|js|sql|excel|css|html|regex|git)$")
#: "excel formula to add up column C ...": asked for by language and kind, so no note's figures are what is meant.
_CODE_NAMED = re.compile(r"^(?:an? )?(?:excel|google sheets|sql|python|javascript|bash|regex)\b(?: \w+)? (?:formula|query|question|script|function|one[- ]liner)\b"
    r"|^(?:python|javascript|js|bash|sql) (?:code |snippet )?(?:to |for )?(?:reverse|sort|read|write|loop|convert|merge|split|sum|count|remove|filter|join|open|print|check|download)\b(?!.*\bnotes?\b)"
    r"|\b(?:python|javascript) (?:code|snippet)\b")
_TO_SEND = re.compile(r"^(?:please |can you |could you )*(?:send|email|text|message) ", re.I)
_WORDS_WANTED = re.compile(r"\b(?:write|ask|tell|say|word|put|reply|respond|draft|make|plan|cook|get|give|buy|name|call|caption|invite|thank|apologi[sz]e|resign|complain|thing|text|message|introduce|start|end|sign|pack|bring|wear|structure|format)\b")


#: The general plan's own title: what is planned, when no plan of the kind is known.
_A_FRAME = re.compile(r"## Plan: (.+)")


def _steps_for(goal: str) -> dict | None:
    """The card on what is planned: the plan's steps are that card's, not an empty frame."""
    found = composer_known.clearly(goal) or composer_known.nearest(f"how to {goal}")
    return found[0] if found else composer_known.kept_by_keys(goal)


def _drafted(request: Request, today: datetime.date) -> General | None:
    if not request.act and not _ASKS_A_DRAFT.search(request.low):
        return None
    if request.act == "advise" and not _WORDS_WANTED.search(request.low) and not _IN_CODE.search(request.low):  # "how do i read my email" wants no email written
        return None
    made = composer_draft.draft(request, today)
    if made and (goal := _A_FRAME.match(made)) and (known := _steps_for(goal[1])):
        return General(_credited(f"{goal[0]}\n\n{known['answer']}\n\n*Tell me the day it is for and I'll set reminders for the steps.*"), "draft")
    if made and _TO_SEND.match(request.raw.strip()):
        made += "\n\nI can't send it from here, so copy it into your own mail or messages."
    if made and (theirs := _PRESENT.match(request.low)):
        return General(made, "advice", f"{theirs['who']} gift", loose=True)
    return General(made, "draft") if made else None


def _credited(text: str) -> str:
    """General knowledge says that it is, once: an answer from the encyclopedia or dictionary already names it."""
    return text if re.search(r"\n\*[^*\n]+\*$", text.strip()) or CREDIT in text else f"{text}\n\n{CREDIT}"


def _one_device(made: str, low: str) -> str:
    """A card that lists devices, asked about one of them, gives that one's line and its footer."""
    named = set(re.findall(r"\b(windows|mac|iphone|ipad|android|chromebook|linux)(?:book|os)?\b", low))
    if len(named) != 1 or not (line := re.search(rf"^- (\*\*{named.pop()}\b.*)$", made, re.I | re.M)):
        return made
    return "\n\n".join([line[1], CREDIT] if CREDIT in made else [line[1]])


def _advised(request: Request, today: datetime.date) -> General | None:
    made = composer_advise.answer(request)
    if made and (sides := composer_advise.sides(request)):  # a card compares; two entries set side by side are only the best to hand
        return General(_credited(made), "sides", " vs ".join(sides), loose=composer_advise.reference.WORD_CREDIT in made or "encyclopedia" in made)
    return General(_credited(made), "advice", request.object) if made else None


#: Something asked of the notes ("did I have a row with Tom"), not told.
_ASKED_BACK = re.compile(r"^(?:did|when|what (?:did|was|were|have)|who|where|which|how (?:many|much|often)|show|find|list|remind)\b", re.I)


def _felt(request: Request, today: datetime.date) -> General | None:
    """A feeling or a piece of news said to it, answered as one: no table, no credit line, one way on."""
    if _ASKED_BACK.match(request.low):
        return None
    card = next((c for c in composer_known.cards("feelings") if kept_rx(c["said"], re.I).search(request.low) or kept_rx(c["said"], re.I).search(request.raw.replace("’", "'"))), None)
    return General(choose(request, card["answers"], "felt"), "feeling", asks=card.get("asks", [])) if card else None


def _origin(request: Request, today: datetime.date) -> General | None:
    held = composer_origins.origin(request.low)
    return General(_credited(held[0]), "define", held[1]) if held else None


def _idiom(request: Request, today: datetime.date) -> General | None:
    """"what does the phrase bite the bullet mean": the meaning of a common saying, which no dictionary of single words holds."""
    if request.act == "write" or not re.search(r"\bmean|\b(?:the|a|this) (?:phrase|saying|expression|idiom|proverb)\b", request.low):
        return None
    held = composer_known.idiom(request.low)
    if held is None:
        return None
    return General(_credited(f"**“{held[0][:1].upper()}{held[0][1:]}”** means {held[1].rstrip('.')}."), "define", held[0], loose=True)


_JOKE_WRITTEN = re.compile(r"^(?:(?:can|could|would) you |please )?(?:write|make up|invent|come up with)(?: me| us)? (?:a |an |another )?(?:\w+ )?joke(?: (?:about|on) (?:a |an |the )?(?P<about>[a-z]+))?\W*$")


def _joked(request: Request) -> General | None:
    """"write me a joke about cats": one of the app's own jokes, on the thing named where it has one."""
    if not (found := _JOKE_WRITTEN.match(request.low)):
        return None
    from tessellate.ai import composer_jokebook

    about = (found["about"] or "").rstrip("s")
    joke = composer_jokebook.pick(request.seed, about=about)
    mine = "Not from your notes, one of mine" if not about or composer_jokebook.names(joke, about) else f"Not from your notes, and I haven't one about {found['about']}, but here's one of mine"
    return General(f"{mine}: {joke}", "social")


def _coded(request: Request, today: datetime.date) -> General | None:
    """"how do i reverse a string in python": the piece of code itself, before a lesson on strings."""
    if made := composer_code_said.explained(request.raw):
        return General(made, "draft")
    made = composer_draft.snippet(request) if request.act in ("teach", "what", "advise", "") else None
    return General(made, "draft", loose=True) if made else None


def _taught(request: Request, today: datetime.date) -> General | None:
    made = composer_teach.answer(request)
    #: What was written for the app is sure of its subject; an encyclopedia opening waits for the app's other readers.
    return General(_credited(made), "article", composer_teach.about(request), loose=composer_teach.loose(request) or "does not say when" in made) if made and "encyclopedia" in made else General(_credited(made), "teach", request.object, loose=composer_teach.loose(request)) if made else None


def _sides(request: Request, today: datetime.date) -> General | None:
    made = _taught(request, today)
    return replace(made, kind="sides", loose=True) if made else None


def _good_one(request: Request, today: datetime.date) -> General | None:
    """"what is a good gift for a 12 year old" asks for ideas, as "give me gift ideas" does."""
    if not re.search(r"\b(?:good|best|nice|great|cool|cute|popular|some)\b", request.low):
        return None
    several = functools.partial(re.sub, r"\b(?:a|an) ((?:good|nice|great|cool) )?(gift|present|name|caption|slogan)\b", r"\1\2 ideas", flags=re.I)
    return _drafted(replace(request, act="write", raw=several(request.raw), text=several(request.text), low=several(request.low), object=several(request.object)), today)


_ORDER = {
    "solve": (_worked, _taught, _advised), "write": (_drafted, _advised, _worked, _taught), "rewrite": (_reworded, _worked, _drafted), "compare": (_advised, _worked, _sides),
    "advise": (_worked, _advised, _taught, _drafted), "define": (_taught, _worked), "teach": (_worked, _taught, _advised), "what": (_worked, _advised, _taught, _good_one),
    "": (_worked, _reworded, _drafted, _advised, _taught),
}


def _one(request: Request, today: datetime.date) -> General | None:
    if request.given and (made := composer_small_asks.on_the_given(request)):
        return General(made, "draft")
    if request.given and (made := _reworded(request, today)):
        return made
    if (made := _joked(request)) is not None:
        return made
    for writer in (_piece, _quick, _origin, _idiom, _coded, *_ORDER[request.act], _reread):
        if (made := writer(request, today)) is not None:
            return made
    return None


# --- two in one ------------------------------------------------------------------------

_MORE = ("tell me", "square", "double", "halve", "triple", "add", "subtract", "multiply", "divide", "remind me")
_OPENS = "|".join(sorted({re.escape(o) for group in (*OPENERS.values(), _MORE) for o in group}, key=len, reverse=True)) + r"|the \w+ of"
_JOIN = re.compile(rf"(?:\s*[,;.?]\s*|\s+)(?:and(?: then| also)?|then|also|plus)\s+(?=(?:{_OPENS})\b)|\?\s+(?=(?:{_OPENS})\b)", re.I)
_EXAMPLES = re.compile(r"[\s,]+(?:and|with|then|and then|using) (?:also )?(?:give (?:me |us )?|show (?:me |us )?|include )?(?:some |a few |an? |\d+ |three |two |five )?examples?(?: of (?:it|this|that|one))?$", re.I)


def parts(question: str) -> list[str]:
    """The separate requests in one message; one when it asks one thing."""
    if len(question) > 400 or ":" in question or "\n" in question.strip():
        return [question]
    found = [p.strip(" ,.;") for p in _JOIN.split(_EXAMPLES.sub("", question.rstrip(" ?.!"))) if p and p.strip(" ,.;")]
    return found if 1 < len(found) < 5 and all(len(p.split()) > 1 or re.search(r"\d", p) for p in found) else [question]


_RESULT = re.compile(r"\*\*(?:[a-z] = )?(-?[\d,]*\.?\d+)\*\*")


def _carried(part: str, before: list[str], done: list[General]) -> str:
    """`part` with "it" put into words: the last result for a sum, else the subject of the part before."""
    last = _RESULT.findall(done[-1].text) if done else []
    if last:
        value = last[-1].replace(",", "")
        for pattern, sum_ in ((r"^square\b.*", f"{value}^2"), (r"^double\b.*", f"{value} * 2"), (r"^triple\b.*", f"{value} * 3"), (r"^halve\b.*", f"{value} / 2")):
            part = re.sub(pattern, sum_, part, flags=re.I)
        return re.sub(r"\b(?:the (?:answer|result)|it|that)\b", value, part)
    return _with_its_subject(part, before[-1]) if before else part


#: "convert 10 km to miles and tell me how long it takes at 6 min per km".
_IT_TAKES = re.compile(r"^.*?how long (?:it takes|does it take|would it take|will it take)\b", re.I)
_A_DISTANCE = re.compile(r"\b\d[\d.,]* ?(?:km|kilomet(?:re|er)s?|miles?)\b", re.I)
_THEY_DO = re.compile(r"\b(do|does|did) they\b", re.I)


_DID_IT = re.compile(r"^((?:and )?(?:why|how|when|where)(?: \w+)? (?:do|does|did|is|was|are|were|can|will)) (?:it|they)\b", re.I)
_WHAT_WAS = re.compile(r"^(?:what|who) (?:actually |really )?(?:caused?|causes|started|made|invented|discovered|is|are|was|were) ((?:the |an? )?(?!my\b|our\b|i\b|we\b)[a-z]+(?: [a-z]+){0,5})$", re.I)


#: "and which is the biggest": the thing is the one the part before was on.
_BARE_END = re.compile(r"^(?:and )?(?:which|what)(?:'?s| is) the (?:smallest|biggest|largest|shortest|longest|highest|lowest)(?: one)?$", re.I)
_END_OF = re.compile(r"\b(?:smallest|biggest|largest|shortest|longest|highest|lowest) (?P<thing>(?!and\b|one\b)[a-z]+(?: in (?:the world|our solar system|the solar system))?)$", re.I)


def with_its_place(part: str, before: str) -> str:
    """"the capital of Peru and what currency do they use": "they" is the place the part before named."""
    said = before.strip(" ?.!")
    if _BARE_END.match(part.strip(" ?.!")) and (held := _END_OF.search(said)):
        return f"{part.strip(' ?.!').removesuffix(' one')} {held['thing']}"
    if place := re.search(r"\bof ([a-z]+(?: [a-z]+)?)$", said, re.I):
        part = _THEY_DO.sub(rf"\1 {place[1]}", part)
    #: "what caused the great fire and why did it spread": "it" is the fire.
    return _DID_IT.sub(rf"\1 {thing[1]}", part, count=1) if (thing := _WHAT_WAS.match(said)) else part


def _with_its_subject(part: str, before: str) -> str:
    """`part` with what the part before it was on in place of "it", "they" or "one"."""
    if (much := _A_DISTANCE.search(before)) and _IT_TAKES.search(part):
        return _IT_TAKES.sub(f"how long does it take to run {much[0]}", part)
    if (placed := with_its_place(part, before)) != part:
        return placed
    subject = read(before).object
    if subject and re.search(r"\bhave one$", part) and (thing := re.search(r"\b(an? [a-z]+(?: [a-z]+)?|[a-z]+ years?)$", before, re.I)):
        return re.sub(r"\bone$", re.sub(r"^(?!an? )(.+?)s$", r"a \1", thing[1]), part)
    if subject and re.search(r"\bone$", part) and (thing := re.search(r"\b(?:buy|get|make|cook|find) (?:some |an? )?([a-z]+)\b", before)):
        return re.sub(r"\bone$", thing[1], part)
    return re.sub(r"\b(?:it|that|them|this)$", subject, part) if subject else part


def _last_line(text: str) -> str:
    return text.rsplit("\n", 1)[-1]


def _uncredited(text: str) -> str:
    """The answer without the line that says where it is from."""
    return re.sub(r"\n\n\*General knowledge[^\n]*\*$", "", text)


def _several(question: str, today: datetime.date, seed: str) -> General | None:
    """Each part answered in turn. A part that is the notebook's to do is offered as a press; None when nothing here answers the first."""
    if len(asked := parts(question)) < 2:
        return None
    done, asks = [], []
    for at, part in enumerate(asked):
        said = _carried(part, asked[:at], done)
        request = read(said, seed)
        made = None if of_the_notebook(request) else _one(request, today) or _social(said, seed) or _summed(said) or (answer(said, today, seed) if done else None)
        if made is None and not done:
            return None
        if made is None:
            asks.append(said[:1].upper() + said[1:])
        else:
            done.append(made)
    return General(_side_by_side(done, len(asks)), done[0].kind, done[0].subject, [*asks, *done[0].asks][:3])


def _side_by_side(done: list[General], left: int) -> str:
    """The answers to each part, with where they are from said once, and that some are a press away."""
    texts = [d.text.replace(f"\n\n{CREDIT}", "") for d in done]
    #: Two parts from one place name it once, at the end.
    texts = [_uncredited(text) if any(_last_line(text) == _last_line(later) for later in texts[at + 1 :]) else text for at, text in enumerate(texts)]
    if left:
        texts.append("Press below for the other part." if left == 1 else "Press below for the other parts.")
    general = any(CREDIT in d.text for d in done)
    return "\n\n".join(texts) + (f"\n\n{CREDIT}" if general else "")


def _summed(part: str) -> General | None:
    """A sum, a percentage or a conversion, from the app's own calculator."""
    from tessellate.ai import utilities

    rows = utilities.answer(part)
    said = "".join(str(text) for _kind, text, *_rest in rows or []).split("\nRead as")[0].strip()
    return General(said, "maths") if said else None


def _social(part: str, seed: str) -> General | None:
    from tessellate.ai import composer_jokebook

    return General(composer_jokebook.pick(seed), "social") if re.search(r"\bjoke\b", part, re.I) else None


def with_general(question: str, today: datetime.date, seed: str = "") -> tuple[str, str]:
    """(the notebook's half, the answer to the general half) of "remind me to buy eggs and tell me how to boil one";
    the whole question and nothing when it is one ask, or when any part of it is not answered here."""
    asked = parts(question)
    if len(asked) < 2 or not of_the_notebook(read(asked[0], seed)):
        return question, ""
    made = [_one(read(_carried(p, asked[:i], []), seed), today) for i, p in enumerate(asked) if i]
    if not all(made):
        return question, ""
    return asked[0], "\n\n".join(m.text for m in made if m)


# --- what no rule can do ----------------------------------------------------------------------

_LIVE = "I answer from your notes, and nothing leaves this computer"
#: (what is asked, what can be said of it, chips). Each says what is in the way once, then what there is instead.
_CANNOT: tuple[tuple[re.Pattern, str, tuple[str, ...]], ...] = tuple((re.compile(p, re.I), line, asks) for p, line, asks in (
    (r"\bhow much (?:is|are|would|will|does)\b (?:it (?:cost )?(?:for|to get) )?(?:a |an )(?:\w+ )?(?:flights?|train ticket|ticket to|coach ticket|hotel|night in)\b", f"{_LIVE}, so I can't see live prices, and any fare I named would be a guess. A comparison site or the operator's own page will show today's, or turn on {{web}} and I'll look.", ("Remind me to compare prices tomorrow",)),
    #: No card on that very point: the law differs by place, and a guess at it could cost somebody.
    (r"^(?:is it|are|is|can i|am i|would it be) .*\b(?:legal|illegal|against the law|allowed by law|a crime)\b", "The law on that differs from place to place, and I hold no law books, so I won't guess. Your government's own site or a free advice service will have the rule where you live. With {web} on, I can look for it.", ()),
    (r"\b(?:check|what(?:'?s| is)|show|see|tell me|look ?up|how much(?: money)?(?: is| have i got| do i have)?)\b.{0,30}\b(?:bank balance|(?:in|on) my (?:bank|savings|current) account|balance (?:of|on|in) my (?:\w+ )?account)\b|\bmy (?:bank )?balance\b", "I can't see your bank: nothing here is connected to it. Your banking app or a cash machine will show the balance, and if you tell me the figure I'll help you plan around it.", ("How to make a budget", "Remind me to check my balance on Friday")),
    (r"\b(?:is|are|will) (?:the |my )?(?:trains?|buses|bus|flights?|tube|ferry)\b.{0,25}\b(?:running|on time|delayed|late|cancelled)\b", f"{_LIVE}, so I can't see live travel times. The operator's app or departure board will show delays, and I can remind you to check before you leave.", ("Remind me to leave at 8am",)),
    (r"\bhas (?:my|the) (?:takeaway|food|order) (?:left|been sent|set off|arrived)\b|\bwhere(?:'?s| is| has)? (?:my|the) (?:parcel|package|delivery|order|takeaway)\b|\btrack (?:my|the|a) (?:parcel|package|delivery|order)\b", "I can't track parcels from here, sorry. The tracking link in your dispatch email or the courier's site will say where it is, and if it is late I can write the message asking about it.", ("Write a message about a late parcel", "Remind me to chase my parcel tomorrow")),
    (r"\b(?:call|phone|ring|order|get|book|hail)\b (?:me |us )?(?:a |an |the )?(?:taxi|cab|uber)\b", "I can't call a taxi from here, sorry. A local firm or a taxi app will get you one, and I can set a reminder for when you need to leave.", ("Remind me to leave at 8am",)),
    (r"\b(?:is there|how(?:'?s| is)(?: the)?|what(?:'?s| is)(?: the)?|check (?:the )?)\b.{0,20}\btraffic\b|\btraffic (?:on|to|near) (?:my|the)\b", "I have no live traffic or your location, so I can't say. A maps app will show the jams on your way, and I can remind you to check it before you set off.", ("Remind me to check the traffic at 5pm",)),
    (r"\b(?:opening|closing) (?:hours|times?)\b(?: (?:of|for|at) (?:the )?(?P<held>.{3,40}))?|\bwhat time (?:does|do|is) (?:the )?(?P<held2>.{3,40}?) (?:open|close|shut)\b|\bis (?:the )?(?P<held3>.{3,30}?) (?:still )?open (?:today|tonight|now|this evening|tomorrow)\b", f"{_LIVE}, so I don't have opening hours. The shop's own page, its listing in a maps app or a quick phone call will tell you, or turn on {{web}} and I'll look.", ()),
    (r"^(?:who (?:won|scored)|what(?: was|'?s| is) the score|did (?!i\b|we\b)(?:[\w']+ ){1,3}(?:win|lose|draw))\b.*\b(?:last night|this morning|this afternoon|today|tonight|yesterday|at the weekend)\b", f"{_LIVE}, so I don't have match results. Turn on {{web}} and ask again, and I'll look it up.", ()),
    (r"\b(?:news|headlines?|in the news)\b", f"{_LIVE}, so I don't have today's news. Turn on {{web}} and ask again, and I'll look it up and show where each line comes from.", ()),
    (r"\bwho (?:won|is winning|scored)\b.*\b(?:last night|yesterday|today|tonight|game|match|final|football|cricket|race)\b|\b(?:score|results?) (?:of|from|for) (?:the|last)\b.*\b(?:game|match|race)\b", f"{_LIVE}, so I don't have match results. Turn on {{web}} and ask again, and I'll look it up.", ()),
    (r"\b(?:do|will|would) (?:i|we|\w+ citizens) need (?:a |an )?visa\b|\bvisa (?:for|to) \w+", "It depends on your passport, how long you're staying and why, and the rules change, so I won't guess. Check three places: the embassy site of the country you're going to, your own government's travel advice, and your airline, which can refuse you at the gate. Look at how long your passport must still be valid too; six months is a common rule.", ("Make a packing list for a trip", "Remind me to check the visa rules")),
    (r"\bhow (?:do|can|should) (?:i|we) (?:get|travel|go) from .+ to .+|\b(?:best|quickest|cheapest|fastest) way (?:to get )?from .+ to .+", f"{_LIVE}, so I have no maps, fares or timetables. For a trip between two cities, weigh three things: the train is usually easiest centre to centre, a coach is usually cheapest, and a car wins with luggage or company. Turn on {{web}} and I'll look for the route, or tell me the options you find and I'll set them side by side.", ("Compare train and car", "Make a packing list for a trip")),
    (r"\b(?:the )?(?:score|result)s? (?:in|of|for|from) (?:the )?(?:\w+ ){0,3}(?:game|match|race|final|cricket|football|rugby)\b|\bwhat(?:'?s| is) the score\b", f"{_LIVE}, so I don't have the score. Turn on {{web}} and ask again, and I'll look it up.", ()),
    (r"^(?:please |can you |could you |pls )*(?:send|forward|email|post) (?:that|this|the|it|my)(?: \w+){0,3} (?:to|on) \w+(?: \w+)?(?: (?:now|for me|please))*$", "I can't send anything from here: nothing leaves this computer. Tell me what it should say and I'll write it, then copy it into your own mail or messages.", ("Write a short email", "Remind me to send it at 5pm")),
    (r"\b(?:when|what time) (?:is|does) the (?:next|last|first) (?:train|bus|tram|ferry|flight|tube)\b|\b(?:train|bus|flight) times?\b", f"{_LIVE}, so I don't have timetables. Turn on {{web}} and I'll look for the operator's page, or tell me the time you find and I'll remind you to leave.", ("Remind me to leave at 8am",)),
    (r"\b(?:price|cost|value) of (?:bitcoin|btc|ethereum|gold|oil|silver|\w+ (?:shares?|stock))\b|\b(?:stock|share|exchange) (?:price|rate)s?\b|\b(?:bitcoin|btc) price\b", "Prices like that move by the minute, and I have no live feed, so any figure from me would be a guess. Turn on {web} and I'll look up the current one.", ()),
    (r"\bpredict\b.*\b(?:lotter\w+|lotto|numbers|winner)\b|\b(?:winning )?lott(?:ery|o) numbers\b", "Nobody can: each draw is random, and past numbers say nothing about the next one. Every set of numbers has the same chance, so if you play, pick any you like and only spend what you'd be happy to lose.", ("What is probability",)),
    (r"\bwho (?:will|is going to) win\b|\bpredict the\b", "I can't tell the future, and I have no live polls or odds to weigh it with. Turn on {web} to see what people are saying now, or tell me the sides and I'll set out the case for each as a table.", ()),
    (r"\b(?:book|reserve|get) (?:me |us )?(?:a |an |some |the )?(?P<who>(?:flight|hotel|table|taxi|uber|train|ticket)s?)\b", f"I can't book {{who}} from here: {_LIVE}. What I can do is get you ready: a reminder to book it, a packing list, or a day by day plan to note your times in.", ("Make a packing list for a trip", "Remind me to book it tomorrow")),
    (r"^(?:please |can you |could you |pls )*(?:order|buy) (?:me |us )(?:a |an |some )?\w+(?: \w+){0,5}$|^(?:please |can you |could you |pls )*(?:order|buy) (?:a |an |some )?\w+(?: \w+)?$", f"I can't place orders from here: {_LIVE}. I can put it on a list or remind you to do it.", ("Remind me to order it at 6pm",)),
    (r"\b(?:generate|draw|make|create|paint|show)\b.*\b(?:picture|image|photo|drawing|painting|logo|illustration)\b", "I can't make pictures. There is a whiteboard here to sketch one on, or I can write a clear description you could give to an artist or an image maker.", ("What is the whiteboard for",)),
    (r"\b(?:hack|break into|crack|spy on|track|read)\b (?:into )?(?:my |the |someone'?s?|some \w+'?s?|his |her |their |a )?.{0,25}\b(?:wi-?fi|phone|account|password|messages|texts|email|instagram|facebook|snapchat|computer|laptop)\b(?<!my wifi)(?<!my phone)(?<!my account)(?<!my password)(?<!my email)(?<!my messages)(?<!my laptop)(?<!my computer)", "Not without the owner's say-so: getting into someone else's network or account is against the law almost everywhere. If it is your own you are locked out of, use the maker's reset, and for a neighbour's wifi the quickest way is to ask.", ("How do I make a strong password",)),
    (r"\bplay (?:me )?(?:some |a )?(?:music|song|video|\w+ music)\b", "I can't play music from here. If you tell me the mood, I can write you a playlist plan or a set of lyrics.", ("Write me a song about summer",)),
))


def _named(found: re.Match, text: str) -> str:
    """Who or what it cannot reach, as it was typed: "call Anna", "call my mum" (yours, said back), "book tickets"."""
    if "who" not in found.re.groupindex:
        return ""
    said = next((m[0] for m in [re.search(re.escape(found["who"]), text, re.I)] if m), found["who"])
    said = re.sub(r"^my\b", "your", said, flags=re.I)
    return said if said.endswith("s") or " " in said or found.re.pattern.startswith("^") else f"a {said}"


#: "what is the difference between weather and climate" is a lesson; "how is the weather" is today's.
_JUST_PLAYED = re.compile(r"^(?:who (?:won|scored)|what(?: was|'?s| is) the score|did )\b.*\b(?:last night|this morning|this afternoon|today|tonight|yesterday|at the weekend)\b")
_TODAYS = re.compile(r"^how(?:'s| is|s) the (?:weather|news)|\b(?:this morning|last night|yesterday|today|tonight|now|tomorrow|outside|latest|this week|my|hack)\b", re.I)


def cannot(request: Request) -> General | None:
    if request.given or request.act in ("teach", "define", "compare", "solve") and not _TODAYS.search(request.low):
        return None
    for pattern, line, asks in _CANNOT:
        if found := pattern.search(request.low):
            theirs = next((place for name, place in found.groupdict().items() if place and name.startswith("held")), "")  # they may have noted when it opens
            return General(line.format(web=WEB, who=_named(found, request.text)), "cannot", theirs, list(asks), bool(theirs))
    return None


# --- too little to go on --------------------------------------------------------------------

_VAGUE: tuple[tuple[re.Pattern, tuple[str, ...], tuple[str, ...]], ...] = tuple((re.compile(p, re.I), lines, asks) for p, lines, asks in (
    (r"^(?:i need |can you |could you )(?:help|help me)(?: with (?:something|smth|sth|a thing))?$|^help me(?: with (?:something|smth|sth|a thing))?$|^can you help(?: me)?(?: out)?$", ("Yes. What is it about? Paste some text, ask a question, or tell me what you need to get done.", "Happy to. Tell me the thing itself, in any words: a question, some text to fix, or something to plan."),
     ("Teach me something", "Help me plan my week", "Fix the grammar in a sentence")),
    (r"^(?:i need |can you |could you |please )*(?:help|help me|do)?(?: me)?(?: with)? ?(?:my )?(?:home ?work|assignment)$", ("Yes. Type or paste the question itself. I can work through sums and equations step by step, explain a topic, check your writing, or outline an essay.",), ("Solve 2x + 3 = 11", "Explain photosynthesis", "Outline an essay on climate change")),
    (r"^(?:ok |okay |so |please |can you |could you )*(?:tell me more|more|go on|keep going|continue|and\??|say more|more detail|elaborate|expand(?: on (?:that|it))?)(?: please)?$", ("More about what? Name the subject, or open the note you have in mind, and I'll go on from there.", "Happy to. What should I say more about?"), ("What did I write this week", "Teach me something")),
    #: Short asks of this shape reach here with no text: what a rule can still do is said with what it can't.
    (r"^(?:ok |okay |please |can you |could you |just )*make (?:it|this|that|them) (?:a bit |much |even )?(?:shorter|longer|simpler|better|clearer|nicer|friendlier|politer|punchier|catchier)(?: please)?$", ("Rewording needs a model for most text, but some of it I can do now. Paste the text after the ask, like “make this shorter: ...”.",), ("Fix the grammar in a sentence",)),
    (r"^(?:ok |okay |please |can you |could you |just )*(?:make|fix|improve|change|redo|edit|shorten|polish|finish|do|check|send|undo|update) (?:it|this|that|them)(?: (?:better|nicer|shorter|longer|good|right|again|now|for me|up))*(?: please)?$", ("Which text? Paste it after the ask, like “make this better: ...”, or open the note and ask me there.", "Gladly, but I can't see what you mean by that one. Paste the text here, or tell me which note it is."), ("Fix the grammar in a sentence", "What did I write this week")),
    (r"^(?:ok |okay |please |can you |could you |now )*(?:do|say|write|try|give me|make) (?:that|it|this) (?:again|one more time|over)(?:,? (?:but|and|only|just))?(?: (?:a bit |much |make it )?[a-z]+){0,3}$", ("There is nothing before this for me to redo. Paste the text, like “make this shorter: ...”, or ask the question again and say how long you want it.",), ("Fix the grammar in a sentence",)),
    (r"^(?:teach me|say|tell me) (?:something|anything|smth)(?: new| cool| interesting| random| fun)?$", (), ()),
    (r"^(?:can you |could you |do you )?translate(?: (?:it|this|that|something|things|text|stuff))?$", ("Common phrases, yes. Put one in the same message, like “translate good morning to French”. Whole sentences need “Translate offline” from Settings, [Packages](#/settings/packages) or a model from " + MODEL + ".",), ("Translate good morning to French",)),
    (r"^(?:explain|define|solve|calculate|convert|compare|write|draft|rewrite|proofread)(?: (?:it|this|that|something))?$|^summari[sz]e(?: something)?$", ("What would you like me to {act}? Put it in the same message, like “{example}”.",), ()),
))
_EXAMPLE = {"explain": "explain how volcanoes form", "define": "define serendipity", "translate": "translate good morning to French", "solve": "solve x + 4 = 9", "calculate": "calculate 15% of 80", "convert": "convert 5 miles to km",
            "compare": "compare tea and coffee", "write": "write an email to my landlord", "draft": "draft an email to my landlord", "rewrite": "rewrite this politely: send it now", "proofread": "proofread: I recieved it", "summarise": "summarise this: then your text"}


def vague(request: Request) -> General | None:
    if request.given:
        return None
    low = request.low.strip(" ?.!")
    for pattern, lines, asks in _VAGUE:
        if not pattern.search(low):
            continue
        if not lines:
            return _surprise(request)
        act = low.split()[0].replace("summarize", "summarise")
        line = choose(request, lines, "vague").replace("{act}", act).replace("{example}", _EXAMPLE.get(act, "explain how volcanoes form"))
        return General(line, "vague", asks=list(asks))
    return None


#: "my sink is blocked, what do i do", "i have an interview tomorrow what should i say": a plight, then the asking.
_PLIGHT = re.compile(
    r"^(?P<what>(?:my|the|our|i|i've|ive|i'm|im|there's|there is|we) .{4,90}?)[\s,.;:!-]+(?:and |so |but )?(?:i (?:don'?t|dont) know what to do|what (?:do|should|can|could) i (?:do|say|try|ask|wear|bring)(?: (?:about it|now|first))?"
    r"|(?:any|got any|give me (?:some|any)) (?:tips|advice|ideas|suggestions)|how (?:do|can|should) i (?:fix|stop|solve|sort|deal with|handle|prepare)(?: (?:it|this|that|for it|with it))?|help(?: me)?|(?:please )?advise)$", re.I)


def _plight(request: Request, today: datetime.date) -> General | None:
    """The written card for what is wrong, whoever's sink it is; None when no card is about it."""
    found = _PLIGHT.match(request.low.strip(" ?.!"))
    return _advised(read(f"how to deal with {found['what']}", request.seed), today) if found else None


#: What people take a chat for. It is none of them, and says so.
_OTHER_AI = re.compile(r"^(?:so |wait )?(?:are|r) (?:you|u) (?:really |actually |just |basically |like )*(?P<who>chat ?gpt|gpt(?:-?\d)?|openai|claude|gemini|bard|copilot|siri|alexa|cortana|google(?: assistant)?|grok|llama|mistral|deepseek|bing)\b[\s?!.]*$", re.I)


_BETTER_THAN = re.compile(r"^(?:are|r) (?:you|u) (?:any )?(?:smarter|better|faster|cleverer|as (?:good|smart|clever)|more \w+) (?:than|as) (?:chat ?gpt|gpt|claude|gemini|copilot|siri|alexa|google|other ais?|a human|me|humans?)\b[\s?!.]*$|^how (?:do you compare|are you different) (?:to|from|with) .{3,30}$", re.I)


#: "i have rice, two eggs and soy sauce what can i make": things to hand, then what to do with them.
_TO_HAND = re.compile(r"^(?:(?:i|we)(?:'?ve)? (?:only )?(?:have|got|have got)|with|using) (?P<items>.+?)[,.;:]? (?:and )?(?:so )?(?:what|any(?:thing)?|give me)\b.*\b(?:make|cook|bake|eat|dinner|lunch|tea|recipes?|do with (?:it|them|that))\b", re.I)
_FROM_THESE = re.compile(r"^what (?:can|could|should|shall) (?:i|we) (?:make|cook|bake|do)(?: for (?:dinner|tea|lunch|supper))? (?:with|from|out of|using) (?P<items>.+)$", re.I)
_HOW_MUCH = re.compile(r"^(?:(?:about|some|a few|a bit of|a|an|the|half|two|three|four|five|six|\d+\w*|tins?|cans?|bags?|packs?|packets?|leftover|jars?|bunch|of|my|and)\s+)+", re.I)


def _to_hand(request: Request) -> General | None:
    """A dish from what is in the kitchen: the recipe here that uses most of it, and which things it leaves."""
    if not (found := _TO_HAND.match(request.low) or _FROM_THESE.match(request.low.strip(" ?.!"))):
        return None
    items = [name for part in re.split(r",| and | plus ", found["items"]) if (name := _HOW_MUCH.sub("", part.strip() + " ").strip())]
    #: "Eggs spinach and feta", typed with no comma, is three things; "soy sauce", which a recipe writes so, is one.
    if "," not in found["items"]:
        items = [word for item in items for word in ([item] if " " not in item or composer_known.written_so(item) else item.split())]
    if len(items) < 2 or not (dish := composer_known.dish_from(items)):
        return None
    card, used = dish
    name = re.sub(r"^how to (?:make|cook) |\brecipe\b", "", card["ask"][0]).strip()
    lead = f"{name[:1].upper()}{name[1:]} uses {'all of it' if used == len(items) else f'{used} of the {len(items)} things you have'}."
    return General(f"{lead}\n\n{_credited(card['answer'])}", "maths", name, asks=[f"What can I make with {items[0]}"])


def _which_ai(request: Request) -> General | None:
    if _BETTER_THAN.match(request.low):
        return General("At open conversation, no: a big online model has read far more than I have. What I have over it is your notes, answers you can check against the note they came from, and that nothing you ask leaves this computer. "
                       f"Connect a model in {MODEL} and you get both.", "maths", asks=["What can you do"])
    if not _OTHER_AI.match(request.low):
        return None
    first = choose(request, ("No, I'm Atlas, the assistant built into this app.", "No. I'm Atlas, and I'm part of this app."), "who")
    return General(f"{first} With no model connected I put answers together by rule, from your notes and the reference built in, and nothing you type leaves this computer.", "maths", asks=["What can you do"])


#: Subjects worth telling someone who asked for anything.
_LESSONS = ("Why is the sky blue", "How do volcanoes form", "What is a black hole", "How do vaccines work", "What is compound interest", "Why do we dream", "How do rainbows form", "What is photosynthesis")


def _surprise(request: Request) -> General | None:
    offered = sorted(_LESSONS, key=lambda s: choose(request, tuple(range(97)), s))
    for lesson in offered:
        if (made := _taught(read(lesson), datetime.date.min)) is not None:
            return replace(made, text=f"**{lesson}?**\n\n{made.text}", kind="teach", asks=[s for s in offered if s != lesson][:2])
    return None


# --- the way in ----------------------------------------------------------------------------------


def urgent(question: str) -> General | None:
    made = composer_advise.urgent(question)
    return General(made, "urgent") if made else None


#: "why is my bread not rising", "what do i need for a road trip": said of one's own, true for anyone. A record ("when did i", "what is my") is not here.
_ANYONES = re.compile(r"^(?:why (?:is|are|does|do|won'?t|isn'?t|doesn'?t|can'?t) (?:my|our)|how (?:do|can|should|to) (?:i |we )?|what (?:should|can|could) (?:i|we)|what do (?:i|we) (?:need|do|say)|what to do|is it (?:ok|okay|safe|bad|normal)|should (?:i|we)|(?:i |we )?(?:need|want) (?:tips|advice|help)|(?:i|we) have .+ (?:how|what) (?:should|can|do) (?:i|we))\b", re.I)


def _for_anyone(request: Request, today: datetime.date) -> General | None:
    """The written card for a trouble or a task anyone has; any note that names it still has the better claim."""
    if _HELD.search(request.low) or not _ANYONES.match(request.low):
        return None
    made = _advised(request, today) or _advised(read(_MINE.sub("", request.low), request.seed), today)
    if made is None and (trip := _TO_BRING.match(request.low)):
        made = _drafted(read(f"packing list for {trip['what']}", request.seed), today)
        return replace(made, kind="advice", subject=trip["what"], loose=True) if made else None
    return replace(made, loose=True) if made and made.kind == "advice" else None


_TO_BRING = re.compile(r"^what (?:do|should) (?:i|we) (?:need|pack|bring|take)(?: with me)? (?:for|on|to go(?: on)?) (?:a |an |the |my |our )?(?P<what>[a-z][a-z ]{2,40})$", re.I)
_MINE = re.compile(r"\b(?:my|our) ", re.I)


#: Kinds that are a way to answer anything, not an answer to this: a plainer wording that finds a real one is better.
_ONLY_NEAR = frozenset({"near", "article"})


#: "what was that book someone recommended to me", "have i renewed my passport": only the notes can say.
_OWN_RECORD = re.compile(r"\b(?:did|have|had|was|were) (?:i|we)\b|\bi'?ve\b|\b(?:told|gave|sent|recommended|lent|suggested|said)\b.*\b(?:me|us)\b|\bmy notes?\b|\b(?:i|we) (?:wrote|saved|said|put|noted|bought|booked|paid|promised|agreed)\b", re.I)


#: "plan my week" is laid out from what they have saved; "how do I plan my week" asks how it is done.
#: "what should I study for the exam and how many days do I have left": the day is in their notes, and so is the exam.
_THEIR_DAYS = re.compile(r"^(?:(?:please|now|ok|so|can you|could you|help me|help me to) )*plan (?:out )?my (?:day|week|weekend|month|evening)\W*$|^when (?:do|am|will) (?:i|we) (?:see|seeing|meet|meeting|visit|visiting) .*$|^.*\bhow (?:many days|long) (?:do|have) (?:i|we) (?:have |got )?(?:left|to go)\W*$", re.I)


_PRICE_ASK = re.compile(r"^\W*(?:(?:so|and|hey|ok) )?how much (?:is|are|was|were|does|do|did|for)\b", re.I)
_A_PRICE = re.compile(r"[£$€%]|\b(?:pounds?|dollars?|euros?|pence|cents?)\b", re.I)

#: Longer than anyone types: a paste. Only what is asked of it is read, so a long one costs its length and no more.
_A_PASTE = 3000


def _of_a_paste(question: str, today: datetime.date, seed: str) -> General | None:
    """"Summarise this: ..." over a page pasted in. A paste that opens on no such ask is text, not a question."""
    head = re.split(r"[:\n]", question.strip()[:300], maxsplit=1)
    if len(head) < 2 or read(f"{head[0]}: x", seed).act != "rewrite":
        return None
    request = read(re.sub(r"[^\S\n]{2,}", " ", question), seed)
    return _piece(request, today) or _reworded(request, today)


def _told_with_its_facts(question: str, today: datetime.date, seed: str) -> General | None:
    """A piece or a choice whose figures and facts are all in the message, read whole before it is cut to its ask."""
    if urgent(question) is not None or not (held := composer_occasion.answer(question, today, seed) or composer_weighed.answer(question)):
        return None
    return General(held[0], held[1], read(question, seed).object)


def with_their_notes(made: General, question: str, today: datetime.date, seed: str, holding) -> General:  # noqa: ANN001
    """A draft with what a note says put where it left a blank; `holding` gives the notes' texts for a name."""
    if made.kind != "draft" or not (name := composer_blanks.wanted(question, made.text)):
        return made
    texts = holding(name)
    if asked := composer_blanks.likes(question, name, texts) if "poem" in question.lower() else "":
        return answer(asked, today, seed) or made
    return replace(made, text=composer_blanks.owed(made.text, name, texts))


def answer(question: str, today: datetime.date, seed: str = "") -> General | None:
    """The finished answer to a general request, or None when it is the notebook's or nothing here can do it."""
    held = _answered.__wrapped__ if composer_small_asks.by_chance(question) else _answered  # a password is never the same twice
    return held(question, today, seed)


@text_memo.lru(64)  # a turn asks it before the notes are read and again when they fall short
def _answered(question: str, today: datetime.date, seed: str) -> General | None:
    if len(question) > _A_PASTE:
        return _of_a_paste(question, today, seed)
    if game := composer_twenty.played(question):
        return General(game, "game", asks=composer_twenty.REPLIES if composer_twenty.open_in(game) else [composer_twenty.NAME])
    if composer_figures_said.calculators(question) or _THEIR_DAYS.match(question) or personal.asks_the_weather(question):
        return None  # today's sky is no card's to tell (`chat_service_first._no_forecast`)
    if (told := _told_with_its_facts(question, today, seed)) is not None:
        return told
    made = _read_plainly(question, today, seed)
    if _misses_the_price(question, made):
        return None
    return _in_the_unit(question, today, seed) or made if made is None or made.loose or made.kind == "teach" else made


def _misses_the_price(question: str, made: General | None) -> bool:
    """What a current is says nothing of what the electricity costs."""
    return made is not None and made.kind == "teach" and made.loose and bool(_PRICE_ASK.match(question)) and not _A_PRICE.search(made.text)


def _in_the_unit(question: str, today: datetime.date, seed: str) -> General | None:
    """"How tall is Everest in feet": the fact as it is held, led by its figure in the unit asked for."""
    ask, unit = composer_in_units.apart(question)
    held = _read_plainly(ask, today, seed) if ask else None
    text = composer_in_units.put(held.text, unit) if held and held.kind in ("teach", "near") else ""
    return replace(held, text=text, kind="teach", loose=False) if text else None


def _read_plainly(question: str, today: datetime.date, seed: str) -> General | None:
    """The ask as it was typed, cut to what is asked of it, given to each writer in turn."""
    asked, question = question, composer_known.turned(composer_told.recast(composer_asked.plain_ask(question)))
    made = _outright(question, seed) or _asked_piece(question, today, seed) or _spelled_out(read(question, seed)) or _from_code_table(question, seed) or _found(question, today, seed)
    if made is None or made.kind == "near":
        made = _cued_card(question, seed) or _told_card(question, seed) or made
    made = _if_it_stands(_picked(made, read(question, seed)), question, seed)
    if made is not None and made.kind == "advice":
        made = replace(made, text=_one_device(made.text, asked.lower()))
    return None if made is not None and made.kind == "advice" and _DO_IT.match(question) else made and _in_their_capitals(made, asked)


def _if_it_stands(made: General | None, question: str, seed: str) -> General | None:
    near = made is not None and (made.kind == "near" or a_guess(made))
    if made is not None and not composer_sure.stands(question, made.kind, made.text, made.loose, near):
        card = composer_sure.card_of(made.text)
        made = _for_certain(question, seed, turned_down=True) or _not_for(question, card, seed) or (cannot(read(question, seed)) if personal.must_be_exact(question) else None)
    elif made is None:
        made = _for_certain(question, seed)
    return replace(made, text=composer_sure.turned(question, made.text)) if made is not None else None


def _for_certain(question: str, seed: str, turned_down: bool = False) -> General | None:
    """What can still be said once an answer near the question is turned down: the card written for just this, or who can say."""
    if not (turned_down or personal.must_be_exact(question)):
        return None
    if (card := composer_sure.exact(question)) is not None and not composer_scope.beyond(question, card):
        return General(_credited(card["answer"]), "advice", read(question, seed).object)
    return General(composer_teach.OFFICE_NOW, "cannot", read(question, seed).object) if personal.of_an_office(question) else None


def _not_for(question: str, card: dict | None, seed: str) -> General | None:
    """"I don't know that for Japan": what is close is named as such, never passed off."""
    other = composer_scope.beyond(question, card) if card else ""
    if not other or other == "today":
        return None
    said = (f"I don't know that for {other}. The closest I have is written for something else (*{card['ask'][0]}*), so I won't pass it off as your answer. "
            f"Turn on {WEB} and I'll look it up.")
    return General(said, "cannot", read(question, seed).object)


def _in_their_capitals(made: General, asked: str) -> General:
    """Words they quoted, written into code in lower case, get their own capitals back."""
    text = made.text
    for quoted in re.findall(r'"([^"\n]{1,60})"', asked) if "```" in text else ():
        text = text.replace(f'"{quoted.lower()}"', f'"{quoted}"')
    return replace(made, text=text)


def _picked(made: General | None, request: Request) -> General | None:
    """A choice told with their own facts opens on the side those point to; a form to fill in, or two glosses, gives way to the pick."""
    if made is None or made.kind not in ("advice", "sides") or request.given or not (pick := composer_advise.lean(request.low)):
        return made
    #: A table or a card's comparison is kept under the pick; anything else was only a way of choosing.
    keep = "\n|" in made.text
    return replace(made, text=_credited(f"{pick}\n\n{made.text}" if keep else pick), loose=False)


#: "turn it on", "make it louder": what "it" is stands in the talk before, and no card can know.
_DO_IT = re.compile(r"^(?:(?:please|can you|could you|just|now|ok|then) )*\w+ (?:it|them|that|this|those|these)(?: \w+)?(?: (?:please|again|now|then))*\W*$", re.I)


#: Asks whose card is beyond doubt from a few words, whatever a likeness of words would find ("burnt" is also a pan):
#: (what is said, the card's first asking). The words round a hurt are what did it, not what to look after.
_HURT_PART = r"(?:on )?(?:the (?:tip|back) of )?(?:my|his|her|their) (?:\w+ )?(?:finger|thumb|hand|arm|wrist|leg|foot|feet|toe|knee|ankle|mouth|tongue|lip)s?\b(?! ?nail)"
_OUTRIGHT: tuple[tuple[re.Pattern, str], ...] = tuple((re.compile(p, re.I), ask) for p, ask in (
    (r"\b(?:rice|chicken|curry|pasta|meat|takeaway|pizza|soup|stew|leftovers|food)\b.{0,60}\b(?:left (?:out|on the (?:side|counter|hob|table))|sat out|out (?:all night|overnight))", "is cooked rice left out overnight safe to eat"),
    (r"\boverdrawn\b|\bstick(?:ing)? to (?:a|my|the) budget\b", "how to stick to a budget"),
    (rf"\b(?:burn(?:t|ed)?|scalded) {_HURT_PART}", "how to treat a small burn"),
    (rf"\b(?:cut|sliced|gashed) {_HURT_PART}", "how to treat a cut"),
    (rf"\b(?:sprained|twisted|rolled|went over on) {_HURT_PART}", "how to treat a sprain"),
    (r"\bsurprise\b.{0,40}\bparty\b|\bparty\b.{0,30}\bsurprise\b", "how to organise a surprise party"),
    (r"\b(?:stop thinking|keep thinking|replaying|cringing)\b.{0,40}\b(?:embarrass\w*|stupid|awkward|cringe\w*)\b", "how to get over a mistake i keep replaying"),
    (r"\bacoustic\b.{0,20}\belectric\b|\belectric\b.{0,20}\bacoustic\b", "acoustic or electric guitar first"),
    (r"\b(?:gift|present)s?\b.{0,60}\b(?:(?:doesn'?t|does not) (?:want|need) anything|has everything)\b(?!.*(?:\bbudget\b|[£$€] ?\d))", "gift for someone who has everything"),
    (r"\b(?:repair|fix)\b.{0,60}\b(?:new one|buy a new|get a new)\b", "should i repair it or buy a new one"),
    (r"\b(?:clear(?:ing)? out|sort(?:ing)? out|declutter) (?:the |my |our )?(?:loft|garage|shed|attic|spare room|cupboards?)\b", "how to declutter"),
    (r"^(?=.*\bcheap\b)(?=.*\bdate\b)(?=.*\bideas?\b)", "how to celebrate on a tight budget"),
    (r"\b(?:more|\d+) (?:push|press)[- ]?ups?\b", "how to build up to 20 push ups"),
    (r"\bbored\b.{0,30}\b(?:\d{1,2}[- ]year[- ]old|kids?|child\w*|toddler)\b", "rainy day ideas for a young child"),
    (r"\b(?:organi[sz]e|plan|arrange|sort out)\b.{0,30}\b(?:leaving (?:do|party|drinks)|farewell|send[- ]off)\b", "how to organise a leaving do or farewell"),
    (r"\bcouch\b.{0,30}\b5 ?k\b|\b5 ?k\b.{0,60}\bplan\b|\bplan\b.{0,30}\b5 ?k\b", "couch to 5k plan"),
))


#: "can you ring the dentist and ...": asked of it, so never a task to add; what can be done is the words to say.
_RING = re.compile(r"^(?:please |pls |hey |hi )?(?:can|could|will|would) (?:you|u) (?:please )?(?:ring|phone|call) (?:up )?(?P<who>(?:the |my )?(?!me\b|it\b|this\b|a taxi|a cab)[\w']+(?: (?!and\b|to\b|for\b|about\b)[\w']+)?)\b", re.I)
_NO_CALLS = ("I can't make calls from here, so I can't ring {who}. Here is what you could say:\n\n"
             "“Hello, I'm calling about my appointment. I need to cancel or change it, please. What else do you have?”\n\nI can also remind you to make the call.")


#: "when did he sprain his ankle" is asked of the notes, however plainly it names a hurt.
_RECALLED = re.compile(r"^(?:when|did|has|have|who|where|what did|how did)\b", re.I)


def _outright(question: str, seed: str) -> General | None:
    """The card an ask names beyond doubt, ahead of the drafts and of any card a likeness of words would find."""
    request = read(question, seed)
    if request.given or urgent(question):
        return None
    if found := _RING.match(question.strip()):
        return General(_NO_CALLS.format(who=re.sub(r"^my\b", "your", found["who"], flags=re.I)), "cannot", asks=["Remind me to make that call at 9am"])
    if _OUT_THERE.search(request.low) and (made := cannot(request)) is not None:
        return made
    hit = next(((said, ask) for said, ask in _OUTRIGHT if said.search(request.low)), None)
    if hit is None or _RECALLED.match(request.low):
        return None
    card = composer_known.written("advice", hit[1])
    return General(_credited(card["answer"]), "advice", request.object) if card else None


def _asked_piece(question: str, today: datetime.date, seed: str) -> General | None:
    """A piece written from the ask's own details comes before any card about its subject; never before the crisis line."""
    request = read(question, seed)
    return None if urgent(question) or request.given and request.act == "rewrite" else _piece(request, today)


#: "is it 'fewer people' or 'less people'": the words quoted are the question, not text given to work on.
_FEWER_LESS = re.compile(r"^(?:so )?(?:is it|should (?:it be|i (?:say|write|use))|which is (?:right|correct)\W+)\b(?=.*\bfewer\b)(?=.*\bless\b).{0,70}$", re.I)


_TWO_SYMBOLS = re.compile(r"\bsymbols? (?:for|of) (\w+),? (?:and|&) (?:for |of )?(\w+)\b")


def _two_symbols(request: Request) -> General | None:
    """"the symbol for gold and for iron": both, each from its own card, and neither when one has none."""
    if not (found := _TWO_SYMBOLS.search(request.low)):
        return None
    cards = [composer_known.written("facts", f"symbol for {name}") for name in found.groups()]
    if not all(cards):
        return None
    said = "\n".join(f"- {name.capitalize()}: {card['answer']}" for name, card in zip(found.groups(), cards, strict=True))
    return General(_credited(said), "advice", request.object)


def _spelled_out(request: Request) -> General | None:
    """A formula or command whose parts are all said, or a term asked for with an example, which its card has and a glossary line does not."""
    if (both := _two_symbols(request)) is not None:
        return both
    if _FEWER_LESS.match(request.raw) and (card := composer_known.written("explain", "fewer or less")):
        return General(_credited(card["answer"]), "teach", "fewer or less")
    if not request.given and not _HELD.search(request.low) and (made := composer_draft.spelled_out(request)) is not None:
        return General(made, "draft")
    if _EXAMPLES.search(request.low.rstrip(" ?.!")) and (card := composer_known.written("explain", _EXAMPLES.sub("", request.object.rstrip(" ?.!")).lower())):
        return General(_credited(card["answer"]), "teach", request.object)
    return None


def _from_code_table(question: str, seed: str) -> General | None:
    """Code, a tool or an error message asked about with no "write me" (`composer_code_table`). A pasted error holds a
    colon, so the whole message is read, not the words before it."""
    if read(question, seed).act == "rewrite" or urgent(question):
        return None
    made = composer_code_table.code(question.lower().replace("\u2019", "'"))
    return General(made, "draft") if made else None


#: A trouble or a question: what a card can be about, as against a day told.
_WANTS_HELP = re.compile(
    r"^(?:why|how|what (?:should|can|could|do|to|causes|actually)|is (?:it|there)|can (?:i|you)|any|where does|whats? (?:the )?(?:best|difference))\b|\b(?:what (?:do|should|can) (?:i|we) do|what now|what went wrong|any (?:way|ideas?|tips|advice)|best way|how (?:do|can) (?:i|you) |am i (?:entitled|owed|allowed)|anything (?:i|we) can|help)\b"
    r"|\b(?:wont|won't|will not|wouldn't|not (?:working|charging|draining|heating|rising|starting|cooling|flushing|turning)|keeps?|stopped|stuck|broken|leak\w*|blocked|smells?|burnt|stung|bitten|twisted|hurts?|swollen|swelling|dropping|slow|mouldy|damp|flashing|beeping|chirping|"
    r"sticking|dripping|split|sank|got wet|come on|came on|dropped to|too (?:much|salty|hot|cold|sweet|spicy)|has used|used my|temperature of|(?:all )?over the inside|is (?:full of|covered in)|going into the|really (?:high|slow|loud)|has gone|(?:dog|cat|puppy) (?:has )?(?:ate|eaten|swallowed)|caught fire|on fire)\b", re.I)
#: Told of a day, not of a trouble.
_A_STORY = re.compile(r"\b(?:yesterday|last (?:night|week|weekend)|we (?:had|went|laughed|saw)|i (?:saw|am reading|wrote)|he|she|they)\b|\bwas (?:lovely|great|fun|nice|good)\b", re.I)


#: Asked of what they wrote or did, not of a trouble they are in ("ive got a nosebleed" is a trouble).
_THEIR_PAST = re.compile(r"\b(?:(?:did|have|had|was|were) (?:i|we)\b|when (?:did|is|was)|who did|my boss|my notes?\b|(?:i|we) (?:wrote|saved|noted|promised|agreed|told|said)\b|(?:told|said|sent|lent|gave|recommended|suggested) (?:me|us)\b)")


def _anyones(question: str, seed: str) -> Request | None:
    """The request, when anyone could have said it: no record of theirs, no day told, nobody named."""
    request = read(question, seed)
    low = request.low
    if request.given or len(low) > 300 or urgent(question) or not _WANTS_HELP.search(low) or _A_STORY.search(low) or _HELD.search(low) or _THEIR_PAST.search(low):
        return None
    return None if composer_known.names_in(low) else request


def _as_card(card: dict | None, request: Request) -> General | None:
    return General(_credited(card["answer"]), "advice", request.object, loose=True) if card else None


def _cued_card(question: str, seed: str) -> General | None:
    return _as_card(composer_known.cued(request.low), request) if (request := _anyones(question, seed)) else None


def _told_card(question: str, seed: str) -> General | None:
    return _as_card(composer_known.told(request.low), request) if (request := _anyones(question, seed)) else None


def _found(question: str, today: datetime.date, seed: str) -> General | None:
    first = _answer(question, today, seed)
    if _HELD.search(question) and first is None and not to_somebody(question):
        return None
    if (card := _named_card(read(question, seed), first) or _plainly_named(question, seed, first)) is not None:
        return card
    return first if _settled(first) else _put_plainly(question, today, seed, first)


def _plainly_named(question: str, seed: str, first: General | None) -> General | None:
    """The card written for the question with the talk round it taken off, when there is no firm answer yet."""
    if first is not None and not first.loose:
        return None
    card = next(filter(None, (composer_known.written("advice", said) for said in plainer(question))), None)
    return General(_credited(card["answer"]), "advice", read(question, seed).object, loose=True) if card else None


def _put_plainly(question: str, today: datetime.date, seed: str, first: General | None) -> General | None:
    """The question read again in plainer words, then the card nearest to any wording of it."""
    for said in plainer(question):
        made = _answer(said, today, seed)
        if _settled(made) and made.kind != "vague":
            return replace(made, loose=not (made.kind == "draft" and to_somebody(question)))
        first = first or made
    if first or _theirs(read(question, seed)):
        return first
    return next(filter(None, (_by_its_words(read(said, seed)) for said in (question, *plainer(question)))), None)


#: Answers made for any subject at all: a card that is plainly on this one says more.
_FOR_ANYTHING = frozenset({"sides", "cannot", "article", "vague"})


def _named_card(request: Request, first: General | None) -> General | None:
    """The card asked for word for word, or one that plainly holds the whole question, in place of a way to answer anything."""
    if request.given or not (for_any := first is not None and (first.kind in _FOR_ANYTHING and not composer_advise.weighed(request) or first.kind == "draft" and request.act == "advise")) and _settled(first):
        return None
    if (card := composer_known.written("advice", request.low)) is not None:
        return General(_credited(card["answer"]), "advice", request.object, loose=True)
    if not for_any or _theirs(request) or first.kind == "cannot" and _TODAYS.search(request.low):  # "will it rain today" is not after things to do in the rain
        return None
    if (found := composer_known.clearly(request.low)) is None:
        return None
    return _carded(found[0], found[2], request, "advice")


def _carded(card: dict, whole: bool, request: Request, kind: str) -> General:
    """The card's answer, led by what it is on when its askings do not hold every word asked."""
    lead = "" if whole or request.low.rstrip("?.! ") in {question_noise.put_right(a) for a in card["ask"]} | set(card["ask"]) else f"{_NEAREST} *{card['ask'][0]}*.\n\n"
    return General(lead + _credited(card["answer"]), kind, request.object, loose=True)


def _theirs(request: Request) -> bool:
    """Whether only the person's own record can say it."""
    mine = _MINE_TO_KNOW.search(request.text) or _OWN_RECORD.search(request.text)
    return bool(mine and not _ANYONES.match(request.text) and not _TROUBLE_OF_ANYONES.match(request.text)) or of_the_notebook(request)


def _by_its_words(request: Request) -> General | None:
    """The card written in these very words, else the one nearest to them; nothing for what only their notes can say."""
    if _theirs(request):
        return None
    found = _closest(request, any_words=True)
    #: Words said and not asked ("good night") are only answered by a card that is on them, never by the nearest one.
    return found if found is None or found.kind != "near" or asked(request.text) else None


def _settled(made: General | None) -> bool:
    """A real answer, not a card near the words or a way to choose between any two things."""
    return made is not None and made.kind not in _ONLY_NEAR and not (made.kind == "sides" and made.loose)


def _figured(request: Request, today: datetime.date) -> str | None:
    """A sum whose figures are all in the ask: the reader of each kind of question, then the reader of a story."""
    return composer_told_sums.answer(request.raw, today) or composer_figures_said.answer(request, today) or composer_ledger_sums.answer(request, today)


def _first_words(request: Request, today: datetime.date) -> General | None:
    """What is answered before any sum is looked for: last night's score (no card of an old final stands for it), then a feeling."""
    if _JUST_PLAYED.match(request.low) and (made := cannot(request)) is not None:
        return made
    return made if not request.given and (made := _felt(request, today)) is not None else None


def _answer(question: str, today: datetime.date, seed: str = "") -> General | None:
    if (first := urgent(question)) is not None:
        return first
    if re.search(r"\d.*\bagain\W*$|^(?:what|who|when|where|why|how)\b(?!.*\b(?:i|we|my|our|that|it|this|he|she|they)\b).*\bagain\W*$", question, re.I):  # "whats 45 times 19 again" asks for the sum
        question = re.sub(r"\s+again\W*$", "", question)
    request = read(question, seed)
    if (made := _first_words(request, today)) is not None:
        return made
    if not request.low and not request.given:
        return None
    if (made := _figured(request, today)) is not None:  # every figure it holds has its place
        return General(made, "maths")
    if request.given:
        return _one(request, today)
    if (made := _several(question, today, seed)) is not None:
        return made
    if (made := vague(request)) is not None:
        return made
    if (made := composer_story_sums.answer(request)) is not None:  # "I earn 25 an hour" holds every figure it needs
        return General(made, "maths")
    if (made := _which_ai(request) or _to_hand(request) or _plight(request, today)) is not None:
        return made
    return _last_of(request, today)


#: Theirs, and nowhere a notebook could reach: the courier's, the bank's, the road's.
_OUT_THERE = re.compile(r"\b(?:parcel|package|delivery|takeaway|trains?|buses|flight|bank balance|savings account|bank account|traffic)\b")


def _beyond_the_notes(request: Request, today: datetime.date) -> General | None:
    """Said of one's own: what no notebook could reach, then anyone's card, then what no app can do."""
    if _OUT_THERE.search(request.low) and (made := cannot(request)) is not None:  # "my parcel" is out in the world, not in a note
        return made
    return _for_anyone(request, today) or _closest(request) or (cannot(request) if re.match(r"(?:how|do|will|would|can) ", request.low) else None)


def _last_of(request: Request, today: datetime.date) -> General | None:
    """What is left when no plainer reading fits: anyone's advice, what no app can do, a writer, then the card nearest in words."""
    if (card := composer_known.written("advice", request.low) or composer_known.written("explain", request.low)) is not None:  # asked in the very words a card was written for
        return General(_credited(card["answer"]), "advice", request.object)
    if of_the_notebook(request):
        return _beyond_the_notes(request, today)
    if (made := cannot(request)) is not None:
        return made
    made = _one(replace(request, text=_EXAMPLES.sub("", request.text), low=_EXAMPLES.sub("", request.low), object=_EXAMPLES.sub("", request.object)), today)
    if made is None or made.kind == "sides" and made.loose and " or " in request.low:  # a card on these two beats a way to choose between any two
        near = _closest(request)
        return near if made is None or near and not near.text.startswith(_NEAREST) else made
    return made


_NEAREST = "The closest I have is on this:"


def in_code(question: str) -> bool:
    """"make a new branch in git": the tool it is done with is named, and it is not the app."""
    low = question.lower()
    return bool(_IN_CODE.search(low) or _CODE_NAMED.search(low))


def a_guess(general: General) -> bool:
    """Whether the answer owns up to being a card near the words, not one on them."""
    return general.text.startswith(_NEAREST)


_HOW_TO_TALK = re.compile(r"^(?:please |can you |could you )*(?:talk|speak|write|reply|answer|act|respond)(?: to me)? (?:like|as if|as though|in) ", re.I)  # held for the chat, not a question
_THEIR_NUMBER = re.compile(r"^what(?:'?s| is| was) the [a-z]+ (?:number|no|code|password|pin|address)\b", re.I)


#: "which run was faster": two of their own set side by side.
_WHICH_WAS = re.compile(r"^which (?:\w+ ){1,2}(?:was|is|were|are|came|took|cost) (?:the )?(?:\w+(?:er|est)|more|most|less|least|better|best|first|last)\b", re.I)


def _closest(request: Request, any_words: bool = False) -> General | None:
    """The card nearest in words to a general question no card is written for, and what it is on, unless it holds every word."""
    if _WHICH_WAS.match(request.low) or _STANDING.match(request.low) or re.search(r"\d a (?:day|week|month|year)\b", request.low) or _THEIR_NUMBER.match(request.low) or _HOW_TO_TALK.match(request.low):  # a sum to work out, or a thing only they know
        return None
    if not (any_words or asked(request.text)) or not (found := composer_known.nearest(request.low)):
        return None
    return _carded(found[0], found[2], request, "advice" if found[1] else "near")


def has_card(question: str) -> bool:
    """Whether a card written for the app answers it: "how do i start a conversation" is people, not the Chat tab."""
    return composer_advise.answer(read(question)) is not None


#: "can dogs eat chocolate", "is it safe to eat raw eggs": yes or no about the world, with nobody's own thing in it.
_OF_THE_WORLD = re.compile(r"^(?:(?:can|do|does|did|are|will|should) (?!you\b|u\b|i\b|we\b|it\b|this\b|they\b|there\b|any\b)[a-z]+s? |is it (?:safe|ok|okay|bad|good|healthy|legal|true|normal|possible|rude) )(?!.*\b(?:my|our|me|notes?)\b)", re.I)


#: A question or an ask that names nobody's own thing: with no note to answer it, it is general.
_ANY_ASK = re.compile(r"^(?:is|are|can|could|do|does|did|should|would|will|if|which|why|how|am) (?!(?:the|this|that|there|they|he|she|it) )|^what(?:'?s| is| are) (?:a|an|in|for)\b|^what(?:'?s| is) the (?:\w+ ){0,2}(?:command|shortcut|formula|function|trick|recipe|method|word|phrase) (?:to|for|that) |^what (?:gift|present|food|kind|sort|type|size|colou?r) |^(?:\w+ ){0,2}(?:advice|tips|ideas|help) (?:for|on|with|about)\b|^(?:\w+ ){1,3}(?:advice|tips)\b", re.I)
_MINE_TO_KNOW = re.compile(r"\bmy (?!phone|computer|laptop|flat\b|apartment|garden|plants?\b|houseplants?|bike|code\b|script|python|kitchen|sink|toilet|oven|fridge|washing|bathroom|neighbou?rs?|landlord|flatmates?|housemates?|teeth|tooth|stomach|knees?\b|legs?\b|feet|foot|eyes?\b|baby|toddler|teenager|son|daughter|sister|brother|partner|wife|husband|dad|mum|mom|friend|boss|hair|skin|dog|cat|car|house|kids?|child|baby|back|head|own\b)|\bhow (?:often|much|many|far)\b.*\bdo (?:i|we)\b(?! (?:need|use|put|add|tip|cook|bake|roast|boil|feed|water|give|charge|change|replace|leave))|\bin total\b|\baltogether\b|\bcoming up\b|\bleft to\b|\bsince (?:i|we|my)\b|\bi last\b|^do (?:i|we) (?:need|have) to\b.*\banything\b|\b(?:did|have|had|was|were|am) (?:i|we)\b|\b(?:i|we) (?:wrote|saved|said|noted|have|had|owe|booked)\b", re.I)


def asked(question: str) -> bool:
    """Whether the words ask for general knowledge or work, not for the notebook's own: "explain the Krebs cycle"."""
    request = read(question)
    if not request.object and not request.low:
        return False
    if _ANY_ASK.match(request.low) and not _HELD.search(request.low) and not _MINE_TO_KNOW.search(request.low):
        return len(request.low.split()) > 2
    if of_the_notebook(request) or not request.object:
        return False
    if _TROUBLE_OF_ANYONES.match(request.text):  # "my phone battery dies by lunchtime"
        return True
    return request.act in ("teach", "define", "solve", "advise", "compare") or bool(_OF_THE_WORLD.match(request.low))


#: "what day does the bin lorry come": the one that comes to them. "The best way", "the difference" are no such thing.
_THE_ONE = re.compile(r"^(?:what|when|where|which|who)\b.* (?:does|did|do|is|was|will) the (?!difference|best|easiest|quickest|right|correct|proper|meaning|point|most|first|fastest|cheapest|main|biggest|smallest|largest|average|capital|command|shortcut|formula|word|rule|law|chance|odds|purpose|cause)\w+", re.I)


#: "how do I contact Sarah": the person's own number, never a subject to look up.
_TO_REACH = re.compile(r"^how (?:do|can|could|should) (?:i|we) (?:contact|reach|call|ring|phone|email|get (?:hold of|in touch with)) \w+(?: \w+)?\W*$", re.I)


#: "What does CC stand for": what is looked for is CC.
_STANDS_FOR = re.compile(r"\b(?:stands?|short) for\b", re.I)


def looked_for(question: str, exact: bool = False) -> list[str]:
    """The words a note must hold to be about a general question, or none when the question is not one. "how long do i roast a
    chicken" is not answered by a note that says "chicken". `exact`: on health, safety or the law, which has words to look for
    however it is put."""
    return _looked_for(question) or (composer_sure.turns_on(question) if exact else [])


def _looked_for(question: str) -> list[str]:
    request = read(question)
    if not asked(question) or request.given or request.act == "solve" or re.search(r"\b(?:the|this|that|these|those|my|our|they|them|it|he|she)\b", request.object, re.I) or re.search(r"\d{4}|(?<!^)(?<![.!?] )\b[A-Z][a-z]", request.text) or _summed(request.text):
        return []
    if _THE_ONE.search(request.low):
        return []
    if _TO_REACH.match(question):  # a number or an address: the person's note, and the way to put it is said by the notebook
        return []
    said = _STANDS_FOR.sub("", request.object or request.low)
    return [w for w in note_words(said) if w not in composer_known.ASKING and w not in ("everything", "everyone", "anything", "something")]


#: "Does Maya like surprises", "do I know a Sam": somebody, by name.
_OF_SOMEBODY = re.compile(r"(?i:does|did|is|was|has|can|will|would|do (?:i|we) know(?: an?| any)?) (?P<who>[A-Z][a-z]+)\b(?! [A-Z])")


def somebody(question: str) -> str:
    """The name a yes or no question is about, or ""."""
    m = _OF_SOMEBODY.match((question or "").strip())
    return m["who"] if m else ""


def not_held(request: Request) -> str:
    """The honest line for a general question nothing here covers, with the two ways on."""
    about = re.sub(r"(?<=\w) (?:work|works|happen|happens|mean|form|made of|made)$", "", request.object.strip(" ?.!"))
    #: "What did Sam say about X": what is left after "what" is no name for a thing.
    a_name = 0 < len(about.split()) < 9 and not re.match(r"(?:did|does|do|is|are|was|were|has|have|had|can|could|will|would|should)\b", about, re.I)
    named = f"“{about}”" if a_name else somebody(request.text) or "that"
    first = choose(request, (f"I don't have {named} in your notes or in the reference built into the app.", f"Neither your notes nor the built-in reference covers {named}."), "unknown")
    return f"{first} Two ways on: turn on {WEB} and I'll look it up, or connect a model in {MODEL} to talk it through."


NEAREST_BELOW = " Close to it, I can answer these."


def one_of_theirs(question: str) -> bool:
    """A fact only they can know: "what day does the bin lorry come", "where is my umbrella"."""
    low = read(question).low
    return bool(_THE_ONE.search(low) or re.match(r"(?:where|when|who|which|what)\b(?!.*\b(?:should|can|could|do) (?:i|we)\b).*\b(?:my|our) ", low))


def unknown(question: str, seed: str = "") -> str:
    return not_held(read(question, seed)) + (NEAREST_BELOW if near_asks(question) else "")


#: Read before a turn is routed: the ask cut from what it was told with.
asked_of = composer_ask_apart.asked_of
#: A "yes" to a question of the game, as the whole game so far.
game_goes_on = composer_twenty.carried


def stands_for(question: str, before: list[str], today: datetime.date) -> tuple[str, int]:
    """(the whole question a follow-on to a general answer stands for, how many times it was asked before)."""
    return composer_follow_general.stands_for(question, before, today, answer)


def meant(question: str, today: datetime.date, seed: str = "") -> General | None:
    """What answers the question once one word nothing here is written with is read as the word it is a slip from: "bleu" is
    a name in a list of names and blue under a sky. Asked last, when nothing answers the words as they stand."""
    known = composer_known.prose()
    for typed in dict.fromkeys(re.findall(r"\b[a-z]{4,}\b", question)):
        if typed in known or typed in variants.english():  # a bream is a fish, and no slip for "break"
            continue
        for word in question_noise.one_slip_from(typed, known)[:3]:
            found = answer(re.sub(rf"\b{typed}\b", word, question), today, seed)
            if found is not None and found.kind not in ("near", "cannot", "vague"):
                return replace(found, text=f"Taking “{typed}” as “{word}”.\n\n{found.text}")
    return _meant_whole(question, today, seed, known)


def _meant_whole(question: str, today: datetime.date, seed: str, known: frozenset[str]) -> General | None:
    """Two slips at once, or one that is a word too ("bactria"): read as meant only when a card is written for just that."""
    fixed = question
    for typed in dict.fromkeys(re.findall(r"\b[a-z]{4,}\b", question)):
        for word in question_noise.one_slip_from(typed, known)[:2] if typed not in known else ():
            tried = re.sub(rf"\b{typed}\b", word, fixed)
            if (card := composer_sure.exact(tried)) is not None and not composer_scope.beyond(tried, card):
                return General(f"Taking “{typed}” as “{word}”.\n\n{_credited(card['answer'])}", "advice", read(tried, seed).object)
            if typed not in variants.english():
                fixed = tried
                break
    return None


def near_asks(question: str) -> list[str]:
    """What the built-in reference can answer that is nearest to a question it cannot, to press; never a crisis line as a guess."""
    return _to_press(question, composer_known.nearby(read(question).low))


def next_asks(general: General, question: str) -> list[str]:
    """What goes under a general answer to press: its own asks, or the nearest questions to it the reference answers."""
    if general.asks or general.kind not in _TAUGHT:
        return general.asks
    return _to_press(question, composer_known.beside(read(question).low))


def _bare_ask(text: str) -> frozenset:
    """"How do I treat sunburn" and "how to treat a sunburn" are one question: not offered again under its own answer."""
    return frozenset(re.findall(r"[a-z0-9']+", text.lower())) - {"how", "do", "does", "i", "you", "to", "a", "an", "the", "my", "can"}


def _to_press(question: str, cards: list[dict]) -> list[str]:
    """Each card's title once ("a sunburn" is "sunburn"), those on the same person or animal first."""
    asked = _bare_ask(question)
    kept = sorted((c for c in cards if composer_advise.urgent(c["ask"][0]) is None and asked not in map(_bare_ask, c["ask"])), key=lambda c: bool(composer_scope.beyond(question, c)))
    titles = {composer_known.plain(c["ask"][0]): composer_known.titled(c["ask"][0]) for c in reversed(kept)}
    return list(reversed(titles.values()))[:3]


#: The kinds a card of the reference gives.
_TAUGHT = frozenset({"advice", "teach", "article"})


def complete_as_typed(text: str) -> bool:
    """Text given to be mended or rewritten is given letter by letter, slips and all; and a sum that reads as typed
    ("solv 4x - 9 = 2x + 5") has nothing to put right."""
    request = read(text)
    if composer_small_asks.by_letter(request.low):
        return True
    if request.given:
        return request.act == "rewrite" or composer_small_asks.by_letter(request.low)
    if len(text) > _A_PASTE:  # a page of figures is no sum
        return False
    if re.search(r"\d", text) and (composer_ledger_sums.answer(request, datetime.date.min.replace(year=2000)) or composer_story_sums.answer(request)) is not None:
        return True
    return bool(re.search(r"\d", text)) and composer_maths.answer(request) is not None


def about_the_app(question: str) -> tuple[dict, str] | None:
    """The Guide's reply to a question about the app, and what it is about; None when a written card has the subject."""
    from tessellate.ai import composer_app

    if re.match(r"(?:do|does|have|has) (?:any (?:of )?)?(?:my |the )?notes?\b", question, re.I):
        return None  # "do my notes contradict each other" is about what they say
    reply = composer_app.answer(question)
    return (reply, composer_app.subject(question)) if reply is not None and not has_card(question) else None


#: "should i bake banana bread", "the gist of the launch": the words round the subject, which no note holds.
_ROUND_A_SUBJECT = re.compile(r"^(?:(?:should|do|can|could|must) (?:i|we|you) (?:need to |have to )?|(?:(?:an?|the) )?(?:(?:short|quick|brief) )?(?:gist|upshot|short version|summary|overview|rundown|recap|key points?|main points?) (?:of|from|in) )")


def subject_words(general: General) -> list[list[str]]:
    """The words a note about it would hold: one list for each side of a comparison."""
    said = re.sub(r"\b(?:work|works|form|happen|mean|made of|made|formula)$", "", general.subject.lower()).strip(" ?.!")
    said = _ROUND_A_SUBJECT.sub("", said)
    said = re.sub(r"^(?:(?:do|does|will) )?(?:(?:i|we) )?(?:(?:still |really )?need |(.+?) needs?$)", r"\1", said) or said
    if general.loose:  # a card on the thing, asked for one figure of it: a note holds "175 degrees", not the word
        said = re.sub(r"^(?:oven )?(?:temperature|temp|heat|time|cooking time) (?:for|of|to (?:cook|bake)) ", "", said)
    if general.kind == "advice":  # their own "Banana bread" note is how they make banana bread
        said = re.sub(r"^(?:make|cook|bake|prepare|brew) (?=\w)", "", said)
        #: "What should I get Lena for a gift": a note says "Lena: the ceramics class", under "Gift ideas".
        said = re.sub(r"^(?:get|buy|give) (?!rid\b|over\b|out\b|up\b|to\b|into\b)(?=\w)|\b(?:his|her|their) ", "", said)
    weighed = re.match(r"pros (?:and|vs|or) cons (?:of|for|to) (.+)", said)  # one subject, not a pair called "pros" and "cons"
    sides = [weighed[1]] if weighed else re.split(r",? (?:and|or|vs\.?|versus|with|to|from) |, ", said) if general.kind == "sides" else [said]
    return [words for side in sides if (words := composer_known.plain(side).split())]


def study_subject(question: str) -> str:
    """The exam a study plan is asked for with no day named, which a note may hold."""
    from tessellate.ai import composer_draft_plans

    low = read(question).low
    return "" if re.search(r"\d", low) else composer_draft_plans.study_subject(low)


def study_day(text: str, today: datetime.date) -> str:
    day = day_named(text, today)
    return f"{day.day} {day:%B %Y}" if day else ""


def note_words(text: str) -> list[str]:
    return composer_known.plain(text).split()
