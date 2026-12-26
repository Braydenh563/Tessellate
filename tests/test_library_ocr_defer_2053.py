"""Source text: which scripts load where is bundle text, driven separately in Chromium. The Library list no longer carries six of its seven library-ocr files (L-ui-modernisation-2053).

`library-ocr-reads.js` (the list's read-state helpers) stays in `libraryList` and
`library`; live, regions, pages, workspace, readers, tools and edit are the `libraryOcr`
bundle, fetched on the first read or reader open through stand-ins
(lazy-entries.js). Three things keep that honest, each read here:

- no file that stays names a symbol the six define, unless it is a stand-in;
- what the list needs at render time (the tile's OCR steps, the reading badge,
  the selection map) is defined in a file that stays;
- the Library list's boot bytes are under what the seven files cost together.
"""

from __future__ import annotations

import re

from tessellate.api.asset_strip import strip_js_comments
from tests import test_lazy_bundle_calls as bundles

JS = bundles.FRONTEND / "js"
DEFERRED = [f"library-ocr-{part}.js" for part in (
    "live", "regions", "text", "link", "correct", "actions", "pages", "workspace", "readers", "tools", "edit", "wire")]
#: Called from a file that stays, so each is a stand-in (lazy-entries.js).
ENTRY_POINTS = ["openOcrWorkspace", "openPageReader", "ocrLoadPage", "ocrOfferBinUndo", "ocrBinField",
                "ocrCleanLoops", "analyseMediaRow"]


def _code(name: str) -> str:
    return strip_js_comments((JS / name).read_text(encoding="utf-8"))


def test_bundles_hold_reads_only_and_libraryocr_holds_the_six():
    lazy = bundles._lazy_files()
    for bundle in ("libraryList", "library", "boards"):
        assert "library-ocr-reads.js" in lazy[bundle], bundle
        for name in DEFERRED:
            assert name not in lazy[bundle], (bundle, name)
    #: The six come after the list: they call into library.js and library-docs-images.js. The workspace's page field
    #: is a `valueField`, which the list itself does not draw.
    assert lazy["libraryOcr"] == [*lazy["libraryList"], "value-field.js", *DEFERRED]


def test_every_entry_point_has_a_stand_in():
    text = (JS / "lazy-entries.js").read_text(encoding="utf-8")
    block = re.search(r"installStandIns\(\{\s*libraryOcr: \[(.*?)\]", text, re.S)
    assert block, "no libraryOcr stand-in table in lazy-entries.js"
    assert sorted(re.findall(r'"(\w+)"', block.group(1))) == sorted(ENTRY_POINTS)


def test_no_staying_file_names_a_deferred_symbol_except_a_stand_in():
    defs = set()
    for name in DEFERRED:
        code = _code(name)
        defs |= set(re.findall(r"^(?:async\s+)?(?:function\*?|const|let|var|class)\s+([A-Za-z_$][\w$]*)", code, re.M))
        defs |= set(re.findall(r"^window\.([\w$]+)\s*=", code, re.M))
    staying = [p.name for p in JS.glob("*.js") if p.name not in DEFERRED]
    bad = []
    for name in staying:
        code = _code(name)
        for sym in defs - set(ENTRY_POINTS):
            if re.search(r"(?:(?<![\w$.])|(?<=window\.))" + re.escape(sym) + r"(?![\w$])", code):
                # A file that also defines the symbol is its own.
                if re.search(r"^(?:async\s+)?(?:function\*?|const|let|var|class)\s+" + re.escape(sym) + r"\b", code, re.M):
                    continue
                bad.append((name, sym))
    assert not bad, bad


def test_the_lists_render_time_pieces_live_in_reads():
    reads = _code("library-ocr-reads.js")
    for sym in ("libraryMediaSelection", "mediaReading", "mediaHasBeenRead",
                "mediaReadingSummary", "ocrRailKey", "ocrSiblingCache", "ocrTileSteps"):
        assert re.search(r"^(?:function|const|let) " + sym + r"\b", reads, re.M), sym
    assert "...ocrTileSteps" in _code("library.js")
    assert "ocrStageRead.tile" not in _code("library.js")
    for name in DEFERRED:
        assert not re.search(r"^(?:function|const|let) (?:libraryMediaSelection|mediaReading\w*|mediaHasBeenRead|ocrRailKey|ocrSiblingCache)\b",
                             _code(name), re.M), name


def test_library_list_boot_bytes_dropped():
    lazy = bundles._lazy_files()
    def size(n):
        return (JS / n).stat().st_size

    kept = sum(size(f) for f in lazy["libraryList"] if f.endswith(".js"))
    assert kept <= 756024 - 190_000, kept  # measured before: 756,024 bytes of JS
