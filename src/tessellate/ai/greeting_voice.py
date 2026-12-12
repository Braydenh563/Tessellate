"""Persona greetings with no model (L-chat-291, the owner 2026-12-05).

The banner's persona (Settings, Personas) used to reach only a model's prompt;
with none running everyone got Atlas's lines. Here the persona's own prompt
text and a custom persona's name pick the voice: role nouns (pirate captain,
chef, Gandalf) and tone words (cheerful, dry, formal, tired) each pick a table
of lines (`greeting_voice_tables`, `persona_voices`), the two strongest blend,
one role takes the mood of a tone word beside it, a prompt with no cue takes
a tone axis (gentle, strict) or the built-in persona it plainly echoes, and
anything else a stable voice hashed from it (the owner, 2026-12-07: "some
personas may be names or things that dont have a clear meaning"). The lines are the table's own;
every one is a welcome: the day's counts sit in the sub line under it, never
in the headline (the owner 2026-12-06, "that is not a welcome message", L-chat-302);
the prompt is never quoted. `{name}` in a prompt asks to be greeted by name.
Regenerate rotates through the day's frames: one `rotate` step, one new line.
"""

from __future__ import annotations

import hashlib
import random
import re
from dataclasses import dataclass
from datetime import datetime

from tessellate.ai import greeting_compose as gc
from tessellate.ai import greeting_voice_tables as tables
from tessellate.ai import persona_voices as pv
from tessellate.ai import persona_words

NAME_PLACEHOLDER = "{name}"
#: A custom persona's own name stands in one frame ("Pirate here"): plain words only.
_OWN_NAME = re.compile(r"[A-Za-z][A-Za-z' -]{0,18}[A-Za-z]")
_WORDS = re.compile(r"[a-z]{3,}")


@dataclass(frozen=True)
class Voice:
    names: tuple[str, ...] = ("atlas",)
    #: A custom persona's own name, for the "<name> here" frame; "" for a built-in.
    who: str = ""
    #: The prompt wrote `{name}`: the greeting takes the person's name.
    names_you: bool = False
    #: A short hash of the persona's name and prompt: seeds the order its
    #: lines come in, so two personas in one voice rarely start alike.
    mark: str = ""


#: Words every prompt says, so sharing them says nothing about which built-in
#: a prompt is like ("You are ... your notes" matched the Analyst, 2026-12-07).
_STOP = frozenset(
    "you are the and your with who whom this that these those from for what when how each every notes note "
    "user users answer answers about into like them they their its not but all any one also just very can will "
    "should would say says always never keep make help know well has have had was were been being our out "
    "per than then there here use using who's you're don".split()
)
#: Pet-like and cute names: a warm or playful voice in a gentle role.
_CUTE = re.compile(
    r"\b(?:fluffy|mittens|biscuit|cookie|muffin|cupcake|bean|buttons?|snuggles|pudding|peanut|pickles?|sprout|bunny|"
    r"teddy|honey|sugar|pumpkin|bubbles|daisy|poppy|pip|noodle|nugget|fuzzy|pebble|maple|mochi|boo|sweetpea|"
    r"waffles?|ziggy|dumpling|marshmallow|sunny|cuddles|ollie|coco|lulu|kiki|bubba)\b"
)
_GENTLE = ("cat", "fairy", "grandparent", "parent", "chef", "farmer", "bard", "poet", "monk", "surfer", "hippie", "teacher")
_MOODS_CUTE = ("warm", "playful")


def _nearest_builtin(prompt: str) -> str | None:
    """The built-in persona whose prompt this one plainly echoes (two or more
    of its own words, a third of this prompt's), or None."""
    from tessellate.ai import librarian

    mine = set(_WORDS.findall(prompt.lower())) - _STOP
    best, best_score = None, 0.0
    for persona in librarian.BUILTIN_PERSONAS:
        theirs = set(_WORDS.findall(str(persona["prompt"]).lower())) - _STOP
        shared = len(mine & theirs)
        score = shared / (len(mine) or 1)
        if shared >= 2 and score >= 0.34 and score > best_score:
            best, best_score = tables.BUILTIN_VOICE.get(str(persona["name"]), "atlas"), score
    return best


def _hashed(key: str, roles: tuple[str, ...], moods: tuple[str, ...], plain: bool) -> tuple[str, ...]:
    """A stable voice for a persona with no word to read (a name such as "Bob"
    or "Zyx"): its name and prompt hashed to a role and, mostly, a mood, so
    the same persona always sounds the same and two personas rarely alike."""
    n = int.from_bytes(hashlib.sha256(key.encode("utf-8")).digest()[:8], "big")
    role, n = roles[n % len(roles)], n // len(roles)
    pick = n % (len(moods) + plain)
    return (role, moods[pick]) if pick < len(moods) else (role,)


def voice_of(prompt: str | None, persona: str = "") -> Voice:
    """The voice a persona's prompt asks for; Atlas when personas are off (no prompt)."""
    if not prompt:
        return Voice()
    own = persona.strip()
    builtin = tables.BUILTIN_VOICE.get(own)
    who = own if not builtin and _OWN_NAME.fullmatch(own) else ""
    #: A custom persona's name is a trait too: "Tired Wizard" over "You are a
    #: tired old man who has seen it all" is a wizard, "Captain Bob" a pirate
    #: and "Gandalf" a wizard (the owner, 2026-12-07).
    #: Typed as people type ("a frendly coahc", "h4ppy"): each word is read
    #: as the word it was meant to be first (`persona_words`).
    text = f"{persona_words.read(prompt)} {'' if builtin else persona_words.read(own, speller=False)}"
    names = _cued(text, bool(builtin)) or ((builtin,) if builtin else ())
    if not names and (near := _nearest_builtin(prompt)):
        names = (near,)
    if not names:
        names = _unread(own, prompt)
    mark = hashlib.sha256(f"{own}|{prompt}".encode()).hexdigest()[:12]
    return Voice(names=names, who=who, names_you=NAME_PLACEHOLDER in prompt, mark=mark)


def _cued(text: str, builtin: bool) -> tuple[str, ...]:
    """The voices the words of `text` name: the two strongest cues, else a tone axis."""
    hits = [(len(re.findall(rx, text)), -i, name) for i, (name, rx) in enumerate(tables.CUES)]
    names = tuple(h[2] for h in sorted(hits, reverse=True)[:2] if h[0] > 0)
    if len(names) == 1 and names[0] in pv.ROLES and not builtin:
        #: One role and a tone word ("a strict drill sergeant", "a warm
        #: grandmother"): the role speaks in that mood.
        names += pv.tone(text)[:1]
    return names or pv.tone(text) or pv.lean_tone(text)


def _unread(own: str, prompt: str) -> tuple[str, ...]:
    """No word to read: never one plain voice for every such persona (the
    owner, 2026-12-07, "some personas may be names or things that dont have a
    clear meaning"), but a stable one hashed from it."""
    cute = _CUTE.search(own.lower())
    roles = _GENTLE if cute else tuple(n for n in pv.ROLES if n not in tables.BUILTIN_VOICE.values())
    return _hashed(f"{own}|{prompt}".lower(), roles, _MOODS_CUTE if cute else tuple(pv.MOODS), plain=not cute)


def _marked(line: str) -> tuple[str, str]:
    return (line[:-1], "?") if line.endswith("?") else (line, ".")


def _pools(voice: Voice, slot: str, facts: gc.NotebookFacts, now: datetime) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    plain: list[tuple[str, str]] = []
    context: list[tuple[str, str]] = []
    for name in voice.names:
        if name == "atlas":
            plain += [(p, ".") for p in gc.PHRASES[slot] if gc._NEEDS.get(p, lambda _f: True)(facts)]
            if slot in gc._WEEKDAY_SLOTS.get(now.weekday(), set()):
                plain += [(p, ".") for p in gc.WEEKDAY_PHRASES[now.weekday()]]
            context += gc._context_phrases(facts, slot)
        else:
            plain += [_marked(p) for p in (*tables.SLOTS[name][slot], *tables.ANY.get(name, ()))]
    if voice.who:
        plain.append((f"{voice.who} here", "."))
    return list(dict.fromkeys(plain)), list(dict.fromkeys(context))


def _with_built(hand: list[tuple[str, str]], voice: Voice, slot: str, rng: random.Random) -> list[tuple[str, str]]:
    """A persona's hand lines, each followed by two welcomes built from its
    parts (`persona_build.greetings`, the owner 2026-12-07: "personas should
    also be obvious on dashboard greetings"), from a start the day draws."""
    from tessellate.ai import persona_build

    made = list(persona_build.greetings(voice.names, slot))
    rng.shuffle(made)
    order = list(dict.fromkeys(line for j, first in enumerate(hand) for line in (first, *((m, ".") for m in made[2 * j:2 * j + 2]))))
    start = rng.randrange(len(order)) if order else 0
    return order[start:] + order[:start]


def compose(now: datetime, facts: gc.NotebookFacts, voice: Voice, rotate: int = 0) -> tuple[str, str]:
    """A greeting phrase (no name, no final mark) and its mark, in this voice.

    The day's frames are put in a fixed order for the date, the hour and the
    voice, the notebook's own and the time of day's alternating, and `rotate`
    steps along it: consecutive Regenerates never repeat a line."""
    slot = gc.slot_for(now.hour)
    plain, context = _pools(voice, slot, facts, now)
    persona = "atlas" not in voice.names
    rng = random.Random(f"{now.date().isoformat()}|{now.hour}|{'+'.join(voice.names)}{'|' + voice.mark if persona else ''}")
    rng.shuffle(plain)
    rng.shuffle(context)
    if persona:
        plain = _with_built(plain, voice, slot, rng)
    order: list[tuple[str, str]] = []
    first, second = (context, plain) if rng.random() < 0.5 else (plain, context)
    for i in range(max(len(first), len(second))):
        order += first[i:i + 1] + second[i:i + 1]
    return order[rotate % len(order)]
