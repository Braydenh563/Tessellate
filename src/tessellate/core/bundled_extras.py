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

from tessellate.core import bundled, embedmodels, extra_downloads

logger = logging.getLogger("tessellate.bundled")

TURN_ON = "{label} came with the app and is turned off. Turn it on from its menu in Settings, Packages."
STAYS = "{label} came with the app, so there is nothing to remove. Turn it off instead."
WITH_THE_APP = "{label} came with the app and is updated with it. Update Tessellate to get a newer one."

MISSING_FILES = (
    "The search files that came with the app are missing or damaged. Download the missing files from this row's menu, "
    "or install Tessellate again. Search uses keywords until then."
)

MISSING_READER = (
    "The picture reader's files that came with the app are missing or damaged. Install Tessellate again to put them "
    "back. Your notes stay as they are."
)

#: What each engine row carries, for its size: packages beside the app's own.
_ENGINE_FOLDERS = {
    "semantic": ("fastembed", "onnxruntime", "tokenizers", "huggingface_hub", "hf_xet"),
    "vad": ("onnxruntime",),
    "rapidocr": ("rapidocr", "cv2", "shapely", "shapely.libs", "pyclipper", "omegaconf", "yaml"),
}
#: The package whose version each engine row goes by.
_VERSION_OF = {"semantic": "fastembed", "vad": "onnxruntime", "rapidocr": "rapidocr"}
_LICENCES = {"semantic": "MIT and Apache-2.0", "vad": "MIT", "rapidocr": "Apache-2.0"}


def current(extra):  # noqa: ANN001, ANN201
    """A row's entry at the version in use: the newer speech model the person took
    with Check for a newer version, else the one this app was built with."""
    newer = bundled.adopted(bundled.model_for_extra(extra.id)) if bundled.model_for_extra(extra.id) else None
    if newer is not None:
        return at_pin(extra, newer)
    #: The app's own copy is later than any version in `older`, so it is read first.
    return replace(extra, older=()) if bundled.extra_bundled(extra.id) else extra


def at_pin(extra, pin: bundled.Pin):  # noqa: ANN001, ANN201
    item = pin.files[0]
    download = replace(extra.downloads[0], url=pin.url(item), sha256=item.sha256, size=item.size)
    return replace(extra, version=pin.marker, older=(), downloads=(download,))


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
    """The fields every row in `GET /extras` has about this."""
    here = bundled.extra_bundled(extra.id)
    row = {
        "bundled": here,
        "off": here and bundled.switched_off(extra.id),
        "own_copy": here and own_copy(extra, target),
        "damaged": bundled.damaged(extra.id) and not (extra.id == "semantic" and embedmodels.downloaded_whole(_search_repo())),
    }
    if row["damaged"]:
        row["caveat"] = MISSING_FILES if extra.id == "semantic" else MISSING_READER
    if here and extra.id in _LICENCES:
        row["licence"] = _LICENCES[extra.id]
    return row


def _search_repo() -> str:
    return embedmodels.EMBED_MODELS_BY_ID[bundled.SEARCH_MODEL].repo


def settle_earlier_answer(config) -> None:  # noqa: ANN001
    """Once, on the first start of an app that carries search by meaning: a No to the
    download this person was asked about before stays a no, as "turned off" in Packages.

    `bundled_off` is None until this or a press of Turn off has written it, so Turn on
    is never undone by the next start, and a later No (about another model's download)
    is not read as one to search by meaning. The old switch, off, also meant "don't
    repair it by yourself"; beside a copy that worked, search by meaning was on."""
    if config.get_preference("bundled_off") is not None or not bundled.extra_bundled("semantic"):
        return
    said_no = config.get_preference("semantic_choice_made", False) and not config.get_preference("semantic_auto_install", False)
    repo = config.get_preference("embedding_st_model", "") or _search_repo()
    config.set_preference("bundled_off", ["semantic"] if said_no and not embedmodels.downloaded_whole(repo) else [])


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
    if not bundled.damaged(extra.id):
        total += sum(bundled.pins()[name].size for name in bundled.ENGINE_MODELS.get(extra.id, ()))
    return runtime[_VERSION_OF[extra.id]], total or None


def set_off(extra_id: str, off: bool, saved: object, save: Callable[[list[str]], None]) -> bool:
    """Turn a bundled row off or on. False for a row that did not come with the app."""
    if extra_id not in bundled.EXTRA_IDS or not bundled.extra_bundled(extra_id):
        return False
    named = [name for name in saved if name in bundled.EXTRA_IDS and name != extra_id] if isinstance(saved, list) else []
    save([*named, extra_id] if off else named)
    return True
