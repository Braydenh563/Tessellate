"""Source text: the bundle message is built in frontend JS that no runtime runs in pytest.

L518 (audit 1029 W24): a bundle short of whole with nothing installable
says the package's own reason instead of a bare count. The Live captions
bundle is two packages and offers Install where they can be installed
(measured 2026-11-12: "0 of 2 installed" with Install); W27's doubled "No
model connected" in the Writing room measured once (#draft-offline only)."""

from __future__ import annotations

from pathlib import Path

from tessellate.core import extras

JS = Path(__file__).resolve().parents[1] / "frontend" / "js" / "settings-packages.js"


def test_live_captions_is_a_two_package_bundle():
    bundle = next(b for b in extras.bundles() if b["id"] == "captions")
    assert bundle["extras"] == ["captions", "captionmodel"]


def test_a_bundle_with_nothing_installable_says_why_on_its_own_line():
    # L-ui-modernisation-411: the reason was a nowrap span in the head's action
    # column, ran off the card and squeezed the name to "A" over "I". It is now
    # one wrapping line of the card, the package's own words.
    js = JS.read_text(encoding="utf-8")
    assert "extras-bundle-why" not in js
    at = js.index("if (!missing.length && members.some(")
    block = js[at : at + 500]
    assert "members.find((extra) => extra.unavailable && !extra.installed).unavailable" in block
    assert 'className = "muted extras-caveat"' in block


def test_a_package_that_cannot_be_installed_has_no_install_button_and_a_short_reason():
    js = JS.read_text(encoding="utf-8")
    at = js.index("} else if (extra.unavailable) {")
    assert "smallButton" not in js[at : js.index("} else {", at)]
    #: The model runner was the one such package until L-chat-3667 made it install: no row claims it cannot now, and
    #: a reason any package gives is still short and free of file formats.
    assert not extras.EXTRAS_BY_ID["localllm"].unavailable
    for extra in extras.EXTRAS_BY_ID.values():
        assert len(extra.unavailable) < 120 and "GGUF" not in extra.unavailable, extra.id
