"""The words of each greeting voice (L-chat-291): a leaf table, no logic.

`SLOTS[voice][slot]` is three plain lines for each of the seven times of day
(`greeting_compose.SLOTS`); `FACTS[voice]` are frames that say something true
about the day. A frame is (need, template, mark): the need names the number
that must be above zero (`due`, `goals`, `today`, `streak`) and the template
fills `{due_n}`, `{goals_n}`, `{today_n}` ("2 reminders"), their bare numbers `{due}`, `{goals}`, `{today}`, or `{streak}`. No
verb agrees with a number, so one and many read alike. A line that ends in a
question mark is said as a question. Atlas keeps `greeting_compose.PHRASES`.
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
}

#: (need, template, mark) per voice. Atlas's frames sit beside its own
#: `greeting_compose` ones; every other voice speaks the day's facts in its own words.
FACTS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "atlas": (
        ("due", "{due_n} due today", "."),
        ("goals", "{goals_n} still in progress", "."),
    ),
    "coach": (
        ("due", "{due_n} to tackle today", "."),
        ("goals", "{goals_n} within reach", "."),
        ("today", "{today_n} written today, nice work", "."),
        ("streak", "Day {streak} of your streak, keep going", "."),
    ),
    "analyst": (
        ("due", "Due today: {due_n}", "."),
        ("goals", "Open goals: {goals}", "."),
        ("today", "Logged today: {today_n}", "."),
        ("streak", "Streak at {streak} days", "."),
    ),
    "pirate": (
        ("due", "{due_n} due before sundown", "."),
        ("goals", "{goals_n} still on the chart", "."),
        ("today", "{today_n} in the log today", "."),
        ("streak", "Day {streak} of the voyage", "."),
    ),
    "formal": (
        ("due", "Due today: {due_n}", "."),
        ("goals", "Open goals: {goals}", "."),
        ("today", "Recorded today: {today_n}", "."),
        ("streak", "Your streak stands at {streak} days", "."),
    ),
    "cheerful": (
        ("due", "Due today: {due_n}, you've got this", "."),
        ("goals", "{goals_n} to cheer on", "."),
        ("today", "{today_n} today, lovely", "."),
        ("streak", "Day {streak} of your streak, hooray", "."),
    ),
    "dry": (
        ("due", "Due today: {due_n}, naturally", "."),
        ("goals", "{goals_n} open, no pressure", "."),
        ("today", "{today_n} today, how industrious", "."),
        ("streak", "Day {streak}, still going", "?"),
    ),
    "tired": (
        ("due", "Due today: {due_n}, somehow", "."),
        ("goals", "{goals_n} open, slowly", "."),
        ("today", "{today_n} today, and I'm tired", "."),
        ("streak", "Day {streak}, still standing", "."),
    ),
}

#: Words in a persona's prompt that pick a voice: role nouns and tone words.
CUES: tuple[tuple[str, str], ...] = (
    ("pirate", r"pirate|captain|sailor|buccaneer|matey|seafar"),
    ("coach", r"coach|trainer|mentor|encourag|motivat|celebrat"),
    ("analyst", r"analyst|precise|statistic|numbers|figures|metrics"),
    ("formal", r"formal|professional|polite|butler|courteous|respectful"),
    ("cheerful", r"cheerful|upbeat|bubbly|enthusias|sunny|playful|joyful|happy"),
    ("dry", r"\bdry\b|sarcas|deadpan|\bwry\b|snark|ironic"),
    ("tired", r"tired|sleepy|weary|exhaust|drowsy|yawn"),
    ("atlas", r"librarian|archivist|curator|witty|curious"),
)

#: A built-in persona's name, and the voice that is its own.
BUILTIN_VOICE = {"Atlas": "atlas", "Coach": "coach", "Analyst": "analyst"}
