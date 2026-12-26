"""Source text: frame times are a browser trace (mapperf.js, 250 topics at 4x); this pins what each frame no longer does.

L-whiteboard-144: a pan or zoom frame reads no layout (the canvas size is
kept until the canvas is resized), and label grammar asks wait for the board
to rest, so no answer repaints labels inside a zoom."""

from __future__ import annotations

from tests._app_js import frontend_text

VIEW = frontend_text("whiteboard-view.js")
STAMPS = frontend_text("whiteboard-map-more.js")


def _fn(src: str, head: str) -> str:
    start = src.index(head)
    depth = 0
    for i in range(src.index("{", start), len(src)):
        depth += src[i] == "{"
        depth -= src[i] == "}"
        if depth == 0:
            return src[start : i + 1]
    raise AssertionError(head)


def _code(body: str) -> str:
    return "\n".join(line for line in body.splitlines() if not line.strip().startswith("//"))


def test_a_zoom_frame_takes_the_kept_canvas_size():
    frame = _code(_fn(VIEW, "function wbZoomFrameWork("))
    assert "clientWidth" not in frame and "clientHeight" not in frame
    assert "wbZoomFrameWork.size(container)" in frame
    # Still before anything the frame writes (INBOX 431).
    assert frame.index("wbZoomFrameWork.size(container)") < frame.index("wbSyncGridToTransform(t);")


def test_the_kept_size_follows_a_resize_and_is_never_kept_hidden():
    keep = VIEW[VIEW.index("wbZoomFrameWork.size = (container) => {") :][:1400]
    assert "kept.el === container" in keep
    # A hidden board measures 0: that is read again, not kept.
    assert "if (!width || !height || typeof ResizeObserver === \"undefined\") return { width, height };" in keep
    # The shared size observer (prefs.js), not one of the board's own.
    assert "new ResizeObserver(" not in keep and "observeSize(container, wbZoomFrameWork.sizeJob);" in keep
    watch = keep[keep.index("wbZoomFrameWork.sizeJob ||= {") :]
    # The observer's first report (on `observe`) must not drop what was kept: it reads the size where layout is clean.
    assert "now.width = now.el.clientWidth;" in watch and "now.height = now.el.clientHeight;" in watch
    assert "if (!now.width || !now.height) wbZoomFrameWork.kept = null;" in watch


def test_label_grammar_asks_wait_while_the_board_moves():
    run = _code(_fn(STAMPS, "async function wbGrammarRun("))
    assert "if (wbGrammar.moving()) return wbGrammarSoon();" in run
    # Mid-pass too: the labels not yet asked go back on the queue.
    loop = run[run.index("for (const text of texts) {") :]
    assert loop.index("if (wbGrammar.moving())") < loop.index("await docGrammarAsk(")
    assert "wbGrammar.queue.add(" in loop[: loop.index("await docGrammarAsk(")]
    assert 'classList.contains("wb-moving")' in STAMPS[STAMPS.index("wbGrammar.moving = ") :][:200]
