"""Source text: the rule is that each new mood and act is wired end to end (tables, stylesheet rules, catalogue, callers),
which the suite cannot drive without a browser.

L-general-8500: five moods for moments the app has, and three still acts, mostly after an event.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend" / "js"
GEO = (JS / "atlas-geo.js").read_text(encoding="utf-8")
BODY = (JS / "atlas-body.js").read_text(encoding="utf-8")
ATLAS = (JS / "atlas.js").read_text(encoding="utf-8")
CSS = (ROOT / "frontend" / "css" / "characters-lazy.css").read_text(encoding="utf-8")
LAZY = (ROOT / "frontend" / "css" / "atlas-lazy.css").read_text(encoding="utf-8")
CAT = json.loads((ROOT / "frontend" / "companion-catalogue.json").read_text(encoding="utf-8"))
NEW = ("focused", "grateful", "awed", "cosy", "playful")
ACTS = ("bow", "listen", "bask")


def _named(name: str) -> bool:
    entries = []

    def walk(x):
        if isinstance(x, dict):
            entries.append(x)
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(CAT)
    return any(name in (e.get("app") or {}).get("names", []) for e in entries if isinstance(e.get("app"), dict))


def test_each_new_mood_has_words_a_cue_a_face_a_pose_and_a_catalogue_row():
    arms = GEO.split("const ATLAS_MOOD_ARMS = {", 1)[1].split("};", 1)[0]
    for mood in NEW:
        assert re.search(rf'^  {mood}: \{{ words: "[^"]+", cue: "\w+" \}},$', GEO, re.M), mood
        assert re.search(rf"^  {mood}: \(g\) =>", BODY, re.M), mood
        assert f'[data-atlas-mood="{mood}"] .atl-cue-{mood}' in LAZY, mood
        assert f'.nm-atlas[data-atlas-mood="{mood}"] {{' in CSS, mood
        assert re.search(rf"\b{mood}: \[", arms), mood
        for look in ("masculine", "feminine"):
            assert f'.nm-atlas[data-atlas-look="{look}"][data-atlas-mood="{mood}"] {{' in CSS, (look, mood)
        assert _named(f"mood:{mood}"), mood


def test_each_moment_reaches_its_mood():
    for event, mood in (("thanked", "grateful"), ("haul", "awed"), ("tossed", "playful")):
        branch = ATLAS.split(f'event === "{event}"', 1)[1].split("} else if", 1)[0]
        assert f'setAtlasMood("{mood}"' in branch, event
    assert 'window.atlasOn?.("thanked")' in (JS / "ask-compose.js").read_text(encoding="utf-8")
    assert 'window.atlasOn?.("haul")' in (JS / "app-import.js").read_text(encoding="utf-8")
    assert 'window.atlasOn?.("tossed")' in (JS / "companion-throw.js").read_text(encoding="utf-8")
    assert 'setAtlasMood("focused"' in ATLAS and '["cosy", 2]' in ATLAS


def test_each_new_act_is_a_row_with_a_face_and_ends_at_rest():
    rows = (JS / "avatars-acts.js").read_text(encoding="utf-8")
    shapes = (JS / "atlas-motion.js").read_text(encoding="utf-8").split("atlasRigFrame.actShapes = {", 1)[1].split("};", 1)[0]
    for act in ACTS:
        row = re.search(rf"^    {act}: \{{ ms: (\d+), w: [\d.]+, cool: (\d+),[^}}]*atlas: true \}},$", rows, re.M)
        assert row and int(row[1]) <= 8000 and int(row[2]) >= 200000, (act, "short and rare")
        assert f"#nm-buddy.nmb-act-{act} .nm-atlas {{" in LAZY, act
        assert re.search(rf"\b{act}: \"\w+\"", shapes), act
        assert _named(f"acts:{act}"), act
    #: One run each, and the keyframes come back to where they began.
    for name in ("atl-bow", "atl-bask"):
        assert re.search(rf"animation: {name} [\d.]+s ease-in-out 1;", LAZY), name
        assert re.search(rf"@keyframes {name} \{{ 0%, 100% \{{", LAZY), name
