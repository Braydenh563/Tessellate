"""The small words a request opens with, as pattern sources: what may stand before the part that says something.

Each family of readers has its own, because they take different openers: "so" starts a question, never an act.
"""

from __future__ import annotations

#: An act: "please move ...", "can you open ...".
ACT_LEAD = r"^(?:(?:please|pls|can you|could you|would you)\s+)*"
#: A question carried on from the last: "and where is it", "ok but who does".
ASK_LEAD = r"^(?:(?:and|so|ok|okay|but|then|also)[, ]+)*"
#: A question about goals or reminders.
LIST_LEAD = r"(?:(?:so|ok|okay|hey|and|please)[, ]+)*"
#: A question about the plan, or about free time.
PLAN_LEAD = r"(?:(?:please|pls|can you|could you|hey|ok|okay|so|and|right)[, ]+)*"
#: More about the things the last answer named: "and sort them".
SET_LEAD = r"^(?:(?:and|so|ok(?:ay)?|now)[, ]+)*"

#: The thing just spoken of.
IT = r"(?:it|that|this|that one|this one)"
#: A name's quote marks, if it has any.
QUOTE_OPEN = "[“\"]?"
QUOTE_CLOSE = "[”\"]?"
#: "the second one": which of the things just shown, from 0; the last is -1.
PLACES = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2, "fourth": 3, "4th": 3, "fifth": 4, "5th": 4, "last": -1}
