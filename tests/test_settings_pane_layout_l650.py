"""Source text: the cause is an ORDER of layout reads and writes inside a click handler and an observer callback, which only a real layout engine shows as time (no browser in pytest); the number is measured in the running app (CHANGELOG line).

A Settings pane switch writes first and reads layout once (L-general-650). What source can hold is that the causes stay gone:

* the pane's `stick` job (settings-controls-panes.js) ran `stick.write(stick.read())` in the
  press, forcing the whole new pane's layout; the shared observer reports every box once,
  with layout clean, so no first run is made;
* the fold '?' placement (settings-sections.js) was an observer of its own that read and
  wrote per wrap (a layout per wrap) and read after the shared observer's writes; it is a
  `{ read, write }` job per wrap on `observeSize`, so every read runs before any write.
"""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"
PANES = (JS / "settings-controls-panes.js").read_text(encoding="utf-8")
SECTIONS = (JS / "settings-sections.js").read_text(encoding="utf-8")


def test_the_pane_stick_job_makes_no_first_run_in_the_press():
    assert "const stick = {" in PANES and "observeSize(nav, stick);" in PANES
    assert not re.search(r"stick\.write\(\s*stick\.read\(\)", PANES)


def test_fold_help_placement_is_a_read_write_job_on_the_shared_observer():
    assert "new ResizeObserver" not in SECTIONS
    wire = SECTIONS[SECTIONS.index("function wireFoldHelps"):]
    wire = wire[: wire.index("window.settingsFolds")]
    assert "read: () => placeFoldHelp(wrap)" in wire and "write:" in wire
    assert wire.count("observeSize(") == 2  # the wrap and its summary
    place = SECTIONS[SECTIONS.index("function placeFoldHelp"):]
    place = place[: place.index("const foldHelpsSeen")]
    # No style write before the last layout read: the writes are in the returned closure.
    assert place.index("return () =>") > place.index("getComputedStyle")
    assert place.count("help.style.") == 3 and place.index("help.style.top") > place.index("return () =>")
