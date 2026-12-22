"""What a Packages row that came with the app says and allows (LEDGER 2900).

Kept beside `core/extras.py` rather than in it: that file installs and removes,
and these rows are neither installed nor removed. They are on, or turned off (the
`bundled_off` setting), and a copy the person fetched themselves can still go.
"""

from __future__ import annotations

import logging
import re
import sys
from collections.abc import Callable
from dataclasses import replace
from importlib import metadata
from pathlib import Path

from tessellate.core import bundled, extra_downloads

logger = logging.getLogger("tessellate.bundled")

TURN_ON = "{label} came with the app and is turned off. Turn it on from its menu in Settings, Packages."
STAYS = "{label} came with the app, so there is nothing to remove. Turn it off instead."
WITH_THE_APP = "{label} came with the app and is updated with it. Update Tessellate to get a newer one."

#: What each engine row carries, for its size: packages beside the app's own.
_ENGINE_FOLDERS = {
    "semantic": ("fastembed", "onnxruntime", "tokenizers", "huggingface_hub", "hf_xet"),
    "vad": ("onnxruntime",),
}
_LICENCES = {"semantic": "MIT and Apache-2.0", "vad": "MIT"}


def current(extra):  # noqa: ANN001, ANN201
    """A row's entry at the version in use: the newer speech model the person took
    with Check for a newer version, else the one this app was built with."""
    newer = bundled.adopted(bundled.model_for_extra(extra.id)) if bundled.model_for_extra(extra.id) else None
    return at_pin(extra, newer) if newer is not None else extra


def at_pin(extra, pin: bundled.Pin):  # noqa: ANN001, ANN201
    item = pin.files[0]
    download = replace(extra.downloads[0], url=pin.url(item), sha256=item.sha256, size=item.size)
    return replace(extra, version=pin.marker, downloads=(download,))


def _own_packages(extra, target: Path | None) -> bool:  # noqa: ANN001
    """The person's own pip copy in a packaged app's extras folder, from before
    the app carried one."""
    if target is None or not target.is_dir():
        return False
    wanted = {re.sub(r"[-_.]+", "-", re.split(r"[\[<>=!~ ]", name)[0]).lower() for name in extra.packages}
    return any(
        re.sub(r"[-_.]+", "-", str(dist.metadata.get("Name") or "")).lower() in wanted
        for dist in metadata.distributions(path=[str(target)])
    )


def own_copy(extra, target: Path | None) -> bool:  # noqa: ANN001
    """Whether the person also has a copy they fetched themselves."""
    if extra.kind == "download":
        return extra_downloads.folder(extra).is_dir()
    return _own_packages(extra, target)


def facts(extra, target: Path | None) -> dict:  # noqa: ANN001
    """The three fields every row in `GET /extras` has about this."""
    here = bundled.extra_bundled(extra.id)
    row = {
        "bundled": here,
        "off": here and bundled.switched_off(extra.id),
        "own_copy": here and own_copy(extra, target),
    }
    if here and extra.id in _LICENCES:
        row["licence"] = _LICENCES[extra.id]
    return row


def install_refusal(extra, reinstall: bool) -> str:  # noqa: ANN001
    """Why Install or Reinstall has nothing to do on a bundled row, or "". The
    speech model alone can be fetched again: it is one file, read from the data
    folder before the bundled one."""
    if not bundled.extra_bundled(extra.id):
        return ""
    if not reinstall:
        return TURN_ON.format(label=extra.label) if bundled.switched_off(extra.id) else ""
    return "" if extra.kind == "download" else WITH_THE_APP.format(label=extra.label)


def removal_refusal(extra, target: Path | None) -> str:  # noqa: ANN001
    if not bundled.extra_bundled(extra.id) or own_copy(extra, target):
        return ""
    return STAYS.format(label=extra.label)


def _folder_bytes(folder: Path) -> int:
    return sum(path.stat().st_size for path in folder.rglob("*") if path.is_file()) if folder.is_dir() else 0


def _engine_home() -> Path | None:
    return Path(getattr(sys, "_MEIPASS", "")) if getattr(sys, "frozen", False) else None


def footprint(extra) -> tuple[str, int | None]:  # noqa: ANN001
    """(version, bytes) of what came with the app: the pinned version and the
    files themselves."""
    model = bundled.model_for_extra(extra.id)
    if model:
        newer = bundled.adopted(model)
        taken = newer is not None and extra_downloads.is_installed(at_pin(extra, newer))
        pinned = newer if taken else bundled.pins()[model]
        return pinned.version, pinned.size
    home, runtime = _engine_home(), bundled.runtime()
    total = sum(_folder_bytes(home / name) for name in _ENGINE_FOLDERS[extra.id]) if home else 0
    if extra.id == "semantic":
        return runtime["fastembed"], total + bundled.pins()[bundled.SEARCH_MODEL].size
    return runtime["onnxruntime"], total or None


def set_off(extra_id: str, off: bool, saved: object, save: Callable[[list[str]], None]) -> bool:
    """Turn a bundled row off or on. False for a row that did not come with the app."""
    if extra_id not in bundled.EXTRA_IDS or not bundled.extra_bundled(extra_id):
        return False
    named = [name for name in saved if name in bundled.EXTRA_IDS and name != extra_id] if isinstance(saved, list) else []
    save([*named, extra_id] if off else named)
    return True
