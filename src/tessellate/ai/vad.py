"""Whether a clip holds speech, by Silero VAD, all on this computer (Brief 87, L691).

**Who asks.** Live captions (`ai/captions.py`): a pause ends a line, and a fan is a
pause. Measured on read speech with noise added (2026-12-26): at 600 RMS of noise the
loudness threshold found 0 of 10 two-second pauses, this model 10 of 10; at a seventh
of the speech's level loudness dropped 78% of the speech, the model none. Dictation is
faster-whisper's `vad_filter`, its own copy of the same model (`voice.options_from`).

**Comes with the app, or a click away.** The engine is `onnxruntime` (`vad`) and the
model is one pinned 2.2 MB file (`vad-model`, MIT, snakers4/silero-vad). The
installers carry both (`core/bundled.py`); a source checkout fetches them on an
Install click in Settings, Packages. Neither is in the repository. This reads the
model directly: no torch, no `silero-vad` wheel. Without them `stream()` is None and
captions go by loudness.

**The model.** It reads 512 samples at 16 kHz (32 ms) per call, with the last 64
samples of the previous window in front of it and a `(2, 1, 128)` recurrent state
carried between calls. It answers one probability. A window is speech at
`THRESHOLD` and stays speech until the probability falls under `THRESHOLD - 0.15`
(the model's own hysteresis), so one quiet frame does not split a word.

**The seam.** `set_runner` replaces the engine with a function from samples to
per-window probabilities, so tests never load a model (CLAUDE.md section 4: real
inference is unverified in tests).
"""

from __future__ import annotations

import importlib.util
import logging
from collections.abc import Callable, Sequence
from pathlib import Path

from tessellate.core import bundled, extras

logger = logging.getLogger(__name__)

INSTALL_HINT = (
    "Finding speech needs “Speech detection” in Settings, Packages. "
    "Install the Speech detection bundle, then try again."
)

ENGINE_EXTRA = "vad"
MODEL_EXTRA = "vad-model"
MODEL_FILE = "silero_vad.onnx"

RATE = 16_000
WINDOW = 512
CONTEXT = 64
#: A window is speech at or above this; it stays speech until it falls under `THRESHOLD - HYSTERESIS`.
THRESHOLD = 0.5
HYSTERESIS = 0.15

_runner: Callable[[Sequence[float]], list[float]] | None = None


def set_runner(runner: Callable[[Sequence[float]], list[float]] | None) -> None:
    """The test seam: `runner(samples)` returns one probability per `WINDOW`; None puts the real one back."""
    global _runner
    _runner = runner


def engine_installed() -> bool:
    if bundled.switched_off(ENGINE_EXTRA):
        return False
    try:
        return importlib.util.find_spec("onnxruntime") is not None
    except (ImportError, ValueError):
        return False


def model_path() -> Path | None:
    """The person's own download first, then the copy that came with the app."""
    if bundled.switched_off(MODEL_EXTRA):
        return None
    folder = extras.download_ready(MODEL_EXTRA) or bundled.folder(bundled.SPEECH_MODEL)
    return folder / MODEL_FILE if folder else None


def available() -> bool:
    return _runner is not None or (engine_installed() and model_path() is not None)


def _engine() -> Callable[[object], list[float]]:
    """The model, loaded: each call reads whole windows and carries its state to the next."""
    path = model_path()
    if path is None or not engine_installed():
        raise RuntimeError(INSTALL_HINT)
    import numpy as np
    import onnxruntime

    options = onnxruntime.SessionOptions()
    options.inter_op_num_threads = 1
    options.intra_op_num_threads = 1
    session = onnxruntime.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])
    state = np.zeros((2, 1, 128), dtype=np.float32)
    context = np.zeros(CONTEXT, dtype=np.float32)
    rate = np.array(RATE, dtype=np.int64)

    def run(audio) -> list[float]:  # noqa: ANN001
        nonlocal state, context
        found: list[float] = []
        for start in range(0, len(audio), WINDOW):
            heard = np.concatenate([context, audio[start : start + WINDOW]])[None, :]
            out, state = session.run(None, {"input": heard, "state": state, "sr": rate})
            found.append(float(out[0][0]))
            context = heard[0, -CONTEXT:]
        return found

    return run


def probabilities(samples) -> list[float]:  # noqa: ANN001  # a float32 array at 16 kHz, mono
    """The model's speech probability for each `WINDOW` of a whole clip (the tail is zero-padded)."""
    if _runner is not None:
        return _runner(samples)
    run = _engine()
    import numpy as np

    audio = np.asarray(samples, dtype=np.float32).reshape(-1)
    return run(np.pad(audio, (0, (-len(audio)) % WINDOW)))


class Stream:
    """Speech or not for a live microphone, chunk by chunk."""

    def __init__(self, run: Callable[[object], list[float]]) -> None:
        self._run = run
        self._rest = b""
        self.speaking = False

    def hear(self, pcm: bytes) -> bool:
        """Is there speech in the windows this 16-bit mono chunk completes? A part window waits."""
        import numpy as np

        data = self._rest + pcm
        whole = len(data) - len(data) % (WINDOW * 2)
        self._rest = data[whole:]
        if not whole:
            return self.speaking
        heard = False
        for probability in self._run(np.frombuffer(data[:whole], dtype=np.int16).astype(np.float32) / 32768):
            self.speaking = probability >= THRESHOLD - (HYSTERESIS if self.speaking else 0)
            heard = heard or self.speaking
        return heard


def stream() -> Stream | None:
    """A detector for one microphone run, or None when there is none to use."""
    if not available():
        return None
    try:
        return Stream(_runner or _engine())
    except Exception:  # a model that will not load must not stop captions
        logger.warning("speech detection did not start", exc_info=True)
        return None
