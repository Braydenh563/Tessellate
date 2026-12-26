"""What an agent turn may say while its changes wait on a card.

A call that needs the person's say-so is parked, not run (`agent_guards`), and
the model, told so, still often writes "Done. I have changed it." above an
unpressed Allow. The verbs it can use are endless, so the check does not rest
on knowing them (L-chat-511 did, and "changed", "moved" and "all set" stood):
while a card waits and nothing ran, the app's own line leads whatever the
model wrote, the sentences known to claim the change go, and the rest stays.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable

from tessellate.ai import toolwords
from tessellate.ai.agent_policy import _CLAIMANT, waiting_claims
from tessellate.ai.close_names import alike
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
#: The app's instruction to the model (`agent_turn.AWAITING_CONFIRMATION`), or a call written out, said to the person by
#: a small model that repeats what it was told.
_REPEATS_THE_APP = re.compile(r"\b(?:confirm|allow) button for (?:this|the) action\b|\bhas not run yet\b|\btell the user\b|\[?\bcalls? `\w+` with\b", re.I)
#: A request with more in it than one act on one thing (a small model tags "my trip notes" one at a time): it goes on.
_MORE_THAN_ONE = re.compile(
    r"\b(?:and|then|also|all|each|every|everything|if|plus|as well|tidy|organi[sz]e|sort out)\b", re.I
)
_SEVERAL = re.compile(
    r"\b(?:them|these|those|both|two|three|four|five"
    r"|notes|entries|reminders|tasks|tags|documents|boards|goals|chats|contacts|duplicates)\b",
    re.I,
)
#: How many a request names, so a card that holds that many is all of it.
_NAMED_COUNT = {"both": 2, "two": 2, "three": 3, "four": 4, "five": 5}
_ASKS_TOO = re.compile(r"\b(?:what|when|where|who|how|why|which|tell|show|find|list|explain|summari[sz]e)\b", re.I)
#: A clause that tells ("my dentist moved"), and asks for nothing.
_TOLD = re.compile(r"\W*(?:my|the|our|i|we|it|he|she|they|that|this)\b", re.I)
_CLAUSE = re.compile(r"[.,;:?!]\s+")
#: Where a tool's result tells the model what to do next, as JSON strings.
_DIRECTION = re.compile(r'"(?:how_to_read_more|note_to_model|what_to_do)": ("(?:[^"\\]|\\.)*")')
#: How near a sentence is to one the app wrote when it is that one read out (the model drops a word or a backtick).
_READ_OUT = 0.85
_SENTENCE = re.compile("(" + SENTENCE_END + r"\s+)")


def waiting_line(state) -> str:  # noqa: ANN001  # agent_turn._TurnState
    """What a turn says while its cards wait (L-chat-511), naming each change."""
    return f"Waiting for you to allow: {'; '.join(state.waiting_labels) or 'the change on the card below'}."


def _on_the_card(asked: str, calls: list) -> bool:
    """Whether the calls hold everything a request names: one thing, or the number it gives ("both", "my two")."""
    named = {_NAMED_COUNT[w] for w in re.findall(r"\w+", asked.lower()) if w in _NAMED_COUNT}
    if not named:
        return not _SEVERAL.search(asked)
    held = sum(max((len(v) for v in (c.get("arguments") or {}).values() if isinstance(v, list)), default=1) for c in calls)
    return held >= max(named)


def _one_act(asked: str) -> bool:
    """One act and nothing after it: "My dentist moved. Change the street in that note" is one, the first half is why."""
    busy = [c for c in _CLAUSE.split(asked) if _ASKS_TOO.search(c) or (toolwords.asks_change(c) and not _TOLD.match(c))]
    return toolwords.asks_change(asked) and len(busy) < 2 and not _MORE_THAN_ONE.search(asked)


def ends_at_its_card(asked: str, tier, permitted, calls: list, held: int) -> bool:  # noqa: ANN001
    """Whether a small model's turn is over once this round's calls all wait on their cards: one act was asked for, and
    the app says what waits. Its next round, 5 to 50 seconds on a 1.5B, only repeated that. A large model, a skill and
    a request with more in it go on."""
    return bool(tier.narrow_toolbox and permitted is None and held and held == len(calls) and _one_act(asked) and _on_the_card(asked, calls))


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


def _bare(sentence: str) -> str:
    return " ".join(re.findall(r"\w+", sentence.casefold()))


def _told(state) -> set[str]:  # noqa: ANN001
    """What the app told the model this turn, sentence by sentence: a tool result's directions and the app's nudges."""
    said = list(state.nudges)
    for message in state.messages:
        if message.get("role") == "tool" and isinstance(message.get("content"), str):
            said += [json.loads(found) for found in _DIRECTION.findall(message["content"])]
    return {_bare(s) for text in said for s in _SENTENCE.split(text) if len(_bare(s)) > 20}


def own_words(state, answer: str) -> tuple[str, str]:  # noqa: ANN001
    """`answer` less the app's own directions read out ("These are previews, clipped to about 200 characters. Call
    `get_note`..."), and what the turn then shows instead, "" when that is what was streamed. Asked again, a small
    model also says the same words: they are shown once."""
    said = [p.strip() for p in state.prose if p.strip()]
    told = _told(state)
    kept = _without(lambda s: any(alike(_bare(s), t) >= _READ_OUT for t in told), answer) if told else answer
    if answer and answer in said:
        return answer, "\n\n".join(said)
    if not kept or kept == answer.strip():
        return answer, ""
    return kept, "\n\n".join([*said, kept])


def waiting_answer(state, answer: str) -> str:  # noqa: ANN001
    """The turn's answer while a card waits: the app's line, then what the model said that is not a claim that the
    change is made. "" when the answer can stand: no card waits, it says nothing, or it already says it waits."""
    said = [p for block in [*state.prose, answer] for p in str(block or "").split("\n\n") if p.strip()]
    if not state.parked or not said:
        return ""
    claims_done = _claims(state)
    claims = lambda sentence: claims_done(sentence) or bool(_REPEATS_THE_APP.search(sentence))  # noqa: E731
    kept = [_without(claims, p) for p in said]
    if kept == [p.strip() for p in said] and (state.ran_writes or _SAYS_IT_WAITS.search(" ".join(said))):
        return ""
    return "\n\n".join([waiting_line(state), *(k for k in kept if k)])
