"""The optional installs (Settings, Extras): every `Extra` the app can install, one table.

Moved out of `extras.py` whole (L-world-class-914, a pure move); `extras` imports the names back, so `extras.EXTRAS` and the rest read as before. Data only: the install machinery stays in `extras.py`.
"""

from __future__ import annotations

from tessellate.core import languagetool_files
from tessellate.core.extra_downloads import Download
from tessellate.core.extras_model import (  # noqa: F401  (re-exported: callers and tests read them here)
    CAPTIONS_MODEL_FILE,
    CAPTIONS_MODEL_VERSION,
    Extra,
    LOCAL_MODEL_FILE,
    LOCAL_MODEL_VERSION,
    NATURAL_VOICE_VERSION,
    VAD_MODEL_VERSION,
    _spell_pack_extras,
    _translate_language_extras,
    _translate_pair_downloads,
)

#: Where `pywhispercpp` 1.5.1 has a wheel (checked per platform, 2026-11-11):
#: no macOS x86_64, Windows arm64 or musl Linux.
_CAPTIONS_PLATFORMS = ("windows-x86_64", "linux-x86_64", "linux-aarch64", "macos-arm64")

#: The wheels `piper-tts` 1.8.0 publishes (abi3: any CPython 3.9 or later).
_VOICE_PLATFORMS = ("windows-x86_64", "linux-x86_64", "linux-aarch64", "macos-arm64", "macos-x86_64")

#: The voice, from rhasspy/piper-voices at a commit (never `main`); both files are kept as named.
_PIPER_VOICES = "https://huggingface.co/rhasspy/piper-voices/resolve/cf910fb59f1d79ab3b625a63993a108751c6c25d/"

#: Silero VAD v5.1.2 at its commit (raw files keep a path, so no `main`).
_SILERO = "https://raw.githubusercontent.com/snakers4/silero-vad/6478567951ae5c9979ad7b234185b5515f4be7a1/"


#: The allowlist. Adding an entry here is the only way to make something
#: installable, which is the point.
EXTRAS: tuple[Extra, ...] = (
    Extra(
        id="pdfpages",
        label="Read scanned PDFs (pypdfium2)",
        enables="Turns the pages of a scanned PDF into images so your vision "
        "model can read them. Without it a PDF with no text layer can only be "
        "reported as a scan, not opened.",
        packages=("pypdfium2", "Pillow"),
        module="pypdfium2",
        size="~16 MB",
        caveat="Reading the pages still needs a vision or OCR model, see "
        "Settings, Models. This only supplies the images.",
    ),
    Extra(
        id="browserreads",
        label="Browser-like web reads (curl_cffi)",
        enables="Lets the web reader open sites that refuse it as a bot (Cloudflare and similar) "
        "by presenting a real browser's handshake. Used only when you turn on 'Read walled sites "
        "like a browser' under Settings, Web search, and only for a page that refused the plain reader.",
        packages=("curl_cffi",),
        module="curl_cffi",
        size="~8 MB",
        caveat="Still needs Web search switched on. Pages it reads are fetched like any other.",
    ),
    Extra(
        id="voice",
        label="Voice notes (faster-whisper)",
        enables="The dictation buttons: speak a note or a question and have it typed "
        "out, transcribed on this machine. Recordings are kept without it, "
        "and it transcribes them too.",
        packages=("faster-whisper",),
        module="faster_whisper",
        size="~50 MB, plus a model on first use",
    ),
    Extra(
        id="desktop",
        label="Desktop window (pywebview)",
        # Copy a reader of Settings sees: no command line (a stray ", `python
        # -m tessellate --desktop`" printed its backticks raw on the card).
        enables="Runs Tessellate in its own app window instead of a browser tab. "
        "On Windows it also adds a tray icon (open, view logs, restart, quit), "
        "so closing the window keeps the app running; elsewhere closing the "
        "window quits.",
        # pystray + Pillow are the tray icon; bundled with the same button
        # because a desktop window with no tray is the "always-open terminal"
        # complaint this was built to fix (see __main__._start_tray). Neither
        # blocks the window if missing, `_start_tray` just returns None and
        # the window closes for real, same as before the tray existed.
        packages=("pywebview", "pystray", "Pillow"),
        module="webview",
        size="~5 MB",
    ),
    Extra(
        id="semantic",
        label="Search by meaning (fastembed)",
        enables="Searching for what you meant rather than the words you used. "
        "Without it, search falls back to keywords and everything else works.",
        packages=("fastembed",),
        module="fastembed",
        #: Measured 2026-10-27: fastembed 0.9.1 and its wheels are 57 MB on
        #: Linux (onnxruntime 24 MB, numpy 17 MB), 40 MB beside the app's own
        #: packages. The model is a separate 67 MB from huggingface.co.
        size="~60 MB: ONNX Runtime, no PyTorch",
    ),
    Extra(
        id="documents",
        label="Import documents (markitdown)",
        enables="Turns PDFs, Word files and slides into notes: the "
        "Import a document button in Settings, Import & export.",
        # The three converter groups, not bare markitdown: since 0.1 a plain
        # `pip install markitdown` reads HTML and text and raises on exactly
        # the PDFs, Word files and slides this card (and the installer's
        # Documents box) promises. `xlsx`, `outlook` and the rest are left
        # out: nothing here offers them, and `all` pulls in Azure clients.
        packages=("markitdown[pdf,docx,pptx]",),
        module="markitdown",
        size="~20 MB",
    ),
    Extra(
        id="ocr",
        label="Search inside images (Tesseract OCR)",
        enables="Text found in an uploaded image (a whiteboard photo, a "
        "scanned page) becomes searchable in the Library's images, so a search "
        "for a word on that whiteboard finds the photo. The OCR workspace can "
        "also read a page with it, in the language you choose here.",
        packages=("pytesseract", "Pillow"),
        module="pytesseract",
        size="~10 MB",
        caveat="Also needs the separate 'tesseract' program on this computer, "
        "pip can't install that part, since it isn't a Python package. This "
        "button tries to install it automatically too (winget/brew/apt/dnf/"
        "pacman, whichever this system has); if that doesn't work, install it "
        "by hand (see INSTALL.md). Without it, uploads still work, they just "
        "get no searchable text.",
    ),
    #: **RapidOCR (WORLD_CLASS_PLAN row 31 item 97).** The owner asked for an
    #: OCR alternative to pytesseract. PaddleOCR's models on onnxruntime,
    #: pip-installable whole (no system program to fetch, the half of
    #: Tesseract that fails most), Apache-2.0. Optional on the person's own
    #: press like every row here, never a dependency.
    #: Tesseract stays the reader whenever it is ready (`ocr.engine`). In the
    #: Vision bundle beside it, deliberately: Tesseract's system program is
    #: the half an install most often fails to fetch (no winget, no admin), and
    #: a bundle whose promise is "read the text in pictures" should keep it on
    #: a machine where that half fails, at the cost of 60 MB that sits unused
    #: where Tesseract installs cleanly.
    #: The 1.x package name, whose `RapidOCR` call `ocr._rapidocr_lines` reads
    #: (it reads the 2.x `rapidocr` package's result shape too).
    Extra(
        id="rapidocr",
        label="Read images without Tesseract (RapidOCR)",
        enables="A second local reader for pictures and scanned pages, with "
        "nothing else to install: their text becomes searchable and the OCR "
        "workspace can read a page with it. Used when Tesseract isn't ready; "
        "Tesseract stays the reader whenever it is.",
        packages=("rapidocr_onnxruntime",),
        module="rapidocr_onnxruntime",
        #: Measured 2026-11-11 (`pip download rapidocr_onnxruntime`, cp313):
        #: 138 MB downloaded, about 113 MB of it new beside what the app ships.
        size="~140 MB, about 113 MB new",
        caveat="Its models read English and Chinese; the language chosen for "
        "Tesseract doesn't apply to it.",
    ),
    #: **Pyodide (INBOX 404).** The owner, 2026-09-24: "Run Python files: yes,
    #: as an opt-in extra". CPython compiled to WebAssembly, run by Run on a
    #: .py document inside the same sandbox as JavaScript, from these files
    #: served by `api/run_sandbox.py`. `pyodide-core` is the smallest release
    #: archive: the runtime and the standard library, no third-party
    #: packages, so `import numpy` says it is not there rather than
    #: downloading it. Only the six files the runtime loads are kept (the
    #: archive also carries a Node launcher and a python.exe nothing here
    #: runs). Licence: MPL-2.0 (its package.json), CPython's own under the
    #: PSF licence.
    #:
    #: **To bump:** take the newest non-prerelease tag from
    #: github.com/pyodide/pyodide/releases, download
    #: `pyodide-core-<tag>.tar.bz2`, and write its tag, size and
    #: `sha256sum` here; `tar tjf` it to check the six member names still
    #: exist. The marker records the version, so an installed older copy
    #: shows as not installed and Install fetches the new one.
    Extra(
        id="pyodide",
        label="Run Python files (Pyodide)",
        short_label="Pyodide",
        enables="Run on a .py document: the script runs in the same sandbox as "
        "JavaScript, with no network and none of your notes, and its print "
        "output and errors come back in the Output panel with a link to each "
        "line. Works offline once installed.",
        packages=("pyodide-core 314.0.7",),
        module="",
        size="~7 MB download, 14 MB on disk",
        caveat="The standard library only: packages such as numpy are not "
        "included. input() reads its lines from the Input box in the Output panel.",
        kind="download",
        version="314.0.7",
        licence="MPL-2.0",
        downloads=(
            Download(
                url="https://github.com/pyodide/pyodide/releases/download/314.0.7/"
                "pyodide-core-314.0.7.tar.bz2",
                sha256="2abdcc2e35208af406e07724cffa85bc582ced97e9028383ecf5462541393f95",
                size=6757104,
                unpack="tar",
                members=tuple(
                    (f"pyodide/{name}", name)
                    for name in (
                        "pyodide.mjs",
                        "pyodide.asm.mjs",
                        "pyodide.asm.wasm",
                        "python_stdlib.zip",
                        "pyodide-lock.json",
                        "package.json",
                    )
                ),
            ),
        ),
    ),
    #: **Ruff (L-documents-50, DOCUMENTS_PLAN 25 row 4).** The Python linter, written in Rust and
    #: compiled to WebAssembly (`@astral-sh/ruff-wasm-web`, MIT). Its `.wasm` is 10 MB, over the
    #: 5 MB line for vendoring, so it is an optional download like Pyodide: an unused import, a
    #: name that is not defined and the like underline in a .py document, with Ruff's own fix
    #: where it has one. The page loads it lazily, from `api/run_sandbox.py`'s `/documents/ruff/`.
    #: **To bump:** take the version from registry.npmjs.org, write its tarball `dist.size` and
    #: `sha256sum`, and check the three member names still exist.
    Extra(
        id="ruff",
        label="Python lint (Ruff)",
        short_label="Ruff",
        enables="Underlines in a .py document for an unused import or variable, a name that is "
        "not defined and similar mistakes, with Ruff's own fix where it has one. It runs in the "
        "page, on this computer, and works offline once installed.",
        packages=("ruff-wasm-web 0.17.5",),
        module="",
        size="~3.7 MB download, 10 MB on disk",
        caveat="Checks the rules Ruff turns on by default (syntax, imports, undefined names); "
        "style rules are off.",
        kind="download",
        version="0.17.5",
        licence="MIT",
        downloads=(
            Download(
                url="https://registry.npmjs.org/@astral-sh/ruff-wasm-web/-/ruff-wasm-web-0.17.5.tgz",
                sha256="5bdb5e6cc24ccb1036a637ebab9452338971ff5f7ed2bc7d5f293bcb3709e723",
                size=3739705,
                unpack="tar",
                members=(
                    ("package/ruff_wasm.js", "ruff_wasm.js"),
                    ("package/ruff_wasm_bg.wasm", "ruff_wasm_bg.wasm"),
                    ("package/LICENSE", "LICENSE.txt"),
                ),
            ),
        ),
    ),
    #: **LanguageTool (INBOX 1731 (f)).** The owner, 2026-11-10: "can we like
    #: incorporate all of it or whatever you suggest??". A second grammar
    #: checker, a separate Java program (LGPL-2.1, so it is run, never linked):
    #: `core/languagetool.py` starts it on 127.0.0.1 when the person's
    #: document is checked and the page merges its findings with Harper's.
    #: Only the jars are kept (`core/languagetool_files.py`). It needs a Java
    #: runtime this app does not ship, said on the card and enforced in
    #: `unavailable_reason`. **To bump:** take the newest
    #: `LanguageTool-<n>.zip` from languagetool.org/download, write its
    #: size and `sha256sum` here and regenerate the member names.
    Extra(
        id="languagetool",
        label="A second grammar checker (LanguageTool)",
        short_label="LanguageTool",
        enables="A second opinion on grammar and style in documents and notes, "
        "run by a local program on this computer and merged with the built-in "
        "checker's findings. Nothing you write leaves this computer, and it "
        "is only started while you are writing.",
        packages=("LanguageTool 6.6",),
        module="",
        size="~252 MB download, ~200 MB on disk",
        caveat="Needs Java 17 or newer already installed (java on the path); "
        "this app does not install it. Off until you install it here.",
        kind="download",
        version="6.6",
        licence="LGPL-2.1",
        downloads=(
            Download(
                url="https://languagetool.org/download/LanguageTool-6.6.zip",
                sha256="53600506b399bb5ffe1e4c8dec794fd378212f14aaf38ccef9b6f89314d11631",
                size=251998221,
                unpack="zip",
                members=languagetool_files.MEMBERS,
                trees=languagetool_files.TREES,
                tree_skip=languagetool_files.TREE_SKIP,
            ),
        ),
    ),
    *_spell_pack_extras(),
    #: **needle (INBOX 302).** The owner, 2026-09-24: "Yes, as an extra"
    #: (opt-in, telemetry forced off). A 121M-parameter tool-calling model
    #: from Cactus Compute: `ai/needle_provider.py` drives its engine through
    #: `ctypes`, and the agent uses it to pick tools when no Ollama or
    #: OpenAI-compatible backend answers. It writes no prose.
    #:
    #: Licence **Apache-2.0**, checked 2026-09-24 for both halves: the
    #: LICENSE file at the pinned commit (downloaded with the rest, below)
    #: and the Hugging Face card's `license: apache-2.0`. The engine is the
    #: `libcactus` library out of the per-platform `cactus_runtime` wheels
    #: (the Python package itself is not used). **Engine 4.1.0** (L-chat-241,
    #: 2026-11-14): same weights, 40-case bench 0.85 to 0.875 tool accuracy and
    #: p50 67.9 s to 12.4 s. The wheels are pinned to revision 4e822c90 of
    #: `Cactus-Compute/cactus` under `releases/4.1.0/python/`; the weights and
    #: LICENSE stay at the needle3 commit b274efc. All eight wheels were read
    #: for their imports (`core/native_imports.py`) at install time.
    #:
    #: **To bump:** `curl https://huggingface.co/api/models/Cactus-Compute/
    #: cactus/tree/<rev>/releases/<ver>/python` lists each wheel with its
    #: `lfs.oid`, which is its sha256.
    Extra(
        id="needle",
        label="Tool calling without Ollama (needle)",
        short_label="needle",
        enables="A small built-in model the assistant uses to pick and fill "
        "tools (make a note, set a reminder, search) when no Ollama or other "
        "model server is running. It runs tools; it does not write replies.",
        packages=("cactus_runtime 4.1.0",),
        module="",
        size="~36 MB",
        caveat="Runs offline, inside the app. needle's own tools send usage "
        "data by default; Tessellate uses only its engine, checks at install "
        "that it imports no network calls, and switches that setting off "
        "anyway. Nothing for you to do.",
        kind="download",
        version="4.1.0",
        licence="Apache-2.0",
        downloads=(
            *(
                Download(
                    url="https://huggingface.co/Cactus-Compute/cactus/resolve/"
                    "4e822c9036be2eb0e47ef556df32a818bb1572ef/releases/4.1.0/python/"
                    f"cactus_runtime-4.1.0-py3-none-{tag}.whl",
                    sha256=sha,
                    size=size,
                    unpack="zip",
                    members=((f"cactus/libcactus.{ext}", f"libcactus.{ext}"),),
                    platform=key,
                    inspect_imports=True,
                )
                for key, tag, ext, sha, size in (
                    ("linux-x86_64", "manylinux2014_x86_64", "so",
                     "e4a1c56e23b62fda5dcd62ece09b6757d350c7d8d909200ef2e10a68048a095f", 856875),
                    ("linux-aarch64", "manylinux2014_aarch64", "so",
                     "b0b375732949fb37caaff8a93e97a7e90aaa4ee4f08e5ff956fa2d1bd0efbc18", 823130),
                    ("linux-x86_64-musl", "musllinux_1_2_x86_64", "so",
                     "113bd99cf56c9ac36550ab84ee6c9622f67d636884d81238647a4689aeb760f8", 857854),
                    ("linux-aarch64-musl", "musllinux_1_2_aarch64", "so",
                     "3151d11f7379315cc2cf52cfb5bd23e3cd937021061008205a08da11f63be407", 822675),
                    ("macos-arm64", "macosx_11_0_arm64", "dylib",
                     "82037b01d8eb22125e1610b2c19d89ab7149b5775a70ef5a806ec4005466ec5c", 722631),
                    ("macos-x86_64", "macosx_11_0_x86_64", "dylib",
                     "a132faeb0fe1b42a58bdfef20f4b26d890dfd829b4faf6efc5e58661a51f95dd", 780938),
                    ("windows-x86_64", "win_amd64", "dll",
                     "300f66c30a67e907686edd35f05b45ce82b78ae9449214f6776df983dcb2178f", 866115),
                    ("windows-arm64", "win_arm64", "dll",
                     "52d6db6346b33570ac1e4510f46d039f694fc1a9651766cae10347b1c2cab917", 785566),
                )
            ),
            Download(
                url="https://huggingface.co/Cactus-Compute/needle3/resolve/"
                "b274efcb211a9eef48c9a88da4b43bd569696a39/needle3.cact",
                sha256="c9d915eca282ed42d1a09b143b592adb4cc6744ffe2d294adf5cfc5548170c38",
                size=35335380,
                unpack="file",
                members=(("", "needle3.cact"),),
            ),
            Download(
                url="https://huggingface.co/Cactus-Compute/needle3/resolve/"
                "b274efcb211a9eef48c9a88da4b43bd569696a39/LICENSE",
                sha256="cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
                size=11358,
                unpack="file",
                members=(("", "LICENSE"),),
            ),
        ),
    ),
    #: **The offline translator (WORLD_CLASS 28.5 row 10, Brief 83).** The
    #: owner, 2026-10-10: "What about ai free translations?" Bergamot, the
    #: engine behind Firefox's translations (marian-nmt compiled to
    #: WebAssembly), and English to Spanish; Spanish back into English, French,
    #: German, Italian and Portuguese are packages of their own beside it
    #: (`_translate_language_extras`, L-world-class-41, L-world-class-628). The engine
    #: runs in a Web Worker in the page (`frontend/js/translate-worker.js`)
    #: under the app's own policy, which already allows WebAssembly for the
    #: grammar checker; these files are served from the data dir by
    #: `api/routes_translate.py`, never from the repository.
    #:
    #: Licences, read 2026-10-10: the engine is MPL-2.0 (the repository's
    #: LICENSE, downloaded with it, and the npm package's `license`); the
    #: model files are MPL-2.0 (`mozilla/translations` README). The WASM
    #: carries marian-nmt and intgemm (MIT), sentencepiece, ruy and
    #: ssplit-cpp (Apache-2.0); docs/THIRD_PARTY.md lists them.
    #:
    #: Measured (Brief 83, Node 22 and Chromium): a 94-word paragraph in
    #: 340 to 550 ms on one thread; the first call pays about 1.4 s to load.
    #:
    #: **To bump:** the engine is `@browsermt/bergamot-translator` on npm
    #: (`npm view @browsermt/bergamot-translator dist`, then `sha256sum` the
    #: tarball); the pairs are `_TRANSLATE_PAIRS`, which says how to add one.
    #: A new pair goes in a language package, never here: bumping this
    #: version makes every English to Spanish install download again.
    Extra(
        id="translate",
        label="Translate offline (Bergamot, English to Spanish)",
        short_label="the translator",
        enables="Translate this, in the command palette: a passage of a note, "
        "a document or a reading turned from English into Spanish (or another "
        "language, or back, with its translation package) on this computer in "
        "about a second, with no model and nothing sent anywhere.",
        packages=("bergamot-translator 0.4.9", "en-es model"),
        module="",
        size="~27 MB download, 42 MB on disk",
        caveat="A small on-device model: good for the gist and a first draft, "
        "not for legal or medical text. English to Spanish; Spanish back into "
        "English, French, German, Italian and Portuguese are translation "
        "packages of their own (More translation languages).",
        kind="download",
        #: Kept at the English to Spanish version so an install from before the
        #: language packages still counts (L-world-class-628).
        version="0.4.9-enes-1",
        licence="MPL-2.0",
        downloads=(
            Download(
                url="https://registry.npmjs.org/@browsermt/bergamot-translator/-/"
                "bergamot-translator-0.4.9.tgz",
                sha256="9011be93222d839d7448ffdf00549d53ce8f541fd782ffc79779d1756397c41f",
                size=1852075,
                unpack="tar",
                members=tuple(
                    (f"package/worker/{name}", name)
                    for name in ("bergamot-translator-worker.js", "bergamot-translator-worker.wasm")
                ),
            ),
            Download(
                url="https://raw.githubusercontent.com/browsermt/bergamot-translator/v0.4.5/LICENSE",
                sha256="1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5",
                size=16725,
                unpack="file",
                members=(("", "LICENSE"),),
            ),
            *_translate_pair_downloads("en-es"),
        ),
    ),
    *_translate_language_extras(),
    #: **Built-in model runner (L-chat-873).** Two rows, the captions shape:
    #: the engine (`llama-cpp-python`, llama.cpp compiled in, MIT) and the
    #: pinned GGUF below. The app never imports the engine: `ai/llama_helper.py`
    #: does, as a child process (`ai/llama_process.py`), and "Built-in" in
    #: Settings, Models talks to it over loopback (`ai/llama_client.py`).
    #: llama-server and LM Studio still work as an OpenAI-compatible backend.
    Extra(
        id="localllm",
        label="Built-in model runner (llama-cpp-python)",
        short_label="Built-in model runner",
        enables="Runs a GGUF chat model on this computer, for machines where "
        "installing Ollama is not an option. Needs the built-in model below "
        "as well; the Built-in model bundle installs both.",
        packages=("llama-cpp-python",),
        module="llama_cpp",
        size="~30 MB, and it compiles on some platforms",
        licence="MIT",
    ),
    #: **To bump the model:** a Hugging Face `resolve/<commit>/` URL (a commit,
    #: never `main`), `sha256sum` and the byte size, written here; the marker
    #: records the version. Read 2026-12-21: Apache-2.0 (the model card).
    Extra(
        id="localmodel",
        label="Built-in model (Qwen2.5 0.5B Instruct)",
        short_label="Built-in model",
        enables="The small chat model the built-in runner reads. It is read "
        "from this computer's data folder; nothing is sent anywhere after "
        "the download.",
        packages=("Qwen2.5 0.5B Instruct Q4_K_M",),
        module="",
        size="~470 MB download",
        caveat="Small and quick rather than clever: for short answers and "
        "filing, not long reasoning. A bigger model in Ollama answers better.",
        kind="download",
        version=LOCAL_MODEL_VERSION,
        licence="Apache-2.0",
        downloads=(
            Download(
                url="https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/"
                "9217f5db79a29953eb74d5343926648285ec7e67/qwen2.5-0.5b-instruct-q4_k_m.gguf",
                sha256="74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db",
                size=491400032,
                unpack="file",
                members=(("", LOCAL_MODEL_FILE),),
            ),
        ),
    ),
    #: **Speaker labels by voice (BACKLOG 102 item 8, gap 12; the owner,
    #: 2026-11-11).** Two entries, one bundle: the engine (sherpa-onnx, which
    #: carries onnxruntime; no torch) and the two pinned model files it reads.
    #: `ai/diarize.py` is the only caller. Licences, read 2026-11-11: sherpa-onnx
    #: Apache-2.0; the pyannote segmentation 3.0 model MIT (the licence file
    #: ships in the archive and is kept); the WeSpeaker ResNet34 embedding
    #: model Apache-2.0 (its Hugging Face card).
    #:
    #: Measured 2026-11-11 on Linux x86_64, Python 3.13: the sherpa-onnx 2.0.1
    #: wheel is 4.3 MB with its core library; the models are 7.0 MB and 26.5 MB.
    Extra(
        id="speakers",
        label="Speaker labels, engine (sherpa-onnx)",
        enables="Tells voices apart in a recording, on this computer, so a "
        "transcript reads Speaker 1, Speaker 2 and so on. Needs the speaker "
        "models below as well; the Speakers bundle installs both.",
        packages=("sherpa-onnx",),
        module="sherpa_onnx",
        size="~5 MB: ONNX Runtime, no PyTorch",
    ),
    #: **To bump:** the segmentation archive is on
    #: github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-segmentation-models, the
    #: embedding file on `.../speaker-recongition-models` (sic); `sha256sum`
    #: each and write its size here. The marker records the version.
    Extra(
        id="speakermodels",
        label="Speaker labels, models (pyannote and WeSpeaker)",
        short_label="Speaker models",
        enables="The two small models that tell voices apart. They are read "
        "from this computer's data folder; nothing is sent anywhere after the "
        "download.",
        packages=("pyannote-segmentation 3.0", "wespeaker-resnet34 en"),
        module="",
        size="~34 MB download",
        caveat="Good for a few people taking turns in clear audio; overlapping "
        "talk and similar voices can be merged or split wrongly. Rename a label "
        "once and it stays for that recording.",
        kind="download",
        version="seg3.0-wespeaker-en-1",
        licence="MIT and Apache-2.0",
        downloads=(
            Download(
                url="https://github.com/k2-fsa/sherpa-onnx/releases/download/"
                "speaker-segmentation-models/sherpa-onnx-pyannote-segmentation-3-0.tar.bz2",
                sha256="24615ee884c897d9d2ba09bb4d30da6bb1b15e685065962db5b02e76e4996488",
                size=6958444,
                unpack="tar",
                members=(
                    ("sherpa-onnx-pyannote-segmentation-3-0/model.onnx", "segmentation.onnx"),
                    ("sherpa-onnx-pyannote-segmentation-3-0/LICENSE", "LICENSE-segmentation"),
                ),
            ),
            Download(
                url="https://github.com/k2-fsa/sherpa-onnx/releases/download/"
                "speaker-recongition-models/wespeaker_en_voxceleb_resnet34.onnx",
                sha256="5ef208a9da1453335308a6b6f4e6dfbd7e183a38b604de0a57664f45d257fe94",
                size=26534365,
                unpack="file",
                members=(("", "embedding.onnx"),),
            ),
        ),
    ),
    #: **Live captions (WORLD_CLASS_PLAN 28.5 row 9, Brief 82b; INBOX 1777)**,
    #: two rows in the speaker-labels shape. The engine is `pywhispercpp`
    #: (whisper.cpp 1.8.5 compiled in, MIT), whose wheels bundle their own C++
    #: runtimes; the app never imports it, `ai/captions_helper.py` does, as a
    #: child process (`ai/captions_process.py`). **Wheels exist for** Windows
    #: x86_64, Linux x86_64 and aarch64 (glibc) and macOS arm64, hence
    #: `platforms`; elsewhere the row says so and captions use the Voice notes
    #: engine. **To bump:** `pip download pywhispercpp==X --no-deps` per
    #: platform to check a wheel exists, bump the pin here.
    Extra(
        id="captions",
        label="Live captions, engine (whisper.cpp)",
        short_label="Live captions engine",
        enables="Turns what the microphone hears into text as you speak, on "
        "this computer. Needs the caption model below as well; the Live "
        "captions bundle installs both.",
        packages=("pywhispercpp==1.5.1",),
        module="pywhispercpp",
        size="~5 MB, plus NumPy if it is not here yet",
        licence="MIT",
        platforms=_CAPTIONS_PLATFORMS,
    ),
    #: **To bump the model:** a Hugging Face `resolve/<commit>/` URL (a commit,
    #: never `main`, so the bytes cannot move), `sha256sum` and the byte size
    #: of the file, written here; the marker records the version. Full-precision
    #: tiny.en is 77,704,715 bytes (sha256 921e4cf8…0b1f), the q5_1 file is
    #: smaller and was chosen for the download.
    Extra(
        id="captionmodel",
        label="Live captions, model (tiny.en)",
        short_label="Live captions model",
        enables="The small English speech model the caption engine reads. It "
        "is read from this computer's data folder; nothing is sent anywhere "
        "after the download.",
        packages=("whisper.cpp tiny.en q5_1",),
        module="",
        size="~32 MB download",
        caveat="English only, and quick rather than exact: names and rare "
        "words can come out wrong.",
        kind="download",
        version=CAPTIONS_MODEL_VERSION,
        licence="MIT",
        platforms=_CAPTIONS_PLATFORMS,
        downloads=(
            Download(
                url="https://huggingface.co/ggerganov/whisper.cpp/resolve/"
                "5359861c739e955e79d9a303bcbc70fb988958b1/ggml-tiny.en-q5_1.bin",
                sha256="c77c5766f1cef09b6b7d47f21b546cbddd4157886b3b5d6d4f709e91e66c7c2b",
                size=32166155,
                unpack="file",
                members=(("", CAPTIONS_MODEL_FILE),),
            ),
        ),
    ),
    #: **Natural voice (Q34, WORLD_CLASS rows 35 and 37).** Piper from OHF-Voice/piper1-gpl
    #: (GPL-3.0-or-later, which combines into this AGPL-3.0 app; the MIT rhasspy/piper is archived),
    #: a pip extra, and one voice as a pinned download. The voice is `en_US-ljspeech-medium`
    #: (MODEL_CARD: "License: public domain", the LJ Speech data). **To add a voice:** read its
    #: MODEL_CARD licence, take both files at the same commit, write each `sha256sum` and byte size.
    Extra(
        id="naturalvoice",
        label="Natural voice, engine (Piper)",
        short_label="Natural voice engine",
        enables="Reads notes, answers and audio overviews aloud in a natural voice, made on this "
        "computer. Needs the voice below as well; the Natural voice bundle installs both.",
        packages=("piper-tts==1.8.0",),
        module="piper",
        size="~34 MB, plus onnxruntime if it is not here yet",
        licence="GPL-3.0-or-later",
        platforms=_VOICE_PLATFORMS,
    ),
    Extra(
        id="naturalvoice-voice",
        label="Natural voice, English (LJ Speech)",
        short_label="Natural voice",
        enables="The US English voice the engine speaks with. It is read from this computer's data "
        "folder; nothing is sent anywhere after the download.",
        packages=("Piper voice en_US-ljspeech-medium",),
        module="",
        size="~64 MB download",
        caveat="English only. About five times faster than real time on one core (measured "
        "4.9 s of speech in 1.1 s).",
        kind="download",
        version=NATURAL_VOICE_VERSION,
        licence="Public domain",
        platforms=_VOICE_PLATFORMS,
        downloads=(
            Download(
                url=_PIPER_VOICES + "en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx",
                sha256="6f52a751e2349abe7a76735eb09dc1875298c77ea2342ffd2fef79ff81b87f22",
                size=63531379,
                unpack="file",
                members=(("", "en_US-ljspeech-medium.onnx"),),
            ),
            Download(
                url=_PIPER_VOICES + "en/en_US/ljspeech/medium/en_US-ljspeech-medium.onnx.json",
                sha256="141d612cc0a95ed7efc1ca936b845c2364967f2e9217c5dbfcf69fc4d6c65860",
                size=4972,
                unpack="file",
                members=(("", "en_US-ljspeech-medium.onnx.json"),),
            ),
        ),
    ),
    #: **Speech detection (Brief 87, L691).** Silero VAD (MIT) read straight through onnxruntime: no
    #: torch, no `silero-vad` wheel. The model is one file from snakers4/silero-vad at the commit the
    #: v5.1.2 tag names (never `master`). **To change it:** take the new file at one commit, write its
    #: `sha256sum` and byte size, and bump the version.
    Extra(
        id="vad",
        label="Speech detection, engine (onnxruntime)",
        short_label="Speech detection engine",
        enables="Finds where speech is in a recording, on this computer. Needs the model below as "
        "well; the Speech detection bundle installs both.",
        packages=("onnxruntime",),
        module="onnxruntime",
        size="~24 MB, nothing if the natural voice or OCR already brought it",
        licence="MIT",
    ),
    Extra(
        id="vad-model",
        label="Speech detection, model (Silero VAD)",
        short_label="Speech detection model",
        enables="The small model that tells speech from silence and noise. It is read from this "
        "computer's data folder; nothing is sent anywhere after the download.",
        packages=("Silero VAD v5.1.2",),
        module="",
        size="~2.3 MB download",
        caveat="Trained on many languages; very quiet speech and music can be missed or kept.",
        kind="download",
        version=VAD_MODEL_VERSION,
        licence="MIT",
        downloads=(
            Download(
                url=_SILERO + "src/silero_vad/data/silero_vad.onnx",
                sha256="2623a2953f6ff3d2c1e61740c6cdb7168133479b267dfef114a4a3cc5bdd788f",
                size=2327524,
                unpack="file",
                members=(("", "silero_vad.onnx"),),
            ),
        ),
    ),
)
