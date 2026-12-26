"""L-world-class-40: the first document open finds the Library's files and the editor in the HTTP cache."""

from tests._app_js import frontend_text


def _tail():
    # The one file that holds it: the joined library.js goes on into files that load scripts for their own reasons.
    js = frontend_text("library-contents-more.js")
    return js[js.index("//: **The first document open's bytes come before the open**") :]


def test_the_librarys_first_arrival_fetches_the_rest_of_the_bundle_and_the_editor_in_idle():
    tail = _tail()
    assert "lazyBundleRuns(LAZY_MODULES.library)" in tail  # one url, the one ensureModule asks for (L-general-143)
    assert '"/vendor/codemirror/codemirror.min.js"' in tail
    # The low-priority fetch is `lazyFiles.fetchWarm` now (f8504e2c, L-whiteboard-145: one shared fetch a script can wait on).
    assert "lazyFiles.fetchWarm" in tail and 'fetch(file, { priority: "low" })' in frontend_text("lazy-entries.js")
    assert "requestIdleCallback" in tail
    assert "lazyScript" not in tail.split("if (!navigator", 1)[1]  # the fetch itself runs nothing


def test_the_editor_is_evaluated_in_a_later_idle_slot_once_the_bundle_is_in():
    # Why this test was added: the first step only filled the cache; the evaluation (documents.js, then the
    # editor's 80 ms) still landed on the click, so the second step runs it in idle, after the bytes.
    tail = _tail()
    assert tail.index("lazyFiles.fetchWarm") < tail.index('ensureModule("library")') < tail.index("warmDocumentEngine()")
    assert "Promise.all" in tail  # after every fetch has settled, so evaluation never competes with the network


def test_it_keeps_the_paced_warms_gate():
    tail = _tail()
    assert "!navigator.connection?.saveData" in tail and "hardwareConcurrency" in tail and ">= 4" in tail


def test_the_fetched_editor_path_is_the_one_the_documents_file_loads():
    # The path moved to LAZY_MODULES.docEngine (offline-keep.js reads it there too); same claim, both ends.
    assert "const DOC_CM_BUNDLE = LAZY_MODULES.docEngine[0];" in frontend_text("documents.js")
    path = "/vendor/codemirror/codemirror.min.js"
    assert f'LAZY_MODULES.docEngine = ["{path}"];' in frontend_text("lazy-entries.js")
    assert f'preload("{path}");' in frontend_text("documents-warm.js")


def test_the_view_is_mounted_empty_in_idle_after_the_editor_has_loaded():
    # The click then pays the state swap and the render, not the 150 ms view mount.
    tail = _tail()
    assert tail.index("warmDocumentEngine()") < tail.index("loadCodeMirror()") < tail.index("ensureDocEditor()")
    # The phone and data-saving guard of the warm is the guard of the mount too: carried by the warm's return value,
    # since `docWarmed` is local to documents-cm-load.js (CI E2E on 392de364f: "docWarmed is not defined").
    #: One idle slot per step now (L-documents-239); the warm's return value still gates the rest.
    assert "if (!(await idle(() => window.warmDocumentEngine()))) return done();" in tail
    assert "docWarmed" not in tail


def test_the_file_type_table_is_fetched_in_the_warm():
    # loadDocuments awaits the table before it asks for the list, so a cold table was a serial fetch in the click.
    tail = _tail()
    assert tail.index("ensureDocEditor()") < tail.index("loadDocTypeTable()")


def test_a_tab_visit_runs_the_prose_pass_only_when_the_type_table_has_just_landed():
    # With the table already in hand, openDocument's renderDocTools runs the pass, so the visit ran it twice.
    js = frontend_text("documents.js")
    body = js[js.index("async function loadDocFileTypes()") :][:900]
    assert "const had = docFileTypes.length > 0;" in body
    assert body.index("const had") < body.index("await loadDocTypeTable()")
    assert "syncDocFileType({ prose: !had });" in body


def test_the_panels_after_first_paint_are_separate_tasks():
    # The six panels in one task were a 180 ms frame between the text and the next key.
    js = frontend_text("documents.js")
    helper = js[js.index("function docAfterFirstPaint(seq, ...paints)") :][:400]
    assert "paints.shift()" in helper and "requestAnimationFrame(() =>" in helper and "step();" in helper
    opener = js[js.index("docAfterFirstPaint(seq, () => {") :][:400]
    assert opener.count("}, () => {") >= 3


def test_the_prose_rerun_after_the_word_list_is_a_frame_after_the_set():
    # The 93,000-word set and the re-run in one task were a 267 ms frame after a document's first paint.
    js = frontend_text("documents.js")
    later = js[js.index("function docWordlistReadyNow(words)") :][:1500]
    assert "docWordlist = words;" in later
    assert later.index("afterFrames(() => setTimeout(() => {") < later.index("renderDocProse();")


def test_the_word_list_set_is_built_in_slices():
    # The 93,000 words in one task were up to 178 ms of the frame after first paint under load.
    # The slicing lives in documents-spell.js (`docSpellWordsSliced`; documents-instruments.js is at its size cap).
    js = frontend_text("documents.js")
    loader = js[js.index("function docLoadWordlist()") :][:4000]
    assert "docSpellWordsSliced(text, words, () => docWordlistReadyNow(words))" in loader
    assert 'text.split("\\n")' not in loader
    spell = frontend_text("documents-spell.js")
    sliced = spell[spell.index("function docSpellWordsSliced(") :][:900]
    assert "performance.now() + 8" in sliced and "setTimeout(slice)" in sliced
    assert sliced.index("setTimeout(slice)") < sliced.index("done();")
