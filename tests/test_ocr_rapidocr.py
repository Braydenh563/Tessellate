"""RapidOCR, the reader pictures get by default (L-general-3390; WORLD_CLASS_PLAN row 31 item 97).

It comes with the Windows app and is an optional extra elsewhere (`core/extras.py`'s
"rapidocr" row), never a dependency: nothing imports it at module level, and none of
this suite has it installed. So every test here puts a fake `rapidocr` (or the older
`rapidocr_onnxruntime`) module in `sys.modules` and checks the contract around it:

- RapidOCR reads whenever it is here (the owner, 2026-12-22: reading works with nothing
  installed by hand), and Tesseract when the person prefers it or RapidOCR is not here;
- its lines come back as `extract_text`'s text and `extract_regions`' blocks,
  with the local reader's stable id (`source: "tesseract"`) and its own name;
- the status, the capabilities and `/models/status` say a local reader is
  there, and the messages name the engine that reads.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

from tessellate.core import extras, ocr, ocr_rapid

#: Two lines of a paragraph, a gap, and a tall heading-sized line, in pixels on
#: a 200x100 page. Four corners each, clockwise from top-left, as RapidOCR
#: reports them.
LINES = [
    ([[10, 5], [190, 5], [190, 25], [10, 25]], "A big title", 0.98),
    ([[10, 40], [150, 40], [150, 50], [10, 50]], "first line of a paragraph", 0.9),
    ([[10, 52], [140, 52], [140, 62], [10, 62]], "and its second line", 0.8),
    ([[10, 85], [60, 85], [60, 95], [10, 95]], "footer", 0.7),
]


class _Reader1:
    """The 1.x call: `(result, elapse)`, a list of `[box, text, score]`."""

    calls: list[str] = []

    def __call__(self, path):
        _Reader1.calls.append(path)
        return [[box, text, score] for box, text, score in LINES], [0.1, 0.1, 0.1]


class _Output2:
    def __init__(self):
        self.boxes = [box for box, _, _ in LINES]
        self.txts = tuple(text for _, text, _ in LINES)
        self.scores = tuple(score for _, _, score in LINES)


class _Reader2:
    """The 2.x call: an object with `boxes`, `txts` and `scores`."""

    def __init__(self, params=None):
        pass

    def __call__(self, path):
        return _Output2()


@pytest.fixture
def page(tmp_path: Path) -> Path:
    """A real 200x100 white PNG, written without Pillow: CI installs no
    imaging library, and the reader reads only the page's size from it."""
    import struct
    import zlib

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    width, height = 200, 100
    rows = b"".join(b"\x00" + b"\xff" * (width * 3) for _ in range(height))
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )
    path = tmp_path / "page.png"
    path.write_bytes(png)
    return path


def _install(monkeypatch, module_name: str, reader_cls) -> None:
    module = types.ModuleType(module_name)
    module.RapidOCR = reader_cls
    monkeypatch.setattr(ocr_rapid, "_paths", lambda module, pack: (Path("lines.onnx"), Path("text.onnx"), None))
    monkeypatch.setitem(sys.modules, module_name, module)
    monkeypatch.setattr(ocr_rapid, "_here", lambda name: name in (module_name, "onnxruntime"))
    monkeypatch.setattr(ocr_rapid, "_load_failed", False)  # one test's broken reader is not the next one's
    ocr_rapid.reader.cache_clear()


@pytest.fixture
def no_tesseract(monkeypatch):
    monkeypatch.setattr(ocr, "tesseract_available", lambda: False)
    yield
    ocr_rapid.reader.cache_clear()


def test_nothing_installed_means_no_engine(monkeypatch, no_tesseract):
    monkeypatch.setattr(ocr, "rapidocr_available", lambda: False)
    assert ocr.engine() == "" and not ocr.local_available()
    status = ocr.engine_status()
    assert status["ready"] is False and status["engine"] == "" and status["fix"] == "install"
    assert "RapidOCR" in ocr.unavailable_reason()


@pytest.fixture
def both(monkeypatch):
    """Both engines here, and the settings as a dict the test can fill."""
    _install(monkeypatch, "rapidocr", _Reader2)
    monkeypatch.setattr(ocr, "tesseract_available", lambda: True)
    monkeypatch.setattr(ocr, "packages_available", lambda: True)
    saved: dict[str, str] = {}
    monkeypatch.setattr(ocr, "_preference", lambda name: saved.get(name, ""))
    yield saved
    ocr_rapid.reader.cache_clear()


def test_rapidocr_reads_by_default_even_when_tesseract_is_ready(both):
    assert ocr.rapidocr_available()
    assert ocr.engine() == "rapidocr"
    assert ocr.engine_status()["engine_name"] == "RapidOCR"


def test_tesseract_stays_a_choice(both):
    assert ocr.engine("tesseract") == "tesseract"
    both["ocr_engine"] = "tesseract"
    assert ocr.engine() == "tesseract" and ocr.engine("rapidocr") == "rapidocr"


def test_a_preferred_tesseract_that_is_gone_falls_back_to_rapidocr(both, monkeypatch):
    both["ocr_engine"] = "tesseract"
    monkeypatch.setattr(ocr, "tesseract_available", lambda: False)
    assert ocr.engine() == "rapidocr" == ocr.engine("tesseract")


def test_a_saved_language_rapidocr_cannot_read_keeps_tesseract(both, monkeypatch):
    """Somebody reading Russian with Tesseract today must not lose it to a new default."""
    monkeypatch.setattr(ocr_rapid, "packs_here", list)
    both["ocr_language"] = "deu"
    assert ocr.engine() == "rapidocr"
    both["ocr_language"] = "eng+rus"
    assert ocr.engine() == "tesseract"
    monkeypatch.setattr(ocr_rapid, "packs_here", lambda: [ocr_rapid.ocr_packs.BY_KEY["cyrillic"]])
    assert ocr.engine() == "rapidocr"


def test_a_picture_is_read_once_and_as_the_file_it_is(monkeypatch, no_tesseract, tmp_path):
    """Small and light on dark: the older models wanted both prepared (L703), these read them as they are."""
    pytest.importorskip("PIL")
    from PIL import Image, ImageDraw

    seen = []

    class Seeing(_Reader2):
        def __call__(self, picture):
            seen.append(picture)
            return _Output2()

    path = tmp_path / "small-dark.png"
    image = Image.new("L", (300, 60), 20)
    ImageDraw.Draw(image).text((8, 8), "small print line", fill=240)
    image.save(path)
    _install(monkeypatch, "rapidocr", Seeing)
    assert ocr.extract_text(path)
    assert seen == [str(path)]


def test_rapidocr_reads_when_tesseract_is_not_ready(monkeypatch, no_tesseract, page):
    _install(monkeypatch, "rapidocr_onnxruntime", _Reader1)
    assert ocr.engine() == "rapidocr" and ocr.engine_name() == "RapidOCR"
    status = ocr.engine_status()
    assert status["ready"] is True and status["rapidocr"] is True and status["fix"] == ""
    assert ocr.unavailable_reason() == ""
    text = ocr.extract_text(page)
    assert text.split("\n") == [t for _, t, _ in LINES]


def test_the_reader_is_built_once_per_process(monkeypatch, no_tesseract, page):
    built = []

    class Counting(_Reader1):
        def __init__(self):
            built.append(1)

    _install(monkeypatch, "rapidocr_onnxruntime", Counting)
    ocr.extract_text(page)
    ocr.extract_text(page)
    assert len(built) == 1


def test_regions_group_lines_into_blocks_with_the_local_id(monkeypatch, no_tesseract, page):
    _install(monkeypatch, "rapidocr_onnxruntime", _Reader1)
    out = ocr.extract_regions(page)
    assert out["source"] == "tesseract" and out["engine"] == "rapidocr"
    assert (out["width"], out["height"]) == (200, 100)
    regions = out["regions"]
    # The title, the two-line paragraph joined, and the footer after a gap.
    assert [r["text"] for r in regions] == [
        "A big title",
        "first line of a paragraph\nand its second line",
        "footer",
    ]
    assert regions[0]["kind"] == "heading" and regions[1]["kind"] == "text"
    assert regions[1]["box"] == {"x": 0.05, "y": 0.4, "w": 0.7, "h": 0.22}
    assert regions[1]["confidence"] == 85.0


def test_the_2x_package_and_result_shape_are_read(monkeypatch, no_tesseract, page):
    _install(monkeypatch, "rapidocr", _Reader2)
    assert ocr.engine() == "rapidocr"
    assert ocr.extract_text(page).startswith("A big title\n")
    assert len(ocr.extract_regions(page)["regions"]) == 3


def test_a_page_with_no_text_and_a_failing_reader(monkeypatch, no_tesseract, page):
    class Empty:
        def __call__(self, path):
            return None, None

    _install(monkeypatch, "rapidocr_onnxruntime", Empty)
    assert ocr.extract_text(page) == ""
    assert ocr.extract_regions(page)["regions"] == []

    class Broken:
        def __call__(self, path):
            raise RuntimeError("onnxruntime fell over")

    _install(monkeypatch, "rapidocr_onnxruntime", Broken)
    assert ocr.extract_text(page) is None
    assert ocr.extract_regions(page) is None


def test_it_is_an_optional_extra_and_never_a_dependency():
    by_id = {extra.id: extra for extra in extras.EXTRAS}
    row = by_id["rapidocr"]
    assert row.packages == ("rapidocr", "onnxruntime") and row.module == "rapidocr"
    # In the Vision bundle, and first there: it needs no program beside it.
    assert {b.extras[0] for b in extras.BUNDLES if "rapidocr" in b.extras} == {"rapidocr"}
    root = Path(__file__).resolve().parents[1]
    # Never a requirement line. The "Optional extras" comment block in
    # requirements.txt does name it, as it names every extra
    # (test_failure_remedies), and a comment installs nothing.
    for name in ("requirements.txt", "pyproject.toml"):
        path = root / name
        if path.exists():
            live = [line for line in path.read_text(encoding="utf-8").lower().splitlines() if not line.lstrip().startswith("#")]
            assert not any("rapidocr" in line for line in live), name
    source = (root / "src" / "tessellate" / "core" / "ocr.py").read_text(encoding="utf-8")
    assert "\nimport rapidocr" not in source and "\nfrom rapidocr" not in source


def test_the_routes_say_a_local_reader_is_there(monkeypatch, no_tesseract, client):
    _install(monkeypatch, "rapidocr_onnxruntime", _Reader1)
    caps = client.get("/capabilities").json()
    ocr_caps = caps["features"]["ocr"]
    assert ocr_caps["tesseract"] is True and ocr_caps["engine"] == "rapidocr"
    readers = client.get("/ocr-readers").json()
    assert readers["tesseract"] is True and readers["engine"]["engine_name"] == "RapidOCR"


def test_the_engine_is_chosen_in_settings_and_remembered(monkeypatch, client):
    _install(monkeypatch, "rapidocr", _Reader2)
    monkeypatch.setattr(ocr, "tesseract_available", lambda: True)
    monkeypatch.setattr(ocr, "packages_available", lambda: True)
    answer = client.post("/ocr/engine", json={"engine": "tesseract"})
    assert answer.json()["engine"] == "tesseract"
    status = client.get("/ocr-readers").json()["engine"]
    assert status["prefer"] == "tesseract" and status["tesseract"] is True and status["rapidocr"] is True
    answer = client.post("/ocr/engine", json={"engine": "nonsense"})
    assert answer.status_code == 422
    answer = client.post("/ocr/engine", json={"engine": ""})
    assert answer.json()["engine"] == "rapidocr"
    ocr_rapid.reader.cache_clear()


# --- a failed read is not a picture with no words ------------------------------


class _NoWords:
    def __call__(self, path):
        return None, None


class _FailsToRead:
    def __call__(self, path):
        raise RuntimeError("onnxruntime fell over")


def _stored_upload(session, name: str = "p.png", text: str | None = None) -> int:
    from tessellate.core.database import MediaUpload

    upload = MediaUpload(filename=name, original_name=name, ocr_text=text)
    session.add(upload)
    session.commit()
    upload_id = upload.id
    session.close()
    return upload_id


def _ocr_text(upload_id: int) -> str | None:
    from tessellate.core import deps
    from tessellate.core.database import MediaUpload

    with deps.get_db().session() as check:
        return check.get(MediaUpload, upload_id).ocr_text


@pytest.mark.parametrize("tesseract", [False, True])
@pytest.mark.parametrize("reader, stored", [(_NoWords, ""), (_FailsToRead, None)])
def test_the_background_pass_stores_no_words_and_not_a_failed_read(
    app_state, session, monkeypatch, page, tesseract, reader, stored
):
    """Whether Tesseract happens to be installed says nothing about what RapidOCR read."""
    _install(monkeypatch, "rapidocr_onnxruntime", reader)
    monkeypatch.setattr(ocr, "tesseract_available", lambda: tesseract)
    upload_id = _stored_upload(session)
    ocr.extract_and_store(upload_id, page)
    assert _ocr_text(upload_id) == stored


def test_a_failed_read_is_none_and_no_words_is_empty(monkeypatch, no_tesseract, page):
    _install(monkeypatch, "rapidocr_onnxruntime", _NoWords)
    assert ocr.extract_text(page) == "" == ocr.extract_region_text(page)
    _install(monkeypatch, "rapidocr_onnxruntime", _FailsToRead)
    assert ocr.extract_text(page) is None and ocr.extract_region_text(page) is None


def test_a_private_picture_with_no_words_is_stored_read(app_state, session, monkeypatch, page):
    import contextlib

    from tessellate.core import ocr_private

    upload_id = _stored_upload(session)
    monkeypatch.setattr(
        ocr_private.sealed_files, "for_background", lambda path, token: contextlib.nullcontext((path, lambda: None))
    )
    for answer, stored in ((None, None), ("", "")):
        monkeypatch.setattr(ocr, "extract_text", lambda path, answer=answer: answer)
        ocr_private._HANDED[upload_id] = ("token", _workspace_of(upload_id))
        ocr_private.extract_private_and_store(upload_id, page)
        assert _ocr_text(upload_id) == stored


def _workspace_of(upload_id: int) -> str:
    from tessellate.core import deps
    from tessellate.core.database import MediaUpload

    with deps.get_db().session() as check:
        return check.get(MediaUpload, upload_id).workspace_id


def _upload_picture(client, page: Path) -> int:
    created = client.post(
        "/media/upload", files={"file": ("shot.png", page.read_bytes(), "image/png")}, data={"direct": "true"}
    )
    assert created.status_code == 200, created.text
    return created.json()["id"]


def test_read_again_says_a_failed_read_and_keeps_the_reading(monkeypatch, no_tesseract, client, page):
    upload_id = _upload_picture(client, page)
    client.post(f"/media/{upload_id}/ocr", json={"text": "typed by hand"})
    _install(monkeypatch, "rapidocr_onnxruntime", _FailsToRead)
    answer = client.post(f"/media/{upload_id}/ocr", json={})
    assert answer.status_code == 409 and "couldn't read" in answer.json()["detail"]
    assert _ocr_text(upload_id) == "typed by hand"
    # Finding no words is an answer, and it never wipes a reading that has some.
    _install(monkeypatch, "rapidocr_onnxruntime", _NoWords)
    answer = client.post(f"/media/{upload_id}/ocr", json={})
    assert answer.status_code == 200 and answer.json()["ocr_text"] == "typed by hand"
    client.post(f"/media/{upload_id}/ocr", json={"text": ""})
    assert _ocr_text(upload_id) is None
    answer = client.post(f"/media/{upload_id}/ocr", json={})
    assert answer.status_code == 200
    assert _ocr_text(upload_id) == ""


def test_a_region_and_a_page_say_a_failed_read(monkeypatch, no_tesseract, client, page, tmp_path):
    from tessellate.api import routes_files

    _install(monkeypatch, "rapidocr_onnxruntime", _FailsToRead)
    upload_id = _upload_picture(client, page)
    answer = client.post(
        f"/media/{upload_id}/region-read",
        files={"crop": ("region.png", page.read_bytes(), "image/png")},
        data={"page": "0", "mode": "read", "reader": "rapidocr"},
    )
    assert answer.status_code == 409 and "couldn't read" in answer.json()["detail"]

    monkeypatch.setattr(routes_files.pdfpages, "available", lambda: True)
    monkeypatch.setattr(routes_files.pdfpages, "page_count", lambda path: 1)
    monkeypatch.setattr(routes_files.pdfpages, "render_page", lambda path, index: page.read_bytes())
    monkeypatch.setattr(routes_files.pdfpages, "render_pages", lambda path: [page.read_bytes()])
    pdf = tmp_path / "scan.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    out = routes_files._read_page(pdf, 0, "rapidocr")
    assert out.text == "" and "couldn't read page 1" in out.message

    from fastapi import HTTPException

    from tessellate.core import docview

    monkeypatch.setattr(docview, "extract", lambda path: types.SimpleNamespace(text=""))
    with pytest.raises(HTTPException) as raised:
        routes_files._local_pdf_text(pdf)
    assert raised.value.status_code == 409


def test_an_attachment_read_that_failed_keeps_its_reading(monkeypatch, no_tesseract, page):
    from fastapi import HTTPException

    from tessellate.api import routes_files

    attachment = types.SimpleNamespace(id=1, filename="a.png", ocr_text="kept")
    body = routes_files.AttachmentAnalyseBody(kind="ocr")
    _install(monkeypatch, "rapidocr_onnxruntime", _FailsToRead)
    with pytest.raises(HTTPException) as raised:
        routes_files._read_locally(None, attachment, page, body, True)
    assert raised.value.status_code == 409 and attachment.ocr_text == "kept"


# --- models that will not load ------------------------------------------------


class _WillNotLoad:
    """A damaged model of the right size: there on disk, refused by the runtime."""

    def __init__(self, params=None):
        raise RuntimeError("invalid protobuf")


def test_a_load_failure_is_reported_and_clears_after_a_repair(monkeypatch, no_tesseract, page):
    _install(monkeypatch, "rapidocr", _WillNotLoad)
    assert ocr.rapidocr_available()
    assert ocr.extract_text(page) is None
    assert not ocr.rapidocr_available() and ocr.engine() == ""
    assert "damaged" in ocr.unavailable_reason()
    status = ocr.engine_status()
    assert status["fix"] == "repair" and status["ready"] is False
    assert "Reinstall RapidOCR in Settings, Packages" in ocr.unavailable_reason()
    ocr.forget_load_failure()
    assert ocr.rapidocr_available()


def test_models_that_came_with_the_app_are_repaired_by_installing_it_again(monkeypatch, no_tesseract, page):
    _install(monkeypatch, "rapidocr", _WillNotLoad)
    ocr.extract_regions(page)
    monkeypatch.setattr(ocr_rapid.bundled, "extra_bundled", lambda extra_id: True)
    assert "came with the app are missing or damaged. Install Tessellate again" in ocr.unavailable_reason("rapidocr")


def test_an_installed_tesseract_reads_the_picture_rapidocr_could_not_load_for(monkeypatch, page):
    _install(monkeypatch, "rapidocr", _WillNotLoad)
    monkeypatch.setattr(ocr, "tesseract_available", lambda: True)
    monkeypatch.setattr(ocr, "packages_available", lambda: True)
    monkeypatch.setattr(ocr, "_preference", lambda name: "")
    real_text, real_regions = ocr._read_text, ocr._read_regions

    def text(path, picked, language, modes):
        return "read by tesseract" if picked == "tesseract" else real_text(path, picked, language, modes)

    def regions(path, picked, language):
        return {"engine": "tesseract"} if picked == "tesseract" else real_regions(path, picked, language)

    monkeypatch.setattr(ocr, "_read_text", text)
    monkeypatch.setattr(ocr, "_read_regions", regions)
    assert ocr.extract_text(page) == "read by tesseract"
    assert ocr.engine() == "tesseract"
    ocr.forget_load_failure()
    assert ocr.extract_regions(page) == {"engine": "tesseract"}
    # Named, nothing is substituted for it.
    ocr.forget_load_failure()
    assert ocr.extract_text(page, "rapidocr") is None


def test_the_load_failure_travels_back_from_the_reading_process():
    import pickle

    sent = pickle.loads(pickle.dumps(ocr_rapid.LoadFailed("invalid protobuf")))
    assert isinstance(sent, ocr_rapid.LoadFailed)


def test_an_install_from_packages_forgets_a_load_failure(client, monkeypatch):
    class Done:
        def __init__(self, command, **kwargs):
            self.stdout = []

        def wait(self):
            return 0

    monkeypatch.setattr(extras.subprocess, "Popen", Done)
    monkeypatch.setattr(ocr_rapid, "_load_failed", True)
    extras._run_install(extras.EXTRAS_BY_ID["rapidocr"], reinstall=True)
    assert ocr_rapid._load_failed is False


def test_a_saved_language_that_keeps_tesseract_is_said_where_the_engine_is_chosen(both, monkeypatch):
    """The list there says RapidOCR (nothing was chosen), so the reason Tesseract reads is beside it."""
    monkeypatch.setattr(ocr_rapid, "packs_here", list)
    monkeypatch.setattr(ocr, "installed_languages", lambda: ["eng", "rus"])
    monkeypatch.setattr(ocr, "tesseract_version", lambda: "5")
    monkeypatch.setattr(ocr, "saved_language", lambda: "rus")
    note = "Tesseract reads, because RapidOCR cannot read the language saved for it (Russian)."
    assert ocr.engine_status()["language_note"] == note
    both["ocr_engine"] = "tesseract"
    assert ocr.engine_status()["language_note"] == ""


# --- the older package, and what is stopped before files go --------------------


def _only(monkeypatch, *modules: str) -> None:
    real = extras.importlib.util.find_spec
    hidden = ocr_rapid.MODULES
    monkeypatch.setattr(
        extras.importlib.util,
        "find_spec",
        lambda name, *a: object() if name in modules else (None if name in hidden else real(name, *a)),
    )
    monkeypatch.setattr(ocr_rapid, "_here", lambda name: name in (*modules, "onnxruntime"))


def test_the_older_package_counts_offers_the_upgrade_and_goes_on_remove(monkeypatch):
    row = extras.EXTRAS_BY_ID["rapidocr"]
    _only(monkeypatch, "rapidocr_onnxruntime")
    status = extras._status_row(row)
    assert status["installed"] is True
    assert "older version" in status["caveat"] and "Reinstall" in status["caveat"]
    assert "rapidocr-onnxruntime" in extras._removable_names(row)
    _only(monkeypatch, "rapidocr")
    assert extras._status_row(row)["caveat"] == row.caveat


def test_the_older_package_is_not_said_to_read_the_added_languages(monkeypatch):
    monkeypatch.setattr(ocr_rapid.extra_downloads, "is_installed", lambda pack: True)
    _only(monkeypatch, "rapidocr_onnxruntime")
    assert ocr_rapid.packs_here() == []
    _only(monkeypatch, "rapidocr")
    assert ocr_rapid.packs_here()


@pytest.mark.parametrize("extra_id", ["rapidocr", "ocr", "ocr-lang-greek"])
def test_the_readers_are_stopped_before_their_files_are_removed(monkeypatch, extra_id):
    """Windows cannot delete a library a reading process still has loaded."""
    order: list[str] = []

    class Done:
        def __init__(self, command, **kwargs):
            order.append("pip")
            self.stdout = []

        def wait(self):
            return 0

    monkeypatch.setattr(extras.parse_guard, "stop_all", lambda: order.append("stop"))
    monkeypatch.setattr(extras.subprocess, "Popen", Done)
    monkeypatch.setattr(extras.extra_downloads, "uninstall", lambda extra: order.append("delete"))
    extra = extras.EXTRAS_BY_ID[extra_id]
    (extras._run_download_uninstall if extra.kind == "download" else extras._run_uninstall)(extra)
    assert order[0] == "stop" and len(order) == 2
