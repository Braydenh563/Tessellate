"""L-ui-modernisation-264: opening Settings, and what the lag log says about a slow input.

A browser cannot run in pytest, so these are static. Measured on the running app at 4x CPU (dark, the README's
showcase notebook, Settings opened from the graph, `scratchpad/ui-sweeps/lag264set.js`):

- `openSettingsModal` calls `paintUserMarks`, whose first draw of the head's face rasterises it: the SVG goes
  into a measuring host and is read with `getBoundingClientRect`. Run inside the open, that read paid for the
  just-shown window's restyle (231 elements, 48 ms) and layout (17 ms): `settings-controls.js` onload 128 ms
  with 64 ms forced. The open draws them in the task after a drawn frame, when the page's style is settled.
- The owner's "input 1528ms pointerout on button#dash-find" could not be placed: the dock's handlers ran 0 to
  1 ms here, and the browser log line had no split. The line now says how long the event waited, ran and took
  to paint, which the queued row already carried (`wait_ms`, `run_ms`, `paint_ms`).
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_settings_draws_your_face_after_a_drawn_frame() -> None:
    settings = (ROOT / "frontend" / "js" / "settings.js").read_text(encoding="utf-8")
    opener = settings.split("async function openSettingsModal(", 1)[1].split("\nfunction ", 1)[0]
    # afterFrames, then a task: the frame has drawn the window, so the measure restyles only its own host.
    assert "afterFrames(() => setTimeout(paintUserMarks), 1);" in opener, (
        "Settings draws your face inside its own open again"
    )
    assert "\n  paintUserMarks();" not in opener


def test_a_slow_input_line_says_where_its_time_went() -> None:
    src = (ROOT / "frontend" / "js" / "lag-watch.js").read_text(encoding="utf-8")
    body = src.split("function lagNote(", 1)[1].split("\n  function ", 1)[0]
    assert "event.wait_ms" in body and "event.run_ms" in body and "event.paint_ms" in body, (
        "the browser log's input line does not say how long the event waited, ran and painted"
    )
