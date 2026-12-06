"""The Playful and Plain answer voices (L-chat-293).

Settings has four answer voices; the composer has two registers (`composer_tables.VOICES`), and every other
table in it is keyed by those two. Playful and Plain therefore do not add a third and fourth register: they
swap the wording of the fixed connecting phrases (`PHRASES` keys) an answer opens and joins with, in
`_Answer.voiced`, while the sentences quoted from the notes, the counts and the days stay what they are. Like
the rest of the phrasebook these lines say nothing about the world, so no claim is added by a flavour.

Each key's lines keep the shape of the natural original (trailing space, colon or none) because the text is
spliced in its place. Keys not listed here, and the second half of every pair, keep the register's own words.
Playful is warm and light, without exclamation marks; Plain is the shortest everyday wording.
"""

from __future__ import annotations

import contextvars

#: The register of one `composer.compose` call ("playful", "plain", a persona's cue, or ""): `compose` sets it
#: (`composer_empty._REGISTER` is this variable), the nothing-found lines and `_Answer.voiced` read it.
REGISTER: contextvars.ContextVar[str] = contextvars.ContextVar("composer_register", default="")
FLAVORS = ("playful", "plain")

_LINES: dict[str, dict[str, tuple[str, ...]]] = {
    "playful": {
        "notes_have": ("Here is what turned up in your notes: ", "I had a good rummage, and your notes say: ", "Your notes have a few words on that: "),
        "going_by": ("If I read your notes right", "Peeking into your notes", "Flipping through your notes"),
        "open_notes": ("Here is what your notes say, fresh off the page: ", "Straight from your notes: ", "Your notes, word for word: "),
        "open_wrote": ("Here is what past you wrote: ", "Past you put it like this: ", "You wrote this one yourself: "),
        "open_put": ("Your notes put it like so: ", "This is how your notes tell it: ", "Here is the way you phrased it: "),
        "open_where": ("Here is the spot where you noted it: ", "Found the place you noted: ", "You tucked it away here: "),
        "open_date": ("Here is the date you jotted down: ", "The date you tucked away: ", "Marked in your notes: "),
        "open_figure": ("Here is the number you jotted down: ", "The figure you tucked away: ", "Marked in your notes: "),
        "nothing": (
            "Hmm, I searched the notes found and came up empty. Which note might hold it, or how else might you have put it?",
            "That one got away from me. Could you try another word for it?",
            "I looked high and low in the notes found and nothing answers that. Which note might it be hiding in?",
        ),
        "nothing_ask": ("Which note might it be hiding in?", "Could you try another word for it?", "Any other word you might have used?"),
        "none_found": ("I looked and found nothing on ", "Nothing turned up on ", "Your notes keep quiet about "),
        "missing": ("None of these notes say a word about ", "These notes keep quiet about ", "These notes skip over "),
        "closest_a": ("Not a bullseye, but this lands close: ", "Here is the nearest thing I could find: ", "Close, though not quite: "),
        "closest_b": ("Nothing says it outright, but the nearest is: ", "No exact match, though the nearest is: ", "Nothing hits it dead on. The nearest is: "),
        "disagree_lead": ("Your notes may be pulling in different directions here. ", "Heads up, your notes may not agree here. ", "Your notes might be telling two stories here. "),
        "disagree_check": (" It is worth checking which one is current.", " A quick check will tell you which is current.", " Worth a look to see which is current."),
        "each_side": ("Here is what each one says, side by side.", "Let us hear each one out.", "Here is each side of it."),
        "timeline": ("In the order you wrote them, from the start:", "Oldest first, like a story:", "Here they come, oldest first:"),
        "latest_undated": ("Hot off the page: ", "The newest of the bunch: ", "The latest one: "),
        "elsewhere": ("Over in another note", "Somewhere else in your notes", "Tucked in another note"),
        "separately": ("Apart from that", "On a different tack", "Setting that aside"),
        "on_top": ("And on top of that", "And while we are at it", "Plus"),
        "another_note": ("In another note", "Over in a different note", "In a note next door"),
        "both": ("Both, all in one go", "Both, together", "Both at once"),
        "compare_lead": ("Side by side, ", "Putting them next to each other, ", "Lined up together, "),
        "across_found": ("Across the notes found, ", "Taking a wide look at the notes found, ", "Looking over the notes found, "),
        "of_found": ("Of the notes found, ", "Among the notes found, ", "Out of the notes found, "),
        "side_none": ("Nothing found is about this one on its own.", "This one does not stand alone in what I found.", "Nothing here is only about this one."),
    },
    "plain": {
        "notes_have": ("Your notes say: ", "This is in your notes: ", "Your notes say this: "),
        "going_by": ("From your notes", "In your notes", "Your notes say"),
        "open_notes": ("Your notes say: ", "In your notes: ", "It says: "),
        "open_wrote": ("You wrote: ", "You wrote this: ", "This is what you wrote: "),
        "open_put": ("Your notes say: ", "You put it like this: ", "You wrote it like this: "),
        "open_where": ("You noted it here: ", "It is here: ", "This is where: "),
        "open_date": ("The date you noted: ", "The date in your notes: ", "Your date: "),
        "open_figure": ("The number you noted: ", "The number in your notes: ", "Your number: "),
        "nothing": (
            "I did not find that in the notes. Which note is it in, or what other words did you use?",
            "I could not find that in your notes. Can you say it another way?",
            "Nothing in the notes found answers that. Which note is it in?",
        ),
        "nothing_ask": ("Which note is it in?", "Can you say it another way?", "What other word did you use?"),
        "none_found": ("Your notes do not mention ", "I found nothing on ", "Nothing in your notes on "),
        "missing": ("None of these notes mention ", "These notes do not mention ", "Nothing here on "),
        "closest_a": ("The closest is this: ", "This is the closest: ", "Closest match: "),
        "closest_b": ("No note says it. The closest is: ", "Nothing says it. The closest is: ", "No exact match. The closest is: "),
        "disagree_lead": ("Your notes may not agree. ", "Your notes say different things. ", "These notes may differ. "),
        "disagree_check": (" Check which is current.", " Check which one is current.", " Look at which is current."),
        "each_side": ("Here is what each says.", "Each one says this.", "Here is each one."),
        "timeline": ("Oldest first:", "In order, oldest first:", "In the order you wrote them:"),
        "latest_undated": ("The latest: ", "The newest: ", "The last one: "),
        "elsewhere": ("Elsewhere", "In another note", "Somewhere else"),
        "separately": ("Also", "Apart from that", "Besides that"),
        "on_top": ("Also", "Besides that", "And"),
        "another_note": ("In another note", "In a different note", "In one more note"),
        "both": ("Both", "Both together", "Both at once"),
        "compare_lead": ("Side by side, ", "Next to each other, ", "Together, "),
        "across_found": ("Across the notes found, ", "In all the notes found, ", "Over all the notes found, "),
        "of_found": ("Of the notes found, ", "Among the notes found, ", "Of these notes, "),
        "side_none": ("Nothing found is only about this.", "Nothing found is about this by itself.", "Nothing here is only about this."),
    },
}

_TAG = {"playful": "pf", "plain": "pn"}
#: key name -> text, for `composer_phrases.PHRASES`; named `<key>_pf<i>` or `<key>_pn<i>` so a flavoured line never collides.
EXTRA: dict[str, str] = {}
_KEYS: dict[str, dict[str, tuple[str, ...]]] = {flavor: {} for flavor in FLAVORS}
for _flavor, _table in _LINES.items():
    for _key, _texts in _table.items():
        _names = tuple(f"{_key}_{_TAG[_flavor]}{i}" for i in range(1, len(_texts) + 1))
        EXTRA.update(zip(_names, _texts))
        _KEYS[_flavor][_key] = _names


def options(key: str) -> tuple[str, ...]:
    """The flavoured `PHRASES` keys for `key` under the register now set, or () when it has none."""
    return _KEYS.get(REGISTER.get(), {}).get(key, ())


def every(key: str) -> tuple[str, ...]:
    """Every flavoured key for `key` in both flavours (what a turn's earlier opener may have been)."""
    return tuple(name for flavor in FLAVORS for name in _KEYS[flavor].get(key, ()))


def swap(lead: str, name: str, leads, mine):  # noqa: ANN001, ANN201
    """`(leads, mine)` for `_Answer.voiced`: the flavour's own lines for a key it words, the register's for the rest."""
    own = options(name) if lead == name else ()
    return (own, own) if own else (leads, mine)
