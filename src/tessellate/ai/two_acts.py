"""One sentence that asks for two acts ("pin the dentist note and remind me to call them
tomorrow", "delete the dentist note and the boiler note"): the first is read, the second is
named back as not done yet, so neither is dropped without a word (L-chat-532). And the reverse, one act said with a
look-up, a count or a reason round it ("find the boiler note and pin it")."""

from __future__ import annotations

import re

_VERB = r"(?:pin|unpin|star|unstar|favou?rite|unfavou?rite|delete|remove|archive|unarchive|rename|tag|open|move|remind me|add|make|create|write|find|search|show)"
_ACT_AND_ACT = re.compile(rf"^(?P<a>{_VERB}\b.+?)[,;]?\s+(?:and\s+(?:then\s+)?|then\s+)(?P<b>{_VERB}\b.+)$", re.I)
_SAME_VERB = re.compile(r"^(?P<verb>pin|unpin|delete|remove|archive|unarchive|open)\s+(?P<a>(?:the|my)\s+.+?\bnotes?)\s+and\s+(?P<b>(?:the|my)\s+.+)$", re.I)

#: "Delete my garden notes and water plants reminder": one verb for notes and then a named thing of another kind.
_AND_A_THING = re.compile(r"^(?P<verb>delete|remove|bin)\s+(?P<a>(?:the|my)\s+.+?\bnotes?)\s+and\s+(?P<b>(?!(?:the|my|all|any)\b)\S.*\s(?:reminder|task))$", re.I)
#: "Delete my notes and reminders about soup": the words after may belong to both kinds, so neither is guessed.
_TWO_KINDS = re.compile(r"^(?:delete|remove|bin|clear|archive)\s+(?:all\s+)?(?:(?:the|my)\s+)?(?:notes|reminders|tasks)\s+and\s+(?:(?:the|my)\s+)?(?:notes|reminders|tasks)\b.*\S$", re.I)


def two_kinds_line(text: str) -> str:
    """What to say to one verb over two kinds of thing, or ""."""
    said = " ".join(str(text or "").strip().rstrip(".!?").split())
    if not _TWO_KINDS.match(said):
        return ""
    return "That names notes and reminders together, so nothing is planned. Say one at a time, like “delete my notes about soup”."


_POINTS_BACK = re.compile(r"^(?:pin|unpin|star|unstar|favou?rite|unfavou?rite|delete|remove|archive|unarchive|open)\s+(?:it|that|this|them)$", re.I)


def points_back(second: str) -> bool:
    """A second act on whatever the first one named ("pin it")."""
    return bool(_POINTS_BACK.match(second))


#: "Find the note about the invoice and pin it": the look-up only says which note the act is for.
_FIND = r"(?:find|look for|search for|look up|locate|get|open)"
_ON_IT = (
    (r"(?P<b>pin|unpin|star|favou?rite|delete|remove|bin|archive|unarchive|restore) (?:it|that|that one|that note)", "{b} {a}"),
    (r"throw (?:it|that) away", "delete {a}"),
    (r"(?P<b>tag|rename|move|file|label|retitle) (?:it|that|that one|that note) (?P<c>(?:with|as|to|under|in|into)? ?\S.*)", "{b} {a} {c}"),
)
_FIND_THEN = tuple(
    (re.compile(rf"^{_FIND} (?P<a>(?:the|my|that) (?:note|entry|one) (?:about|on|for|called|named) \S.*?|(?:the|my|that) \S+(?: \S+){{0,5}}? (?:note|entry)),? (?:and|then)(?: then)? {rest}$", re.I), said)
    for rest, said in _ON_IT
)
#: "Both", "the two": how many, not what they are about. Only before the plural: "the two towers note" is a name.
_HOW_MANY = re.compile(r"^(?P<verb>\w+(?: (?:away|rid of))?) (?:both (?:of )?(?P<x>(?:the|my|those|these) )?|(?P<y>(?:the|my) )(?:two|three|four|five) )(?P<rest>.*\bnotes\b.*)$", re.I)
#: "Throw away the shopping notes, I have been to the shops": why, said after the act on a note it names.
_WHY = re.compile(r"^(?P<act>(?:delete|remove|bin|throw away|get rid of|pin|unpin|archive|star) [^,.;]*\b(?:notes?|entry|entries))(?:[,.;]| because| as| since) (?:i|i'm|i've|i’m|i’ve|it|it's|it’s|he|she|they|we|that|this|because|as|since)\b(?! about)[^?]*$", re.I)
#: What a look-up's name never holds: a second request after "and", "then", a comma or a full stop. "Mr. Jones" and "show
#: and tell" have none: the words after must ask something of the app.
_AND_MORE = re.compile(
    r"(?:,? and(?: then)?|,? then|[,.;?!]) (?:(?:tell|show|give|remind) me|explain\b|summari[sz]e\b|answer\b|what (?:is|are|does|do|did|time|day)\b|when (?:is|are|do|does|did)\b|where (?:is|are)\b|who (?:is|are)\b"
    r"|how (?:much|many|long|do|does)\b|if (?:it|there|you|not)\b|see if\b|check (?:if|whether|when|what)\b)",
    re.I,
)


def as_one(text: str) -> str:
    """The one act a sentence says with more words round it, as that act alone, or the sentence as it is."""
    said = " ".join((text or "").split()).rstrip(" .!")
    for pattern, plain in _FIND_THEN:
        if found := pattern.match(said):
            return plain.format(**found.groupdict())
    if why := _WHY.match(said):
        said = why["act"]
    if many := _HOW_MANY.match(said):
        return f"{many['verb']} {many['x'] or many['y'] or 'my '}{many['rest']}"
    return said if why else text


def asks_more(text: str) -> bool:
    """Whether a look-up goes on to ask something: "open the rent note and tell me how much it is"."""
    return bool(_AND_MORE.search(" ".join((text or "").split())))


def split(text: str) -> tuple[str, str] | None:
    """(first act, second act) as two sentences, or None for a sentence with one act."""
    said = " ".join(str(text or "").strip().rstrip(".!?").split())
    if any(pattern.match(said) for pattern, _plain in _FIND_THEN):
        return None  # a look-up that only names the note the act is for is one act
    same = _SAME_VERB.match(said) or _AND_A_THING.match(said)
    if same:
        return f"{same['verb']} {same['a']}", f"{same['verb']} {same['b']}"
    found = _ACT_AND_ACT.match(said)
    return (found["a"], found["b"]) if found else None


def not_done_line(second: str) -> str:
    return f"That was two things. I took the first. Not done yet: “{second}”."


def one_act(asked: str) -> bool:
    """Something was asked and it is one act: "tag it as urgent and pin it" is two, and the registry reads one, so
    its card would replace the model's call for the other."""
    return bool(asked) and not split(asked)
