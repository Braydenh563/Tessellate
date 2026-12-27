"""The shape of an optional install (`Extra`), the model versions it pins and the helpers that build the spelling and translation rows.

`extras` imports the names back. Data only.
"""

from __future__ import annotations

from dataclasses import dataclass
from tessellate.core.extras_translate_data import (
    _TRANSLATE_BASE,
    _TRANSLATE_LANGUAGES,
    _TRANSLATE_PAIRS,
)
from tessellate.core import bundled, extra_downloads, names, ocr_packs
from tessellate.core.extra_downloads import Download



CAPTIONS_MODEL_FILE = "ggml-tiny.en-q5_1.bin"


CAPTIONS_MODEL_VERSION = "hf-5359861-tiny.en-q5_1"


#: The built-in model runner's GGUF (L-chat-873): Qwen2.5 0.5B Instruct, Q4_K_M.
LOCAL_MODEL_FILE = "qwen2.5-0.5b-instruct-q4_k_m.gguf"


LOCAL_MODEL_VERSION = "hf-9217f5d-qwen2.5-0.5b-q4_k_m"

#: PyPI has only the source of llama-cpp-python, which needs a C++ compiler; its own index has built CPU wheels.
LLAMA_WHEEL_INDEX = "https://abetlen.github.io/llama-cpp-python/whl/cpu"
#: The lock's line for each kind of computer, and its wheels there (read 2026-12-26; none for an Intel Mac).
#: **Not simply the newest, and not one version for all.** Each Windows wheel is built for whatever processor built it:
#: 0.3.38's (and 0.3.27, 29, 30, 32, 33's) is full of AVX-512, which most computers lack, and it dies there the moment
#: it loads. Most Mac wheels are damaged as published (0.3.36's and 0.3.30 to 35's match their hash and do not unpack).
#: Before a bump, run the `packages` device check on Windows, which reads the installed library for AVX-512, and
#: `served-packages` on a Mac (packaging/device_check.py).
LLAMA_PINS = (
    (
        "llama-cpp-python==0.3.36 ; sys_platform != 'darwin'",
        (
            "ae5e88a2cf464e5a2dde7c8898c2d5c71cc24d03cac6396bf7509456bde0b9fb",
            "c8a3e98093e950d7a770f794842e36f2db82b2933e8762ed7b5ffd435011e8e4",
            "410bdf3cf66478f55de0ad51dd6ab241424591bdd36aff086b000d155ac182c6",
            "1b7ba90f51316b590c22face58bc5902c7b8774e567f93c000a38149e25ed113",
            "cd36015cf5ccc1f9aae7411aa8f7d976930cb336b90edcabc935c62d838f1278",
        ),
    ),
    (
        "llama-cpp-python==0.3.38 ; sys_platform == 'darwin'",
        ("1b239fcfd73288435d09f30a1c46488132cfa65a14c0d3fb71dc51daf355e197",),
    ),
)


NATURAL_VOICE_VERSION = "ljspeech-medium-cf910fb"


#: From the one pins file: this model also comes with the app (LEDGER 2900).
VAD_PIN = bundled.pins()[bundled.SPEECH_MODEL]
VAD_MODEL_VERSION = VAD_PIN.marker
#: Versions a source checkout or the slim Docker image may already have on disk:
#: `ai/vad.py` reads them the same way, so an update doesn't ask for the file again.
VAD_MODEL_OLDER = ("silero-v5.1.2-6478567",)


@dataclass(frozen=True)
class Extra:
    """One optional dependency, and the honest description of what it buys."""

    #: Stable id used by the API. Never a package name from the client.
    id: str
    label: str = names.Named()  # type: ignore[assignment]
    #: What turns on when it is installed, in the user's terms.
    enables: str = names.Named()  # type: ignore[assignment]
    #: Exactly what goes to pip. A tuple because some extras are several
    #: packages that are useless apart.
    packages: tuple[str, ...]
    #: The module to import to find out whether it is already there. Import
    #: rather than `pip show`: what matters is whether *this* interpreter can
    #: use it, which is a different question from whether pip put it somewhere.
    module: str
    #: Rough download size, so nobody starts a 2 GB install by accident.
    size: str
    #: Said on the card, before the button is pressed.
    caveat: str = names.Named("")  # type: ignore[assignment]
    #: Why this cannot be installed *yet*, or "" when it can be.
    #:
    #: Two of these extras install a library the app does not call anywhere:
    #: markitdown has no import button behind it and llama-cpp-python is not
    #: wired into the chat backend. Both said so in their caveat and both still
    #: offered a working Install, which spends the user's disk and their time
    #: on a feature that does not exist, and then asks them to restart for it.
    #: A caveat under an enabled button is a warning people click past; a
    #: disabled button with the reason beside it is the same sentence made
    #: true.
    #:
    #: It is enforced in `start()` as well as drawn in the interface. The
    #: greyed-out button is a courtesy, the refusal is the rule, this file is
    #: the allowlist, so "installable" belongs here and not in `app.js`.
    #: Removal is deliberately *not* blocked: an extra installed before it was
    #: marked unavailable, or installed by hand, still needs its way out.
    unavailable: str = ""
    #: "pip" (the packages above, through pip) or "download" (the pinned
    #: files below, checked and unpacked into the data dir by
    #: `core/extra_downloads.py`). A download entry's `packages` is its
    #: name and version for the card, never anything handed to pip, and its
    #: `module` is empty: whether it is installed is a look at its folder.
    kind: str = "pip"
    downloads: tuple[extra_downloads.Download, ...] = ()
    #: The pinned release, recorded in the marker so a bump reinstalls.
    version: str = ""
    #: Earlier releases the feature still reads: a copy of one counts as installed.
    older: tuple[str, ...] = ()
    #: An earlier package of the same feature, still read where somebody has it: it counts as
    #: installed, Remove takes it too, and `former_note` says how to move off it.
    former: tuple[str, ...] = ()
    former_note: str = ""
    #: The licence of what is downloaded, said on the card.
    licence: str = ""
    #: The name in a progress line ("Downloading Pyodide: 3.1 of 6.8 MB").
    short_label: str = ""
    #: `extra_downloads.platform_key()` values this can be installed on; empty
    #: means anywhere. A row with no build for this computer is greyed with
    #: `NO_BUILD_REASON` and refused by `start()`, like `unavailable`.
    platforms: tuple[str, ...] = ()
    #: Extra arguments for this entry's `pip install`, ahead of the lock.
    pip_args: tuple[str, ...] = ()
    #: For wheels from an index other than PyPI (`pip_args`): what the lock is resolved from in place of `packages`,
    #: each line with its wheels' sha256, which uv does not see there.
    lock_pins: tuple[tuple[str, tuple[str, ...]], ...] = ()


#: **Spelling packs (D30, owner decision 2026-11-11).** A Hunspell word list for another
#: language, fetched on an Install click and never vendored: these lists are MPL, LGPL or GPL,
#: and the repo takes AGPL or MIT code only. Each is the npm tarball of the `dictionary-<lang>`
#: package (wooorm/dictionaries, a version never re-published, so the hash cannot move); only
#: the two Hunspell files and the licence text are kept, as `<lang>.aff`, `<lang>.dic` and
#: `LICENSE.txt`. The page loads one lazily, in the Harper worker, when a document's `lang`
#: matches (`frontend/js/documents-spell.js`). **To add a language:** take its package's
#: tarball URL and `dist.size` from registry.npmjs.org, write its `sha256sum`, and name the
#: language in `core/spellpacks.py`. Rows: (lang, name, package version, licence, sha256, bytes).
_SPELL_PACKS = (
    ("fr", "French", "3.0.0", "MPL-2.0", "b20ab69249881bc36b1dcdfbfd2df226660a7cecc95f2cf122714008b491c78e", 342850),
    ("de", "German", "3.0.0", "GPL-2.0 OR GPL-3.0", "50b5640b33c276a49cc15f426f2d31ee5faf397f4a27e92b1678e77f43f8d14a", 341743),
    ("es", "Spanish", "4.0.0", "GPL-3.0 OR LGPL-3.0 OR MPL-1.1", "b46986527b23ff1a578d601db7f1e6dc80cc36b728fdcb6044b5212e12e202d5", 236981),
)


def _spell_pack_extras() -> tuple[Extra, ...]:
    return tuple(
        Extra(
            id=f"spell-{lang}",
            label=f"{{name:pkgSpelling:{name}}}",
            short_label=f"{name} spelling",
            enables=f"Spelling checks for documents written in {name} (a document whose language "
            "is set to it), from a Hunspell dictionary kept and read on this computer. "
            "Nothing you write leaves it.",
            packages=(f"dictionary-{lang} {version}",),
            module="",
            size=f"~{round(size / 1000)} KB",
            caveat="Checks spelling only; grammar checks stay English."
            + (" A long compound word the list lacks is flagged: add it to your dictionary." if lang == "de" else ""),
            kind="download",
            version=version,
            licence=licence,
            downloads=(
                Download(
                    url=f"https://registry.npmjs.org/dictionary-{lang}/-/dictionary-{lang}-{version}.tgz",
                    sha256=sha,
                    size=size,
                    unpack="tar",
                    members=(
                        ("package/index.aff", f"{lang}.aff"),
                        ("package/index.dic", f"{lang}.dic"),
                        ("package/license", "LICENSE.txt"),
                    ),
                ),
            ),
        )
        for lang, name, version, licence, sha, size in _SPELL_PACKS
    )


def _translate_pair_downloads(*pairs: str) -> tuple[Download, ...]:
    return tuple(
        Download(
            url=f"{_TRANSLATE_BASE}/{pair}/{_TRANSLATE_PAIRS[pair][0]}/exported/{name}.gz",
            sha256=sha,
            size=size,
            unpack="gzip",
            members=(("", name),),
        )
        for pair in pairs
        for name, sha, size in _TRANSLATE_PAIRS[pair][1]
    )


def _translate_megabytes(*pairs: str) -> int:
    return round(sum(size for pair in pairs for _n, _s, size in _TRANSLATE_PAIRS[pair][1]) / 1e6)


def _translate_language_extras() -> tuple[Extra, ...]:
    """One package per language beside the engine (`translate`): the owner's
    rule for spelling lists (D30, optional per-language downloads) applied to
    the translator, so nobody downloads 200 MB for one language (INBOX 1863).
    Spanish carries only its way back into English: the other way is the
    engine's own (L-world-class-628)."""
    out = []
    for lang, name, pairs in _TRANSLATE_LANGUAGES:
        both = len(pairs) > 1
        out.append(
            Extra(
                id=f"translate-{lang}",
                label=f"{{name:pkgTranslateTo:{name}}}",
                short_label=f"{name} translation",
                enables=(
                    f"Translate this between English and {name}, both ways, on this "
                    if both
                    else f"Translate this from {name} into English, on this "
                )
                + "computer, with no model and nothing sent anywhere.",
                packages=tuple(f"{pair} model" for pair in pairs),
                module="",
                size=f"~{_translate_megabytes(*pairs)} MB download" + (", 74 MB on disk" if both else ""),
                caveat="Needs Translate offline (the engine) as well. A small on-device "
                "model: good for the gist and a first draft, not for legal or medical text.",
                kind="download",
                version=f"{lang}-1",
                licence="MPL-2.0",
                downloads=_translate_pair_downloads(*pairs),
            )
        )
    return tuple(out)


def _reading_language_extras() -> tuple[Extra, ...]:
    """One download for each script RapidOCR reads with another model (`core/ocr_packs.py`), by the
    owner's rule for language data (D30: optional, per language)."""
    return tuple(
        Extra(
            id=pack.id,
            label=f"{{name:pkgTextIn:{pack.name}}}",
            short_label=f"{pack.name} in pictures",
            enables=f"RapidOCR reads {pack.languages} as well. A page is tried with it by itself when the "
            "usual reading looks wrong, so there is nothing to choose.",
            packages=(pack.version,),
            module="",
            size=f"~{round(sum(size for _sha, size in pack.files) / 1_000_000)} MB",
            caveat=" ".join(filter(None, ("Needs {name:pkgText} as well.", pack.caveat))),
            kind="download",
            version=pack.version,
            licence=ocr_packs.LICENCE,
            downloads=tuple(
                Download(url=pack.url(path), sha256=sha, size=size, unpack="file", members=(("", name),))
                for (sha, size), path, name in zip(
                    pack.files, ("inference.onnx", "inference.yml"), (ocr_packs.MODEL_FILE, ocr_packs.CHARACTERS_FILE)
                )
            ),
        )
        for pack in ocr_packs.PACKS
    )
