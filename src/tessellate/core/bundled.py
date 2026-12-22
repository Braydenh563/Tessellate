"""What comes with the app: the search model, the speech-detection model, on Windows
the picture reader (L-general-3390), and the engine that runs them (LEDGER 2900).

The owner's decision: "Ship with the installer: the meaning-search model, BGE
Small ... Search by meaning would then work offline from the first launch". The
installers carry the files; this module says where they are and whether the
person has turned one off.

**One pins file.** `data/bundled_pins.json` names each file's repository, commit,
size and sha256. The build (`packaging/fetch_bundled.py`), the catalogue
(`core/embedmodels.py`), the Packages table (`core/extras_table.py`) and the
weekly check (`scripts/check_model_pins.py`) all read it, so a new version is one
edit in one place.

**Found, never fetched.** Nothing here touches the network. A source checkout has
no bundled folder and behaves as it did before: the search model is a download
that waits for a yes.
"""

from __future__ import annotations

import importlib.util
import json
import logging
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

from tessellate.core.envnames import getenv

logger = logging.getLogger("tessellate.bundled")

PINS_FILE = Path(__file__).resolve().parents[1] / "data" / "bundled_pins.json"
#: The folder in a packaged build, and what `packaging/fetch_bundled.py` writes.
FOLDER = "bundled-models"
#: Where the Docker image keeps the same folder. Unset, a checkout has none.
FOLDER_ENV = "TESSELLATE_BUNDLED_MODELS"

SEARCH_MODEL = "bge-small"
SPEECH_MODEL = "silero-vad"
#: RapidOCR's two halves: finds the lines of text in a picture, and reads one.
OCR_LINES_MODEL, OCR_TEXT_MODEL = "ocr-lines", "ocr-text"
#: Packages rows whose engine comes with the app, and the module that proves it.
_ENGINES = {"semantic": "fastembed", "vad": "onnxruntime", "rapidocr": "rapidocr"}
#: The models an engine row cannot work without, beside it.
ENGINE_MODELS = {"semantic": (SEARCH_MODEL,), "rapidocr": (OCR_LINES_MODEL, OCR_TEXT_MODEL)}
#: Packages rows whose model file comes with the app.
_MODELS = {"vad-model": SPEECH_MODEL}
EXTRA_IDS = (*_ENGINES, *_MODELS)

_HOSTS = {
    "huggingface": "https://huggingface.co/{source}/resolve/{revision}/{path}",
    "github": "https://raw.githubusercontent.com/{source}/{revision}/{path}",
}
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
_SOURCE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*")


@dataclass(frozen=True)
class PinnedFile:
    name: str
    path: str
    size: int
    sha256: str


@dataclass(frozen=True)
class Pin:
    """One bundled model at one commit."""

    id: str
    label: str
    folder: str
    host: str
    source: str
    revision: str
    version: str
    licence: str
    pinned_on: str
    files: tuple[PinnedFile, ...]

    def url(self, item: PinnedFile) -> str:
        return _HOSTS[self.host].format(source=self.source, revision=self.revision, path=item.path)

    def file(self, name: str) -> PinnedFile:
        return next(item for item in self.files if item.name == name)

    @property
    def marker(self) -> str:
        """The version a downloaded copy is filed under: "silero-v6.3-63d4a2a"."""
        return f"{self.id.split('-')[0]}-{self.version}-{self.revision[:7]}"

    @property
    def size(self) -> int:
        return sum(item.size for item in self.files)


def _word(raw: dict, key: str, pattern: re.Pattern[str]) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise ValueError(f"a pin's {key} is not usable")
    return value


def _parse_file(raw: object) -> PinnedFile:
    if not isinstance(raw, dict):
        raise ValueError("a pinned file is not an object")
    path, size = str(raw.get("path") or ""), raw.get("size")
    if not path or not all(_NAME.fullmatch(part) for part in path.split("/")):
        raise ValueError("a pinned file's path is not usable")
    if type(size) is not int or size <= 0:
        raise ValueError("a pinned file has no size")
    return PinnedFile(_word(raw, "name", _NAME), path, size, _word(raw, "sha256", re.compile(r"[0-9a-f]{64}")))


def parse_pin(raw: object) -> Pin:
    """A pin from JSON, or `ValueError`. Strict, because the in-app check reads one
    from the network: names are plain names and the address is built here, from a
    host in `_HOSTS`, never taken from the file."""
    if not isinstance(raw, dict):
        raise ValueError("a pin is not an object")
    if raw.get("host") not in _HOSTS:
        raise ValueError("a pin's host is not usable")
    files = raw.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("a pin names no files")
    pinned_on = str(raw.get("pinned_on") or "")
    date.fromisoformat(pinned_on)
    line = re.compile(r"[^\x00-\x1f<>]{1,80}")
    return Pin(
        id=_word(raw, "id", _NAME),
        label=_word(raw, "label", line),
        folder=_word(raw, "folder", _NAME),
        host=raw["host"],
        source=_word(raw, "source", _SOURCE),
        revision=_word(raw, "revision", re.compile(r"[0-9a-f]{40}")),
        version=_word(raw, "version", _NAME),
        licence=_word(raw, "licence", line),
        pinned_on=pinned_on,
        files=tuple(_parse_file(item) for item in files),
    )


def parse_pins(raw: object) -> dict[str, Pin]:
    models = raw.get("models") if isinstance(raw, dict) else None
    if not isinstance(models, list):
        raise ValueError("the pins file names no models")
    return {pin.id: pin for pin in map(parse_pin, models)}


@lru_cache(maxsize=1)
def _shipped() -> dict:
    return json.loads(PINS_FILE.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def pins() -> dict[str, Pin]:
    """The pins this version of the app was built with."""
    return parse_pins(_shipped())


#: Which newer copies the person fetched with Check for a newer version, in the
#: data folder. Written by `adopt`, only after the files' hashes matched.
UPDATES_FILE = "bundled-updates.json"


def _updates_path() -> Path:
    from tessellate.core.config import ConfigManager

    return ConfigManager().data_dir / UPDATES_FILE


def same_origin(newer: Pin, pin: Pin) -> bool:
    """Whether two pins are one model from one place: a pin read from outside the
    app may move a model to a later commit, never to another repository."""
    return (newer.id, newer.host, newer.source, newer.folder) == (pin.id, pin.host, pin.source, pin.folder)


def same_files(newer: Pin, pin: Pin) -> bool:
    return {(item.name, item.path) for item in newer.files} == {(item.name, item.path) for item in pin.files}


def adopted(pin_id: str) -> Pin | None:
    """The newer pin the person took for this model, or None. An app whose own pin
    is as late or later wins, so an app update is never held back by an old one."""
    shipped = pins().get(pin_id)
    try:
        newer = parse_pins(json.loads(_updates_path().read_text(encoding="utf-8"))).get(pin_id)
    except (OSError, ValueError):
        return None
    if shipped is None or newer is None or newer.pinned_on <= shipped.pinned_on:
        return None
    return newer if same_origin(newer, shipped) and same_files(newer, shipped) else None


def adopt(raw: dict) -> None:
    """Remember one checked pin, as the project published it."""
    path = _updates_path()
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))["models"]
        kept = [item for item in saved if isinstance(item, dict) and item.get("id") != raw["id"]]
    except (OSError, ValueError, KeyError, TypeError):
        kept = []
    part = path.with_suffix(".part")
    part.write_text(json.dumps({"models": [*kept, raw]}, indent=2), encoding="utf-8")
    part.replace(path)


def runtime() -> dict:
    """The engine's versions, licence and date, for the check and the docs."""
    return dict(_shipped()["runtime"])


def root() -> Path | None:
    """The bundled folder: inside a packaged build, or where Docker says."""
    if getattr(sys, "frozen", False):
        folder = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / FOLDER
    else:
        named = getenv(FOLDER_ENV)
        if not named:
            return None
        folder = Path(named)
    return folder if folder.is_dir() else None


def folder(pin_id: str) -> Path | None:
    """A bundled model's folder when every pinned file is there at its pinned
    size, else None. Sizes, not hashes: the build checked the hashes, and hashing
    67 MB on every look would be a second of every launch."""
    base, pin = root(), pins().get(pin_id)
    if base is None or pin is None:
        return None
    found = base / pin.folder
    try:
        whole = all((found / item.name).stat().st_size == item.size for item in pin.files)
    except OSError:
        return None
    return found if whole else None


def _engine_bundled(module: str) -> bool:
    #: A packaged app is judged by where the engine is, so one whose model folder
    #: went missing is damaged, not an app that never carried one.
    if root() is None and not getattr(sys, "frozen", False):
        return False
    try:
        spec = importlib.util.find_spec(module)
    except (ImportError, ValueError):
        return False
    if spec is None:
        return False
    if not getattr(sys, "frozen", False):
        return True
    #: A packaged app also imports from the person's own extras folder, so the
    #: engine only counts as bundled when it was found inside the bundle.
    inside = Path(getattr(sys, "_MEIPASS", "")).resolve()
    return bool(spec.origin) and Path(spec.origin).resolve().is_relative_to(inside)


def extra_bundled(extra_id: str) -> bool:
    """Whether this Packages row came with the app, on or off."""
    #: The Docker image has a bundled folder and no picture reader (only the Windows
    #: app carries one), so a RapidOCR found there is the person's own.
    if extra_id == "rapidocr" and not getattr(sys, "frozen", False) and folder(OCR_LINES_MODEL) is None:
        return False
    if extra_id in _ENGINES:
        return _engine_bundled(_ENGINES[extra_id])
    return extra_id in _MODELS and folder(_MODELS[extra_id]) is not None


def damaged(extra_id: str) -> bool:
    """Whether the engine came with the app and a model beside it is gone or cut
    short (an antivirus, a copy that stopped half way). `folder` already says None
    then; this is the difference between that and an app that never had one."""
    return extra_bundled(extra_id) and any(folder(name) is None for name in ENGINE_MODELS.get(extra_id, ()))


#: Which rows the person turned off (the `bundled_off` setting), handed in by
#: `core/deps.py`: it builds the config, and importing it here is a cycle.
_off_source: list[Callable[[], object]] = [tuple]


def set_off_source(source: Callable[[], object]) -> None:
    _off_source[0] = source


def switched_off(extra_id: str) -> bool:
    """Whether the person turned off a row that came with the app."""
    try:
        named = _off_source[0]()
    except Exception:  # noqa: BLE001  # no config (a script): nothing is off
        logger.debug("the bundled_off setting could not be read", exc_info=True)
        return False
    return isinstance(named, (list, tuple)) and extra_id in named and extra_bundled(extra_id)


def model_for_extra(extra_id: str) -> str:
    return _MODELS.get(extra_id, "")
