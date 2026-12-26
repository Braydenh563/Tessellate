"""The picture viewer says how sure the reader was of the text it shows (L-general-3346).

The OCR workspace said "The reader was only 41% sure of this page"; the viewer showed the same words with no sign.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess

import pytest
from sqlalchemy import text

from tessellate.api import reading_sureness, routes_files, routes_files_ocr
from tessellate.core import deps, ocr
from tessellate.core.database import MediaUpload
from tests._app_js import JS_DIR

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def _region(words: str, sure: float, **more) -> dict:
    return {"index": 0, "kind": "text", "text": words, "confidence": sure, "box": {"x": 0, "y": 0, "w": 1, "h": 1}, **more}


@pytest.fixture()
def reader(monkeypatch):
    """Tesseract may be absent here: the reader's answer is a stand-in, its confidence what is under test."""
    regions = [_region("a longer line of text", 40.0), _region("a", 90.0)]
    monkeypatch.setattr(ocr, "extract_regions", lambda path, *a, **k: {"width": 9, "height": 9, "regions": regions})
    return regions


def _picture(client, words="a longer line of text", **more) -> int:
    client.get("/health")
    config = deps.get_config()
    (config.data_dir / "media").mkdir(parents=True, exist_ok=True)
    (config.data_dir / "media" / "scan.png").write_bytes(PNG)
    with deps.get_db().session() as session:
        row = MediaUpload(filename="scan.png", original_name="scan.png", ocr_text=words, **more)
        session.add(row)
        session.commit()
        return row.id


def _sure(client, uid):
    return {r["kind"]: r["sure"] for r in client.get(f"/files/readings?source=upload&id={uid}").json()}


def test_the_stored_reading_says_how_sure_the_reader_was(client, reader):
    uid = _picture(client, vision_ocr_text="the model's words", vision_ocr_model="m")
    assert _sure(client, uid) == {"ocr": None, "vision": None}, "nothing has said yet"
    #: 21 letters at 40 and 1 at 90: a longer section counts for more, as in the workspace.
    assert client.get(f"/media/{uid}/ocr-regions").json()["sure"] == 42.3
    assert _sure(client, uid) == {"ocr": 42.3, "vision": None}


def test_words_put_right_by_hand_are_not_the_readers():
    assert reading_sureness.of("tesseract", [_region("right", 30.0, original="wr0ng")]) is None
    assert reading_sureness.of("edited-tesseract", [_region("right", 30.0)]) is None
    assert reading_sureness.of("reading", [_region("words", 0.0)]) is None


def test_a_documents_pages_each_say_it(client, reader):
    uid = _picture(client)
    routes_files._remember_page_read(("upload", uid), routes_files.OcrPageReadOut(page=2, text="page", model="Tesseract"), "tesseract")
    routes_files_ocr._remember_regions(
        ("upload", uid), 2, routes_files_ocr.OcrRegionsOut(width=1, height=1, regions=[_region("page", 55.0)], source="tesseract")
    )
    body = client.get(f"/media/{uid}/page-reads").json()
    assert body["sure"] == {"2": 55.0}


def test_a_private_pictures_words_are_not_kept_plain_beside_it(client, reader):
    client.headers["X-Auth-Token"] = client.post("/auth/setup", json={"password": "first-pass"}).json()["token"]
    uid = _picture(client)
    with deps.get_db().engine.begin() as conn:
        conn.execute(text("UPDATE media_uploads SET in_private_note = 1"))
    got = client.get(f"/media/{uid}/ocr-regions").json()
    assert got["sure"] == 42.3 and got["regions"], "it is still answered"
    with deps.get_db().engine.connect() as conn:
        kept = conn.execute(text("SELECT regions FROM page_reads")).scalars().all()
    assert not any(kept), "every word of a private picture was in a column that is not sealed"


STUBS = """
const made = [];
const node = () => {
  const el = { children: [], classes: new Set(), own: "" };
  Object.defineProperty(el, "className", { set: (v) => { el.classes = new Set(v.split(" ")); }, get: () => [...el.classes].join(" ") });
  Object.defineProperty(el, "textContent", { set: (v) => { el.own = v; }, get: () => el.own });
  el.classList = { add: (c) => el.classes.add(c), remove: (c) => el.classes.delete(c), contains: (c) => el.classes.has(c),
    toggle: (c, on) => ((on ?? !el.classes.has(c)) ? el.classes.add(c) : el.classes.delete(c)) };
  el.append = (...x) => el.children.push(...x);
  el.appendChild = (x) => { x.parentElement = el; el.children.push(x); return x; };
  el.dataset = {};
  el.replaceChildren = (...x) => { el.children = x; };
  el.before = () => {}; el.setAttribute = () => {}; el.addEventListener = () => {};
  made.push(el);
  return el;
};
const document = { createElement: node };
const window = { openLightbox: Object.assign(() => {}, { parts: {}, readingDelete: node, photoFacts: null }) };
let modelStatus = { tesseract_available: true };
const setLabel = (el, words) => { el.own = words; }, shortModelName = (m) => m, extraNoticeMount = () => {}, toast = () => {};
const setTimeout0 = setTimeout; globalThis.setTimeout = (fn) => setTimeout0(fn, 0);
const asked = [];
const filedLine = () => {};
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_viewer_says_it_and_asks_once_when_nobody_has():
    source = (JS_DIR / "lightbox-info.js").read_text(encoding="utf-8")
    selects = (JS_DIR / "sheets-selects.js").read_text(encoding="utf-8")
    readings = selects[selects.index("function lightboxReadingsFor(") : selects.index("window.lightboxReadingsFor")]
    script = STUBS + readings + """
const apiJson = async (url) => {
  asked.push(url);
  if (url.includes("/meta/")) return { id: 7, ocr_text: "w0rds" };
  if (url.includes("/readings")) return [{ kind: "ocr", page: 0, text: "w0rds", sure: SURE }];
  if (url.includes("ocr-regions")) return { sure: ASKED };
  return null;
};
""" + source + """
const run = async (item, panel = true) => {
  const base = { overlay: { isConnected: true }, items: [item], index: 0, showing: 1, infoWanted: panel, docPageCount: 0,
    docPageRows: new Map(), docPagesRead: new Set(), jobs: () => ({}), actionBtn: node, mediaId: (i) => i.metaId, captionBylineFor: () => "" };
  for (const name of ["info", "doc", "img"]) base[name] = node();
  base.doc.classes.add("hidden");
  const lb = new Proxy(base, { get: (o, k) => (k in o ? o[k] : () => {}) });
  window.openLightbox.photoFacts.take = () => {};
  window.openLightbox.parts.info(lb);
  await lb.hydrate(item, true);
  await new Promise((r) => setTimeout0(r, 20));
  const warn = made.filter((el) => el.classes.has("lightbox-unsure")).at(-1);
  const by = made.filter((el) => el.classes.has("lightbox-byline") && /sure/.test(el.own) && !el.classes.has("hidden")).at(-1);
  made.length = 0;
  return { warn: warn.classes.has("hidden") ? "" : warn.own, by: by?.own || "", regions: asked.splice(0).filter((u) => u.includes("regions")).length };
};
run({ filename: "scan.png", getUrl: () => "/media/scan.png" }, PANEL).then((got) => console.log(JSON.stringify(got)));
"""

    def view(sure, asked, panel="true"):
        code = script.replace("SURE", json.dumps(sure), 1).replace("ASKED", json.dumps(asked), 1).replace("PANEL", panel)
        done = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
        assert done.returncode == 0, done.stderr[-2000:]
        return json.loads(done.stdout.strip().splitlines()[-1])

    low = view(41.2, None)
    assert "41% sure of this text" in low["warn"] and low["by"].endswith("· 41% sure") and low["regions"] == 0
    assert "41% sure" in view(None, 41.2)["warn"], "the text is stored as the picture arrives, its sureness later"
    fine = view(None, 93.0)
    assert fine["warn"] == "" and fine["by"].endswith("· 93% sure") and fine["regions"] == 1
    assert view(None, 41.2, "false")["regions"] == 0, "a closed panel shows no text, so nothing is read for it"


def test_the_viewer_and_the_workspace_call_the_same_text_unsure():
    workspace = re.search(r"OCR_SURE = (\d+)", (JS_DIR / "library-ocr-link.js").read_text(encoding="utf-8"))
    viewer = re.search(r"UNSURE = (\d+)", (JS_DIR / "lightbox-info.js").read_text(encoding="utf-8"))
    assert workspace and viewer and workspace.group(1) == viewer.group(1)


def test_a_new_read_drops_the_old_ones_sureness():
    read = (JS_DIR / "lightbox-read.js").read_text(encoding="utf-8")
    assert "lightboxReadingsFor(row), { sure: null }" in read and 'lb.askSure(item, "upload", id)' in read
