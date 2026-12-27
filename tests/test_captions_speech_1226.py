"""Live captions ask the speech detector, not the loudness, when it is there.

A fan at 600 RMS is over the loudness threshold, so no pause was ever heard in a
noisy room, and a quiet voice under it was dropped."""

from __future__ import annotations

import array

import pytest

from tessellate.ai import captions, vad

#: One page chunk is about 250 ms.
SAMPLES = 4096


def _chunk(level: int) -> bytes:
    return array.array("h", [level, -level] * (SAMPLES // 2)).tobytes()


@pytest.fixture
def detector():
    """A stand-in model: speech is the quiet tone (300), the loud one (3000) is a fan."""
    vad.set_runner(lambda audio: [0.9 if abs(audio[i]) < 0.02 else 0.0 for i in range(0, len(audio), vad.WINDOW)])
    yield
    vad.set_runner(None)


def test_a_loud_fan_is_a_pause_and_a_quiet_voice_is_speech(detector) -> None:
    session = captions.Session(speech=vad.stream())
    session._hear(_chunk(3000))
    assert not session.voiced and session.silent_ms > 0
    session._hear(_chunk(300))
    assert session.voiced and session.silent_ms == 0


def test_without_the_detector_loudness_still_decides() -> None:
    assert vad.stream() is None
    session = captions.Session()
    session._hear(_chunk(300))
    assert not session.voiced
    session._hear(_chunk(3000))
    assert session.voiced


def test_a_stream_carries_a_part_window_and_holds_speech_through_a_quiet_frame() -> None:
    tracks = iter([[0.9], [0.4], [0.1], [0.4]])
    seen = []
    vad.set_runner(lambda audio: seen.append(len(audio)) or next(tracks))
    try:
        stream = vad.stream()
        half = bytes(vad.WINDOW)  # 256 samples of 16-bit
        assert stream.hear(half) is False and seen == []  # half a window: nothing to ask yet
        assert stream.hear(half) is True
        assert stream.hear(bytes(vad.WINDOW * 2)) is True  # 0.4 holds what 0.9 began
        assert stream.hear(bytes(vad.WINDOW * 2)) is False
        assert stream.hear(bytes(vad.WINDOW * 2)) is False  # 0.4 does not begin speech
    finally:
        vad.set_runner(None)


def test_a_model_that_will_not_load_leaves_loudness(monkeypatch) -> None:
    monkeypatch.setattr(vad, "available", lambda: True)
    monkeypatch.setattr(vad, "_engine", lambda: (_ for _ in ()).throw(RuntimeError("bad model")))
    assert vad.stream() is None
