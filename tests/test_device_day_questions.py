"""The Windows checks answer a second start's question before they open Settings.

CI, 2027-01-02: installed-pin opened Settings by script under "Keep a console window open", and waited 30 s for a
button the question lay over."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from tests._app_js import frontend_text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packaging"))
import device_day  # noqa: E402


class _Page:
    """A page with `up` questions on it, and one more that comes up while Settings opens when `late`."""

    def __init__(self, up: int, late: bool) -> None:
        self.up, self.late, self.did = up, late, []

    def locator(self, selector):  # noqa: ANN001, ANN201
        assert selector == ".confirm-overlay"
        return self

    last = property(lambda self: self)

    def count(self) -> int:
        return self.up

    def get_by_role(self, role, name):  # noqa: ANN001, ANN201
        assert role == "button" and name is device_day.QUESTION_NO
        return self

    def click(self) -> None:
        self.up -= 1
        self.did.append("answered")

    def evaluate(self, script, arg=None):  # noqa: ANN001, ANN201
        if "openSettingsModal" in script:
            assert not self.up, "Settings opened under a question"
            self.did.append("settings")
            self.up += self.late
        else:
            assert not self.up, "the control was looked for under a question"

    def wait_for_selector(self, *_args, **_kwargs) -> None:
        return None


def test_a_question_is_answered_before_settings_and_once_more_after():
    for up, late, did in ((0, False, ["settings"]), (1, False, ["answered", "settings"]), (0, True, ["settings", "answered"])):
        page = _Page(up, late)
        device_day.settings(page, "account", "account-pin-forget")
        assert page.did == did


def test_every_question_of_a_second_start_has_a_button_the_checks_know():
    asked = frontend_text("onboarding.js").split("async function maybeShowConsoleViewIntro()")[1]
    labels = re.findall(r'cancelLabel: "([^"]+)"', asked)
    assert len(labels) == 2 and all(device_day.QUESTION_NO.match(label) for label in labels)
