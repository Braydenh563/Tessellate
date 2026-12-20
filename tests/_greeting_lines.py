"""Every greeting line the banner can produce, enumerated (L-chat-766, 767, 929, 954): lints run over all of them, not a sample."""

from __future__ import annotations

from tessellate.ai import address, greeting_compose as gc
from tessellate.ai import greeting_voice_tables as tables

NAME = "Brayden"


def all_lines() -> list[tuple[str, str, str]]:
    """(voice, slot, whole line with its final mark) for every voice, slot and the any-hour lines."""
    out: set[tuple[str, str, str]] = set()
    for voice, slots in tables.SLOTS.items():
        out |= {(voice, slot, line) for slot, lines in slots.items() for line in lines}
        out |= {(voice, "any", line) for line in tables.ANY[voice]}
    for slot, phrases in gc.PHRASES.items():
        out |= {("atlas", slot, f"{p}.") for p in phrases}
    for phrases in gc.WEEKDAY_PHRASES.values():
        out |= {("atlas", "weekday", f"{p}.") for p in phrases}
    out |= {("atlas", "empty", f"{p}{m}") for p, m in gc._context_phrases(gc.NotebookFacts(), "morning")}
    return sorted(out)


def shown(voice: str, line: str, *, names_you: bool = False) -> str:
    """The banner text for one line once the server has decided on the name, in the worst case the name is taken."""
    mark = "?" if line.endswith("?") else "."
    phrase = line[:-1]
    persona = voice != "atlas"
    append = names_you or (not persona) or address.reads_with_name(phrase) or address.addressed(phrase)
    if (mark == "?" and not names_you) or not address.one_comma_fits(phrase):
        append = False
    out, take = address.one_address(phrase, NAME, append)
    return out + (f", {NAME}" if take else "") + mark
