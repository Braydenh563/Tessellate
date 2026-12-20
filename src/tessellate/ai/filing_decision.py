"""What the words filer decides and how it says why: the candidate, the proposal and the decision
(`lexical_filing.decide` builds them), and the one line each reads as. Split out of
`lexical_filing.py` to keep it under its size cap (tests/file_size_caps.json)."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Candidate:
    name: str
    score: float
    #: The note's words it shares with the category's notes, most telling first.
    words: list[str]
    #: Pack topics the note and the category share, with the note's phrases.
    topics: dict[str, list[str]]
    notes: int
    named: bool
    #: Note topics the person's own corrections send here (decision 7).
    lexicon: list[str] = field(default_factory=list)
    evidence: int = 0  # `filing_evidence`: what the confidence may claim
    #: The line a note's opening or kind gives (`filing_first`), in place of the words' reason.
    said: str = ""

    @property
    def why(self) -> str:
        return _why_line(self)


@dataclass
class Proposal:
    """A category the notebook does not have, from the pack (decision 2):
    shown with its reason and a one-tap accept, never made by itself."""

    name: str
    phrases: list[str]
    sensitive: bool
    #: What the note reads as by its shape (`note_shape`), when that is why it is proposed.
    shape: str = ""

    @property
    def why(self) -> str:
        if self.shape:
            return f"It reads like {self.shape} ({_quote_list(self.phrases[-1:])}), and none of your categories holds that."
        return f"Nothing you have fits; it mentions {_quote_list(self.phrases[:3])}, which the topic list files as {self.name}."


@dataclass
class Decision:
    ranked: list[Candidate]
    filed: Candidate | None
    confidence: int = 0
    margin: float = 0.0
    proposal: Proposal | None = None
    #: The sensitive topic the note reads as, when it does (decision 6).
    sensitive: str | None = None
    #: It would have filed, and was held back because it is sensitive.
    held: bool = False
    #: It would have filed, and waits because the person asked to be asked
    #: when it is unsure (`ask_when_unsure`). `ranked[0]` is what it would have filed.
    unsure: bool = False
    #: No category holds a note yet: there is nothing for the words to match,
    #: so "no words match" is not why the note waits (the save line says why).
    nothing_filed: bool = False


_OPEN, _CLOSE = chr(0x201C), chr(0x201D)


def _quote_list(words: list[str]) -> str:
    quoted = [f"{_OPEN}{word}{_CLOSE}" for word in words]
    if len(quoted) <= 1:
        return "".join(quoted)
    return ", ".join(quoted[:-1]) + " and " + quoted[-1]


def _lexicon_line(candidate: Candidate) -> str:
    """The reason when a lexicon topic decided it."""
    topic = candidate.lexicon[0]
    said = candidate.topics.get(topic) or []
    mentions = f"It mentions {_quote_list(said[:2])} ({topic})" if said else f"It reads as {topic}"
    return f"{mentions}, which you file under {candidate.name}."


def _phrases_line(candidate: Candidate, phrases: list[str], topics: list[str], joins: str) -> str:
    """"It mentions “squat” (Fitness), like the 9 notes in Gym." """
    about = _quote_list(phrases[:3])
    #: A topic named by the very word quoted ("cooking (Cooking)") adds nothing, and
    #: read beside a category of another name it looked like a contradiction (audit 1031 N7).
    if {t.casefold() for t in topics[:2]} != {p.casefold() for p in phrases[:3]}:
        about += f" ({', '.join(topics[:2])})"
    return f"It mentions {about}, like {joins}."


def _why_line(candidate: Candidate) -> str:
    """"It mentions “squat” and “deadlift” (Fitness), like the 9 notes in
    Gym." The words shared, the notes it joins, the measure that decided."""
    if candidate.said:
        return candidate.said
    joins = f"the {candidate.notes} note{'s' if candidate.notes != 1 else ''} in {candidate.name}"
    if candidate.lexicon:
        return _lexicon_line(candidate)
    phrases: list[str] = []
    for said in candidate.topics.values():
        phrases.extend(p for p in said if p not in phrases)
    if phrases:
        return _phrases_line(candidate, phrases, list(candidate.topics), joins)
    if candidate.words:
        return f"It shares {_quote_list(candidate.words[:3])} with {joins}."
    return f"It says {candidate.name}." if candidate.named else f"It reads like {joins}."
