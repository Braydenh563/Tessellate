"""Source text: the diagram bar's phone layout is CSS and a click handler in the browser, which pytest cannot lay out; the measured sweep is named below and these pins keep its fixes from being removed.

A diagram on a phone (audit 2026-12-06 rows 3, 4 and 14; L-documents-127, 128, 138).

Measured at 390x844 before (`scratchpad/d1206docs/phone3.js`, untracked): List set
`aria-pressed` and changed nothing on screen; the flowchart's menu lay at x 334 to 378
past the bar's 347; Picture, List and Source were 37x36 targets.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "frontend"


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_list_on_a_phone_opens_the_blocks_sheet_and_focus_comes_back():
    """List on a phone opens the blocks sheet and focus comes back: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    seg = _read("js/documents-file-kind.js")
    click = seg[seg.index("syncDocFileType.diagramSeg = function") :]
    click = click[: click.index("seg.append(button);")]
    assert 'document.querySelector(".dgm-phonelist .dgm-listbtn")' in click
    assert "return setDocView(mode);" in click
    assert click.index("sheet.returnTo = button;") < click.index("sheet.click();") < click.index("sheet.returnTo = null;")
    touch = _read("js/diagram-touch.js")
    assert "listSheet(S, list.returnTo || list)" in touch


def test_the_diagram_view_buttons_take_the_phone_target():
    """The diagram view buttons take the phone target: read as source text because the behaviour needs a real browser or model, so the wiring is what a test can see."""
    misc = _read("css/07-whiteboard-misc.css")
    phone = misc[misc.index("A diagram's Picture, List and Source are the same well (L-documents-138") :]
    phone = phone[: phone.index("\n}\n")]
    assert "#tab-documents :is(#doc-view-seg, #doc-diagram-seg) > button {" in phone
    assert "min-height: var(--target-min);" in phone and "min-width: var(--target-min);" in phone
