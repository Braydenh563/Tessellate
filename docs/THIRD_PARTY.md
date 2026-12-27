# Third-party code and data

Tessellate is AGPL-3.0 and runs offline, so what it borrows ships inside the
repository rather than being fetched. This page credits every library vendored
into it, with the version and licence it came under; each one's licence text
sits beside it. `tests/test_vendor_manifest.py` fails the build when a file
under `src/tessellate/vendor/` or `frontend/vendor/` is missing from this page.

## Python (`src/tessellate/vendor/`)

| Library | Files | Version | Licence | Source | Used by |
| --- | --- | --- | --- | --- | --- |
| VADER sentiment | `vaderSentiment.py` | 3.3.2 | MIT (`vaderSentiment.LICENSE.txt`) | https://github.com/cjhutto/vaderSentiment | `ai/sentiment.py`, the clearly glad or upset fallback behind the mood, persona tone and remark tables; its two lexicons sit in `ai/data/vader/` |
| FlashText | `flashtext.py` | 2.7 | MIT (`flashtext.LICENSE.txt`) | https://github.com/vi3k6i5/flashtext | `ai/taxonomy.py`, matching the taxonomy pack's phrases in a note |

## Reference data (`src/tessellate/data/`)

What the composer answers general questions from with no model running, built by `scripts/build_reference.py` and read by `ai/composer_reference.py`. An answer that uses one names it.

| Library | Files | Version | Licence | Source | Changed |
| --- | --- | --- | --- | --- | --- |
| WordNet | `dictionary.shelf`, `thesaurus.json` | 3.0 | WordNet licence (kept inside each file) | https://wordnet.princeton.edu | the commoner words only, up to a few senses each; the thesaurus holds words of one meaning, built by `scripts/build_thesaurus.py` |
| Simple English Wikipedia | `reference.shelf` | November 2023 | CC BY-SA 4.0 | https://simple.wikipedia.org | openings only, of about 14,000 articles, without the sentences whose figure or foreign word the dump had lost, and dated where one says who holds a place now; the text stays under CC BY-SA 4.0 |
| potion-base-2M, the table of words only | `likeness.bin` | December 2026 | MIT (`likeness.LICENSE.txt`) | https://huggingface.co/minishlab/potion-base-2M | 26,503 plain English words, 64 numbers each, a byte a number; built by `scripts/build_likeness.py`, read by `ai/composer_words_alike.py`; no model is shipped or run |
| Wikidata | `countries.json` | December 2026 | CC0 1.0 | https://www.wikidata.org | capital, currency, language, continent and population of each country |
| United Nations, World Population Prospects 2024 | `countries.json` | December 2026 | CC BY 3.0 IGO | https://population.un.org/wpp/ | population, mid-2024, rounded, of the countries whose Wikidata figure is years old |

## Python packages (`requirements.txt`)

Installed with pip, not vendored; each licence is in the package's own metadata. All AGPL-compatible, each added with its first use (L-chat-64).

| Library | Files | Version | Licence | Source | Used by |
| --- | --- | --- | --- | --- | --- |
| holidays | the `holidays` package | 0.109 | MIT | https://github.com/vacanza/holidays | `ai/recognise_holidays.py`, the dates of Easter, Good Friday, Boxing Day, Thanksgiving and the days one country keeps (Anzac Day, Diwali, Memorial Day and others) |
| python-dateutil | the `dateutil` package | 2.9 or later | Apache-2.0 or BSD-3-Clause | https://github.com/dateutil/dateutil | `core/ics_series.py`, walking a calendar file's repeats |
| Unicode CLDR windowsZones | `core/ics_zones.py` (the default zone of each Windows name) | tzdata 2021a | Unicode License v3 | https://github.com/unicode-org/cldr | reading Outlook's time zone names |
| inflect | the `inflect` package | 7.6.0 | MIT | https://github.com/jaraco/inflect | `ai/realise.py`, plurals and "a" or "an" in counted nouns and in the chat digests |
| rapidfuzz | the `rapidfuzz` package | 3.14.6 | MIT | https://github.com/rapidfuzz/RapidFuzz | `ai/object_acts.py` and `ai/close_names.py`, the close names a missing tag, category, filter or greeting name finds; near names in the suggestions inbox and the category tidy |

## Browser (`frontend/vendor/`)

Every file below is listed with its sha256, size, version, upstream and licence
in `frontend/vendor/PROVENANCE.json`, written from this table by
`scripts/vendor_provenance.py` (`tests/test_vendor_provenance.py` rechecks the hashes).

| Library | Files | Version | Licence | Source | Used by |
| --- | --- | --- | --- | --- | --- |
| CodeMirror 6 | `codemirror/` | packages pinned in `codemirror/package.json` (view 6.x) | MIT (`codemirror/LICENSE`) | https://codemirror.net | the documents editor's source mode |
| Emmet | `emmet/` | 2.4.11 | MIT (`emmet/LICENSE`) | https://github.com/emmetio/emmet | abbreviations in the code editor |
| js-beautify | `js-beautify/` | 2.0.3 | MIT (`js-beautify/LICENSE`) | https://github.com/beautifier/js-beautify | Format on a whole JavaScript, CSS or HTML document, loaded on demand by `documents-code.js` |
| sucrase | `sucrase/` | 3.35.1 (bundled by `sucrase/build.sh`) | MIT (`sucrase/LICENSE`) | https://github.com/alangpierce/sucrase | running a TypeScript document: the types are stripped, not checked, loaded on demand by `run-core.js` |
| JS-Interpreter | `js-interpreter/` | commit 45d00b0 (2026-06-12; `interpreter.js` with its Acorn, minified by `js-interpreter/build.sh`) | Apache-2.0, Acorn MIT (`js-interpreter/LICENSE`) | https://github.com/NeilFraser/JS-Interpreter | Debug on a JavaScript or TypeScript document: the run sandbox steps the script line by line (`api/run_sandbox.py`), handed over by `run-core.js` on demand |
| sql.js | `sqljs/` | 1.14.2 (`sql-wasm.js` and `sql-wasm.wasm`, copied by `sqljs/build.sh`) | MIT (`sqljs/LICENSE`) | https://github.com/sql-js/sql.js | running a SQL document against an in-memory SQLite in the run sandbox, fetched on demand by `run-core.js` |
| Harper | `harper/` | harper.js 2.10.0 | Apache-2.0 (`harper/LICENSE`) | https://github.com/Automattic/harper | grammar checking in documents, as WebAssembly |
| D3 | `d3.v7.min.js` | 7.9.0 | ISC (`d3.LICENSE.txt`) | https://d3js.org | the graph and the whiteboard's layouts |
| p5.js | `p5.min.js` | 1.11.13 | LGPL-2.1 (`p5.LICENSE.txt`) | https://p5js.org | Run on a p5.js sketch document (`run-core.js` hands the file to the run sandbox) |
| Atkinson Hyperlegible | `atkinson/` | latin subset, 400 and 700 with their italics (woff2) | SIL OFL 1.1 (`atkinson/LICENSE`) | https://github.com/googlefonts/atkinson-hyperlegible | Appearance, Font, Readable: the `--ui-font` face, declared in `00-tokens-shell.css` |
| Lexend | `lexend/` | 1.007 variable, latin and latin-ext subsets (woff2, unchanged from `@fontsource-variable/lexend` 5.3.1) | SIL OFL 1.1 (`lexend/LICENSE`) | https://github.com/googlefonts/lexend | Appearance, Font and Note text, Lexend: declared in `fonts-lazy.css`, fetched when chosen or shown in the lists |
| Literata | `literata/` | 3.103 variable, latin and latin-ext subsets with their italics (woff2, unchanged from `@fontsource-variable/literata` 5.3.1) | SIL OFL 1.1 (`literata/LICENSE`) | https://github.com/googlefonts/literata | Appearance, Font and Note text, Literata: declared in `fonts-lazy.css`, fetched when chosen or shown in the lists |
| OpenDyslexic | `opendyslexic/` | 0.910.12, 400 and 700 (woff2, unchanged from `@fontsource/opendyslexic` 5.3.1: the name is reserved, so never subset it) | SIL OFL 1.1 (`opendyslexic/LICENSE`) | https://github.com/antijingoist/opendyslexic | Appearance, Font and Note text, OpenDyslexic: declared in `fonts-lazy.css`, fetched when chosen or shown in the lists |
| Patrick Hand | `patrickhand/` | 400, latin and latin-ext (woff2, unchanged from `@fontsource/patrick-hand` 6.0.0) | SIL OFL 1.1 (`patrickhand/LICENSE`) | https://fonts.google.com/specimen/Patrick+Hand | The hand face of a board text box and of `{{font=hand}}`: declared in `00-tokens-shell.css`, fetched when drawn |
| Emoji data | `emoji/` | emojibase-data 18.0.0, emoji 15.0 (`emoji.json`: 1,870 emoji with their CLDR names and keywords, GitHub shortcodes and skin tones, built by `scripts/build_emoji_data.py`) | MIT (`emoji/LICENSE`) | https://github.com/milesj/emojibase | the emoji picker (`icon-picker.js`, fetched on first use) and the `:shortcode:` completion in documents |
| Phosphor Icons | `phosphor/` | the web font build, regular weight plus a fill-weight subset of the tab-bar icons | MIT (`phosphor/LICENSE`) | https://phosphoricons.com | every icon in the app |
| Mermaid | `mermaid/` | 12.4.1 (`mermaid.min.js`, unchanged from the npm package; `mermaid/VERSION.txt`) | MIT (`mermaid/LICENSE`) | https://mermaid.js.org | drawing every ```` ```mermaid ```` fence (flowchart, sequence, class, state, ER, Gantt, pie, mind map, timeline and the rest) in documents and chat, inside a sandboxed same-origin frame loaded on first use (`mermaid-frame.js`) |
| MathLive | `mathlive/` | 0.111.1 (`mathlive.min.js` and `fonts/`, unchanged from the npm package; `mathlive/VERSION.txt`) | MIT (`mathlive/LICENSE`) | https://github.com/arnog/mathlive | the Word-style equation field: click a drawn equation to edit it, and the equation editor's field and LaTeX toggle, loaded on demand by `math-field.js` |
| perfect-freehand | `perfect-freehand/` | 1.2.3 (`perfect-freehand.min.js`, the npm CommonJS build wrapped as a classic script by `build.sh`; `perfect-freehand/VERSION.txt`) | MIT (`perfect-freehand/LICENSE`) | https://github.com/steveruizok/perfect-freehand | the whiteboard's smoothed, pressure-aware pen and marker strokes, loaded with the board scripts |
| noble-ciphers | `noble-ciphers/` | 2.5.0 (`noble-gcm.min.js`, its AES-GCM alone, bundled by `build.sh` from `package.json`) | MIT (`noble-ciphers/LICENSE`) | https://github.com/paulmillr/noble-ciphers | sealing the words being typed when a tab is locked, where the browser gives a page no Web Crypto (plain http from another device), loaded on demand by `held-files.js` |
| Mammoth | `mammoth/` | 1.13.0 (`mammoth.browser.min.js`) | BSD-2-Clause (`mammoth/LICENSE`) | https://github.com/mwilliamson/mammoth.js | reading a .docx imported into the Library, loaded on demand by `documents-word.js` |
| docx | `docx/` | 9.10.0 (`dist/index.iife.js` minified) | MIT (`docx/LICENSE`) | https://github.com/dolanmiu/docx | writing a document as .docx (Download as Word), loaded on demand by `documents-word.js` |
| citeproc-js | `citeproc/` | 2.5.0 (`citeproc_commonjs.js` minified to `citeproc.min.js`, a classic script), with the CSL locales en-US and en-GB | AGPL-3.0 or later (also offered under CPAL; AGPL taken), locales CC BY-SA 3.0 (`citeproc/LICENSE`) | https://github.com/juris-m/citeproc-js, https://github.com/citation-style-language/locales | running a citation style a person added (.csl), loaded on demand by `documents-cite-styles.js` |
| Spelling second opinion | `spelling/` | nspell, the en_AU and en_GB-ise Hunspell dictionaries, SCOWL frequency lists; see `spelling/build.sh` | nspell MIT, dictionaries and lists SCOWL (`spelling/LICENSE`, section below) | https://github.com/wooorm/nspell | the second opinion on Harper's word lints (INBOX 1731) |
| English word list | `wordlist/` | built by `wordlist/build.sh` | the English Speller Database licence (`wordlist/LICENSE`) | https://wordlist.aspell.net | the documents editor's spelling check |
| Natural Earth | `natural-earth/` | 5.2.0-pre (December 2026), built by `natural-earth/build.py` | public domain (`natural-earth/LICENSE`) | https://www.naturalearthdata.com | the coasts, ground, shallows and city lights of the Above the Earth screensaver |
| Python standard library table | `python-stdlib/` | built by `scripts/gen_python_completions.py` | PSF License Agreement (`python-stdlib/LICENSE`) | https://docs.python.org/3/license.html | a Python document's completions after `module.` and its hover card |

## Spelling second opinion (`frontend/vendor/spelling/`)

Loaded by the grammar worker only, on the first word that needs them
(INBOX 1731). One licence file for the folder, `spelling/LICENSE`, with the
dictionaries' own README beside it; `spelling/build.sh` says how each file was
made. Not in the table above because no page script calls them.

- **nspell** 2.1.5 with **is-buffer** 2.0.5: MIT, https://github.com/wooorm/nspell. `nspell.js`, bundled by hand into one ES module; reads the Hunspell files below.
- **Hunspell dictionaries**: `en_AU.aff` and `.dic` (LibreOffice's en_AU) and `en_GB.aff` and `.dic` (SCOWL's own en_GB-ise 2020.12.07). Both SCOWL-derived and permissive (`spelling/SCOWL-README.txt`, section COPYRIGHT, SOURCES, and CREDITS). LibreOffice's own en_GB is LGPL and is not used.
- **Word frequency buckets**: `frequency.txt`, from the English Speller Database at sizes 35, 40 and 50, same licence; ranks suggestions by how common each word is.

## Comes with the installers (`packaging/`)

Not in the repository: the build fetches the models from the pinned commit
(`src/tessellate/data/bundled_pins.json`), checks each file's sha256 and installs
the packages from `requirements/extras/semantic.txt`, which pins their hashes. The
licence texts ship in the app's `bundled-models/licences/` folder and in each
package's own metadata, which ships too. A copy run from source fetches the same
models on an Install press or a yes.

| Library | Files | Version | Licence | Source | Used by |
| --- | --- | --- | --- | --- | --- |
| BGE Small (English), ONNX build | `bundled-models/meaning/` (`model_optimized.onnx` and its tokenizer files) | v1.5, commit aa8f8b0 of Qdrant/bge-small-en-v1.5-onnx-Q, made from BAAI/bge-small-en-v1.5 | MIT (`BGE-LICENSE.txt`) | https://huggingface.co/Qdrant/bge-small-en-v1.5-onnx-Q | Search by meaning (`ai/embeddings.py`) |
| Silero VAD | `bundled-models/speech/silero_vad.onnx` (`extras/vad-model/` when downloaded) | v6.3, commit 63d4a2a | MIT (`SILERO-LICENSE.txt`) | https://github.com/snakers4/silero-vad | Speech detection, read through onnxruntime (`ai/vad.py`), Brief 87 |
| ONNX Runtime | the `onnxruntime` package | 1.32.0 | MIT | https://github.com/microsoft/onnxruntime | Runs both models |
| fastembed | the `fastembed` package | 0.10.0 | Apache-2.0 (`Apache-2.0.txt`) | https://github.com/qdrant/fastembed | Reads the search model |
| tokenizers | the `tokenizers` package | 0.23.3 | Apache-2.0 | https://github.com/huggingface/tokenizers | Splits text for it |
| huggingface_hub and hf-xet | the `huggingface_hub` and `hf_xet` packages | 1.33.0, 1.8.0 | Apache-2.0 | https://github.com/huggingface/huggingface_hub | Fetches another model when you choose one |
| Loguru | the `loguru` package | 0.7.3 | MIT (`LOGURU-LICENSE.txt`) | https://github.com/Delgan/loguru | fastembed's log |
| mmh3 | the `mmh3` package | 5.3.1 | MIT | https://github.com/hajimes/mmh3 | fastembed |
| py-rust-stemmers | the `py_rust_stemmers` package | 0.1.8 | MIT | https://github.com/qdrant/py-rust-stemmers | fastembed |
| FlatBuffers | the `flatbuffers` package | 25.12.19 | Apache-2.0 | https://github.com/google/flatbuffers | ONNX Runtime |
| Protocol Buffers | the `protobuf` package | 7.36.2 | BSD-3-Clause | https://github.com/protocolbuffers/protobuf | ONNX Runtime |
| tqdm | the `tqdm` package | 4.70.1 | MPL-2.0 and MIT | https://github.com/tqdm/tqdm | fastembed's progress |

The Windows app also carries the reader of text in pictures (`core/ocr_rapid.py`),
from `requirements/extras/rapidocr.txt`. OpenCV's video decoder (FFmpeg) and the
models inside the `rapidocr` package are left out of the build: nothing here uses
them. The Linux app and a copy run from source fetch the same on an Install press.

| Library | Files | Version | Licence | Source | Used by |
| --- | --- | --- | --- | --- | --- |
| PP-OCRv6 tiny, finds text | `bundled-models/ocr-lines/` (`extras/rapidocr/` when downloaded) | v6, commit 2ba1506 of PaddlePaddle/PP-OCRv6_tiny_det_onnx | Apache-2.0 (`Apache-2.0.txt`) | https://huggingface.co/PaddlePaddle/PP-OCRv6_tiny_det_onnx | Finds the lines of text in a picture |
| PP-OCRv6 tiny, reads text | `bundled-models/ocr-text/` (`extras/rapidocr/` when downloaded) | v6, commit 2612ab3 of PaddlePaddle/PP-OCRv6_tiny_rec_onnx | Apache-2.0 (`Apache-2.0.txt`) | https://huggingface.co/PaddlePaddle/PP-OCRv6_tiny_rec_onnx | Reads each line |
| RapidOCR | the `rapidocr` package | 3.10.0 | Apache-2.0 | https://github.com/RapidAI/RapidOCR | Runs both models through ONNX Runtime |
| OpenCV | the `opencv-python-headless` package | 5.1.0.95 | Apache-2.0, with the third-party texts in `cv2/LICENSE-3RD-PARTY.txt` | https://github.com/opencv/opencv-python | RapidOCR |
| Shapely, with GEOS | the `shapely` package | 2.2.0 | BSD-3-Clause; GEOS is LGPL-2.1, a separate library in `shapely.libs` | https://github.com/shapely/shapely | RapidOCR |
| pyclipper | the `pyclipper` package | 1.4.0 | MIT | https://github.com/fonttools/pyclipper | RapidOCR |
| OmegaConf | the `omegaconf` package | 2.4.0 | BSD-3-Clause | https://github.com/omry/omegaconf | RapidOCR's settings |
| colorlog, six | the `colorlog` and `six` packages | 6.12.0, 1.17.0 | MIT | https://github.com/borntyping/python-colorlog, https://github.com/benjaminp/six | RapidOCR |

## Optional downloads (Settings, Packages)

Never in the repository: each is fetched on an Install press from the pinned
address in `src/tessellate/core/extras.py`, checked against its sha256, and
unpacked into `<data dir>/extras/<id>/` with its licence beside it. The
spelling dictionaries stay downloads because their licences (MPL, GPL, LGPL)
are not ones the repository takes in.

Two engines in the same list are pip packages rather than pinned files, each
with its licence in its own package metadata: the Live captions engine
`pywhispercpp` 1.5.1 (MIT, with whisper.cpp 1.8.5, MIT, compiled in), which
only `ai/captions_helper.py` imports, as a child process; and the speaker
labels engine `sherpa-onnx` (Apache-2.0, on ONNX Runtime, MIT), read by
`ai/diarize.py`.

| Library | Files | Version | Licence | Source | Used by |
| --- | --- | --- | --- | --- | --- |
| Bergamot translator | `extras/translate/bergamot-translator-worker.js`, `.wasm` | npm `@browsermt/bergamot-translator` 0.4.9 (engine v0.4.5+4917c11) | MPL-2.0 (`extras/translate/LICENSE`, downloaded with it) | https://github.com/browsermt/bergamot-translator | Translate this (`frontend/js/translate-worker.js`), WORLD_CLASS_PLAN 28.5 row 10 |
| Firefox Translations models, English to and from Spanish, French, German, Italian and Portuguese | `extras/translate/model.enes.intgemm.alphas.bin`, `lex.50.50.enes.s2t.bin`, `vocab.enes.spm` and the same three for `esen`; `extras/translate-<lang>/` the same for `en<lang>` and `<lang>en` | the registry's "Release" export of each direction (`core/extras._TRANSLATE_PAIRS`), read 2026-11-22 | MPL-2.0 (the `mozilla/translations` README) | https://github.com/mozilla/translations | the same |
| pyannote segmentation 3.0 (sherpa-onnx export) | `extras/speakermodels/segmentation.onnx`, `LICENSE-segmentation` | `sherpa-onnx-pyannote-segmentation-3-0` release asset | MIT (`LICENSE-segmentation`, downloaded with it) | https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-segmentation-models | Speaker labels by voice (`ai/diarize.py`) |
| WeSpeaker ResNet34 (English, VoxCeleb), sherpa-onnx export | `extras/speakermodels/embedding.onnx` | `wespeaker_en_voxceleb_resnet34.onnx` release asset | Apache-2.0 (the Hugging Face card of `Wespeaker/wespeaker-voxceleb-resnet34`) | https://github.com/k2-fsa/sherpa-onnx/releases/tag/speaker-recongition-models | Speaker labels by voice (`ai/diarize.py`) |
| Live captions model, whisper.cpp tiny.en (q5_1) | `extras/captionmodel/ggml-tiny.en-q5_1.bin` | commit 5359861 of the model repo | MIT (the whisper.cpp model card) | https://huggingface.co/ggerganov/whisper.cpp | Live captions, read by the captions helper (`ai/captions_helper.py`) |
| LanguageTool | `extras/languagetool/` (`languagetool.jar`, `languagetool-server.jar`, the jars under `libs/`, `COPYING.txt`) | 6.6 | LGPL-2.1 (`COPYING.txt`, downloaded with it) | https://languagetool.org | A second grammar checker, run as its own Java program on 127.0.0.1, never linked (`core/languagetool.py`) |
| French Hunspell dictionary | `extras/spell-fr/fr.aff`, `fr.dic`, `LICENSE.txt` | npm `dictionary-fr` 3.0.0 | MPL-2.0 (`LICENSE.txt`, downloaded with it) | https://github.com/wooorm/dictionaries | French spelling in documents, read in the grammar worker (`documents-spell.js`) |
| German Hunspell dictionary | `extras/spell-de/de.aff`, `de.dic`, `LICENSE.txt` | npm `dictionary-de` 3.0.0 | GPL-2.0 or GPL-3.0 (`LICENSE.txt`, downloaded with it) | https://github.com/wooorm/dictionaries | German spelling, the same |
| Spanish Hunspell dictionary | `extras/spell-es/es.aff`, `es.dic`, `LICENSE.txt` | npm `dictionary-es` 4.0.0 | GPL-3.0, LGPL-3.0 or MPL-1.1 (`LICENSE.txt`, downloaded with it) | https://github.com/wooorm/dictionaries | Spanish spelling, the same |
| Pyodide (core) | `extras/pyodide/` (`pyodide.mjs`, `pyodide.asm.mjs`, `pyodide.asm.wasm`, `python_stdlib.zip`, `pyodide-lock.json`, `package.json`) | 314.0.7 | MPL-2.0, CPython's standard library under the PSF licence | https://github.com/pyodide/pyodide | Run on a .py document, in the run sandbox (`api/run_sandbox.py`) |
| Ruff (wasm) | `extras/ruff/` (`ruff_wasm.js`, `ruff_wasm_bg.wasm`, `LICENSE.txt`), a download, never vendored | 0.17.5 | MIT | https://github.com/astral-sh/ruff | Lint a .py document in the editor (`documents-code-lint.js`, `/documents/ruff/`) |
| needle | `extras/needle/` (`libcactus`, `needle3.cact`, `LICENSE`) | cactus_runtime 4.1.0 engine pinned to revision 4e822c9; weights and LICENSE pinned to needle3 commit b274efc | Apache-2.0 (`LICENSE`, downloaded with it) | https://huggingface.co/Cactus-Compute/cactus, https://huggingface.co/Cactus-Compute/needle3 | Tool calling without Ollama (`ai/needle_provider.py`) |
| marian-nmt (inside the Bergamot WASM) | compiled into the `.wasm` | browsermt fork, as pinned by bergamot-translator v0.4.5 | MIT | https://github.com/browsermt/marian-dev | the translation engine |
| intgemm (inside the Bergamot WASM) | compiled into the `.wasm` | as pinned by marian-dev | MIT | https://github.com/kpu/intgemm | its 8-bit matrix routines |
| SentencePiece (inside the Bergamot WASM) | compiled into the `.wasm` | as pinned by marian-dev | Apache-2.0 | https://github.com/google/sentencepiece | splitting text into the model's word pieces |
| ruy (inside the Bergamot WASM) | compiled into the `.wasm` | as pinned by marian-dev | Apache-2.0 | https://github.com/google/ruy | matrix routines |
| ssplit-cpp (inside the Bergamot WASM) | compiled into the `.wasm` | as pinned by bergamot-translator v0.4.5 | Apache-2.0 | https://github.com/browsermt/ssplit-cpp | splitting a passage into sentences |

## Board library (`frontend/board-library/`)

| Library | Files | Version | Licence | Source | Used by |
| --- | --- | --- | --- | --- | --- |
| draw.io stencils | `drawio/` | converted by `scripts/build_board_library.py` | Apache-2.0 (`drawio/LICENSE`, `drawio/NOTICE.txt`) | https://github.com/jgraph/drawio | the whiteboard's shape library (basic, flowchart, arrows, BPMN, networks) |
| Phosphor Icons | `icons.json`, `cloud-network.json`, `devices-people.json` | glyphs converted to paths by `scripts/build_board_library.py` | MIT (`../vendor/phosphor/LICENSE`) | https://phosphoricons.com | the whiteboard's icon shapes, and its Cloud and network and Devices and people sections |

## Data

- `ai/data/taxonomy/` is the Tessellate taxonomy pack, 5.0.0-consolidated
  (527 categories, 6,478 phrase assignments, 1,109 roles, 44 institutions,
  facets and 30 context rules), commissioned by the project's owner and
  generated with Perplexity from the owner's own uploaded taxonomy; it ships
  under the project's licence. Its original vocabulary is kept in
  `tests/fixtures/taxonomy/original_taxonomy.json`, and its tests in
  `tests/test_taxonomy_pack.py` (WORLD_CLASS_PLAN 23, decision 1).
- `ai/data/common_misspellings.json`: 3889 misspelling pairs from Wikipedia's
  "Lists of common misspellings/For machines", by the Wikipedia contributors,
  CC BY-SA 4.0. Confirmed 2026-11-21 (L-general-25): 3892 of the 3974 pairs
  added on 2026-10-10 match that page exactly; the other 82 (slang, keyboard
  slips) stay in `ai/question_noise.py`. Changes: lower-cased, one correction
  per misspelling, real words, keys with a space and three rare readings left out. CC BY-SA 4.0 is
  one-way compatible with GPLv3 (Creative Commons' compatibility list), which
  AGPLv3 section 13 lets this project combine with; the file keeps its own
  source and licence so it can be replaced alone.
  https://en.wikipedia.org/wiki/Wikipedia:Lists_of_common_misspellings
  https://creativecommons.org/licenses/by-sa/4.0/
- `data/word_pairs.json`: which words are written side by side and how often,
  counted by `scripts/build_word_pairs.py` over the English sentences of
  Tatoeba (https://tatoeba.org, by its contributors, CC BY 2.0) and this app's
  own help. Changes: counts only, no sentence is kept; pairs met fewer than 20
  times are left out. https://creativecommons.org/licenses/by/2.0/
- Written for this project, with an AI assistant, from general knowledge and
  with no outside text copied in; under the project's licence. In `ai/data/`:
  `general_advice.json`, `general_code.txt`, `general_compare.json`,
  `general_draft.json`, `general_explain.json`, `general_facts.json`,
  `general_feelings.json`, `general_idioms.json`, `general_lists.json`,
  `general_maths.json`, `general_origins.json`, `general_phrases.json`,
  `general_places.json`, `general_proscons.json`, `general_twenty.txt`,
  `study_terms.json` and `category_icons.json` (its icon names are the app's
  own set). In `data/`: `composer_tables.json`, `noise_examples.json`,
  `noise_slang.json`, `noise_social.json` and `noise_social_phrases.json`.
- Measured or pinned by this project's own scripts, with nothing borrowed but
  names, addresses and hashes: `ai/data/skill_rates.json`,
  `data/bundled_pins.json` and `data/llama_server.json`.

## Elsewhere in the repository

- `.claude/skills/`: vendored design skills, MIT, credited in
  `.claude/skills/README.md`. They are tools for working on the app and are
  not shipped in it.
