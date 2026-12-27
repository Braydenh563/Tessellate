"""Silero VAD as an optional extra (Brief 87, L691): the engine with fakes, absence, the pinned extra,
and one real-model check when the file is named by `TESSELLATE_SILERO_VAD` (the real model is unverified in CI)."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import numpy as np
import pytest

from tessellate.ai import vad
from tessellate.core import extra_downloads, extras


@pytest.fixture(autouse=True)
def _no_runner():
    vad.set_runner(None)
    yield
    vad.set_runner(None)


def test_absent_engine_or_model_is_available_false_and_says_what_to_install(app_state, monkeypatch) -> None:
    assert not vad.available()
    with pytest.raises(RuntimeError, match="Speech detection"):
        vad.probabilities(np.zeros(1024, dtype=np.float32))
    monkeypatch.setattr(vad, "engine_installed", lambda: False)
    assert not vad.available()


def test_the_model_is_read_from_the_data_dir_once_installed(app_state, monkeypatch) -> None:
    model = extras.EXTRAS_BY_ID[vad.MODEL_EXTRA]
    assert vad.model_path() is None
    target = extra_downloads.folder(model)
    target.mkdir(parents=True)
    (target / vad.MODEL_FILE).write_bytes(b"x")
    (target / extra_downloads.MARKER).write_text(json.dumps({"version": model.version, "files": [vad.MODEL_FILE]}))
    assert vad.model_path() == target / vad.MODEL_FILE
    monkeypatch.setattr(vad, "engine_installed", lambda: True)
    assert vad.available()


def test_the_extra_is_an_engine_and_a_pinned_model_in_one_bundle() -> None:
    engine = extras.EXTRAS_BY_ID[vad.ENGINE_EXTRA]
    model = extras.EXTRAS_BY_ID[vad.MODEL_EXTRA]
    assert engine.kind == "pip" and engine.module == "onnxruntime" and engine.packages == ("onnxruntime",)
    assert model.kind == "download" and model.version
    assert extras.BUNDLES_BY_ID["vad"].extras == ("vad", "vad-model")
    (download,) = model.downloads
    assert download.members == (("", vad.MODEL_FILE),)
    assert re.fullmatch(r"[0-9a-f]{64}", download.sha256) and 0 < download.size < 10_000_000
    assert download.url.startswith("https://") and extra_downloads.url_allowed(download.url)
    assert re.search(r"/[0-9a-f]{40}/", download.url), "pinned to a commit, never a branch"


def _burst(seconds: float, freq: float, rng) -> np.ndarray:
    """Speech-like: a voiced carrier with a syllable-rate envelope plus a little noise."""
    t = np.arange(int(seconds * vad.RATE)) / vad.RATE
    envelope = 0.5 * (1 + np.sin(2 * np.pi * 4 * t))
    voiced = sum(np.sin(2 * np.pi * freq * k * t) / k for k in range(1, 6))
    return (0.3 * envelope * voiced + 0.01 * rng.standard_normal(len(t))).astype(np.float32)


@pytest.mark.skipif(not os.environ.get("TESSELLATE_SILERO_VAD"), reason="names the real model file; unverified in CI")
def test_the_real_model_hears_the_bursts_in_a_synthetic_clip(app_state, monkeypatch) -> None:
    rng = np.random.default_rng(7)
    quiet = lambda s: (0.002 * rng.standard_normal(int(s * vad.RATE))).astype(np.float32)  # noqa: E731
    clip = np.concatenate([quiet(1.0), _burst(2.0, 140, rng), quiet(1.5), _burst(2.0, 190, rng), quiet(1.0)])
    monkeypatch.setattr(vad, "model_path", lambda: Path(os.environ["TESSELLATE_SILERO_VAD"]))
    monkeypatch.setattr(vad, "engine_installed", lambda: True)
    stream = vad.stream()
    pcm = (clip * 32767).astype(np.int16).tobytes()
    heard = [stream.hear(pcm[at : at + 8000]) for at in range(0, len(pcm), 8000)]  # 250 ms chunks
    # The model reads these tones as speech only in part: the first burst (chunks 4 to 11) is heard, the ends are not.
    assert any(heard[4:12]) and not any(heard[:3]) and not any(heard[-3:])
