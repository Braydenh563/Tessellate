"""Settings, General: four defaults said "From my language and region (default)" and not what that came to. The
server says what it reads from the browser's locale (`locale_reads`), and the option names it. The page's half is
measured in the running app."""

from __future__ import annotations

import pytest


@pytest.mark.parametrize(
    ("locale", "week", "month_first", "south"),
    [("en-US", 6, True, False), ("en-AU", 0, False, True), ("de-DE", 0, False, False), ("", 0, False, False)],
)
def test_the_preferences_say_what_automatic_reads(client, locale, week, month_first, south):
    client.put("/preferences", json={"week_start_locale": week, "season_locale": locale, "week_start": "saturday"})
    reads = client.get("/preferences").json()["locale_reads"]
    assert reads == {"week_start": week, "month_first": month_first, "south": south}
