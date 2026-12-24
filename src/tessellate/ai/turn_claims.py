"""What an agent turn may say while its changes wait on a card.

A call that needs the person's say-so is parked, not run (`agent_guards`), and
the model, told so, still often writes "Done. I have changed it." above an
unpressed Allow. The verbs it can use are endless, so the check does not rest
on knowing them (L-chat-511 did, and "changed", "moved" and "all set" stood):
while a card waits and nothing ran, the app's own line leads whatever the
model wrote, the sentences known to claim the change go, and the rest stays.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from tessellate.ai.agent_policy import _CLAIMANT, waiting_claims
from tessellate.core.sentence_end import SENTENCE_END

#: The model already says the change waits: its own words are enough.
_SAYS_IT_WAITS = re.compile(
    r"\b(?:waiting|awaiting|pending|(?:once|when|if|until|after) you (?:allow|approve|confirm|press|say)|needs? your|"
    r"(?:please|press|tap|click|you (?:can|need to|have to)) (?:allow|approve|confirm)|for your (?:approval|ok|confirmation))\b",
    re.I,
)
#: A change said to be made, by the words a small model reaches for past `_CLAIMED_ACTIONS`' own.
_CHANGE = (
    r"(?:changed|moved|put|set|renamed|replaced|merged|archived|restored|applied|fixed|cleaned|marked|completed|turned|switched|"
    r"taken|done|created|added|saved|made|edited|updated|deleted|removed|binned|tagged|pinned|unpinned|linked|unlinked|scheduled|written)"
)
_SAYS_DONE = re.compile(
    rf"^\W*(?:all |that's |it's |it is |that is )?(?:done|set|sorted|finished|complete)\b|\b{_CLAIMANT}{_CHANGE}\b"
    #: The passive only of the thing changed: "the pump has been replaced" is a line from a note.
    rf"|\b(?:it|they|that|those|these|both|everything|notes?|tags?|title|reminder|document|change|edit) (?:has|have|is|are) (?:now |just |also )?(?:been )?(?:successfully )?{_CHANGE}\b"
    r"|\bnow (?:says|reads|has|shows)\b"
    #: "Saved the plan." with nobody named; "set" and "put" there are as often an instruction ("Set the oven to 200").
    rf"|^\W*(?:successfully |just )?(?!put|set){_CHANGE} (?:the|your|a|an|it|that|this|them)\b",
    re.I,
)
#: Everything said to be made, when part of it ran and part waits: "Those are done." under a card.
_SAYS_ALL_DONE = re.compile(
    r"^\W*(?:all |that's |it's |it is |that is )?(?:done|set|sorted|finished|complete)\W*$"
    rf"|\b(?:they|those|these|both|all|everything)(?: of (?:it|them|those|these))? (?:has|have|is|are) (?:now |just |also |all )?(?:been )?(?:successfully )?{_CHANGE}\b",
    re.I,
)
_SENTENCE = re.compile("(" + SENTENCE_END + r"\s+)")


def waiting_line(state) -> str:  # noqa: ANN001  # agent_turn._TurnState
    """What a turn says while its cards wait (L-chat-511), naming each change."""
    return f"Waiting for you to allow: {'; '.join(state.waiting_labels) or 'the change on the card below'}."


def _claims(state) -> Callable[[str], bool]:  # noqa: ANN001
    """The test for a sentence that claims the waiting change is made. Once something did run, "I pinned it" may be
    true, so only a claim about a waiting tool, or about all of it, counts."""
    parked = set(state.parked)
    if state.ran_writes:
        return lambda sentence: bool(waiting_claims(sentence, parked) or _SAYS_ALL_DONE.search(sentence))
    return lambda sentence: not _SAYS_IT_WAITS.search(sentence) and bool(_SAYS_DONE.search(sentence) or waiting_claims(sentence, parked))


def _without(claims: Callable[[str], bool], text: str) -> str:
    """`text` less its claims, its own line breaks kept (a list stays a list)."""
    parts = _SENTENCE.split(text)
    return "".join(s + gap for s, gap in zip(parts[::2], [*parts[1::2], ""], strict=True) if not claims(s)).strip()


def waiting_answer(state, answer: str) -> str:  # noqa: ANN001
    """The turn's answer while a card waits: the app's line, then what the model said that is not a claim that the
    change is made. "" when the answer can stand: no card waits, it says nothing, or it already says it waits."""
    said = [p for block in [*state.prose, answer] for p in str(block or "").split("\n\n") if p.strip()]
    if not state.parked or not said:
        return ""
    claims = _claims(state)
    kept = [_without(claims, p) for p in said]
    if kept == [p.strip() for p in said] and (state.ran_writes or _SAYS_IT_WAITS.search(" ".join(said))):
        return ""
    return "\n\n".join([waiting_line(state), *(k for k in kept if k)])
