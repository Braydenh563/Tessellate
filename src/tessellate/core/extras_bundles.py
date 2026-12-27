"""The bundles Settings, Packages offers: names for extras that one kind of work needs together.

Read through `core/extras.py`, which installs them (split out of it, L-general-3390)."""

from __future__ import annotations

from dataclasses import dataclass

from tessellate.core import names

from tessellate.core import ocr_packs
from tessellate.core.extras_translate_data import _TRANSLATE_LANGUAGES


@dataclass(frozen=True)
class Bundle:
    """A named group of extras that one kind of work needs together.

    INBOX 595, the owner: "should we bundle multiple packages together for
    bulk download if various features need multiple libraries". A bundle is
    only a list of ids from the allowlist above, so it can never name a
    package the allowlist does not: installing one is installing each of its
    entries in turn, with each entry's own guards (`start_bulk`).
    """

    id: str
    label: str = names.Named()  # type: ignore[assignment]
    #: One sentence, said under the bundle's name.
    about: str
    extras: tuple[str, ...]


#: The two rows the built-in model runner reads (`ai/llama_process.py`, L-chat-873).
LOCALLLM_IDS = ("localllm", "localmodel")

#: Defined once, here; `GET /extras` carries them and the Packages screen
#: draws them. An entry may be in more than one (pdfpages reads scans for
#: both Documents and Vision), and every entry is in at least one
#: (`tests/test_extras_bundles.py`), so nothing is reachable only by hand.
BUNDLES: tuple[Bundle, ...] = (
    Bundle(
        id="documents",
        label="Documents",
        about="Import PDFs, Word files and slides, and read scanned PDFs.",
        extras=("documents", "pdfpages"),
    ),
    Bundle(
        id="vision",
        label="Vision",
        about="Read the text in pictures and in scanned pages.",
        extras=("rapidocr", "pdfpages"),
    ),
    Bundle(
        id="reading-languages",
        label="More reading languages",
        about=f"Read {', '.join(pack.name for pack in ocr_packs.PACKS)} in pictures.",
        extras=("rapidocr", *(pack.id for pack in ocr_packs.PACKS)),
    ),
    Bundle(
        id="tesseract",
        label="{name:pkgTextOther}",
        about="Tesseract, a second reader of pictures, for people who already use it.",
        extras=("ocr",),
    ),
    Bundle(
        id="ai",
        label="AI",
        about="Search by meaning, plus tools and models that run without a model server.",
        extras=("semantic", "needle", "localllm"),
    ),
    Bundle(
        id="builtinmodel",
        label="Built-in model",
        about="A small chat model the app runs itself, for computers without Ollama.",
        extras=LOCALLLM_IDS,
    ),
    Bundle(
        id="voice",
        label="Voice",
        about="Dictate notes and questions, transcribed on this computer.",
        extras=("voice",),
    ),
    Bundle(
        id="speakers",
        label="Speakers",
        about="Label who speaks in a transcript by their voice, on this computer.",
        extras=("speakers", "speakermodels"),
    ),
    Bundle(
        id="captions",
        label="Live captions",
        about="Captions over any screen as you speak, written on this computer.",
        extras=("captions", "captionmodel"),
    ),
    Bundle(
        id="naturalvoice",
        label="Natural voice",
        about="Read aloud and audio overviews in a natural voice, made on this computer.",
        extras=("naturalvoice", "naturalvoice-voice"),
    ),
    Bundle(
        id="vad",
        label="Speech detection",
        about="Live captions end a line at a pause, even in a noisy room.",
        extras=("vad", "vad-model"),
    ),
    Bundle(
        id="desktop",
        label="Desktop",
        about="Tessellate in its own window, with a tray icon on Windows.",
        extras=("desktop",),
    ),
    Bundle(
        id="languages",
        label="Languages",
        about="Translate a passage into Spanish, check grammar a second way, and spell-check French, German and Spanish, on this computer.",
        extras=("translate", "languagetool", "spell-fr", "spell-de", "spell-es"),
    ),
    Bundle(
        id="translate-languages",
        label="More translation languages",
        about="French, German, Italian and Portuguese with English, and Spanish back to English, for Translate this.",
        extras=("translate", *(f"translate-{lang}" for lang, _n, _p in _TRANSLATE_LANGUAGES)),
    ),
    Bundle(
        id="code",
        label="Code",
        about="Run Python files inside the app, and lint them, offline.",
        extras=("pyodide", "ruff"),
    ),
    Bundle(
        id="webreads",
        label="Web reads",
        about="Open sites that refuse the plain reader by presenting a browser's handshake, when you turn it on.",
        extras=("browserreads",),
    ),
)

BUNDLES_BY_ID = {bundle.id: bundle for bundle in BUNDLES}
