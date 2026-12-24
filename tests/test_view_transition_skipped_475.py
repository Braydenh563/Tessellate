"""Source text: a skipped view transition is a browser event no test can raise, so the handlers are read.

L-general-475: going to #/library/bin raised an unhandled "Transition was skipped" twice: a newer render skips
the cross-fade running and its `ready` promise rejects with no handler. The one helper catches all three."""

from __future__ import annotations

from tests._app_js import frontend_text


def test_the_library_cross_fade_handles_a_skipped_transition():
    js = frontend_text("library-render.js")
    call = js[js.index("const fading = fade.startViewTransition(") :]
    call = call[: call.index("\n  }\n")]
    for promise in ("fading.ready", "fading.finished", "fading.updateCallbackDone"):
        assert promise in call
    assert ".catch?.(" in call


def test_the_private_chat_shift_handles_a_skipped_transition():
    js = frontend_text("chat-private.js")
    call = js[js.index("document.startViewTransition(") :]
    call = call[: call.index("function chatPrivateRepaint")]
    assert "[shift.ready, shift.updateCallbackDone]" in call and "promise?.catch(" in call and "shift.finished.catch(" in call


def test_no_other_view_transition_is_started_unguarded():
    import re
    from pathlib import Path

    js_dir = Path(__file__).resolve().parents[1] / "frontend" / "js"
    for path in js_dir.glob("*.js"):
        starts = [m.start() for m in re.finditer(r"\.startViewTransition\(", path.read_text(encoding="utf-8")) ]
        text = path.read_text(encoding="utf-8")
        for at in starts:
            line = text[text.rfind("\n", 0, at) + 1 : text.index("\n", at)]
            #: A space switch holds its transition by name and catches both its promises after the call.
            held = "for (const step of [fade.ready, fade.finished]) step?.catch(() => {});"
            caught = ".catch" in line or (line.strip().startswith("const fade = ") and held in text[at : at + 600])
            assert path.name in {"library-render.js", "tour.js", "chat-private.js"} or caught, f"{path.name}: {line.strip()}"
