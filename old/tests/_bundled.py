"""The bundled models as an installer lays them out, for tests: every pinned file
at its pinned size (sparse, so 67 MB costs nothing) and the engines importable."""

from __future__ import annotations

import importlib.util
from importlib.machinery import ModuleSpec
from pathlib import Path

from tessellate.core import bundled, egress

#: Everything the Windows app carries: the picture reader's two models too (L-general-3390).
WINDOWS = ("bge-small", "silero-vad", "ocr-lines", "ocr-text")


def lay_out(monkeypatch, root: Path, *, models: tuple[str, ...] = WINDOWS) -> Path:  # noqa: ANN001
    folder = root / "bundled-models"
    folder.mkdir(parents=True, exist_ok=True)
    for name in models:
        pin = bundled.pins()[name]
        (folder / pin.folder).mkdir()
        for item in pin.files:
            with (folder / pin.folder / item.name).open("wb") as handle:
                handle.truncate(item.size)
    monkeypatch.setenv(bundled.FOLDER_ENV, str(folder))
    #: An app that starts with the Offline lock on turns it on for the whole
    #: process; put back at the end, or the next test in this worker is offline.
    monkeypatch.setitem(egress._lock_state, "on", False)
    real = importlib.util.find_spec

    def find_spec(name, package=None):  # noqa: ANN001, ANN202
        if name in ("fastembed", "onnxruntime", "rapidocr"):
            return ModuleSpec(name, None, origin=f"{name}/__init__.py")
        return real(name, package)

    monkeypatch.setattr(importlib.util, "find_spec", find_spec)
    return folder
