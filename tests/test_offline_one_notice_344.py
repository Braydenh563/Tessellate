"""L-ui-modernisation-344: a lazy-load failure while offline raises no toast; it is said once on return."""

from __future__ import annotations

from tests._app_js import frontend_text

SRC = frontend_text("lazy-entries.js")


def test_lazy_failure_quiet_offline_and_said_on_return():
    body = SRC.split("function lazyLoadFailed(")[1].split("\n}\n")[0]
    assert body.index("navigator.onLine === false") < body.index("toast(")
    assert 'window.addEventListener("online"' in SRC and "Back online." in SRC
