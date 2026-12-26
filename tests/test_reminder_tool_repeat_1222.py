"""`set_reminder`'s repeat (the review of 2026-12-22, finding 6): the first due is a day the
repeat falls on, and a repeat the store cannot keep is refused, never saved as "none"."""

from __future__ import annotations

from datetime import datetime

import pytest

from tessellate.ai.tools._common import ToolError
from tessellate.ai.tools.reminder_rules import when_and_repeat

#: A Tuesday.
NOW = datetime(2026, 12, 22, 9, 0)


@pytest.mark.parametrize(
    ("args", "due", "repeat"),
    [
        ({"when": "every weekend at 10"}, "2026-12-26 10:00", "FREQ=WEEKLY;BYDAY=SA,SU"),
        ({"when": "every monday and thursday at 6pm"}, "2026-12-24 18:00", "FREQ=WEEKLY;BYDAY=MO,TH"),
        ({"when": "tomorrow at 10", "recurring": "FREQ=WEEKLY;BYDAY=SA,SU"}, "2026-12-26 10:00", "FREQ=WEEKLY;BYDAY=SA,SU"),
        ({"when": "tomorrow at 9am", "recurring": "every weekday"}, "2026-12-23 09:00", "FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR"),
        ({"when": "tomorrow at 9am", "recurring": "every day"}, "2026-12-23 09:00", "daily"),
        ({"when": "5 march at 9am", "recurring": "yearly"}, "2027-03-05 09:00", "FREQ=YEARLY"),
        ({"when": "5 march at 9am", "recurring": "RRULE:FREQ=YEARLY"}, "2027-03-05 09:00", "FREQ=YEARLY"),
        ({"when": "friday at 5pm", "recurring": "weekly"}, "2026-12-25 17:00", "weekly"),
        #: The user's own days win over the model's one word for them.
        ({"when": "every monday and thursday at 6pm", "recurring": "weekly"}, "2026-12-24 18:00", "FREQ=WEEKLY;BYDAY=MO,TH"),
        ({"due_at": "2026-12-23T10:00", "recurring": "FREQ=WEEKLY;BYDAY=SA,SU"}, "2026-12-26 10:00", "FREQ=WEEKLY;BYDAY=SA,SU"),
        ({"due_at": "2026-12-23T10:00", "recurring": "none"}, "2026-12-23 10:00", "none"),
        ({"when": "in 20 minutes", "recurring": "daily"}, "2026-12-22 09:20", "daily"),
    ],
)
def test_the_first_due_is_a_day_the_repeat_falls_on(args, due, repeat):
    at, kept = when_and_repeat(args, NOW)
    assert (at.strftime("%Y-%m-%d %H:%M"), kept) == (due, repeat)


@pytest.mark.parametrize("recurring, kept", [
    ("weekly until march", "FREQ=WEEKLY;UNTIL=20270228"),  # refused until a repeat could keep an end (L-general-6351)
    ("every friday except christmas day", "FREQ=WEEKLY;BYDAY=FR;NOTON=1225"),
    ("FREQ=WEEKLY;BYDAY=FR;NOTON=1225", "FREQ=WEEKLY;BYDAY=FR;NOTON=1225"),
])
def test_a_repeat_with_an_end_or_days_left_out_is_kept(recurring, kept):
    assert when_and_repeat({"when": "friday at 9am", "recurring": recurring}, NOW)[1] == kept


@pytest.mark.parametrize("recurring", ["FREQ=HOURLY", "hourly", "every 3 hours", "FREQ=WEEKLY;BYDAY=MO;COUNT=4", "weekly except school holidays", "sometimes"])
def test_a_repeat_that_cannot_be_kept_is_refused(recurring):
    with pytest.raises(ToolError, match="cannot repeat"):
        when_and_repeat({"when": "tomorrow at 9am", "recurring": recurring}, NOW)
