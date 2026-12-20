"""A sentence quoted without its neighbour says what its "it" was (R9-6, composer audit round 9).

"We discussed Klara and the Sun. Hannah loved it, Raj didn't." quoted as the second sentence alone has lost what
Hannah loved; the sentence before it names the thing, so it is said back in place of "it"."""

from __future__ import annotations

import re

from tessellate.ai.composer_digest_words import _a_name, _dictionary

_THING = re.compile(r"^(?:we|i) (?:discussed|read|watched|saw|finished|started|tried|visited|listened to) (?P<thing>[^.!?,;]{1,60})[.!?]?$", re.I)
_IT = re.compile(r"(?<=[a-z] )it\b")
#: "Her birthday party is on 16 January": a possessive lead, said of whoever the note is titled for (L-chat-939).
_POSSESSIVE_LEAD = re.compile(r"^(?:her|his|their)\s+(?=\w)", re.I)
_KIN = frozenset("mum mom mother dad father nan nana gran granny grandma grandpa brother sister uncle aunt".split())


def titled_for(view) -> str:  # noqa: ANN001
    """The person a note is titled for ("Jess", "Mum's birthday" is "Mum"), "" when its title names none."""
    title = str(getattr(view, "title", "") or "").strip()
    first = re.match(r"([A-Z][a-z]+)(?:'s|\u2019s)?(?:\s|$)", title) if getattr(view, "titled", False) else None
    if not first:
        return ""
    word = first.group(1)
    known = _dictionary()
    return word if word.lower() in _KIN or (known and (word.lower() not in known or _a_name(word.lower(), known))) else ""


def named_lead(text: str, view) -> str:  # noqa: ANN001
    """`text` with a lead "Her"/"His"/"Their" said as the note's person ("Jess's birthday party ..."); as written when the note names none."""
    who = titled_for(view) if _POSSESSIVE_LEAD.match(text) else ""
    return _POSSESSIVE_LEAD.sub(f"{who}'s ", text, count=1) if who else text


def resolved(view, sentence) -> str:  # noqa: ANN001
    """The text of `sentence` with a mid-sentence "it" replaced by the thing the sentence before it in the note
    names; the text as written when there is none."""
    text = named_lead(sentence.text.strip(), view)
    before = [s for s in view.sentences if s.end <= sentence.start]
    found = _THING.match(before[-1].text.strip()) if before else None
    if not found or not _IT.search(text):
        return text
    return _IT.sub(found["thing"].strip(), text, count=1)
