"""Source text: the boot's automatic locale report writes no Settings history
(L-ui-modernisation-288).

The owner: "that's the box in the corner I was telling you temporarily
appeared". On a fresh profile (port 8791, 1440x900, sampled every 100 ms for
18 s after the password) the only box that came and went near a corner was a
toast at 1055,774 from 3.2 s to 13.3 s: "Season locale: empty to en-US and 1
more", with Undo. Nobody changed a setting: `reportTimezone` tells the server
the browser's zone, week start and locale, and its PUT went through the
Settings history wrapper (status.js), which offers an Undo for every PUT not
marked `noHistory`. A report the app makes on its own is not a person's step.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_locale_report_is_not_a_settings_change():
    source = frontend_text("settings-panes.js")
    start = source.index("async function reportTimezone(")
    body = source[start : source.index("\n}\n", start)]
    put = body[body.index('apiJson("/preferences"') :]
    put = put[: put.index("})")]
    assert "noHistory: true" in put
