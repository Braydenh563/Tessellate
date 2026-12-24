"""Source text: a double-click on empty map canvas makes a trunk centred on the press. A topic's text owns its height,
so centring on the stored box (the 200 by 120 database default) put the 44px topic 38px above the pointer (mapdoors:
"0,-38px from the press"); the box it is drawn at is what is centred."""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "whiteboard-map-record.js"


def test_the_new_trunk_is_centred_on_its_drawn_box():
    text = JS.read_text(encoding="utf-8")
    body = text[text.index("async function wbMapAddRootAt(") :][:1200]
    render = body.index("renderWhiteboardNow();")
    assert render < body.index("created.y = ") < body.index("await wbSaveObject(created);")
    assert "drawn?.offsetHeight" in body and "drawn?.offsetWidth" in body
