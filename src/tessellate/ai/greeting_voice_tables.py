"""The words of each greeting voice (L-chat-291): a leaf table, no logic.

`SLOTS[voice][slot]` is a voice's plain lines for each of the seven times of
day (`greeting_compose.SLOTS`), each a welcome with no count in it (L-chat-302:
the counts are the sub line's): whole sentences only (L-chat-765): a voice's
hand-written ones (`greeting_hand`), then one sentence template per slot filled
with the voice's own addresses. Never a product of parts. A line that ends in a question mark is said as a question. Atlas
keeps `greeting_compose.PHRASES`.
"""

from __future__ import annotations

from tessellate.ai import greeting_hand as gh
from tessellate.ai import persona_voices as pv

_T = gh._T


def _addresses(name: str) -> tuple[str, ...]:
    """A voice's own ways to address you, fit after a comma: never "you" alone, never "the court"."""
    record = pv._record(name)
    return tuple(a for a in pv._split(record["a"]) if a.lower() != "you" and not a.lower().startswith("the "))


def _fill(templates: tuple[str, ...], name: str, turn: int = 0) -> tuple[str, ...]:
    """Each template once, with the voice's addresses taken in turn (a template said
    with every address would be one line six times over)."""
    addresses = _addresses(name)
    return tuple(t.format(a=addresses[(i + turn) % len(addresses)]) for i, t in enumerate(templates)) if addresses else ()


def _slot(name: str, slot: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys((*gh.HAND_SLOTS.get(name, {}).get(slot, ()), *_fill(gh.SLOT_TEMPLATES[slot], name, _T.index(slot)))))


def _any(name: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys((*gh.HAND_ANY.get(name, ()), *gh.ROLE_HELLO.get(name, ()), *_fill(gh.ANY_TEMPLATES, name))))


#: Every voice's lines for each time of day: its hand-written ones, then its composed ones.
SLOTS: dict[str, dict[str, tuple[str, ...]]] = {name: {slot: _slot(name, slot) for slot in _T} for name in pv.NAMES}

#: Every voice's welcomes for any hour.
ANY: dict[str, tuple[str, ...]] = {name: _any(name) for name in pv.NAMES}

#: Words in a persona's prompt, or its name, that pick a voice: role nouns
#: (and a task a role does: "help me study" is a teacher's), famous names of a
#: kind (Gandalf is a wizard, Hal a robot), a few words in other languages and
#: emoji, then tone words. Roles come first, so a role wins a tie with a tone.
CUES: tuple[tuple[str, str], ...] = (
    ("pirate", r"pirate|captain|sailor|buccaneer|matey|seafar|\bpirata|piraat|☠"),
    ("wizard", r"wizard|sorcer|\bmage\b|warlock|\bwitch|spellbook|spellcast|arcane|merlin|gandalf|dumbledore|magician|\bmago\b|magicien|zauberer|\U0001F9D9"),
    ("coach", r"coach|trainer|mentor|encourag|motivat|celebrat|overachiev|ambitio|driven|workout|fitness|\bgym\b|exercis"),
    ("analyst", r"analyst|precise|statistic|numbers|figures|metrics|budget|spreadsheet|accounting|financ"),
    *((n, r["cue"]) for n, r in pv.ROLES.items() if r.get("cue")),
    ("formal", r"formal|professional|polite|courteous|respectful"),
    ("cheerful", r"cheerful|upbeat|bubbly|enthusias|sunny|playful|joyful|happy|eager|excit|chaotic"),
    ("dry", r"\bdry\b|sarcas|deadpan|\bwry\b|snark|ironic|smug"),
    ("tired", r"tired|sleepy|weary|exhaust|drowsy|yawn"),
    ("dramatic", r"dramatic|theatric|narrat|\bepic\b|melodram|grandios"),
    *((n, m["cue"]) for n, m in pv.MOODS.items() if m.get("cue")),
    ("atlas", r"librarian|archivist|curator|witty|curious"),
)

#: A built-in persona's name (and the old name of Atlas), and the voice that is its own.
BUILTIN_VOICE = {"Atlas": "atlas", "Coach": "coach", "Analyst": "analyst", "Librarian": "atlas"}
