// doc-view.js: a document's own zoom and page width, and giving back the full screen (L-documents-245, 258).
// Classic script, loaded right after documents-focus.js, whose text sizes, typography and full-screen state it uses
// at call time; one closure, and what other files call is the `Object.assign` at the foot.
(() => {
  function docZoomStep(current, delta) {
    const at = docFocusKit.textSizes.indexOf(current);
    const next = Math.min(docFocusKit.textSizes.length - 1, Math.max(0, (at < 0 ? 1 : at) + delta));
    return docFocusKit.textSizes[next];
  }

  //: **Zoom and column width are kept per document** (L-documents-245): `doc-view-by-doc` maps a
  //: document id to its size and page width; a document with no entry follows the last size set.
  const DOC_VIEW_KEY = "doc-view-by-doc";
  let docViewId = null;

  function docViewMap() {
    try {
      const map = JSON.parse(prefs.get(DOC_VIEW_KEY, "{}") || "{}");
      return map && typeof map === "object" && !Array.isArray(map) ? map : {};
    } catch {
      return {};
    }
  }

  function docViewSave(patch) {
    if (!docViewId) return;
    const map = docViewMap();
    const next = { ...(map[docViewId] || {}), ...patch };
    for (const key of Object.keys(next)) if (next[key] == null) delete next[key];
    delete map[docViewId];
    if (Object.keys(next).length) map[docViewId] = next;
    //: Newest last; the oldest fall off at 200 so the pref cannot grow without bound.
    const ids = Object.keys(map);
    for (const id of ids.slice(0, Math.max(0, ids.length - 200))) delete map[id];
    try {
      prefs.set(DOC_VIEW_KEY, JSON.stringify(map));
    } catch {
      // A private window can refuse storage; the view still applies for now.
    }
  }

  function applyDocMeasure(px) {
    const tab = $("tab-documents");
    if (!tab) return;
    if (px) tab.style.setProperty("--doc-measure", `calc(${px}px - 2 * var(--doc-gutter))`);
    else tab.style.removeProperty("--doc-measure");
  }

  function docShowView(id) {
    docViewId = id || null;
    const view = (id && docViewMap()[id]) || {};
    const now = docFocusKit.typographyNow();
    const size = docFocusKit.textSizes.includes(view.size) ? view.size : (prefs.get("doc-text-size", null) || "medium");
    docFocusKit.setTypography(docFocusKit.textSizes.includes(size) ? size : "medium", now.spacing);
    applyDocMeasure(Number(view.measure) > 0 ? Number(view.measure) : 0);
    docApplyPageView();
  }

  //: **Page view** (L-documents-315): the text column takes the print dialog's paper (size, orientation, margins: the same
  //: `printPages.read`) and a line is drawn where each page ends. The lines are a CSS gradient on the text, so typing
  //: recomputes nothing and no observer wakes; this only sets two lengths, once, when the view or the setup changes.
  //: Kept per document with the zoom and the width. A code file has no pages.
  const docPageSheet = new CSSStyleSheet();
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, docPageSheet];

  function docApplyPageView() {
    const tab = $("tab-documents");
    if (!tab) return;
    const on = Boolean(docViewMap()[docViewId]?.page) && !docIsCodeFile();
    tab.classList.toggle("doc-page-view", on);
    const row = $("doc-page-view-menu");
    if (row) {
      row.setAttribute("aria-pressed", String(on));
      $("doc-page-view-label").textContent = on ? "Leave page view" : "Page view";
    }
    docPageSheet.replaceSync("");
    if (!on) {
      const kept = Number(docViewMap()[docViewId]?.measure);
      if (kept > 0) applyDocMeasure(kept);
      else tab.style.removeProperty("--doc-measure");
      return;
    }
    const sheet = printPages.sheetOf(printPages.read());
    tab.style.setProperty("--doc-measure", `${(sheet.width - sheet.left - sheet.right).toFixed(1)}mm`);
    //: A constructed sheet, as the print rule is (the CSP refuses a style element), so the height is a length in the rule and not a new token.
    const page = `${(sheet.height - sheet.top - sheet.bottom).toFixed(1)}mm`;
    docPageSheet.replaceSync(`#tab-documents.doc-page-view .doc-editor .cm-editor:not(.doc-content-code) .cm-content, #tab-documents.doc-page-view #doc-preview { background-image: repeating-linear-gradient(to bottom, transparent 0, transparent calc(${page} - 1px), var(--accent) calc(${page} - 1px), var(--accent) ${page}); }`);
  }

  function docTogglePageView() {
    docViewSave({ page: docViewMap()[docViewId]?.page ? null : true });
    docApplyPageView();
  }

  function docSetSize(size) {
    try {
      prefs.set("doc-text-size", size);
    } catch {
      // see docViewSave
    }
    docViewSave({ size });
    docFocusKit.setTypography(size, docFocusKit.typographyNow().spacing);
  }

  //: Gives back the full screen the editor's own button took, in the browser or the desktop window.
  //: Called when the mode is left and when the Documents tab is hidden (L-documents-258: leaving the
  //: tab with full screen on left the whole app full screen).
  function docFocusReleaseFullscreen() {
    const kit = docFocusKit;
    if (kit.ownsFullscreen() && kit.desktopFs().full) {
      kit.desktopFsToggle().then(kit.syncFullscreen);
    } else if (kit.ownsFullscreen() && document.fullscreenElement) {
      document.exitFullscreen?.().catch(() => {});
    }
    kit.ownsFullscreen(false);
  }

  {
    //: Ctrl and + / - / 0 over a prose document do the same per document (0 is back to medium);
    //: the browser's own page zoom keeps working outside the editor.
    $("tab-documents")?.addEventListener("keydown", (event) => {
      if (!(event.ctrlKey || event.metaKey) || event.altKey || docIsCodeFile()) return;
      if (!event.target.closest?.(".doc-source-wrap, #doc-preview")) return;
      const step = { "=": 1, "+": 1, "-": -1, "_": -1 }[event.key];
      if (step === undefined && event.key !== "0") return;
      event.preventDefault();
      const now = docFocusKit.typographyNow();
      const size = event.key === "0" ? "medium" : docZoomStep(now.size, step);
      if (size !== now.size) docSetSize(size);
    });

    //: The column's two edges drag its width (centred, so both move together); a double click on
    //: an edge puts the default back. No extra element: the edge is found from the page box.
    const EDGE = 6;
    const pageBox = () => $("tab-documents")?.querySelector(".doc-editor .cm-editor:not(.doc-content-code), #doc-preview");
    const edgeAt = (event) => {
      const el = event.target.closest?.(".cm-editor, #doc-preview");
      const box = el && pageBox();
      if (!box || el !== box || docIsCodeFile() || $("tab-documents").classList.contains("doc-wide") || $("tab-documents").classList.contains("doc-page-view")) return null;
      //: The blended design keeps its words to the left, so one edge drags there and the other stands.
      const r = window.blendPage?.() || box.getBoundingClientRect();
      if (!r.width) return null;
      return (!r.stands && Math.abs(event.clientX - r.left) <= EDGE) || Math.abs(event.clientX - r.right) <= EDGE ? r : null;
    };
    const tabEl = $("tab-documents");
    tabEl?.addEventListener("pointermove", (event) => {
      if (event.buttons) return;
      tabEl.classList.toggle("doc-measure-edge", !!edgeAt(event));
    });
    tabEl?.addEventListener("dblclick", (event) => {
      if (!edgeAt(event)) return;
      applyDocMeasure(0);
      docViewSave({ measure: null });
    });
    tabEl?.addEventListener("pointerdown", (event) => {
      const r = event.button === 0 && edgeAt(event);
      if (!r) return;
      event.preventDefault();
      const centre = (r.left + r.right) / 2;
      const host = tabEl.getBoundingClientRect();
      let width = 0;
      const move = (e) => {
        width = Math.round(Math.min(host.width - 24, Math.max(360, r.stands ? e.clientX - r.left : 2 * Math.abs(e.clientX - centre))));
        applyDocMeasure(width);
      };
      const up = () => {
        window.removeEventListener("pointermove", move);
        window.removeEventListener("pointerup", up);
        window.removeEventListener("pointercancel", up);
        if (width) docViewSave({ measure: width });
      };
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
      window.addEventListener("pointercancel", up);
    });
    document.addEventListener("doc-shown", (event) => docShowView(event.detail?.id));
  }

  //: One name for the other files (the shared scope's names are capped): `docViewSize.set`, `.zoomStep`, `.release`.
  $("doc-page-view-menu")?.addEventListener("click", docTogglePageView);
  window.docViewSize = { applyPage: docApplyPageView, set: docSetSize, zoomStep: docZoomStep, release: docFocusReleaseFullscreen };
})();
