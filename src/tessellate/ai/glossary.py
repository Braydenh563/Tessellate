"""The person's own abbreviations, learned from their notes (CHAT_PLAN B7).

A student writes "CC" for Cloud Computing in one note and the whole phrase
in another; asked "what's due in CC?", search found the notes that say "CC"
and missed the ones that say "Cloud Computing", and "what does CC stand
for?" had no answer at all. Nothing here is a dictionary: every expansion
is one the notes themselves give, either said outright ("Cloud Computing
(CC)", "CC = Cloud Computing", "CC stands for Cloud Computing") or implied
by a capitalised phrase elsewhere whose initials spell it, when only one
phrase does.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from tessellate.core import text_memo

#: Two to six capitals, digits allowed after the first ("CC", "HCI", "COMP2", "UX").
ABBR = r"[A-Z][A-Z0-9&]{1,5}"
#: Up to six words, each capitalised or a small joining word, opening capitalised.
_PHRASE = r"[A-Z][\w'-]+(?:\s+(?:[A-Z][\w'-]+|of|and|for|the|in|on|to|&))*?\s+[A-Z][\w'-]+"
_SMALL = {"of", "and", "for", "the", "in", "on", "to", "&"}

_SAID = (
    re.compile(rf"(?P<long>{_PHRASE})\s*\((?P<abbr>{ABBR})\)"),
    re.compile(rf"\b(?P<abbr>{ABBR})\s*\((?P<long>[A-Za-z][\w' &-]+?)\)"),
    re.compile(rf"\b(?P<abbr>{ABBR})\s*(?:=|:|-)\s*(?P<long>[A-Za-z][\w'-]+(?:\s+[A-Za-z&][\w'-]*){{1,5}})"),
    re.compile(rf"\b(?P<abbr>{ABBR})\s+(?:stands for|is short for|means|is)\s+(?P<long>[A-Za-z][\w'-]+(?:\s+[A-Za-z&][\w'-]*){{1,5}})", re.I),
)
_ABBR_WORD = re.compile(rf"\b{ABBR}\b")
_CAPITAL_RUN = re.compile(r"\b[A-Z][a-z][\w'-]*(?:\s+(?:of|and|for|the|in|on|to|&)?\s*[A-Z][a-z][\w'-]*){1,5}")
#: Capitals that are words, not abbreviations of something in the notes.
_NOT = {"OK", "AM", "PM", "TV", "ID", "UK", "US", "USA", "EU", "AI", "PDF", "URL", "FAQ", "DIY", "ASAP", "FYI", "TBD", "TODO", "I"}


def initials(phrase: str) -> str:
    """"Cloud Computing" -> "CC"; "Department of Health" -> "DH" and, with
    its small words, "DOH": both are returned by `spells`."""
    return "".join(w[0] for w in phrase.split() if w.lower() not in _SMALL).upper()


def spells(abbr: str, phrase: str) -> bool:
    """Whether `abbr` is `phrase`'s initials, small words counted or not,
    digits ignored ("COMP2" is not checked against a phrase's letters)."""
    letters = re.sub(r"[^A-Z]", "", abbr.upper())
    words = phrase.split()
    if len(letters) < 2:
        return False
    with_small = "".join(w[0] for w in words if w != "&").upper()
    return letters in (initials(phrase), with_small)


def _tidy(phrase: str) -> str:
    phrase = " ".join(phrase.split()).strip(" .,;:")
    return re.sub(r"^(?:the|a|an)\s+", "", phrase, flags=re.I)


def _said_in(text: str, said: dict[str, str]) -> None:
    """Add to `said` each "Long Name (LN)" definition in `text` whose phrase spells its abbreviation."""
    for pattern in _SAID:
        for m in pattern.finditer(text):
            abbr, long = m.group("abbr"), _tidy(m.group("long"))
            if abbr in _NOT or abbr in said:
                continue
            # "CC is due Friday" is not a definition: the phrase must spell it.
            words = long.split()
            for n in range(len(words), 1, -1):
                if spells(abbr, " ".join(words[:n])):
                    said[abbr] = " ".join(words[:n])
                    break


def _runs_in(text: str, runs: dict[str, set[str]]) -> None:
    """Add to `runs` each capitalised phrase in `text`, under the abbreviations its words could spell."""
    for m in _CAPITAL_RUN.finditer(text):
        words = _tidy(m.group(0)).split()
        #: Every run inside a longer one too ("Intro to Cloud Computing"
        #: holds "Cloud Computing").
        for i in range(len(words)):
            for j in range(i + 2, len(words) + 1):
                if words[i].lower() in _SMALL or words[j - 1].lower() in _SMALL:
                    continue
                piece = " ".join(words[i:j])
                for key in {initials(piece), "".join(w[0] for w in words[i:j]).upper()}:
                    runs.setdefault(key, set()).add(piece)


@text_memo.by_text(8192)
def of_text(text: str) -> tuple[tuple[tuple[str, str], ...], frozenset[str], tuple[tuple[str, str], ...]]:
    """What one note gives `learn`: its definitions, the abbreviations it uses, and its capitalised phrases by the
    abbreviations they could spell. Kept, so a question after a save reads the note that changed and not all of them."""
    said: dict[str, str] = {}
    runs: dict[str, set[str]] = {}
    _said_in(text, said)
    _runs_in(text, runs)
    used = frozenset(a for a in _ABBR_WORD.findall(text) if a not in _NOT)
    return tuple(said.items()), used, tuple((key, piece) for key, pieces in runs.items() for piece in sorted(pieces))


def learn(texts: Iterable[str]) -> dict[str, str]:
    """{abbreviation: phrase} from `texts`. Said outright wins; otherwise a
    capitalised phrase whose initials spell an abbreviation the notes use,
    kept only when exactly one phrase does."""
    said: dict[str, str] = {}
    used: set[str] = set()
    runs: dict[str, set[str]] = {}
    for text in texts:
        says, uses, pieces = of_text(text or "")
        for abbr, long in says:
            said.setdefault(abbr, long)
        used.update(uses)
        for key, piece in pieces:
            runs.setdefault(key, set()).add(piece)
    out = dict(said)
    for abbr in used - said.keys():
        found = runs.get(re.sub(r"[^A-Z]", "", abbr), set())
        #: The longest reading of each phrase only ("Cloud Computing", not also "Cloud Computing Lab").
        found = {p for p in found if spells(abbr, p)}
        if len({p.lower() for p in found}) == 1:
            out[abbr] = next(iter(found))
    return out


def expand(question: str, glossary: dict[str, str]) -> str:
    """`question` with each known abbreviation followed by its phrase, for
    search: "what's due in CC?" -> "what's due in CC Cloud Computing?". A
    phrase the question already holds is not added twice."""
    def one(m: re.Match) -> str:
        abbr = m.group(0)
        long = glossary.get(abbr)
        if not long or long.lower() in question.lower():
            return abbr
        return f"{abbr} {long}"

    return _ABBR_WORD.sub(one, question)


_ASKS = re.compile(
    rf"^\s*(?:what\s+(?:does|did)\s+(?:the\s+)?(?P<a>{ABBR})\s+(?:stand\s+for|mean)|what(?:'s|\s+is)\s+(?:an?\s+|the\s+)?(?P<b>{ABBR})|(?P<c>{ABBR})\s+(?:stands\s+for|means)\s+what)\s*\??\s*$"
)


def asked(question: str) -> str | None:
    """The abbreviation "what does CC stand for?" asks about, or None."""
    m = _ASKS.match(" ".join((question or "").split()))
    return (m.group("a") or m.group("b") or m.group("c")) if m else None


#: A subject word and the unit codes the notes use for it (L-chat-741): a code's letters name its
#: subject the same way at most universities; only codes the notes hold are used.
_SUBJECTS: dict[str, tuple[str, ...]] = {
    "ACC": ("accounting", "accountancy"), "ACCT": ("accounting", "accountancy"),
    "STAT": ("statistics", "stats"), "COMP": ("computing", "computer science", "programming", "coding"),
    "INFO": ("information technology", "info tech"), "ECON": ("economics", "econ"), "FINC": ("finance",),
    "FIN": ("finance",), "MKTG": ("marketing",), "MATH": ("maths", "math", "mathematics"), "LAW": ("law",),
    "LAWS": ("law",), "BIOL": ("biology", "bio"), "CHEM": ("chemistry", "chem"), "PHYS": ("physics",),
    "PSYC": ("psychology", "psych"), "MGMT": ("management",), "BUSS": ("business",), "ENGL": ("english",),
    "HIST": ("history",), "ENGG": ("engineering",), "DATA": ("data science",),
}
_UNIT_CODE = re.compile(r"\b([A-Z]{3,4})(\d{4})\b")
#: A known prefix, joined to its number or not: "ACC2100", "ACC-2100", "acc 2100" (never "XYZ 2100").
_KNOWN_CODE = re.compile(rf"\b({'|'.join(sorted(_SUBJECTS, key=len, reverse=True))})([ -]?)(\d{{4}})\b", re.I)
#: Prefixes that are also words: only in capitals, and never a year apart from them ("law 2023", "LAW 1984").
_ALSO_WORDS = frozenset({"LAW", "LAWS", "MATH", "DATA", "INFO", "FIN", "COMP", "HIST", "CHEM", "ECON"})


@text_memo.by_text(8192)
def _codes_in(text: str) -> tuple[tuple[str, str], ...]:
    """(code, as written) for each known unit code in `text`: ("ACC2100", "ACC-2100")."""
    found = []
    for letters, sep, digits in _KNOWN_CODE.findall(text or ""):
        upper = letters.upper()
        if upper in _ALSO_WORDS and (letters != upper or (sep and digits[:2] in ("19", "20"))):
            continue
        found.append((upper + digits, upper + sep + digits))
    return tuple(found)


def _bare(code: str) -> str:
    return code.replace(" ", "").replace("-", "")


def learn_units(texts: Iterable[str]) -> dict[str, list[str]]:
    """{subject word: [unit codes the notes hold for it, each as the notes write it]}, so every reader
    downstream matches the note's own words. The most used spelling of a code comes first."""
    seen: dict[str, int] = {}
    for text in texts:
        for _code, written in _codes_in(text):
            seen[written] = seen.get(written, 0) + 1
    out: dict[str, list[str]] = {}
    for written in sorted(seen, key=lambda w: (_bare(w), -seen[w], w)):
        for word in _SUBJECTS[re.match("[A-Z]+", written).group()]:
            out.setdefault(word, []).append(written)
    return out


def unit_stand_ins(texts: list[str], units: dict[str, list[str]]) -> dict[str, str]:
    """{subject word: its code} where the notes hold exactly one code for it and never say the word,
    so a question that names the subject can be read as naming the code."""
    said = "\n".join(texts).lower()
    return {
        w: codes[0] for w, codes in units.items()
        if len({_bare(c) for c in codes}) == 1 and not re.search(rf"\b{re.escape(w)}\b", said)
    }


def as_unit_code(question: str, only: dict[str, str]) -> str:
    """`question` with a subject word swapped for the unit code the notes use for it:
    every reader downstream then matches the note's own word."""
    word, codes = _unit_meant(question, {w: [c] for w, c in only.items()})
    return re.sub(rf"\b{re.escape(word)}\b", codes[0], question, flags=re.I) if word else question


#: What follows a subject word when it names a unit ("history exam", "accounting notes").
_UNIT_NOUN = r"(?:unit|subject|course|class(?:es)?|exams?|tests?|quiz(?:zes)?|notes?|stuff|assignments?|lectures?|tutorials?|tutes?|mid ?sems?|mid ?terms?|finals?|assessments?)\b"
#: Asking words only a subject follows ("summarise accounting", "quiz me on law").
_ASKS_OF = r"(?:summari[sz]e|(?:summary|overview) of|what(?:'s| is|s) in|how(?:'s| is)|catch me up on|(?:quiz|test) me on|(?:flash ?cards|cards|quiz) (?:for|on|from))"


def _said_as_unit(low: str, word: str) -> bool:
    w = re.escape(word)
    after = rf"(?=\s*(?:$|[?.!,]|due\b|going\b|{_UNIT_NOUN}))"
    return bool(
        re.fullmatch(rf"{w}[?.!]*", low)
        or re.search(rf"\b(?:my|for|about|study|revise|everything on) {w}{after}", low)
        or re.search(rf"\b{_ASKS_OF} (?:my )?{w}{after}", low)
        or re.search(rf"(?:^|\b(?:my|the|any|all|for|about|next|in|on|study|revise|many|show|list|this) ){w} {_UNIT_NOUN}", low)
    )


def _unit_meant(question: str, units: dict[str, list[str]]) -> tuple[str, list[str]]:
    """`named_unit`, only where a word is said as a unit: "my history exam", "study for law",
    "accounting notes"; never "chat history", "the history of Rome" or "my business plan"."""
    low = " ".join(str(question or "").lower().split())
    for word in sorted(units, key=len, reverse=True):
        if _said_as_unit(low, word):
            return word, units[word]
    return "", []


def units_asked(question: str, units: dict[str, list[str]]) -> str:
    """The unit codes a question names, by code or by subject word, space-joined."""
    typed = ["".join(c) for c in _UNIT_CODE.findall(question.upper())] + [written for _code, written in _codes_in(question)]
    return " ".join(dict.fromkeys([*typed, *_unit_meant(question, units)[1]]))


def named_unit(text: str, units: dict[str, list[str]]) -> tuple[str, list[str]]:
    """The subject word `text` names and its codes, the longest word first; ("", []) when none."""
    low = " ".join(str(text or "").lower().split())
    for word in sorted(units, key=len, reverse=True):
        if re.search(rf"\b{re.escape(word)}\b", low):
            return word, units[word]
    return "", []


def expand_units(question: str, units: dict[str, list[str]]) -> str:
    """`question` with the codes of the subject it names added, for search:
    "study for accounting" -> "study for accounting ACC2100"."""
    _, codes = _unit_meant(question, units)
    extra = [c for c in codes if c.lower() not in question.lower()]
    return f"{question} {' '.join(extra)}" if extra else question
