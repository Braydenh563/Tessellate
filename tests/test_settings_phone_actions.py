"""On a phone, a Settings pane's actions and links can be pressed.

The sticky jump row is opaque, so "Expand all" and "Pop out" laid over its end
were painted out, and Privacy's two in-sentence links measured 30px against the
44px target (`scratchpad/ui-sweeps/touch.js`).
"""

from tests._css_paths import css_text

PANE = "#settings-modal .settings-section > .dock:has(> .dock-identity > h3.jump-echo:only-child)"


def test_actions_keep_their_own_line_above_a_jump_row():
    css = css_text()
    body = css.split(PANE + ":has(+ .pane-tabs-bar) > .dock-actions {", 1)[1].split("}", 1)[0]
    assert "position: static" in body
    assert ":has(+ .pane-tabs-bar) {\n    padding-inline-end" not in css


def test_the_your_data_links_are_a_finger_high_on_touch():
    css = css_text()
    block = css.split("#settings-modal #privacy-your-data { line-height: var(--target-min); }", 1)[1]
    assert block.split("}", 1)[0].strip().endswith("min-height: var(--target-min);")
    #: The button's own padding made it 52px tall on 44px lines, so the two targets overlapped by 8.
    inline = css.split("#settings-modal #privacy-your-data .linklike {", 1)[1].split("}", 1)[0]
    assert "padding-block: 0" in inline


def test_a_reset_beside_a_name_stops_above_the_line_of_help():
    #: 44px tall at 390, its negative margin put it 2.4px into the help below; at 1440 the row stays 22px tall.
    css = css_text()
    for place in ("#settings-modal", "#appearance-panel"):
        rule = css.split(f"{place} .setting-hint-row > .setting-reset {{", 1)[1].split("}", 1)[0]
        assert "margin-block-end: 0" in rule
