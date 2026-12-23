"""A word that is a word and still a slip, read as another where the words beside it say so ("insanely god", "notes form").

The last pass of `question_noise.repair`; what the notebook and the sentence say of a pair is `typo_context`'s.
"""

from __future__ import annotations

import re

from tessellate.ai import typo_context
from tessellate.core.lazyre import lazy_compile

#: Real-word slips (Brief 104): a word that is a word, read as another only
#: where its neighbour says so. After an intensifier comes an adjective
#: ("insanely god" is "insanely good"); "it's" before a noun is "its" ("it's
#: use of language").
_INTENSIFIERS = frozenset("very really so insanely super pretty too extremely incredibly quite crazy seriously".split())
_AFTER_INTENSIFIER = {"god": "good", "grate": "great"}
_ITS_NOUNS = frozenset(
    """use own name place way job size shape colour color purpose answer answers title content contents settings
    layout design tone voice speed memory language style owner data value text icon label wording choices""".split()
)


_AUX_BEFORE_KNOW = frozenset({"do", "did", "does", "can", "could", "would", "should", "to"})
#: Chat spellings that are real words, read as the verb only straight after a subject (L-chat-497).
_CHAT_VERBS = {"rite": "write", "rote": "wrote", "red": "read", "herd": "heard", "sed": "said", "sez": "says"}


def _context_slip(out: list[str], i: int, fixed: list | None, report: list | None, words) -> None:  # noqa: ANN001
    """A real word that the sentence and the notebook say is another ("notes form last week", "run my skull"):
    read as it (`typo_context`), the other offered when the two stay close. The notebook's own words weigh in there."""
    word = out[i].rstrip("?!.,:;")
    if not word.islower() or (i and out[i - 1].rstrip("?!.,:;") != out[i - 1]):
        return
    read = typo_context.real_slip(out, i, words)
    if read is None:
        return
    chosen, other = read
    if report is not None and other:
        report.append({"typed": word, "chosen": chosen, "alternative": other})
    if chosen != word.lower():
        typo_context.swap(words, word, chosen)
        out[i] = chosen + out[i][len(word):]
        if fixed is not None:
            fixed.append((word, chosen))


#: Frames where the word typed is another word and only one reading fits (L-chat-3400): (the line, what it is).
_FRAMES: tuple[tuple[re.Pattern, str], ...] = tuple((lazy_compile(a, re.I), b) for a, b in (
    (r"\b(what|when|notes|boards) (?:dis|this|id) I\b", r"\1 did I"),
    (r"^then (is|does|do) (?=my\b|the\b|[\w]+'s\b)", r"when \1 "),
    (r"\bdid I male\b", "did I make"),
    (r"^male (an? )", r"make \1"),
    (r"\b(should|do) I brig\b", r"\1 I bring"),
    (r"\bwhat (?:at|aout)\b(?= \w)", "what about"),
    (r"\bhow many reminds\b", "how many reminders"),
    (r"^wh is (it|that)\b", r"who is \1"),
    (r"^(what (?:does|dose) [\w']+) lik(?=[?.!]*$)", r"\1 like"),
    (r"(\d% )(?:to|ti|tio|ip)(?= on \d)", r"\1tip"),
    (r"(\d) divide by(?= \d)", r"\1 divided by"),
    (r"\bmind nap\b", "mind map"),
    (r"\b(call|ring|text) um\b", r"\1 mum"),
    (r"\battach a fill\b", "attach a file"),
    (r"\bto a nore\b", "to a note"),
    (r"^((?:delete|open|rename) the [\w ]+?) (?:nite|nore)(?=[?.!]*$)", r"\1 note"),
    (r"^(what(?:'s| is)) dye\b", r"\1 due"),
    (r"\bnotes aay about\b", "notes say about"),
    (r"^summaries (?=my |the )", "summarise "),
))


def _framed(out: list[str], fixed: list | None) -> list[str]:
    line = made = " ".join(w for w in out if w)
    for frame, stands in _FRAMES:
        made = frame.sub(stands, made)
    if made == line:
        return out
    if fixed is not None:
        fixed.extend((a, b) for a, b in zip(line.split(), made.split(), strict=False) if a != b)
    return made.split(" ")


def read(tokens: list[str], fixed: list | None, report: list | None = None) -> list[str]:
    out = list(tokens)
    #: Counted once and kept up to date, so a long question is read in one pass.
    words = typo_context.seen(out)
    for i in range(len(out)):
        _context_slip(out, i, fixed, report, words)
    for i in range(1, len(out)):
        if _pair_slip(out, i) and fixed is not None:
            fixed.append((f"{tokens[i - 1]} {tokens[i]}", f"{out[i - 1]} {out[i]}"))
    return _framed(out, fixed)


def _pair_slip(out: list[str], i: int) -> bool:
    """Puts right a real word that its neighbour shows is the wrong one; True when it did."""
    prev = out[i - 1].lower().rstrip("?!.,:;")
    word = out[i].rstrip("?!.,:;")
    tail = out[i][len(word):]
    low = word.lower()
    if prev in _INTENSIFIERS and low in _AFTER_INTENSIFIER and _AFTER_INTENSIFIER[low] != low:
        out[i] = _AFTER_INTENSIFIER[low] + tail
    elif low in _ITS_NOUNS and prev in ("it's", "it’s") and out[i - 1].rstrip("?!.,:;") == out[i - 1]:
        out[i - 1] = "its"
    elif low == "no" and prev in ("i", "we", "you") and i >= 2 and out[i - 2].lower() in _AUX_BEFORE_KNOW and i + 1 < len(out):
        #: "what do i no about hanna": "no" after "do I" is "know" (R9-14).
        out[i] = "know" + tail
    elif low in _CHAT_VERBS and prev in ("i", "we", "you") and i + 1 < len(out):
        #: Chat spellings of a verb after its subject: "wot did i rite yesterday" (L-chat-497).
        out[i] = _CHAT_VERBS[low] + tail
    else:
        return False
    return True
