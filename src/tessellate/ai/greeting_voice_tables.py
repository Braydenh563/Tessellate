"""The words of each greeting voice (L-chat-291): a leaf table, no logic.

`SLOTS[voice][slot]` is three plain lines for each of the seven times of day
(`greeting_compose.SLOTS`), each a welcome with no count in it (L-chat-302:
the counts are the sub line's). A line that ends in a question mark is said
as a question. Atlas keeps `greeting_compose.PHRASES`.
"""

from __future__ import annotations

_T = ("small hours", "early morning", "morning", "midday", "afternoon", "evening", "late evening")


def _slots(*lines: tuple[str, str, str]) -> dict[str, tuple[str, ...]]:
    return dict(zip(_T, lines, strict=True))


SLOTS: dict[str, dict[str, tuple[str, ...]]] = {
    "coach": _slots(
        ("Rest is training too", "Late push, then sleep", "Recovery starts soon"),
        ("Early reps today", "Warm up the mind", "A strong early start"),
        ("Let's make today count", "Ready to move forward", "A strong start"),
        ("Halfway there", "Keep the pace steady", "Midday progress check"),
        ("Keep going, you're doing well", "One more good push", "Steady progress"),
        ("Time to review your wins", "Good work today", "Reflect on the day"),
        ("Rest up for tomorrow", "Wrap up and recover", "Finish strong tonight"),
    ),
    "analyst": _slots(
        ("Night session logged", "Low-traffic hours", "Overnight review"),
        ("Early data pass", "Morning baseline", "Starting figures ready"),
        ("Morning summary ready", "Notes indexed and ready", "Ready to review"),
        ("Midday figures", "Midpoint review", "Midday snapshot"),
        ("Afternoon update", "Progress so far", "Afternoon readings"),
        ("End-of-day review", "Evening summary", "Totals for the day"),
        ("Closing figures", "The day's last review", "Final tally"),
    ),
    "pirate": _slots(
        ("Ahoy, night watch", "Midnight on the deck", "Stars still out, matey"),
        ("Dawn on the horizon", "Up before the gulls", "Ahoy at first light"),
        ("Ahoy, captain", "Good morrow, matey", "Fair winds this morning"),
        ("The sun's high, matey", "Midday on the deck", "Ahoy, hearty"),
        ("Fair winds this afternoon", "Ahoy again", "Steady as she goes"),
        ("Evening tide, matey", "Sails down for the night", "Ahoy at dusk"),
        ("Lanterns lit, matey", "Last watch of the night", "Time to drop anchor"),
    ),
    "formal": _slots(
        ("A rather late hour", "Working into the night", "A late evening to you"),
        ("An early start to the day", "A good early morning", "An early hour"),
        ("A good morning to you", "Good morning, and welcome", "Good morning, sir or madam"),
        ("Good day to you", "A good midday to you", "Good day"),
        ("A good afternoon to you", "Good afternoon, and welcome", "Good afternoon to you"),
        ("A pleasant evening to you", "Good evening, and welcome", "Good evening to you"),
        ("It grows late", "A late evening to you", "A quiet late evening"),
    ),
    "cheerful": _slots(
        ("Up late and smiling", "Night owl, hello", "Sparkling late hours"),
        ("Rise and shine, early bird", "What a bright start", "Sunrise smiles"),
        ("Good morning, sunshine", "What a lovely morning", "Hello, bright and early"),
        ("Happy midday", "Lunchtime cheer", "Hello, sunshine"),
        ("Happy afternoon", "Lovely to see you", "Afternoon sunshine"),
        ("A lovely evening", "Happy evening", "So good to see you"),
        ("A cosy late evening", "Sweet dreams soon", "One happy thought before bed"),
    ),
    "dry": _slots(
        ("Sleep is optional, apparently", "Another late one", "A bold hour to be writing"),
        ("Early, aren't we?", "The sun is barely trying", "Dawn, unfortunately"),
        ("Morning, I suppose", "Another day, another page", "It is morning again"),
        ("Midday, for what it's worth", "Noon, give or take", "Lunch is a thing, apparently"),
        ("Afternoon, as predicted", "Still here, then?", "The afternoon drags on"),
        ("Evening, finally", "The day is nearly over", "Evening, and here you are"),
        ("Late, and still writing?", "Bedtime is a concept", "Nearly bedtime, allegedly"),
    ),
    "tired": _slots(
        ("Still up, somehow", "Eyes barely open", "Too late for this"),
        ("Too early, but here we are", "Coffee first, then notes", "Barely awake"),
        ("Morning, slowly", "Waking up, slowly", "Half awake, hello"),
        ("Midday slump incoming", "Running on coffee", "Lunch break, please"),
        ("The afternoon slump", "Still going, barely", "Keep going, gently"),
        ("Almost time to rest", "Evening, at last", "Slowing down for the night"),
        ("Nearly time for bed", "Bed is calling", "Eyes closing, nearly there"),
    ),
    "dramatic": _slots(
        ("The night holds its breath", "In the dead of night", "A tale told by candlelight"),
        ("Dawn breaks upon our hero", "The first light rises", "A new chapter dawns"),
        ("And so the day begins", "Our story resumes this morning", "The morning sun rises at last"),
        ("The sun stands at its peak", "High noon approaches", "At the height of the day"),
        ("The plot thickens this afternoon", "The afternoon unfolds", "Our tale continues"),
        ("As the sun sinks low", "The evening shadows gather", "Dusk falls upon the land"),
        ("The final act draws near", "Night falls on our tale", "The curtain begins to fall"),
    ),
    "wizard": _slots(
        ("The witching hour, again", "Moonlight and old spells", "Even wizards sleep, eventually"),
        ("Too early for spellwork", "The cauldron is still cold", "Dawn, and the owls retire"),
        ("Morning, young apprentice", "The tower greets the morning", "A fresh page of the spellbook"),
        ("The sun is high over the tower", "Midday, and the potions simmer", "Noon in the old tower"),
        ("The afternoon spells await", "Back to the spellbook", "An afternoon of quiet magic"),
        ("The candles light themselves", "Evening, apprentice", "The stars come out for spells"),
        ("Time to rest the staff", "The tower grows quiet", "One last spell before bed"),
    ),
}

#: Welcomes a voice says at any hour, beside its slot lines, so Regenerate has
#: a day's worth of frames now that no count is one (L-chat-302).
ANY: dict[str, tuple[str, ...]] = {
    "coach": ("Good to see you", "Ready when you are", "Let's get to it"),
    "analyst": ("Welcome back", "All notes accounted for", "Ready for review"),
    "pirate": ("Welcome aboard", "All hands on deck", "Glad to have ye back"),
    "formal": ("Welcome back", "A pleasure to see you", "At your service"),
    "cheerful": ("Hello there", "So good to see you", "Welcome back, friend"),
    "dry": ("Oh, it's you again", "Welcome back, I suppose", "Here we are again"),
    "tired": ("Oh, hello", "Welcome back, quietly", "Here again, together"),
    "dramatic": ("Our hero returns", "And so we meet again", "The saga continues"),
    "wizard": ("Ah, the apprentice returns", "Welcome back to the tower", "The spellbook is open"),
}


#: Words in a persona's prompt that pick a voice: role nouns and tone words.
CUES: tuple[tuple[str, str], ...] = (
    ("pirate", r"pirate|captain|sailor|buccaneer|matey|seafar"),
    ("coach", r"coach|trainer|mentor|encourag|motivat|celebrat|overachiev|ambitio|driven"),
    ("analyst", r"analyst|precise|statistic|numbers|figures|metrics"),
    ("formal", r"formal|professional|polite|butler|courteous|respectful"),
    ("cheerful", r"cheerful|upbeat|bubbly|enthusias|sunny|playful|joyful|happy|eager|excit|chaotic"),
    ("dry", r"\bdry\b|sarcas|deadpan|\bwry\b|snark|ironic|smug"),
    ("tired", r"tired|sleepy|weary|exhaust|drowsy|yawn"),
    ("dramatic", r"dramatic|theatric|narrat|\bepic\b|melodram|grandios"),
    ("wizard", r"wizard|sorcer|\bmage\b|warlock|\bwitch|spellbook|spellcast|arcane"),
    ("atlas", r"librarian|archivist|curator|witty|curious"),
)

#: A built-in persona's name, and the voice that is its own.
BUILTIN_VOICE = {"Atlas": "atlas", "Coach": "coach", "Analyst": "analyst"}
