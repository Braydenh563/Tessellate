"""INBOX 904 (the owner's 2026-10-17 bug list), the UI rows: B01, B05, B76, B81.

The suite cannot open a browser, so these hold the shapes as text; the
measurements are in `scratchpad/ui-sweeps/ui1017-*.js`.
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._js_scope import unwrapped

from tests._app_js import frontend_text
from tests._app_js import index_html_text
from tests._js_run import function, run

ROOT = Path(__file__).resolve().parent.parent
INDEX = index_html_text()


def test_b01_first_steps_stay_reachable_from_customise_and_the_bell():
    """A setup popup was closed by accident with no way back. Customise brings the
    card back and the bell's first row is the same checklist. Intent moved
    2026-12-22: the dock's own menu, a second list of the steps the card under it
    already showed, is gone; the ways back are not."""
    first = frontend_text("first-run.js")
    assert "function getStartedSteps(" in first
    assert "function firstStepsBellRow(" in first
    dash = frontend_text("dashboard.js")
    items = dash[dash.index("function dashCustomiseItems(") :].split("\n}\n")[0]
    assert "Show first steps" in items and "getStartedShow()" in items
    assert 'id="dash-start"' not in INDEX and "renderGetStarted" not in first + dash
    notif = frontend_text("notifications.js")
    assert "firstStepsBellRow" in notif


def test_b05_the_no_model_notice_has_its_own_hide_button():
    """Hide these notices is the Settings preference, so the switch need not be found in Settings, Models. It was a menu of
    one row on a caret (two menus of one item, L-general-6364): now a plain button at the notice's end. Run: the notice is
    drawn, the button hides and the toast brings the notices back."""
    source = function("status-banners.js", "renderAiOfflineNotice") + "\n" + function("status-banners.js", "hideAiOfflineNotices") + "\n" + function("app.js", "smallButton")
    stands = """
    const AI_OFFLINE_HINT = "Connect a model", aiIsOff = () => true, aiOfflineNoticeHidden = () => false, aiOfflineDismissed = () => false;
    const element = () => {
      const el = { kids: [], dataset: {}, attrs: {}, className: "", textContent: "", querySelector: () => null,
        classList: { toggle() {}, add(name) { el.className += " " + name; }, contains: (name) => el.className.split(" ").includes(name) },
        setAttribute(name, value) { el.attrs[name] = value; }, addEventListener(type, fn) { el["on" + type] = fn; },
        append(...kids) { el.kids.push(...kids); }, replaceChildren() { el.kids.length = 0; } };
      return el;
    };
    const document = { createElement: element }, openSettingsModal = () => {};
    const setLabel = (el, label) => (el.textContent = label.startsWith("ph:") ? "" : label);
    const stored = {}, prefs = { set: (k, v) => (stored[k] = v) };
    const checkbox = {}, $ = () => checkbox, syncModelGatedControls = () => {}, toasts = [];
    const toastAction = (said, label, run) => toasts.push({ label, run });
    """
    seen = run(source, stands, """
    const read = (dismissible) => {
      const notice = element();
      renderAiOfflineNotice(notice, "No model connected.", { dismissible, detail: "The long half." });
      const [words, connect, end] = notice.kids;
      return { order: [words.className, end.className, end.kids.at(-1).dataset.dismiss || ""], classes: end.kids.map((b) => b.className), connect: [connect.textContent, connect.attrs["aria-description"]], end: end.kids.map((b) => b.attrs["aria-label"]), hide: end.kids[0] };
    };
    const plain = read(false), closable = read(true);
    closable.hide.onclick();
    const hidden = [stored.hideOfflineNotice, checkbox.checked, toasts[0].label];
    toasts[0].run();
    return [plain.connect, plain.end, closable.end, hidden, [stored.hideOfflineNotice, checkbox.checked], closable.order, closable.classes];
    """)
    assert seen[0] == ["Connect a model", "The long half."], "the detail is the button's description, not a second line"
    assert seen[1] == ["Hide these notices"]
    assert seen[2] == ["Hide these notices", "Hide this notice until you reopen the app"]
    assert seen[3] == ["on", True, "Show them again"] and seen[4] == ["off", False]
    assert seen[5] == ["ai-offline-text", "notice-end", "notice"], "words, button, then the end with the close last"
    assert seen[6] == ["ghost small icon-only"] * 2, "both ends are square glyph buttons"


def test_b76_the_drafting_spinner_is_on_the_atlas_side():
    """The spinner and its words were the user's status line under their thoughts;
    they are the Atlas column's head now, with the Thinking panel."""
    body = INDEX[INDEX.index('<div class="draft-column">', INDEX.index('id="draft-status"')) :]
    head = body[: body.index('id="draft-thinking"')]
    assert 'id="draft-working"' in head
    desk = unwrapped((ROOT / "frontend" / "js" / "writing-desk.js").read_text(encoding="utf-8"))
    run = desk[desk.index("async function composeDraft(") : desk.index("async function streamDraft(")]
    assert 'setDraftWorking(draft.trim() ? "ph:spin Revising…" : "ph:spin Drafting…")' in run
    assert 'setLabel($("draft-status"), "ph:spin' not in desk
    busy = desk[desk.index("function setDraftBusy(") :].split("\n}\n")[0]
    assert "if (!busy) setDraftWorking();" in busy


def test_a_finished_jobs_logs_button_stays_top_right_on_the_title_line():
    """BACKLOG "Start of the next PR": the Logs button wrapped to a row of its own
    under a long line (123px down at 390). The row is the name and the button, on
    one line that does not wrap; the when and model line sits under it."""
    css = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
    row = css[css.index("#task-history .entry-meta {") :].split("}")[0]
    assert "flex-wrap: nowrap" in row
    assert "margin-inline-start: auto" in css[css.index("#task-history .row-actions {") :].split("}")[0]
    js = unwrapped((ROOT / "frontend" / "js" / "chat-tasks.js").read_text(encoding="utf-8"))
    assert "row.append(name, taskLogButton(item));" in js and "li.append(row, when);" in js


def test_ocr_workspace_without_a_renderer_lists_the_file_and_links_to_packages():
    """The "m o" chord opened on a PDF with an empty rail (the switch had fallen
    back to Files, the rail waited for pages) and a notice with no way on."""
    lib = frontend_text("library.js")
    build = lib[lib.index("function ocrBuildPageRail(") :].split("\n}\n")[0]
    assert 'if (!rail.children.length) ocrRenderRail(image);' in build
    link = lib[lib.index("function ocrNoRendererLink(") :].split("\n}\n")[0]
    assert "Settings, Packages" in link and 'openSettingsModal("extras")' in link
    assert "ocrNoRendererLink();" in lib


def test_the_new_chat_page_paints_at_once_with_skeleton_starters():
    """The owner, 2026-10-12: the page "appears a second or two late and all at
    once". The card is no longer hidden while the starters load: the mark and the
    heading paint on the first frame and `#chat-suggest` holds four skeleton
    pieces in its own box (so nothing moves), which `loadChatSuggestions` clears.
    Measured by `scratchpad/ui-sweeps/chatemptypaint.js` (NEW=1 DELAY=1200):
    heading visible at 854 ms before, 15 ms after; heading shift 39px to 0."""
    chat = frontend_text("chat.js")
    render = chat[chat.index("function renderChatEmptyState(") :].split("\n}\n")[0]
    assert 'showSkeletons(suggest, 4, "span")' in render
    assert "loadChatSuggestions.pending" in render and "chatEmptySettle(empty)" in render
    css = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert ".chat-empty.chat-empty-waiting {\n  opacity: 0;" not in css, "the card must not wait unseen"
    assert ".chat-empty-waiting #chat-suggest > .skeleton" in css
    load = frontend_text("sheets-selects.js")
    load = load[load.index("async function loadChatSuggestions(") :].split("\n}\n")[0]
    assert "clearSkeletons(box)" in load and "loadChatSuggestions.pending = false" in load
    assert "clearSkeletons(suggest)" in chat[chat.index("function clearChatEmptyState(") :].split("\n}\n")[0]


def test_the_starters_width_is_the_panes_not_their_words():
    """Shrunk to its words, the card made four starters 215 to 296px wide by what they said, and their placeholders jumped."""
    css = (ROOT / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")
    assert "\n  width: 100%;" in css.split("\n.chat-empty {", 1)[1].split("}", 1)[0]
    room = re.search(r"\n\.chat-empty #chat-suggest \{[^}]*width: min\(100%, (\d+)rem\)", css)
    guess = re.search(r'"chat-suggest": \[\{ h: \d+, w: (\d+)', frontend_text("page-outline.js"))
    assert int(room[1]) * 16 == int(guess[1]), "the placeholders take the starters' own width"


def test_the_ocr_workspace_base_rules_load_with_the_library_bundle():
    """Boot CSS was at its cap: sixteen pure `.ocr-*` rules moved from
    07-whiteboard-misc.css to library-lazy.css (the workspace opens from the
    Library bundle). A class that a boot or later rule still names stays behind
    (a boot override would lose to a rule that loads after it); the computed
    styles of the workspace's 139 elements were identical at 1440, 1024 and
    390 (`scratchpad/ui-sweeps/samecss.js`)."""
    boot = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text(encoding="utf-8")
    # The rebuilt workspace (OCR brief, 2026-12-22) has one sheet of its own,
    # loaded with its scripts: no `.ocr-head` rule is left in either.
    lazy = (ROOT / "frontend" / "css" / "ocr-lazy.css").read_text(encoding="utf-8")
    library = (ROOT / "frontend" / "css" / "library-lazy.css").read_text(encoding="utf-8")
    assert "\n.ocr-head-right" in lazy
    assert not re.search(r"\n\.ocr-(?:head|panes|page|rail|text|region)\b(?!-popover)", boot + library)
