"""Rule 1.8 coverage: every call that writes user data offers Undo (INBOX 898).

`test_undo_contract.py` only holds functions *named* undo to the contract, so
a delete, rename, move or tag change that never calls `pushUndo` passed. This
reads every `api(`/`apiJson(`/`fetch(` call in `frontend/js/*.js` whose
options carry a method other than GET, finds the function it sits in (and the
functions around it, up to the first named one) and asks whether that code
reaches the contract: `pushUndo`/`offerUndo`, a helper whose name says undo and
calls them (`offerCategoryUndo`, `chatTitleUndo`, `pushEntryPutUndo`...), or
a surface's own history (`wbPushUndo`, `docUndo`). A call also counts when it
is an argument of such a call (the inverse closure handed to `pushUndo`), when
its function is one of the inverse closures (`undo`, `redo`, `back`...) of a
covered owner, or when every caller of a small helper is covered.

`EXEMPT` is the ratchet: `"file:function": "reason"`. It may only shrink. A
reason starts with a class: `auth`, `read`, `send`, `settings` (has its own
Reset or history), `telemetry`, `job` (starts or stops work, deletes nothing),
`inverse` (is the undo or redo of an act that offers one), `board` (the
board's own history, reached by Ctrl+Z on an open board), `purge` (permanent
by design, behind a confirm that says so). There is no class for a write
that has no undo yet: INBOX 898 closed the last of them, so a new write
offers one or explains here why undo is meaningless. The test also fails on
a line that is no longer needed.

Set `UNDO_COVERAGE_DUMP=1` to print what is uncovered.
"""

from __future__ import annotations

import bisect
import collections
import os
import re
from functools import lru_cache
from pathlib import Path
from tests import _js_scope
from tests._app_js import with_pieces, frontend_text

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

#: What the contract is, and the surface histories that stand in for it.
SEEDS = {
    "pushUndo", "offerUndo", "settleUndoFromToast", "performUndo",
    "docUndo", "wbUndo", "wbPushUndo", "wbPushDragUndo", "wbPushMoveBatch", "wbPushCall",
    #: Records the board rows before and after its callback and pushes the diff (whiteboard.js).
    "wbRecordGesture",
    #: The history's own replay of a run of create or delete steps in one request (L-whiteboard-108); it returns the reverse steps the history pushes, as `wbUndo` does for one.
    "wbApplyBulkRun",
    #: Binds a command to `wbRecordGesture` once, wherever it is called from (whiteboard-map.js, L-whiteboard-49).
    "wbRecorded",
    #: Chat loads its helpers (chat-undo.js) on the first write and names one.
    "chatWriteRecord",
    #: Takes an act and its inverse and puts the step on the stack (skills.js).
    "batchEach",
    #: Joins notes and pushes the step that brings them back (skills.js).
    "batchEach.merge",
}
#: Whole acts that do their write and put the step on the stack themselves, so
#: a caller that hands them the work is covered.
#: `announceSavedNote` pushes the made note's Undo itself (quick-note.js).
#: `imageSaveNote` writes a changed picture into its note and pushes that step (image-layout.js).
WRAPPERS = {"announceSavedNote", "imageSaveNote", "toastEntityMerge", "graphRemoveLink", "graphPinStep", "wbBoardPutStep", "wbLibPairStep"}
#: Closures that are the inverse of an act, named for it. They take the
#: coverage of the function that owns them.
INVERSE_NAMES = {
    "undo", "redo", "back", "again", "remake", "restoreIt", "binIt", "rebin",
    "restoreThem", "binThem", "drop", "restoreAll", "binAll", "restore",
}
NOT_FUNCTION = {
    "if", "for", "while", "switch", "catch", "with", "return", "typeof", "else",
    "do", "try", "finally", "in", "of", "new", "await", "void", "delete",
    "throw", "case", "yield",
}
CALL = re.compile(r"\b(?:api\.upload|api\.stream|apiJson|api|fetch)\(")
CALLID = re.compile(r"\b([A-Za-z_$][\w$]*)\(")
PREFS_PUT = re.compile(r"\s*[\"']/preferences[\"']")
METHOD = re.compile(r"\bmethod\s*:\s*([^,}\n]+)")


def mask(src: str) -> str:
    """`src` with comments, strings, template text and regex bodies blanked.

    Same length, newlines kept, so offsets and line numbers still line up.
    Code inside a template's `${...}` stays visible.
    """
    n = len(src)
    out = list(src)

    def blank(a: int, b: int) -> None:
        for k in range(a, b):
            if out[k] != "\n":
                out[k] = " "

    def code(i: int, until_brace: bool) -> int:
        depth = 0
        prev = ""
        while i < n:
            c = src[i]
            nx = src[i + 1] if i + 1 < n else ""
            if c == "/" and nx == "/":
                j = src.find("\n", i)
                j = n if j < 0 else j
                blank(i, j)
                i = j
                continue
            if c == "/" and nx == "*":
                j = src.find("*/", i + 2)
                j = n if j < 0 else j + 2
                blank(i, j)
                i = j
                continue
            if c in "\"'":
                j = i + 1
                while j < n and src[j] != c and src[j] != "\n":
                    j += 2 if src[j] == "\\" else 1
                blank(i + 1, j)
                i = j + 1
                prev = c
                continue
            if c == "`":
                i = template(i + 1)
                prev = "`"
                continue
            if c == "/" and (prev == "" or prev in "(,=:[!&|?{};+-*%<>~^"):
                j = i + 1
                in_class = False
                while j < n and src[j] != "\n":
                    if src[j] == "\\":
                        j += 2
                        continue
                    if src[j] == "[":
                        in_class = True
                    elif src[j] == "]":
                        in_class = False
                    elif src[j] == "/" and not in_class:
                        break
                    j += 1
                if j < n and src[j] == "/":
                    blank(i + 1, j)
                    i = j + 1
                    prev = "/"
                    continue
            if c == "{":
                depth += 1
            elif c == "}":
                if until_brace and depth == 0:
                    return i + 1
                depth -= 1
            if not c.isspace():
                prev = c
            i += 1
        return i

    def template(i: int) -> int:
        start = i
        while i < n:
            c = src[i]
            if c == "\\":
                blank(i, i + 2)
                i += 2
                continue
            if c == "`":
                blank(start, i)
                return i + 1
            if c == "$" and i + 1 < n and src[i + 1] == "{":
                blank(start, i)
                i = code(i + 2, True)
                start = i
                continue
            i += 1
        return i

    code(0, False)
    return "".join(out)


def _open_of(m: str, close: int) -> int:
    depth = 0
    for i in range(close, -1, -1):
        if m[i] == ")":
            depth += 1
        elif m[i] == "(":
            depth -= 1
            if depth == 0:
                return i
    return -1


def _word_before(m: str, k: int) -> tuple[str, int]:
    while k >= 0 and m[k].isspace():
        k -= 1
    e = k + 1
    while k >= 0 and (m[k].isalnum() or m[k] in "_$"):
        k -= 1
    return m[k + 1:e], k


def functions(m: str) -> list[tuple[int, int, str | None]]:
    """(open brace, close brace, name or None) of every braced function body."""
    stack: list[int] = []
    found = []
    for i, c in enumerate(m):
        if c == "{":
            stack.append(i)
            continue
        if c != "}" or not stack:
            continue
        b = stack.pop()
        j = b - 1
        while j >= 0 and m[j].isspace():
            j -= 1
        name = None
        is_fn = False
        if j >= 1 and m[j - 1:j + 1] == "=>":
            is_fn = True
            k = j - 2
            while k >= 0 and m[k].isspace():
                k -= 1
            if k >= 0 and m[k] == ")":
                k = _open_of(m, k) - 1
            else:
                _, k = _word_before(m, k)
            while k >= 0 and m[k].isspace():
                k -= 1
            if k >= 4 and m[k - 4:k + 1] == "async":
                k -= 5
            while k >= 0 and m[k].isspace():
                k -= 1
            if k >= 0 and m[k] in "=:":
                name, _ = _word_before(m, k - 1)
        elif j >= 0 and m[j] == ")":
            ident, _ = _word_before(m, _open_of(m, j) - 1)
            if ident == "function":
                is_fn = True
            elif ident and ident not in NOT_FUNCTION and not ident[0].isdigit():
                is_fn = True
                name = ident
        if is_fn:
            found.append((b, i, name or None))
    found.sort(key=lambda f: (f[0], -f[1]))
    return found


def _direct_ids(m: str, f, funcs) -> set[str]:
    """Names called in `f` outside the functions nested inside it."""
    b, e, _ = f
    inner = sorted(g for g in funcs if g is not f and b < g[0] and g[1] < e)
    ids: set[str] = set()
    pos = b
    for g in inner:
        if g[0] >= pos:
            ids.update(CALLID.findall(m[pos:g[0]]))
            pos = g[1]
    ids.update(CALLID.findall(m[pos:e]))
    return ids


def _statement_end(m: str, start: int) -> int:
    """Where the statement that holds `start` ends: a `;` at its own depth."""
    depth = 0
    for i in range(start, len(m)):
        c = m[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth < 0:
                return i
        elif c == ";" and depth == 0:
            return i
    return len(m)


def _call_end(m: str, start: int) -> int:
    depth, i = 1, start
    while i < len(m) and depth:
        if m[i] == "(":
            depth += 1
        elif m[i] == ")":
            depth -= 1
        i += 1
    return i


def _parents(funcs, wrapped: bool = False) -> list[int]:
    """Index of each function's enclosing function (-1 at the top). A script
    wrapped whole in one closure (ranked row 37a) has that closure as the root:
    its functions are the file's top level, as they were before the wrap."""
    parent, stack = [], []
    for idx, f in enumerate(funcs):
        while stack and funcs[stack[-1]][1] < f[0]:
            stack.pop()
        parent.append(stack[-1] if stack else -1)
        stack.append(idx)
    if wrapped and funcs:
        parent = [-1 if p <= 0 else p for p in parent]
    return parent


@lru_cache(maxsize=1)
def analyse():
    """(sites, helpers). A site is (file, function, line, method, covered)."""
    files = {}
    for path in sorted(JS.glob("*.js")):
        src = path.read_text(encoding="utf-8")
        m = mask(src)
        funcs = functions(m)
        files[path.name] = (src, m, funcs, _parents(funcs, _js_scope.is_wrapped(src)), [f[0] for f in funcs])
    direct = {}
    by_name: dict[str, set[str]] = collections.defaultdict(set)
    for fn, (src, m, funcs, _, _) in files.items():
        for f in funcs:
            ids = _direct_ids(m, f, funcs)
            direct[(fn, f[0])] = ids
            if f[2]:
                by_name[f[2]] |= ids
    helpers = set(SEEDS)
    #: A function named for an undo that puts the step on the stack itself, or
    #: through another such function (taken to a fixed point, so a wrapper of
    #: `pushTokenUndo` counts as the helper it is).
    grew = True
    while grew:
        grew = False
        for fn, (_, _, funcs, parent, _) in files.items():
            for f in funcs:
                if f[2] and "ndo" in f[2] and f[2] not in helpers and direct[(fn, f[0])] & helpers:
                    helpers.add(f[2])
                    grew = True
    helpers |= WRAPPERS
    helper_call = re.compile(r"\b(" + "|".join(sorted(map(re.escape, helpers))) + r")\(")

    def chain_of(fn, pos):
        _, _, funcs, parent, starts = files[fn]
        i = bisect.bisect_left(starts, pos) - 1
        while i >= 0 and not (funcs[i][0] < pos < funcs[i][1]):
            i = parent[i]
            if i < 0:
                break
        out = []
        while i >= 0:
            out.append(funcs[i])
            i = parent[i]
        return out

    #: Where each helper call's arguments end, so "inside `pushUndo(...)`" is a lookup.
    arg_spans: dict[str, list[tuple[int, int]]] = {}
    for fn, (src, m, *_rest) in files.items():
        arg_spans[fn] = [(c.end(), _call_end(m, c.end())) for c in helper_call.finditer(m)]

    def inside_helper_call(fn, pos):
        return any(a <= pos < b for a, b in arg_spans[fn])

    def in_same_statement(fn, pos):
        """`api(...).then((r) => { pushUndo(...) })`: the contract in a callback of the call's own chain."""
        m = files[fn][1]
        end = min(_statement_end(m, pos), pos + 1500)
        return any(pos <= a <= end for a, _ in arg_spans[fn])

    def reaches(fn, pos, strict=False):
        """Does the code around `pos`, up to its first real function, reach the contract?

        `strict` (a helper's caller) looks only at the function the use sits in:
        a big builder that offers an undo for one thing must not excuse every
        other thing it wires.
        """
        if inside_helper_call(fn, pos) or (not strict and in_same_statement(fn, pos)):
            return True
        if strict:
            #: Near, and in the same function: the contract call follows the use
            #: within a screenful, the way `await put(x); offerUndo(...)` does.
            inner = next(iter(chain_of(fn, pos)), None)
            lo, hi = (inner[0], inner[1]) if inner else (0, len(files[fn][1]))
            return any(
                max(lo, pos - 200) <= a <= min(hi, pos + 1200) for a, _ in arg_spans[fn]
            )
        for f in chain_of(fn, pos):
            if direct[(fn, f[0])] & helpers:
                return True
            if f[2] and f[2] not in INVERSE_NAMES:
                return False
        return False

    # Raw call sites first; the helper-callers rule needs every use of a name.
    raw = []
    for fn, (src, m, *_rest) in files.items():
        for c in CALL.finditer(m):
            end = _call_end(m, c.end())
            if c.group(0).startswith("api.upload"):
                value = '"POST"'  # api.upload is a POST by definition (app.js)
            else:
                mm = METHOD.search(src, c.end(), end)
                if not mm:
                    continue
                value = mm.group(1).strip()
            if value in ('"GET"', "'GET'"):
                continue
            funcs = files[fn][2]
            chain = [funcs.index(f) for f in chain_of(fn, c.start())]
            owner_i = next((i for i in chain if funcs[i][2]), None)
            named_i = next((i for i in chain if funcs[i][2] and funcs[i][2] not in INVERSE_NAMES), None)
            #: Or the step is pushed in a callback a screenful further down the
            #: same function: `send(x).then(() => pushUndo(...))`.
            near = next(iter(chain_of(fn, c.start())), None)
            hi = near[1] if near else len(m)
            ahead = any(c.start() <= a <= min(hi, c.start() + 1000) for a, _ in arg_spans[fn])
            #: A PUT /preferences passes the wrapper in status.js, which puts every
            #: change on the stack and in Settings, Recent changes, wherever it is
            #: made (L-world-class-31); `noHistory` opts a write out of it.
            call_text = src[c.end():end]
            choke = bool(PREFS_PUT.match(call_text)) and value in ('"PUT"', "'PUT'") and "noHistory" not in call_text
            raw.append((fn, c.start(), named_i, owner_i, value, reaches(fn, c.start()) or ahead or choke))

    #: Where each name is written, for the helper-callers rule below.
    wanted = {files[r[0]][2][r[2]][2] for r in raw if r[2] is not None and not r[5]}
    ident = re.compile(r"(?<![\w$.])([A-Za-z_$][\w$]*)\b(?!\s*:)")
    where: dict[str, dict[str, list[int]]] = {}
    for fn, (src, m, *_rest) in files.items():
        found = collections.defaultdict(list)
        for hit in ident.finditer(m):
            if hit.group(1) in wanted:
                before = m[max(0, hit.start() - 9):hit.start()]
                #: A wrapped script's export foot lists names; it is not a use.
                foot = m.rfind("\n", 0, hit.start()) + 1
                listed = m.startswith("  Object.assign(window,", foot)
                if not before.endswith(("function ", "function*", "const ", "let ", "var ")) and not listed:
                    found[hit.group(1)].append(hit.start())
        where[fn] = found
    callers_ok: dict[tuple[str, int], bool] = {}

    def all_callers_reach(fn, fi):
        """Every use of this helper sits in code that reaches the contract.

        A helper nested in another function is only visible there, so only
        that function's text is searched; a top-level one is a global.
        """
        key = (fn, fi)
        if key not in callers_ok:
            funcs, parent = files[fn][2], files[fn][3]
            name = funcs[fi][2]
            if parent[fi] == -1:
                hits = [(f, p) for f, found in where.items() for p in found.get(name, [])]
            else:
                lo, hi = funcs[parent[fi]][0], funcs[parent[fi]][1]
                hits = [(fn, p) for p in where[fn].get(name, []) if lo < p < hi]
            callers_ok[key] = bool(hits) and all(reaches(f, p, strict=True) for f, p in hits)
        return callers_ok[key]

    sites = []
    for fn, pos, named_i, owner_i, value, covered in raw:
        funcs = files[fn][2]
        if not covered and named_i is not None and all_callers_reach(fn, named_i):
            covered = True
        name = funcs[named_i][2] if named_i is not None else funcs[owner_i][2] if owner_i is not None else None
        if name is None:
            #: A handler with no name of its own is told apart by what it calls.
            first = re.sub(r"\s+", " ", files[fn][0][pos:pos + 80].split(",")[0].split("(", 1)[-1]).strip(" \"'`")
            name = f"(anonymous {first[:36]})"
        sites.append((fn, name, files[fn][0].count("\n", 0, pos) + 1, value[:40], covered))
    return sites, helpers


def uncovered() -> dict[str, list[int]]:
    sites, _ = analyse()
    out: dict[str, list[int]] = collections.defaultdict(list)
    for fn, name, line, _, covered in sites:
        if not covered:
            out[f"{fn}:{name}"].append(line)
    return dict(out)


EXEMPT: dict[str, str] = {
    "contact-join.js:namedLike": "read: the POST only asks which contacts have this name and stores nothing (a name stays out of the address)",
    "utility-tools.js:read": "read: marks an alarm made before alarms were marked, once, as the list is read; its words, time and days stay, so there is no step to take back",
    "whiteboard-boards.js:createNewBoard": "job: makes a board and opens it; Undo on the open board must never bin it (L-whiteboard-84), so the gallery card's Delete (a bin call with Undo) removes it",
    "whiteboard-boards.js:wbCreateBlankBoard": "job: makes a board and opens it; Undo on the open board must never bin it (L-whiteboard-84), so the gallery card's Delete (a bin call with Undo) removes it",
    "whiteboard-export.js:wbImportOutlineFile": "job: makes a board and opens it; Undo on the open board must never bin it (L-whiteboard-84), so the gallery card's Delete (a bin call with Undo) removes it",
    "whiteboard-library.js:wbLibNewBoardFrom": "job: makes a board and opens it; Undo on the open board must never bin it (L-whiteboard-84), so the gallery card's Delete (a bin call with Undo) removes it",
    "whiteboard-map-marks.js:wbMapFromDocument": "job: makes a board and opens it; Undo on the open board must never bin it (L-whiteboard-84), so the gallery card's Delete (a bin call with Undo) removes it",
    "whiteboard-present.js:wbGenerateMapFromNotes": "job: makes a board and opens it; Undo on the open board must never bin it (L-whiteboard-84), so the gallery card's Delete (a bin call with Undo) removes it",
    "note-groups.js:toggle": "settings: a check row that is its own undo (press again) and no note text is changed",
    "note-groups.js:save": "settings: a check row that is its own undo (press again) and no note text is changed",
    "whiteboard-convert.js:cvKeepEmf": "inverse: files the original EMF on a new note of its own; the note is an ordinary one and deleting it goes to the Recycle bin",
    "whiteboard-history.js:cfgImportText": "read: the POST only checks the file and stores nothing; what it applies goes through wbSetBackground (one Undo) and wbLibCreate (a bin call)",
    "whiteboard-convert.js:cvRun": "read: the POST only reads the file into a graph and stores nothing; the placing goes through wbImportMermaid, which is one Undo",
    "answer-kit.js:send": "job: remembers how a card was answered (Confirm, Cancel, Undo); the card has its own Undo and no note is changed",
    "settings-rows.js:syncPair": "job: pairs with another computer; Unpair undoes it and no note is changed",
    "settings-rows.js:syncUnpair": "job: forgets the pairing; Pair again restores it and no note is changed",
    "settings-rows.js:syncReset": "job: a new sync id for this notebook, after a confirm; the other computers pair again and no note is changed",
    "settings-controls-lan.js:saveAddressNames": "settings: a setting with its own Reset or the settings history",
    "studio.js:speakNatural": "read: speaks a note aloud; nothing is written",
    "studio.js:follow": "job: stops a studio run; deletes no user data",
    "studio.js:start": "job: starts a studio run that saves a new recording the person can delete; changes no existing note",
    "sync-folder.js:build": "send: a sync keeps the older text of any note it replaces in that note's History, and a note it binned is in the recycle bin",
    "answer-tools.js:toolChip": "send: Fetch again refreshes the kept copy of a web page from the web; nothing the person wrote changes",
    "answer-kit.js:chatKeptPagesRow": "read: asks how old the kept web pages are; its Fetch again refreshes a kept copy, nothing the person wrote changes",
    "settings-controls.js:(anonymous /websearch/stored)": "send: clears the cache of fetched web pages; each fetches again when next asked, nothing the person wrote is lost",
    "settings-controls-learned.js:renderLearnedFromYou": "send: forgets the answers marked not right, kept only on this device; nothing the person wrote is lost and the button names it",
    "whiteboard-format.js:saveImagesToLibrary": "send: files a board picture into the Library on request (K18); deleting it from the Library takes it out again, the board keeps it",
    "extra-notice.js:extraNoticeInstall": "job: installs an optional package; the notice turns to Undo, which stops or removes it",
    "extra-notice.js:extraNoticeUndo": "inverse: the Undo of extraNoticeInstall, stops the download or removes the package it installed",
    "vault-unlock.js:keepTypedWords": "auth: seals the words typed and not saved at a lock; no note changes",
    "vault-unlock.js:restoreTypedWords": "auth: puts the sealed typed words back at unlock and drops the seal; no note changes",
    "origin-bridge.js:(anonymous path)": "send: the one-time carry of saved settings from 127.0.0.1 to localhost (routes_origin_handoff); it writes nothing the person made and runs once before the app opens",
    "settings-health.js:renderRunningCopies": "send: asks another running copy to quit (Shut down); a quit cannot be undone, and the row names the copy and port",
    "capture-card-more.js:askCaptureSuggestions": "read: asks for tag suggestions for the capture card's words (/entries/suggest-tags); writes nothing",
    "capture-upload.js:send": "send: part of saving a new note (Capture, its card, a quick note); stores the pictures the note links; the note's own Undo (announceSavedNote) takes the note back",
    "capture-stage.js:attachCaptureFiles": "send: part of saving the capture card; attaches the staged files to the note just made; the note's own Undo (announceSavedNote) takes the note and its files back",
    "quick-note.js:createNoteSafely": "inverse: the one door for saving a new note; each caller offers the saved note's Undo (announceSavedNote, pushEntryCreateUndo, the paste toast's Bin); a held note is not on the server yet",
    "chat-turn.js:offerReminder": "read: reads a reminder out of the message (/reminders/suggest); the chip that makes one pushes Undo",
    "lightbox-view.js:openTab": "auth: a two-minute link to one file for the system browser; no user data",
    "diagram-ai.js:ask": "read: asks /drafts/diagram-ask for a change to show as a preview; nothing is written until Apply",
    "diagram-ai-kinds.js:ask": "read: the same /drafts/diagram-ask preview for a mind map, timeline or sequence; Apply is the one write, with its Undo",
    "diagram-ai.js:applyPreview": "board: the change goes in through the builder's own history (h.commit, Ctrl+Z); the POST only names the saved version",
    "private-spaces.js:unlock": "auth: sign-in, recovery or lock; no user data",
    "private-spaces.js:report": "auth: sign-in, recovery or lock; no user data",
    "private-spaces.js:(anonymous /private-spaces/lock)": "auth: sign-in, recovery or lock; no user data",
    "hello-unlock.js:helloPost": "auth: Windows Hello's enrol, unlock and remove; no user data",
    "diagram-suggest.js:compose": "read: asks /drafts/compose for a diagram to show as ghosts; nothing is saved until a block is placed, which the builder's own Undo takes back",
    "account-recovery.js:onclick": "inverse: restoring a backup on the lock screen snapshots the empty notebook first (POST /backups/restore), and that snapshot is the way back; there is no session to hold an Undo",
    "settings-health.js:onclick": "job: the data folder check only makes missing folders again and lists missing files; it deletes and overwrites nothing",
    "statistics-ask.js:ask": "read: a counted answer to a question about the notebook (readOnly); nothing is written",
    "whiteboard-interchange-drawio.js:picture": "board: stores a picture read out of a .drawio file; the import that places it is one undo step and the file is unused if that is undone",
    "whiteboard-library-more.js:splitLink": "board: runs only inside the library drop's wbRecordGesture (whiteboard-library.js wbLibPlace, through wbFmtState.libraryMore), so the split is the drop's one Undo step",
    "whiteboard-interchange.js:wbThumbFlush": "board: stores the board's preview picture, rebuilt from the board itself; nothing of the person's changes",
    "documents-prose-grammar.js:docLinkOfferAsk": "read: asks which note names the text mentions; applying an offer is an editor change, undone by the editor's own history",
    "lan-watch.js:lanAnswerDevice": "auth: a sign-in decision for a device; Other devices lists it again to remove",
    "lan-watch.js:lanDismissSwitchedOff": "settings: dismisses a notice; nothing of the person's is changed",
    "meaning.js:meaningNearAsk": "read: asks which words are near the typed ones, shown as a filter",
    "meetings.js:enhanceRecording": "send: part of finishing a recording; the cleaned copy becomes the take and the save is the step",
    "meetings-recordings-more.js:startRecordingTranscription": "job: starts or stops work or a model; deletes no user data",
    "meetings-recordings-more.js:stopRecordingTranscription": "job: starts or stops work or a model; deletes no user data",
    "whiteboard-map.js:wbMapExpandFromNote": "read: asks which headings and links to offer; the add is wbMapAddChosenBranches, one Undo step",
    "whiteboard-map-marks.js:wbMapSuggestBranches": "read: asks which notes to offer as branches; the add is wbMapAddChosenBranches, one Undo step",
    "settings-controls.js:(anonymous /auth/pin)": "auth: sign-in, recovery or lock; no user data",
    "settings-controls.js:(anonymous /auth/pin/forget)": "auth: sign-in, recovery or lock; no user data",
    "settings-controls-data.js:mcpSignInRow": "auth: approves or refuses an outside app's sign-in; the grant it makes is revoked from the list, with its own Undo",
    "settings-controls-lan.js:showLanQr": "auth: opens the LAN trust page for a few minutes so a phone can fetch the certificate; no user data",
    "settings-controls-maintenance.js:makeMaintenanceShortcut": "job: starts or stops work or a model; deletes no user data",
    "settings-controls-maintenance.js:openMaintenanceFolder": "read: opens the launcher logs folder; writes nothing",
    "settings-controls-maintenance.js:setMaintenanceReinstall": "settings: a setting with its own Reset or the settings history",
    "tag-suggest.js:noteTagChoices": "read: asks the model for tag suggestions, shown for review",
    "documents-subpages.js:place": "inverse: the one door for a page's parent; Move under and Move to the top level offer Undo and Redo, which call it with the parent before and after",
    "graph-layout.js:graphUnpinAllNow": "inverse: the one door for Unpin all; its callers (Reset, the More menu) offer Undo, which writes the released rows back",
    "agent-activity.js:saveAgentRun": "job: records a run as it ends, for the Activity panel's list after a reload (L-chat-1113); deletes nothing, and Remove offers Undo",
    "lag-watch.js:lagFlush": "telemetry: sends lag reports to this app's own log file; nothing of the person's",
    "chat-docs.js:keepUnreadableChatFile": "send: keeps a dropped file the chat cannot read in Library > Files, which says so in its toast; deleting it there is the way back",
    "documents-templates.js:docDropIfUntouched": "purge: bins only a document never written in, so there is nothing to restore",
    "palette.js:agentCommitFiles": "send: stages files for the popup agent's turn, deleting them again if the send fails",
    "settings-controls-appearance.js:(anonymous /debug/health/integrity)": "telemetry: telemetry or a background warm-up; no user data",
    "settings-data.js:(anonymous /suggestions/dismissed/clear)": "settings: clears the dismissed-suggestions list, a preference",
    "settings-data.js:dismissedRestore": "settings: restores one dismissed suggestion, a preference; its Undo is settingsClearDone's (offerUndo and Recent changes)",
    "settings-controls.js:(anonymous /websearch/searxng/stop)": "job: starts or stops work or a model; deletes no user data",
    "settings-controls.js:(anonymous /websearch/searxng/reinstall)": "job: starts or stops work or a model; deletes no user data",
    "settings-controls.js:(anonymous /websearch/detect-searxng${query})": "job: starts or stops work or a model; deletes no user data",
    "settings-controls.js:(anonymous /tasks/trigger-autonomous)": "job: starts a background pass",
    "settings-controls.js:(anonymous /tasks/history/clear)": "telemetry: clears the list of finished background tasks",
    "settings-controls.js:(anonymous /tasks/autonomous/last/clear)": "telemetry: clears the last background-run note",
    "settings-controls.js:(anonymous /system/console-mode)": "job: starts or stops work or a model; deletes no user data",
    "settings-controls.js:(anonymous /auth/password-on-open)": "auth: sign-in, recovery or lock; no user data",
    "settings-controls.js:(anonymous /auth/lock-all)": "auth: sign-in, recovery or lock; no user data",
    "settings-controls.js:(anonymous /auth/lan-certificate)": "auth: sign-in, recovery or lock; no user data",
    "settings-controls.js:lanSwitch": "auth: sign-in, recovery or lock; no user data",
    "settings-controls.js:(anonymous /activity/model/stop)": "job: starts or stops work or a model; deletes no user data",
    "navigation.js:(anonymous /search/warm)": "telemetry: telemetry or a background warm-up; no user data",
    "model-bench.js:(anonymous /models/bench/stop)": "job: starts or stops work or a model; deletes no user data",
    "library-cards.js:(anonymous /recycle-bin/empty)": "purge: Empty bin is permanent by design, behind a confirm that says so",
    "library-cards.js:(anonymous /entries/${id}/purge)": "purge: Delete for good is permanent by design, behind a confirm that says so",
    "library-skills-docs.js:(anonymous /audit?entity_type=skill)": "telemetry: clears a skill's run log, not the person's data",
    "dashboard-activity.js:(anonymous /recordings/recover)": "job: starts or stops work or a model; deletes no user data",
    "app.js:(anonymous path)": "read: the api.upload shorthand itself; each caller is scanned as its own site",
    "whiteboard-pdf.js:upload": "board: the PDF is placed by wbCreateObject inside one wbRecordGesture, so Undo takes the pages back; the file stays on disk like a placed picture",
    "whiteboard-pointer-more.js:wbPlaceUploadedImage":"board: the image is placed by wbCreateObject, which pushes the board's create step; the file stays in the Library",
    "whiteboard-textedit.js:wbApplyHistoryEntry": "inverse: applies the board history's own undo and redo",
    "whiteboard-map-notes.js:wbPutNoteText": "board: its callers push the board history step, or are that step",
    "whiteboard.js:openWhiteboardBoard": "board: the bind sync moves cards to match notes edited elsewhere, the notes' state, not a user edit to undo",
    "whiteboard-pan.js:wbInitPanPart8": "board: the background image is set through wbSetBackground, which pushes the board step; the file stays in the Library",
    "whiteboard-instances.js:store": "board: uploads a picture for a board item (Replace picture, a fill, a topic's picture, one kept offline); the address swap is that item's own board Undo step, the file stays in the Library",
    "tidy.js:tidyRunLinkReasons": "job: starts a background pass",
    "library-links.js:refresh": "job: fetches the page again and refills its icon and excerpt; nothing the person wrote changes",
    "meetings-recordings-more.js:recordingMenu": "job: Label speakers by voice is a background run on the card, asked first when it would replace names",
    "meetings-recordings-more.js:nameRecordingSpeakers": "read: asks the model to name speakers, shown for review",
    "library-ocr-actions.js:ocrDescribe": "read: asks the model to describe a page or a picture; the text read from it is not touched",
    "library-ocr-regions.js:ocrRunRegion": "read: reads a region of a picture, shows the text for review",
    "chat-edit.js:chatTooLong": "send: saves an over-long message as a note on the person's own click so it can be asked about; deleting it in Notes is the way back",
    "chat-edit.js:regenerateFrom": "send: cuts the turns after the question it re-asks, as Regenerate always replaced them; asks first when an answer wrote",
    "chat-late.js:compressChatContext": "read: asks the model to shorten the chat's context; writes nothing",
    "graph-layout.js:graphPinSave": "inverse: the one door for pin writes; each caller pushes its pin step (graphPinStep) and graphSetPin replays it for Undo and Redo",
    "whiteboard-clipboard.js:wbRestoreLinks": "inverse: draws a deleted item's links again for the board history's own Undo",
    "whiteboard-map-tidy.js:wbMapRestoreRows": "inverse: puts back a deleted branch for the board history's own Undo and Redo",
    #: The note's create step is now pushed before the staged files go (INBOX e2e "Undo takes a new note back"), so the
    #: pictures uploaded first sit inside the step and the files attached after it are the exempt send.
    "capture-upload.js:uploadStagedFiles": "send: attaches the staged files to the note just saved; the save is the step (Undo bins the note with them)",
    "settings-rows.js:syncNow": "job: pulls the paired computer's changes (WORLD_CLASS_PLAN B6); an Undo would be pulled back by the next sync, each note keeps its own history",
    "library-links.js:opened": "telemetry: opening a saved link marks it read and says when, as visiting a page does; reading is not an edit",
    "chat-undo.js:chatPut": "inverse: the chat undo helpers' own write",
    "batch-space.js:batchSpaceRequest": "inverse: the move request itself; batchMoveToSpace pushes the step with the answer's old places",
    "settings-controls-data.js:restoreFullBackup": "job: a confirmed restore that snapshots the current notebook first; the snapshot is the way back",
    "meetings.js:meetingTakeFlush": "job: uploads the audio chunks of a take in progress; Discard is the take's own undo",
    "gesture-kit.js:toggleDictation": "read: transcribes speech into the box being typed in",
    "documents-md-actions.js:docImageUpload": "send: uploads the picked image; the embed it writes is in the document's own undo (Ctrl+Z takes it out)",
    "documents-complete.js:docTuneSave": "board: what the word menu learned from the words typed; no setting anyone changed",
    "documents-suggest.js:docAiReview": "read: asks the model to check a document, shows a result",
    "documents-history.js:docHistoryStory": "read: asks for an account of the newest versions' changes (readOnly); nothing is written",
    "documents-check-ai.js:claims": "read: asks which sentences the notes back (claim check), shows a result",
    "answer-kit.js:streamChatEvents": "send: streams the Ask box's answer; the question is kept in Ask history",
    "account-recovery.js:openResetLogs": "auth: sign-in, recovery or lock; no user data",
    "account-recovery.js:requestResetCode": "auth: sign-in, recovery or lock; no user data",
    "account-recovery.js:onMake": "auth: sign-in, recovery or lock; no user data",
    "onboarding.js:recoveryKey": "auth: a recovery key is shown once and replaces the last; there is no previous key to restore",
    "onboarding.js:saveOnboardingName": "settings: the first-run name; Settings, Preferences changes it back",
    "account-recovery.js:saveRecoveryKeyFile": "auth: sign-in, recovery or lock; no user data",
    "account-recovery.js:submit": "auth: sign-in, recovery or lock; no user data",
    "account-recovery.js:submitPasswordReset": "auth: sign-in, recovery or lock; no user data",
    "account-recovery.js:submitRecovery": "auth: sign-in, recovery or lock; no user data",
    "activity-rows.js:askWork": "job: starts or stops work or a model; deletes no user data",
    "activity-panel.js:stopActivityJob": "job: starts or stops work or a model; deletes no user data",
    "activity-panel.js:stopAllActivity": "job: starts or stops work or a model; deletes no user data",
    "chat-tasks.js:renderTasks": "job: starts or stops work or a model; deletes no user data",
    "improve-panel.js:improveRequest": "read: reads or asks the model; shows a result, writes nothing",
    "status-settings.js:startReindex": "job: starts or stops work or a model; deletes no user data",
    "app-palette.js:openPalette": "telemetry: telemetry or a background warm-up; no user data",
    "app.js:lockNow": "auth: sign-in, recovery or lock; no user data",
    "lightbox.js:submit": "auth: a locked PDF's password, kept in memory for the run (askPdfPassword); no user data",
    "app.js:startApp": "telemetry: telemetry or a background warm-up; no user data",
    "app.js:startWithoutPassword": "auth: sign-in, recovery or lock; no user data",
    "ask-chart.js:renderAskChart": "read: reads or asks the model; shows a result, writes nothing",
    "ask-compose.js:renderActCard": "read: reads or asks the model; shows a result, writes nothing",
    "attachment-actions.js:caption": "read: asks the model for a caption shown for review",
    "attachment-actions.js:describe": "read: asks the model for a description shown for review",
    "boot-guard.js:report": "telemetry: telemetry or a background warm-up; no user data",
    "captions.js:captionSendNext": "read: reads or asks the model; shows a result, writes nothing",
    "captions.js:startLiveCaptions": "read: reads or asks the model; shows a result, writes nothing",
    "captions.js:stopLiveCaptions": "read: reads or asks the model; shows a result, writes nothing",
    "answer-ground.js:renderAnswerGrounding": "telemetry: a click on a source records that the note was opened after the question, to rank later answers; there is nothing to take back",
    "ask-compose.js:renderAskFollowups": "read: reads or asks the model; shows a result, writes nothing",
    "capture-ask-more.js:scheduleCaptureTagSuggestions": "read: reads or asks the model; shows a result, writes nothing",
    "categories-panel.js:propose": "read: asks for a split proposal",
    "chat-turn.js:commitStagedImages": "send: uploads the pictures of a chat message at the moment it is sent; the message is in the chat's own turn history",
    "chat-turn.js:offerFollowups": "read: reads or asks the model; shows a result, writes nothing",
    "chat-attach.js:openExtractPreview": "read: reads or asks the model; shows a result, writes nothing",
    "chat-turn.js:saveFollowups": "telemetry: stores suggested follow-up chips",
    "chat-turn-after.js:writeCheckpoint": "send: a chat message, kept by the chat's own turn history",
    "chat-turn-after.js:persist": "send: a chat message, kept by the chat's own turn history (its Undo word case went to `ask` in the E44 split)",
    "web-results.js:setWebSearxngRunning": "job: starts or stops work or a model; deletes no user data",
    "web-results.js:startSearxng": "job: starts or stops work or a model; deletes no user data",
    "dash-night.js:renderNightCard": "job: starts or stops work or a model; deletes no user data",
    "dashboard-cards.js:streamDigest": "read: reads or asks the model; shows a result, writes nothing",
    "date-field.js:dateFieldTyped": "read: reads or asks the model; shows a result, writes nothing",
    "documents-code-format.js:docFormatRemoteRefusal": "read: reads or asks the model; shows a result, writes nothing",
    "documents-code-check.js:docRemoteDiagnostics": "read: reads or asks the model; shows a result, writes nothing",
    "documents-codekit.js:docAssistAsk": "read: reads or asks the model; shows a result, writes nothing",
    "documents-word.js:docWordUploadPicture": "job: a picture inside a Word file being imported goes to the media store; the imported document is the step (Undo bins it)",
    "app-fullscreen.js:appDesktopFsToggle": "job: starts or stops work or a model; deletes no user data",
    "documents-suggest.js:docSuggestAnswers": "read: reads or asks the model; shows a result, writes nothing",
    "documents-templates.js:ensureDocumentExists": "board: creates the document being typed into; the editor's history starts there",
    "documents-ai-edit.js:openDocAiHistory": "inverse: reverts an AI edit from its log, which is itself the undo",
    "documents-ai.js:runDocAiEdit": "read: asks the model for a revision shown for review; accepting it pushes pushDocAiUndo",
    "documents-save.js:docSaveOnce": "board: the document editor's autosave; typing is the editor's own docUndo history",
    "embed-choices.js:embedChoiceInstall": "job: starts or stops work or a model; deletes no user data",
    "embed-choices.js:embedChoiceUninstall": "job: starts or stops work or a model; deletes no user data",
    "embed-choices.js:embedLegacyRemove": "job: removes the old engine's program and model files after a confirm; deletes no user data",
    "embed-choices.js:embedPullTyped": "job: starts or stops work or a model; deletes no user data",
    "first-run.js:firstStepName": "settings: a setting with its own Reset or the settings history",
    "settings-panes.js:reportTimezone": "settings: the browser's own zone and locale, reported once at boot; the user chose nothing to undo (L-ui-modernisation-288)",
    "graph-canvas-regions.js:gcShowTopic": "read: reads a topic summary",
    "graph-popup.js:openGraphLinkPanel": "read: reads or asks the model; shows a result, writes nothing",
    "help-chat-stream.js:helpChatStreamTurn": "read: reads or asks the model; shows a result, writes nothing",
    "library-ocr-edit.js:analyseMediaRow": "read: asks the model to read a picture",
    "library-render.js:libraryActions": "purge: Delete for good in the bin is permanent by design, behind a confirm that says so",
    "lightbox-read.js:lightboxJobs": "read: menu of analysis actions on a picture",
    "lightbox-actions.js:reevaluateEntry": "read: asks the model to re-check a note, applied through renderReevaluateResult",
    "entry-card.js:renderInlineAction": "read: asks the model about a note",
    "margin-reader.js:marginAsk": "read: reads or asks the model; shows a result, writes nothing",
    "meetings.js:meetingBinPair": "inverse: builds the undo and redo pair its callers hand to pushUndo",
    "meetings.js:meetingSummarise": "read: asks the model for a summary",
    "meetings.js:meetingTakeFinish": "send: closes the take started by meetingTakeBegin; the finished recording is the step (Undo bins it)",
    "meetings.js:meetingTakeBegin": "job: opens the recording's object when a take starts; the finished recording is the step (Undo bins it)",
    "model-bench.js:benchRow": "settings: a setting with its own Reset or the settings history",
    "model-bench.js:runModelBench": "job: starts or stops work or a model; deletes no user data",
    "navigation.js:usageFlush": "telemetry: telemetry or a background warm-up; no user data",
    "entry-card.js:entryItem": "job: stops the background filing pass on a note; the note's category changes are edits with their own Undo",
    "note-history.js:toggleThenAndNow": "read: reads a comparison",
    "ocr-engine.js:ocrEngineLanguagePicker": "settings: a setting with its own Reset or the settings history",
    "ocr-engine.js:ocrEngineStartInstall": "job: starts or stops work or a model; deletes no user data",
    "onboarding.js:maybeShowConsoleViewIntro": "settings: a setting with its own Reset or the settings history",
    "app-reset.js:clearAppCache": "job: starts or stops work or a model; deletes no user data",
    "notifications.js:exportsFolder": "job: opens the exports folder in the computer's own file manager; writes nothing",
    "app-reset.js:quitApp": "auth: sign-in, recovery or lock; no user data",
    "questions-view.js:initQuestionsView": "job: starts or stops work or a model; deletes no user data",
    "quickadd.js:noteOffersFetch": "read: reads or asks the model; shows a result, writes nothing",
    "reminder-notify.js:showReminderNotification": "telemetry: telemetry or a background warm-up; no user data",
    "reminder-notify.js:openSystemSettings": "settings: opens the system's own settings window; the app changes nothing",
    "settings-controls-data.js:exportFullBackup": "job: starts or stops work or a model; deletes no user data",
    "settings-controls.js:restartMemoryMap": "job: starts or stops work or a model; deletes no user data",
    "settings-controls.js:runEmbeddingFallback": "job: starts or stops work or a model; deletes no user data",
    "settings-controls-lan.js:submit": "auth: sign-in, recovery or lock; no user data",
    "settings-controls.js:submit": "auth: sign-in, recovery or lock; no user data",
    "settings-data.js:backupNow": "job: takes a backup; the confirmed swap of older backup files for it is housekeeping, not user data",
    "settings-data.js:importDirectory": "job: starts or stops work or a model; deletes no user data",
    "settings-backups.js:change": "job: a confirmed restore that snapshots the current notebook first; deleting a backup file is housekeeping",
    "settings-data.js:settingsHistoryApply": "settings: a setting with its own Reset or the settings history",
    "settings-models.js:checkCustomModel": "read: reads or asks the model; shows a result, writes nothing",
    "settings-models.js:modelCancel": "job: starts or stops work or a model; deletes no user data",
    "settings-models.js:modelDownload": "job: starts or stops work or a model; deletes no user data",
    "settings-models.js:modelRemove": "job: starts or stops work or a model; deletes no user data",
    "settings-packages.js:voiceModelsWire": "job: removes a downloaded dictation model behind a confirm that names the size freed; deletes no user data and it downloads again on the next dictation",
    "settings-models.js:run": "settings: a setting with its own Reset or the settings history",
    "settings-controls.js:changePassword": "auth: sign-in, recovery or lock; no user data",
    "settings-wiring.js:lockRequest": "auth: sign-in, recovery or lock; no user data",
    "settings-log.js:clearLogs": "telemetry: telemetry or a background warm-up; no user data",
    "settings-controls-learned.js:learnedRunNow": "job: starts or stops work or a model; deletes no user data",
    "settings-sections.js:renderJobOverview": "job: starts or stops work or a model; deletes no user data",
    "personas-pane.js:suggestWords": "read: reads or asks the model; shows a result, writes nothing",
    "shell-reminders.js:refreshMediaSession": "auth: sign-in, recovery or lock; no user data",
    "settings-data.js:onclick": "job: deletes media files no note, document, board or chat points at, after a confirm that says it cannot be undone (the bin and older versions are counted as users)",
    "print-dialog.js:toWindow": "job: a PDF the person asked for in the exports folder, or a print sent to a printer; paper cannot be taken back",
    "skills.js:saveFile": "job: writes an export the person asked for to the exports folder, as a download does; it deletes nothing",
    "status-late.js:insightSend": "settings: a verdict on an insight, either way reversible by the other verdict",
    "suggestions-inbox.js:fillReasons": "read: reads or asks the model; shows a result, writes nothing",
    "suggestions-inbox.js:run": "read: reads or asks the model; shows a result, writes nothing",
    "tag-manager.js:drawTurnedDown": "settings: turned-down tag suggestions list, a preference",
    "tidy.js:tidyHistory": "inverse: undoes a past tidy run from the history list",
    "tidy.js:tidyPatternSettled": "inverse: the row's Undo of Not right (INBOX 830, T3); the pattern comes back with its pair, so Not right again is the redo",
    "tidy.js:tidyPatterns": "inverse: the row's Undo of Confirm (INBOX 830, T3); the pattern comes back with its pair, so Confirm again is the redo",
    "tidy.js:tidyTools": "settings: a setting with its own Reset or the settings history",
    "update-dialogs.js:applyUpdateNow": "job: installs an update, with its own confirm",
    "update-dialogs.js:askUpdateChoiceOnce": "settings: a setting with its own Reset or the settings history",
    "usage-ledger.js:renderUsage": "telemetry: telemetry or a background warm-up; no user data",
    "vault-unlock.js:unlockPrivateNotes": "auth: sign-in, recovery or lock; no user data",
    "whiteboard-history.js:build": "board: board snapshot list, the board's version history",
    "whiteboard-history.js:wbSnapshotRow": "board: board snapshot list, the board's version history",
    "whiteboard-map-marks.js:wbMapSummariseBranch": "read: asks the model for a summary",
    "whiteboard-export.js:uploadToLibrary": "job: a board export saved to the Library as a picture; the Library's Delete (with Undo) removes it",
    "whiteboard-export.js:wbExportBoardFolder": "job: a board export the person asked for, built on the server and saved as a download; it writes and deletes nothing",
    "whiteboard-gesture.js:wbCreateCopies": "board: low-level board create; its callers push wbPushUndo",
    "whiteboard-items.js:wbPaintStickyDates": "read: reads dates out of sticky text",
    "whiteboard-items.js:wbSaveManyBatch": "board: low-level board save of a selection in one request; its callers push wbPushUndo, as they did around the per-item saves it replaced",
    "whiteboard-gesture.js:wbSaveMapBulkMove": "board: low-level board save; its callers push wbPushUndo",
    "whiteboard-items.js:wbSaveNode": "board: low-level board save; its callers push wbPushUndo",
    "whiteboard-items.js:wbSaveObject": "board: low-level board save; its callers push wbPushUndo",
    "whiteboard-sketch-text.js:wbSaveSketchProps": "board: low-level board save; its callers push wbPushUndo",
    "contacts-vcf.js:importContactsFile": "read: sends the file to /contacts/vcf/preview; nothing is written until Import, which has its Undo",
    "documents-languagetool.js:ask": "read: sends a document's paragraphs to the local grammar checker; shows matches, writes nothing",
    "answer-kit.js:applyPendingChatTitle": "send: names a chat as its first message creates it; renaming a chat afterwards has Undo",
}


def test_scanner_sees_the_writes():
    sites, helpers = analyse()
    assert len(sites) > 600, "the scanner lost the mutating calls"
    assert {"pushUndo", "offerUndo", "offerCategoryUndo", "pushEntryPutUndo"} <= helpers
    assert sum(1 for s in sites if s[4]) > 100


def test_every_write_offers_undo_or_is_exempt():
    left = {k: v for k, v in uncovered().items() if k not in EXEMPT}
    if os.environ.get("UNDO_COVERAGE_DUMP"):
        for key, lines in sorted(uncovered().items()):
            print(key, lines)
    assert not left, (
        "These functions send a POST/PUT/PATCH/DELETE without reaching the undo "
        "contract (pushUndo/offerUndo or a helper built on them). Offer an Undo "
        "with a working redo, or explain why not in EXEMPT:\n"
        + "\n".join(f"  {k} (line {v[0]})" for k, v in sorted(left.items()))
    )


def test_exempt_only_shrinks():
    now = uncovered()
    stale = sorted(k for k in EXEMPT if k not in now)
    assert not stale, "Remove from EXEMPT, they now offer undo or are gone:\n  " + "\n  ".join(stale)


#: **A new write offers Undo, it does not join EXEMPT** (L-ui-modernisation-320,
#: the owner 2026-12-06: "everything should be undo or redoable"). The counts
#: as measured when the row was worked; each may only go down. A write whose
#: undo is meaningless takes the place of one that gained an Undo.
EXEMPT_CAPS = {"job": 71, "settings": 20, "board": 21, "purge": 4, "send": 22, "inverse": 17, "read": 66, "auth": 34, "telemetry": 16}


def test_exempt_does_not_grow():
    counts = collections.Counter(v.split(":", 1)[0] for v in EXEMPT.values())
    over = {k: (counts[k], cap) for k, cap in EXEMPT_CAPS.items() if counts[k] > cap}
    assert not over, (
        "EXEMPT grew (class: (now, cap)). A new write offers Undo and Redo "
        f"(offerUndo or pushUndo, status.js) instead of an exemption: {over}"
    )


def test_exempt_reasons_are_classed():
    classes = ("auth", "read", "send", "settings", "telemetry", "job", "inverse", "board", "purge")
    bad = [k for k, v in EXEMPT.items() if not v.startswith(tuple(c + ":" for c in classes))]
    assert not bad, "EXEMPT reasons start with a class and a colon:\n  " + "\n  ".join(bad)


# --- every step carries a redo (owner, 2026-10-11) ----------------------------
#
# "Make sure everything that can be undone and be redone as well." A step on
# the stack with no redo (or one that does nothing) turns Ctrl+Shift+Z into a
# no-op after that Undo. The calls that take the redo as an argument are held
# to passing a real one; the kit helpers and the board history build theirs.

#: name -> how many arguments make the call complete (the redo is the last).
REDO_ARGS = {"pushUndo": 3, "offerUndo": 4, "offerCategoryUndo": 3, "wbPushCall": 3}
#: `file:line: reason`. Shrink-only, like EXEMPT; empty on purpose.
NO_REDO: dict[str, str] = {}
_EMPTY_FN = re.compile(r"^(null|undefined|noop|\(\)\s*=>\s*(\{\s*\}|null|undefined)|async\s*\(\)\s*=>\s*\{\s*\})$")


def redo_gaps() -> list[str]:
    found = []
    call = re.compile(r"(?<![\w$.])(" + "|".join(REDO_ARGS) + r")\(")
    for path in sorted(JS.glob("*.js")):
        src = path.read_text(encoding="utf-8")
        m = mask(src)
        for hit in call.finditer(m):
            end = _call_end(m, hit.end())
            args, depth, start = [], 0, hit.end()
            for i in range(hit.end(), end - 1):
                c = m[i]
                if c in "([{":
                    depth += 1
                elif c in ")]}":
                    depth -= 1
                elif c == "," and depth == 0:
                    args.append(src[start:i].strip())
                    start = i + 1
            tail = src[start:end - 1].strip()
            if tail:
                args.append(tail)
            need = REDO_ARGS[hit.group(1)]
            line = src.count("\n", 0, hit.start()) + 1
            #: The definition itself (`function pushUndo(label, undo, redo)`) is not a call.
            if m[max(0, hit.start() - 9):hit.start()].endswith(("function ", "function*")):
                continue
            if len(args) < need:
                found.append(f"{path.name}:{line}: {hit.group(1)} has no redo")
            elif _EMPTY_FN.match(args[need - 1]):
                found.append(f"{path.name}:{line}: {hit.group(1)} redo does nothing")
    return found


def test_every_step_on_the_stack_has_a_redo():
    left = [g for g in redo_gaps() if g not in NO_REDO]
    assert not left, (
        "These steps put an Undo on the stack with no working Redo. Pass the redo "
        "(the same act again, or its inverse's inverse):\n  " + "\n  ".join(left)
    )


def test_no_redo_list_only_shrinks():
    now = set(redo_gaps())
    stale = sorted(k for k in NO_REDO if k not in now)
    assert not stale, "Remove from NO_REDO, they now carry a redo:\n  " + "\n  ".join(stale)


# --- the stand-alone windows (INBOX 898) ----------------------------------------
#
# capture.html and clip.html save a note in a window of their own, through one
# `call` the scanner cannot read as a write. They announce the note to the app
# window (which puts it on its Undo stack) or offer their own Undo.


def test_the_standalone_windows_put_what_they_save_on_an_undo():
    frontend = JS.parent
    for name in ("capture.js", "clip.js"):
        text = with_pieces(name)
        assert "standaloneUndo.announce(" in text and "standaloneUndo.offer(" in text, name
    for page in ("capture.html", "clip.html"):
        html = (frontend / page).read_text(encoding="utf-8")
        assert html.index("standalone-undo.js") < html.index('/js/' + page.replace(".html", ".js")), page
    kit = (JS / "standalone-undo.js").read_text(encoding="utf-8")
    assert "note-made" in kit and "/restore" in kit, "Undo bins the note and Redo restores it"
    #: The app window's half: it answers, so the other window can close.
    app_side = (JS / "quick-note.js").read_text(encoding="utf-8")
    assert "note-made-ack" in app_side and "pushEntryCreateUndo(" in app_side


# --- two faults the live check found (INBOX 898) ----------------------------------
#
# Both are in the shared history machinery, so both are held by name: they were
# invisible to every static test and to every sweep that pressed Ctrl+Z once.


def test_ctrl_z_belongs_to_a_board_only_while_the_board_is_showing():
    status = frontend_text("status.js")
    body = status[status.index("function boardHistoryActive()"):][:900]
    assert "getClientRects().length" in body, (
        "an open board's view keeps no `hidden` class when another tab covers it, "
        "so without a visibility test Ctrl+Z on Notes walks the board's history"
    )


def test_a_history_remap_translates_each_id_once():
    board = frontend_text("whiteboard.js")
    remap = board[board.index("function wbRemapUndoIds("):][:3500]
    assert "wbRemapSeen" in remap and "once(" in remap, (
        "items brought back reuse the ids just deleted (8 comes back as 9 and 9 as 8); "
        "a second translation of an already translated id duplicates and drops steps"
    )
    #: L-whiteboard-52: the remap memory is read through the `wbStacks` surface outside whiteboard-undo.js.
    assert 'wbStacks.remapSeen.set(made, new Set(["id"]))' in board, "a recreated item's own step is already in the new ids"


def test_every_preferences_write_reaches_the_history_wrapper():
    """The rule above (a PUT /preferences is covered) is true only while the wrapper is."""
    status = frontend_text("status.js")
    wrapper = status[status.index("apiJson = async (path, options = {}) => {") :][:900]
    assert 'options.method === "PUT"' in wrapper and "!options.noHistory" in wrapper
    assert "settingsOpen()" not in wrapper, "a write made with Settings closed must be kept too"
    data = frontend_text("settings-data.js")
    assert "settingsRepaintDock(body)" in data, "an Undo of a dock switch must repaint it"
    #: A write that opts out has its own Undo, is the Undo's own write, or is a setup step.
    opted = {p.name for p in JS.glob("*.js") if "noHistory" in p.read_text(encoding="utf-8")}
    #: documents-complete.js: what the word menu learned while typing, which nobody set and nobody could undo.
    #: Not ai-tools.js: its `ui_state` mirror is how a look change is noted (L-world-class-49).
    assert opted == {"dash-hero.js", "dashboard.js", "documents-complete.js", "documents-prose-grammar.js", "first-run.js", "onboarding.js", "settings-data.js", "settings-panes.js", "status.js"}


def test_the_feature_model_reset_reads_its_count_and_can_be_undone():
    """`api()` answers a Response, so `body.cleared` was always 0 and every reset said "Nothing to reset" (L-ui-modernisation-320)."""
    text = frontend_text("settings-controls.js")
    body = text[text.index("async function resetAllFeatureModels()"):][:1800]
    assert 'apiJson("/models/feature-models/reset"' in body
    assert 'offerUndo("Reset the feature models"' in body
