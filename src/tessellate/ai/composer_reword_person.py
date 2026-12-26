"""A given text moved to another person, tense or voice, or between British and American spelling, by rule.

Only the words that carry the change move; a verb is made to agree with the subject it follows.
"""

from __future__ import annotations

import re

from tessellate.ai import composer_reword as base

#: person -> (subject, object, possessive, its own, self)
_FORMS = {
    "first": ("I", "me", "my", "mine", "myself"),
    "second": ("you", "you", "your", "yours", "yourself"),
    "they": ("they", "them", "their", "theirs", "themselves"),
    "he": ("he", "him", "his", "his", "himself"),
    "she": ("she", "her", "her", "hers", "herself"),
}
_SINGULAR = ("he", "she")
_ADVERB = r"(?:(?:also|always|never|often|usually|really|still|just|already|only|sometimes|not|then|now|both|all) )*"
_BE = {"first": ("am", "was", "have", "do"), "other": ("are", "were", "have", "do"), "one": ("is", "was", "has", "does")}


def _third_s(verb: str) -> str:
    if verb.endswith(("s", "sh", "ch", "x", "z", "o")):
        return f"{verb}es"
    return f"{verb[:-1]}ies" if re.search(r"[^aeiou]y$", verb) else f"{verb}s"


#: every form of a helper -> the word it is a form of; the past of "be" apart
_HELPER = {"am": "be", "is": "be", "are": "be", "was": "was", "were": "was", "have": "have", "has": "have", "do": "do", "does": "do"}
_UNMOVED = frozenset("can could will would should may might must did had can't won't didn't couldn't wouldn't".split())


def _agreed(verb: str, to: str) -> str:
    """`verb` as it goes with the new subject `to`."""
    low = verb.lower()
    forms = dict(zip(("be", "was", "have", "do"), _BE["first" if to == "first" else "one" if to in _SINGULAR else "other"]))
    if low in _HELPER:
        return forms[_HELPER[low]]
    if low.endswith("n't") and low not in _UNMOVED:
        stem = low[:-3]
        return "am not" if to == "first" and stem in ("is", "are") else f"{_agreed(stem, to)}n't"
    stem = "" if low in _UNMOVED else base._base(low)  # noqa: SLF001
    if not stem:
        return verb
    if to in _SINGULAR:
        return _third_s(stem) if low == stem else verb
    return stem if low != stem and low == _third_s(stem) else verb


def to_person(text: str, to: str, out_of: str) -> str:
    """Every pronoun of `out_of` ("first", or "third") written as `to`, with its verbs."""
    subject, obj, own, owned, self_ = _FORMS[to]
    text = text.replace("’", "'")
    joined = {"m": "am", "re": "are", "s": "is", "ve": "have", "ll": "will", "d": "would"}
    if out_of == "first":
        subjects, maps = r"I|we", {"me": obj, "us": obj, "my": own, "our": own, "mine": owned, "ours": owned, "myself": self_, "ourselves": self_}
    else:
        subjects = r"he|she|they"
        maps = {"him": obj, "them": obj, "his": own, "their": own, "hers": owned, "theirs": owned, "himself": self_, "herself": self_, "themselves": self_}
    text = re.sub(rf"\b({subjects})'(m|re|s|ve|ll|d)\b", lambda m: f"{m[1]} {joined[m[2].lower()]}", text, flags=re.I)
    if out_of != "first":  # "her" is owned before a word, else the object
        text = re.sub(r"\bher\b(?= (?!and\b|but\b|or\b|to\b|at\b|in\b|on\b|the\b|a\b|every\b|when\b|because\b)[a-z])", own, text, flags=re.I)
        text = re.sub(r"\bher\b", lambda m: obj if m[0].lower() == "her" and own != "her" else m[0], text, flags=re.I)

    def moved(found: re.Match) -> str:
        verb = found["verb"] or ""
        return f"{subject}{' ' if verb else ''}{found['between'] or ''}{_agreed(verb, to) if verb else ''}"

    text = re.sub(rf"\b(?:{subjects})\b(?: (?P<between>{_ADVERB})(?P<verb>[A-Za-z]+(?:n't)?))?", moved, text, flags=re.I)
    for old, new in maps.items():
        text = re.sub(rf"\b{old}\b", new, text, flags=re.I)
    return base._stop(base._cap(text))  # noqa: SLF001


def person(request) -> str:  # noqa: ANN001
    low, given = request.low, request.given
    if "third" in low:
        chosen = "she" if re.search(r"\b(?:she|her|female|woman)\b", low) else "he" if re.search(r"\b(?:he|him|male|man)\b", low) else "they"
        made = to_person(given, chosen, "first")
        return made if chosen != "they" else f"{made}\n\nI used “they”. Say “with he” or “with she” and I'll change it."
    to = "second" if "second" in low else "first"
    out_of = "first" if to == "second" and re.search(r"\b(?:I|we|my|our)\b", given, re.I) else "third"
    return to_person(given, to, out_of)


# --- tense -------------------------------------------------------------------------


def future(request) -> str:  # noqa: ANN001
    def one(found: re.Match) -> str:
        verb = found["verb"].lower()
        stem = "be" if verb in ("am", "is", "are", "was", "were") else "have" if verb in ("has", "had") else base._base(verb) or _present_of(verb)  # noqa: SLF001
        if not stem or verb in ("will", "would", "can", "could", "should", "may", "might", "must"):
            return found[0]
        return f"{found['who']} {found['between'] or ''}will {stem}"

    made = re.sub(rf"\b(?P<who>I|we|you|they|he|she|it) (?P<between>{_ADVERB})(?P<verb>[a-z]+)\b", one, request.given, flags=re.I)
    return base._stop(base._cap(made))  # noqa: SLF001


def _present_of(word: str) -> str:
    low = word.lower()
    found = next((lemma for lemma, past in base._irregular().items() if past == low and lemma != low), "")  # noqa: SLF001
    if found or not low.endswith("ed"):
        return found
    for stem in (low[:-1], low[:-2], low[:-3] if len(low) > 4 and low[-3] == low[-4] else "", f"{low[:-3]}y" if low.endswith("ied") else ""):
        if stem and base.past_of(stem) == low and base._is_verb(stem):  # noqa: SLF001
            return stem
    return ""


def present(request) -> str:  # noqa: ANN001
    subject = [""]

    def one(found: re.Match) -> str:
        word, low = found[0], found[0].lower()
        if low in ("i", "you", "we", "they", "he", "she", "it"):
            subject[0] = low
            return word
        who = "first" if subject[0] == "i" else "he" if subject[0] in ("he", "she", "it") else "they"
        if low in ("was", "were", "had", "did"):
            return _agreed({"was": "are", "were": "are", "had": "have", "did": "do"}[low], who)
        stem = _present_of(low)
        if not stem or not subject[0]:
            return word
        return _third_s(stem) if who == "he" else stem

    made = re.sub(r"[A-Za-z']+", one, request.given)
    return base._stop(base._cap(made))  # noqa: SLF001


# --- voice -------------------------------------------------------------------------

_SWAP = {"i": "me", "he": "him", "she": "her", "we": "us", "they": "them"}
_BACK = {v: k for k, v in _SWAP.items()}
_NP = r"(?:(?:the|a|an|my|our|his|her|their|your|this|that) (?:[\w-]+ ){0,2}?[\w-]+|[\w-]+)"


def _participle(past: str, stem: str) -> str:
    from tessellate.ai import factgraph

    return next((p for lemma, _pasts, p in factgraph._IRREGULAR if lemma == stem), past)  # noqa: SLF001


_DOES = rf"(?P<who>{_NP}) (?P<verb>[a-z]+) (?P<what>(?:the|a|an|my|our|his|her|their|your|this|that) (?:[\w-]+ )??[\w-]+)(?P<rest>[^.!?]*)[.!?]?$"


def _turned_round(sentence: str) -> str:
    """"The dog chased the cat" as "The cat was chased by the dog"; a sentence of another shape as it was."""
    found = re.match(_DOES, sentence, re.I)
    if not found:
        return sentence
    verb = found["verb"].lower()
    past = _present_of(verb)
    stem = past or base._base(verb)  # noqa: SLF001
    if not stem:
        return sentence
    what, who = found["what"], found["who"]
    last = what.split()[-1]
    many = last.endswith("s") and not last.endswith("ss")
    be = ("were" if many else "was") if past else ("are" if many else "is")
    who = _SWAP.get(who.lower(), who if who[:1].isupper() and " " not in who and who.lower() not in ("the", "a") else base._mid(who))  # noqa: SLF001
    return f"{what[0].upper()}{what[1:]} {be} {_participle(base.past_of(stem), stem)} by {who}{found['rest']}."


def passive(request) -> str:  # noqa: ANN001
    made = " ".join(_turned_round(s) for s in re.split(r"(?<=[.!?])\s+", request.given.strip()))
    return made if made != request.given.strip() else "I can turn a plain “someone did something” sentence round, and this one is not that shape, so I left it:\n\n" + request.given


def active(request) -> str:  # noqa: ANN001
    out = []
    for sentence in re.split(r"(?<=[.!?])\s+", request.given.strip()):
        found = re.match(rf"(?P<what>{_NP}) (?P<be>is|are|was|were) (?P<done>[a-z]+) by (?P<who>{_NP})(?P<rest>[^.!?]*)[.!?]?$", sentence, re.I)
        if not found:
            out.append(sentence)
            continue
        done = found["done"].lower()
        from tessellate.ai import factgraph

        row = next(((lemma, pasts.split()[0]) for lemma, pasts, p in factgraph._IRREGULAR if p == done), None)  # noqa: SLF001
        stem, past = row if row else (_present_of(done), done)
        who = found["who"]
        who = _BACK.get(who.lower(), who)
        if found["be"].lower() in ("is", "are"):
            many = who.lower() in ("we", "they", "i") or who.split()[-1].endswith("s")
            past = stem if many else _third_s(stem)
        what = found["what"]
        what = _SWAP.get(what.lower(), base._mid(what))  # noqa: SLF001
        out.append(f"{who[0].upper()}{who[1:]} {past} {what}{found['rest']}.")
    made = " ".join(out)
    return made if made != request.given.strip() else "I can turn a plain “something was done by someone” sentence round, and this one is not that shape, so I left it:\n\n" + request.given


# --- spelling ----------------------------------------------------------------------

#: american:british, stems that take the same endings on both sides
_SPELT = dict(pair.split(":") for pair in (
    "color:colour favor:favour favorite:favourite neighbor:neighbour honor:honour humor:humour labor:labour flavor:flavour behavior:behaviour harbor:harbour rumor:rumour vapor:vapour savior:saviour "
    "center:centre theater:theatre meter:metre liter:litre fiber:fibre gray:grey program:programme catalog:catalogue dialog:dialogue analog:analogue jewelry:jewellery pajamas:pyjamas tire:tyre "
    "traveling:travelling traveled:travelled traveler:traveller canceled:cancelled canceling:cancelling modeling:modelling labeled:labelled jeweler:jeweller defense:defence offense:offence license:licence "
    "organize:organise organized:organised organizing:organising organization:organisation realize:realise realized:realised realizing:realising recognize:recognise recognized:recognised apologize:apologise "
    "apologized:apologised analyze:analyse analyzed:analysed paralyze:paralyse summarize:summarise summarized:summarised prioritize:prioritise memorize:memorise specialize:specialise minimize:minimise "
    "maximize:maximise customize:customise mom:mum math:maths airplane:aeroplane aluminum:aluminium cozy:cosy donut:doughnut plow:plough skeptical:sceptical mustache:moustache enrollment:enrolment fulfill:fulfil").split())


def spelling(request) -> str:  # noqa: ANN001
    british = bool(re.search(r"\b(?:british|uk|english spelling|australian)\b", request.low))
    table = _SPELT if british else {v: k for k, v in _SPELT.items() if k != "tire" or True}

    def turn(found: re.Match) -> str:
        word, tail = found[1], found[2]
        new = table[word.lower()]
        return (new[0].upper() + new[1:] if word[0].isupper() else new) + tail

    keys = "|".join(sorted(table, key=len, reverse=True))
    made = re.sub(rf"\b({keys})(s|d|ed|ing|able|ful|ite|ites|hood|ly|\b)(?![a-z])", turn, request.given, flags=re.I)
    made = base._stop(base._cap(re.sub(r"\bi\b", "I", made)))  # noqa: SLF001
    if made.rstrip(".") == request.given.rstrip("."):
        return f"{made}\n\nI found no word there that is spelt differently in {'British' if british else 'American'} English."
    return made
