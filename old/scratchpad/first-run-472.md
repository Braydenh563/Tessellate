# First run, walked as a new person (INBOX 472)

Base 910a9ad. Fresh data dir each walk (`/tmp/mm-a865`), no Ollama, the
built-in search model installed. 1440x900 and 390x844 (isMobile, hasTouch),
light and dark. Sweeps: `scratchpad/ui-sweeps/firstrun.js` (lock screen,
welcome, every tab and sub-tab empty), `firstrun2.js` (the AI pill,
Settings > Models, first capture, Chat with no model, graph with one note),
`firstrun-filing.js` (how long a no-AI note says "Filing").

What already holds, measured: the lock screen fits (card 420x459 at 1440,
351x471 at 390, no scroll); a short password says "Use at least 4
characters."; no console errors and no 4xx on any walk; Documents, Boards &
maps, Images, Files, Contents, Timeline and Reminders each draw the recipe
(icon, title, one sentence, one action); Chat, Ask and the writing desk each
say "No model is connected" with one button to Settings > Models;
Settings > Models says "Ollama isn't running" with the download link; the
first note saves with no AI and says where it went ("Saved in
Uncategorised: no AI model is running to file it", with Choose category).

## Ranked defects

| # | Where | What a new person meets | Measured | Status |
|---|---|---|---|---|
| 1 | Graph, empty notebook | "Every note is hidden. All 0 notes are filtered out by the map's settings." and a Show every note button that can show nothing. A false claim and a dead end on the first visit. | all four walks; `graph-empty-filtered` visible with 0 notes | fixed, 2c083a7 |
| 2 | AI status pill, no AI | An amber warning dot with "!" for the supported no-AI state; on a phone it is a 44x44 amber circle in the middle of the top bar, the loudest thing on the first screen. Its popup says "Start Ollama" and nothing points at Settings > Models. | level `warn`, glyph `!`, bg rgba(245,189,79,.25), fg #8a5003; 44x44 at 390 | fixed, 4b69d7c: level off, chip-bg and muted, a drawn ring centred 0,0 |
| 3 | Dashboard, "here's the whole idea" tiles | The tile recipe drawn two ways on one screen: the start tiles' description is 600 weight and the label 900, against 400 and 600 on the Quick access tiles directly above. Reads as shouting. | `.start-step .muted` 600/12.8px vs `.quick-link-hint` 400/12px | fixed, 5c52cf1: 400/12px and 600/14.72px, both rows |
| 4 | Dashboard copy | "Your notebook is empty" said twice on one screen (hero and card), the card heading is a comma splice ("Your notebook is empty, here's the whole idea"), the footer runs to two lines. | 1440: footer 2 lines | fixed, 7998aa9: hero "No notes yet", card "How MemoryMap works", footer one line |
| 5 | Library, All | The empty state's title is two bold sentences ("Nothing here yet. Make a document, a board or a map, or upload a file.") where its seven sibling sections use title plus one muted line. | 1440 / 390 | fixed, 7998aa9 |
| 6 | Library, Bookmarks | Title and button only, no line saying what a bookmark is; every sibling has one. | "No bookmarks saved yet / Add a bookmark" | fixed, 7998aa9 |
| 7 | Welcome, "Your setup" slide | Two marks stacked (the app emblem and a stethoscope); a paragraph of 6 lines at 1440 and 8 at 390 that repeats the first slide's privacy sentence; a comma splice ("Ollama isn't running right now, MemoryMap still works without it."); and no way from the slide that says the AI is off to where it is set up. | card 480x468 at 1440, 342x606 at 390 | fixed, 11ac562: 480x363 and 342x510, one mark, Connect a model |
| 8 | Chat, "Try asking" chips with no model | The box is disabled and says Chat cannot answer, but the three suggestion chips still send: "Summarise my notes" with two notes saved answered "I couldn't find any saved notes matching that question." | POST /chat/stream from a chip with `ollama_running: false` | fixed, d36362a: the chip asks in Notes, Ask |
| 9 | Lock screen, setup | A 5-line, 12px paragraph under the field (73 words) and "Set password & start" with an ampersand. | 1440: note 378x90 | open |
| 10 | Notes > Ask, no model | Two empty states stacked: the no-model notice with Try asking chips, then "Ask your own notes a question" with three sentences; the model picker reads "Inherited: llama3.2 (not connected)". | 390: the second empty state starts at y=673 | open |
| 11 | Chat rail | "No saved chats yet. Ask something to start one." sits at the foot of the rail, 600px below its heading, and asks for something Chat cannot do with no model. | 1440: text at y=740 | open |
| 12 | First note, no AI | The first note says "Filing..." and the status bar "Filing a note, 1 running" for several seconds while the built-in search model loads, though no AI can file it; the composer's Filing select says "Let Atlas decide". Second note: settled in under 1s. | first walk: still filing at +5s; probe: 1.0s | open |
| 13 | Welcome slide 2 at 390 | Skip the tour, Back and Start the tour wrap to two rows, Skip alone on the first. | 390: footer two rows | open |
| 14 | Library, All, empty | "Activity 2" beside "Everything 0" on a notebook with nothing in it. | 1440 / 390 | open |

## After the fixes

Sweeps against the fixed tree, port 8865: `errors.js` 0 errors and 0 layout
findings at 1440, 1024, 820 and 390; `contrast.js` every tab and Settings
section ok, light and dark; `touch.js` PASS, 0 findings. The walks
(`firstrun.js` at 1440 and 390, light and dark) log no console error and no
4xx.

Found on the way, not first-run: `tests/test_inbox_435.py::
test_lazily_loaded_lists_show_placeholders_while_they_load` fails on the base
(it expects `showSkeletons(grid, 4);` followed by `const boards` in
whiteboard.js; a paged fetch now sits between them).

---

## Polish sweep, INBOX 472 ("official, not a demo")

Base f261111. Server on :8855, data /tmp/mm-a855, seeded notebook (13 notes, 1 board).

### Method

- grep of `frontend/index.html` and `frontend/js/*.js` for to-do marker, coming soon, not implemented, lorem, foo, demo, beta, placeholder emails and URLs, console.log/debug/info, "!" and em-dash escapes in strings, and every place a failed response becomes a message.
- Playwright walk (`lib.js` boot): every tab (dashboard, notes with its four sub-tabs, library with all seven sub-tabs, chat, graph, timeline, reminders, documents, whiteboard), the welcome overlay, and every Settings section (21). For each surface the visible text, `title`, `aria-label`, `placeholder` and input values were scanned for `undefined|null|NaN|[object|ISO timestamp|to-do marker|coming soon|lorem|Oops|!|em-dash|HTTP nnn|JSON|API|endpoint|localhost|demo|beta`, then a second pass for `Invalid Date`, bad pluralisation (`1 notes`), `None/True/False`, `${`, `{{`, doubled words. Browser console was captured for log/info/warning.
- A browser probe of `apiJson` against real 422, 404, 405 and a refused connection, before and after.

### Fixed (3 commits)

1. **Error toasts read as sentences** (e3db2ff). Every error toast prints `error.message`, which was the server's `detail` untouched.
   - Before: a validation failure toasted `[{"type":"missing","loc":["body","content"],"msg":"Field required","input":{}}]`; a server fault "Internal error"; a missing route "Not Found"; a dropped connection "Failed to fetch"; chat-agent/documents/capture-ask threw `detail.detail`, which is `[object Object]` when it is a list; upload, import, export, transcription and attach paths said "Upload failed (500)", "Import failed (413)", "Export failed (500)".
   - After (measured in the browser): 422 "Check the content and try again."; a 404 or 405 with no sentence "That could not be found. It may have been deleted." / "That was not accepted. Try again."; 5xx "Something went wrong inside MemoryMap. Try again; if it keeps happening, Settings > Logs has the details."; refused connection "MemoryMap is not answering. Is it still running?". A sentence the server wrote ("Entry not found", "Already downloading x") passes through exactly, because a few callers read it (`/already downloading/i`, `/no checker/`). Callers that know what they were doing pass a fallback ("The upload did not work. Try again.").
   - The raw text and status still go to Settings > Logs (`rawMsg` in `api()`).
   - Where: `plainHttpError` in `status.js` (app.js is 42,944 of 43,000 gzip bytes, so it could not live there), call sites in app.js, chat-agent.js, documents.js (two), capture-ask.js, media.js (two), settings-data.js (two), library.js, settings-wiring.js, lightbox.js, settings.js (support bundle).
   - Ratchet: `tests/test_plain_errors.py`.
2. **Copy** (7cac363).
   - `boot-guard.js` start-up failure notices carried two escaped em-dashes (`—`), which `test_no_em_dashes.py` cannot see because it reads the character. Rewritten with a comma and a full stop.
   - Toasts "Linked!" and "Focus session complete: nice work!" (also the desktop notification) lost the exclamation marks.
   - Settings > Web search read "Settings and the JSON API are configured automatically." and its help said the same; now "SearXNG is set up for you, so there is nothing to edit."
3. **About** (this commit set). Version was already shown (`#about-version`); the licence was nowhere in the UI. Added "Free software, licensed under the GNU Affero General Public License v3." under the version, same recipe (a `.muted` paragraph in the existing hero group). A failed `/health` read used to print "Version ?"; now "Version not available right now". Measured: the hero still fits its box.

### Checked and clean

- Rendered text of every surface above: no `undefined`, `null`, `NaN`, `[object`, raw ISO timestamps, "Invalid Date", `1 notes`-style plurals, template leftovers, "Oops", exclamation marks or em-dashes (Settings > Logs excluded: it is a log viewer and prints uvicorn access lines by design).
- `console.log/debug/info`: none in app code (only inside the vendored harper and codemirror bundles, and a code-snippet string in `documents-code.js:529` that the editor offers as a completion).
- Browser console during the walk: no log, info or warning lines.
- `console.warn/error` that remain (tour.js, whiteboard.js, documents.js, settings-panes.js, settings-wiring.js, attachment-actions.js) are deliberate diagnostics that `recordBrowserLog` mirrors into Settings > Logs.
- to-do marker / coming soon / not implemented / foo / lorem / demo / beta: none in user copy. `lorem` is a typed expansion in the document editor (a feature), "To do" is a note kind, "beta" is the Greek letter picker.
- `<title>`, manifest name and description are product copy.

### Open (not fixed)

- `frontend/js/dashboard.js:297` `withDisplayName`: the greeting accepts `!` as its closing mark from the server (`src/memorymap/api/routes_insights.py:108,124` documents "Morning, Sam!"). CLAUDE.md section 6 says no exclamation marks. A one-line change (always "."), left because the owner may want the warmer greeting; say which.
- Server-written `detail` strings that reach toasts verbatim and use developer words, for example `src/memorymap/api/routes_whiteboard.py:495` "A {kind} object needs content", `:504` "needs a ref_id, the id of the ... it stands for", `routes_whiteboard.py:2890,2996` "No node with id N on this board". Plain enough to read, but they name a field. A sweep of `detail=` across `src/memorymap/api/` for wording would be a Sonnet task.
- `frontend/js/settings.js:977` `stream failed (status)`: shown nowhere (it feeds the live-log retry), left.
- Settings > Logs prints raw uvicorn access lines (`GET /entries ... 200`). Intentional for diagnostics; a "Show server requests" filter that defaults off would make the default view read as a product log.
- Settings > Models and Privacy show `http://localhost:11434` as the backend address, and the Models/Web search inputs use `http://localhost:11434` and `http://localhost:8888` as placeholders. Legitimate (it is the setting), listed because a first-time reader meets it.
- "Export JSON / Import JSON" buttons in Personas, Skills and Import & export: file-format names, kept.
- The greeting "Rise and shine" family and other dashboard microcopy were not re-read line by line for tone; only scanned for the patterns above.
- Lint gap: `tests/test_no_em_dashes.py` reads characters only; the escaped form `—` is now ratcheted for boot-guard.js alone (`tests/test_plain_errors.py`), not repo-wide, because `documents-prose.js:1430` and `markdown.js:111` use it legitimately (typing `--` produces a dash; a quote's attribution parses one).

### Not verified

- A real server fault (a true 500) was not provoked; the 5xx wording was checked by calling `plainHttpError(500, "Internal error")` directly, and the 422/404/405/network paths through `apiJson` in Chromium.
- Dark theme, phone widths and the guided tour copy were not walked for this sweep (copy does not change with them; the tour was not opened).
- Every error toast site was not triggered one by one; they all read `error.message`, which `api()` now sets.
