"""The shape of an optional install (`Extra`), the model versions it pins and the helpers that build the spelling and translation rows.

Moved out of `extras.py` whole (L-world-class-914, a pure move); `extras` imports the names back. Data only.
"""

from __future__ import annotations

from dataclasses import dataclass
from tessellate.core.extras_translate_data import (
    _TRANSLATE_BASE,
    _TRANSLATE_LANGUAGES,
    _TRANSLATE_PAIRS,
    TRANSLATE_PAIR_EXTRA,  # noqa: F401 (re-exported)
)
from tessellate.core import extra_downloads
from tessellate.core.extra_downloads import Download



#: Where `pywhispercpp` 1.5.1 has a wheel (checked per platform, 2026-11-11):
#: no macOS x86_64, Windows arm64 or musl Linux.
_CAPTIONS_PLATFORMS = ("windows-x86_64", "linux-x86_64", "linux-aarch64", "macos-arm64")


CAPTIONS_MODEL_FILE = "ggml-tiny.en-q5_1.bin"


CAPTIONS_MODEL_VERSION = "hf-5359861-tiny.en-q5_1"


#: The wheels `piper-tts` 1.8.0 publishes (abi3: any CPython 3.9 or later).
_VOICE_PLATFORMS = ("windows-x86_64", "linux-x86_64", "linux-aarch64", "macos-arm64", "macos-x86_64")


#: The voice, from rhasspy/piper-voices at a commit (never `main`); both files are kept as named.
_PIPER_VOICES = "https://huggingface.co/rhasspy/piper-voices/resolve/cf910fb59f1d79ab3b625a63993a108751c6c25d/"


NATURAL_VOICE_VERSION = "ljspeech-medium-cf910fb"


#: Silero VAD v5.1.2 at its commit (raw files keep a path, so no `main`).
_SILERO = "https://raw.githubusercontent.com/snakers4/silero-vad/6478567951ae5c9979ad7b234185b5515f4be7a1/"


VAD_MODEL_VERSION = "silero-v5.1.2-6478567"


@dataclass(frozen=True)
class Extra:
    """One optional dependency, and the honest description of what it buys."""

    #: Stable id used by the API. Never a package name from the client.
    id: str
    label: str
    #: What turns on when it is installed, in the user's terms.
    enables: str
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
    caveat: str = ""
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
    #: The licence of what is downloaded, said on the card.
    licence: str = ""
    #: The name in a progress line ("Downloading Pyodide: 3.1 of 6.8 MB").
    short_label: str = ""
    #: `extra_downloads.platform_key()` values this can be installed on; empty
    #: means anywhere. A row with no build for this computer is greyed with
    #: `NO_BUILD_REASON` and refused by `start()`, like `unavailable`.
    platforms: tuple[str, ...] = ()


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
            label=f"{name} spelling (Hunspell)",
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
                label=f"Translate offline: {name} (Bergamot)",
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
