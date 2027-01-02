"""A note's details line is built in the state the fit measures in, so its first fit reads the frame's layout (L-general-508).

Measured (4x CPU, 202 notes, Cards at 1440 x 900, a 30-step wheel of 400 px, the agent's `efp.js` with the fit's
phases timed): 28 to 38 fits a wheel of 2 to 11 lines each, every line a new row that overflowed (none fitted as
drawn), 726 to 1,228 ms in all. The reads before the reset were free (0 to 1 ms: the layout was clean); the reset
(every tag shown, the "+N" counting them, `is-measuring`) then forced a layout of the rows the window had just built
before the measuring reads, 11 to 41 ms a fit. A line born in that state needs no reset: it is read on the frame's
own layout and written once. The same fit runs on every search paint (L-general-509). Source text, because these
are timings a unit test cannot assert.
"""

from tests._app_js import frontend_text

JS = frontend_text("note-cards.js")


def _fit() -> str:
    return JS.split("function fitNoteMetas(metas) {", 1)[1].split("\n}\n", 1)[0]


def test_a_line_is_born_measuring() -> None:
    born = JS.split("noteMetaFit.observe = ", 1)[1].split("\n};\n", 1)[0]
    assert 'meta.classList.add("is-measuring")' in born
    #: The chip's words are written in one place since 2026-12-27 (`noteMetaFit.say`): the number, and of what.
    said = JS.split("noteMetaFit.say = (more, fold) => {", 1)[1].split("\n};\n", 1)[0]
    assert "more.firstChild.textContent = `+${fold.length}`" in said
    assert "more.hidden = !folds.length" in born and "noteMetaFit.say(more, [...folds].reverse())" in born, "the reset state"
    assert 'more.style.visibility = "hidden"' in born, "the +N it is measured with is not seen before the fit"
    assert "ResizeObserver.prototype.observe.call(noteMetaFit, meta)" in born


def test_a_line_born_measuring_is_not_reset_before_the_reads() -> None:
    fit = _fit()
    reset = fit.split("for (const { meta, more, folds } of lines) {", 1)[1].split("}\n", 1)[0]
    assert "if (born.has(meta)) continue;" in reset
    assert 'more.style.visibility = ""' in fit, "the +N is seen once it is fitted"


def test_a_born_line_that_fits_is_judged_without_its_more_chip() -> None:
    fit = _fit()
    assert "meta.scrollWidth - (more.hidden ? 0 : span(more)) > meta.clientWidth" in fit


def test_a_line_still_measuring_is_fitted_again_when_shown() -> None:
    observer = JS.split("const noteMetaFit = new ResizeObserver(", 1)[1].split("});", 1)[0]
    assert 'noteMetaFitWidth.get(target) === width && !target.classList.contains("is-measuring")' in observer


def test_phone_line_is_not_born_measuring() -> None:
    """A phone's line wraps rather than folds (L-ui-modernisation-439): born measuring, it folded tags at 390 that
    the wrapped line shows (79 of 80 rows folded against 0 on the base, measured 2026-12-12). Since L-general-6362 it
    is born folded, its branch apart from the measuring one."""
    body = JS.split("noteMetaFit.observe = ", 1)[1].split("\n};\n", 1)[0]
    assert 'const phone = matchMedia("(max-width: 599.98px)").matches;' in body
    phone, wide = body.split("if (phone) ", 1)[1].split("\n    else {", 1)
    assert "el.hidden = true" in phone and "is-measuring" not in phone
    assert 'meta.classList.add("is-measuring")' in wide
