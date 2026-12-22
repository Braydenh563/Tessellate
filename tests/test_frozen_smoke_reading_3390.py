"""Source text: the pins a build is checked against are read from their file, as the build reads them.

Reading a picture with nothing installed by hand (L-general-3390), as the build proves it: from the
build folder's own file list, then by the running app with the Offline lock on. Here against stand-in
files and canned answers; the real ones run in package-check.yml and release.yml on Windows."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
#: The native halves as the Windows wheels name them.
NATIVE = (
    "cv2/cv2.pyd", "shapely/lib.cp313-win_amd64.pyd", "pyclipper/_pyclipper.cp313-win_amd64.pyd",
    "onnxruntime/capi/onnxruntime_pybind11_state.pyd",
)
SETTINGS = ("rapidocr/config.yaml", "rapidocr/default_models.yaml")


@pytest.fixture()
def smoke(monkeypatch, tmp_path):
    """The script, with pins whose files are a few bytes each."""
    spec = importlib.util.spec_from_file_location("frozen_smoke", ROOT / "packaging" / "frozen_smoke.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    pins = json.loads(module.fetch_bundled.PINS.read_text(encoding="utf-8"))
    for model in pins["models"]:
        for item in model["files"]:
            item["sha256"] = hashlib.sha256(f"{model['folder']}/{item['name']}".encode()).hexdigest()
    path = tmp_path / "pins.json"
    path.write_text(json.dumps(pins), encoding="utf-8")
    monkeypatch.setattr(module.fetch_bundled, "PINS", path)
    return module


def _build(smoke, folder: Path) -> Path:
    """A build folder with everything the pins and the reader need."""
    inside = folder / "Tessellate" / "_internal"
    for model in json.loads(smoke.fetch_bundled.PINS.read_text(encoding="utf-8"))["models"]:
        for item in model["files"]:
            path = inside / "bundled-models" / model["folder"] / item["name"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"{model['folder']}/{item['name']}", encoding="utf-8")
    for name in (*NATIVE, *SETTINGS):
        path = inside / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
    return inside


def _checked(smoke, folder: Path, system: str = "windows") -> list[str]:
    said: list[str] = []
    smoke.check_files(folder, system, said.append)
    return said


def test_a_whole_build_has_nothing_missing(smoke, tmp_path):
    _build(smoke, tmp_path)
    assert _checked(smoke, tmp_path) == []


@pytest.mark.parametrize(
    "name",
    [*NATIVE, *SETTINGS, "bundled-models/ocr-lines/lines.onnx", "bundled-models/ocr-text/text.onnx", "bundled-models/ocr-text/text.yml"],
)
def test_each_file_reading_a_picture_opens_is_missed_when_it_is_not_there(smoke, tmp_path, name):
    (_build(smoke, tmp_path) / name).unlink()
    assert len(_checked(smoke, tmp_path)) == 1


def test_a_cut_short_model_and_the_parts_left_out_on_purpose_are_said(smoke, tmp_path):
    inside = _build(smoke, tmp_path)
    (inside / "bundled-models/ocr-text/text.onnx").write_text("half", encoding="utf-8")
    (inside / "cv2/opencv_videoio_ffmpeg5100_64.dll").write_text("x", encoding="utf-8")
    (inside / "rapidocr/models").mkdir()
    (inside / "rapidocr/models/PP-OCRv6_det_small.onnx").write_text("x", encoding="utf-8")
    said = " ".join(_checked(smoke, tmp_path))
    assert "text.onnx is not the pinned file" in said and "ffmpeg" in said and "PP-OCRv6_det_small.onnx" in said


def test_a_build_that_carries_no_picture_reader_is_not_asked_for_one(smoke, tmp_path):
    inside = _build(smoke, tmp_path)
    for name in (*NATIVE, *SETTINGS):
        (inside / name).unlink()
    assert _checked(smoke, tmp_path, "linux") == [] and _checked(smoke, tmp_path)


def test_an_empty_folder_fails(smoke, tmp_path):
    assert "no bundled-models folder" in _checked(smoke, tmp_path)[0]


def _read(smoke, monkeypatch, *, bundled=True, text="Zebra crossing\nTotal 48.21") -> tuple[list[str], list]:
    asked: list = []

    def request(base, path, *, method="GET", body=None, token="", timeout=60, raw=None):  # noqa: ANN001, ANN202
        asked.append((method, path, body, raw))
        reply: object = {}
        if path == "/extras":
            reply = {"extras": [{"id": "rapidocr", "bundled": bundled, "installed": True}]}
        elif path == "/media/upload":
            reply = {"id": 7}
        elif path.endswith("/ocr-regions"):
            reply = {"regions": [{"text": text}] if text else [], "message": "RapidOCR isn't installed."}
        return smoke.Reply(200, {}, json.dumps(reply).encode())

    monkeypatch.setattr(smoke, "request", request)
    said: list[str] = []
    smoke.check_reading("http://x", "token", said.append)
    return said, asked


def test_the_picture_is_read_with_the_offline_lock_on(smoke, monkeypatch):
    said, asked = _read(smoke, monkeypatch)
    assert said == []
    order = [(path, (body or {}).get("offline_lock")) for _method, path, body, _raw in asked if path != "/extras"]
    assert order == [("/preferences", True), ("/media/upload", None), ("/media/7/ocr-regions", None), ("/preferences", False)]
    (sent, kind), = [raw for *_, raw in asked if raw]
    assert b"\x89PNG" in sent and kind.startswith("multipart/form-data; boundary=")


@pytest.mark.parametrize(("wrong", "says"), [({"bundled": False}, "did not come with the app"), ({"text": ""}, "RapidOCR isn't installed")])
def test_a_reader_that_is_not_there_or_reads_nothing_fails(smoke, monkeypatch, wrong, says):
    said, _asked = _read(smoke, monkeypatch, **wrong)
    assert said and says in said[0]


@pytest.mark.parametrize(("system", "reads"), [("windows", True), ("linux", False)])
def test_only_the_build_that_carries_it_is_asked_to_read(smoke, monkeypatch, system, reads):
    monkeypatch.setenv("TESSELLATE_BUNDLE_FOR", system)
    assert smoke.reads_pictures() is reads
