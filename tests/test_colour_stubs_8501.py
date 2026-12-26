"""Source text: the wiring from each field to the picker shows only in a browser (ui-sweeps/colourpicks.js drives it); the arithmetic runs in node.

`wire(id)` in the settings controls is a listener stub, not the element (settings-controls.js).

Held in a variable and given `.value` or a property, it reads `undefined` and the property never reaches the input:
custom accent and page background saved nothing (and "undefined") that way. Behaviour: ui-sweeps/colourpicks.js.
"""

from pathlib import Path

JS = Path(__file__).parent.parent / "frontend" / "js"


def test_no_settings_control_holds_a_wire_stub_as_if_it_were_the_element():
    held = [
        f"{path.name}:{n}"
        for path in sorted(JS.glob("settings-controls*.js"))
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if "= wire(" in line
    ]
    assert not held, held


def test_a_junk_colour_in_the_store_is_dropped_on_load_and_never_painted():
    boot = (JS / "theme-boot.js").read_text(encoding="utf-8")
    assert 'if (CSS.supports("background", page))' in boot
    early = (JS / "router-overlays.js").read_text(encoding="utf-8")
    assert '["page-bg", "page-bg-dark", "accent-custom"]' in early and 'CSS.supports("background", held)) prefs.remove(key)' in early
    assert 'CSS.supports("background", hex)) root.style.setProperty("--page"' in (JS / "settings.js").read_text(encoding="utf-8")


def test_more_colours_chooses_once_when_the_picker_closes():
    """Behaviour: ui-sweeps/colourmore.js. A choice per gesture shut the caller's sheet on the first arrow."""
    source = (JS / "categories-panel.js").read_text(encoding="utf-8")
    opening = source[source.index("async function openMoreColours(") :]
    opening = opening[: opening.index("function swatchPicker(")]
    assert "openMoreColours(more, {" in source
    assert "onChange: (hex) => (picked = hex)" in opening and "onChange: take" not in opening
    assert "if (picked !== opening) take(picked)" in opening


def test_a_phones_sheet_has_cancel_and_done_and_back_closes_it_alone():
    """Behaviour: ui-sweeps/colourmore.js with PHONE=1 (and Tab staying inside: colourmore.js)."""
    picker = (JS / "colour-picker.js").read_text(encoding="utf-8")
    assert '"Cancel"' in picker and '"Done"' in picker and "history.pushState" in picker and "onTab(e)" in picker
    hook = (JS / "router-overlays.js").read_text(encoding="utf-8")
    assert "if (window.ColourPicker?.tookBack()) return true;" in hook
    css = (JS.parent / "css" / "colour-picker-lazy.css").read_text(encoding="utf-8")
    assert ".action-menu.colour-picker[popover]:not(#_)" in css and "max-height: 62dvh" in css


def test_a_look_without_its_rules_keeps_the_one_showing():
    """Behaviour: ui-sweeps/colouroffline.js (own palette arriving from the notebook painted a default frame)."""
    apply = (JS / "ai-tools.js").read_text(encoding="utf-8")
    apply = apply[apply.index("function applyPalette") :]
    apply = apply[: apply.index("\n}\n")]
    assert "LOOK.show(" in apply and "dataset.palette" not in apply


def test_a_palette_that_did_not_load_is_asked_for_again():
    """Behaviour: ui-sweeps/colouroffline.js. A failed fetch was kept, so every later palette failed until a reload."""
    boot = (JS / "theme-boot.js").read_text(encoding="utf-8")
    assert '.catch(() => "")' in boot and "LOOK.text = null" in boot and "That palette could not load" in boot
    assert 'if (await ensureModule("ownPalette")) css = LOOK.own.css' in boot
