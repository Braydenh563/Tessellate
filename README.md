<div align="center">

<img src="frontend/icon-512.png" alt="Tessellate" width="112">

# Tessellate

**A private, local-first notebook that files your notes and answers questions about them.**

<sub>Formerly MemoryMap AI</sub>

[Download](https://github.com/Braydenh563/Tessellate/releases/latest) ·
[Website](https://braydenh563.github.io/Tessellate/) ·
[Install guide](docs/INSTALL.md) ·
[Documentation](#documentation)

[![CI](https://github.com/Braydenh563/Tessellate/actions/workflows/ci.yml/badge.svg)](https://github.com/Braydenh563/Tessellate/actions/workflows/ci.yml)
[![CodeQL](https://github.com/Braydenh563/Tessellate/actions/workflows/codeql.yml/badge.svg)](https://github.com/Braydenh563/Tessellate/actions/workflows/codeql.yml)
[![Latest release](https://img.shields.io/github/v/release/Braydenh563/Tessellate)](https://github.com/Braydenh563/Tessellate/releases/latest)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)](pyproject.toml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0-green)](LICENSE)

<img src="docs/screenshots/notes.png" alt="Notes in the new design: the subjects at the left with Work open in its colour and holding its notes, the note Launch risks beside them, and what it links to at the right" width="850">

</div>

## Overview

Tessellate is a notebook that runs entirely on your own computer. Write a
thought and it is filed into a category, tagged and linked to related notes.
Ask a question later and the answer cites the notes it came from, sentence by
sentence.

- **Files itself.** Every note gets a category, tags and links, and asks
  you to check the ones it is not sure of.
- **Answers you can check.** Each sentence of an answer carries a numbered
  citation to its source note.
- **Private by design.** One SQLite file on your machine. No account, no cloud,
  no telemetry.
- **A model is optional.** Connect a local model through
  [Ollama](https://ollama.com), LM Studio or llama.cpp's `llama-server` for
  richer filing and answers. With no model, Atlas still answers from your notes
  (dates, tasks, reminders, how-to questions) with citations, and every other
  feature keeps working.
- **More than notes.** Documents, code files that run, whiteboards, mind maps, a
  knowledge graph, contacts, a timeline, reminders and goals, in one app.

> [!NOTE]
> Tessellate is in beta (`0.x`). It is tested and in daily use, but keep your
> own copy of anything important. Please
> [open an issue](https://github.com/Braydenh563/Tessellate/issues) for anything
> slow, broken or missing.

## Screenshots

To go back to the design before this one, turn off "New design" in Settings, Appearance.

<p align="center">
  <img src="docs/screenshots/ask.png" alt="Ask answering what is still to book for a Portugal trip, with the words it rests on marked and numbered, and the notes they came from beside it" width="850">
  <br><sub><b>Ask</b>: questions answered from your notes, a citation per sentence</sub>
</p>

<p align="center">
  <img src="docs/screenshots/chat.png" alt="Chat answering what to pack for the Portugal trip as a numbered list from the notes, with the notes it used beside it and the saved chats at the left" width="850">
  <br><sub><b>Chat</b>: saved conversations with skills, web search and Agent mode</sub>
</p>

<p align="center">
  <img src="docs/screenshots/graph.png" alt="The graph as a map: one tile for every note, grouped into a coloured patch for each subject, with the subjects and the most joined notes listed beside it" width="850">
  <br><sub><b>Graph</b>: your notes as a map, coloured by category</sub>
</p>

<p align="center">
  <img src="docs/screenshots/documents.png" alt="The document editor open on a launch brief with headings, bullets and a table, and its outline beside it" width="850">
  <br><sub><b>Documents</b>: a long-form editor with live preview</sub>
</p>

<p align="center">
  <img src="docs/screenshots/whiteboard.png" alt="A whiteboard in four frames: ideas on sticky notes with their votes, a picture of three sign-up screens with a hand-drawn arrow, a release flowchart and a table of who has what" width="850">
  <br><sub><b>Boards</b>: cards, shapes and labelled connectors</sub>
</p>

<p align="center">
  <img src="docs/screenshots/map.png" alt="A mind map of a Portugal trip: six coloured branches from its centre, a picture for each place, and topics with icons, dates, tick boxes and stamps" width="850">
  <br><sub><b>Mind maps</b>: numbered branches, tasks and a style per level</sub>
</p>

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="The dashboard in the dark theme: what is next in one sentence, and every note as a tile on the patch of its subject" width="850">
  <br><sub><b>Dashboard</b>: reminders, recent notes and your widgets</sub>
</p>

<p align="center">
  <img src="docs/screenshots/library.png" alt="The Library as shelves of documents, boards, images and notes, with every kind and its count at the left" width="850">
  <br><sub><b>Library</b>: everything you have made, in one grid</sub>
</p>

<p align="center">
  <img src="docs/screenshots/statistics.png" alt="The Statistics page: a sentence saying how many notes and words this month and how that compares, the counts beside a box to ask about them, then the words of each day as a tile, darker the more was written" width="850">
  <br><sub><b>Statistics</b>: your notebook counted, with a box to ask it</sub>
</p>

<details>
<summary><b>Nineteen more</b>: no-model chat, light and dark, timeline, reminders, code, contacts, focus mode, page reader, OCR, activity, palette, tools, settings, your look, popup agent, companion, screensaver, Atlas and phone</summary>
<br>

<p align="center">
  <img src="docs/screenshots/chat-empty.png" alt="A new chat asking What do you need, with starter questions about what is due and about each subject, and a line saying it answers from your notes until a model is connected" width="850">
  <br><sub><b>No model needed</b>: chat answers from your notes alone</sub>
</p>

<p align="center">
  <img src="docs/screenshots/theme-split.png" alt="The dashboard split down the middle of its map, light theme on the left and dark theme on the right" width="850">
  <br><sub><b>Light and dark</b>: every theme comes in both</sub>
</p>

<p align="center">
  <img src="docs/screenshots/timeline.png" alt="The Timeline as a month calendar with notes and reminders placed on the days they belong to" width="850">
  <br><sub><b>Timeline</b>: notes and reminders by day</sub>
</p>

<p align="center">
  <img src="docs/screenshots/reminders.png" alt="Reminders grouped by day, each with the note it came from, and two months of the calendar beside them" width="850">
  <br><sub><b>Reminders</b>: plain-language dates, priorities and repeats</sub>
</p>

<p align="center">
  <img src="docs/screenshots/code.png" alt="A JavaScript file open in the code editor, with the lines it printed in the Output panel under it" width="850">
  <br><sub><b>Code</b>: a file run, tested and debugged in a sandbox</sub>
</p>

<p align="center">
  <img src="docs/screenshots/contacts-web.png" alt="Seven people on the graph joined by coloured lines for a shared company, tag or email domain, and listed beside it" width="850">
  <br><sub><b>Contacts</b>: how the people you know are connected</sub>
</p>

<p align="center">
  <img src="docs/screenshots/focus.png" alt="The document editor in focus mode: the brief centred on a quiet page with a Suggestions panel on the right" width="850">
  <br><sub><b>Focus mode</b>: the page, with writing checks beside it</sub>
</p>

<p align="center">
  <img src="docs/screenshots/reader.png" alt="The reading workspace on a three-page scanned PDF: the pages in a rail, page one with its paragraphs outlined, and its text beside it" width="850">
  <br><sub><b>Page reader</b>: a scanned PDF read page by page</sub>
</p>

<p align="center">
  <img src="docs/screenshots/ocr.png" alt="The reading workspace on a photo of a whiteboard: the picture with what was read outlined, and its text beside it line for line" width="850">
  <br><sub><b>OCR workspace</b>: text read from a picture, region by region</sub>
</p>

<p align="center">
  <img src="docs/screenshots/activity.png" alt="The Library's Activity view listing what the app did and when" width="850">
  <br><sub><b>Activity</b>: a record of what you did</sub>
</p>

<p align="center">
  <img src="docs/screenshots/palette.png" alt="The command box open over Notes with the word &quot;new&quot; typed, listing matching notes, a document and commands" width="850">
  <br><sub><b>Command palette</b>: every command and place from the keyboard</sub>
</p>

<p align="center">
  <img src="docs/screenshots/features.png" alt="The Tools and features window listing hundreds of things the app can do, grouped by area, over the dashboard" width="850">
  <br><sub><b>Tools and features</b>: everything the app can do, searchable</sub>
</p>

<p align="center">
  <img src="docs/screenshots/settings.png" alt="Settings open on Appearance, with looks to pick from and the switch for the new design" width="850">
  <br><sub><b>Settings</b>: thirty-one themes and your own accent</sub>
</p>

<p align="center">
  <img src="docs/screenshots/your-look.png" alt="Settings open on Profile, with the display name filled in and the controls that shape the avatar drawn from it" width="850">
  <br><sub><b>Your look</b>: a face drawn from your name</sub>
</p>

<p align="center">
  <img src="docs/screenshots/agent.png" alt="The popup agent over Notes, asking What should I do?, with what fits the open note, starters under Capture, Find, Summarise, Remind and Do, and the box at its foot" width="850">
  <br><sub><b>Popup agent</b>: ask Atlas to act from any tab</sub>
</p>

<p align="center">
  <img src="docs/screenshots/companion.png" alt="Chat with the corner companion standing on the message box" width="850">
  <br><sub><b>Companion</b>: Atlas keeping you company on any page</sub>
</p>

<p align="center">
  <img src="docs/screenshots/screensaver.png" alt="The Companion home screensaver: a living room at night with a lit fire, a grandfather clock and Atlas on the rug, with the time over it" width="850">
  <br><sub><b>Screensaver</b>: a scene for a locked notebook, or battery savers</sub>
</p>

<p align="center">
  <img src="docs/screenshots/atlas.png" alt="Atlas, the app's assistant, drawn as a pale blue figure asleep with a smile, rings in orbit round its head, a violet ribbon and a long starry tail, on a dark blue square" width="260">
  <br><sub><b>Atlas</b>: the assistant who keeps your notebook</sub>
</p>

<p align="center">
  <img src="docs/screenshots/phone.png" alt="Notes on a phone: the subjects in one column with Work open, the box to write in, a New note button and the tab bar along the bottom" width="390">
  <br><sub><b>On a phone</b>: one column, the tabs at your thumb</sub>
</p>

</details>

## Getting started

**Windows.** Download `Tessellate-Setup-*.exe` from the
[latest release](https://github.com/Braydenh563/Tessellate/releases/latest) and
run it. The installer is not code-signed yet, so Windows shows a "protected your
PC" screen first: [what to click](docs/INSTALL.md#windows-installer).

**Linux.** Download `Tessellate-*-linux-x86_64.tar.gz`, unpack it with
`tar -xzf` and run `Tessellate`. The window needs GTK and WebKit (`python3-gi`
and `gir1.2-webkit2-4.1` on Debian and Ubuntu).

**macOS, or any platform from source.** Clone the repository and run
`./start-desktop.sh` for the app's own window or `./start.sh` for a browser tab
(`start-desktop.bat` and `start.bat` on Windows). The launcher creates a private
Python environment, installs dependencies and opens <http://localhost:8000>.
Add `--doctor` to check the machine and print a fix for each problem.

<img src="docs/screenshots/launcher-splash.png" alt="The Windows launcher's splash, drawn from its geometry: dark, light, and stopped at a failed step with the reason" width="850">

**A first install needs the internet once.** Setup downloads the packages you
chose; after that Tessellate works offline. The Windows and Linux installers carry
search by meaning, so it works from the first launch with no network; a copy run
from source asks before it downloads the model.

**First run.** Choose a password (a PIN or Windows Hello can unlock this
computer afterwards), write a note in Notes and ask about it in Notes, Ask.
Settings, Help has a guided tour of the real controls.

Installed it before the rename? Follow
[these steps](docs/INSTALL.md#from-an-install-made-before-the-rename) first:
the renamed installer does not replace the old one in place.

## Features

| Area | Highlights |
| --- | --- |
| **Capture** | Type, paste, draw, dictate or record meetings (transcribed locally with Whisper). `Alt`+`N` opens a quick note on any tab, and a small capture window opens over any other app from the tray or a key you choose. Import Markdown folders, PDF, Word, slide decks, Notion, Obsidian, Evernote and Apple Notes; re-importing adds only what is new. Images are read with local OCR. |
| **Organise** | Filing by meaning, tag suggestions, categories and tags you can rename, merge and split with undo. Spaces keep areas of life apart; a private space locks as one. Goals carry a term, a target day and first steps. Promises lists what you owe people and what they owe you, read from your own sentences and settled by later ones. Contacts keep nicknames, birthdays and details, and link to every place a person is named. An optional background librarian links and flags duplicates, and never deletes. |
| **Ask and chat** | Answers with a citation per sentence, drawn from every kind of item: notes, documents, boards, diagrams, recordings, files, images, bookmarks, reminders and goals. One sentence can pin, tag, remind, set a goal, draw on a board or make a table or a form, with Undo. Answers can be a table, a timeline or a chart, and Chat runs a quiz or flashcards from your notes. Saved and resumable chats, skills, optional web search, and Agent mode with tools that act on your notebook, asking before anything destructive. A popup agent (`Ctrl`+`Shift`+`A`) works from any tab. |
| **Write** | A long-form editor with Live, Source, Split and Read views, local spelling and grammar, version history, focus mode, Mermaid diagrams, equations, tables with formulas, and export to Markdown, HTML, PDF and Word. Print shows the real pages beside its options. |
| **Code** | A document can be code: completions, snippets, problems underlined, and run, tests and a debugger in a sandbox with no network. JavaScript, TypeScript and SQL run at once, Python after one download. |
| **Visualise** | A graph of your notes with the reason for each link, a web of how your contacts are connected, a Statistics page you can ask, a timeline, whiteboards with shapes, connectors and 1,530 icons, and mind maps with tasks, numbered branches and a style per level. |
| **Navigate** | One Find box (`Ctrl`+`K`) for your notes and documents, by word or by meaning, with every command and place under them, tabs in the order you like, a note or document open beside the page, and reminders in plain language ("call Sam tomorrow evening"). |
| **Personalise** | Twenty-seven themes in light and dark, your own accent, type, density and corners, drawn faces for people and personas, animated backgrounds and screensavers with battery savers among them, and an optional companion that can live on your desktop (Windows and Linux X11). |
| **Accessibility** | Named controls, 4.5:1 contrast, a layout that holds at 400% zoom, reduced motion, and a switch for single-key shortcuts. |

The [CHANGELOG](CHANGELOG.md) lists what is new in each release.

## AI and models

Tessellate talks only to a model server you run yourself, by default on this
computer. A setting that is on by default refuses a model address outside your
computer or network.

- **No model.** Chat and Ask answer from your notes alone, with a citation per
  sentence. Filing and tags fall back to the most similar notes.
- **A local model.** Settings, Models connects Ollama, LM Studio, llama.cpp's
  `llama-server`, Jan or vLLM. [docs/MODELS.md](docs/MODELS.md) suggests a model
  for your hardware.
- **Agent mode.** The assistant has 107 tools to search, link, organise and act
  on your notebook, and 29 built-in skills (plus your own) run multi-step jobs
  as a visible checklist. A small-model mode hands a 4B model one step and one
  tool at a time.
- **Search by meaning.** An optional built-in embedding model, downloaded once
  with your consent; until then search uses keywords.

Every way in is tested against a fake transport; a real model runs only when
`TESSELLATE_EVALS_URL` points at one (`pytest -m evals`).

| Server | Dialect | Tool calling | Streaming | Fake transport last run | Real model last run |
| --- | --- | --- | --- | --- | --- |
| Ollama | native | probed per model | yes | 2026-12-24 | the author's own setup |
| Ollama, OpenAI-compatible | `/v1` | probed per model | yes | 2026-12-24 | not run |
| LM Studio | `/v1` | probed per model | yes | 2026-12-24 | not run |
| llama.cpp `llama-server` | `/v1` | probed per model | yes | 2026-12-24 | not run |
| Any other OpenAI-compatible server | `/v1` | probed per model | yes | 2026-12-24 | not run |
| No model | none | not needed | not needed | 2026-12-24 | not needed |

A model that cannot call tools is detected once and then used in plain
question-and-answer form.

<details>
<summary><b>Optional extras</b>: installed from Settings, Packages, with no terminal</summary>
<br>

None is needed for the core app.

| Extra | What it adds |
| --- | --- |
| Search by meaning (fastembed) | Matching ideas rather than words; comes with the installed app, about 130 MB from source |
| Voice notes (faster-whisper) | Local dictation for the microphone buttons |
| Built-in model runner (llama-cpp-python) | Runs a small model inside the app, for chat with no Ollama |
| Built-in model (Qwen2.5 0.5B Instruct) | The 491 MB model it runs; the Built-in model bundle installs both |
| Desktop window (pywebview) | The app in its own window, and a tray icon on Windows |
| Import documents (markitdown) | PDF, Word and slide decks become notes |
| Read scanned PDFs (pypdfium2) | Scanned pages become images a vision or OCR model can read |
| Browser-like web reads (curl_cffi) | Open sites that refuse the plain web reader, when you switch it on in Settings |
| Read text in pictures (RapidOCR) | Text in pictures becomes searchable, with no other program; comes with the Windows app |
| More reading languages (RapidOCR) | Cyrillic, Greek, Arabic, Japanese, Korean, Devanagari, Thai, Tamil and Telugu, one download each |
| Read text in pictures another way (Tesseract) | For people who already use Tesseract; also needs the Tesseract program |
| A second grammar checker (LanguageTool) | Grammar and style findings from a local Java program, merged with the built-in checker's; about 252 MB, needs Java already installed |
| French, German and Spanish spelling (Hunspell) | Spelling checks for a document whose language is set to one of them; a pinned download of 237 to 343 KB each that works offline |
| Run Python files (Pyodide) | Runs a `.py` document in a sandbox; a pinned download that works offline |
| Python lint (Ruff) | Underlines unused imports and undefined names in a `.py` document, and Format lays it out; a pinned download that works offline |
| Tool calling without Ollama (needle) | A small built-in model that picks tools when no model server is running; a pinned download that works offline |
| Speaker labels, engine (sherpa-onnx) | Tells voices apart in a recording so a transcript reads Speaker 1, Speaker 2; the Speakers bundle installs it with its models |
| Speaker labels, models (pyannote and WeSpeaker) | The two small models it reads, a pinned 34 MB download kept in the data folder; works offline |
| Translate offline (Bergamot, English to Spanish) | Translate this, in the command palette, with no model; a pinned 27 MB download that works offline |
| Translate offline, Spanish to English, French, German, Italian, Portuguese (Bergamot) | One translation package per language, both ways (Spanish the way back), 26 to 53 MB each, added to the translator's picker; the More translation languages bundle installs them all |
| Live captions, engine (whisper.cpp) | Words appear as you speak into the microphone, on this computer; the Live captions bundle installs it with its model in one click |
| Live captions, model (tiny.en) | The small English speech model the engine reads; a pinned 32 MB download kept in the data folder; works offline |
| Natural voice, engine (Piper) | Reads notes and a spoken overview aloud in a natural voice, on this computer; the Natural voice bundle installs it with its voice in one click |
| Speech detection, engine (onnxruntime) | Finds where speech is in a recording, on this computer; comes with the installed app, and from source the Speech detection bundle installs it with its model in one click |
| Speech detection, model (Silero VAD) | The small model that tells speech from silence; comes with the installed app, a pinned 2.2 MB download from source; works offline |
| Natural voice, voice (LJ Speech) | The public-domain US English voice the engine speaks with; a pinned 64 MB download kept in the data folder; works offline |

</details>

## Privacy and security

- **Your data stays in one folder:** `tessellate.db`, `preferences.json`,
  `uploads/` and daily `backups/`. Set `TESSELLATE_DATA_DIR` to move it.
  Settings, Import & export exports notes as JSON, CSV or Markdown, the whole
  notebook as a folder, or a password-sealed backup.
- **Private notes** are encrypted at rest with a key derived from your password
  and kept out of search, the graph and every AI tool. A recovery key, shown
  once, lets you reset a forgotten password and keep them.
- **Network access is opt-in.** The server listens on this computer only. Web
  search and update checks are off until you turn them on, and web search sends
  only your search words. Settings, Privacy lists every connection the app has
  made.
- **Other devices.** Settings, Account & security, Other devices lets a phone or
  another computer on your network open the notebook in a browser, always with
  your password, over HTTPS with a certificate made on this computer. Sync
  between computers works over the home network or through a folder you choose.
- **Secrets.** A model API key is kept in the system keyring, never in
  `preferences.json`.

[docs/PRIVACY.md](docs/PRIVACY.md) has the full model. To report a
vulnerability, see [SECURITY.md](SECURITY.md).

## Performance

Each interaction has a time budget held by a test that fails when it is exceeded
(`tests/test_budgets.py` on the server, `tests-e2e/specs/budgets.spec.js` in a
real browser). Measured in headless Chromium on four cores, with a 500-note
notebook, a 500-object board and a 50,000-word document; each figure is the
slowest of four runs' medians, and the budget is 1.5 times it.

| Interaction | Measured (ms) | Budget (ms) |
| --- | --- | --- |
| Boot to first paint | 302 | 460 |
| First interaction | 2035 | 3060 |
| List paint | 65 | 100 |
| Search | 23 | 40 |
| Board open | 108 | 170 |
| Document open | 116 | 180 |

## Documentation

| Document | What it covers |
| --- | --- |
| [INSTALL](docs/INSTALL.md) | Installer, launcher, manual setup, updating and uninstalling |
| [DOCKER](docs/DOCKER.md) | Running in Docker, with a model server on the host |
| [MODELS](docs/MODELS.md) | Choosing a model, and servers other than Ollama |
| [PRIVACY](docs/PRIVACY.md) | Network use, private-note encryption, sessions |
| [MCP](docs/MCP.md) | The MCP server: tools, resources, client config |
| [VS Code extension](editors/vscode/README.md) | Save a selection and search notes from VS Code |
| [TROUBLESHOOTING](docs/TROUBLESHOOTING.md) | Common problems and fixes |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | How the pieces fit together |
| [DESIGN](docs/DESIGN.md) | The design system; its [recipe index](docs/DESIGN_RECIPES.md) |
| [ROADMAP](docs/ROADMAP.md) | Direction and plans |
| [RELEASING](docs/RELEASING.md) | How a release is cut |
| [CHANGELOG](CHANGELOG.md) | Changes by release |
| [SECURITY](SECURITY.md) | Reporting a vulnerability |

Version 0.8.0.

## Contributing

Contributions are welcome; please read [CONTRIBUTING.md](CONTRIBUTING.md) first.
The one rule is that every feature must work with no cloud service.

```
pytest -n auto                  # 41,500+ tests, fully offline, every AI call faked
bash scripts/gate.sh --changed  # lints, node --check, ruff, and the tests for your files
ruff check .
```

The backend is Python and FastAPI on SQLite; the frontend is plain HTML, CSS and
JavaScript in `frontend/`, served as is with no build step.
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) maps the modules.

## Licence

[GNU Affero General Public License v3.0](LICENSE). Anything built on Tessellate,
including a modified copy run as a network service, must stay under the same
licence. Third-party libraries and their licences are listed in
[docs/THIRD_PARTY.md](docs/THIRD_PARTY.md).
