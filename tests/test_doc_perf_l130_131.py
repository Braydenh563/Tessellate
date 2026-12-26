"""Source text: the costs these keep out (a Mermaid layout on reopen, a scan per key) only show as
main-thread time at 4x CPU in a browser, which pytest cannot drive; the prune rule runs in node.

L-documents-130: a drawn diagram is kept in IndexedDB across reloads and the lock empties that store.
L-documents-131: a key in a long document neither rebuilds the findings' signature string, nor reads the
text of findings off screen, nor has the scroll lock's observer scan the editor's own lines.
Measured numbers are in the commit messages (sweeps dgm130.js and type131.js, 4x CPU).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest

from tests._app_js import FRONTEND_DIR, frontend_text

DRAW = frontend_text("mermaid-draw.js")


def _prune(rows, cap):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    region = DRAW[DRAW.index("// MERMAID-DISK-BEGIN") : DRAW.index("// MERMAID-DISK-END")]
    assert "document." not in region and "window." not in region
    body = f"{region}\nconsole.log(JSON.stringify(mermaidDiskPrune({json.dumps(rows)}, {cap})));"
    out = subprocess.run([node, "-e", body], capture_output=True, text=True, check=True, timeout=30)
    return json.loads(out.stdout)


def test_disk_cache_drops_the_ones_used_longest_ago():
    rows = [["a", 30], ["b", 10], ["c", 20], ["d", 40]]
    assert _prune(rows, 2) == ["b", "c"]
    assert _prune(rows, 4) == []
    assert _prune(rows, 9) == []


def test_a_request_asks_the_disk_before_the_frame_and_keeps_what_was_drawn():
    request = DRAW[DRAW.index("function mermaidRequest(") : DRAW.index("function mermaidDrawn(")]
    assert request.index("mermaidDisk.get(key)") < request.index("mermaidDrawn(source")
    assert "mermaidEnsureFrame" not in request
    drawn = DRAW[DRAW.index("function mermaidDrawn(") : DRAW.index("// --- the figure")]
    assert "mermaidDisk.put(key, result)" in drawn
    #: Only a drawn picture is kept: a refusal or a timeout is never written to disk.
    assert drawn.index("if (result.svg)") < drawn.index("mermaidDisk.put")


def test_the_lock_empties_the_kept_pictures():
    vault = frontend_text("vault-unlock.js")
    settle = vault[vault.index("async function settleOpenEdits") : vault.index("async function keepTypedWords")]
    assert "dropHistories();" in settle
    drop = vault[vault.index("function dropHistories()") : vault.index("async function settleOpenEdits")]
    assert 'indexedDB.deleteDatabase("memorymap-mermaid")' in drop
    keep = vault[vault.index("async function keepTypedWords") :]
    assert "await settleOpenEdits();" in keep[: keep.index("const found = typedFields()")]
    assert '"memorymap-mermaid"' in DRAW
    assert "onversionchange" in DRAW


def test_a_key_reads_only_findings_on_screen_and_builds_no_signature():
    view = frontend_text("documents-view.js")
    build = view[view.index("function build(view) {") : view.index("docFindingsPluginCache = ViewPlugin")]
    assert build.index("visibleRanges.some") < build.index("doc.sliceString")
    assert "sig()" not in build
    assert "docProse.painted = docProseFound" in build
    prose = frontend_text("documents-prose-check.js")
    remap = prose[prose.index("remap(changes) {") : prose.index("sig(list")]
    assert "this.painted === was" in remap


def test_the_scroll_lock_observer_skips_the_editor():
    panes = frontend_text("settings-panes.js")
    touches = panes[panes.index("const touchesOverlay") : panes.index("bodyNodesAdded.watch.push(")]
    assert touches.index('closest(".cm-editor")') < touches.index("OVERLAY_SELECTOR")


def _node(body):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    out = subprocess.run([node, "-e", body], capture_output=True, text=True, check=True, timeout=60)
    return json.loads(out.stdout)


def test_a_very_long_paragraph_is_parsed_inline_only_at_its_start():
    """A 90,000-character paragraph was re-parsed inline whole on every key (33 long tasks in
    31 keys at 4x); past 10,000 characters its text is plain, and short paragraphs are untouched."""
    load = frontend_text("documents-cm-load.js")
    start = load.index("extensions: [{ remove:")
    #: The list names the shortcode parser (audit b2), so it comes with it.
    shortcode = re.search(r"const shortcode = \{.*?\n *\};\n", load, re.S)[0]
    ext = load[start + len("extensions: ") : load.index("\n", start)].rstrip().rstrip(",")
    vendor = json.dumps(str(FRONTEND_DIR / "vendor/codemirror/codemirror.min.js"))
    body = f"""
const src = require("fs").readFileSync({vendor}, "utf8");
global.window = global; global.self = global;
const CM = new Function(src + ";return CM6;")();
{shortcode}
const lang = CM.markdown.markdown({{ base: CM.markdown.markdownLanguage, extensions: {ext} }}).language;
const strong = (t) => {{ let n = 0; lang.parser.parse(t).iterate({{ enter: (x) => {{ if (x.name === "StrongEmphasis") n++; }} }}); return n; }};
console.log(JSON.stringify([strong("a **bold** word\\n\\nand **two** here"), strong("**early** " + "word ".repeat(4000) + "**late** end")]));
"""
    assert _node(body) == [2, 1]


def test_trigger_and_completion_reads_only_the_tail_of_a_long_line():
    fill = frontend_text("documents-prose-fill.js")
    fn = fill[fill.index("const DOC_FILL_LINE_WORDS") : fill.index("return null;\n}", fill.index("function docFillToken")) + 14]
    long = "w " * 50000
    body = f"""{fn}
const long = "w ".repeat(50000);
console.log(JSON.stringify([docFillToken(long + ":smi", ""), docFillToken(":smi", ""), docFillToken(long + "lorem3", ""), docFillToken("today", "")]));
"""
    emoji, short, lorem, today = _node(body)
    assert emoji == {"kind": "emoji", "start": len(long), "query": "smi"}
    assert short["start"] == 0 and lorem["count"] == 3 and today["kind"] == "today"
    complete = frontend_text("documents-complete.js")
    frag = complete[complete.index("function docWordFragment(") : complete.index("return { start: line.from + skip")]
    assert "upto.slice(skip)" in frag and "upto.lastIndexOf(\"[[\")" in frag
    tables = frontend_text("documents-tables.js")
    row = tables[tables.index("function docTableRowLike(") :]
    assert row.index('text.includes("|")') < row.index("docTableSplitRow(text)")


def test_the_diagram_frame_is_sandboxed_without_its_origin(client):
    """A same-origin frame shared the app's main thread: a cold 40-box flowchart was one 1.1 s task
    at 4x CPU. Sandboxed without `allow-same-origin` it runs in another process where the browser
    isolates sites (dgm130.js with site isolation: longest task 1,111 -> 113 to 150 ms)."""
    assert 'frame.setAttribute("sandbox", "allow-scripts")' in DRAW
    assert "allow-same-origin" not in DRAW
    assert 'mermaidState.frame.contentWindow, "null")' in DRAW
    frame_js = frontend_text("mermaid-frame.js")
    assert "const APP_ORIGIN = new URL(location.href).origin;" in frame_js
    assert "location.origin" not in frame_js
    assert client.get("/mermaid-frame").headers["content-security-policy"].startswith("sandbox allow-scripts;")
    for path in ("/vendor/mermaid/mermaid.min.js", "/js/mermaid-frame.js"):
        assert client.get(path).headers["cross-origin-resource-policy"] == "cross-origin", path
    assert client.get("/js/mermaid-draw.js").headers["cross-origin-resource-policy"] == "same-origin"
