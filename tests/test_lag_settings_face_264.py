"""Source text: the forced reads are measured only in a browser at 4x CPU, so the test pins the order of reads and writes that removes them. L-ui-modernisation-264: opening Settings, and what the lag log says about a slow input.

A browser cannot run in pytest, so these are static. Measured on the running app at 4x CPU (dark, the README's
showcase notebook, Settings opened from the graph, long-animation-frame and devtools traces):

- `openSettingsModal` calls `paintUserMarks`, whose first draw of the head's face rasterises it: the SVG goes
  into a measuring host and is read with `getBoundingClientRect`. Run inside the open, that read paid for the
  just-shown window's restyle (231 elements, 48 ms) and layout (17 ms): `settings-controls.js` onload 128 ms
  with 64 ms forced. The open draws them in the task after a drawn frame, when the page's style is settled.
- The owner's "input 1528ms pointerout on button#dash-find" could not be placed: the dock's handlers ran 0 to
  1 ms here, and the browser log line had no split. The line now says how long the event waited, ran and took
  to paint, which the queued row already carried (`wait_ms`, `run_ms`, `after_ms`).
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
    assert "event.wait_ms" in body and "event.run_ms" in body and "event.after_ms" in body, (
        "the browser log's input line does not say how long the event waited, ran and what followed"
    )


def test_a_panel_is_read_before_it_is_written_when_adopted() -> None:
    """L-ui-modernisation-265: Settings' first open adopted its panel with `panelPinned` read after the head's
    buttons went in (5 to 20ms restyle at 4x) and the grip's padding and size read after the grip went in
    (5ms restyle, 3ms layout)."""
    src = (ROOT / "frontend" / "js" / "panel-movable.js").read_text(encoding="utf-8")
    adopt = src.split("  function panelAdopt(panel) {", 1)[1].split("\n  function ", 1)[0]
    first_write = adopt.index('panel.classList.add("panel-movable-on")')
    assert adopt.index("panelPinned(panel)") < first_write, (
        "panelPinned is read after the panel is written"
    )
    assert adopt.index("getComputedStyle(panel)") < first_write, (
        "the grip's padding is read after the writes"
    )
    room = src.split("  function panelGripRoom(", 1)[1].split("\n  function ", 1)[0]
    assert "getComputedStyle" not in room, "panelGripRoom reads style after the grip is in"
    # The grip is at least 1.75rem at the 14.5px Small root: a padding under 25px never needs its size.
    assert "> 25" in room and "grip.offsetHeight" in room
