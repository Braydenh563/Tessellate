"""The words of a typed command, folded and cut apart: polite and casual lead-ins, trailing thanks, the note a verb names, and the pin phrasing.

Moved out of `commands.py` whole (L-world-class-914, a pure move); `commands` imports these names, so `commands._fold_urgent` and the rest read as they did. A leaf: it imports no sibling of `commands`.
"""

from __future__ import annotations

import re
from tessellate.ai.common_words import WORDS
from tessellate.core.lazyre import lazy_compile


_MAX_TEXT = 300


# --- parse ---------------------------------------------------------------------
#
# Every pattern runs on text already folded to single spaces and capped at
# `_MAX_TEXT`, and splits are done with `str` methods where a lazy `.+?` would
# otherwise sit before a separator (CodeQL, polynomial regular expression).

#: Longest first inside a family, so "i'd like you to " goes before "i'd like to ".
_POLITE = ("please be so kind as to ", "be so kind as to ", "be a dear and ", "do me a favour and ", "do me a favor and ", "could you possibly ", "please ", "pls ", "plz ", "kindly ", "can you ", "could you ", "would you ", "will you ", "can u ", "could u ",
           "i want you to ", "i need you to ", "i'd like you to ", "i would like you to ", "i want to ",
           "i'd like to ", "i would like to ", "go ahead and ", "if you could ", "if you can ", "when you can, ", "when you can ",
           "let's ", "lets ", "ok so ", "okay so ", "ok ", "okay ", "just ", "also ", "so ", "and ", "then ")
#: A wish said casually is the same request (INBOX 1507: "i wanna make a note"
#: was searched for, not made). Tried only when the whole sentence reads as no
#: act: "I need to call the bank, remind me" is a reminder whose task keeps its
#: lead (INBOX 1459). "let me know" stays a question.
_CASUAL = ("i wanna ", "i wana ", "wanna ", "i'd love to ", "i would love to ", "can i ", "could i ", "may i ",
           "lemme ", "let me ", "i need to ", "help me ", "i gotta ", "i have to ", "i'm gonna ", "im gonna ",
           "i'm going to ", "im going to ", "gonna ")


def casual_lead(command: str) -> str | None:
    """The casual wish `command` starts with ("i wanna "), or None."""
    return next((w for w in _CASUAL if command.lower().startswith(w)), None)

_TRAILING = (" please", " pls", " plz", " for me", " thanks", " thank you so much", " thank you", " ty", " thx", " now", " if you can",
             " when you can", " if you could")
#: Said of when: it is a due hint, never part of the words an act writes ("call
#: mum as soon as possible" is a reminder soon, not a title).
_URGENT_TAIL = (" asap", " as soon as possible", " right now")
ASKING = lazy_compile(r"^(?:what|who|where|when|how|why|which|whether|if|of|out)\b", re.IGNORECASE)


def _fold(text: str) -> tuple[str, bool, bool]:
    """(the command text, said as a question, said politely)."""
    return _fold_urgent(text)[:3]


def _fold_urgent(text: str) -> tuple[str, bool, bool, bool]:
    """`_fold`, and whether the person asked for it at once (asap)."""
    urgent = False
    text = " ".join(str(text or "").split())[:_MAX_TEXT].strip(" .!")
    question = text.endswith("?")
    text = text.rstrip("?").strip(" ,")
    polite = False
    changed = True
    while changed:
        changed = False
        low = text.lower()
        for word in _POLITE:
            if low.startswith(word):
                text, polite, changed = text[len(word):].lstrip(" ,"), True, True
                break
        low = text.lower()
        #: Urgent tails first: " right now" ends in the casual " now", and a stale `low`
        #: after that strip cut five letters too many ("the mascot right now" read "the ma").
        for word in _URGENT_TAIL:
            if low.endswith(word):
                text, changed, urgent = text[: -len(word)].rstrip(" ,"), True, True
                break
        else:
            for word in _TRAILING:
                if low.endswith(word):
                    text, changed = text[: -len(word)].rstrip(" ,"), True
                    break
    return text, question, polite, urgent


def _cap(text: str) -> str:
    text = text.strip(" ,.;:-")
    return text[:1].upper() + text[1:]


def _drop_article(text: str) -> str:
    low = text.lower()
    for word in ("the ", "my ", "a ", "an ", "our "):
        if low.startswith(word):
            return text[len(word):]
    return text


def _split_last(text: str, separators: tuple[str, ...]) -> tuple[str, str] | None:
    """`text` split at the rightmost of `separators`, or None."""
    low = text.lower()
    best = max(((low.rfind(sep), sep) for sep in separators), key=lambda pair: pair[0])
    at, sep = best
    if at <= 0:
        return None
    return text[:at].strip(), text[at + len(sep):].strip()


_THESE = {
    "these notes": False, "these": False, "those notes": False, "those": False,
    "them": False, "these ones": False, "the notes": False,
    "this note": True, "this": True, "it": True, "that note": True,
    #: Named by nothing: the attached note, else the person is asked which. "my note" was looked up as a note about "my".
    "my note": True, "the note": True, "my notes": False,
}
_ABOUT_WORDS = ("about ", "on ", "for ", "mentioning ", "that mention ", "called ", "named ", "titled ")
_NOTE_HEADS = lazy_compile(
    r"^(?:all )?(?:of )?(?:my |the |all |any |every )?(notes?|everything|anything|entries|entry) ",
    re.IGNORECASE,
)


#: A note by its number (OPEN 1522: "pin note 12", as "open note 12" already
#: was); `about` keeps the words so a line that quotes it still reads.
_NOTE_NUMBER = lazy_compile(r"(?:(?:the|this|my) )?(?:(?:note|entry)(?: (?:number|no\.?))? ?#?|#)(\d{1,9})", re.IGNORECASE)


#: "the interesting bean one", "that gym one", "the one about the gym": a note
#: pointed at by its name and the word "one" (INBOX 1570).
_ONE_ABOUT = lazy_compile(r"(?:(?:the|that|this|my) )?one (?:about|on|for|called|named|titled|with|that mentions?|mentioning) (?:the |my )?(?P<name>.+)", re.IGNORECASE)
_NAME_ONE = lazy_compile(r"(?:(?:the|that|this|my) )?(?P<name>.+?\S) one", re.IGNORECASE)


def _one_named(text: str) -> str:
    """The title inside "the X one" or "the one about X", else ""."""
    said = text.strip(" .,!?")
    found = _ONE_ABOUT.fullmatch(said) or _NAME_ONE.fullmatch(said)
    name = found.group("name").strip() if found else ""
    #: "the other one", "the second one", "the last one" point back at an answer
    #: (`reading.follow`), not at a title.
    words = set(re.findall(r"[a-z']+", name.lower()))
    return "" if not name or words <= _POINTERS else name


_POINTERS = frozenset(
    "the that this my which every each any no a an other another last first second third fourth fifth next previous same old older "
    "new newer newest oldest latest earlier later final top bottom left right one ones".split()
)


def _target(text: str) -> dict | None:
    """Which notes a phrase names: the attached ones ("these notes") or the
    ones a search finds ("my notes about Z", "my Z notes"), one by its number
    ("note 12"), or None."""
    low = text.lower().strip()
    number = _NOTE_NUMBER.fullmatch(text.strip(" ."))
    if number:
        return {"about": f"note {number.group(1)}", "note_id": int(number.group(1)), "single": True}
    if low in _THESE:
        return {"these": True, "single": _THESE[low]}
    if named := _one_named(text):
        return {"about": _drop_article(named), "single": True}
    head = _NOTE_HEADS.match(text)
    if head:
        rest = text[head.end():]
        rest_low = rest.lower()
        for word in _ABOUT_WORDS:
            if rest_low.startswith(word):
                about = _drop_article(rest[len(word):].strip())
                if not about:
                    return None
                single = head.group(1).lower() in ("note", "entry") and not low.startswith(("my notes", "every "))
                return {"about": about, "single": single}
        return None
    words = text.split(" ")
    if len(words) >= 2 and words[-1].lower() in ("note", "notes"):
        #: "all my uni notes" names the uni notes (audit 1028 E9).
        about = _drop_article(re.sub(r"^(?:all|every|any)\s+(?:of\s+)?", "", " ".join(words[:-1]), flags=re.I))
        if about and about.lower() not in ("all", "the", "my", "these", "those", "some"):
            return {"about": about, "single": words[-1].lower() == "note"}
    return None


#: Other kinds of thing a verb here may name; a phrase holding one is not a note's title.
_OTHER_KINDS = frozenset("reminder reminders tag tags label labels category categories folder folders board boards map maps document documents meeting meetings timer task tasks event events".split())
#: What the app itself holds: "delete all my data" is the Guide's, never a note's title.
_APP_NOUNS = frozenset(
    "data account accounts everything anything history chat chats conversation conversations messages message settings app "
    "notebook notebooks model models vault backup backups cache index search session sessions workspace workspaces theme "
    "password passwords it this that them these those one ones all".split()
)


#: A title is a noun phrase; a clause ("bin day is on thursday") is a sentence.
_CLAUSE_WORDS = frozenset("is are was were be been do does did has have had will would should can could that which who what when where why how if whether because".split())


#: Words that point at no note in particular ("the old stuff", "everything
#: from last year"): a title never reads as one, so it is not an act.
_VAGUE = frozenset({"stuff", "things", "thing", "junk", "bits", "everything", "anything", "something", "rubbish", "clutter", "others", "rest", "ones", "whatever"})


def _bare_target(text: str) -> dict | None:
    """A note named by its title alone ("the gym log", "my history essay"),
    for the verbs only a note can take: tag, rename, pin, delete (audit 1028
    E7: every one of them needed the literal word "note"). The notes are
    found later by the words, and no match or several is asked, never run."""
    phrase = _drop_article(re.sub(r"\s+(?:please|pls|thanks|thank you|now|for me)\W*$", "", text.strip(), flags=re.I).strip(" .,'\"“”"))
    phrase = _drop_article(_one_named(phrase) or phrase)
    words = re.findall(r"[\w'’-]+", phrase.lower())
    #: "Tax things" typed with its capital in the middle of a sentence is a name; "the old stuff" is not.
    if _VAGUE & set(words) and not re.match(r"[A-Z][a-z]", phrase):
        return None
    if not 1 <= len(words) <= 6 or words[0].isdigit() or words[-1] in _APP_NOUNS or all(w in _APP_NOUNS for w in words):
        return None
    if _OTHER_KINDS & set(words) or _CLAUSE_WORDS & set(words):
        return None
    return {"about": phrase, "single": True, "bare": True}


#: "urgent and pin it": the next thing to do, never a tag (it made #pin-it, audit 2026-12-22).
_NEXT_ACT = re.compile(r"\b(?:(?:un)?(?:pin|star|tag|favou?rite|archive)|delete|remove|rename|open|move|link|export)\s+(?:it|them|this|that|those)\b", re.I)


def _tags(text: str) -> list[str]:
    text = text.strip(" .,'\"")
    if _NEXT_ACT.search(text):
        return []
    if "#" in text:
        found = re.findall(r"#([\w][\w/-]{0,39})", text)
    else:
        found = []
        for piece in re.split(r",| and ", text):
            piece = piece.strip(" '\"")
            if piece:
                found.append("-".join(piece.split()))
    found = [t for t in found if t and len(t) <= 40]
    return found if 0 < len(found) <= 5 else []


#: Words a time said first may open with ("on Friday at 9 remind me to ...").
# The reminder phrase reader lives with the parser (`reminder_parser.reminder_head`)
# so `reminder_suggest` can share it without importing this module.


def _one_target(text: str, *, bare: bool = False) -> dict | None:
    """The note a single-note verb names: "the boiler note", "my passport
    note", "this note", "the note about the boiler". `bare`: for a verb only a
    note can take, its title alone names it too ("pin the history essay")."""
    found = _target(text)
    if found:
        return found
    words = text.strip().split(" ")
    if words and words[-1].lower() in ("note", "entry"):
        about = _drop_article(" ".join(words[:-1]))
        if about:
            return {"about": about, "single": True}
    return _bare_target(text) if bare else None


#: "keep the passport note pinned", "put the budget note at the top": a pin said without the verb.
_PIN_VERBS = ("keep ", "put ", "move ", "bring ")
_PIN_TAILS = (" pinned", " at the top", " to the top", " on top", " at top", " to top")


def _pinned_form(text: str) -> dict | None:
    low = text.lower()
    verb = next((v for v in _PIN_VERBS if low.startswith(v)), None)
    tail = next((t for t in _PIN_TAILS if low.endswith(t)), None)
    if not verb or not tail:
        return None
    found = _one_target(text[len(verb): -len(tail)].strip(), bare=True)
    return {"intent": "pin", **found} if found else None


def _content_words(text: str) -> list[str]:
    return [w for w in re.findall(r"[\w']+", text.lower()) if len(w) > 1 and w not in _STOP]


_STOP = frozenset({"the", "a", "an", "my", "of", "and", "or", "to", "in", "on", "for", "with", "about", "all"})


#: L-chat-347: chatter before the act ("hey, ", "ok, ", "atlas, ", "hey atlas ") is not part of it; any run
#: of these words, each with its comma, goes once before every reader below.
_CHATTER = lazy_compile(r"^\s*(?:(?:hey|hi|hello|hiya|yo|ok|okay|alright|um+|uh+|erm|atlas)\b[\s,.!:;-]*)+", re.I)


def _without_chatter(text: str) -> str:
    """`text` without its greeting, filler and the assistant's name; unchanged when nothing else is left."""
    rest = _CHATTER.sub("", text, count=1)
    return rest if rest.strip() else text


def _names_a_tag(lead, tail, tags: str) -> bool:  # noqa: ANN001
    """"remove #books from the dune note": a #token is a tag, whatever the verb (L-chat-348)."""
    return bool(lead or tail or tags.lstrip().startswith("#"))


def _append_or_tag(found: dict | None, words: str) -> dict | None:
    """"add #books to the dune note" tags it; the #token is never the words of an append (L-chat-348)."""
    if not (found and found.get("single", True)):
        return None
    if re.fullmatch(r"(?:#[\w-]+\s*)+", words):
        return {"intent": "tag", **found, "tags": _tags(words)}
    return {"intent": "append", **found, "single": True, "content": _cap(words)} if words else None


# --- the person's own words back in an act (`commands._as_typed`) ---------------------------------

_WORD = lazy_compile(r"[^\W_]+(?:['’][^\W_]+)*")


def _respellings(text: str, fixed: str, fixes: list) -> list[tuple[str, str, bool]]:
    """Each word the speller changed one for one, as (chosen, typed, slang).
    A chosen word the person also typed somewhere is left out: "at" put back
    as "oat" would undo their own "at"."""
    from difflib import SequenceMatcher

    typed, read_as = _WORD.findall(text.lower()), _WORD.findall(fixed.lower())
    put_right = {(str(a).lower(), str(b).lower()) for a, b in fixes}
    pairs = []
    #: A pasted page that repeats itself is quadratic to match word for word (11 to 24 s at the message cap).
    for op, i1, i2, j1, j2 in SequenceMatcher(None, typed, read_as, autojunk=len(typed) > 1000).get_opcodes():
        if op == "replace" and i2 - i1 == j2 - j1:
            pairs += [(b, a, (a, b) not in put_right) for a, b in zip(typed[i1:i2], read_as[j1:j2]) if b not in typed]
        elif op == "replace" and i2 - i1 == 1 and (said := " ".join(read_as[j1:j2])) not in " ".join(typed):
            #: Slang the table splits ("todo" read as "to do"): a note's name, put back for the target only (`_as_typed`).
            pairs.append((said, typed[i1], True))
    return pairs


def _put_back(value, pairs: list[tuple[str, str, bool]]):  # noqa: ANN001, ANN202
    if isinstance(value, list):
        return [_put_back(v, pairs) for v in value]
    if not isinstance(value, str):
        return value
    for chosen, typed, _ in pairs:
        value = re.sub(rf"\b{re.escape(chosen)}\b", lambda m, t=typed: t[:1].upper() + t[1:] if m.group(0)[:1].isupper() else t, value, flags=re.I)
    return value


def _untagged(tags: list[str], target: str) -> dict | None:
    """The untag of a note named after "from", or None: "remove the work notes from X" names notes, not a tag."""
    if not tags:
        return None
    found = _target(target) or (None if re.search(r"\bnotes?$", tags[0], re.I) else _bare_target(target))
    return {"intent": "untag", **found, "tags": tags} if found else None


#: Everyday words that are still someone to phone ("call landlord", "ring jack"); any other is a topic
#: ("Phone question", "phone charger") unless capitalised as a name (L-chat-3241).
_CALLABLE = frozenset("boss landlord landlady dentist doctor plumber electrician vet bank school work accountant lawyer solicitor neighbour neighbor manager mechanic builder gp surgery office garage council pharmacy chemist jack mark frank rose".split())


def _a_thing(word: str) -> bool:
    """An everyday word ("question", "charger") that is nobody to phone."""
    return word not in _CALLABLE and any(w in WORDS for w in (word, word.removesuffix("s"), word.removesuffix("ing"), word.removesuffix("r") if word.endswith("er") else word))


_BIN_WORDS = {"bin", "the bin", "trash", "the trash", "recycle bin", "the recycle bin"}


#: The daily note said as a place: the starter acts' append, never a category named so.
_DAILY_NOTE = lazy_compile(r"^(?:(?:today'?s|the|my|the day'?s) daily|today'?s|the day'?s) (?:note|journal)$|^my (?:journal|diary)$")


def _move_category(category: str) -> str:
    """The category a move names, cleaned, or "" when it names none (the bin,
    the daily note, a sentence)."""
    said = category.strip().lower()
    category = _drop_article(category.strip())
    low_cat = category.lower()
    if _DAILY_NOTE.match(low_cat) or _DAILY_NOTE.match(said):
        return ""  # "put it in today's note" appends to the daily note (starter acts), it is no category
    for tail in (" category", " folder"):
        if low_cat.endswith(tail):
            category = category[: -len(tail)]
    if category.lower().startswith("category "):
        category = category[len("category "):]
    category = category.strip(" '\"")
    return "" if not category or category.lower() in _BIN_WORDS or len(category) > 120 else category
