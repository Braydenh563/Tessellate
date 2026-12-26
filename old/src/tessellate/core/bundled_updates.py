"""Check for a newer version of a model that came with the app (LEDGER 2900).

The installer carries its models at the commits in `data/bundled_pins.json`. When
the project publishes a later pin, this offers it before the next app update.

- Only on a press: nothing here runs at launch, on a timer, or from a status read.
- Never under the Offline lock.
- What it reads is the project's own pins file, and the pins in it are taken only
  when they are the same model from the same repository at a later date. The file is
  not signed, so it can move a model forward but not point it anywhere else.
- A file counts only when its sha256 is the published one. The pin in use changes
  after that, so a failed or stopped download leaves the search as it was.

The packages that run the models (ONNX Runtime, fastembed) are part of the app and
arrive with an app update; the check says so when there are newer ones.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlparse

from tessellate.core import bundled, bundled_extras, egress, embedmodels, extra_downloads, extras

logger = logging.getLogger("tessellate.bundled")

PINS_URL = (
    "https://raw.githubusercontent.com/Braydenh563/Tessellate/main/src/tessellate/data/bundled_pins.json"
)
#: The file is about 3 KB; anything much longer is not it.
PINS_LIMIT = 64 * 1024
#: The shape of the pins file this version reads. The project raises it when a
#: newer model needs newer code, so an older app asks for an update instead.
PINS_FORMAT = 1

UNREADABLE = "Couldn't read the project's list of models. Check the connection and try again."
#: Packages row -> the model it updates here, and the packages it can only report.
_ROW_MODEL = {"semantic": bundled.SEARCH_MODEL, "vad-model": bundled.SPEECH_MODEL}
_ROW_PACKAGES = {"semantic": ("onnxruntime", "fastembed"), "vad": ("onnxruntime",), "rapidocr": ("rapidocr",)}
_PACKAGE_NAMES = {"onnxruntime": "ONNX Runtime", "fastembed": "fastembed", "rapidocr": "RapidOCR"}


class Unavailable(Exception):
    """The list could not be read; the detail is in the log."""


@dataclass(frozen=True)
class Newer:
    """What a check found: "" (nothing), "model" (can be taken now) or "app"."""

    kind: str
    message: str
    pin: bundled.Pin | None = None
    raw: dict | None = None

    def as_dict(self) -> dict:
        return {"newer": self.kind, "message": self.message}


def _published() -> dict:
    try:
        raw = extra_downloads.read_small(PINS_URL, PINS_LIMIT, "Checking for newer bundled models")
        published = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError) as exc:
        logger.warning("the published pins could not be read: %s", exc)
        raise Unavailable from exc
    if not isinstance(published, dict) or not isinstance(published.get("format"), int):
        logger.warning("the published pins are not a pins file")
        raise Unavailable
    return published


def _in_use(pin_id: str) -> bundled.Pin:
    """The pin of the copy the app reads now: a newer one only while its files are there."""
    newer = bundled.adopted(pin_id)
    if newer is None:
        return bundled.pins()[pin_id]
    if pin_id == bundled.SEARCH_MODEL:
        found = embedmodels.snapshot_path(embedmodels.EMBED_MODELS_BY_ID[pin_id].repo)
        here = found is not None and found.name == newer.revision
    else:
        here = extras.download_ready("vad-model") is not None
    return newer if here else bundled.pins()[pin_id]


def _version(text: object) -> tuple[int, ...]:
    return tuple(int(part) for part in str(text).split(".") if part.isdigit())


def _newer_packages(extra_id: str, published: dict) -> str:
    """The first package of this row the project has moved on, as "Name 1.2.3"."""
    ours, theirs = bundled.runtime(), published.get("runtime")
    for package in _ROW_PACKAGES.get(extra_id, ()):
        version = str(theirs.get(package) or "") if isinstance(theirs, dict) else ""
        if len(version) <= 20 and _version(version) > _version(ours[package]):
            return f"{_PACKAGE_NAMES[package]} {'.'.join(map(str, _version(version)))}"
    return ""


def _look(extra_id: str) -> Newer:
    label = extras.EXTRAS_BY_ID[extra_id].label
    with_app = Newer("app", f"There is a newer {label}, and it needs a newer Tessellate. Update Tessellate to get it.")
    published = _published()
    if published["format"] != PINS_FORMAT:
        return with_app
    pin_id = _ROW_MODEL.get(extra_id)
    if pin_id is not None:
        shipped, using = bundled.pins()[pin_id], _in_use(pin_id)
        try:
            theirs = bundled.parse_pins(published)[pin_id]
        except (ValueError, KeyError) as exc:
            logger.warning("the published pins are not usable: %s", exc)
            raise Unavailable from exc
        if not bundled.same_origin(theirs, shipped):
            logger.warning("the published %s comes from another place: refused", pin_id)
            raise Unavailable
        if theirs.pinned_on > using.pinned_on and theirs.revision != using.revision:
            if not bundled.same_files(theirs, shipped):
                return with_app
            raw = next(item for item in published["models"] if item["id"] == pin_id)
            host = "huggingface.co" if theirs.host == "huggingface" else urlparse(theirs.url(theirs.files[0])).hostname
            size = f"{theirs.size / 1_000_000:.0f}" if theirs.size >= 10_000_000 else f"{theirs.size / 1_000_000:.1f}"
            return Newer(
                "model",
                f"There is a newer {theirs.label} ({theirs.version}, {theirs.pinned_on}): {size} MB from {host}.",
                theirs,
                raw,
            )
    package = _newer_packages(extra_id, published)
    if package:
        return Newer("app", f"{package} comes with a newer Tessellate. Update Tessellate to get it.")
    return Newer("", f"{label} is the newest version the project has published.")


def offered(extra_id: str) -> bool:
    return extra_id in bundled.EXTRA_IDS and bundled.extra_bundled(extra_id)


def check(extra_id: str) -> Newer:
    """What the project has published for this row. Raises `egress.OfflineLockError`
    under the lock and `Unavailable` when the list cannot be read."""
    egress.refuse_if_locked("Checking for a newer version")
    return _look(extra_id)


def take(extra_id: str, reload_search: Callable[[], None]) -> tuple[bool, str]:
    """Fetch the newer model this row offers, read afresh from the project's list
    rather than from the request. `reload_search` frees the search model in memory."""
    found = check(extra_id)
    if found.pin is None or found.raw is None:
        return False, found.message
    pin, raw = found.pin, found.raw
    if pin.id == bundled.SEARCH_MODEL:

        def landed() -> None:
            bundled.adopt(raw)
            reload_search()

        return embedmodels.start_newer(pin, landed)
    entry = extras.EXTRAS_BY_ID[extra_id]
    return extras.start(
        extra_id, reinstall=True, newer=bundled_extras.at_pin(entry, pin), landed=lambda: bundled.adopt(raw)
    )
