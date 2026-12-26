"""What the PyInstaller specs add for search by meaning (LEDGER 2900) and text in pictures.

ONNX Runtime, fastembed and everything they import, as pinned in
`requirements/extras/semantic.txt`, and the models `packaging/fetch_bundled.py`
fetched. The Windows build adds RapidOCR and what it imports, from
`requirements/extras/rapidocr.txt` (L-general-3390).

**Whole packages, not only what the app reaches.** Packages a person adds later
(dictation, reading documents) go at the end of `sys.path`, so the bundle's
huggingface_hub or numpy is the one they get. PyInstaller follows imports, so it
would carry half of each, and the extra would fail on the missing half. The module
names come from each package's own file list, which needs no import.
"""

from __future__ import annotations

import json
import re
import sys
from importlib import metadata
from pathlib import Path, PurePosixPath
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_bundled  # noqa: E402

LOCK = "requirements/extras/semantic.txt"
#: The packages one build carries besides, by the build.
ONLY = {"windows": ("requirements/extras/rapidocr.txt",)}
PINS = "src/tessellate/data/bundled_pins.json"
MODELS = "bundled-models"

_EXTENSIONS = (".so", ".pyd")
#: Not code a program loads and not a notice: headers, link libraries, type stubs.
_NOT_DATA = {".py", ".pyc", ".pyi", ".so", ".pyd", ".dll", ".dylib", ".h", ".a", ".lib", ".typed", ".pxd", ".c"}
#: Model conversion tools that need `onnx` or PyTorch, which no package here
#: installs; and Pillow's Tk half, which would bring Tk into the build.
_LEFT_OUT = (
    "onnxruntime.transformers",
    "onnxruntime.quantization",
    "onnxruntime.tools",
    "PIL.ImageTk",
    "PIL._tkinter_finder",
    "PIL._imagingtk",
    #: RapidOCR's own copy of its models (31 MB, larger ones than the pinned files), and the engines
    #: it can use in place of ONNX Runtime, each of which needs a package nothing here installs.
    "rapidocr.models",
    "rapidocr.inference_engine.mnn",
    "rapidocr.inference_engine.openvino",
    "rapidocr.inference_engine.paddle",
    "rapidocr.inference_engine.pytorch",
    "rapidocr.inference_engine.tensorrt",
)
#: OpenCV's film decoder (41 MB, LGPL): only `cv2.VideoCapture` loads it, by name, and nothing here
#: opens a film. PyInstaller's own hook for `cv2` adds it.
_NO_FILMS = "opencv_videoio_ffmpeg"


class Engine(NamedTuple):
    datas: list[tuple[str, str]]
    binaries: list[tuple[str, str]]
    hiddenimports: list[str]


def locks(system: str) -> tuple[str, ...]:
    return LOCK, *ONLY.get(system, ())


def distributions(root: Path, system: str | None = None) -> list[str]:
    """The locks' package names, without the ones for another system."""
    names: dict[str, None] = {}
    for lock in locks(system or fetch_bundled.system()):
        for line in (root / lock).read_text(encoding="utf-8").splitlines():
            match = re.match(r"([A-Za-z0-9_.-]+)==\S+(.*)", line)
            if not match or ("win32" in match.group(2) and sys.platform != "win32"):
                continue
            names[match.group(1)] = None
    return list(names)


def _kept(parts: tuple[str, ...]) -> bool:
    dotted = ".".join(parts)
    if any(part in ("tests", "test", "testing", "__pycache__") for part in parts[:-1]):
        # `numpy.testing` is imported by packages in ordinary use; the rest are suites.
        return parts[:2] == ("numpy", "testing") and "tests" not in parts
    return not any(dotted == name or dotted.startswith(name + ".") for name in _LEFT_OUT)


def modules_and_data(files: list[str]) -> tuple[list[str], list[str]]:
    """A package's file list as importable names, and the files it reads."""
    modules, data = [], []
    for name in files:
        path = PurePosixPath(name)
        top = path.parts[0]
        if top in ("..", "/") or path.is_absolute() or top.endswith((".dist-info", ".libs", ".data")):
            continue
        parts = path.parts
        if path.suffix == ".py" or path.suffix in _EXTENSIONS:
            # `_upbdefs.cpython-313-x86_64-linux-gnu.so` is the module `_upbdefs`.
            parts = (*parts[:-1], parts[-1].split(".")[0])
            if parts[-1] == "__init__":
                parts = parts[:-1]
            if parts and _kept(parts) and all(part.isidentifier() or part[0].isdigit() for part in parts):
                modules.append(".".join(parts))
        elif path.suffix.lower() not in _NOT_DATA and len(parts) > 1 and _kept(parts):
            data.append(name)
    return modules, data


def without_films(binaries: list) -> list:
    """PyInstaller's list of libraries, less the film decoder: `(name in the build, file, kind)`."""
    return [entry for entry in binaries if _NO_FILMS not in str(entry[0])]


def require_models(models: Path, pins: Path) -> None:
    """Every file this build carries is there at its pinned size. The hash was checked when it was fetched."""
    for model in json.loads(pins.read_text(encoding="utf-8"))["models"]:
        if not fetch_bundled.carried(model, fetch_bundled.system()):
            continue
        for item in model["files"]:
            path = models / model["folder"] / item["name"]
            if not path.is_file() or path.stat().st_size != item["size"]:
                raise SystemExit(f"{path} is missing. Run: python packaging/fetch_bundled.py")
    if not (models / "licences").is_dir():
        raise SystemExit(f"{models / 'licences'} is missing. Run: python packaging/fetch_bundled.py")


def collect(root: Path) -> Engine:
    from PyInstaller.utils.hooks import collect_dynamic_libs, copy_metadata

    require_models(root / MODELS, root / PINS)
    datas = [(str(root / MODELS), MODELS)]
    hidden: list[str] = []
    for name in distributions(root):
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            wanted = " and ".join(locks(fetch_bundled.system()))
            raise SystemExit(f"{name} is missing. Run: pip install --require-hashes --no-deps -r {wanted}") from None
        modules, data = modules_and_data([str(PurePosixPath(*item.parts)) for item in dist.files or []])
        hidden += modules
        datas += [(str(dist.locate_file(item)), str(PurePosixPath(item).parent)) for item in data]
        datas += copy_metadata(name)
    return Engine(datas, collect_dynamic_libs("onnxruntime"), sorted(set(hidden)))
