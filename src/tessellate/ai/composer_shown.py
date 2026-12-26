"""Follow-ons over what the last answer showed (L-chat-329): an item of the checklist it listed
("the first one", "which one is done", "how many are left"), and whether a follow-on's subject
is the subject before with a new verb around it, so the frame keeps one subject."""

from __future__ import annotations

import re

from tessellate.core.lazyre import lazy_compile

#: "the third item", "how many are left" after a checklist answer (CHAT_PLAN U13): said again about that list.
_ITEM_NTH = lazy_compile(r"^\s*(?:and |what(?:'s| is) )?(?:the )?(first|1st|second|2nd|third|3rd|fourth|4th|fifth|5th|last)(?: item| one| thing)?[\s?.]*$", re.I)
_ITEMS_LEFT = lazy_compile(r"^\s*(?:and |so )*how many (?:items |things |steps |tasks |are |is )*(left|open|done|remaining|ticked|unticked|to go|to do|still to do|left to do)[\s?.]*$", re.I)
SHOWN_LIST_NAME = lazy_compile(r"\bYour (?:note )?\**([^*\n]+?)\**(?: note)? has\b")
#: A list with only the open items, or only the ticked ones, drawn under its count: "2 still to do on Shed job:".
SHOWN_PART_NAME = lazy_compile(r"^\d+ (?P<state>still to do|done) on \**(?P<name>[^*\n]+?)\**:\s*$", re.I | re.M)
#: "How many is that" under such a list.
HOW_MANY_THAT = lazy_compile(r"^\s*(?:and |so |ok )*how many (?:is|are|was|were) (?:that|those|these|there|they|it)(?: (?:in all|in total|altogether|then))?[\s?.]*$", re.I)
#: "What's in my paint costs note": the note shown, not a price in it nor the note a reminder of that name is on.
ASKS_WHAT_IS_IN = lazy_compile(r"^\s*(?:(?:and|so|ok|okay) )*what(?:'s|\u2019s|s| is| does it say) (?:in|on|inside) (?:my|the|our|that) (?:[\w'&-]+ ){1,6}note[\s?.]*$", re.I)
#: "which one is done", "which are left" after a checklist: its items in that state.
_ITEMS_WHICH = lazy_compile(r"^\s*(?:and |so )?which (?:ones?|items?|things?)? ?(?:is|are|have i|did i)? ?(?:still )?(left|open|done|remaining|ticked|unticked|finished|to do|not done)(?: yet)?[\s?.]*$", re.I)


def item_of_list(question: str, history: list[dict] | None) -> bool:
    """Whether `question` asks about an item of the checklist the last answer showed."""
    shown = any("- [" in str((t or {}).get("answer") or "") for t in (history or [])[-4:])
    return shown and bool(_ITEM_NTH.match(question or "") or _ITEMS_LEFT.match(question or "") or _ITEMS_WHICH.match(question or ""))


def holds_subject(span: str, before: str) -> bool:
    """Whether a follow-on's subject span is the subject before with the new question's verb
    around it ("bring to the stats exam" holds "stats exam"): the frame keeps the subject before."""
    words = re.findall(r"[\w'-]+", (span or "").lower())
    held = re.findall(r"[\w'-]+", (before or "").lower())
    if not held or len(words) <= len(held):
        return False
    return any(words[i:i + len(held)] == held for i in range(len(words) - len(held) + 1))


def keeps_subject(kind: str, frame: dict, before: dict) -> bool:
    """Whether a follow-on's frame keeps the subject before: a slot or item read on the same note,
    or "see Priya" after "who is Priya" (one subject while the verbs change)."""
    same_note = kind in ("bound", "ordinal") and frame["note_ids"][:1] == before.get("note_ids", [])[:1]
    return same_note or holds_subject(frame.get("subject", ""), str(before.get("subject") or ""))
