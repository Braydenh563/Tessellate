"""Which persona lines are true at the hour the person is writing (L-chat-768).

A sign-off or an opener that names the night, bed, sleep or the morning is a claim
about the clock; said at 09:30 ("Night night.") or 15:30 ("Sleep well.") it is
wrong. `fits(line, hour)` keeps such a line to the hours it is true in; a line that
claims nothing fits always. With no hour known (None) a clock line never fits, so a
reply without a clock says nothing about it. Pure text; the hour is the person's
local one (`user_now`), never the server's.
"""

from __future__ import annotations

import re

#: Words that only read true late: the night, bed, sleep, dreams, "at this hour".
NIGHT = re.compile(
    r"\b(?:night|tonight|nighty|goodnight|bedtime|bed time|go to bed|off to bed|sleep well|sleep tight|sweet dreams|nap time|"
    r"small hours|midnight|at this hour|so late|this late|lights out|rest up)\b",
    re.I,
)
#: Words that only read true in the morning.
MORNING = re.compile(r"\b(?:morning|good morning|breakfast|rise and shine|early bird|big day ahead|new day|day ahead|fresh start)\b", re.I)
#: Words that claim the end of the working day.
EVENING = re.compile(r"\b(?:evening|end of the day|day is done|wrap up the day)\b", re.I)


#: Weather, the sky and meals: nothing the app knows (L-chat-767), so no persona line says them.
OUTSIDE = re.compile(
    r"\b(?:sun|sunny|sunrise|sunset|moon\w*|stars?|starry|sky|skies|rain\w*|grey|mist\w*|fog\w*|snow\w*|dusk|dawn|twilight|golden|weather|"
    r"breakfast|lunch\w*|supper|dinner|appetit\w*|tea|coffee|biscuits?|snacks?|meal|eat|eaten|drink|hungry|feed|veal|owls|drafts?|"
    r"wrap up warm|harvest|fields)\b",
    re.I,
)


def _late(hour: int) -> bool:
    return hour >= 21 or hour < 5


def fits(line: str, hour: int | None) -> bool:
    """Whether `line` claims nothing about the clock, or only what `hour` makes true."""
    if OUTSIDE.search(line):
        return False
    night, morning, evening = bool(NIGHT.search(line)), bool(MORNING.search(line)), bool(EVENING.search(line))
    if not (night or morning or evening):
        return True
    if hour is None:
        return False
    return (not night or _late(hour)) and (not morning or 5 <= hour < 12) and (not evening or 17 <= hour < 24)


def keep(lines: tuple[str, ...] | list[str], hour: int | None) -> list[str]:
    """The lines that fit `hour`; none when none would (the plain reply then stands)."""
    return [line for line in lines if fits(line, hour)]
