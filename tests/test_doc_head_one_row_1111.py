"""The Documents sidebar's Recent head holds one row at 220 to 320px (the owner, 2026-11-11:
"these elements have wrapped to a new row"). Measured at 260 before: head 58 px tall, 97 px at 220.
The tools no longer wrap; narrow sidebars fold help, template and diagram into the head's own kebab,
then shed the New word. (2026-12-22: the word was shed first, at the default 260 too, where it fits beside
the kebab, so the one primary button was a bare plus for everybody.) The pixel numbers are checked by driving the app; these pin the parts."""
from pathlib import Path
from tests._app_js import documents_text, index_html_text

ROOT = Path(__file__).resolve().parent.parent
LAZY = (ROOT / "frontend/css/library-lazy.css").read_text()
DOCK = (ROOT / "frontend/css/04-chat-dock-appearance.css").read_text()
DOCS_JS = documents_text()  # the code moved into the documents pieces (L-documents-117)
HTML = index_html_text()


def test_the_head_and_its_tools_do_not_wrap():
    head = LAZY.split("#doc-sidebar-list > .sidebar-head {", 2)[2].split("}", 1)[0]
    assert "flex-wrap: nowrap" in head
    tools = LAZY.split("#doc-sidebar-list > .sidebar-head > .row {", 2)[2].split("}", 1)[0]
    # The tools may wrap inside the column at large text (7dedec104c: beside the heading its ⋯ stood 20px past
    # it); at normal text they never need to, because the icons fold before the four stop fitting.
    assert "flex: 0 1 auto" in tools and "at large text it wraps inside the column" in tools


def test_the_tools_group_is_marked_in_the_markup():
    assert 'class="row doc-head-tools"' in HTML


def test_a_narrow_sidebar_folds_the_icons_into_a_kebab_then_sheds_the_word():
    assert "container: doc-sidebar / inline-size" in DOCK
    fold = DOCK.split("@container doc-sidebar (max-width: 18.25rem)", 1)[1].split("\n}\n", 1)[0]
    shed = LAZY.split("@container doc-sidebar (width < 14rem)", 1)[1].split("\n}\n", 1)[0]
    assert ".toolbar-word" in shed and ".toolbar-word" not in fold
    assert "#doc-new-template" in fold and "#doc-new-diagram" in fold
    # The kebab's own two rules moved to library-lazy.css (L-ui-modernisation-51), the fold in range syntax.
    lazy_fold = LAZY.split("@container doc-sidebar (width <= 18.25rem)", 1)[1].split("\n}\n", 1)[0]
    assert ".doc-sidebar .doc-head-more" in lazy_fold
    assert ".doc-sidebar .doc-head-more {\n  display: none;" in LAZY


def test_the_kebab_presses_the_real_buttons_and_is_built_in_js():
    body = DOCS_JS.split("function docTypeMount()", 1)[1].split("\n}\n", 1)[0]
    for target in ("graph-help-toggle", "#doc-new-template", "#doc-new-diagram"):
        assert target in body
    assert "kebabMenu(" in body
    assert "doc-head-more" not in HTML  # the boot document is element-capped


def test_the_help_says_where_the_buttons_went():
    # The "?" is a short card now; the sentence is in its Guide topic.
    assert "sit in the More menu (three dots) beside New" in (ROOT / "src/tessellate/ai/help_topics_pages.py").read_text(encoding="utf-8")


def test_the_outline_heads_help_ends_the_row_and_is_not_clipped_at_the_top():
    rule = DOCK.split("#doc-sidebar-outline > .sidebar-head {", 1)[1].split("}", 1)[0]
    assert "padding-right: 0" in rule
    assert "margin-top: var(--ring-room)" in rule
