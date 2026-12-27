"""The question inside a message told with its background (L-chat-8402): "I have been feeling tired lately and my doctor
said to rest, what did I write about sleep" asks what they wrote about sleep, and is answered as that asked alone.

One place, read before anything routes the turn (`chat_service._begun`). The message is cut at its stops; each piece is
an ask, a statement or a bare phrase; the ask is taken when everything else is a statement and it stands without them.
It is left whole when the background is part of what is asked: a figure for a sum, someone "her" points to, what a
piece of writing or advice is for. What was typed is kept for the model and the saved turn (`raw_question`).
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass

from tessellate.ai import composer_advise
from tessellate.ai import composer_verb_forms as forms

#: Longer than this is a page pasted in, and shorter has no room for both.
_MOST, _FEWEST = 900, 5
#: A stop, a dash, or a joiner before an ask word ("the house is a mess so when is ...").
_CUT = re.compile(r"(?<=[.!?;:,])\s+|\s+[-\u2013\u2014]+\s+|\s+(?=(?:so|but|and|anyway),? (?:what|when|where|who|which|how|why|can you|could you|do you|did i|do i|have i|show me|tell me)\b)", re.I)
#: Said before getting to it, and no part of the ask.
_LEAD = re.compile(
    r"^(?:(?:so|and|but|anyway|anyways|well|ok|okay|right|hey|hi|hello|yo|also|now|oh|ah|um+|er+|hmm+|btw|by the way|quick question|quick one|random question|silly question|question|actually|basically|sorry|please|"
    r"thank(?:s| you)(?: so much| a lot| very much)?(?: for (?:that|this|the \w+|your \w+))?|cheers|ta|great|nice|perfect|cool|just wondering|i(?: was|'?m| am)(?: just)? wondering|wondering|i(?:'?d like| want| need) to know|does anyone know|do you (?:happen to )?know|any idea|(?:can|could) you (?:please )?(?=(?:tell|show|find|remind|give)\b)|"
    r"(?:tell|remind) me (?=(?:what|when|where|who|which|how|why|whether|if)\b))\b[ ,:]*)+", re.I)
_AUX = r"(?:is|are|was|were|do|does|did|have|has|had|can|could|will|would|should|shall|am|'s|s|'re|'d|'ll|isn'?t|aren'?t|wasn'?t|don'?t|doesn'?t|didn'?t|won'?t|can'?t)"
_SUBJECT = r"(?:i|we|you|he|she|it|they|my|our|your|his|her|their|the|this|that|these|those|there|any|anyone|anything|all|every|some)"
#: Where the sentence turns to ask: "what did", "which garage do", "how much did", "did I", "is there", "show me my".
_ASKS = re.compile(
    rf"^(?:(?:what|when|where|who|why|how|which|whose)(?:{_AUX}\b| {_AUX}\b)"
    rf"|(?:which|whose|what|how)(?: [\w'£$%-]+){{1,5}}? {_AUX}\b"
    rf"|(?:who|what|which)(?: [\w'-]+)? [a-z]+(?:ed|t|n|w|s|d|k|g|p)\b"
    rf"|(?:is|are|do|does|did|have|has|can|could|will|would|should|am)(?: not)? {_SUBJECT}\b"
    rf"|(?:was|were) (?:i|we|you|he|she|it|they|there)\b"
    rf"|(?:is|are|do|does|did|has) [\w'-]+ (?:[\w'-]+ ?)+"
    rf"|(?:show|list|find|give|get|pull up|bring up|look up|define|convert|count|search|tell me (?:an?|about|more|some|the))\b"
    rf"|how (?:many|much|long|far) (?:[\w'-]+ )?(?:until|till|to|in|from|between)\b)", re.I)
#: The same words telling: "when i got home", "which was annoying", "what a day", "how annoying", "do not".
_TELLS_SO = re.compile(r"^(?:(?:when|where|how|what|why) (?:i|we|he|she|it|they|my|our|the)\b|which (?:is|was|means|meant|made|has|had)\b|what an? |(?:have|has|is|are|do) (?:been|not|to|a lot)\b|find (?:it|that|this) )", re.I)
_SPEAKER = re.compile(r"^(?:(?:because|cos|since|as|and|but|so|though|although|it'?s just|just) )*(?:i|i'?m|i'?ve|i'?d|im|ive|we|we'?re|we'?ve|my|our|he|she|they|he'?s|she'?s|they'?re|it'?s|its been)\b", re.I)
_THE = re.compile(r"^(?:the|this|that|these|those|an?|every\w*|some\w*|people|his|her|their)\b", re.I)
_BE = re.compile(r"\b(?:is|are|was|were|am|been|be|has|have|had|did|does|do|can|could|will|would|should|got|don'?t|didn'?t|doesn'?t|can'?t|couldn'?t|won'?t|wasn'?t|isn'?t|haven'?t|hasn'?t|ain'?t)\b|\w'(?:s|m|re|ve|ll|d)\b", re.I)
_ONGOING = re.compile(r"^(?:been|trying|feeling|getting|going|having|thinking|working|planning|struggling|looking|sorting|sitting|running)\b", re.I)
#: Points at something said before: the ask cannot leave it behind.
_POINTS = re.compile(r"\b(?:it|this|that|these|those|he|she|they|him|her|hers|them|his|their|theirs|one|ones|there|then|each|left|remaining|altogether|in total|same|other|else|so far)\b", re.I)
#: "What time is it in Tokyo", "how long does it take to", "is it true that", "is there a", "how many notes are there": they point at nothing.
_AT_NOTHING = re.compile(r"\bwhat time is it\b|\bit (?:takes?|costs?) to\b|\b(?:does|will|would) it (?:take|cost) to\b|\bis it (?:true|possible|ok|okay|safe|legal|worth|normal)\b|\b(?:is|are|was|were) there\b|\bthere (?:is|are)\b|\bthat (?:i|we|says?|mentions?)\b|\bthis (?:week|month|year|morning|afternoon|evening|weekend)\b|\b(?:what|anything|who|where) else\b", re.I)
#: What the answer hangs on is in what was told: advice, a choice, ideas, or a thing to be made.
_HANGS_ON_IT = re.compile(r"\b(?:should|shall|could|can|would|might) (?:i|we)\b|\b(?:ideas?|suggest\w*|recommend\w*|advice|tips?|best|better|worth|help)\b|^(?:make|write|draft|plan)\b|^(?:give|get) (?:me|us) (?!the\b|my\b|all\b)|^how (?:do|can|would) (?:i|we) (?:deal|cope|handle|say|tell|ask|stop|get (?:over|through|out)|feel|word|reply|respond)\b", re.I)
#: Their own notebook, which no advice is asked of.
_THEIR_NOTES = re.compile(r"\b(?:my|our) (?:\w+ ){0,3}?(?:notes?|notebook|documents?|files?|boards?|reminders?|tasks?|list)\b|\b(?:did|have|had) (?:i|we)\b|\bi (?:wrote|write|noted|saved|said)\b", re.I)
#: What a question about the notebook can ask with no subject: its things, or its days.
_NOTEBOOK = re.compile(r"\b(?:notes?|notebook|documents?|files?|boards?|reminders?|tasks?|tags?|today|tomorrow|yesterday|(?:last|this|next) \w+)\b", re.I)
_ASIDE = re.compile(r"^(?:who|which|whose|where|when)\b", re.I)
#: "How many km is a marathon", "how many ounces are in a pound": the measure of a thing, whatever figures were told.
_MEASURE = re.compile(r"\bhow (?:many|much) [\w'-]+ (?:is|are|in|are there in|are in|is in) an?\b", re.I)
_AMOUNT = re.compile(r"\bhow (?:much|many|long|old|far|fast|often|big|tall)\b|\b(?:total|percent(?:age)?|average|what time)\b", re.I)
_FIGURE = re.compile(r"\d|\b(?:two|three|four|five|six|seven|eight|nine|ten|twelve|twenty|thirty|forty|fifty|hundred|half|dozen)\b", re.I)
_GIVEN = re.compile(r"[\"“”`<>{}\[\]|]|\n\s*\n|https?://|(?:^|\s)[/@#]\w")
_WORD = re.compile(r"[a-z][a-z'-]+", re.I)


@dataclass(frozen=True)
class _Piece:
    text: str
    kind: str  # "ask", "tell", "phrase", "order"


def _bare(piece: str) -> str:
    return _LEAD.sub("", piece.strip(" ,;"))


def _states(piece: str) -> bool:
    """Whether a piece says something happened or is so: somebody or something, then a verb."""
    words = _WORD.findall(piece.lower())
    if len(words) < 2:
        return False
    if _ONGOING.match(piece) or _BE.search(piece) or _is_past(words[0]):
        return True
    #: "The kids keep fighting": a verb inside the piece; "the boiler service" ends on one that is a thing.
    inside = words[1:] if _SPEAKER.match(piece) else words[2:-1] if len(words) > 3 and _THE.match(piece) else []
    return any(map(_is_past, words[1:])) or any(w not in forms.NOT_VERBS and forms.is_verb(forms.base_of(w) or w) for w in inside)


@functools.lru_cache(maxsize=1)
def _pasts() -> frozenset[str]:
    return frozenset(forms.irregular().values())


def _is_past(word: str) -> bool:
    return word.endswith("ed") and len(word) > 4 or word in _pasts()


#: "Which is longer, running log or baking": what follows the comma is what the question chooses between.
_CHOOSES = re.compile(r"\b(?:which|who|whose|what|where|when)\b.*,$", re.I)
_CHOICE = re.compile(r"^(?!.*\b(?:i|we|he|she|they)\b).+ or \S", re.I)


def _speaks_again(piece: str) -> bool:
    """After the ask somebody goes on telling: "my wife keeps asking", "trying to get organised", "saw it in a book"."""
    said = _bare(piece)
    return bool(_SPEAKER.match(said) or _ONGOING.match(said) or said and _is_past(said.split()[0].lower()))


def _kind(piece: str) -> str:
    said = _bare(piece)
    if not said:
        return "tell"  # "Anyway,", "hey,"
    if _ASKS.match(said) and not _TELLS_SO.match(said):
        return "ask"
    if _orders(said):
        return "order"
    return "tell" if _states(said) else "phrase"


def _orders(said: str) -> bool:
    """"Remind me to ring mum", "translate this into French": something to be done, which is no background."""
    first = said.split()[0].lower().strip(",.!?:")
    return not _is_past(first) and forms.verb_first(first) and forms.base_of(first) == first and not re.match(r"\S+ (?:is|was|has|had|went|got|and)\b", said, re.I)


def _pieces(said: str) -> list[_Piece]:
    found = [_Piece(p, _kind(p)) for p in _CUT.split(said) if p.strip()]
    #: "Tom, who is a doctor, told me to walk": said of Tom, and asks nothing.
    found = [_Piece(p.text, "phrase") if i and found[i - 1].kind == "ask" and _CHOOSES.search(found[i - 1].text) and _CHOICE.match(p.text) else p for i, p in enumerate(found)]
    return [_Piece(p.text, "tell") if _ASIDE.match(p.text) and p.text.endswith(",") and i and i + 1 < len(found) and found[i + 1].kind == "tell" else p for i, p in enumerate(found)]


def _span(pieces: list[_Piece]) -> tuple[int, int] | None:
    """Where the one ask starts and ends among the pieces, with the phrases that belong to it; None where it has no clear edges."""
    asks = [i for i, p in enumerate(pieces) if p.kind == "ask"]
    if not asks:
        return None
    start, end = asks[0], asks[-1] + 1
    if any(p.kind == "order" for p in pieces) or any(p.kind == "tell" for p in pieces[start:end]):
        return None
    #: "On Monday, what have I got": a phrase straight before the ask, with only its comma between, is the ask's own.
    while start and pieces[start - 1].kind == "phrase" and pieces[start - 1].text.endswith(","):
        start -= 1
    #: "..., the leaking tap": what follows is the ask's own until someone speaks again.
    while end < len(pieces) and not (pieces[end].kind == "tell" and _speaks_again(pieces[end].text)):
        end += 1
    return start, end


def _stands_alone(ask: str, told: str) -> bool:
    """The ask means the same with what was told taken away."""
    pointed = _POINTS.search(_AT_NOTHING.sub(lambda m: " " * len(m[0]), ask))
    if pointed and not _names(ask[: pointed.start()]):
        return False
    if _HANGS_ON_IT.search(ask) and not _THEIR_NOTES.search(ask):
        return False
    if not _names(ask) and not _NOTEBOOK.search(ask):
        return False
    return not (_AMOUNT.search(ask) and _FIGURE.search(told) and not (_THEIR_NOTES.search(ask) or _MEASURE.search(ask)))


def _names(ask: str) -> bool:
    """The words name something of their own, and not only what is done ("how do I fix")."""
    from tessellate.ai.composer_ask import subject_terms

    return any(not forms.verb_first(word.lower()) or re.search(rf"\b(?:about|on|of|for|with|to|from|in|the|my|our|an?) {re.escape(word)}\b", ask, re.I) for word in subject_terms(ask))


#: "Remind me to buy the tickets, they come out at 10pm": what is told of the thing to be kept is kept with it.
_KEEPS = re.compile(r"\b(?:remind me|(?:make|take|add) an? (?:note|reminder|task)|note (?:down|that)|save|jot|write down|add)\b", re.I)
_OF_IT = re.compile(r"\W*(?:it|they|he|she|that|this|those|these)(?:'\w+)?\b", re.I)


def asked_of(message: str) -> str:
    """The ask alone, in the person's own words, or `message` as it stands."""
    said = " ".join((message or "").replace("’", "'").split())
    if not _FEWEST <= len(said.split()) or len(said) > _MOST or _GIVEN.search(message):
        return message
    pieces = _pieces(said)
    if len(pieces) < 2 or (edges := _span(pieces)) is None:
        return message
    start, end = edges
    before, after = pieces[:start], pieces[end:]
    if not _told_around(before, after, pieces[end - 1].text):
        return message
    ask = _bare(" ".join(p.text for p in pieces[start:end])).strip(" ,;:-")
    if after and _KEEPS.search(ask) and _OF_IT.match(after[0].text):
        return message
    told = " ".join(p.text for p in (*before, *after))
    return ask if _stands_alone(ask, told) and composer_advise.urgent(said) is None else message


def _told_around(before: list[_Piece], after: list[_Piece], last: str) -> bool:
    """Something is told on one side or the other, whole, and what follows is not the text the ask hands over ("...:")."""
    if before and not _told_whole(before):
        return False
    return bool(before or after) and not (after and after[0].text and last.endswith(":"))


def _told_whole(before: list[_Piece]) -> bool:
    """What comes first is told, and is closed: it ends on a statement, or a phrase with its own full stop."""
    return any(p.kind == "tell" for p in before) and (before[-1].kind == "tell" or before[-1].text[-1:] in ".!?")
