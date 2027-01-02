"""L-ui-modernisation-6602: the tag list never lies over the form's Save.

Editing a note on a phone, the list (every tag, once the box is emptied) opened
under the tags field and over "Save changes", so the press took a tag instead.
`placeTagSuggest` treats the Save buttons as floor and ceiling.
"""

from __future__ import annotations

import pytest

from tests._js_run import function, run

STANDS = """
const out = {};
const field = { left: 40, right: 346, width: 306 };
let saves = [];
const window = { innerWidth: 390, innerHeight: 844 };
const document = { querySelectorAll: () => saves.map((r) => ({ getBoundingClientRect: () => r })) };
const rect = (top, extra = {}) => ({ top, bottom: top + 44, left: 260, right: 346, width: 86, ...extra });
const place = (top, buttons) => {
  saves = buttons;
  const box = { style: {} };
  tagSuggest = { input: { getBoundingClientRect: () => ({ ...field, top, bottom: top + 44 }) }, box };
  placeTagSuggest();
  const s = box.style;
  const max = parseFloat(s.maxHeight);
  //: The box's furthest reach, in window coordinates.
  return s.top !== "auto" ? [parseFloat(s.top), parseFloat(s.top) + max] : [844 - parseFloat(s.bottom) - max, 844 - parseFloat(s.bottom)];
};
let tagSuggest;
"""


def placed(top: int, buttons: str) -> list[float]:
    keep = "const TAG_SUGGEST_KEEPS = '';"
    return run(function("tag-suggest.js", "placeTagSuggest"), STANDS + keep, f"return place({top}, {buttons});")


@pytest.mark.parametrize(("field_top", "save_top"), [(472, 655), (340, 580), (195, 388), (500, 560)])
def test_the_list_does_not_cross_the_save_below_the_field(field_top, save_top):
    start, end = placed(field_top, f"[rect({save_top})]")
    assert end <= save_top or start >= save_top + 44, (start, end)
    assert end <= field_top or start >= field_top + 44, "over its own field"
    assert end - start >= 44, "not even one row"


def test_it_does_not_cross_a_save_above_the_field():
    start, _end = placed(700, "[rect(560)]")
    assert start >= 604


def test_a_save_beside_the_list_is_no_obstacle():
    _start, end = placed(300, "[rect(500, { left: 600, right: 680 })]")
    assert end > 544, "the list shrank for a button it never covers"
