"""Source text: a shortcut table that switches tabs and moves focus, which needs the page.

Audit a3: "Jump to search" (slash) never put the caret in the box from any tab (focus was asked
while `switchTab` had not revealed Notes yet), and on the graph it threw you out to Notes."""

from tests._app_js import app_js_text


def test_slash_waits_for_the_switch_and_keeps_the_graph_on_its_own_box() -> None:
    js = app_js_text()
    body = js[js.index("    search: async () => {") :]
    body = body[: body.index("    help: ")]
    assert 'if (tab === "graph") return $("graph-search").focus();' in body
    assert 'await switchTab("notes");' in body
    assert body.index('await switchTab("notes")') < body.index('$("note-search").focus()')
