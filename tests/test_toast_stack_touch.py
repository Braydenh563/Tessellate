"""Source text: which state opens the stacked notices is a CSS rule, and pytest has no layout engine.

On a phone the first tap on a notice's button set hover before its click, "+1 more" became "All notifications", the
front card grew 48px and the press landed beside the button (measured at 390 with touch: two taps, none taken)."""

from __future__ import annotations

from tests._css_paths import CSS_DIR

FORMS = (CSS_DIR / "01-forms-settings.css").read_text(encoding="utf-8")


def test_a_tap_does_not_open_the_stack_on_touch():
    touch = FORMS.split("On touch the stack opens", 1)[1].split("/*", 1)[0]
    assert "@media (hover: none)" in touch
    closed = ":not(:has(:focus-visible, .toast-more-open:focus)) "
    assert closed + ".toast.is-behind {" in touch and closed + ".toast-more-folded {" in touch and closed + ".toast-more-rest" in touch
