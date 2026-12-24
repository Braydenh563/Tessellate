"""An overtaken showing in the viewer draws nothing (hunt 2026-12-22).

`show()` waits for the file's address, a PDF's page count, its password, its
text and a picture's decode, and nothing checked that the same file was still
the one wanted. Measured with a PDF whose page count took 1.5 s: arrow on to a
picture, and a moment later the picture's title and facts read "manual.pdf".
Going left, right, left drew the same PDF's pages twice.
"""

from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from tests._app_js import JS_DIR


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_a_slow_pdf_does_not_draw_over_the_picture_paged_to_since():
    """Runs the page's own code in node with stubs: no browser runs in this suite."""
    source = (JS_DIR / "lightbox-doc.js").read_text(encoding="utf-8")
    script = (
        """
const node = () => {
  const el = { children: [], style: {}, classes: new Set(), textContent: "", value: "" };
  el.classList = { add: (c) => el.classes.add(c), remove: (c) => el.classes.delete(c), contains: (c) => el.classes.has(c),
    toggle: (c, on) => (on ? el.classes.add(c) : el.classes.delete(c)) };
  el.appendChild = (x) => el.children.push(x);
  el.append = (...x) => el.children.push(...x);
  el.replaceChildren = (...x) => { el.children = x; };
  el.setAttribute = (k, v) => { el[k] = v; };
  el.getAttribute = (k) => el[k];
  el.querySelectorAll = () => [];
  el.querySelector = () => null;
  el.decode = async () => {};
  Object.defineProperty(el, "childElementCount", { get: () => el.children.length });
  return el;
};
const document = { createElement: node };
const window = { openLightbox: { parts: {}, }, matchMedia: () => ({ matches: false }) };
const openLightbox = window.openLightbox;
let modelStatus = null, vaultOpen = true, waiting = [];
const mediaSrc = (u) => u, setLabel = () => {}, nounCount = (n, w) => `${n} ${w}`, extraNoticeMount = () => {};
const apiJson = (url) => url.includes("pdf-info")
  ? new Promise((done) => waiting.push(() => done({ available: true, pages: 3 })))
  : Promise.resolve(null);
"""
        + source
        + """
const tick = () => new Promise((r) => setTimeout(r, 5));
(async () => {
  const known = new Set(["items", "index", "docPageCount", "docPageRows", "docPagesRead", "IMAGE_SUFFIXES", "showing", "player"]);
  const els = {}, base = { index: 0, docPageCount: 0, docPageRows: new Map(), docPagesRead: new Set(), IMAGE_SUFFIXES: /\\.png$/,
    items: [{ filename: "slow.pdf", getUrl: () => "/media/slow.pdf" }, { filename: "pic.png", getUrl: () => "/media/pic.png" }] };
  for (const name of ["img", "broken", "doc", "docBody", "docNote", "pdfPages", "docEdit", "overlay", "actions", "find", "findCount", "info", "infoCaption", "infoCaptionByline", "infoText", "infoByline", "infoFacts", "copyBtn", "openDocBtn", "editFileBtn", "exportTextBtn", "previewHtmlBtn", "readWithAiBtn", "openTabBtn", "copyPictureBtn", "dockPrevBtn", "dockNextBtn", "dock", "stageWrap", "bottom", "docNoteActions"]) base[name] = node();
  let title = "", facts = "";
  base.renderInfo = (item) => { facts = item.filename; };
  base.syncTitle = (item) => { title = item.filename; };
  base.resetDocPages = () => { base.docPageCount = 0; };
  base.loadDocPageReads = async () => {};
  const lb = new Proxy(base, { get: (o, k) => (k in o || known.has(k) ? o[k] : () => {}) });
  window.openLightbox.parts.show(lb);
  lb.show(0); await tick();
  lb.show(1); await tick();
  const paged = title;
  waiting.shift()(); await tick();
  const late = { title, facts, pages: base.docPageCount };
  lb.show(0); await tick(); lb.show(1); await tick(); lb.show(0); await tick();
  waiting.splice(0).forEach((go) => go()); await tick();
  console.log(JSON.stringify({ paged, late, drawn: base.pdfPages.children.length }));
})();
"""
    )
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=30, check=False)
    assert out.returncode == 0, out.stderr
    got = json.loads(out.stdout)
    assert got["paged"] == "pic.png"
    assert got["late"] == {"title": "pic.png", "facts": "pic.png", "pages": 0}, "the late PDF drew over the picture"
    assert got["drawn"] == 3, "the PDF's pages are drawn once"
