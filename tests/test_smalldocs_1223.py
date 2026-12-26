"""Source text: the faults are in browser code that needs a DOM; the pure parts run under node, each row measured in the app."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def run_node(code: str) -> str:
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    done = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=60, cwd=ROOT)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def test_a_new_documents_first_save_keeps_no_empty_version(client):
    """L-ui-modernisation-3082: Restore of an empty version blanks the page."""
    made = client.post("/documents", json={"title": "T", "content": ""}).json()
    client.put(f"/documents/{made['id']}", json={"content": "Milk and eggs"})
    assert client.get(f"/documents/{made['id']}/revisions").json() == []


def test_the_live_view_quotes_only_the_lines_print_does():
    """L-ui-modernisation-3083: a plain line under `> Milk` was drawn quoted while editing only."""
    source = (ROOT / "frontend/js/documents-cm.js").read_text(encoding="utf-8")
    lines = source[source.index("  function* docQuoteLines"):].split("\n  }\n")[0] + "\n  }"
    js = """
    const text = "> Milk\\nEggs";
    const lineAt = (at) => { const from = text.lastIndexOf("\\n", at - 1) + 1; const to = text.indexOf("\\n", from);
      const end = to < 0 ? text.length : to; return { from, to: end, text: text.slice(from, end) }; };
    """ + lines + "\nconsole.log(JSON.stringify([...docQuoteLines({ lineAt }, { from: 0, to: text.length })].map((l) => l.from)));"
    assert run_node(js) == "[0]"


@pytest.mark.parametrize("answer, text", [("why %% this", "==Milk== %%why % % this%% and eggs"), ("", "Milk and eggs")])
def test_comment_asks_for_the_remark_and_writes_nothing_on_cancel(answer, text):
    """L-ui-modernisation-3080: Comment wrote `==words== %%%%` into the sentence and showed no box to type in."""
    source = (ROOT / "frontend/js/documents-comments.js").read_text(encoding="utf-8")
    body = "async function docAnnotateSelection" + source.split("async function docAnnotateSelection")[1].split("\n  }\n")[0] + "\n}"
    js = f"""
    const surface = {{ text: "Milk and eggs", selection: () => ({{ from: 0, to: 4 }}), setSelectionRange() {{}} }};
    const asSurface = (b) => b, toast = () => {{}}, finishMarkdownEdit = () => {{}};
    const promptDialog = async () => {answer!r};
    const docReplaceRange = (s, from, to, put) => {{ s.text = s.text.slice(0, from) + put + s.text.slice(to); }};
    {body}
    docAnnotateSelection(surface).then(() => console.log(surface.text));
    """
    assert run_node(js) == text


def test_a_missing_picture_is_not_asked_for_again_at_every_redraw():
    """L-documents-3700: 86 requests for one absent picture in one scroll."""
    source = (ROOT / "frontend/js/documents-cm-widgets.js").read_text(encoding="utf-8")
    widget = "const failedPictures" + source.split("const failedPictures")[1].split("\n    //: **A bullet's dash")[0]
    js = """
    let asked = 0, fail;
    class WidgetType {}
    const imageOptionsFromAlt = () => ({}), imageLayout = { isVideo: () => false }, imageApplyOptions = (e) => e;
    const mediaSrc = (s) => s, replaceMissingMedia = { tile: () => "gone" };
    const document = { createElement: () => ({ set src(v) { asked += 1; }, addEventListener: (n, f) => { fail = f; }, appendChild() {}, dataset: {} }) };
    """ + widget + """
    new DocImageWidget("/nope.png", "p", true).toDOM({}); fail();
    for (let i = 0; i < 5; i += 1) new DocImageWidget("/nope.png", "p", true).toDOM({});
    console.log(asked);
    """
    assert run_node(js) == "1"


def test_connections_count_the_documents_and_files_a_note_names(client):
    """L-general-4811: a note showing a document in place said "Nothing is joined to this note yet"."""
    doc = client.post("/documents", json={"title": "Trip plan", "content": "## Flights\n"}).json()
    note = client.post("/entries", json={"content": "![[Trip plan]] see [[Trip plan#Flights]] and ![[ticket]]"}).json()
    other = client.post("/entries", json={"content": "Booking"}).json()
    client.post(f"/entries/{other['id']}/files", files={"file": ("ticket.txt", b"seat 12", "text/plain")})
    found = client.get(f"/entries/{note['id']}/connections").json()
    assert [d["id"] for d in found["documents"]] == [doc["id"]]
    assert [f["original_name"] for f in found["files"]] == ["ticket.txt"]
    assert found["total"] == 2


def test_the_composers_offline_action_lines_up_with_its_sentence_on_a_phone():
    """L-ui-modernisation-3102: at 390 the sentence started at x 49 and its frameless action's label at x 62. The action has
    its frame in every place since 2026-12-26 (one notice, one drawing), so the frame starts where the words do, with no pull."""
    css = (ROOT / "frontend/css/offline-split-lazy.css").read_text(encoding="utf-8")
    phone = css.split("@media (max-width: 599.98px)")[1]
    rule = phone.split(".ai-offline-note.notice > .ai-offline-split {")[1].split("}")[0]
    assert "justify-self: start;" in rule and "margin-inline-start: 0;" in rule
    assert ".chat-dock" not in css


def test_the_assistants_mode_strip_shares_its_row_with_nothing():
    """L-documents-3290: a second '?' beside it left the Edit/Ask strip 34px short of the verbs."""
    html = (ROOT / "frontend/surfaces/documents.html").read_text(encoding="utf-8")
    assert "doc-ai-mode-row" not in html
    head = html[html.index('id="doc-ai-title"'):html.index('id="doc-ai-history"')]
    assert 'data-help-for="doc-ai-mode-help"' in head


def test_the_open_page_keeps_a_floor_at_very_large_text():
    """L-ui-modernisation-3101: at 200% text the page under the dock was 65px, or nothing at 600 wide."""
    css = (ROOT / "frontend/css/04-chat-dock-appearance.css").read_text(encoding="utf-8")
    assert "min-height: min(9rem, 35vh);" in css.split("\n#doc-panes {")[1].split("\n}")[0]
    #: The page scrolls down; `hidden auto` is that and no sideways (test_doc_main_no_sideways_8502).
    assert "overflow: hidden auto;" in css.split("\n.doc-main {")[1].split("\n}")[0]


@pytest.mark.parametrize("ident, word", [("wb-copy-style", "Copy"), ("wb-paste-style", "Paste"), ("wb-reset-style", "Reset")])
def test_the_style_buttons_in_the_selections_menu_say_what_they_do(ident, word):
    """L-ui-modernisation-3162 (first half): copy and paste style were icons with no words."""
    html = (ROOT / "frontend/surfaces/library.html").read_text(encoding="utf-8")
    button = html.split(f'id="{ident}"')[1].split("</button>")[0]
    assert "icon-only" not in button and button.endswith(f"</i> {word}")


def test_4200_a_chat_answer_prints_and_shares_the_notes_loader():
    """A note already printed (6610750e); the answer had only Word. Source test: the menu and dialog need a DOM."""
    turn = (ROOT / "frontend/js/chat-turn.js").read_text(encoding="utf-8")
    skills = (ROOT / "frontend/js/skills.js").read_text(encoding="utf-8")
    assert "Print this answer, or save it as a PDF" in turn and "downloadBlob.printText(" in turn
    assert "downloadBlob.printText = async (title, markdown)" in skills
    assert "downloadBlob.printText(...(await downloadBlob.notes(ids)))" in skills


def test_3106_an_evidence_passage_starts_under_its_title():
    src = (ROOT / "frontend/js/citation-peek.js").read_text(encoding="utf-8")
    cut = src[src.index("  function citationTitleEnd"):src.index("  //: When, said as which date")]
    places = (ROOT / "frontend/js/chat-attach.js").read_text(encoding="utf-8")
    cut += places[places.index("function textPlace("):places.index("//: A toggle that is on says so")]
    out = run_node(
        "const CITATION_PEEK_CONTEXT = 90; const plainText = (s) => s.replace(/^#+ /gm, '').replace(/\\s+/g, ' ').trim();\n"
        + cut
        + "const t = '# Sourdough care\\nThe starter is fed at seven.';\n"
        + "const r = citationPeekText(t, 0, t.length, 'Sourdough care'); console.log(r.before + r.passage + r.after);"
    )
    assert out.strip() == "The starter is fed at seven."


def test_3106_grounded_in_does_not_repeat_the_source_cards():
    """The two lists are one (L-chat-8500): a note listed with its line leaves the Sources panel."""
    kit = (ROOT / "frontend/js/answer-kit.js").read_text(encoding="utf-8")
    assert "all.filter((s) => s.url || !cited.has(Kit.citeKey(s.kind, s.id)))" in kit
    assert "dataset.cite = " in (ROOT / "frontend/js/answer-sources.js").read_text(encoding="utf-8")
