"""Small things people ask of any assistant, done by rule (L-chat-8402): a list of planets, names for a cat, words that
rhyme, which of two is bigger, why a line of code will not run. Each is None when it is not sure of what was asked."""

from __future__ import annotations

import ast
import calendar
import hashlib
import itertools
import json
import operator
import re
import secrets
from functools import lru_cache
from pathlib import Path

from tessellate.ai import composer_known, composer_word_forms, realise, composer_reference as reference
from tessellate.ai.composer_request import Request, choose
from tessellate.ai.variants import is_english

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
_PADS = re.compile(r"^(?:(?:all|the|good|some|random|more|cool|nice|fun|different|best|of|main|examples? of|a list of|list of|names? of)\s+)+|\s+(?:ideas?|to me|for me|there are|that exist|(?:to|i can|i could|i should) (?:watch|read|play|try|do|listen to)(?: \w+){0,2}|tonight|this weekend)$", re.I)
_NAMES_FOR = re.compile(r"\bnames? (?:for|of) (?:my |a |an |the |our )?(?:new |boy |girl |male |female )?(?P<x>[a-z ]+?)$", re.I)


def _of_the_first(low: str) -> tuple[str, int]:
    """"the first 5 elements": the list of twenty, and how many of it were asked for."""
    first = re.search(r"\bfirst (\d+|[a-z]+) elements\b", low)
    if not first:
        return low, 0
    return low.replace(first[0], "first 20 elements"), int(first[1]) if first[1].isdigit() else _NUMBERS.get(first[1], 0)


def _row_called(said: str) -> dict | None:
    bare = _PADS.sub("", _PADS.sub("", said))
    return next((r for name in (said, bare, f"{bare}s", f"classic {bare}s", f"{bare} ideas", bare.replace("ice breaker", "icebreaker")) if (r := _lists().get(composer_known.plain(name)))), None)


#: "the best programming language" asks which, and a list drawn at random answers nothing.
_WHICH_BEST = re.compile(r"^(?:what|which)(?:'?s| is| are)? (?:the )?(?:single )?(?:best|top|greatest|worst) ")


def _names_row(kind: str, low: str) -> tuple[dict | None, int]:
    return _lists().get(composer_known.plain(f"{kind} names")), 0 if re.search(r"\bnames\b", low) else 6


def listed(request: Request) -> str | None:
    """"name 3 planets", "give me 5 baby names", "whats a good name for my cat"."""
    low = request.low.strip(" ?.!")
    tabled = _TABLE_OF.match(low)
    low, count = _of_the_first(f"list {tabled['x']}" if tabled else low)
    named = _NAMES_FOR.search(low)
    row, count = _names_row(named["x"], low) if named else (None, count)
    found = None if _WHICH_BEST.match(low) and not re.search(r"\b\d|s$", low) else _LIST_ASK.match(low)
    if row is None and found:
        row = _row_called(found["x"])
    if row is None or re.search(r"\b(?:my|that|this|those|these)\b", found["x"] if found and not named else ""):  # "my hobbies", "that month": the notes or the talk
        return None
    if found and found["n"]:
        count = int(found["n"]) if found["n"].isdigit() else _NUMBERS[found["n"].lower()]
    return (_as_table if tabled else _shown)(row, count, f"{request.low}{request.seed}")


_TABLE_OF = re.compile(r"^(?:please |can you |could you )*(?:make|create|write|give me|show me|draw|build) (?:me )?an? table (?:of|with|showing|listing) (?P<x>.+)$")


def _as_table(row: dict, count: int, seed: str) -> str:
    items = list(row["items"])
    if not row.get("whole"):
        items.sort(key=lambda item: hashlib.sha256(f"{seed}{item}".encode()).hexdigest())
    head = re.sub(r"^one of the first \d+ (\w+)s$", r"\1", row["one"]).capitalize()
    return f"| # | {head} |\n| --- | --- |\n" + "\n".join(f"| {i} | {item} |" for i, item in enumerate(items[:count or len(items)], 1))


def riddles() -> list[str]:
    return _lists()["riddle"]["items"]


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


_HOW_WIDE = re.compile(r"^(?:how (?:big|large|wide|small) is|(?:what'?s|what is) the (?:size|diameter|width) of) (?P<a>.+?)\W*$", re.I)


def _how_wide(low: str) -> str | None:
    """"how big is Jupiter": the figure held for "which is bigger", beside one people can picture."""
    found = _HOW_WIDE.match(low)
    name = _bare(found["a"]) if found else ""
    if name not in _ACROSS:
        return None
    beside = "the Moon" if name == "earth" else "Earth"
    ratio = _ACROSS[name] / _ACROSS[_bare(beside)]
    against = f"about {ratio:.0f} times as wide as {beside}" if ratio >= 1.5 else f"nearly as wide as {beside}" if ratio > 0.9 else f"about {ratio * 100:.0f}% as wide as {beside}"
    said = _titled(name)
    return f"{said[:1].upper()}{said[1:]} is **{_ACROSS[name]:,} km** across, {against}."


def bigger(request: Request) -> str | None:
    if (wide := _how_wide(request.low)) is not None:
        return wide
    found = _BIGGER.search(request.low)
    if not found:
        return None
    first, second, how = _bare(found["a"] or found["a2"]), _bare(found["b"] or found["b2"]), found["how"] or found["how2"]
    if first in _ACROSS and second in _ACROSS:
        return _wider(first, second, how, bool(found["a2"]))
    return _more_people(first, second, how, bool(found["a2"]))


def _wider(first: str, second: str, how: str, which: bool) -> str:
    big, small = sorted((first, second), key=_ACROSS.get, reverse=True)
    times = _ACROSS[big] / _ACROSS[small]
    size = f"{_ACROSS[big]:,} km across against {_ACROSS[small]:,} km, about {times:,.0f} times as wide" if times >= 1.5 else f"{_ACROSS[big]:,} km across against {_ACROSS[small]:,} km"
    return _verdict(how, which, first, _titled(big), _titled(small), size)


def _more_people(first: str, second: str, how: str, which: bool) -> str | None:
    one, two = reference.country(first), reference.country(second)
    if not one or not two or not (one[1].get("population") and two[1].get("population")):
        return None
    big, small = sorted((one, two), key=lambda c: c[1]["population"], reverse=True)
    size = f"about {_round(big[1]['population'])} people against {_round(small[1]['population'])}"
    close = " The two are close, and counts from different years can swap them." if small[1]["population"] / big[1]["population"] > 0.93 else ""
    area = "" if "people" in how or "popul" in how else " That is by population; I don't hold land areas."
    return _verdict(how, which, one[0], big[0], small[0], size) + close + area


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


# --- the letters of a word --------------------------------------------------------------

_HOW_MANY = re.compile(r"^(?:how many|(?P<count>count|number of)(?: up)?(?: all)?(?: the)?) (?P<what>letters?|vowels?|consonants?|syllables?|[a-z]'?s) (?:are |is )?(?:there )?(?:in|does|has)(?: the (?:words?|phrase|name|sentence))? ?(?P<w>[a-z]+|(?(count)[a-z ]+|(?!)))?(?: have)?$")
_BACKWARDS = re.compile(r"^(?:(?:spell|write|say|what is|what's|whats|reverse) )?(?:the word )?(?P<w>[a-z]+) (?:spelt |spelled )?(?:backwards?|in reverse|reversed)$")
_JUMBLED = re.compile(r"^(?:unscramble|unjumble|anagrams? (?:of|for))(?: (?:this|the)(?: word| letters)?)?(?: (?P<w>[a-z]+))?$")


def by_letter(low: str) -> bool:
    """Whether the ask is about a word's own letters, so none may be put right first."""
    return any(p.match(low.strip(" ?.!")) for p in (_HOW_MANY, _BACKWARDS, _JUMBLED))


def _lettered(request: Request) -> str | None:
    """How many letters a word has, the word backwards, a jumble put in order."""
    low = request.low.strip(" ?.!")
    if found := _HOW_MANY.match(low):
        said = re.sub(r"[^a-z]", "", (found["w"] or request.given).lower())
        return _number_of(found["what"], said) if said else None
    if found := _BACKWARDS.match(low):
        return f"**{found['w'][::-1]}**"
    found = _JUMBLED.match(low)
    word = re.sub(r"[^a-z]", "", (found["w"] or request.given).lower()) if found else ""
    if not 2 < len(word) < 9:
        return None
    made = sorted(w for w in {"".join(p) for p in itertools.permutations(word)} - {word} if (is_english(w) if len(w) > 3 else reference.is_word(w)))
    if not made:
        return f"No word in the built-in dictionary uses exactly the letters {', '.join(word)}."
    return f"**{made[0]}**." if len(made) == 1 else f"{len(made)} words fit: {realise.join_items([f'**{w}**' for w in made[:8]])}."


def _number_of(what: str, word: str) -> str | None:
    if what.startswith("syllable"):
        return None
    if what.startswith("letter"):
        return f"**{len(word)}** letters: {'-'.join(word)}."
    sort = {"v": "aeiou", "c": "bcdfghjklmnpqrstvwxyz"}[what[0]] if what.startswith(("vowel", "consonant")) else what[0]
    held = [c for c in word if c in sort]
    name = what.rstrip("s") if len(sort) > 1 else f"“{sort}”"
    return f"**{len(held)}**. {word}: {'-'.join(c.upper() if c in sort else c for c in word)}." if held else f"None: there is no {name} in {word}."


_IN_PYTHON = re.compile(r"^(?:what is|what's|whats|why is) (?P<a>\d{1,9}(?:\.\d{1,9})?) ?(?P<op>\*\*|//|[-+*/%]) ?(?P<b>\d{1,4}(?:\.\d{1,9})?) in (?:python|javascript|js|code|programming)$")


def _computed(request: Request) -> str | None:
    """A sum as Python gives it, with why a decimal comes out long."""
    found = _IN_PYTHON.match(request.low.strip(" ?.!"))
    if not found or found["op"] == "**" and float(found["b"]) > 100:
        return None
    a, b = (float(found[k]) if "." in found[k] else int(found[k]) for k in "ab")
    if not b and found["op"] in ("/", "//", "%"):
        return "It stops with `ZeroDivisionError`: nothing divides by zero."
    value = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv, "//": operator.floordiv, "%": operator.mod, "**": operator.pow}[found["op"]](a, b)
    why = " Floats are stored in binary, where 0.1 has no exact form, so tiny errors show. Use `round(x, 2)`, `math.isclose(a, b)` or `decimal.Decimal` when it matters." if len(repr(value)) > 15 and isinstance(value, float) else ""
    return f"`{value!r}`.{why}"


# --- facts about a thing, a password, a game --------------------------------------------------

_FACTS_OF = re.compile(r"^(?:(?:can you |could you )?(?:tell me|give me|share|list|say|what are|what is|whats|what's|i want|do you know|got|any)\s+)*(?P<n>\d{1,2}|an?|one|two|three|four|five|six|ten|some|a few|any)?\s*(?:(?:fun|cool|interesting|random|weird|amazing|quick|surprising)\s+)*facts? (?:about|on|of) (?:the |an? )?(?P<x>(?!my\b|me\b|our\b|this\b|that\b|it\b)[a-z][\w' -]{1,40})$")


def _facts_about(request: Request) -> str | None:
    """"a fun fact about octopuses": what the written cards hold on them, then the encyclopedia's own sentences, each said once."""
    found = _FACTS_OF.match(request.low.strip(" ?.!"))
    if not found:
        return None
    count = int(found["n"]) if (found["n"] or "").isdigit() else _NUMBERS.get(found["n"] or "", 5)
    article = reference.article(found["x"])
    told = [s for s in reference.sentences(article.text) if len(s.split()) > 5][1:] or reference.sentences(article.text) if article else []
    rows = _asked_and_answered(composer_known.naming("facts", found["x"]), article)
    picked = [*rows[:max(1, count - len(told))], *told][:count]
    if not picked:
        return None
    credit = f"\n\n{article.credit}" if article and any(p in told for p in picked) else ""
    return (picked[0] if len(picked) == 1 else "\n".join(f"- {p}" for p in picked)) + credit


def _asked_and_answered(held: list[dict], article) -> list[str]:  # noqa: ANN001
    """Each written fact with the question it answers, so it stands by itself; a bare yes or no does not."""
    thing = article.title if article and re.search(rf"[a-z,] (?:the )?{re.escape(article.title)}\b", article.text) else ""  # "Mars" in mid-sentence is a name, "cat" is not
    asked = [re.sub(rf"\b{re.escape(thing)}\b", thing, card["ask"][0], flags=re.I) if thing else card["ask"][0] for card in held]
    return [f"{ask[:1].upper()}{ask[1:]}? {' '.join(card['answer'].split(chr(10))[0].split())}" for ask, card in zip(asked, held) if not re.match(r"\*\*(?:yes|no|better)\b", card["answer"], re.I)]


_PASSWORD = re.compile(r"^(?:please |can you |could you )*(?:give me|make(?: me)?|generate|create|suggest|come up with|i need) (?:an? |some |me )*(?:(?:new|strong|random|secure|good|safe) )*(?:passwords?|passphrases?)(?: for .{2,40})?$")


def _password(request: Request) -> str | None:
    """Four words and a number, drawn by the system's own source of chance and never the chat's seed."""
    if not _PASSWORD.match(request.low.strip(" ?.!")):
        return None
    words = sorted({w for group in _lists().values() for item in group["items"] if len(item) < 9 and (w := item.lower()).isascii() and w.isalpha() and len(w) > 3} | {w for w in _COMMON if 3 < len(w) < 9})
    phrase = "-".join(secrets.choice(words).capitalize() for _ in range(5))
    return f"`{phrase}-{secrets.randbelow(90) + 10}`\n\nLong and easy to type beats short and strange. This chat keeps what is said in it, so let a password manager make the one you use for anything that matters, and never use one twice."


_PLAYS = re.compile(r"^(?:(?:can we|let'?s|shall we|want to|wanna|do you want to|i want to|i'?m bored,? )\s*)*play (?:a |some )?games?(?: with me)?$|^(?:let'?s |can we )?(?:play )?(?P<rps>rock,? paper,? scissors)$")


def _game(request: Request) -> str | None:
    found = _PLAYS.match(request.low.strip(" ?.!"))
    if not found:
        return None
    if found["rps"]:
        return f"I drew mine before you say yours, so no peeking: **{secrets.choice(('rock', 'paper', 'scissors'))}**.\n\nRock beats scissors, scissors beat paper, paper beats rock. Say it again for another round."
    return "Gladly. Pick one:\n\n- “Give me a riddle”\n- “Quiz me on capitals”, or on any subject in your notes\n- “Rock paper scissors”\n- “Roll a dice” or “flip a coin” to settle something\n- “Would you rather questions” for a few people"


_IF_YOU_WERE = re.compile(r"^(?:if you (?:were|was|could be) an? (?P<x>[a-z ]{3,30}?),? ?(?:what|which)\b.*|what (?:kind of |type of |sort of )?(?P<y>[a-z]+) would you be)$")
_ID_BE = {
    "sandwich": "Cheese and pickle. Plain, dependable, and better for being pressed", "animal": "A squirrel, but one that writes down where it buried everything", "colour": "The blue of a biro. It turns up everywhere and nobody minds it", "color": "The blue of a pen. It turns up everywhere and nobody minds it",
    "superhero": "The one who remembers where everyone left their keys", "food": "Bread. Good with almost anything and never the difficult one at the table", "drink": "Tea. Useful in a crisis and fine about being forgotten for ten minutes", "tree": "An oak: slow to say anything, and very good at keeping things",
    "car": "An estate, with the seats down and room for all your boxes", "season": "Autumn. Everything gets sorted, labelled and put away", "biscuit": "A digestive. It holds together, mostly", "pizza": "A margherita. Nothing to hide behind", "fruit": "An apple: keeps well, travels well, no instructions needed",
    "dog": "A collie. Restless until everything is in its pen", "cat": "A library cat, asleep on the exact page you need", "book": "A dictionary. A thin plot, but I'd explain every word as I went", "song": "The one you hum while tidying up", "human": "Someone who carries a pencil and always knows what day it is", "vegetable": "A potato. There's no meal it can't help with", "planet": "Earth. It's where all the notes are",
}


#: "would you rather live without music or without films": the second side may leave the verb to the first.
_RATHER = re.compile(r"^(?:so )?(?:would|wud) (?:you|u) rather (?P<a>.{3,80}?),? or (?P<b>.{3,80})$")
_WHY_THAT = ("you only have to get used to it once.", "it makes the better story afterwards.", "I can see exactly what I'd be dealing with.", "the other one sounds like it gets worse the longer it goes on.")
_ODD = ("Wombats leave cube shaped droppings, and stack them to mark their patch.", "A group of flamingos is called a flamboyance, and frankly they earned it.", "Sharks are older than trees. Somewhere, a shark is very smug about this.",
        "Honey found in old tombs was still good to eat, which is more than can be said for my sandwiches.", "I have decided that Tuesday is the colour of a slightly damp envelope.")
_A_CLUE_GAME = ("I have hands but cannot clap, and a face that never smiles.", "I get wetter the more I dry.", "I have keys but open no doors, and space but no room.", "I have a neck but no head, and wear a cap indoors.")


def _rather(found: re.Match) -> tuple[str, str]:
    first, second = found["a"].strip(), found["b"].strip(" ?.!")
    if second.startswith(("without ", "with ")) and (verb := re.match(r"(.+?) (?:without|with) ", first)):
        second = f"{verb[1]} {second}"
    return second, first


def _game_asked(request: Request, low: str) -> str | None:
    """A daft choice, something odd, or a guessing game: played, not asked about."""
    if re.fullmatch(r"(?:can we |let'?s |shall we |i want to )?play (?:a game of )?would you rather(?: with me)?", low):
        return "Gladly. Would you rather always be ten minutes early, or always be exactly on time but never remember how you got there? You first, then ask me one."
    if found := _RATHER.match(request.raw.lower().strip(" ?.!")):
        picked = choose(request, _rather(found), "rather")
        return f"I'd go with this: {picked}, because {choose(request, _WHY_THAT, 'why')} Which would you pick, and why?"
    if re.fullmatch(r"(?:say|tell me) (?:something|anything) (?:really |a bit )?(?:weird|random|strange|odd|silly)(?: please)?", low):
        return choose(request, _ODD, "odd")
    if re.search(r"\b(?:20|twenty) questions\b", low):
        if re.search(r"\bi(?:'ve| have|ve)? (?:already )?(?:thought of|got) (?:something|one)\b", low):
            return "Good, keep it in your head. First question: is it alive, or was it ever alive?"
        return f"You're on, in one round: I can't keep a secret across many messages, so here is your first clue. {choose(request, _A_CLUE_GAME, 'clue')} What am I?"
    return None


def _playful(request: Request) -> str | None:
    """A daft question gets a short answer in kind, and one back."""
    low = request.low.strip(" ?.!")
    if re.fullmatch(r"(?:(?:say|tell me|give me) (?:something |anything |a line )?|(?:talk |speak )?something )(?:in |like )(?:a )?pirate(?: speak| talk| voice)?", low):
        return choose(request, ("Arr, ye scurvy landlubber, hand over yer to-do list or walk the plank.", "Avast, me hearty. There be treasure in them notes, and X marks the one ye forgot to file.", "Shiver me timbers, 'tis a fine wind for tidyin' the cargo."), "pirate")
    if re.fullmatch(r"(?:an? |another |one more |some )?(?:good |hard |easy |funny )?riddles?", low):
        return choose(request, tuple(riddles()), "riddle")
    found = _IF_YOU_WERE.match(low)
    if not found:
        return _game_asked(request, low)
    thing = (found["x"] or found["y"]).strip()
    said = next((line for word, line in _ID_BE.items() if re.search(rf"\b{word}\b", thing)), f"The {thing.split()[-1]} with a label on it. I like things that say what they are")
    return f"{said}. And you?"


#: "its or it's in this": what follows the word decides it.
_WHICH_FORM = re.compile(r"\b(?P<a>its|your|there|their|whose) or (?P<b>it's|you're|their|there|they're|who's)\b|\b(?P<c>it's|you're|their|they're|who's) or (?P<d>its|your|there|their|whose)\b", re.I)
_SHORT_FOR = {"it's": "it is", "you're": "you are", "they're": "they are", "who's": "who is"}
_OWNING = {"it's": "its", "you're": "your", "they're": "their", "who's": "whose"}
_AFTER_BE = re.compile(r"(?:not|a|an|the|been|very|so|too|really|going|here|there|just|always|never|still|in|on|at|my|your|our|\w{2,}ing|raining|late|ready|right|wrong|sorry|welcome|happy|great|good|bad|hot|cold|time|important|over|done|gone|all|only|why|what|because|better|easy|hard|true|fine|ok|okay|tired|sure)\b", re.I)
_IS_PLACE = re.compile(r"(?:is|are|was|were|will|has|have|had|isn't|aren't|wasn't|seems?|might|may|could|would|should|must|\W|$)", re.I)


def _fitting(pair: set[str], after: str) -> tuple[str, str]:
    """The word of `pair` that `after` can follow, and why."""
    if "there" in pair and _IS_PLACE.match(after):
        return "there", "It points to a place, or opens \"there is\"; \"their\" means belonging to them."
    long = next((w for w in _SHORT_FOR if w in pair), "they're")
    if long in pair and _AFTER_BE.match(after):
        return long, f"It is short for \"{_SHORT_FOR[long]}\", which reads properly here."
    return _OWNING[long], f"It shows belonging. \"{long.capitalize()}\" is short for \"{_SHORT_FOR[long]}\", which would not read properly here."


def _which_form(request: Request) -> str | None:
    """"is it its or it's in "the dog chased its tail"": the one that fits, the sentence with it in, and how to tell."""
    asked = _WHICH_FORM.search(request.raw)
    if asked is None or not request.given:
        return None
    pair = {w.lower() for w in asked.groups() if w}
    used = re.search(r"\b(?:its|it's|your|you're|there|their|they're|whose|who's)(?![\w'])|_{2,}", request.given.replace("’", "'"), re.I)
    if used is None:
        return None
    given = request.given.replace("’", "'")
    right, why = _fitting(pair, given[used.end():].lstrip())
    shown = right.capitalize() if used.start() == 0 else right
    return f"**{right.capitalize()}**: \"{given[:used.start()]}{shown}{given[used.end():]}\". {why}"


def on_the_given(request: Request) -> str | None:
    """Code to mend, or a sentence to put in the other voice: read before any general tidying of what was pasted."""
    return debugged(request) or _which_form(request) or composer_word_forms.voiced(request)


def answer(request: Request) -> str | None:
    if len(request.given.split()) < 2 and (made := composer_word_forms.answer(request)):
        return made
    return debugged(request) or _lettered(request) or (None if request.given else _computed(request) or _playful(request) or _facts_about(request) or _password(request) or _game(request) or rhymed(request) or leap(request) or bigger(request) or listed(request))
