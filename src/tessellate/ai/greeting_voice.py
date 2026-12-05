"""Persona greetings with no model (L-chat-291, the owner 2026-12-05).

The banner's persona (Settings, Personas) used to reach only a model's prompt;
with none running everyone got Atlas's lines. Here the persona's own prompt
text picks the voice, not its name: role nouns (pirate captain, coach) and tone
words (cheerful, dry, formal, tired) in the text each pick a table of lines
(`greeting_voice_tables`), the two strongest blend, and a prompt with no cue
takes the built-in persona it is nearest to. The lines are the table's own;
the prompt is never quoted. `{name}` in a prompt asks to be greeted by name.
Regenerate rotates through the day's frames: one `rotate` step, one new line.
"""

from __future__ import annotations

import random
import re
from dataclasses import dataclass
from datetime import datetime

from tessellate.ai import greeting_compose as gc
from tessellate.ai import greeting_voice_tables as tables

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


def _nearest_builtin(prompt: str) -> str:
    """The built-in persona whose prompt shares most words with this one; Atlas on a tie."""
    from tessellate.ai import librarian

    mine = set(_WORDS.findall(prompt.lower()))
    best, best_score = "atlas", 0.0
    for persona in librarian.BUILTIN_PERSONAS:
        theirs = set(_WORDS.findall(str(persona["prompt"]).lower()))
        score = len(mine & theirs) / (len(mine | theirs) or 1)
        if score > best_score:
            best, best_score = tables.BUILTIN_VOICE.get(str(persona["name"]), "atlas"), score
    return best


def voice_of(prompt: str | None, persona: str = "") -> Voice:
    """The voice a persona's prompt asks for; Atlas when personas are off (no prompt)."""
    if not prompt:
        return Voice()
    text = prompt.lower()
    hits = [(len(re.findall(rx, text)), -i, name) for i, (name, rx) in enumerate(tables.CUES)]
    ranked = [h for h in sorted(hits, reverse=True) if h[0] > 0]
    names = tuple(h[2] for h in ranked[:2]) or (_nearest_builtin(prompt),)
    own = persona.strip()
    who = own if own not in tables.BUILTIN_VOICE and own != "Librarian" and _OWN_NAME.fullmatch(own) else ""
    return Voice(names=names, who=who, names_you=NAME_PLACEHOLDER in prompt)


def _plural(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def _marked(line: str) -> tuple[str, str]:
    return (line[:-1], "?") if line.endswith("?") else (line, ".")


def _facts_say(voice: str, facts: gc.NotebookFacts) -> list[tuple[str, str]]:
    have = {"due": facts.due, "goals": facts.goals_open, "today": facts.today, "streak": facts.streak if facts.streak >= 2 else 0}
    fill = {"due_n": _plural(facts.due, "reminder"), "goals_n": _plural(facts.goals_open, "goal"),
            "today_n": _plural(facts.today, "note"), "streak": facts.streak,
            "due": facts.due, "goals": facts.goals_open, "today": facts.today}
    return [(text.format(**fill), mark) for need, text, mark in tables.FACTS.get(voice, ()) if have.get(need, 0) > 0]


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
            plain += [_marked(p) for p in tables.SLOTS[name][slot]]
        context += _facts_say(name, facts)
    if voice.who:
        plain.append((f"{voice.who} here", "."))
    return list(dict.fromkeys(plain)), list(dict.fromkeys(context))


def compose(now: datetime, facts: gc.NotebookFacts, voice: Voice, rotate: int = 0) -> tuple[str, str]:
    """A greeting phrase (no name, no final mark) and its mark, in this voice.

    The day's frames are put in a fixed order for the date, the hour and the
    voice, the notebook's own and the time of day's alternating, and `rotate`
    steps along it: consecutive Regenerates never repeat a line."""
    slot = gc.slot_for(now.hour)
    plain, context = _pools(voice, slot, facts, now)
    rng = random.Random(f"{now.date().isoformat()}|{now.hour}|{'+'.join(voice.names)}")
    rng.shuffle(plain)
    rng.shuffle(context)
    order: list[tuple[str, str]] = []
    first, second = (context, plain) if rng.random() < 0.5 else (plain, context)
    for i in range(max(len(first), len(second))):
        order += first[i:i + 1] + second[i:i + 1]
    return order[rotate % len(order)]
