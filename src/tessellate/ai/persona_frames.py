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

#: Twelve ways to name each time of day, each with its own first word, so a
#: greeting pool never says two lines that start alike (L-chat-291's slots).
TIMES: dict[str, str] = {
    "small hours": "Up late|Still awake|Small hours|Night owl hours|Past midnight|Quiet night|Moonlit hours|Deep night|Burning the oil|Late watch|Wide awake|Dark hours",
    "early morning": "Up early|Early start|First light|Dawn already|Bright and early|Sunrise|Before breakfast|Birds are up|Fresh dawn|Crack of dawn|Morning mist|New day",
    "morning": "Good morning|Morning already|Fine morning|Bright morning|Lovely morning|Fresh morning|Mid-morning|Coffee time|Sunny morning|Busy morning|Brisk morning|Another morning",
    "midday": "Good day|Midday|High noon|Noon already|Lunchtime|Halfway there|Midway through|Sun's up high|Lunch break|Afternoon soon|Noonish|Peak of day",
    "afternoon": "Good afternoon|Afternoon|Long afternoon|Lazy afternoon|Teatime|Post-lunch|Golden afternoon|Mid-afternoon|Slow afternoon|Late lunch|Tea and biscuits|Quiet afternoon",
    "evening": "Good evening|Evening|Dusk|Sundown|Twilight|Lamps on|Supper time|Day's end|Cosy evening|Starry evening|Calm evening|Nightfall",
    "late evening": "Late now|Nearly bedtime|Lights low|Winding down|Night falls|Almost midnight|Bedtime soon|Last hour|Day is done|Quiet hours|Pillow time|Star-lit night",
}

#: One greeting shape per time phrase, in order: a voice's twelve lines for a slot.
SLOT_SHAPES = (
    "{T}, {a0}", "{i0}, {t}", "{T}. {M0} is open", "{i1}, {a1}. {T}",
    "{T}, {a2}", "{i2}, {t}", "{T}. {M1} awaits", "{i3}, {a0}. {T}",
    "{T}, {a1}", "{i1}, {t}", "{T}. {M2} is ready", "{i0}, {a2}. {T}",
)

#: Welcomes for any hour, beside a voice's own hand-written ones.
ANY_SHAPES = ("Back again, {a0}", "Nice to see you, {a1}", "{i1}, {a2}", "There you are, {a0}")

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
