"""Source text: the name is worked out by the page's own script, run here in node, as no browser runs in this suite.

What a picture is called, worked out in one place (`pictureName`, picture-name.js).

The owner, 2026-12-22: the boldest line on a picture's card was the machine's
file name cut in the middle of its stamp, so it said nothing and two of them
read alike. The name is now the first of: the person's own title, the one note
or board that holds it, what its description says, a plain name from its stamp.
The stored name is not changed, and stays in the details and in search.
"""

import json
import re
import subprocess
from pathlib import Path

import pytest

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent
JS = ROOT / "frontend" / "js"

#: The page's own clock setting and time parser, with the region and the year fixed.
STAGE = """
process.env.TZ = "Australia/Sydney";
globalThis.window = globalThis;
const RealDate = Date;
globalThis.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : ["2026-12-22T10:00:00Z"])); } static now() { return RealDate.parse("2026-12-22T10:00:00Z"); } };
globalThis.clockOptions = { formatter: (o) => new Intl.DateTimeFormat("en-AU", o) };
globalThis.parseServerTime = (iso) => (iso ? new RealDate(/Z|[+-]\\d\\d:\\d\\d$/.test(iso) ? iso : iso + "Z") : null);
"""


def _ask(expression: str):
    script = STAGE + "".join((JS / name).read_text(encoding="utf-8") for name in ("att-chip.js", "picture-name.js")) + f"\nconsole.log(JSON.stringify({expression}));"
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(done.stdout.replace("\u202f", " "))


def _name(name: str, **row) -> str:
    return _ask(f"pictureName({json.dumps({'original_name': name, **row})})")


NOTE = {"kind": "note", "id": 1, "label": "Kitchen quotes", "pictures": 1}
ADDED = "2026-12-20T01:30:00+00:00"


def test_a_persons_own_title_comes_first_without_its_file_ending():
    assert _name("Garden plan.png", used_by=[NOTE], caption="A photo of a hose.") == "Garden plan"
    assert _name("holiday-map_v2.png") == "holiday map v2"
    assert _name("Kitchen photo 2026.jpg") == "Kitchen photo 2026"
    assert _name("計画.png") == "計画"


def test_then_the_one_place_that_holds_it():
    assert _name("sketch-2026-10-12-11-04-22.png", used_by=[NOTE], caption="A photo of a hose.") == "Kitchen quotes"
    assert _name("image.png", used_by=[{**NOTE, "kind": "board", "label": "Trip ideas"}]) == "Trip ideas"


def test_pictures_that_share_a_note_do_not_share_its_name():
    shared = {**NOTE, "pictures": 3}
    assert _name("IMG_1.jpg", used_by=[shared], caption="A photo of a red bicycle.") == "Red bicycle"
    assert _name("IMG_20261103_141522.jpg", used_by=[shared]) == "Photo, 3 Nov, 2:15 pm"


@pytest.mark.parametrize("label", ["Private note", "Untitled note", "Untitled", "Private board", "Default board", "2026-11-03", "Image"])
def test_a_place_with_no_name_of_its_own_gives_none(label):
    assert _name("IMG_20261103_141522.jpg", used_by=[{**NOTE, "label": label}]) == "Photo, 3 Nov, 2:15 pm"


@pytest.mark.parametrize(
    ("said", "words"),
    [
        ("A photo of a red bicycle leaning on a brick wall.", "Red bicycle leaning on a brick wall"),
        ("The image shows a bar chart of rainfall by month.", "Bar chart of rainfall by month"),
        ("This is a photo of a dog.", "Dog"),
        ("A black and white photograph of a pier at dawn", "Pier at dawn"),
        (
            "This is a mind map. It shows a process for choosing between two suppliers, with the costs on the left.",
            "Mind map: a process for choosing between two suppliers",
        ),
        (
            "A screenshot of a settings page with the dark theme switched on and a long list of options beneath it.",
            "Settings page with the dark theme switched on",
        ),
        ("A man holding a photo of his dog.", "Man holding a photo of his dog"),
        ("Hand-drawn arrows between the words plan, build and check.", "Hand-drawn arrows between the words plan, build and check"),
        ("", ""),
    ],
)
def test_a_description_gives_its_first_real_words_whole(said, words):
    assert _ask(f"pictureName.words({json.dumps(said)})") == words
    assert len(words) <= 60


@pytest.mark.parametrize(
    ("name", "said"),
    [
        # The app stamps its own pictures in UTC (sketch-host.js, whiteboard-export.js): said in the reader's time.
        ("sketch-2026-10-12-00-04-22.png", "Sketch, 12 Oct, 11:04 am"),
        ("whiteboard-selection-2026-11-02-09-15-40.png", "Whiteboard, 2 Nov, 8:15 pm"),
        # A camera's and a screen's stamps are wall time already.
        ("IMG_20261103_141522.jpg", "Photo, 3 Nov, 2:15 pm"),
        ("PXL_20251103_141522123.jpg", "Photo, 3 Nov 2025, 2:15 pm"),
        ("Screenshot 2026-11-20 at 18.22.10.png", "Screenshot, 20 Nov, 6:22 pm"),
        ("Screen Shot 2026-11-20 at 6.22.10 PM.png", "Screenshot, 20 Nov, 6:22 pm"),
        ("IMG-20261103-WA0012.jpg", "Photo, 3 Nov"),
        # No stamp in the name: when it was taken, else when it was added.
        ("image.png", "Picture, 20 Dec, 12:30 pm"),
        ("3f2a9c1e-77ab-4c1d-9e0f-1b2c3d4e5f60.png", "Picture, 20 Dec, 12:30 pm"),
        ("party.gif", "party"),
        ("download.gif", "GIF, 20 Dec, 12:30 pm"),
        ("IMG_2026139_99.jpg", "Photo, 20 Dec, 12:30 pm"),
    ],
)
def test_a_name_a_machine_made_is_said_plainly(name, said):
    assert _name(name, created_at=ADDED) == said


def test_two_sketches_a_minute_apart_read_differently():
    one, two = _name("sketch-2026-10-12-11-04-22.png"), _name("sketch-2026-10-12-11-06-59.png")
    assert one != two


def test_a_picture_known_by_name_only_still_has_one():
    assert _name("image.png") == "Picture"
    assert _name("IMG_2231.HEIC", date_taken="2026-11-03T14:15:22") == "Photo, 3 Nov, 2:15 pm"


def test_a_file_that_is_no_picture_keeps_its_ending():
    assert _name("report-2026.pdf", created_at=ADDED) == "report-2026.pdf"
    assert _name("8f2a9c1e77ab4c1d9e0f1b2c3d4e5f60.pdf", created_at=ADDED) == "PDF, 20 Dec, 12:30 pm"


def test_no_surface_prints_a_stored_name_as_a_pictures_name():
    """One function names a picture. Where the stored name is read beside it, it is for the ending (what kind of file), the
    search or the details."""
    for file in ("library.js", "lightbox-actions.js", "library-pick.js", "chat-picker.js", "file-preview.js"):
        text = frontend_text(file)
        printed = re.findall(r"(?:textContent|label|title) ?[=:] ?`?[^;\n]{0,40}(?:image|upload|row)\.original_name[^;\n]*", text)
        printed = [line for line in printed if not re.search(r"mediaFile(?:Kind|Icon)\(\w+\.original_name\)", line)]
        assert printed == [], f"{file}: {printed}"
        assert "pictureName(" in text, file


def _usage(image: dict) -> str:
    """The card's words for where a picture is used, from the gallery's own step."""
    source = frontend_text("library.js")
    start = source.index("  usage(t) {")
    step = source[start : source.index("\n  },\n", start) + 4]
    return _ask(f"(() => {{ const t = {{ image: {json.dumps(image)} }}; ({{ {step} }}).usage(t); return t.usageFact; }})()")


def test_a_card_names_the_one_place_and_counts_several():
    board = {"kind": "board", "id": 2, "label": "Trip ideas", "pictures": 3}
    own = "Garden plan.png"
    assert _usage({"original_name": own, "used_by": [NOTE]}) == "in Kitchen quotes"
    assert _usage({"original_name": own, "used_by": [board]}) == "on Trip ideas"
    assert _usage({"original_name": own, "used_by": [NOTE, board]}) == "in 2 places"
    assert _usage({"original_name": own, "used_by": []}) == ""
    assert _usage({"original_name": own, "used_by": [{**NOTE, "label": "Private note"}]}) == "in a note"


def test_a_card_does_not_say_its_name_twice():
    """The name is already the note's, so the line under it says what kind of place that is."""
    assert _usage({"original_name": "sketch-2026-10-12-00-04-11.png", "used_by": [NOTE]}) == "in a note"
