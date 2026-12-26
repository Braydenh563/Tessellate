"""A web page, a saved page and an exported note keep their shape as Markdown (`core/html_markdown.py`)."""

import pytest

from tessellate.core.docview import html_to_markdown
from tessellate.core.webclip import extract
from tessellate.entry.app_import import _enml


@pytest.mark.parametrize(
    "page, wanted",
    [
        ("<table><tr><th>A</th><th>B</th></tr><tr><td>1|2</td><td><b>x</b><br>y</td></tr></table>",
         "| A | B |\n| --- | --- |\n| 1\\|2 | **x** y |"),
        ("<table><tr><td>A</td><td>B</td></tr><tr><td>1</td></tr></table>", "| A | B |\n| --- | --- |\n| 1 |  |"),
        ("<table><tr><td><h2>Side</h2></td><td><p>One.</p><p>Two.</p></td></tr></table>", "## Side\n\nOne.\n\nTwo."),
        ("<ul><li>a<ul><li>b<ol><li>c</li></ol></li></ul></li><li>d</li></ul>", "- a\n  - b\n    1. c\n- d"),
        ("<ul><li>a</li><ul><li>b</li></ul></ul>", "- a\n  - b"),
        ('<ol start="3"><li>a</li><li><p>b</p><p>more</p></li></ol>', "3. a\n4. b\n\n   more"),
        ('<pre><code class="language-py">x = 1\n  y</code></pre>', "```py\nx = 1\n  y\n```"),
        ("<pre>a<br>  b\n```</pre>", "````\na\n  b\n```\n````"),
        ("<blockquote><p>q</p><p>r</p></blockquote>", "> q\n>\n> r"),
        ("<p>a<b> x </b>b <s>c</s> <mark>d</mark> H<sub>2</sub>O</p>", "a **x** b ~~c~~ ==d== H<sub>2</sub>O"),
        ('<b style="font-weight:normal"><p>one</p><p>two</p></b>', "one\n\ntwo"),
        ('<ul><li><input type="checkbox" checked> a</li><li><input type="checkbox"> b</li></ul>', "- [x] a\n- [ ] b"),
        ("<hr><p>a</p><hr><p>b</p>", "a\n\n---\n\nb"),
        ('<a href="https://x.y/a"><p>Card</p></a><span><p>two</p></span>', "Card\n\ntwo"),
        ("<p>open<p>next</div></p>last", "open\n\nnext\n\nlast"),
        ("<code>a`b</code>", "`` a`b ``"),
    ],
)
def test_a_page_keeps_its_shape(page, wanted):
    assert html_to_markdown(page) == wanted + "\n"


def test_a_clipped_page_is_written_the_same_way():
    page = "<article><p>Some words to read here.</p><ul><li>a<ul><li>b</li></ul></li></ul><table><tr><td>A</td><td>B</td></tr></table></article>"
    assert extract(page, "https://example.com/")["markdown"].endswith("- a\n  - b\n\n| A | B |\n| --- | --- |")


def test_an_evernote_checklist_is_a_list_of_tasks():
    old = '<en-note><div><en-todo checked="true"/>Gloves</div><div><en-todo/>Lime</div><div>After</div></en-note>'
    new = '<en-note><ul style="--en-todo:true;"><li style="--en-checked:true;"><div>Gloves</div></li><li style="--en-checked:false;"><div>Lime</div></li></ul></en-note>'
    assert _enml(old) == "- [x] Gloves\n- [ ] Lime\n\nAfter"
    assert _enml(new) == "- [x] Gloves\n- [ ] Lime"


@pytest.mark.parametrize("opening", ["<div>", "<b>", "<ul><li>", "<blockquote>", "<table><tr><td>", "<a href=x>"])
def test_a_page_nested_without_end_is_read_and_quickly(opening):
    from tests._clock import cpu_time

    with cpu_time() as cpu:
        text = html_to_markdown(opening * 20000 + "words")
    assert "words" in text
    assert cpu.took < 2
