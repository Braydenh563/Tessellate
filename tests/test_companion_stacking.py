"""The companion is stacked by what it is perched on.

INBOX 431 (5), the owner: "if it is perched on like a chat message bubble or
a library card, when it scrolls with them it should probably go behind the
top bar like the thing it is perched on not in front of it. If say it is
sitting on or perched on an element like the top bar, then it would be in
front".

Riding a panel's scroll, it is drawn in a band clipped to the area its perch
is seen in. The band was widened, at placement, to take in a head that
reached over the top bar (or a bar that sticks in the area), and it stayed
widened while the panel scrolled, so the figure was carried up over the bar
its perch had gone under (measured, `scratchpad/ui-sweeps/companionstack.js`:
62px of it past its perch's clip line on a chat message, a library card and
a note card, 41px over the top bar itself at the Large size). A shutter moved
by a `ScrollTimeline` then brought the clip line down to the bar's edge as
the panel scrolled away. Now (L-general-173) the band rides in the area's own
content, last in it and under every bar that sticks in it, so the area clips
it where it clips the panel and each sticky bar covers it as it covers the
panel: no timeline, no shutter, no widening. Out of a ride, and while a move
plays, it goes back under `<html>`, held at the same corner. On the top bar
itself it rides nothing and stays in front.
"""

from __future__ import annotations

import json
import shutil
import subprocess

from pathlib import Path

import pytest
from tests._app_js import frontend_text
from tests._css_paths import sheets
from tests._layers import z_in

ROOT = Path(__file__).resolve().parents[1]
AV = frontend_text("avatars.js")
CSS08 = sheets("05-sidebars-themes.css", "characters-lazy.css")


def _fn(name: str, src: str = AV) -> str:
    start = src.index(f"function {name}(")
    return src[start : src.index("\n}\n", start) + 2]


def _lodge(script: str) -> dict:
    # Runs the band's placement as written against a small stand-in for the
    # page: an area, `<html>`, and the band, each knowing its parent.
    harness = (
        """
const moves = [];
const node = (name) => ({
  name, parentNode: null, isConnected: true, style: {}, kids: [],
  classList: { set: new Set(), add(c) { this.set.add(c); }, remove(c) { this.set.delete(c); }, contains(c) { return this.set.has(c); } },
  moveBefore(child) { child.parentNode?.kids.splice(child.parentNode.kids.indexOf(child), 1); this.kids.push(child); child.parentNode = this; moves.push(this.name); },
  appendChild(child) { this.moveBefore(child); },
});
const html = node("html");
const area = node("area");
const band = node("band");
html.appendChild(band);
moves.length = 0;
const document = { documentElement: html };
const nameMarkBuddyAloft = { cut: (r, t) => `cut ${r.barLo - t} ${t - r.barHi}` };
const nmb = { band, ride: null, aloft: "", place: { client: () => ({ st: 120 }) } };
const seen = () => ({ parent: band.parentNode.name, riding: band.classList.contains("nmb-riding"), ridden: area.classList.contains("nmb-ridden"), style: { ...band.style }, moves: [...moves] });
"""
        + _fn("nameMarkBuddyLodge")
        + _fn("nameMarkBuddyRidden")
        + _fn("nameMarkBuddyMoveBand")
        + "(async () => { const out = {};\n"
        + script
        + "\nconsole.log(JSON.stringify(out)); })();"
    )
    out = subprocess.run(["node", "-e", harness], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_riding_the_band_is_in_its_area_and_out_of_one_it_is_under_html() -> None:
    got = _lodge(
        """
nmb.ride = { el: area, left: 10, top: 50, sh: 900, barLo: 40, barHi: 700 };
nameMarkBuddyLodge();
out.task = seen();
await null;
out.rides = seen();
nmb.aloft = "cut";
nameMarkBuddyLodge();
out.cut = seen();
nmb.aloft = "";
nameMarkBuddyLodge();
await null;
out.landed = seen();
nmb.ride = null;
nameMarkBuddyLodge();
out.off = seen();
"""
    )
    # Into the area once the task's writes are done, held meanwhile under
    # `<html>` at the area's scrolled content corner (50 - 120).
    assert got["task"]["parent"] == "html" and got["task"]["style"]["left"] == "10px" and got["task"]["style"]["top"] == "-70px"
    rides = got["rides"]
    assert rides["parent"] == "area" and rides["riding"] and rides["ridden"]
    assert rides["style"]["height"] == "900px" and rides["style"]["left"] == rides["style"]["top"] == ""
    # A move between two perches over the bars' edges: out at once, at the
    # same corner, cut at the bars as distances from that corner.
    cut = got["cut"]
    assert cut["parent"] == "html" and not cut["riding"] and cut["style"]["top"] == "-70px"
    assert cut["style"]["clipPath"] == "cut 110 -770"
    # The area stays its containing block while the band is lifted out.
    assert cut["ridden"]
    # Landed: back in, one move each way and no more.
    assert got["landed"]["parent"] == "area" and got["landed"]["style"]["clipPath"] == ""
    assert got["landed"]["moves"] == ["area", "html", "area"]
    off = got["off"]
    assert off["parent"] == "html" and not off["riding"] and not off["ridden"]
    assert off["style"]["left"] == off["style"]["top"] == "" and off["style"]["height"] == ""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_lift_and_a_landing_in_one_task_never_move_the_band_twice() -> None:
    # Every node moved under `<body>` re-asks the page's `:has()` subjects
    # (INBOX 1726): a move that lifts it and a newer one that lands it in the
    # same task leave it where it was, with one move out and one back.
    got = _lodge(
        """
nmb.ride = { el: area, left: 0, top: 0, sh: 500, barLo: 0, barHi: 800 };
nameMarkBuddyLodge();
await null;
moves.length = 0;
nmb.aloft = "whole";
nameMarkBuddyLodge();
nmb.aloft = "";
nameMarkBuddyLodge();
nameMarkBuddyLodge();
await null;
out.end = seen();
"""
    )
    assert got["end"]["parent"] == "area" and got["end"]["moves"] == ["html", "area"]


def test_it_rides_in_its_scroller_with_no_timeline_and_no_shutter() -> None:
    # L-general-173: on Chrome 159 the scroll-timeline rider swung a frame
    # against its card at a gesture's start (companionsmooth, red on about 40%
    # of CI runs); in the area's content the browser scrolls it with the panel.
    assert "ScrollTimeline" not in AV.replace("It was a `ScrollTimeline`", "")
    for gone in ("nameMarkBuddyRideFrames", "nameMarkBuddyRideClip", "nm-buddy-shutter", "nm-buddy-rider", "rideAnim", "shutterAnim"):
        assert gone not in AV, gone
        assert gone not in CSS08, gone
    ride = _fn("nameMarkBuddyRide")
    assert "nameMarkBuddyRideBox(true)" in ride
    lodge = _fn("nameMarkBuddyLodge")
    assert "nameMarkBuddyMoveBand(band, now.el);" in lodge and "queueMicrotask(" in lodge
    assert "nameMarkBuddyMoveBand(band, document.documentElement)" in lodge
    build = _fn("nameMarkBuddyBuild")
    assert "band.appendChild(buddy);" in build and "document.documentElement.appendChild(band);" in build
    riding = CSS08[CSS08.index("#nm-buddy-band.nmb-riding {") :]
    riding = riding[: riding.index("}")]
    for decl in ("position: absolute;", "width: 100%;", "overflow: clip;"):
        assert decl in riding, decl
    assert ":where(.nmb-ridden) {\n  position: relative;" in CSS08
    # The band's own height is out of the area's scroll height when it is read.
    box = _fn("nameMarkBuddyRideBox")
    assert box.index('band.style.height = "0px"') < box.index("nmb.place.client(r.el)")


def test_riding_it_is_under_every_bar_that_sticks_in_its_area() -> None:
    import re

    riding = CSS08[CSS08.index("#nm-buddy-band.nmb-riding {") :]
    band_z = z_in(riding[: riding.index("}")])
    css_dir = ROOT / "frontend" / "css"
    sticky = []
    every = "\n".join(path.read_text(encoding="utf-8") for path in sorted(css_dir.glob("*.css")))
    for path in sorted(css_dir.glob("*.css")):
        text = path.read_text(encoding="utf-8")
        for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", text):
            body = m.group(2)
            if re.search(r"position:\s*sticky", body) and "z-index" in body:
                sticky.append((z_in(body, every), path.name, " ".join(m.group(1).split())[-60:]))
    assert len(sticky) > 20
    over = [s for s in sticky if s[0] <= band_z]
    assert not over, over


def test_on_the_top_bar_itself_it_rides_nothing_and_is_in_front() -> None:
    # On the top bar itself it rides nothing, in a band over the bar (40).
    band_css = CSS08[CSS08.index("#nm-buddy-band {") :]
    shell = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")
    bar = shell[shell.index("header#top-bar {") :]
    assert z_in(band_css[: band_css.index("}")]) > z_in(bar[: bar.index("}")]), "a band over the top bar"
