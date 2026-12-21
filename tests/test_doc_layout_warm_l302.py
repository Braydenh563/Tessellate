"""Source text: whether a frame paints between two synchronous DOM steps needs a real browser frame clock, which pytest has none of.

L-documents-302: the Documents tab is laid out in an idle slot, so the first open does not style it.
"""

from pathlib import Path
from tests._app_js import frontend_text


def _warm():
    js = frontend_text("library-contents-more.js")
    return js[js.index("function libraryWarmDocEngine") :].split("\n}\n", 1)[0]


def test_the_tab_is_shown_out_of_flow_and_hidden_again_in_one_synchronous_step():
    warm = _warm()
    step = warm[warm.index('$("tab-documents")') :]
    # Replace, read layout, replace back: no await between, so no frame paints the tab.
    assert step.index('replace("hidden", "doc-layout-warm")') < step.index("getBoundingClientRect()") < step.index('replace("doc-layout-warm", "hidden")')
    assert "await" not in step.split('replace("doc-layout-warm", "hidden")', 1)[0]


def test_it_runs_after_the_engine_and_only_while_the_tab_is_hidden_and_once():
    warm = _warm()
    assert warm.index("ensureDocEditor()") < warm.index("loadDocTypeTable()") < warm.index("doc-layout-warm")
    assert 'classList.contains("hidden")' in warm and "laidOut" in warm


def test_the_warm_class_is_invisible_out_of_flow_and_unclickable():
    css = Path("frontend/css/library-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index("#tab-documents.doc-layout-warm") :].split("}", 1)[0]
    for declaration in ("position: fixed", "visibility: hidden", "pointer-events: none"):
        assert declaration in rule


def test_each_warm_step_waits_for_still_hands_l_mindmap_48():
    """L-mindmap-48: the warm's 180 ms editor step landed in the first frame of a map pan opened from the Library.
    Each idle step now waits until no button is held and nothing was pressed, wheeled or typed for libraryWarmQuiet.quietMs,
    and the listeners that tell it go when the warm is done."""
    js = frontend_text("library-contents-more.js")
    warm = _warm()
    assert "libraryWarmQuiet.down" in warm and "libraryWarmQuiet.quietMs - since" in warm
    assert "libraryWarmQuiet.listen(true)" in warm and ".finally(() => libraryWarmQuiet.listen(false))" in js
    quiet = js[js.index("libraryWarmDocEngine.quiet = {") :].split("\n};\n", 1)[0]
    for kind in ("pointerdown", "pointerup", "pointercancel", "wheel", "keydown"):
        assert f'"{kind}"' in quiet
    assert "passive: true" in quiet and "capture: true" in quiet
