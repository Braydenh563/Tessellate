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
Regenerate rotates through the day's hellos: one `rotate` step, one new line.
"""

from __future__ import annotations

import hashlib
import random
import re
from dataclasses import dataclass
from datetime import datetime

from tessellate.ai import address
from tessellate.ai import greeting_compose as gc
from tessellate.ai import greeting_empty
from tessellate.ai import greeting_voice_tables as tables
from tessellate.ai import persona_voices as pv
from tessellate.ai import persona_words
from tessellate.core.lazyre import kept_rx

NAME_PLACEHOLDER = "{name}"
#: A custom persona's own name stands in one sentence ("This is Pirate, and you are welcome here"; any name, plural or not, reads right): plain words only.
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
        #: No cue in the prompt or the name: plain Atlas voice, the name only in the title (L-chat-770).
        names, who = ("atlas",), ""
    mark = hashlib.sha256(f"{own}|{prompt}".encode()).hexdigest()[:12]
    return Voice(names=names, who=who, names_you=NAME_PLACEHOLDER in prompt, mark=mark)


def _cued(text: str, builtin: bool) -> tuple[str, ...]:
    """The voices the words of `text` name: the two strongest cues, else a tone axis."""
    hits = [(len(kept_rx(rx).findall(text)), -i, name) for i, (name, rx) in enumerate(tables.CUES)]
    names = tuple(h[2] for h in sorted(hits, reverse=True)[:2] if h[0] > 0)
    if len(names) == 1 and names[0] in pv.ROLES and not builtin:
        #: One role and a tone word ("a strict drill sergeant", "a warm
        #: grandmother"): the role speaks in that mood.
        names += pv.tone(text)[:1]
    return names or pv.tone(text) or pv.lean_tone(text)


def _marked(line: str) -> tuple[str, str]:
    """A whole sentence as (phrase, mark): the banner adds the name between the two."""
    return (line[:-1], "?") if line.endswith("?") else (line.removesuffix("."), ".")


def _empty_lines(voice: Voice, facts: gc.NotebookFacts) -> list[tuple[str, str]]:
    """An empty notebook is a fact every voice carries in its own words (L-chat-792), not a full notebook's lines."""
    if facts.total or "atlas" in voice.names:
        return []
    return list(dict.fromkeys(_marked(line) for name in voice.names for line in greeting_empty.EMPTY.get(name, ())))


def _pool(voice: Voice, slot: str, facts: gc.NotebookFacts, now: datetime) -> list[tuple[str, str]]:
    """The hellos this voice can say now, each a whole sentence as (phrase, mark).
    The notebook's own news is not here: it is `greeting_fact`'s one named fact."""
    if (empty := _empty_lines(voice, facts)):
        return empty
    plain: list[tuple[str, str]] = []
    for name in voice.names:
        if name == "atlas":
            plain += [(p, ".") for p in gc.PHRASES[slot] if gc.NEEDS.get(p, lambda _f: True)(facts)]
            if slot in gc.WEEKDAY_SLOTS.get(now.weekday(), set()):
                plain += [(p, ".") for p in gc.WEEKDAY_PHRASES[now.weekday()]]
        else:
            plain += [_marked(p) for p in (*tables.SLOTS[name][slot], *tables.ANY.get(name, ()))]
    if voice.who:
        plain.append((f"This is {voice.who}, and you are welcome here", "."))
    if voice.names_you:
        #: A prompt that asks for the name gets lines the name can end with one comma (L-chat-766).
        plain = [(p, m) for p, m in plain if address.one_comma_fits(p)] or plain
    return list(dict.fromkeys(plain))


def compose(now: datetime, facts: gc.NotebookFacts, voice: Voice, rotate: int = 0, due: bool = False) -> tuple[str, str]:
    """A hello (no name, no final mark) and its mark, in this voice.

    A plain hello by the clock; what is true of the notebook is said next to it
    by `greeting_fact` (L-chat-954). The day's hellos are put in a fixed order
    for the date, the hour and the voice, and `rotate` steps along it:
    consecutive Regenerates never repeat a line. `due`: the line under it names
    something due or overdue, so "All is calm" is not said over it."""
    slot = gc.slot_for(now.hour)
    pool = _pool(voice, slot, facts, now)
    plain = [line for line in pool if not (due and line[0].startswith("All is "))] or pool
    persona = "atlas" not in voice.names
    rng = random.Random(f"{now.date().isoformat()}|{now.hour}|{'+'.join(voice.names)}{'|' + voice.mark if persona else ''}")
    rng.shuffle(plain)
    return plain[rotate % len(plain)]
