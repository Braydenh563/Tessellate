"""INBOX 904 B15, as moved by the owner 2026-12-06 (L-ui-modernisation-294): decision 24 wins,
so About's heading is the app's one name, "Tessellate", like the window title; "Tessellate
Notes" and "Tessellate for short" are gone. The old name stays in the lead paragraph."""

from tests._app_js import index_html_text

HTML = index_html_text()


def test_about_names_the_app_tessellate():
    about = HTML[HTML.index('id="settings-about"'):].split("</section>", 1)[0]
    assert "<h3>Tessellate</h3>" in about
    assert "Tessellate Notes" not in about and "for short" not in about
    assert "Formerly MemoryMap AI." in about
