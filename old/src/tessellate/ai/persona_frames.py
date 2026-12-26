"""The shapes every persona voice is composed in (the owner, 2026-12-07: "lots of variety").

A leaf table, no logic. A role (`persona_roles*`) or a mood (`persona_moods*`)
gives its parts: one-word interjections `i`, ways to address you `a`, its own
places and things `m`, what it did to find the answer `c`, and sign-offs `b`.
The templates here put those parts into lines of different shapes, so every
voice has a deep pool: `{i0}` is the first interjection, `{M1}` the second
image with a capital, `{T}` and `{t}` the time of day's phrase. Lines carry no
fact, never quote a prompt, and keep the copy rules (no em-dash, no
exclamation mark, sentence case).
"""

from __future__ import annotations

#: How a role opens an answer when no mood colours it.
OPEN_SHAPES = (
    "{i0}, {a0}, here is what you wrote.", "I {c0}, and found this.", "{M0} has the answer.",
    "{i1}, it was in your notes all along.", "Straight from {m1}, {a1}.", "Here is what {m2} holds.",
    "{i2}, I {c1} for you.", "Listen, {a2}, your notes have it.", "I {c2}. This is it.",
    "{i3}, look what turned up.", "Off to {m3} for this one.", "One glance at {m0} first.",
    "So, {a1}, you asked. Here it is.", "After I {c3}, this came up.",
    "Your answer, fresh from {m2}.", "Let me see, {a2}. Ah, here.",
)

#: How a role closes it.
CLOSE_SHAPES = (
    "{B0}, {a0}.", "That is all {m0} holds.", "{B1}.", "Off I go, back to {m1}.",
    "Until next time, {a1}.", "{i0}, that settles it.", "Nothing more in {m2}, {a2}.",
    "{B2}, and well done.", "I {c0}. Rest easy.", "Done and dusted, {a0}.", "{B3}.",
    "You know where to find me.", "{i1}, and that is that.", "Call on me again, {a1}.",
    "That's the lot from {m3}.", "Good, {a2}. We are done here.",
)

#: Tone words that pick a mood when no role or tone cue does, by axis: a
#: persona that is "gentle", "strict" or "melancholy" still gets lines in its
#: tone. Each axis is (plus mood, minus mood, plus words, minus words).
AXES: tuple[tuple[str, str, str, str], ...] = (
    ("warm", "stern",
     r"\bwarm|\bkind\b|kindly|kindness|gentle|caring|loving|\bsweet|tender|nurtur|compassion|supportive|affection|empath|friendly|heartfelt|\bcos[yz]|motherly|fatherly",
     r"\bstern|strict|\bharsh|\bblunt|\bcold\b|severe|demanding|no-nonsense|brusque|gruff|\bcurt\b|\btough|exacting|uncompromising|ruthless|intimidat|brutal|\bmean\b|\brude\b|savage"),
    ("cheerful", "calm",
     r"energetic|lively|\bhyper|peppy|perky|vivacious|spirited|bouncy|zany|\bloud|animated|exuberant|\bwild\b|caffeinated|high-energy",
     r"\bcalm|quiet|sooth|relax|mellow|peaceful|laid-back|patient|unhurried|\bslow\b|placid|composed|\bchill\b|easygoing|\bsoft\b"),
    ("formal", "playful",
     r"\bproper|dignified|refined|elegant|\bposh|eloquent|stately|aristocrat|sophisticat|genteel|well-mannered|old-fashioned|victorian",
     r"casual|informal|slang|\bbuddy|\bbro\b|\bmate\b|down-to-earth|colloquial|conversational|chatty|folksy"),
    ("playful", "stern",
     r"funny|silly|goofy|humou?r|\bjok|cheeky|mischiev|quirky|whimsic|banter|teas(e|ing)|light-?hearted|irreverent|absurd|wacky",
     r"serious|solemn|\bgrave\b|earnest|\bsober\b|humou?rless|matter-of-fact|businesslike"),
    ("gloomy", "cheerful",
     r"gloom|melanchol|\bsad\b|morose|pessimis|brooding|\bdark\b|\bgrim\b|\bemo\b|\bgoth|cynic|depress|\bdoom|bleak|\bdour\b|mournful|world-weary|nihilis|moody",
     r"optimis|hopeful|positive|\bbright\b|radiant|sunshine|cheery"),
)
