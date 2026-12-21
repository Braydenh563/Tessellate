"""A tab's chosen perch is kept for that tab, and taken again while it is still clear (L-general-1786).

Measured 2026-12-21 at 4x CPU, 1280x752, 2,000 notes, 14 tab switches: the companion's
looks tripled a switch's style and script cost (tasks 34 to 37 s on, 17.6 to 21.7 s off).
Most of it was the beat placing the cat afresh on every switch: on Library the window's
perch had a control under the face, the chooser ran (145 to 964 ms: its loop, the fit
retry's second surface walk, the fallbacks), and on the next tab it went back. The pick is
now remembered per tab and window size; coming back costs one hit test and one words test.
"""

from __future__ import annotations

import json
import subprocess

from tests._app_js import frontend_text

JS = frontend_text("avatars-views.js")  # read as the app runs it: the `K.` prefixes are resolved


def _body(name: str) -> str:
    start = JS.index(f"function {name}(")
    return JS[start : JS.index("\n}\n", start) + 3]


def _run(case: str) -> dict:
    script = (
        "let innerWidth = 1280, innerHeight = 752; const hits = [], words = [];"
        "const el = { isConnected: true, getBoundingClientRect: () => ({ top: 626, bottom: 650 }) };"
        "const nmb = { scale: 1 };"
        "const NMB_WORDS_PX = 4;"
        "const nameMarkBuddyHits = (x, y, pose, obs) => { hits.push(nmb.scale); return obs.includes('blocked'); };"
        "const nameMarkBuddyWordsUnder = () => { words.push(nmb.scale); return nmb.words || 0; };"
        f"{_body('nameMarkBuddyTabPick')}"
        f"{_body('nameMarkBuddyKeepPick')}"
        "const spot = { x: 900, y: 600, pose: 'sit', legs: '', kind: 'bar', edge: { el, type: 'top', y: 626 } };"
        f"{case}"
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_a_kept_pick_is_taken_again_while_clear() -> None:
    got = _run("nameMarkBuddyKeepPick('library', spot);"
               "process.stdout.write(JSON.stringify({ again: nameMarkBuddyTabPick('library', []) === spot, other: nameMarkBuddyTabPick('chat', []), hits }));")
    assert got == {"again": True, "other": None, "hits": [1]}


def test_a_pick_now_covering_something_is_not_taken() -> None:
    got = _run("nameMarkBuddyKeepPick('library', spot);"
               "const blocked = nameMarkBuddyTabPick('library', ['blocked']);"
               "nmb.words = 9; const worded = nameMarkBuddyTabPick('library', []);"
               "process.stdout.write(JSON.stringify({ blocked, worded }));")
    assert got == {"blocked": None, "worded": None}


def test_a_pick_from_another_size_or_a_moved_edge_is_not_taken() -> None:
    got = _run("nameMarkBuddyKeepPick('library', spot);"
               "innerWidth = 1600; const resized = nameMarkBuddyTabPick('library', []); innerWidth = 1280;"
               "nmb.scale = 0.8; const scaled = nameMarkBuddyTabPick('library', []); nmb.scale = 1;"
               "el.getBoundingClientRect = () => ({ top: 500, bottom: 524 }); const moved = nameMarkBuddyTabPick('library', []);"
               "el.getBoundingClientRect = () => ({ top: 626, bottom: 650 }); el.isConnected = false; const gone = nameMarkBuddyTabPick('library', []);"
               "process.stdout.write(JSON.stringify({ resized, scaled, moved, gone }));")
    assert got == {"resized": None, "scaled": None, "moved": None, "gone": None}


def test_a_smaller_pick_is_tested_at_its_own_size_and_a_worded_one_is_not_kept() -> None:
    got = _run("nameMarkBuddyKeepPick('library', { ...spot, fit: 0.75 });"
               "const small = nameMarkBuddyTabPick('library', []);"
               "nameMarkBuddyKeepPick('chat', { ...spot, words: 3 });"
               "process.stdout.write(JSON.stringify({ fit: small && small.fit, hits, words, scale: nmb.scale, worded: nameMarkBuddyTabPick('chat', []) }));")
    assert got == {"fit": 0.75, "hits": [0.75], "words": [0.75], "scale": 1, "worded": None}


def test_the_next_spot_uses_the_kept_pick_before_choosing() -> None:
    nxt = _body("nameMarkBuddyNextSpot")
    assert "const kept = near ? null : nameMarkBuddyTabPick(tab, all);" in nxt
    assert nxt.index("nameMarkBuddyTabPick(") < nxt.index("nameMarkBuddyChoose(")
    assert "nameMarkBuddyKeepPick(tab, nameMarkBuddyChoose(tab, all, near))" in nxt
