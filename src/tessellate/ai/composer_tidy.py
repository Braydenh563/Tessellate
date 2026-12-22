"""Tidy and formal passes for the Writing room with no model (INBOX 1488).

The owner, 2026-10-31, on thoughts "I am japanese" that came back "I am
japanese." with every chip still on offer: "if certain features are useless
or not available with no ai they shouldnt be an option". These are two of the
passes the composer does well by rule, and the check that keeps any pass from
handing the input back as if it had done something.

- **Tidy**: the proofreader's spelling, capitals and "I" (`proofread`), the
  names of languages and nationalities raised, a missing apostrophe put back
  ("dont"), a doubled word cut, and each prose line ended with a full stop.
- **Formal**: contractions spelled out, slang swapped for the plain word,
  fillers out, then tidied. Nothing is added.

Both only rearrange or respell what the person wrote.
"""

from __future__ import annotations

import re

from tessellate.core import sentence_end

#: Fillers: dropped wherever they stand as words of their own.
_FILLERS = re.compile(
    r"\b(?:basically|actually|literally|really|very|just|kind of|sort of|you know|i mean|"
    r"at the end of the day|needless to say|it goes without saying that|to be honest|honestly|obviously|"
    r"quite|pretty much|simply|totally|definitely)\b,?\s*",
    re.I,
)

#: Long word or phrase -> plain one. Verbs carry their forms, so "utilised"
#: becomes "used" and "purchasing" "buying".
_PHRASES = {
    "in order to": "to", "prior to": "before", "subsequent to": "after", "in the event that": "if",
    "at this point in time": "now", "at the present time": "now", "due to the fact that": "because",
    "owing to the fact that": "because", "in spite of the fact that": "although", "with regard to": "about",
    "with respect to": "about", "in relation to": "about", "in regard to": "about", "a large number of": "many",
    "a small number of": "a few", "a great deal of": "much", "the majority of": "most", "in addition to": "as well as", "in addition": "also",
    "with the exception of": "except for", "for the purpose of": "for", "on a daily basis": "daily",
    "on a weekly basis": "weekly", "on a monthly basis": "monthly", "on a yearly basis": "yearly",
    "despite the fact that": "although", "for the reason that": "because", "until such time as": "until",
    "at this moment in time": "now", "at that point in time": "then", "during the course of": "during",
    "in close proximity to": "near", "in the vicinity of": "near", "each and every": "every",
    "first and foremost": "first", "all of the": "all the", "the reason why": "the reason",
    "on a regular basis": "regularly", "in the near future": "soon", "is able to": "can", "are able to": "can",
    "was able to": "could", "has the ability to": "can", "make a decision": "decide", "take into account": "consider",
}
#: "such a large number of" is not "such many".
_NOT_AFTER = r"(?<!\bsuch )(?<!\bwhat )(?<!\bquite )(?<!\bnot )(?<!\btoo )"
_PHRASE_RE = re.compile(_NOT_AFTER + r"\b(" + "|".join(re.escape(p) for p in sorted(_PHRASES, key=len, reverse=True)) + r")\b", re.I)


_WIKI = re.compile(r"\[\[([^\]|\n]{1,120})(?:\|([^\]\n]{1,120}))?\]\]")


def unlinked(text: str) -> str:
    """"Check [[Reading list]] later" as "Check Reading list later"; an
    alias ("[[Trips|the trip note]]") is said as the alias."""
    return _WIKI.sub(lambda m: (m.group(2) or m.group(1)).strip(), text or "")


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:] if text else text


def _matched_case(word: str, plain: str) -> str:
    if word.isupper() and len(word) > 1:
        return plain.upper()
    return _cap(plain) if word[:1].isupper() else plain


#: "the majority of the plants" is "most of the plants", never "most the plants".
_QUANTITY = re.compile(
    _NOT_AFTER + r"\b(the majority|a (?:large|small) number|a great deal)(?= of (?:the|this|that|these|those|my|our|your|his|her|its|their|it|us|them|you|which|whom)\b)",
    re.I,
)


def quantified(text: str) -> str:
    """The quantity phrases that keep their "of" because a "the" follows."""
    return _QUANTITY.sub(lambda m: _matched_case(m.group(0), _PHRASES[f"{m.group(0).lower()} of"]), text)


def concise(text: str) -> str:
    """`text` with its wordy phrases shortened ("in order to" to "to")."""
    text = quantified(text)
    return _PHRASE_RE.sub(lambda m: _matched_case(m.group(0), _PHRASES[m.group(0).lower()]), text)


#: Raised wherever they stand as a word of their own. "polish" and "turkey"
#: are left out: they are as often a verb and a bird.
_NAMES = (
    "english spanish french german italian portuguese dutch swedish norwegian danish finnish greek russian ukrainian "
    "arabic hindi chinese japanese korean vietnamese indonesian thai hebrew persian latin irish scottish welsh "
    "american british canadian australian mexican brazilian indian african asian european christian muslim jewish "
    "buddhist hindu catholic"
).split()
_NAME_RE = re.compile(r"\b(" + "|".join(_NAMES) + r")\b", re.I)

#: Days and the months that are no other word, and a month's short name after a day number ("14 jan").
_CALENDAR = re.compile(
    r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|january|february|april|june|july|august|september|october|november|december)\b",
    re.I,
)
_DAY_MONTH = re.compile(r"(?<=\d )(jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec)\b")
#: Names that are as often a word: never capitalised on sight.
_WORD_NAMES = frozenset("will may mark rose bill grace hope april june art rob pat frank dawn joy miles guy jack sue max sunny".split())

#: A contraction typed without its apostrophe. "ill", "well", "its", "were"
#: and "id" are words of their own and are never touched.
_APOSTROPHES = {
    "dont": "don't", "doesnt": "doesn't", "didnt": "didn't", "isnt": "isn't", "arent": "aren't", "wasnt": "wasn't",
    "werent": "weren't", "cant": "can't", "wont": "won't", "couldnt": "couldn't", "wouldnt": "wouldn't",
    "shouldnt": "shouldn't", "havent": "haven't", "hasnt": "hasn't", "hadnt": "hadn't", "im": "I'm", "ive": "I've",
    "youre": "you're", "theyre": "they're", "thats": "that's", "whats": "what's", "theres": "there's",
    "youve": "you've", "weve": "we've", "theyve": "they've", "youll": "you'll", "theyll": "they'll",
    "mustnt": "mustn't", "neednt": "needn't", "aint": "ain't", "itll": "it'll", "thatll": "that'll",
    "wholl": "who'll", "heres": "here's", "whos": "who's", "wouldve": "would've", "couldve": "could've",
    "shouldve": "should've", "mightve": "might've", "mustve": "must've", "youd": "you'd", "theyd": "they'd",
}
_APOSTROPHE_RE = re.compile(r"(?<![\w'])(" + "|".join(_APOSTROPHES) + r")(?![\w'])", re.I)
_DOUBLED = re.compile(r"\b(\w{2,})(\s+\1\b)+", re.I)
#: A code fence and what is inside it is never touched.
_FENCE = re.compile(r"^\s*(```|~~~)")
_BULLET = re.compile(r"^(\s*(?:[-*+]|\d{1,3}[.)])\s+(?:\[[ xX]\]\s+)?)(\S.*)$")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s")

_CONTRACTIONS = {
    "don't": "do not", "doesn't": "does not", "didn't": "did not", "isn't": "is not", "aren't": "are not",
    "wasn't": "was not", "weren't": "were not", "can't": "cannot", "won't": "will not", "couldn't": "could not",
    "wouldn't": "would not", "shouldn't": "should not", "haven't": "have not", "hasn't": "has not",
    "hadn't": "had not", "i'm": "I am", "i've": "I have", "i'll": "I will", "i'd": "I would", "you're": "you are",
    "you've": "you have", "you'll": "you will", "we're": "we are", "we've": "we have", "we'll": "we will",
    "they're": "they are", "they've": "they have", "they'll": "they will", "it's": "it is", "that's": "that is",
    "what's": "what is", "there's": "there is", "let's": "let us", "he's": "he is", "she's": "she is",
}
_CONTRACTION_RE = re.compile(r"(?<![\w'])(" + "|".join(re.escape(c) for c in _CONTRACTIONS) + r")(?![\w'])", re.I)
#: Slang and loose phrases, with the word a formal reader expects.
_SLANG = {
    "gonna": "going to", "wanna": "want to", "gotta": "have to", "kinda": "somewhat", "sorta": "somewhat",
    "yeah": "yes", "yep": "yes", "nope": "no", "ok": "acceptable", "okay": "acceptable", "kids": "children",
    "guys": "everyone", "stuff": "things", "thanks": "thank you", "asap": "as soon as possible",
    "a lot of": "many", "lots of": "many", "pretty good": "good", "get rid of": "remove", "find out": "learn",
    "look into": "investigate", "come up with": "devise", "figure out": "determine", "sort out": "resolve",
    "tell": "inform", "ask for": "request", "need to": "must", "so": "therefore",
}
#: "tell", "need to" and "so" change meaning in too many places to swap blind.
for _loose in ("tell", "need to", "so", "ask for", "stuff"):
    del _SLANG[_loose]
_SLANG_RE = re.compile(r"(?<![\w'])(" + "|".join(re.escape(s) for s in sorted(_SLANG, key=len, reverse=True)) + r")(?![\w'])", re.I)


#: Typed shorthand spelt out by the light rewrite (decision 23: "b4" is "before").
_SHORT = {"b4": "before", "w/o": "without", "w/": "with", "pls": "please", "thx": "thanks"}
_SHORT_RE = re.compile(r"(?<![\w/])(" + "|".join(re.escape(k) for k in sorted(_SHORT, key=len, reverse=True)) + r")(?![\w])", re.I)


def _like(word: str, made: str) -> str:
    """`made` in the case `word` was typed in."""
    if word.isupper() and len(word) > 1:
        return made.upper()
    return made[:1].upper() + made[1:] if word[:1].isupper() else made


def same(a: str, b: str) -> bool:
    """Two texts that differ only in spacing or a final full stop: a pass
    whose result is this has done nothing worth showing (a capital or a
    corrected letter is a change)."""
    def fold(text: str) -> str:
        return re.sub(r"[\s]+", " ", text).strip().rstrip(".")

    return fold(a) == fold(b)


def _fix_line(line: str) -> str:
    line = _SHORT_RE.sub(lambda m: _like(m.group(1), _SHORT[m.group(1).lower()]), line)
    line = _NAME_RE.sub(lambda m: m.group(1).capitalize(), line)
    line = _CALENDAR.sub(lambda m: m.group(1).capitalize(), line)
    line = _DAY_MONTH.sub(lambda m: m.group(1).capitalize(), line)
    line = _APOSTROPHE_RE.sub(lambda m: _like(m.group(1), _APOSTROPHES[m.group(1).lower()]), line)
    return _DOUBLED.sub(lambda m: m.group(1), line)


def _ended(line: str) -> str:
    """A prose line with its full stop: a line already ended, or one that is
    a label, a question or a single word, is left as typed."""
    body = line.rstrip()
    if len(body.split()) < 2 or body[-1:] in ".!?:;)\"'`*" or body.endswith("..."):
        return line
    return f"{body.rstrip(',')}." + line[len(body):]


def _segments(text: str) -> list[tuple[bool, list[str]]]:
    """The lines as (is code, lines) runs, a fence line belonging to its code."""
    runs: list[tuple[bool, list[str]]] = []
    fenced = False
    for line in text.split("\n"):
        opens = bool(_FENCE.match(line))
        code = fenced or opens
        if opens:
            fenced = not fenced
        if runs and runs[-1][0] == code:
            runs[-1][1].append(line)
        else:
            runs.append((code, [line]))
    return runs


def _tidy_lines(lines: list[str]) -> list[str]:
    from tessellate.ai import proofread

    out: list[str] = []
    for line in proofread.proofread("\n".join(lines))[0].split("\n"):
        item = _BULLET.match(line)
        if not line.strip() or _HEADING.match(line):
            out.append(line)
        elif item:
            fixed = _fix_line(item.group(2))
            out.append(item.group(1) + fixed[:1].upper() + fixed[1:])
        else:
            out.append(_ended(_fix_line(line)))
    return out


def fixed(text: str) -> str:
    """The spelling and capitals of one run of prose, its full stops left."""
    from tessellate.ai import proofread

    return _fix_line(proofread.proofread(text)[0])


def tidy(text: str) -> str:
    """The text spelt, capitalised and ended as a careful typist would leave
    it. Lines, lists, headings and code stay where they were."""
    done: list[str] = []
    for code, lines in _segments((text or "").replace("\r\n", "\n")):
        done.extend(lines if code else _tidy_lines(lines))
    return "\n".join(done)


def formally(text: str) -> str:
    """`tidy`, with contractions spelled out and slang swapped for the word a
    formal reader expects, fillers and wordy phrases out."""
    out: list[str] = []
    for code, lines in _segments(tidy(text)):
        for line in lines:
            if code or _HEADING.match(line) or not line.strip():
                out.append(line)
                continue
            line = _CONTRACTION_RE.sub(lambda m: _like(m.group(1), _CONTRACTIONS[m.group(1).lower()]), line)
            line = _SLANG_RE.sub(lambda m: _like(m.group(1), _SLANG[m.group(1).lower()]), line)
            out.append(_formal_line(line))
    return "\n".join(out)


def _formal_line(line: str) -> str:
    """Fillers and wordy phrases out of one line, its first letter raised."""
    said = " ".join(concise(_FILLERS.sub("", line)).split())
    said = re.sub(r"\?{2,}", "?", re.sub(r"!{2,}", "!", said))
    said = re.sub(r" ([,.;:!?])", r"\1", said)
    #: A filler that ended a clause leaves its comma before the full stop ("the 3rd year, you know." -> "year,."): the comma goes (L-chat-1103).
    said = re.sub(r",+(?=[.;:!?]|$)", "", said)
    lead = re.match(r"\s*", line).group(0)
    marker = _BULLET.match(said)
    if marker:
        return lead + marker.group(1).lstrip() + marker.group(2)[:1].upper() + marker.group(2)[1:]
    return lead + said[:1].upper() + said[1:]


def named(text: str, names) -> str:  # noqa: ANN001
    """The notebook's people given their capitals, outside code."""
    words = {part.lower(): part for name in names for part in name.split() if part[:1].isupper() and len(part) > 2}
    words = {low: part for low, part in words.items() if low not in _WORD_NAMES}
    if not words:
        return text
    pattern = re.compile(r"(?<![\w@#./])(" + "|".join(map(re.escape, words)) + r")(?![\w@./])")
    out: list[str] = []
    for code, lines in _segments(text):
        out.extend(lines if code else [pattern.sub(lambda m: words[m.group(1)], line) for line in lines])
    return "\n".join(out)


def sentences(text: str) -> list[str]:
    """The sentences of a run of prose, in order, as written."""
    return sentence_end.sentences(" ".join((text or "").split()))
