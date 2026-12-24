"""L-chat-767: a greeting states only what the app knows: the clock and the notebook, never the weather, a meal or the sky.

Every producible banner line is read (`tests/_greeting_lines.all_lines`); "Sunny morning", "Starry evening", "Tea and
biscuits" were the first of the class. A pet name such as "sunshine" or "food lover" is an address, not a claim.
"""

from __future__ import annotations

import re

from tests._greeting_lines import all_lines

#: Weather, the sky and the hour's meal or drink: words that claim something outside the notebook.
CLAIMS = re.compile(
    r"\b(?:sun|sunny|sunrise|sunset|moon\w*|stars?|starry|star-lit|sky|rain\w*|grey|gray|mist\w*|fog\w*|snow\w*|dusk|dawn|"
    r"twilight|golden|weather|breakfast|brunch|lunch\w*|supper|dinner|tea|coffee|biscuits?|snacks?|meal|eaten|eat|refuel\w*|"
    r"kettle|birds|gulls|owls|wellies|draught|candles?)\b",
    re.I,
)
ADDRESSES = re.compile(r"sunshine|food lover", re.I)


def test_no_line_states_weather_a_meal_or_the_sky() -> None:
    bad = [(v, s, line) for v, s, line in all_lines() if CLAIMS.search(ADDRESSES.sub("", line))]
    assert bad == []
