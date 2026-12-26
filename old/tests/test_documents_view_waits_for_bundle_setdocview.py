"""Source text: the fix is which script the view fetches and when, which only the file shows.

documents-view.js must not fetch documents.js on its own: the file lands before
documents-surface.js (which defines setDocView) when the warm-up loads the bundle one
file at a time, and documents.js calls setDocView at its top level (page error
"setDocView is not defined", documents.js:235). It waits for the whole library bundle."""
from pathlib import Path

from tests._app_js import lazy_modules_source

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_the_view_never_fetches_documents_js_alone():
    text = (JS / "documents-view.js").read_text(encoding="utf-8")
    assert 'lazyScript("/js/documents.js")' not in text
    assert 'ensureModule.when("library").then(() => lazyScript("/js/documents-ide.js"))' in text


def test_surface_precedes_documents_js_in_the_bundle():
    bundle = lazy_modules_source()
    assert bundle.index('"/js/documents-surface.js"') < bundle.index('"/js/documents.js",')
