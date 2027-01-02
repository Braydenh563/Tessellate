"""Where a sentence stops being somebody's word: a doubt, a condition, a question put to somebody, the news, and the
things people say they will do that are their own business ("Tom is going to move house").

`ai/promises_read.py` asks these before it reads a promise made or kept. Each errs on the side of saying nothing: a
wrong line in the list of what somebody owes is worse than a missing one."""

from __future__ import annotations

import re

from tessellate.core import text_memo

#: "Ask Lena if Tom sent it": the asking is said, and what follows is not. The words before are read, up to `cut`.
_ASKED_IF = re.compile(
    r"\b(?:[Aa]sk(?:ed|ing)? (?:[^\s,.;]+ ){0,3}?|[Cc]heck(?:ed|ing)? (?:with (?:[^\s,.;]+ ){1,3}?)?|[Ss]ee |[Ff]ind out |[Ff]ound out |(?:me|us) know )"
    r"(?P<cut>if|whether)\b"
)
_OPENS = re.compile(
    r"^(?:(?i:if|when|unless|once|maybe|perhaps|what if|should|could|would|hopefully)\b"
    r"|(?:Has|Have|Had|Did|Does|Do|Is|Are|Was|Were|Can|Might|Will) (?:he|she|they|you|I|we|it|the|my|our|[A-Z][a-z]+)\b)"
)
_DOUBT = re.compile(
    r"\bI(?:'m|’m| am| was| still| do| really| just)? (?:doubt|wonder|hope|think|guess|suppose|assume|imagine|suspect|reckon|believe|bet)\b"
    r"|\b(?:reckons|thinks|believes|hopes|expects|guesses|doubt(?:ful|s)?|wondering|wonder|whether|unsure|hopefully|hoping|assuming|supposedly|presumably|allegedly|reportedly|apparently|"
    r"not (?:sure|certain|clear|convinced)|no idea|fingers crossed|according to)\b"
    r"|(?:n't|n’t|\bnot) (?:think|know|believe|expect|suppose)\b"
)
_CONDITION = re.compile(
    r"\bif\b(?<!even if)(?<!as if)(?! (?:possible|poss|needed|necessary|not|only)\b)"
    r"|\b(?:unless|as long as|so long as|in case|on condition|depending on|subject to)\b|(?:^|, )provid(?:ed|ing)\b|\bprovid(?:ed|ing) that\b",
    re.IGNORECASE,
)
#: What comes after one of these has not happened: "I'll pay once Tom has sent it", "make sure Priya signed".
_NOT_YET = re.compile(r"\b(?:once|until|till|as soon as|by the time|when(?= [^,;]{1,40}\b(?:has|have)\b))\b", re.IGNORECASE)
_TO_CHECK = re.compile(r"^(?:I )?(?:(?:need|have) to )?(?:check|make sure|ensure|verify|confirm)\b", re.IGNORECASE)
_SAID_BY = re.compile(r", (?P<by>[^,]{2,40}?) (?:said|says|say|reported|reports|expects?|predicts?|predicted)\W*$")


@text_memo.lru(1)
def _said(sentence: str) -> tuple[int, bool, int]:
    """How far in it is said, whether it opens as a question or a doubt or holds one, and where a condition starts. Both of
    the next two ask, one after the other."""
    asked = _ASKED_IF.search(sentence)
    end = asked.start("cut") if asked else len(sentence)
    if _OPENS.match(sentence) or _DOUBT.search(sentence, 0, end):
        return end, True, 0
    condition = _CONDITION.search(sentence)
    return end, False, condition.start() if condition else end


def made_until(sentence: str) -> int:
    """How far into a sentence a promise can be read as made: 0 is nowhere, all of it is the plain case."""
    end, doubted, condition = _said(sentence)
    return 0 if doubted or condition < end else end


def kept_until(sentence: str) -> int:
    """How far in it can say that something happened."""
    end, doubted, condition = _said(sentence)
    if doubted or _TO_CHECK.match(sentence):
        return 0
    not_yet = _NOT_YET.search(sentence)
    return min(end, condition, not_yet.start() if not_yet else end)


def said_by(sentence: str) -> str:
    """Who a sentence is put down to at its end, unless it is he, she or they: "analysts" in ", analysts said"."""
    m = _SAID_BY.search(sentence)
    by = m.group("by") if m else ""
    return "" if by.casefold() in ("he", "she", "they", "i") else by


# -- their own business ----------------------------------------------------------

_FOR_US = re.compile(r"\b(?:me|us|my|our|mine|ours)\b", re.IGNORECASE)
#: Things people do that open on a verb of giving and give nobody anything.
_IDIOM = re.compile(
    r"^(?:call it (?:a|quits|off)|move (?:house|home|in|into|out|on|away|to|back|up|abroad|flats?|country)"
    r"|make (?:it\b|sure|do\b|up\b|time|sense|way|friends|history|a (?:start|fuss|mess|living|move|fortune|difference|decision))"
    r"|take (?:part|place|off|up|it easy|after|(?:(?:the|a|an|his|her|their|my|some) )?(?:[a-z]+ )?(?:train|bus|tram|tube|taxi|cab|ferry|plane|flight|"
    r"coach|metro|stairs|break|nap|shower|bath|rest|walk|seat|days?|weeks?|months?|year|time|holiday|risk|blame|hint|turn|course|exam))\b"
    r"|get (?:there|here|home|in|up|on|off|out|married|better|going|away|ready|dressed|used|over|to)\b"
    r"|give (?:up|in|birth|a (?:talk|speech|lecture|concert|try|go))\b|sign (?:up|on)\b|check in\b|pay attention|drop (?:out|in|dead)\b|bring up\b|read up\b)"
)
#: Verbs that hand something over only when it is a thing already spoken of: "finish the deck", not "finish at five".
_OWN = frozenset("take make get move finish buy read cook write find order return decide draft".split())
_SPOKEN_OF = re.compile(r"^(?:up |out |over )?(?:the|that|this|those|these|his|her|their|it|them|last|next|both|all|\d+)\b")
#: "Fixing his bike" is his bike; "send his comments" is for me.
_THEIRS = re.compile(r"^(?:his|her|their)\b")
_HANDS_OVER = frozenset("send share give forward email post lend show drop return deliver".split())
_BACK_WITH = re.compile(r"\bwith\b")
_AMOUNT = re.compile(r"^(?:even |far |many |much )?(?:fewer|less|record)\b|\b(?:million|billion|per cent|percent)\b|%")


def an_idiom(verb: str, rest: str) -> bool:
    return _IDIOM.match(f"{verb} {rest}") is not None


def for_us(verb: str, rest: str) -> bool:
    """Whether what somebody says they will do reaches the person writing, as far as the verb and its thing say."""
    if _AMOUNT.search(rest):
        return False
    if _FOR_US.search(rest):
        return True
    if _THEIRS.match(rest) and verb.split()[0] not in _HANDS_OVER:
        return False
    if verb in ("get back", "come back"):
        return _BACK_WITH.search(rest) is not None
    return verb not in _OWN or _SPOKEN_OF.match(rest) is not None
