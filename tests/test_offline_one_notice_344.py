"""Source text: the offline state cannot be driven here, so the guard is read from the function body.

L-ui-modernisation-344: a lazy-load failure while offline raises no toast; the Offline pill already says so."""

from __future__ import annotations

from tests._app_js import frontend_text

SRC = frontend_text("lazy-entries.js")


def test_lazy_failure_quiet_offline():
    body = SRC.split("function lazyLoadFailed(")[1].split("\n}\n")[0]
    assert body.index("!navigator.onLine") < body.index("toast(")
