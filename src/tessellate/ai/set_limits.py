"""The words that narrow an act ("only", "except", "but don't", "unless"), and whether any was left unread (L-chat-7401).

A reader takes the words it knows, and one it does not know used to end up in a name ("Home but only if they are about
lisbon" became a category) or nowhere at all. So the words are looked for again in whatever a plan was drawn from: a
limit nobody read plans nothing and is said back. Words only; what they leave out is `set_spare`'s."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable

from tessellate.core.lazyre import lazy_compile

#: "Nothing but a title" is what is in a note, and leaves none out.
_WORDS = (r"only|just|but(?! an? title\b)|except(?:ing|ed)?|exclud(?:e|es|ing)|apart from|aside from|other than|rather than|instead of|besides|bar|barring|minus|save|saving|unless|without|never|not|nor|cannot|\w+n't"
          r"|if|when|whenever|where|whichever|provided|providing|assuming|as long as|so long as|keep(?:ing)?|leave|leaving|spare|sparing|skip(?:ping)?|ignor(?:e|ing)|omit(?:ting)?|at most|no more than|however|though|although")
LIMIT = lazy_compile(rf"(?<![\w#-])(?:{_WORDS})(?![\w-])", re.IGNORECASE)
#: Said to be polite, and no limit on what is done.
_LEAD = lazy_compile(r"^(?:(?:ok|okay|hey|hi|well|so|and|then|now|please|pls|actually|just|can you|could you|would you|will you|i want to|i'd like to|i just want to|i need to|you can|let's)\b[ ,]*)+", re.IGNORECASE)
_POLITE = lazy_compile(r"[ ,]*\b(?:if (?:you (?:can|could|would|don't mind|please)|possible|that'?s (?:ok|okay|fine|all right|alright)|it'?s (?:ok|okay|fine|possible))|when you (?:can|have (?:a|the) (?:moment|minute|time)|get (?:a|the) (?:chance|moment|minute))|why don't you)\b", re.IGNORECASE)
#: A name does not go on in these words: "Home the lisbon ones" is a place and which notes go there.
_NO_NAME = lazy_compile(r"^(?:the|my|our|those|these|them|they|it|all|any|every|each|ones?|which|that|from|about|as|for|until|before|after|since|and|or|also|plus|then|notes?)\b", re.IGNORECASE)
#: "Old the hiring one": a tag or a place, then which notes.
_WHICH_AFTER = lazy_compile(r"\S\s+(?P<which>(?:the|my|those|these|any|all)\s+(?:\S+\s+){0,4}?(?:ones?|notes?|entry|entries))$", re.IGNORECASE)
#: Why, and no limit: "delete the wifi note, I don't need it any more".
_NOT_NEEDED = lazy_compile(r"[ ,.;-]+(?:(?:because|since|as|cause|cos) )?(?:i|we) (?:really )?(?:don't|do not|won't|will not|didn't|never) (?:even )?(?:need|want|use|like|read|look at|care about) (?:it|them|those|these|that|this)(?: any ?more| any longer| now| at all)?$", re.IGNORECASE)
_QUOTED = lazy_compile(r"[\"“][^\"”]*[\"”]")


def _plain(text: str) -> str:
    return " ".join(_QUOTED.sub(" ", str(text or "").replace("’", "'")).split())


def first(text: str, names: Iterable[str] = ()) -> str:
    """The words from the first limit on, or "" when there is none; a limit inside one of `names` is part of the name."""
    said = _plain(text)
    for name in names:
        #: A title with quotes in it (“"Never let me go" poster”) is said without them.
        name = " ".join(re.sub(r'["“”]', " ", str(name or "")).split())
        if name and LIMIT.search(name):
            said = re.sub(re.escape(name), lambda m: "·" * len(m[0]), said, flags=re.IGNORECASE)
    found = LIMIT.search(said)
    return said[found.start():].strip(" ,.;") if found else ""


def without_manners(text: str) -> str:
    """The sentence without "if possible" and without "I don't need it any more", which limit nothing."""
    return _POLITE.sub("", _NOT_NEEDED.sub("", str(text or "").replace("’", "'").rstrip(" .!?")))


def in_tags(tags: Iterable[str], text: str) -> str:
    """A limit that became part of a new tag's name ("old-except-bread"), which the person typed as words."""
    typed = _plain(text).casefold()
    for tag in tags:
        words = str(tag).replace("-", " ")
        if words != tag and str(tag).casefold() not in typed and (left := first(words) or which_after(words)):
            return left
    return ""


def which_after(name: str) -> str:
    found = _WHICH_AFTER.search(_plain(name))
    return found["which"] if found else ""


def dropped(text: str, reading: str) -> str:
    """What a sentence says from the first limit on that the reading of it no longer holds, or ""."""
    said = _LEAD.sub("", without_manners(_plain(text)))
    left = Counter(w.lower() for w in LIMIT.findall(_plain(reading)))
    for found in LIMIT.finditer(said):
        if left[found[0].lower()] <= 0:
            return said[found.start():].strip(" ,.;")
        left[found[0].lower()] -= 1
    return ""


def runs_on(name: str, held: Iterable[str]) -> str:
    """What follows the name of a place or a tag there already is, where a name would not go on so."""
    said = _plain(name)
    if any(said.casefold() == one.casefold() for one in held):
        return ""
    for one in held:
        rest = said[len(one):]
        if one and said.casefold().startswith(one.casefold()) and rest[:1] in (" ", ",") and _NO_NAME.match(rest.strip(" ,")):
            return rest.strip(" ,")
    return which_after(said)


#: "Just an hour", "only this once": how long, and no limit on which.
_HOW_LONG = lazy_compile(r"\b(?:just|only)\s+(?=(?:for|until|till|to|by|an?|one|\d+|this once|once)\b)", re.IGNORECASE)


def in_sentence(text: str, names: Iterable[str]) -> str:
    """The first limit of a whole sentence, less the manners and what is a name in it."""
    return first(_NOT_DONE.sub(" ", _HOW_LONG.sub(" ", _LEAD.sub("", without_manners(text)))), names)


#: "Mark the dentist task as not done" is the act itself, and limits nothing.
_NOT_DONE = lazy_compile(r"\b(?:as )?not (?:done|complete|completed|finished|ticked(?: off)?)\b", re.IGNORECASE)


def asks(unread: str, how: str = "Say which notes to leave out by title, tag, category or date, or leave that part off.") -> str:
    """The question back: the words nobody read, and that nothing is planned."""
    short = unread if len(unread) <= 80 else unread[:80].rsplit(" ", 1)[0] + " ..."
    return f"I did not understand “{short}”, so nothing is planned. {how}"


#: A number of notes said for an act ("one of my work notes", "2 recipe notes"): that many, or it asks which. An end
#: of a list ("the 2 newest") says which, and is the reader's own.
_COUNTED = lazy_compile(
    r"(?P<lead>\b(?:delete|remove|bin|trash|erase|chuck|move|put|file|pin|unpin|archive|unarchive|restore|tag|untag|label|complete|finish|cancel|off|from|to|on|rid of)\s+(?:(?:just|only|all)\s+)?(?:(?:the|my|these|those)\s+)?)"
    r"(?P<said>(?:any\s+)?(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d{1,3}(?![\s-]*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)))(?![\s:]*(?:newest|oldest|latest|longest|shortest|last|first|most|day|week|month|year|hour|minute))"
    r"|a couple|both|a few|some|half|most|either|another|an?)\b(?P<of>\s+of)?\s+"
    r"(?=(?:(?:my|the|our|these|those)\s+)?(?:(?!(?:to|from|on|off|in|of|and|tags?|labels?|categor\w+)\b)[\w'-]+\s+){0,3}?(?P<noun>notes?|entry|entries|ones|reminders?|tasks?|(?(of)(?!(?:folders|boards|maps|documents|lists)\b)[\w'-]+s|(?!)))\b)",
    re.IGNORECASE)
_NUMBERS = {"one": 1, "a": 1, "an": 1, "another": 1, "either": 1, "two": 2, "a couple": 2, "both": 2, "three": 3, "four": 4, "five": 5,
            "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}


def counted(text: str) -> tuple[str, str, int] | None:
    """(the sentence without its number, the number as said, how many that is; 0 for one that is never all of a set)."""
    found = _COUNTED.search(text)
    if not found:
        return None
    said = found["said"].lower().removeprefix("any ")
    number = int(said) if said.isdigit() else _NUMBERS.get(said, 0)
    #: "A work note" is left as said: the older readers find one note by it, and the card is checked against it after.
    #: And only where words still say which: "delete 3 notes" less its number would be an act on the notes.
    plural = bool(found["of"]) or found["noun"].lower().endswith("s") and not text[found.end():].lower().startswith(found["noun"].lower())
    rest = f"{text[: found.start('said')]}{text[found.end():]}" if plural else text
    return rest, found["said"], number


def wrong_count(said: str, number: int, items: list[str]) -> str:
    """The question back where a card would act on another number of things than was said."""
    named = ", ".join("“" + n.strip("“”") + "”" for n in items[:5]) + (f" and {len(items) - 5} more" if len(items) > 5 else "")
    return (f"You said “{said}”, and that could be {len(items)}: {named}. So nothing is planned. "
            "Say which by title, or leave the number off to mean all of them.")
