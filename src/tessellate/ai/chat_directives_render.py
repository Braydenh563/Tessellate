"""How a held directive shapes an answer's words (`chat_directives`, the owner 2026-12-07).

One pass for every answer, whoever wrote it: the composer's sentences and a
model's reply go through the same functions, so "talk like a pirate" or "24
hour time" reads the same with the model on or off (parity). `local` changes
words in place and is safe on any piece of an answer (a streamed sentence, a
grounded sentence); `whole` adds what needs the whole answer: the short cut,
the name and the pirate's opening and closing lines.

Quoted words are never changed: a note's own sentence in quotes, code, a link
and its title, a web address. An answer quotes what a note or a document says,
and that text is the person's, which a directive about the reply's voice has
no business respelling (the persona rule, INBOX 2026-12-07: no edit, no
autocorrect, no rewrite unless asked).
"""

from __future__ import annotations

import re
from functools import lru_cache

from tessellate.ai import persona_answer, persona_voices, variants
from tessellate.core.lazyre import lazy_compile

#: Spans no directive touches: code, a markdown link (its title is a note's
#: name), a bare address, a quotation and a quoted line.
_KEEP = lazy_compile(
    r"```.*?```|`[^`\n]*`|!?\[[^\]\n]*\]\([^)\n]*\)|\[\[[^\]\n]*\]\]|https?://\S+|\"[^\"\n]{1,600}\"|“[^”\n]{1,600}”|^>[^\n]*",
    re.S | re.M,
)
_WORD = lazy_compile(r"[A-Za-z][A-Za-z']*")


def _outside(text: str, change) -> str:  # noqa: ANN001
    """`change` run on the text between the kept spans only."""
    out, at = [], 0
    for kept in _KEEP.finditer(text):
        out += [change(text[at : kept.start()]), kept.group(0)]
        at = kept.end()
    out.append(change(text[at:]))
    return "".join(out)


def _cased(model: str, word: str) -> str:
    if model.isupper() and len(model) > 1:
        return word.upper()
    return word[:1].upper() + word[1:] if model[:1].isupper() else word


def _swap_words(text: str, table: dict[str, str]) -> str:
    def one(found: re.Match) -> str:
        said = found.group(0)
        to = table.get(said.lower())
        return _cased(said, to) if to else said

    return _WORD.sub(one, text)


# The clock ---------------------------------------------------------------

_RANGE12 = lazy_compile(r"\b(1[0-2]|0?[1-9])(?::([0-5]\d))?\s?(-|to|until)\s?(1[0-2]|0?[1-9])(?::([0-5]\d))?\s?([ap])\.?m\.?(?![a-z])", re.I)
_TIME12 = lazy_compile(r"\b(1[0-2]|0?[1-9])(?::([0-5]\d))?\s?([ap])(\.?)m(\.?)(?![a-z])", re.I)
_TIME24 = lazy_compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b(?!\s?[ap]\.?m)(?!:\d)", re.I)


def _h24(hour: str, minute: str | None, mark: str) -> str:
    h = int(hour) % 12 + (12 if mark.lower() == "p" else 0)
    return f"{h:02d}:{minute or '00'}"


def _to24(text: str) -> str:
    def span(m: re.Match) -> str:
        mark = m.group(6)
        #: "11 to 1pm" starts in the morning; "7 to 9pm" in the evening.
        first = mark if int(m.group(1)) % 12 <= int(m.group(4)) % 12 else ("a" if mark.lower() == "p" else "p")
        return f"{_h24(m.group(1), m.group(2), first)}{' ' if m.group(3) != '-' else ''}{m.group(3)}{' ' if m.group(3) != '-' else ''}{_h24(m.group(4), m.group(5), mark)}"

    def one(m: re.Match) -> str:
        #: "7 p.m. Then": the dotted form's last stop also ended the sentence; "3:30 pm. It's" (no first stop)
        #: is all the sentence's, and was dropped ("15:30 It's", L-chat-409).
        ends = re.match(r"\s*(?:$|[A-Z\n])", m.string[m.end() :])
        tail = m.group(5) if not m.group(4) else ("." if m.group(5) and ends else "")
        return _h24(m.group(1), m.group(2), m.group(3)) + tail

    return _TIME12.sub(one, _RANGE12.sub(span, text))


def clock_pairs(text: str, key: str) -> list[str]:
    """The asked text's own clock times said on the held clock, worked out here: "3:30 pm is 15:30". A small
    model told only "as 19:30" copied the example ("3:30 pm, which is 19:30", L-chat-1543), so the prompt shows
    the conversion it needs rather than leaving the sum to the model."""
    found = _TIME12 if key == "clock24" else _TIME24 if key == "clock12" else None
    convert = _to24 if key == "clock24" else _to12
    if found is None:
        return []
    said = [m.group(0).strip().rstrip(".") for m in found.finditer(text or "")]
    return [f"{t} is {convert(t)}" for t in dict.fromkeys(said)][:3]


def _to12(text: str) -> str:
    def one(m: re.Match) -> str:
        hour, minute = int(m.group(1)), m.group(2)
        mark = "pm" if hour >= 12 else "am"
        return f"{hour % 12 or 12}{'' if minute == '00' else ':' + minute}{mark}"

    return _TIME24.sub(one, text)


# Dates -------------------------------------------------------------------

_MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
_MONTH_DAY = lazy_compile(rf"\b({_MONTHS}) (\d{{1,2}})(?:st|nd|rd|th)?\b(?!:)")
_DAY_MONTH = lazy_compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)? ({_MONTHS})\b")


def _day_first(text: str) -> str:
    return _MONTH_DAY.sub(lambda m: f"{int(m.group(2))} {m.group(1)}" if 1 <= int(m.group(2)) <= 31 else m.group(0), text)


def _month_first(text: str) -> str:
    return _DAY_MONTH.sub(lambda m: f"{m.group(2)} {int(m.group(1))}" if 1 <= int(m.group(1)) <= 31 else m.group(0), text)


# Units -------------------------------------------------------------------

_NUM = r"(-?\d+(?:\.\d+)?)"
#: (pattern, factor or converter, unit said after). Only figures with a unit
#: beside them change; "pounds" with a currency mark is money and is left.
_TO_METRIC = (
    (lazy_compile(_NUM + r"\s?(?:°\s?F|degrees? fahrenheit|fahrenheit)\b", re.I), lambda x: (x - 32) * 5 / 9, "°C"),
    (lazy_compile(_NUM + r"\s?(?:miles?|mi)\b", re.I), lambda x: x * 1.609344, " km"),
    (lazy_compile(r"(?<![£$\d])" + _NUM + r"\s?(?:lbs?|pounds?)\b", re.I), lambda x: x * 0.45359237, " kg"),
    (lazy_compile(_NUM + r"\s?(?:feet|foot|ft)\b", re.I), lambda x: x * 0.3048, " m"),
    (lazy_compile(_NUM + r"\s?(?:inches|inch)\b", re.I), lambda x: x * 2.54, " cm"),
)
_TO_IMPERIAL = (
    (lazy_compile(_NUM + r"\s?(?:°\s?C|degrees? celsius|celsius)\b", re.I), lambda x: x * 9 / 5 + 32, "°F"),
    (lazy_compile(_NUM + r"\s?(?:km|kilomet(?:re|er)s?)\b", re.I), lambda x: x / 1.609344, " miles"),
    (lazy_compile(_NUM + r"\s?(?:kg|kilos?|kilograms?)\b", re.I), lambda x: x / 0.45359237, " lb"),
    (lazy_compile(_NUM + r"\s?(?:cm|centimet(?:re|er)s?)\b", re.I), lambda x: x / 2.54, " inches"),
)


def _figure(x: float) -> str:
    r = round(x) if abs(x) >= 10 else round(x, 1)
    return str(int(r)) if float(r).is_integer() else str(r)


def _units(text: str, table) -> str:  # noqa: ANN001
    for pattern, convert, unit in table:
        text = pattern.sub(lambda m, c=convert, u=unit: f"{_figure(c(float(m.group(1))))}{u}", text)
    return text


# Spelling ----------------------------------------------------------------


@lru_cache(maxsize=1)
def us_to_uk() -> dict[str, str]:
    """American spellings to British ones, from the app's own English list
    (`variants`): a pair is kept only when the American form is not British
    as well ("practice", "program" stay) and the British form is on the list."""
    uk, us = variants.english("uk"), variants.english("us")
    table: dict[str, str] = {}
    for british, american in sorted(variants.pairs().items()):
        if american not in uk and british in uk and british not in us:
            table.setdefault(american, british)
    return table


@lru_cache(maxsize=1)
def uk_to_us() -> dict[str, str]:
    uk, us = variants.english("uk"), variants.english("us")
    return {b: a for b, a in variants.pairs().items() if b not in us and a in us and a not in uk}


# Voice -------------------------------------------------------------------

_PIRATE = {
    "you": "ye", "your": "yer", "yours": "yers", "my": "me", "yes": "aye", "hello": "ahoy", "hi": "ahoy",
    "hey": "ahoy", "friend": "matey", "friends": "mateys", "is": "be", "are": "be", "stop": "avast",
    "money": "doubloons", "treasure": "booty",
}
_CONTRACTIONS = {
    "don't": "do not", "doesn't": "does not", "didn't": "did not", "can't": "cannot", "won't": "will not",
    "isn't": "is not", "aren't": "are not", "wasn't": "was not", "weren't": "were not", "it's": "it is",
    "that's": "that is", "there's": "there is", "here's": "here is", "what's": "what is", "i'm": "I am",
    "i'll": "I will", "i've": "I have", "i'd": "I would", "you're": "you are", "you'll": "you will",
    "you've": "you have", "we're": "we are", "they're": "they are", "let's": "let us", "couldn't": "could not",
    "shouldn't": "should not", "wouldn't": "would not", "hasn't": "has not", "haven't": "have not",
}


def _formal(text: str) -> str:
    def one(found: re.Match) -> str:
        said = found.group(0)
        to = _CONTRACTIONS.get(said.lower().replace("’", "'"))
        if not to:
            return said
        return to if to.startswith("I ") else _cased(said, to)

    return re.sub(r"[A-Za-z]+[’'][a-z]+", one, text)


_STEPS = (
    ("formal", _formal),
    ("pirate", lambda t: _swap_words(t, _PIRATE)),
    ("clock24", _to24),
    ("clock12", _to12),
    ("dayfirst", _day_first),
    ("monthfirst", _month_first),
    ("metric", lambda t: _units(t, _TO_METRIC)),
    ("imperial", lambda t: _units(t, _TO_IMPERIAL)),
    ("uk", lambda t: _swap_words(t, us_to_uk())),
    ("us", lambda t: _swap_words(t, uk_to_us())),
)


def local(text: str, keys) -> str:  # noqa: ANN001
    """Every word-level change the held keys ask for, quotes and code kept."""
    steps = [step for key, step in _STEPS if key in keys]
    if not steps or not text:
        return text

    def change(part: str) -> str:
        for step in steps:
            part = step(part)
        return part

    return _outside(text, change)


_SENTENCE = lazy_compile(r"(?<=[.?])\s+(?=[A-Z\"“(])")


_ROW = lazy_compile(r"\s*(?:[-*\u2022]\s|\d+[.)]\s|\|)")


def _is_list(block: str) -> bool:
    """A block of rows, with or without its own heading line ("**Today**")."""
    return any(_ROW.match(line) for line in block.split("\n"))


def short(text: str) -> tuple[str, int]:
    """(the first two sentences, how many paragraphs that leaves out). A list right under what is kept is the
    answer itself, so it stays to its last row: a rule for short answers must never lose a due item."""
    parts = [p for p in text.strip().split("\n\n") if p.strip()]
    kept: list[str] = []
    room, cut = 2, 0
    for part in parts:
        if _is_list(part):
            kept, room = [*kept, part], 0
            continue
        if room <= 0 or cut:
            break
        said = _SENTENCE.split(part)
        cut = int(len(said) > room)
        kept.append(" ".join(said[:room]) if cut else part)
        room = 0 if part.rstrip().endswith(":") else room - len(said)
    return "\n\n".join(kept) or text, len(parts) - len(kept) + cut


def _lowered_start(text: str) -> str:
    """The answer's first word in lower case when it is an ordinary word, so
    "Arr, " or "Sam, " can stand before it; a name or "I" keeps its capital."""
    m = _WORD.match(text)
    plain_word = m.group(0).lower() if m else ""
    if not m or m.group(0) == "I" or m.group(0).isupper() or not (variants.is_english(plain_word) or plain_word in _PIRATE.values()):
        return text
    return m.group(0).lower() + text[m.end() :]


def _named(text: str, name: str) -> str:
    if not name or name.lower() in text.lower() or not text.strip():
        return text
    return f"{name}, {_lowered_start(text.lstrip())}"


def _pirate_frame(text: str, seed: str) -> str:
    """"Arr, " before it and a pirate's sign-off after (the persona's own
    closing lines, `persona_answer.CLOSE`), unless the reply already has them.
    A last paragraph that asks stays last."""
    body = text.strip()
    if not body:
        return text
    if not re.match(r"(?i)(arr|ahoy|aye|avast)\b", body):
        body = f"Arr, {_lowered_start(body)}"
    closes = persona_answer.CLOSE["pirate"]
    if any(line in body for line in closes):
        return body
    #: The held "pirate" speaks in the pirate's hand-written sign-offs; the persona's composed pool
    #: beside them is for a persona answer, and would have a directive close on any of twenty.
    closes = persona_voices.hand("pirate", "close") or closes
    parts = body.split("\n\n")
    asks = [parts.pop()] if len(parts) > 1 and parts[-1].rstrip().endswith("?") else []
    closing = closes[sum(map(ord, seed or body)) % len(closes)]
    return "\n\n".join([*parts, closing, *asks])


def whole(text: str, keys, seed: str = "") -> str:  # noqa: ANN001
    """The finished answer as the held keys shape it: `local`, then the short
    cut, the name and the pirate's lines, which need the whole of it."""
    if not keys or not text or not text.strip():
        return text
    if "brief" in keys:
        text = short(text)[0]
    text = local(text, keys)
    name = next((k.split("=", 1)[1] for k in keys if k.startswith("name=")), "")
    if name:
        text = _named(text, name)
    if "pirate" in keys:
        text = _pirate_frame(text, seed)
    return text
