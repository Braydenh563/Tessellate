"""Small things people ask of any assistant, done by rule (L-chat-3671): a list of planets, names for a cat, words that
rhyme, which of two is bigger, why a line of code will not run. Each is None when it is not sure of what was asked."""

from __future__ import annotations

import ast
import calendar
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from tessellate.ai import composer_known, composer_word_forms, composer_reference as reference
from tessellate.ai.composer_request import Request

_DATA = Path(__file__).resolve().parent / "data"
_NUMBERS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())} | {"a": 1, "an": 1, "some": 5, "a few": 3, "a couple of": 2, "twenty": 20}


# --- lists -------------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _lists() -> dict[str, dict]:
    path = _DATA / "general_lists.json"
    held = json.loads(path.read_text(encoding="utf-8"))["lists"] if path.exists() else []
    table: dict[str, dict] = {}
    for row in held:
        for name in (*row["names"], row["one"]):
            table.setdefault(composer_known.plain(name), row)
    return table


_LIST_ASK = re.compile(
    r"^(?:please |can you |could you )*(?:(?:name|list|give me|tell me|show me|suggest|recommend|think of|come up with|what are|what's|whats|what is|i need|i want|any|got any)\s+)+"
    r"(?:(?P<n>\d{1,3}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|a few|a couple of|some|an?)\s+)?"
    r"(?P<x>(?:all |the |good |some |random |more |cool |nice |fun |different |funny |best |of |\d+ )*[a-z][\w' -]*?)(?: please| pls)?$", re.I)
_PADS = re.compile(r"^(?:(?:all|the|good|some|random|more|cool|nice|fun|different|best|of|main|examples? of|a list of|list of|names? of)\s+)+|\s+(?:ideas?|to me|for me|there are|that exist)$", re.I)
_NAMES_FOR = re.compile(r"\bnames? (?:for|of) (?:my |a |an |the |our )?(?:new |boy |girl |male |female )?(?P<x>[a-z ]+?)$", re.I)


def listed(request: Request) -> str | None:
    """"name 3 planets", "give me 5 baby names", "whats a good name for my cat"."""
    low = request.low.strip(" ?.!")
    count, row = 0, None
    if named := _NAMES_FOR.search(low):
        row = _lists().get(composer_known.plain(f"{named['x']} names"))
        count = 0 if re.search(r"\bnames\b", low) else 6
    found = _LIST_ASK.match(low)
    if row is None and found:
        said = found["x"]
        bare = _PADS.sub("", _PADS.sub("", said))
        row = next((r for name in (said, bare, f"{bare}s", f"classic {bare}s", f"{bare} ideas", bare.replace("ice breaker", "icebreaker")) if (r := _lists().get(composer_known.plain(name)))), None)
    if row is None or re.search(r"\b(?:my|that|this|those|these)\b", found["x"] if found and not named else ""):  # "my hobbies", "that month": the notes or the talk
        return None
    if found and found["n"]:
        count = int(found["n"]) if found["n"].isdigit() else _NUMBERS[found["n"].lower()]
    return _shown(row, count, f"{request.low}{request.seed}")


_NAMED = re.compile(r"\b(?:us|uk|g7|english|australian|chinese|greek|olympian|shakespeare|beatles)\b")


def _named(word: str) -> str:
    return word.upper() if len(word) < 3 else word.capitalize()


def _single(item: str) -> str:
    return item if item[-1] in ".?!" or '"' in item else f"**{item}**."


def _shown(row: dict, count: int, seed: str) -> str:
    items, whole = list(row["items"]), row.get("whole")
    if not whole:  # examples: another chat gets others
        items.sort(key=lambda item: hashlib.sha256(f"{seed}{item}".encode()).hexdigest())
    picked = items[:count or (len(items) if whole else 10)]
    if len(picked) == 1:
        return _single(picked[0])
    numbered = "\n".join(f"{i}. {item}" for i, item in enumerate(picked, 1))
    if whole and len(picked) == len(items):
        name = _NAMED.sub(lambda m: _named(m[0]), row["names"][0])
        return "\n\n".join(p for p in (f"The {len(items)} {name}:", numbered, row.get("note", "")) if p)
    short = all(len(str(item)) < 22 for item in picked)
    text = ", ".join(map(str, picked)) + "." if short and not whole and len(picked) <= 5 else numbered
    return f"{text}\n\nThat is all {len(items)} I have." if count > len(items) else text


# --- rhymes -------------------------------------------------------------------------------

_RHYME = re.compile(r"\brhym\w* (?:with|for)\s+(?:the word )?[\"“']?(?P<w>[a-z]+)", re.I)
#: Words with no perfect rhyme in common English, and the nearest there is.
_NO_RHYME = {"orange": "door hinge and lozenge", "purple": "circle and hurtle", "month": "dunce and once", "silver": "filter and sliver", "ninth": "plinth and pint"}
#: Endings that are written differently and sound alike.
_ALIKE = (("ight", "ite"), ("ain", "ane", "eign"), ("air", "are", "ear"), ("ay", "ey", "eigh"), ("ail", "ale"), ("eet", "eat"), ("ee", "ea"), ("eed", "ead"), ("oan", "one"), ("oat", "ote"), ("ow", "o", "oe"),
          ("ue", "ew", "oo"), ("ore", "oor", "oar", "or"), ("un", "on"), ("ove",), ("all", "awl"), ("ur", "ir", "er"), ("ade", "aid"), ("ock",), ("ound",), ("eep", "eap"), ("ie", "y", "igh"), ("ime", "yme"))
#: Common words, so a rhyme is one a person would use.
_COMMON = ("cat bat hat mat rat sat flat chat that day way say play stay pay may today away they night light bright right sight fight flight tight white bite kite quite write love dove glove above shove moon soon spoon tune June noon "
           "heart part art start smart apart chart tree see free three key sea tea be me time rhyme climb lime crime dime prime chime rain train pain plane lane main again brain chain sun fun run one done son ton won blue true new you shoe do "
           "too few through fire wire tire desire higher star car far bar guitar jar house mouse blouse dream team cream stream seem song long strong wrong belong rose nose close those toes goes snow go show know slow glow grow though toe "
           "tall small ball fall call wall hall door more floor four shore before pour store sky fly high why my cry try by goodbye bed red head said led bread thread tread ring sing king thing wing spring bring string face place space race "
           "grace lace home foam roam comb game name same fame flame came boat coat note wrote goat float dog fog log frog jog blog book look cook took hook stone bone phone alone own cake make take lake snake break wake bake hand land sand "
           "stand band understand mind find kind blind behind signed year near hear dear fear clear here beer deep sleep keep sheep leap fair hair care share bear there where chair eat meet feet heat sweet seat beat street wine line fine mine "
           "shine sign design hill still will pill thrill until chill fill week speak peak seek cheek leak green seen queen clean mean scene bean rock clock sock lock shock knock block sound round found ground around pound town brown down "
           "crown frown gown clown life wife knife strife old gold cold told bold hold fold sold rest best test nest west guest chest dressed pain gain bright boy toy joy enjoy destroy annoy cup up pup luck duck truck stuck buck tuck").split()


def _sound(word: str) -> str:
    """The last vowel sound on, as a spelling class: "night" and "white" are one."""
    end = re.search(r"[aeiouy]+[^aeiouy]*e?$", word.lower())
    if not end:
        return ""
    tail = end[0]
    return next((group[0] for group in _ALIKE if tail in group or any(len(g) > 2 and word.endswith(g) for g in group)), tail)


def rhymed(request: Request) -> str | None:
    found = _RHYME.search(request.low)
    if not found:
        return None
    word = found["w"].lower()
    if word in _NO_RHYME:
        return f"Nothing in common English rhymes perfectly with **{word}**. The nearest are half rhymes such as {_NO_RHYME[word]}, or you can turn the line round so another word ends it."
    if _sound(word) not in {_sound(w) for w in _COMMON}:
        return None
    same = list(dict.fromkeys(w for w in _COMMON if w != word and _sound(w) == _sound(word)))
    exact = [w for w in same if w[-3:] == word[-3:]]
    picked = [*exact, *(w for w in same if w not in exact)][:12]
    return f"Words that rhyme with **{word}**: {', '.join(picked)}." if len(picked) > 1 else None


# --- which is bigger -----------------------------------------------------------------------

#: kilometres across.
_ACROSS = {"sun": 1392700, "moon": 3474, "mercury": 4879, "venus": 12104, "earth": 12742, "mars": 6779, "jupiter": 139820, "saturn": 116460, "uranus": 50724, "neptune": 49244, "pluto": 2377}
_BIGGER = re.compile(r"\b(?:which|what|who)(?:'?s| is| has)? (?:the )?(?:(?:country|planet|one) )?(?:is |has )?(?P<how>bigger|larger|smaller|more people|a bigger population|a larger population|more populated)\W+(?P<a>.+?) or (?P<b>.+?)\W*$|^is (?P<a2>.+?) (?P<how2>bigger|larger|smaller) than (?P<b2>.+?)\W*$", re.I)


def _bare(name: str) -> str:
    return re.sub(r"^(?:the|planet) ", "", name.strip().lower())


def bigger(request: Request) -> str | None:
    found = _BIGGER.search(request.low)
    if not found:
        return None
    first, second, how = _bare(found["a"] or found["a2"]), _bare(found["b"] or found["b2"]), found["how"] or found["how2"]
    if first in _ACROSS and second in _ACROSS:
        big, small = sorted((first, second), key=_ACROSS.get, reverse=True)
        times = _ACROSS[big] / _ACROSS[small]
        size = f"{_ACROSS[big]:,} km across against {_ACROSS[small]:,} km, about {times:,.0f} times as wide" if times >= 1.5 else f"{_ACROSS[big]:,} km across against {_ACROSS[small]:,} km"
        return _verdict(how, bool(found["a2"]), first, _titled(big), _titled(small), size)
    one, two = reference.country(first), reference.country(second)
    if not one or not two or not (one[1].get("population") and two[1].get("population")):
        return None
    big, small = sorted((one, two), key=lambda c: c[1]["population"], reverse=True)
    size = f"about {_round(big[1]['population'])} people against {_round(small[1]['population'])}"
    close = " The two are close, and counts from different years can swap them." if small[1]["population"] / big[1]["population"] > 0.93 else ""
    area = "" if "people" in how or "popul" in how else " That is by population; I don't hold land areas."
    return _verdict(how, bool(found["a2"]), one[0], big[0], small[0], size) + close + area


def _titled(name: str) -> str:
    return f"the {name.title()}" if name in ("sun", "moon") else name.title()


def _round(people: int) -> str:
    return f"{people / 1e9:.2f} billion" if people >= 1e9 else f"{people / 1e6:.0f} million" if people >= 1e7 else f"{people / 1e6:.1f} million" if people >= 1e6 else f"{round(people, -3):,}"


def _verdict(how: str, yes_no: bool, first: str, big: str, small: str, size: str) -> str:
    more = "has more people" if "people" in size else "is the bigger"
    if yes_no:
        true = (big.lower().removeprefix("the ") == first.lower()) == (how != "smaller")
        return f"**{'Yes' if true else 'No'}.** {big[:1].upper()}{big[1:]} {more}: {size}."
    said = small if how == "smaller" else big
    return f"**{said[:1].upper()}{said[1:]}**. {big[:1].upper()}{big[1:]} {more}: {size}."


# --- code that will not run ------------------------------------------------------------------

_FIX_CODE = re.compile(r"^(?:please |can you |help me )*(?:debug|fix|check|what'?s wrong with|whats wrong with|why (?:doesn'?t|won'?t|wont|doesnt) (?:this|it) (?:work|run))\b[^:\n]{0,40}(?::|\n)\s*(?P<code>.+)$", re.I | re.S)
_PYTHON = re.compile(r"^\s*(?:for|while|if|def|class|import|from|print|return|try|with|elif|else)\b|\bprint\s*\(|\w+\s*=\s*\[|\brange\(", re.M)
_HEAD = re.compile(r"^(?P<head>\s*(?:for .+? in .+?\)|(?:if|while|elif) .+?|def \w+\(.*?\)|else|try|class \w+))\s+(?P<body>(?:print|return|\w+\s*=|\w+\().*)$")


def debugged(request: Request) -> str | None:
    """A syntax error found by reading the code, never by running it."""
    found = _FIX_CODE.match(request.raw.strip())
    code = found["code"].strip("`\n ") if found else ""
    if code[:1] in "{[" and code:
        return _json(code)
    if not code or not _PYTHON.search(code):
        return None
    if (fault := _fault(code)) is None:
        return "I read that as Python and it has no syntax error, so it starts. I can't run it here: what does it do, and what did you expect? Paste the error text if there is one."
    mended = _mended(code, fault)
    line = f"Line {fault.lineno}: {fault.msg[:1].lower()}{fault.msg[1:]}." if "\n" in code else f"It stops with a syntax error: {fault.msg[:1].lower()}{fault.msg[1:]}."
    if mended:
        return f"{line} This one runs:\n\n```python\n{mended}\n```\n\nA line that opens a block (`for`, `if`, `def`) ends in a colon, and what belongs to it goes on the next line, indented."
    return f"{line} Look at that spot first, and at the line above it: an unclosed bracket or quote is often reported one line late."


def _fault(code: str) -> SyntaxError | None:
    try:
        ast.parse(code)
    except SyntaxError as found:
        return found
    except ValueError:
        return SyntaxError("it holds a character Python can't read")
    return None


def _mended(code: str, fault: SyntaxError) -> str:
    """The code with the missing colon put in, when that alone makes it read."""
    lines = code.split("\n")
    at = min(max((fault.lineno or 1) - 1, 0), len(lines) - 1)
    split = _HEAD.match(lines[at])
    indent = re.match(r"\s*", lines[at])[0]
    tries = [[f"{lines[at].rstrip()}:"], *([[f"{split['head']}:", f"{indent}    {split['body']}"]] if split else [])]
    for new in tries:
        made = "\n".join([*lines[:at], *new, *lines[at + 1:]])
        if _fault(made) is None:
            return made
    return ""


def _json(code: str) -> str:
    try:
        json.loads(code)
    except json.JSONDecodeError as fault:
        near = code[max(0, fault.pos - 15):fault.pos + 15].replace("\n", " ")
        hint = " A comma after the last item is not allowed." if re.search(r",\s*[}\]]", code) else " Keys and text need double quotes." if "'" in code else ""
        return f"That JSON does not parse: line {fault.lineno}, column {fault.colno}, near `{near}`.{hint}"
    return "That is valid JSON."


_LEAP = re.compile(r"^(?:is|was|will) (?:the year )?(\d{4})(?: be)? (?:a )?leap year$")


def leap(request: Request) -> str | None:
    if not (found := _LEAP.match(request.low.strip(" ?.!"))):
        return None
    year = int(found[1])
    if calendar.isleap(year):
        return f"**Yes**, {year} is a leap year: it divides by {400 if year % 100 == 0 else 4}, so February has 29 days."
    why = "it divides by 100 but not by 400" if year % 100 == 0 else "it does not divide by 4"
    after = next(y for y in range(year + 1, year + 9) if calendar.isleap(y))
    return f"**No**, {year} is not a leap year: {why}. The next one after it is {after}."


def answer(request: Request) -> str | None:
    if len(request.given.split()) < 2 and (made := composer_word_forms.answer(request)):
        return made
    return debugged(request) or (None if request.given else rhymed(request) or leap(request) or bigger(request) or listed(request))
