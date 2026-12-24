"""Source text: the licence notices and the git ignore are files with no behaviour to call.

The models that come with the app (LEDGER 2900): one pins file, the build-time
fetch that is checked against it, and where the app looks for what was bundled.

The transport is a fake throughout: no test here reaches the network."""

from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tessellate.core import bundled, embedmodels, extras

ROOT = Path(__file__).resolve().parents[1]


def _script():
    spec = importlib.util.spec_from_file_location("fetch_bundled", ROOT / "packaging" / "fetch_bundled.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


fetch_bundled = _script()


def _raw() -> dict:
    return json.loads((ROOT / "src/tessellate/data/bundled_pins.json").read_text(encoding="utf-8"))


def _small_pins(tmp_path: Path) -> tuple[Path, dict[str, bytes]]:
    """The real pins with every file replaced by a few bytes, and those bytes by address."""
    raw, served = _raw(), {}
    for model in raw["models"]:
        pin = bundled.parse_pin(model)
        for entry, pinned in zip(model["files"], pin.files, strict=True):
            body = f"{pin.id}/{pinned.name}".encode()
            entry["size"], entry["sha256"] = len(body), hashlib.sha256(body).hexdigest()
            served[pin.url(pinned)] = body
    path = tmp_path / "pins.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    return path, served


class Transport:
    def __init__(self, served: dict[str, bytes]) -> None:
        self.served, self.asked = served, []

    def __call__(self, url: str):
        self.asked.append(url)
        return io.BytesIO(self.served[url])


# --- the pins -------------------------------------------------------------------


def test_the_pins_name_a_commit_a_hash_and_a_licence_for_every_file():
    pins = bundled.pins()
    assert {name: pin.licence for name, pin in pins.items()} == {
        "bge-small": "MIT", "silero-vad": "MIT", "ocr-lines": "Apache-2.0", "ocr-text": "Apache-2.0"
    }
    for pin in pins.values():
        assert pin.files
        for item in pin.files:
            assert pin.revision in pin.url(item) and pin.url(item).startswith("https://")


def test_the_catalogue_and_the_packages_table_read_the_same_pins():
    bge, vad = bundled.pins()["bge-small"], bundled.pins()["silero-vad"]
    build = embedmodels.build_for("BAAI/bge-small-en-v1.5")
    assert (build.source, build.revision) == (bge.source, bge.revision)
    assert dict(build.sha256) == {build.model_file: bge.file(build.model_file).sha256}
    (download,) = extras.EXTRAS_BY_ID["vad-model"].downloads
    assert (download.url, download.sha256, download.size) == (vad.url(vad.files[0]), vad.files[0].sha256, vad.files[0].size)
    assert vad.version in extras.EXTRAS_BY_ID["vad-model"].version


def test_the_runtime_the_pins_name_is_the_one_the_lock_installs():
    lock = (ROOT / "requirements/extras/semantic.txt").read_text(encoding="utf-8")
    runtime = bundled.runtime()
    for name in ("onnxruntime", "fastembed"):
        assert f"\n{name}=={runtime[name]}" in "\n" + lock, name
    reader = (ROOT / "requirements/extras/rapidocr.txt").read_text(encoding="utf-8")
    assert f"\nrapidocr=={runtime['rapidocr']} " in reader


def test_the_two_locks_one_build_installs_agree_on_every_package_they_share():
    """The Windows build installs both, one after the other: the second must not move what the search
    engine was tried with."""
    pinned = [
        dict(line.split(" ")[0].split("==") for line in (ROOT / f"requirements/extras/{name}.txt").read_text(encoding="utf-8").splitlines() if "==" in line and line[0].isalpha())
        for name in ("semantic", "rapidocr")
    ]
    shared = set(pinned[0]) & set(pinned[1])
    assert "onnxruntime" in shared and "numpy" in shared
    assert {name: pinned[0][name] for name in shared} == {name: pinned[1][name] for name in shared}


def test_only_the_windows_build_carries_the_picture_reader(tmp_path):
    pins, served = _small_pins(tmp_path)
    for system, folders in (("linux", {"meaning", "speech"}), ("windows", {"meaning", "speech", "ocr-lines", "ocr-text"})):
        out = tmp_path / system
        fetch_bundled.fetch_all(out, pins_path=pins, open_url=Transport(served), build_for=system)
        assert {path.name for path in out.iterdir()} == {*folders, "licences"}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("revision", "main"),
        ("source", "../evil"),
        ("host", "example.com"),
        ("folder", "../up"),
        ("pinned_on", "today"),
        ("files", []),
        ("files", [{"name": "../x", "path": "x", "size": 1, "sha256": "a" * 64}]),
        ("files", [{"name": "x", "path": "a/../../x", "size": 1, "sha256": "a" * 64}]),
        ("files", [{"name": "x", "path": "x", "size": 0, "sha256": "a" * 64}]),
        ("files", [{"name": "x", "path": "x", "size": 1, "sha256": "short"}]),
    ],
)
def test_a_pin_that_is_not_a_plain_pin_is_refused(field, value):
    with pytest.raises(ValueError):
        bundled.parse_pin({**_raw()["models"][0], field: value})


# --- the build-time fetch ---------------------------------------------------------


def test_the_build_fetches_every_pinned_file_and_its_licences(tmp_path):
    pins, served = _small_pins(tmp_path)
    transport = Transport(served)
    out = tmp_path / "bundled-models"
    fetch_bundled.fetch_all(out, pins_path=pins, open_url=transport)
    assert (out / "meaning" / "model_optimized.onnx").read_bytes() == b"bge-small/model_optimized.onnx"
    assert (out / "speech" / "silero_vad.onnx").read_bytes() == b"silero-vad/silero_vad.onnx"
    assert {path.name for path in (out / "licences").iterdir()} >= {"BGE-LICENSE.txt", "SILERO-LICENSE.txt", "Apache-2.0.txt"}
    assert sorted(transport.asked) == sorted(served)


def test_a_second_build_reuses_files_that_still_match(tmp_path):
    pins, served = _small_pins(tmp_path)
    out = tmp_path / "bundled-models"
    fetch_bundled.fetch_all(out, pins_path=pins, open_url=Transport(served))
    again = Transport(served)
    (out / "meaning" / "config.json").write_bytes(b"changed")
    fetch_bundled.fetch_all(out, pins_path=pins, open_url=again)
    assert [url.rsplit("/", 1)[-1] for url in again.asked] == ["config.json"]


@pytest.mark.parametrize("body", [b"swapped", b"x" * 5000])
def test_a_file_that_is_not_the_pinned_one_stops_the_build_and_is_not_kept(tmp_path, body):
    pins, served = _small_pins(tmp_path)
    url = next(address for address in served if address.endswith("silero_vad.onnx"))
    out = tmp_path / "bundled-models"
    with pytest.raises(SystemExit, match="silero_vad.onnx"):
        fetch_bundled.fetch_all(out, pins_path=pins, open_url=Transport({**served, url: body}))
    assert not (out / "speech" / "silero_vad.onnx").exists()
    assert not list(out.rglob("*.part"))


def test_the_fetched_files_can_never_be_committed():
    answer = subprocess.run(
        ["git", "check-ignore", "bundled-models/meaning/model_optimized.onnx"], cwd=ROOT, capture_output=True, text=True
    )
    if answer.returncode == 128:
        pytest.skip("not a git checkout")
    assert answer.returncode == 0


# --- where the app looks -------------------------------------------------------------


def _lay_out(root: Path, *, short: str = "") -> Path:
    for pin in bundled.pins().values():
        folder = root / pin.folder
        folder.mkdir(parents=True, exist_ok=True)
        for item in pin.files:
            with (folder / item.name).open("wb") as handle:
                handle.truncate(item.size - (1 if item.name == short else 0))
    return root


def test_a_source_checkout_has_nothing_bundled():
    assert bundled.root() is None
    assert bundled.folder("bge-small") is None and not bundled.extra_bundled("semantic")


def test_a_packaged_build_reads_its_own_folder(tmp_path, monkeypatch):
    _lay_out(tmp_path / "bundled-models")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert bundled.folder("bge-small") == tmp_path / "bundled-models" / "meaning"


def test_a_file_cut_short_makes_the_whole_model_absent(tmp_path, monkeypatch):
    monkeypatch.setenv("TESSELLATE_BUNDLED_MODELS", str(_lay_out(tmp_path, short="tokenizer.json")))
    assert bundled.folder("bge-small") is None
    assert bundled.folder("silero-vad") == tmp_path / "speech"
