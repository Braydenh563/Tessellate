"""Make concise with no model: wordy phrases to short ones, filler words and
doubled words out (owner, 2026-12-22, on Improve writing with no model).

It never changes what a sentence says, so it is narrower than the Writing
room's passes: a filler goes only where it can carry no meaning ("Actually,
the" but not "I just got home", "what kind of"), and a phrase swaps only where
the short one reads the same ("with respect to" stays, being mathematics).
Quotes, code, links, tags, addresses, headings, quoted lines and table rows are
returned as typed, and no rule reads a digit. The phrases themselves are
`composer_tidy._PHRASES`, the one table.
"""

from __future__ import annotations

import re

from tessellate.ai import composer_tidy

#: Returned as typed: code, `$maths$`, links of each kind, addresses, tags and
#: anything in quotes. Every run is bounded so a long line stays linear.
_KEPT = re.compile(
    "\ue000|"
    r"`[^`\n]{0,500}`|\$[^$\n]{1,200}\$|!?\[\[[^\]\n]{0,200}\]\]|!?\[[^\]\n]{0,200}\]\([^)\n]{0,500}\)|<[^>\n]{1,200}>|"
    r"https?://\S+|(?<!\S)\S{1,100}@\S{1,255}|(?<!\w)#\w+|"
    r"\"[^\"\n]{1,500}\"|“[^”\n]{1,500}”|‘[^’\n]{1,500}’(?!\w)|(?<!\w)'[^'\n]{1,500}'(?!\w)"
)
_AS_TYPED_LINE = re.compile(r"^\s{0,3}(?:#{1,6}\s|>|\||\$\$)")

#: In the shared table but not always the same thing: "was able to" is
#: "managed to", "with respect to" and "in relation to" are measures, and
#: the last four need to know what follows them (below).
_RISKY = frozenset(("was able to", "with respect to", "in relation to", "a great deal of", "make a decision", "in addition", "in the vicinity of", "all of the"))
_SAFE = {k: v for k, v in composer_tidy._PHRASES.items() if k not in _RISKY}

_ING = r"(?=[a-z]{2,20}ing\b)"
_NUMBER = r"(?=(?:\d|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|several|many|a few)\b|\d)"
_AFTER_DECISION = r"(?=\s+(?:on|about|to|by|before|after|until|now|today|tomorrow|soon)\b|\s*(?:[.,;!?]|$))"
_COLOURS = "red|orange|yellow|green|blue|purple|pink|brown|black|white|grey|gray"

#: Verb phrases with their forms, and phrases that need a word beside them.
_RULES: tuple[tuple[str, str], ...] = (
    (r"(?<=\bam )in the process of " + _ING, ""), (r"(?<=\bis )in the process of " + _ING, ""),
    (r"(?<=\bare )in the process of " + _ING, ""), (r"(?<=\bwas )in the process of " + _ING, ""),
    (r"(?<=\bwere )in the process of " + _ING, ""), (r"(?<=['’](?:m|s) )in the process of " + _ING, ""),
    (r"(?<=['’]re )in the process of " + _ING, ""),
    (r"in addition(?=, )", "also"), (r"in the vicinity of(?! ?[\d£$€])", "near"), (r"all of the(?! (?:above|following|other)\b)", "all the"),
    (r"make a decision" + _AFTER_DECISION, "decide"), (r"makes a decision" + _AFTER_DECISION, "decides"),
    (r"made a decision" + _AFTER_DECISION, "decided"), (r"making a decision" + _AFTER_DECISION, "deciding"),
    (r"come to the conclusion that", "conclude that"), (r"comes to the conclusion that", "concludes that"),
    (r"came to the conclusion that", "concluded that"), (r"coming to the conclusion that", "concluding that"),
    (r"make use of", "use"), (r"makes use of", "uses"), (r"made use of", "used"), (r"making use of", "using"),
    (r"takes into account", "considers"), (r"took into account", "considered"),
    (r"taken into account", "considered"), (r"taking into account", "considering"),
    (r"is in need of", "needs"), (r"are in need of", "need"),
    (r"has a tendency to", "tends to"), (r"have a tendency to", "tend to"),
    (r"for a period of " + _NUMBER, "for "),
    (rf"(?<= )({_COLOURS}) in colou?r", r"\1"),
    (r"(?<!of )the ways? in which", "how"),
    (r"return(s|ed|ing)? back", r"return\1"), (r"repeat(s|ed|ing)? again", r"repeat\1"), (r"revert(s|ed|ing)? back", r"revert\1"),
    (r"(may|might) possibly(?= [a-z])", r"\1"), (r"still remain(s|ed)?", r"remain\1"),
)

#: A word that only repeats the one after it ("an added bonus").
_PLEONASMS = re.compile(
    r"\b(?:(an?) )?(?:(?<!\bin the )end(?= (?:result\b(?! in\b)|results (?:are|were)\b))|final(?= outcomes?\b)|added(?= bonus(?:es)?\b)|unexpected(?= surprises?\b)|"
    r"new(?= innovations?\b)|free(?= gifts?\b(?! wrap))|past(?= history\b)|advance(?= planning\b)|basic(?= fundamentals\b)|"
    r"brief(?= summar(?:y|ies)\b)|true(?= facts?\b)) (\w+)",
    re.I,
)
_BE = r"(?<!\bam )(?<!\bis )(?<!\bare )(?<!\bwas )(?<!\bwere )(?<!\bbe )(?<!\bbeen )(?<!['’]s )(?<!['’]re )(?<!['’]m )"
#: Openers that say only "here is a sentence", wherever a clause starts.
_OPENERS = (
    r"(?:it is important to note that|it should be noted that|it is worth (?:noting|mentioning) that|it goes without saying that|"
    r"the fact of the matter is that) "
)
#: Words that go only at the start of a sentence, with their comma.
_LEADERS = (
    r"(?:needless to say|to be honest|as a matter of fact|you know|i mean|actually|basically|essentially|honestly|obviously|simply put), "
)
#: An aside between commas goes with both ("the hall, um, is open").
#: Set phrases where "just" is only softening; elsewhere it means "only",
#: "a moment ago" or "fair".
_ASIDE = re.compile(r", (?:um+|uh+|erm|you know|i mean|to be honest|needless to say|basically|actually|essentially), (?!(?:and|or)\b)(?=[a-z])")
_JUST = r"(?<=\bi )just (?=want(?:ed)? to\b|wonder(?:ed)?\b)|(?<=\bwe )just (?=want(?:ed)? to\b|wonder(?:ed)?\b)"
_DROPPED = re.compile(
    rf"\b{_OPENERS}|(?:(?<=[.!?] )|(?<=\A))({_LEADERS})|{_BE}\bbasically (?=[a-z])|(?<!, )\bactually (?=[a-z])|"
    rf"{_JUST}|(?<!\d )(?<!\d)\b(?:um+|uh+|erm)\b,? ",
    re.I,
)
#: Short words typed twice. Not "had had", "that that", "is is", "in in",
#: "her her" or "will will", which are each right somewhere.
_TWICE = re.compile(r"\b(the|an?|and|or|of|to|at|for|with|my|our|your|this|we|they|by|from|if|but|because|when|very|really)((?: \1)+)\b", re.I)
_MARKER = re.compile(r"^\s*(?:(?:[-*+]|\d{1,3}[.)])\s+(?:\[[ xX]\]\s+)?)?[*_]{0,3}")


def _like(typed: str, made: str) -> str:
    return made[:1].upper() + made[1:] if typed[:1].isupper() else made


def _starts(text: str, at: int) -> bool:
    """Whether a sentence starts at `at`: a capital there is not a name's."""
    return not text[:at].strip(" *_") or bool(re.search(r"[.!?:][\s*_]{1,8}$", text[max(0, at - 10) : at]))


def _is_a_name(m: re.Match) -> bool:
    """A phrase in capitals is a title or a shout ("In Order To", "IN ORDER
    TO"), and one capital in the middle of a sentence is a name."""
    typed = m.group(0)
    return typed[1:] != typed[1:].lower() or (typed[:1].isupper() and not _starts(m.string, m.start()))


def _swap(pattern: re.Pattern, made, text: str) -> str:  # noqa: ANN001
    return pattern.sub(lambda m: m.group(0) if _is_a_name(m) else _like(m.group(0), made(m)), text)


_SAFE_RE = re.compile(composer_tidy._NOT_AFTER + r"\b(?:" + "|".join(re.escape(p) for p in sorted(_SAFE, key=len, reverse=True)) + r")\b", re.I)
_COMPILED = tuple((re.compile((r"\b" if p[0] != "(" else "") + p + ("" if p.endswith((")", " ")) else r"\b"), re.I), made) for p, made in _RULES)


def _undoubled(text: str) -> str:
    def once(m: re.Match) -> str:
        typed = m.group(1)
        return typed if m.group(2).islower() and (typed.islower() or _starts(text, m.start())) else m.group(0)

    return _TWICE.sub(once, text)


def _dropped(text: str) -> str:
    out, at, raise_next = [], 0, False
    for m in _DROPPED.finditer(text):
        typed = m.group(0)
        if typed[1:] != typed[1:].lower() or (typed[:1].isupper() and not _starts(text, m.start())):
            continue
        out.append(_like("A" if raise_next else "a", text[at : m.start()]))
        raise_next, at = typed[:1].isupper(), m.end()
    return "".join(out) + _like("A" if raise_next else "a", text[at:])


def _unpadded(m: re.Match) -> str:
    from tessellate.ai import realise

    article, noun = m.group(1), m.group(2)
    return realise.with_article(noun.lower()) if article else noun


def _concise_line(line: str) -> str:
    kept: list[str] = []

    def hold(m: re.Match) -> str:
        kept.append(m.group(0))
        return "\ue000"

    marker = _MARKER.match(line).group(0)
    text = _KEPT.sub(hold, line[len(marker) :])
    text = _dropped(_ASIDE.sub(" ", _undoubled(text)))
    text = _swap(_SAFE_RE, lambda m: _SAFE[m.group(0).lower()], composer_tidy.quantified(text))
    for pattern, made in _COMPILED:
        text = _swap(pattern, lambda m, made=made: m.expand(made), text)
    text = _swap(_PLEONASMS, _unpadded, text)
    held = iter(kept)
    return marker + re.sub("\ue000", lambda _m: next(held), text)


def concise(text: str) -> str:
    """`text` said in fewer words, or as it was when there is nothing to cut."""
    out: list[str] = []
    for code, lines in composer_tidy._segments((text or "").replace("\r\n", "\n")):
        out.extend(lines if code else [ln if not ln.strip() or _AS_TYPED_LINE.match(ln) else _concise_line(ln) for ln in lines])
    return "\n".join(out)


def said(before: str, after: str) -> str:
    """One line on what went, for the sheet that shows it."""
    if before == after:
        return "Atlas read it through and found nothing to cut. Rewording needs a model."
    cut = max(0, len(before.split()) - len(after.split()))
    how = "one word" if cut == 1 else f"{cut} words" if cut else "a few letters"
    return f"Atlas cut {how} with no model: wordy phrases, fillers and doubled words."
