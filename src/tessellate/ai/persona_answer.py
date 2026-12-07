"""A composed answer in the persona's voice, no model (the owner, 2026-12-07).

"Can the composer generate sentences and respond based on personas??" A model
is told the persona's prompt; the composer had only its register, so Coach, a
custom "Tired Wizard" and Atlas gave one answer word for word. Here the voice
`greeting_voice.voice_of` reads from the prompt's traits (L-chat-291) opens the
answer and closes it: the first voice says the opening, the second (a blend
such as snarky and overachieving) the closing. The lines carry no fact and
never quote the prompt, so the notes' sentences between them, and every
citation, are the plain answer's. Atlas, the app's own voice, adds nothing.
"""

from __future__ import annotations

import random

from tessellate.ai.greeting_voice import Voice

#: How each voice opens an answer from the notes. Hand-written per voice; no fact.
OPEN: dict[str, tuple[str, ...]] = {
    "coach": ("Good question, let's look at your notes.", "Here's what your notes have for you.", "Let's get into it."),
    "analyst": ("Here is what the notes show.", "The relevant notes give the following.", "Findings from your notes."),
    "pirate": ("Ahoy, here be what yer notes say.", "Arr, I searched the hold for ye.", "Gather round, matey."),
    "formal": ("Certainly. Your notes record the following.", "If I may, here is what your notes say.", "Very good, here is what I found."),
    "cheerful": ("Ooh, good one, here's what I found.", "Happy to help, here's what your notes say.", "Lovely question, let's see."),
    "dry": ("Fine, here's what your notes say.", "Shocking, but your notes cover this.", "As it happens, you wrote this down."),
    "tired": ("Okay, give me a moment.", "Right, here's what I found, slowly.", "Mm, your notes say this."),
    "dramatic": ("Behold, the notes reveal their secrets.", "Hear now what the notes have to say.", "And lo, the answer emerges."),
    "wizard": ("Ah, let me consult the old scrolls.", "The spellbook falls open at the right page.", "Hmm, the runes say this."),
}

#: How each voice closes it.
CLOSE: dict[str, tuple[str, ...]] = {
    "coach": ("Nice work keeping this in your notes.", "One step at a time, you've got this.", "Keep that momentum going."),
    "analyst": ("That is all the notes record on this.", "No further data in the notes.", "End of findings."),
    "pirate": ("That be the lot, matey.", "Fair winds to ye.", "Back to the ship with ye."),
    "formal": ("I trust that is of use.", "Do let me know if you need more.", "At your service, as always."),
    "cheerful": ("Hope that brightens your day.", "Always fun digging through your notes.", "Happy writing."),
    "dry": ("You wrote it, I just found it.", "Groundbreaking, I know.", "You're welcome, I suppose."),
    "tired": ("That's all I've got in me.", "Time for a nap, I think.", "Wake me if you need more."),
    "dramatic": ("And so the tale is told.", "The curtain falls on this chapter.", "Thus ends our epic search."),
    "wizard": ("Use this wisdom well, apprentice.", "Now, where did I put my staff?", "The scrolls have spoken."),
}


def dressed(text: str, voice: Voice, seed: str, *, lead: bool = True) -> str:
    """`text` with the voice's opening line above it and its closing line under
    it; `lead=False` leaves the first paragraph first (a digest's count or who
    card reads it). A last paragraph that asks ("Want the steps?") stays last.
    `seed` (the question, the turn, the Ask again count) picks the lines."""
    names = [n for n in voice.names if n in OPEN]
    if not names or not text.strip():
        return text
    rng = random.Random(f"{seed}|{'+'.join(names)}")
    opening = rng.choice(OPEN[names[0]])
    closing = rng.choice(CLOSE[names[-1]])
    parts = [p for p in text.strip().split("\n\n") if p.strip()]
    asks = [parts.pop()] if len(parts) > 1 and parts[-1].rstrip().endswith("?") else []
    head = [opening] if lead else []
    return "\n\n".join([*head, *parts, closing, *asks])
