"""Cut a span out of a recording on the server (L632).

The page used to decode the whole take with the Web Audio API (about 12 MB a
minute of memory) to write the part kept. Here PyAV (the voice add-on's
decoder) reads the file packet by packet and only the span is kept, mixed to
one channel as 16-bit wav. A wav needs no decoder at all: with PyAV missing it
is cut with the standard library; any other container asks for the add-on.
"""

from __future__ import annotations

import importlib.util
import io
import wave
from pathlib import Path

NEEDS_ADDON = "Trimming this recording needs the voice add-on's audio reader. Install it in Settings, Packages, then try again."


class TrimError(RuntimeError):
    """The cut could not be made; the message is a sentence for the person."""

    @property
    def sentence(self) -> str:
        #: A name of its own, so the wording lint can tell this text (checked
        #: in its SOURCES) from any other `str(exc)` in the route file.
        return str(self)


def available() -> bool:
    return importlib.util.find_spec("av") is not None


def _wav_bytes(rate: int, samples: bytes) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        audio.writeframes(samples)
    return out.getvalue()


def _cut_wav(path, start_ms: int, end_ms: int) -> bytes:  # noqa: ANN001
    """A 16-bit wav cut with `wave`, one channel kept (the first, or the mean for two)."""
    import array

    try:
        with wave.open(path if hasattr(path, "read") else str(path)) as audio:
            rate, width, channels = audio.getframerate(), audio.getsampwidth(), audio.getnchannels()
            if width != 2:
                raise TrimError(NEEDS_ADDON)
            first = min(audio.getnframes(), start_ms * rate // 1000)
            audio.setpos(first)
            want = max(0, min(audio.getnframes(), end_ms * rate // 1000) - first)
            data = audio.readframes(want)
            #: A cut-off file (a crash mid-take) keeps the header's length: the
            #: frames past the break are not there, so the span is refused rather
            #: than written shorter than it says (ported from L685).
            if len(data) < want * width * channels:
                raise TrimError("That recording is shorter than its header says.")
    except (wave.Error, EOFError) as exc:
        raise TrimError("That recording's audio couldn't be read.") from exc
    samples = array.array("h")
    samples.frombytes(data[: len(data) // 2 * 2])
    if channels > 1:
        samples = array.array("h", (sum(samples[i : i + channels]) // channels for i in range(0, len(samples) - channels + 1, channels)))
    return _wav_bytes(rate, samples.tobytes())


def _cut_av(path, start_ms: int, end_ms: int) -> bytes:  # noqa: ANN001
    import av

    chunks: list[bytes] = []
    rate = 0
    try:
        with av.open(path if hasattr(path, "read") else str(path), mode="r") as container:
            stream = container.streams.audio[0]
            rate = stream.rate or stream.codec_context.sample_rate
            resampler = av.AudioResampler(format="s16", layout="mono", rate=rate)
            #: Seek to the span's start (a keyframe before it), then drop what
            #: precedes it frame by frame; stop at the end, never decode past it.
            if start_ms > 0:
                container.seek(int(start_ms * 1000), any_frame=False, backward=True)
            want_from, want_to = start_ms * rate // 1000, end_ms * rate // 1000
            pos = 0  #: absolute sample index of the next frame
            for frame in container.decode(stream):
                if frame.time is not None:
                    pos = round(float(frame.time) * rate)
                if pos >= want_to:
                    break
                for out in resampler.resample(frame):
                    chunk = out.to_ndarray().reshape(-1)
                    part = chunk[max(0, want_from - pos) : max(0, want_to - pos)]
                    if len(part):
                        chunks.append(part.tobytes())
                    pos += len(chunk)
    except (av.error.FFmpegError, IndexError, ValueError) as exc:
        raise TrimError("That recording's audio couldn't be read.") from exc
    return _wav_bytes(rate or 16000, b"".join(chunks))


def _is_wav(source) -> bool:  # noqa: ANN001
    """A path by its suffix; a file object by its RIFF/WAVE header (it has no name)."""
    if not hasattr(source, "read"):
        return Path(source).suffix.lower() == ".wav"
    here = source.tell()
    head = source.read(12)
    source.seek(here)
    return head[:4] == b"RIFF" and head[8:12] == b"WAVE"


def cut(path, start_ms: int, end_ms: int) -> bytes:  # noqa: ANN001
    """The audio of `path` (a path, or a seekable binary file such as
    `sealed_files.opened` gives) from `start_ms` to `end_ms`, as a mono 16-bit wav."""
    if end_ms <= start_ms:
        raise TrimError("The end must come after the start.")
    if available():
        return _cut_av(path, start_ms, end_ms)
    if _is_wav(path):
        return _cut_wav(path, start_ms, end_ms)
    raise TrimError(NEEDS_ADDON)
