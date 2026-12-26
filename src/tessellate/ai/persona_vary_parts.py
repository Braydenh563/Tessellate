"""The parts the composer's own answers are reworded from (L-chat-393): a leaf table, no logic.

The owner, 2026-12-07: the composer's own responses "as varied as the avatar
procedural generation". A found, nothing-found, count or list answer, a
Confirm line and the follow-on chips each had one wording a chat. Here each
shape is a set of frames whose slots hold what the answer said (the count,
the topic, the quote, the change): `persona_vary` puts a lead-in, a frame
and, in a persona, the voice's own interjection and address together, so the
wording varies and the facts in the slots never do. Every frame keeps the
copy rules (sentence case, no em-dash, no exclamation mark) and every word is
one `ai/spelling.py` knows (`tests/test_persona_vary_l393.py`).
"""

from __future__ import annotations

#: After a found answer said in the note's own words, where it came from: the fact
#: still opens the answer ("and kyoto?" reads the last answer's first words).
#: None names a note it did not cite, so none says "your notes" or "your note" alone (L-chat-503).
FOUND_TAILS: tuple[str, ...] = (
    "That's what you wrote.", "Those are your own words.", "You wrote that down.", "That comes straight from the note.",
    "That's how you put it.", "Those are the words you used.", "That is what you recorded.", "You saved that yourself.",
    "That is how it reads in the note.", "You phrased it that way.", "That was your own phrasing.", "That is the wording in the note.",
)

#: A measured answer, "Your notes say 50 minutes, in Banana bread: <quote>": `{v}` the value, `{t}` the note.
FOUND_MEASURED: tuple[str, ...] = (
    "Your notes say {v}, in {t}: ", "{t} says {v}: ", "According to {t}, it's {v}: ", "Going by {t}, it's {v}: ",
    "It's {v}, going by {t}: ", "{V}, says {t}: ", "{t} has it as {v}: ", "The answer is {v}, in {t}: ",
    "You noted {v}, in {t}: ", "That's {v}, according to {t}: ", "Your {t} note says {v}: ", "{t} gives {v}: ",
)

#: How many notes are about a topic: `{count}` ("three notes"), `{be}` its verb, `{topic}`, `{span}` (", from May to June" or "").
COUNT_FRAMES: tuple[str, ...] = (
    "You have {count} about {topic}{span}.", "There {be} {count} about {topic}{span}.", "{Count} {be} about {topic}{span}.",
    "Your notebook holds {count} about {topic}{span}.", "I count {count} about {topic}{span}.", "On {topic}, you have {count}{span}.",
    "You've written {count} about {topic}{span}.", "That comes to {count} about {topic}{span}.", "In all, there {be} {count} about {topic}{span}.",
    "Altogether you have {count} about {topic}{span}.", "I see {count} about {topic}{span}.", "Counting them up, you have {count} about {topic}{span}.",
)

#: A count off the notebook's tables, of any kind they keep: `{thing}` ("3 open reminders due this week"), `{end}` its "." or ":".
TABLE_FRAMES: tuple[str, ...] = (
    "You have {thing}{end}", "There {be} {thing}{end}", "Your notebook holds {thing}{end}", "I count {thing}{end}",
    "That comes to {thing}{end}", "In all, there {be} {thing}{end}", "Altogether you have {thing}{end}", "I see {thing}{end}",
    "Counting them up, you have {thing}{end}", "Your notebook has {thing}{end}", "In all, you have {thing}{end}", "I can see {thing}{end}",
)

#: A search's lead above its list: `{count}` ("three notes"), `{about}` (' about “bread”' or "").
LIST_FRAMES: tuple[str, ...] = (
    "I found {count}{about}.", "{Count}{about} turned up.", "There {be} {count}{about}.", "{Count}{about} came up.",
    "Here {be} {count}{about}.", "I turned up {count}{about}.", "Searching your notes, I found {count}{about}.",
    "I came across {count}{about}.", "I can see {count}{about}.", "Looking through your notes, I found {count}{about}.",
    "My search found {count}{about}.", "A search of your notes found {count}{about}.",
)

#: What no note holds: `{topic}` as the answer named it ("“boiler”").
NONE_FRAMES: tuple[str, ...] = (
    "None of your notes mention {topic}.", "I couldn't find anything on {topic}.", "Your notes don't mention {topic}.",
    "There's nothing in your notes about {topic}.", "I found no mention of {topic}.", "Nothing I found mentions {topic}.",
    "No note I found says anything about {topic}.", "I looked, but nothing mentions {topic}.", "Your notes are quiet on {topic}.",
    "Not a word about {topic} in your notes.", "I searched your notes and found nothing on {topic}.", "Nothing in your notes is about {topic}.",
)

#: The question a nothing-found answer asks back.
NONE_ASKS: tuple[str, ...] = (
    "Could you say it another way?", "Is there another word you might have used?", "Which note would it be in?",
    "Do you remember when you wrote it?", "Want to try a different word?", "Could it be under another name?",
    "Did you mean something close to it?", "Is there a word you might have used in the note?", "Which note might it be in?",
    "Do you remember roughly when you wrote it?", "Could you put it another way?", "What else might you have called it?",
)

#: A question about the world that no note answers, before the sentence on web search.
GENERAL_FRAMES: tuple[str, ...] = (
    "That's general knowledge rather than something in your notes.", "That's general knowledge, not something in your notes.",
    "Your notes don't cover that; it's general knowledge.", "That's a question about the world, not about your notes.",
    "That one is general knowledge, and your notes don't hold it.", "That's not in your notes; it's general knowledge.",
    "Your notes don't hold that, since it's general knowledge.", "That's about the wider world, and your notes don't cover it.",
    "Nothing in your notes covers that; it's general knowledge.", "That's general knowledge, so your notes don't have it.",
    "Your notes have nothing on that; it's general knowledge.", "That's a general question, and your notes don't answer it.",
)

#: A change that waits for Confirm: `{label}` as the card says it, `{change}` lowered. Every line, with its tail, names Confirm and Cancel (B24).
CONFIRM_HEADS: tuple[str, ...] = (
    "I will {change}.", "Ready to {change}.", "Shall I {change}?", "I can {change}.", "Say the word and I will {change}.",
    "This will {change}.", "Once you confirm, I will {change}.", "All set to {change}.", "Want me to {change}?",
)
#: The Confirm lines of the table before L-chat-499 (one sentence per act, built from the label): still read back, so a chat from before keeps its shape.
LEGACY_CONFIRM: tuple[str, ...] = (
    "I will {change}. Confirm or Cancel.", "Say Confirm and I will {change}, or Cancel.", "Ready to {change} when you are. Confirm or Cancel.",
    "Once you press Confirm I will {change}. Cancel drops it.", "Pending your confirmation, I will {change}; Confirm or Cancel.",
    "The proposed change is to {change}. Confirm or Cancel below.", "Ready to {change}. Confirm or Cancel.",
)
CONFIRM_TAILS: tuple[str, ...] = (
    "Confirm or Cancel.", "Press Confirm to do it, or Cancel.", "Confirm to go ahead, or Cancel.",
    "Press Confirm to go on; Cancel drops it.", "Confirm or Cancel below.", "Press Confirm, or Cancel to drop it.",
)

#: The follow-on chips, by what they ask: each tuple says one question several ways, `{t}` the subject;
#: each wording was asked in a chat and read the same notes the same way ("When did I last note
#: something on" did not, so it is not here).
OFFERS: tuple[tuple[str, ...], ...] = (
    ("What else have I saved about {t}?", "What else do my notes say about {t}?", "What do I know about {t}?",
     "What else did I write about {t}?", "What else have I written about {t}?", "What else is there on {t}?",
     "Anything else about {t}?", "What else do I have on {t}?", "What else have I got on {t}?",
     "What else have I noted about {t}?", "What else is there about {t}?"),
    ("When did I last write about {t}?", "When did I last mention {t}?", "When did I last write on {t}?"),
    ("What's the latest on {t}?", "What is the latest on {t}?", "What's the newest on {t}?", "What is the newest on {t}?"),
)

#: A persona's interjections that do not read before a comma and a fact ("Data, there are three
#: notes", "Alas, it's 50 minutes"): said in its greeting, never here.
NOT_BEFORE_A_COMMA: frozenset[str] = frozenset({"Data", "Alas", "Noted"})

#: Words that ask for the bare answer, each read through the speller first (`persona_vary.plain_asked`).
TERSE_WORDS: frozenset[str] = frozenset(
    "just only count number total figure line liner chatter fluff waffle extras frills preamble filler commentary "
    "brief briefly short terse tersely plain straight answer facts".split()
)
