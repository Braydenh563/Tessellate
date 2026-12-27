"""The words of an act over a set of notes ("archive my notes from January", "tag the reading logs as books"): which act it
is and the phrase naming the set. Words only, so any reader may ask it whether a sentence is one; which notes the phrase
means is `table_sets`' (L-chat-7401)."""

from __future__ import annotations

import re

from tessellate.ai import act_synonyms, set_limits
from tessellate.ai.commands_text import _move_category, _tags
from tessellate.core.lazyre import lazy_compile

_FAVOURITES = r"(?:my |the )?(?:favou?rites?(?: list)?|pinned(?: notes)?|pins)"
_HASHED = r"#\S+(?:(?:,| and|, and)? #\S+)*"
_PUT = r"(?:add|put|stick|apply|slap)"
_OFF = r"(?:remove|take|delete|strip|drop|clear|get rid of)"
_BIN = r"(?:delete|remove|bin|trash|erase|get rid of|clear(?: out| away)?|throw (?:away|out)|scrap|wipe|chuck(?: out| away)?|discard|dump)"

#: (the act, a whole sentence of it), the narrower ones first: "move them to the archive" is no category called Archive.
_WAYS = tuple((intent, lazy_compile(rf"^{pattern}$", re.IGNORECASE)) for intent, pattern in (
    ("unpin", r"(?:un-?pin|un-?star|un-?favou?rite) (?P<x>.+)"),
    ("unpin", rf"(?:remove|take|drop) (?P<x>.+) (?:from|out of|off) {_FAVOURITES}"),
    ("pin", r"(?:pin|star|favou?rite) (?P<x>.+?)(?: to the top)?"),
    ("pin", rf"(?:add|move|put|send) (?P<x>.+) (?:to|in|into) {_FAVOURITES}"),
    ("pin", r"(?:mark|set) (?P<x>.+) as (?:a )?(?:favou?rites?|pinned)"),
    ("unarchive", r"(?:un-?archive) (?P<x>.+)"),
    ("unarchive", r"(?:bring|get|take|put|move|restore) (?P<x>.+?) (?:back )?(?:out of|from) (?:the |my )?archive"),
    ("archive", r"archive (?P<x>.+)"),
    ("archive", r"(?:move|put|file|send|add|stash) (?P<x>.+) (?:to|in|into) (?:the |my )?archive"),
    ("untag", rf"{_OFF} (?:the |a )?(?:(?:tags?|labels?) (?P<tags>\S+(?: \S+){{0,4}}?)|(?P<tags2>(?!all\b|every\b|any\b|their\b|the\b)\S+(?: \S+){{0,3}}?) (?:tags?|labels?)|(?P<tags3>{_HASHED})) (?:from|off|on)(?: of)? (?P<x>.+)"),
    ("untag", rf"{_OFF} (?P<every>(?:all |every |any )?(?:of )?(?:the |their )?(?:tags?|labels?)) (?:from|off|on)(?: of)? (?P<x>.+)"),
    ("untag", rf"un-?(?:tag|label) (?P<x>.+?) (?P<tags>{_HASHED})"),
    ("untag", r"(?P<every>un-?tag|un-?label) (?P<x>.+)"),
    ("tag", rf"(?:tag|label|mark|flag) (?P<x>.+) (?:with|as|using)(?: the)?(?: tags?| labels?)? {act_synonyms.NOT_A_STATE}(?P<tags>.+)"),
    ("tag", rf"(?:tag|label) (?P<x>.+?) (?P<tags>{_HASHED})"),
    #: "Tag the empty ones todo": one word after the set, and no time or place.
    ("tag", r"(?:tag|label) (?P<x>(?:all|the|my|every|each)\b.*) (?P<tags>(?!today\b|yesterday\b|now\b|again\b|too\b|notes\b|entries\b|ones\b|stuff\b|please\b|properly\b|automatically\b|\d+\b)[^\W\d][\w-]*)"),
    ("tag", rf"{_PUT} (?:the |an? )?(?:(?:tags?|labels?) (?P<tags>.+?)|(?P<tags2>\S+(?: \S+){{0,3}}?) (?:tags?|labels?)|(?P<tags3>{_HASHED})) (?:to|on|onto) (?P<x>.+)"),
    ("tag", r"give (?P<x>.+?) the (?:(?:tags?|labels?) (?P<tags>.+)|(?P<tags2>\S+) (?:tag|label))"),
    ("move", r"(?:change|set|switch) the (?:category|folder) (?:of|for|on) (?P<x>.+) to (?P<to>.+)"),
    ("move", r"(?:move|shift|send|transfer) (?P<x>.+) (?:to|into|under) (?P<to>.+)"),
    ("move", r"(?:file|put|stick|sort|(?:re)?categori[sz]e) (?P<x>.+) (?:to|into|under|in|as) (?P<to>.+)"),
    ("delete", r"(?:throw|chuck) (?P<x>.+) (?:away|out)"),
    ("delete", rf"{_BIN} (?P<x>.+)"),
))

ALL_OF = r"(?:(?:all|both|every|each|any|of|my|the|our|single|one)\s+)*"
_SET = lazy_compile(rf"^{ALL_OF}(?P<mods>(?:\S+\s+){{0,6}}?)(?P<noun>notes|entries|ones|stuff)(?:\s+(?P<rest>\S.*))?$", re.IGNORECASE)
_EACH = lazy_compile(r"^(?:every|each|any)\s+(?:single\s+)?(?P<mods>(?:\S+\s+){0,4}?)(?:note|entry)(?:\s+(?P<rest>\S.*))?$", re.IGNORECASE)
_ONE = lazy_compile(r"^(?:the|my)\s+(?P<mods>(?:\S+\s+){0,2}?(?:longest|shortest|oldest|newest|latest|biggest|smallest|most recent|last|first)\s+)(?:note|entry)(?:\s+(?P<rest>\S.*))?$", re.IGNORECASE)
#: "The note from yesterday": one note, named by a field.
THE_ONE = lazy_compile(r"^(?:the|my|that)\s+(?:note|entry)\s+(?P<rest>(?:from|dated|tagged|(?:that )?i (?:wrote|made|saved|added|edited)|with (?:no|the tag))\b.*)$", re.IGNORECASE)
EVERYTHING = lazy_compile(
    r"^(?:everything|anything|all)(?P<rest>(?:\s+(?:that\s+)?(?:i(?:'ve| have)?\s+)?(?:wrote|made|saved|created|added|written|edited))?"
    r"(?:\s+(?:from|in|since|before|after|during|between|older|newer|longer|shorter|over|under|with|without|that|tagged|untagged|labell?ed|filed|about|last|this|yesterday|today|on|except|apart|but|excluding)\b.*)?)$", re.IGNORECASE)
#: A word before "notes" that makes them the notes of something else: "the last line of my notes".
_NOT_THE_NOTES = frozenset("line lines word words section sections paragraph paragraphs title titles tag tags label labels link links list lists picture pictures image images file files reminder reminders "
                           "these those selected attached them from in of to off on out and or about called named".split())
#: "Everything" in another kind of thing is not the notes.
_OTHER_THINGS = lazy_compile(r"\b(?:lists?|calendar|agenda|reminders?|tasks?|to-?dos?|goals?|boards?|whiteboard|maps?|chats?|conversations?|documents?|docs?|files?|photos?|images?|bin|trash|contacts?|clipboard|settings)\b", re.IGNORECASE)
_KEEP = r"(?:keep|leave|spare|skip|ignor|sav)(?:e|ing|ping)?"
_ANY_ACT = r"(?:touch|include|move|delete|remove|bin|tag|label|archive|pin|unpin|file|change|take|do|add|send|put|untag|forget to keep)"
_DROPS = (r"(?:,\s*not|,?\s+(?:except(?:ing)?|excluding|leaving out|leave out|but leave out|(?:al)?though not|just not|everything but|all but|but not|apart from|other than|besides|not including|but (?:keep|leave)|save for|aside from)"
          rf"|(?:,\s*(?:and\s+|but\s+)?|\s+and\s+)(?:{_KEEP})|\s+(?:{_KEEP})(?=\s+(?:the|my|any|those|anything)\b)"
          #: "But don't move the insurance one", "but never the hiring plan", "and do not touch Bread".
          rf"|(?:,?\s+(?:and|but|just)|,|\s+-)\s+(?:please\s+)?(?:never|do not|don'?t)(?!\s+(?:have|has|mention|say|contain|include|use)\b)(?:\s+(?:{_ANY_ACT}))?"
          r"|\s+unless"
          #: "Without the gym log" leaves a note out; "without the travel tag" is a condition on the notes.
          r"|\s+without(?=\s+the\s+(?!(?:[\w'-]+\s+){0,3}?(?:tags?|labels?|words?|categor\w+)\b))"
          #: "All notes bar travel", and not "notes about the bar opening".
          r"|(?:(?<=\bnotes)|(?<=\bones)|(?<=\ball)|(?<=everything)),?\s+(?:bar|minus))")
EXCEPT = lazy_compile(rf"(?:{_DROPS}|,?\s+but(?!\s+(?:only|just|an?\s+title|before|after|since|until|till|older|newer|longer|shorter|earlier|later|over|under|more|less)\b))(?:\s+for)?\s+(?P<but>\S.*)$", re.IGNORECASE)
#: What is left out, said after a place or a tag with no word this knows for sure: "to Home, kyoto stays". Never part of the name.
_TRAILS = lazy_compile(r"^(?P<to>\S.*?)\s*(?:\s(?:save|skip|skipping|ignore|ignoring|keep|keeping|spare|without|minus|unless)\s|\s-\s)\s*(?P<but>\S.*)$", re.IGNORECASE)
_AFTER_A_PLACE = lazy_compile(r"^(?P<to>[^,]*[^,\s])\s*,\s*(?P<but>\S.*)$")
#: "The ones not about Lisbon": tried where no field takes the "not", which then is what is left out.
NOT_THOSE = lazy_compile(r",?\s+(?:(?:that|which|if|and|they|it|are|is|were|was)\s+)*(?:they'?re\s+)?(?:not|aren'?t|isn'?t|weren'?t)\s+(?P<but>\S.*)$", re.IGNORECASE)
NEGATIVE = lazy_compile(r"\b(?:not|never|without|\w+n'?t|nor|neither|no(?!\s+(?:more|less|fewer|longer|shorter|later|older|newer|earlier)\b))\b", re.IGNORECASE)
#: "My work notes but only the team ones": the part of a set an act is on.
ONLY = lazy_compile(r",?\s+(?:but |and )?(?:only|just)\s+(?P<but>(?:the|those|my)\s+\S.*)$", re.IGNORECASE)
#: "Move everything untagged into work, apart from the bees one": the exception said after the place or the tag.
_AFTER_ALL = lazy_compile(rf"^(?P<to>\S.*?),?(?P<but>(?:{_DROPS}|,?\s+(?:but |and )?(?:only|just)(?=\s+(?:the|those|my)\b))(?:\s+for)?\s+\S.*)$", re.IGNORECASE)
#: "Since October but before December" is two sides of one time, and no exception.
_AND_SIDE = lazy_compile(r"\s*,?\s+but\s+(?=(?:before|after|since|until|till|older|newer|longer|shorter|earlier|later|over|under|more|less)\b)", re.IGNORECASE)
_THEN = lazy_compile(r"\b(older|newer|longer|shorter|more|less|fewer|earlier|later|bigger|smaller) then\b", re.IGNORECASE)
#: "The reading logs", "all my garden logs from July": things called by what their titles share. Tried where no other reader knows the words.
TITLED = lazy_compile(rf"^{ALL_OF}(?P<what>(?:[\w'-]+\s+){{0,3}}?[\w'-]*[^\Ws]s)(?P<rest>(?:\s+(?:from|in|since|before|after|during|between|older|newer|longer|shorter|over|under|with|without|tagged|that|i|last|this)\b.*)?)$", re.IGNORECASE)
#: What "all but the last" is of when nothing says: the act then asks.
NOT_SAID = "my notes listed above"
EVERY = lazy_compile(r"^(?:all|every|each|everything|my)\b", re.IGNORECASE)


_THEY = r"(?:(?:they|it|those|these)(?:'re|'s| are| is| were| was)\s+(?!not\b)|(?:they|it) (?=(?:mention|say|have|has|contain)s?\b))"
#: "But only if they are about lisbon" is only the ones about lisbon; "unless they are pinned" leaves the pinned ones out.
_ONLY_IF = lazy_compile(rf"\s*,?\s+(?:but |and )?(?:only |just )?(?:if|when|where|as long as|so long as|provided(?: that)?) {_THEY}", re.IGNORECASE)


def _conditions(text: str) -> str:
    """A condition on the notes said as the notes it is of."""
    text = re.sub(r"\bwithout (?:the (?:(?:tag|label) ([\w-]+)\b|([\w-]+) (?:tag|label)\b))", lambda m: f"not tagged {m[1] or m[2]}", text, flags=re.I)
    text = re.sub(rf",?\s+(?:unless|(?:but |and )?not (?:if|when|where)) {_THEY}", " except the ones ", text, flags=re.I)
    return re.sub(r"\bthe ones (?=(?:mention|say|have|has|contain)s?\b)", "the ones that ", _ONLY_IF.sub(" but only the ones ", text))


#: "To Home. Not curry." says what is left out in a sentence of its own, and it is never part of the place's name.
_NEXT_SENTENCE = lazy_compile(r"[.;]\s+(?=(?:not|but|except|excluding|leave|keep|skip|don'?t|do not|never|minus|without)\b)", re.IGNORECASE)


#: "(except Leg day)": an exception in brackets is the same exception without them.
_BRACKETED = lazy_compile(r"\s*[(\[{] ?(?=(?:and |but )?(?:not|except|excluding|apart|aside|other|without|leave|leaving|keep|keeping|skip|save|saving|minus|bar|unless|only|just|but)\b)", re.IGNORECASE)
_CLOSERS = {")": "(", "]": "[", "}": "{"}


def _unbracketed(text: str) -> str:
    """The sentence with a bracketed exception's brackets off, and any closing bracket or end mark that closes nothing:
    "not the meeting ones)" left the bracket in the name, and the notes it named were not kept."""
    open_now, out = {"(": 0, "[": 0, "{": 0}, []
    for char in _BRACKETED.sub(", ", text):
        if char in open_now:
            open_now[char] += 1
        elif char in _CLOSERS:
            if not open_now[_CLOSERS[char]]:
                continue
            open_now[_CLOSERS[char]] -= 1
        out.append(char)
    return "".join(out).rstrip(" .!?,;:")


def _fold(text: str) -> str:
    said = _NEXT_SENTENCE.sub(", ", _unbracketed(" ".join(set_limits.without_manners(text).split()).strip(" .!?")))
    return _conditions(_THEN.sub(r"\1 than", _AND_SIDE.sub(" and ", said)))


def is_a_set(phrase: str) -> bool:
    """Whether the words name notes as a set ("my notes from January"), or the one that leads one ("my longest note")."""
    if re.search(r"[\"“”]", EXCEPT.sub("", ONLY.sub("", phrase))):
        return False  # a title in quotes is one note; in what is left out it names what stays
    if EVERYTHING.match(phrase):
        return not _OTHER_THINGS.search(phrase)
    if THE_ONE.match(phrase):
        return True
    if _OTHER_THINGS.search(phrase) and not re.search(r"\b(?:notes?|entry|entries)\b", phrase, re.I):
        return False
    found = _SET.match(EXCEPT.sub("", ONLY.sub("", phrase))) or _EACH.match(phrase) or _ONE.match(phrase)
    return bool(found) and not _NOT_THE_NOTES & set(found.group("mods").lower().split()) and not re.match(r"(?:these|those)\b", phrase, re.I)


def _is_titled(phrase: str) -> bool:
    """"The reading logs": words in the plural that may be what some titles share, which only the notes can say."""
    found = TITLED.match(EXCEPT.sub("", ONLY.sub("", phrase)))
    if not found or found.group("what").lower() in ("notes", "entries", "ones", "stuff"):
        return False  # the bare noun is no name: "called notes" once took the notes titled so
    return not _OTHER_THINGS.search(phrase) and not _NOT_THE_NOTES & set(found.group("what").lower().split())


def _to_place(said: dict) -> dict | None:
    """Where the notes go: a space or a category, or None when no place is named."""
    space = re.match(r"(?:the |my )?(?P<name>\S.*?) space$", said["to"], re.IGNORECASE)
    place = {"space": space.group("name")} if space else {"category": _move_category(said["to"])}
    return {"category": "", **place} if any(place.values()) else None


def _which_tags(said: dict) -> dict | None:
    """The tags named, or every tag; None when none is."""
    tags = _tags(next((said[k] for k in ("tags", "tags2", "tags3") if said.get(k)), ""))
    if not tags and not said.get("every"):
        return None
    #: A bare "untag X" says no tag: where X is notes tagged so, that tag is the one meant (`table_sets`).
    return {"tags": tags or ["every tag"], "every_tag": not tags, "bare": str(said.get("every") or "").lower().startswith("un")}


_NEEDS = {"move": _to_place, "tag": _which_tags, "untag": _which_tags}


def _trailing(end: str, name: str) -> tuple[str, str] | None:
    """(the place or tag, what trails it), where a name goes on into what is to be left out."""
    if found := NOT_THOSE.search(name):
        return name[: found.start()].rstrip(" ,-"), found.group("but")
    found = _TRAILS.match(name) or (_AFTER_A_PLACE.match(name) if end == "to" else None)
    return (found.group("to"), found.group("but")) if found else None


def _exception_moved(said: dict, phrase: str) -> str:
    """The phrase with an exception that was said after the place or the tag, which is taken off there."""
    for end in ("to", "tags"):
        if after := _AFTER_ALL.match(said.get(end) or ""):
            said[end], phrase = after.group("to").rstrip(" ,-"), phrase + after.group("but")
        elif after := _trailing(end, said.get(end) or ""):
            said[end], phrase = after[0], f"{phrase} except {after[1]}"
    return phrase


def _one(text: str, a_set=is_a_set) -> dict | None:  # noqa: ANN001
    for intent, way in _WAYS:
        found = way.match(text)
        if not found or not a_set(phrase := found.group("x").strip()):
            continue
        said = found.groupdict()
        phrase = _exception_moved(said, phrase)
        #: "Both shopping notes" and "the shopping notes" are one set, said one way.
        phrase = re.sub(r"^(?:the|our|both)\s+(?=(?!notes|entries)\S+\s+(?:\S+\s+){0,4}?(?:notes|entries)\b)", "my ", phrase, flags=re.I)
        more = _NEEDS[intent](said) if intent in _NEEDS else {}
        if more is not None:
            return {"intent": intent, "set": "described", "phrase": phrase, **more}
    return None


#: The acts a set may be named to by what its titles share.
_BY_TITLES = frozenset({"tag", "tag_many", "untag", "archive", "run_skill", "delete", "pin", "unpin", "move"})
#: The older reading of the same act, kept for a phrase the tables do not read. "Tag" said of a time is `tag_many`'s.
_SAME = {"tag": {"tag", "tag_many"}, "archive": {"archive", "run_skill"}}


def _first(texts: tuple[str, ...], a_set) -> dict | None:  # noqa: ANN001
    return next((got for text in texts if text and (got := _one(_fold(text), a_set))), None)


#: "Every note about the harbor survey": words to search for and nothing else.
_ABOUT_ONLY = lazy_compile(rf"^{ALL_OF}(?:note|entry|notes|entries) (?:about|on|called|named) (?P<x>\S.*)$", re.IGNORECASE)
#: "All notes titled Travel": the notes with that title, and no note that only says the word.
TITLED_SO = lazy_compile(rf"^{ALL_OF}(?:notes|entries)\s+(?:titled|called|named|with the title)\s+(?P<x>\S.*)$", re.IGNORECASE)
_NARROWED = lazy_compile(r"\b(?:from|in|since|before|after|during|between|older|newer|longer|shorter|over|under|with|tagged|that|which|last|this|and|or|yesterday|today)\b", re.IGNORECASE)


def _the_older_whole(older: dict, phrase: str) -> bool:
    """Whether the older reading holds all the phrase says: "my notes", which are the attached ones, or notes about one thing."""
    if older.get("these") and re.fullmatch(r"(?:my|the|our)\s+(?:notes|entries)", phrase, re.I):
        return True
    about = None if TITLED_SO.match(phrase) else _ABOUT_ONLY.match(phrase)
    return bool(about) and not (_NARROWED.search(about["x"]) or set_limits.first(about["x"])) and str(older.get("about") or "").casefold() == re.sub(r"^(?:the|my|our) ", "", about["x"], flags=re.I).casefold()


def _by_titles(texts: tuple[str, ...], older: dict | None) -> dict | None:
    """The act on what some titles share, where the older reader took a name, or where the sentence leaves some out."""
    may = older["intent"] in _BY_TITLES if older else any(EXCEPT.search(t) or ONLY.search(t) for t in map(_fold, filter(None, texts)))
    found = _first(texts, _is_titled) if may else None
    return {**found, "titled": True} if found else None


def read(texts: tuple[str, ...], older: dict | None) -> dict | None:
    """The act on a described set that one of `texts` says (the sentence restated, then as typed), else `older` as it was."""
    if older and older.get("set"):
        return older
    found = _first(texts, is_a_set) or _by_titles(texts, older)
    if found is None or (older and older["intent"] not in _SAME.get(found["intent"], {found["intent"]})):
        return older
    if found["intent"] == "tag" and not (older and older["intent"] == "tag"):
        found["intent"] = "tag_many"
    if older and _the_older_whole(older, found["phrase"]):
        return older
    return {"about": found["phrase"], **(older or {}), **found, "older": older}


_POLITE_END = lazy_compile(r"[ ,]+(?:please|pls|thanks|for me)$", re.IGNORECASE)
_ANY_NOTES = lazy_compile(rf"^{ALL_OF}(?:notes|entries|everything)$", re.IGNORECASE)


def says_which(text: str) -> bool:
    """Whether the words are an act over notes they describe ("archive my notes from January"), not over notes at large."""
    found = _one(_POLITE_END.sub("", _fold(text)))
    return found is not None and not _ANY_NOTES.match(found["phrase"])
