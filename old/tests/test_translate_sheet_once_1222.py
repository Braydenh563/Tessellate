"""Source text: the sheet is page JS over a package that is not installed here.

Audit b3: "Translate this" said it needed the translator twice, in the sheet's sub line and in the
package notice under it."""
from tests._app_js import with_pieces


def test_the_missing_translator_is_said_once():
    src = with_pieces("translate.js")
    assert "status?.hint" not in src
    assert 'sub: status && !status.installed ? "" : "Translating needs the offline translator."' in src
