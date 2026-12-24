"""Source text: a build recipe (spec, workflow, installer script) runs only on a build machine.

What the builds carry (LEDGER 2900): the engine whole, the models fetched and
checked, the notices beside them. The specs are read as text and the collector is
run on stand-in packages; the real build is packaging/frozen_smoke.py's to prove."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPECS = [ROOT / "packaging" / name / "tessellate.spec" for name in ("linux", "windows")]
WORKFLOWS = [ROOT / ".github" / "workflows" / name for name in ("release.yml", "package-check.yml")]
LOCK = "requirements/extras/semantic.txt"


def _module():  # noqa: ANN202
    spec = importlib.util.spec_from_file_location("bundled_engine", ROOT / "packaging" / "bundled_engine.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("spec", SPECS, ids=lambda path: path.parent.name)
def test_the_spec_carries_the_engine_and_the_models(spec):
    text = spec.read_text(encoding="utf-8")
    assert "ENGINE = bundled_engine.collect(REPO_ROOT)" in text
    for use in ("*ENGINE.datas", "ENGINE.binaries", "*ENGINE.hiddenimports"):
        assert use in text
    excluded = text[text.index("excludes=[") : text.index("cipher=block_cipher,\n    noarchive")]
    assert '"fastembed"' not in excluded and '"onnxruntime"' not in excluded
    assert '"torch"' in excluded and '"sentence_transformers"' in excluded


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda path: path.name)
def test_every_build_fetches_the_models_and_installs_the_locked_engine_first(workflow):
    text = workflow.read_text(encoding="utf-8")
    builds = [m.start() for m in re.finditer(r"pyinstaller packaging/", text)]
    assert builds
    for start in builds:
        job = text[: start]
        job = job[job.rindex("actions/setup-python") :]
        assert "python packaging/fetch_bundled.py" in job
        assert f"pip install --require-hashes --no-deps -r {LOCK}" in job


def test_the_lock_names_become_whole_packages():
    """An extra installed later (dictation, reading documents) imports these too, and
    the bundle's copy is found first: half a package would break it."""
    names = _module().distributions(ROOT)
    assert {"fastembed", "onnxruntime", "tokenizers", "huggingface-hub", "numpy", "tqdm"} <= set(names)


def test_the_windows_build_carries_the_picture_reader_and_the_linux_one_does_not():
    names = set(_module().distributions(ROOT, "windows")) - set(_module().distributions(ROOT, "linux"))
    assert names == {"rapidocr", "opencv-python-headless", "shapely", "pyclipper", "omegaconf", "colorlog", "six"}
    for workflow in WORKFLOWS:
        text = workflow.read_text(encoding="utf-8")
        job = text[: text.index("pyinstaller packaging/windows/")]
        assert "pip install --require-hashes --no-deps -r requirements/extras/rapidocr.txt" in job


def test_what_reading_never_uses_is_left_out_of_the_build():
    """The package's own 31 MB of models, the engines that are not here, and OpenCV's film decoder."""
    engine = _module()
    modules, data = engine.modules_and_data([
        "rapidocr/main.py", "rapidocr/config.yaml", "rapidocr/models/PP-OCRv6_det_small.onnx",
        "rapidocr/inference_engine/onnxruntime/main.py", "rapidocr/inference_engine/pytorch/networks/arch_config.yaml",
        "rapidocr/inference_engine/paddle/main.py",
    ])
    assert modules == ["rapidocr.main", "rapidocr.inference_engine.onnxruntime.main"] and data == ["rapidocr/config.yaml"]
    kept = engine.without_films([("cv2/cv2.pyd", "a", "EXTENSION"), ("cv2/opencv_videoio_ffmpeg5100_64.dll", "b", "BINARY")])
    assert kept == [("cv2/cv2.pyd", "a", "EXTENSION")]
    assert all("without_films(a.binaries)" in spec.read_text(encoding="utf-8") for spec in SPECS)


def test_a_build_without_the_models_stops_and_says_what_to_run(tmp_path):
    (tmp_path / "bundled-models").mkdir()
    with pytest.raises(SystemExit, match="packaging/fetch_bundled.py"):
        _module().require_models(tmp_path, ROOT / "src" / "tessellate" / "data" / "bundled_pins.json")


def test_every_shipped_package_with_no_licence_file_has_one_here():
    texts = {path.name for path in (ROOT / "packaging" / "licences").iterdir()}
    assert {"BGE-LICENSE.txt", "SILERO-LICENSE.txt", "Apache-2.0.txt", "LOGURU-LICENSE.txt"} <= texts


def test_the_docker_image_carries_them_unless_asked_not_to():
    text = (ROOT / "docker" / "Dockerfile").read_text(encoding="utf-8")
    assert "ARG WITH_EMBEDDER=1" in text
    assert "packaging/fetch_bundled.py" in text
    assert "TESSELLATE_BUNDLED_MODELS=/app/bundled-models" in text


def test_the_windows_wizard_no_longer_asks_to_download_search_by_meaning():
    text = (ROOT / "packaging" / "windows" / "installer.iss").read_text(encoding="utf-8")
    assert "ChkSemantic" not in text
    assert "AddExtra('semantic'" not in text.replace('"', "'")
