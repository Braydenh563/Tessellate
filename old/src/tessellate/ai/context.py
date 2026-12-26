"""One budget for the whole prompt, derived from the model's actual window.

Asked for directly: *"make sure the AI can run as efficiently and effectively
as possible. I don't want it being too prompt and context heavy and then taking
ages to respond or failing due to a quickly maxed out token window."*

**The bug this exists to fix is that nothing added the parts up.** Every piece
of the prompt had its own cap, each individually reasonable, each tuned in a
different session against a different concern:

    system prompt (fixed)            2,416 chars   ~604 tok
    tool schemas                     4,096         ~1,024
    history (4 turns)                5,800         ~1,450
    notes (10 x MAX_NOTE_CHARS)      9,000         ~2,250
    tool results across a loop      24,000         ~6,000
    ------------------------------------------------------
    worst case                      45,312 chars ~11,328 tok

Against a 4,096-token window that is **2.8x over**, and the tool-result budget
alone exceeded the whole window by nearly half. Ollama drops overflow from the
*front*, which is the system prompt, so the failure is not an error message,
it is the model quietly forgetting it has tools and answering from nothing.
That is exactly the reported "fails once the token window maxes out".

So the caps are no longer constants. Each is a share of what is actually left
after the two things that cannot be traded away: the system prompt, and room
for the model to answer in. On a 4k model everything tightens; on a 32k model
the app becomes *more* capable than the old constants allowed, because those
were sized for the smallest case and applied to everyone.

Chars rather than tokens throughout: a real tokeniser per model is a download
and a dependency, ~4 chars/token is close enough for a stop rule, and being
approximately right on every model beats being exactly right on one.
"""

from __future__ import annotations

from dataclasses import dataclass

CHARS_PER_TOKEN = 4

#: **Four characters a token is English.** Chinese, Japanese and Korean run
#: about one character a token (audit 2026-10-05, ARCH-15): a CJK notebook
#: budgeted at four filled the window up to four times over, and Ollama then
#: cuts from the front, which drops the system prompt and the grounding rule
#: first. `weighted_len` counts each such character as a whole token's worth
#: of characters, so every share below stays a share of the real window.
_WIDE_RANGES = (
    (0x1100, 0x11FF),  # Hangul Jamo
    (0x2E80, 0x9FFF),  # CJK radicals, kana, CJK unified ideographs
    (0xA960, 0xA97F),
    (0xAC00, 0xD7AF),  # Hangul syllables
    (0xF900, 0xFAFF),  # CJK compatibility ideographs
    (0xFF00, 0xFFEF),  # full-width forms
    (0x20000, 0x2FA1F),  # CJK extensions
)


def _wide(char: str) -> bool:
    code = ord(char)
    return code >= 0x1100 and any(low <= code <= high for low, high in _WIDE_RANGES)


def weighted_len(text: str) -> int:
    """`len(text)` with each CJK character counted as `CHARS_PER_TOKEN`
    characters: what the budget below measures text in."""
    if not text or text.isascii():
        return len(text or "")
    wide = sum(1 for char in text if _wide(char))
    return len(text) + wide * (CHARS_PER_TOKEN - 1)

# Room kept back for the answer itself. Ollama's num_ctx covers the prompt and
# the response together, so a prompt that fills the window leaves the model
# nowhere to reply: it stops mid-sentence, which reads as a crash rather than
# a budget. 15% of 4,096 is ~600 tokens, about 450 words: enough for a real
# answer, and generous on any larger model.
OUTPUT_RESERVE_SHARE = 0.15

# How the remainder is divided. These are shares of what is LEFT after the
# system prompt and the output reserve, not of the whole window, so they cannot
# quietly add up to more than exists.
#
# Tool schemas get the largest share because they are the price of the agent
# working at all, and results get the same because a tool loop that cannot hold
# its own output has to stop early and say so. Notes and history are the parts
# a model can recover by *asking*, `get_note` reads a note in full, and the
# conversation is still on screen, so they yield first when space is short.
#: 0.32, was 0.30 (results 0.28, was 0.30): the toolbox is 33,123 chars and a 32k model must get all of it (tests/test_prompt_budget.py).
TOOL_SCHEMA_SHARE = 0.32
TOOL_RESULT_SHARE = 0.28
NOTES_SHARE = 0.25
HISTORY_SHARE = 0.15

# Floors, in characters. A share of a very small window can round down to
# something useless, and "one note, badly cut" is worse than the app admitting
# the model is too small for the job. These are the smallest amounts at which
# each part still does something.
MIN_TOOL_SCHEMA_CHARS = 600  # roughly one tool
MIN_NOTES_CHARS = 900  # one note at full length
MIN_HISTORY_CHARS = 400  # one short exchange
MIN_TOOL_RESULT_CHARS = 800  # one tool's answer


@dataclass(frozen=True)
class ContextBudget:
    """How many characters each part of one turn may spend."""

    window_tokens: int
    system_chars: int
    output_reserve_chars: int
    tool_schema_chars: int
    tool_result_chars: int
    notes_chars: int
    history_chars: int

    @property
    def prompt_chars(self) -> int:
        """Everything that goes up, if every part spends its whole allowance."""
        return (
            self.system_chars
            + self.tool_schema_chars
            + self.tool_result_chars
            + self.notes_chars
            + self.history_chars
        )

    @property
    def fits(self) -> bool:
        """Does the worst case leave room for an answer? The whole point."""
        return (
            self.prompt_chars + self.output_reserve_chars
            <= self.window_tokens * CHARS_PER_TOKEN
        )

    def as_log_line(self) -> str:
        return (
            f"context budget: {self.window_tokens} tok window -> "
            f"system={self.system_chars} tools={self.tool_schema_chars} "
            f"results={self.tool_result_chars} notes={self.notes_chars} "
            f"history={self.history_chars} reply={self.output_reserve_chars} chars"
        )


def plan(window_tokens: int, system_chars: int) -> ContextBudget:
    """Divide one model's window between the parts of one turn.

    `system_chars` is measured rather than assumed, because the persona is
    user-editable: a long custom persona genuinely does leave less room for
    everything else, and pretending otherwise is how the total drifts over.
    """
    window_chars = max(0, window_tokens) * CHARS_PER_TOKEN
    reserve = int(window_chars * OUTPUT_RESERVE_SHARE)
    available = window_chars - reserve - system_chars

    if available <= 0:
        # The persona and the reply do not fit on their own. Nothing sensible
        # can be allocated; hand back the floors so the caller still has a
        # working (if cramped) turn rather than zeroes, and let `fits` report
        # the truth.
        return ContextBudget(
            window_tokens=window_tokens,
            system_chars=system_chars,
            output_reserve_chars=reserve,
            tool_schema_chars=MIN_TOOL_SCHEMA_CHARS,
            tool_result_chars=MIN_TOOL_RESULT_CHARS,
            notes_chars=MIN_NOTES_CHARS,
            history_chars=MIN_HISTORY_CHARS,
        )

    return ContextBudget(
        window_tokens=window_tokens,
        system_chars=system_chars,
        output_reserve_chars=reserve,
        tool_schema_chars=max(
            MIN_TOOL_SCHEMA_CHARS, int(available * TOOL_SCHEMA_SHARE)
        ),
        tool_result_chars=max(
            MIN_TOOL_RESULT_CHARS, int(available * TOOL_RESULT_SHARE)
        ),
        notes_chars=max(MIN_NOTES_CHARS, int(available * NOTES_SHARE)),
        history_chars=max(MIN_HISTORY_CHARS, int(available * HISTORY_SHARE)),
    )


#: A writing guide's share (L-chat-842): guides ride in the system prompt, which `plan`
#: measures, so a long one leaves less room for notes in plain sight; this caps it.
GUIDE_SHARE = 0.10
MIN_GUIDE_CHARS = 600


def guide_chars(window_tokens: int | None = None) -> int:
    """The most characters the attached writing guides may spend, for this window."""
    window = window_tokens or 4096
    usable = window * CHARS_PER_TOKEN * (1 - OUTPUT_RESERVE_SHARE)
    return max(MIN_GUIDE_CHARS, int(usable * GUIDE_SHARE))


def fit_notes(notes: list[dict], budget_chars: int, render) -> tuple[list[dict], int]:
    """(the notes that fit, how many were left out).

    Retrieval hands back its best guesses in order, so dropping from the tail
    drops the least relevant. Cutting every note shorter instead would be the
    wrong trade: ten notes clipped to a sentence each are ten things the model
    cannot quote, where four whole ones are four it can.
    """
    if budget_chars <= 0 or not notes:
        return notes, 0
    kept: list[dict] = []
    spent = 0
    for note in notes:
        cost = weighted_len(render(note)) + 40  # + the numbering and category wrapper
        if kept and spent + cost > budget_chars:
            break
        kept.append(note)
        spent += cost
    for note in notes[len(kept):]:
        note.pop("sent", None)  # measured, and then left out: not sent
    return kept, len(notes) - len(kept)


#: The most of one attached text a prompt carries, however wide the window: what `chat_attach` reads of a file.
MOST_ATTACHED_CHARS = 12_400
#: What the attached may take of the notes' share when other notes ride along.
ATTACHED_SHARE = 0.6


def attached_limit(notes: list[dict], budget_chars: int, base: int) -> int:
    """How much of each note attached by hand the prompt carries, never less than `base`, what a found note gets.

    A note picked for a question was cut like the ninth search hit, to 900 characters, with 38,000 to spare
    (audit 1222 C1). The share is split between the attached; one that needs less leaves the rest its part."""
    sizes = sorted((weighted_len(str(n.get("content") or "")), len(str(n.get("content") or ""))) for n in notes if n.get("attached"))
    if not sizes:
        return base
    room = budget_chars * (ATTACHED_SHARE if len(sizes) < len(notes) else 0.95) - 200 * len(sizes)
    for at, (weight, length) in enumerate(sizes):
        share = room / (len(sizes) - at)
        if weight > share:
            return max(base, min(MOST_ATTACHED_CHARS, int(share * length / weight)))
        room -= weight
    return max(base, min(MOST_ATTACHED_CHARS, sizes[-1][1]))


def fit_history(messages: list[dict], budget_chars: int) -> list[dict]:
    """The most recent exchanges that fit, oldest dropped first.

    Kept in whole user/assistant pairs: half an exchange is a question with no
    answer or an answer with no question, and a model reading either will
    happily invent the missing side.
    """
    if budget_chars <= 0 or not messages:
        return []
    pairs = [messages[i : i + 2] for i in range(0, len(messages), 2)]
    kept: list[dict] = []
    spent = 0
    for pair in reversed(pairs):
        cost = sum(weighted_len(m.get("content", "")) for m in pair)
        if kept and spent + cost > budget_chars:
            break
        kept = pair + kept
        spent += cost
    return kept


#: What stands in for the middle of a question clipped to fit (L-chat-513).
CLIPPED_MARK = "\n[... the middle of this message was left out to fit the model's window ...]\n"


def fit_request(messages: list[dict], schema_chars: int, budget: ContextBudget) -> tuple[list[dict], int]:
    """The assembled prompt held to the window as a whole, and how many characters of the question were cut.

    L-chat-513: each part kept its own share (`fit_history` always keeps the newest pair whole), so 40 long
    turns came to 33,174 characters against a 32,768 window, and the backend silently dropped the head,
    where the rules are. Measured at the end, after assembly: the oldest history pair goes first (the
    system message and the question stay), then the middle of the last message, whose head and tail carry
    the notes' start and the request itself."""
    limit = budget.window_tokens * CHARS_PER_TOKEN - budget.output_reserve_chars - schema_chars

    def total() -> int:
        return sum(weighted_len(str(m.get("content") or "")) for m in messages)

    while total() > limit and len(messages) > 3:
        del messages[1:3]
    over = total() - limit
    if over <= 0 or not messages:
        return messages, 0
    last = messages[-1]
    text = str(last.get("content") or "")
    keep = max(0, len(text) - over - len(CLIPPED_MARK))
    head = keep // 2
    last["content"] = text[:head] + CLIPPED_MARK + text[len(text) - (keep - head):] if keep else text[-200:]
    return messages, len(text) - keep
