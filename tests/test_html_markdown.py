"""A web page, a saved page and an exported note keep their shape as Markdown (`core/html_markdown.py`)."""

import gc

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
        ('<a href="https://x.y/a"><p>Card</p></a><span><p>two</p></span>', "[Card](https://x.y/a)\n\ntwo"),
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

    took = {}
    #: Everything the suite has built by now is set aside: the collector walked it all during the longer reading and not
    #: the shorter (CI, 2027-01-02: 2.6 s against 0.12; alone, 0.29 against 0.05). What the reading makes is still walked.
    gc.collect()
    gc.freeze()
    try:
        for depth in (10000, 40000):
            with cpu_time() as cpu:
                text = html_to_markdown(opening * depth + "words")
            assert "words" in text
            took[depth] = cpu.took
    finally:
        gc.unfreeze()
    #: Four times as deep is about four times the work, whatever the machine; read level by level it would be sixteen.
    #: From 10,000 up: 4,000 took 13 ms, too little to measure against on a busy machine.
    assert took[40000] < 10 * took[10000]


# Any table is written in proportion to its source.


@pytest.mark.parametrize("wide, short", [(2000, 2000), (30, 3000), (3000, 3)])
def test_a_wide_row_does_not_make_every_row_wide(wide, short):
    page = "<table><tr>" + "<td>w</td>" * wide + "</tr>" + "<tr><td>s</td></tr>" * short + "</table>"
    out = html_to_markdown(page)
    assert len(out) < 8 * len(page)
    assert (out.count("w"), out.count("s")) == (wide, short)


def test_an_absurd_list_number_is_not_repeated_down_the_page():
    page = f'<ol start="{"9" * 4000}">' + "<li>a<br>b</li>" * 500 + "</ol>"
    out = html_to_markdown(page)
    assert len(out) < 2 * len(page) and out.startswith("1. a")


# Optional end tags.


@pytest.mark.parametrize(
    "page, wanted",
    [
        ("<ul><li>a<li>b<li>c</ul>", "- a\n- b\n- c"),
        ("<ul><li>a<ul><li>b<li>c</ul><li>d</ul>", "- a\n  - b\n  - c\n- d"),
        ("<ol><li><p>a<li><p>b</ol>", "1. a\n2. b"),
        ("<table><tr><td>a<td>b<tr><td>c<td>d</table>", "| a | b |\n| --- | --- |\n| c | d |"),
        ("<table><thead><tr><th>a<th>b<tbody><tr><td>c<td>d</table>", "| a | b |\n| --- | --- |\n| c | d |"),
        ("<table><td>a<td>b</table>", "| a | b |\n| --- | --- |"),
        ("<table><tr><td>a<td><table><tr><td>b<td>c</table><tr><td>d<td>e</table>",
         "a\n\n| b | c |\n| --- | --- |\n\nd\n\ne"),
        ("<p>one<p>two<div>three</div>", "one\n\ntwo\n\nthree"),
        ("<p>lead<ul><li>x</ul>", "lead\n\n- x"),
        ("<dl><dt>t<dd>d<dt>u<dd>e</dl>", "t\n\nd\n\nu\n\ne"),
        ("<ul><li>a<ul></li><li>b</ul><li>c</ul>", "- a\n  - b\n- c"),
        ("<table><tr><td>a<td><table></td><tr><td>b<td>c</table><td>d</table>", "a\n\n| b | c |\n| --- | --- |\n\nd"),
        ("<ul><li><p>a<ul><li></p>b</ul></ul>", "- a\n  - b"),
        ("<html><head><title>t</title><body><p>kept", "kept"),
    ],
)
def test_an_end_tag_left_out_is_filled_in(page, wanted):
    assert html_to_markdown(page) == wanted + "\n"


def test_options_left_open_do_not_nest():
    from tessellate.core import html_markdown

    select = html_markdown.tree("<select><option>a<option>b</select>").children[0]
    assert [html_markdown.text_of(option) for option in select.children] == ["a", "b"]


@pytest.mark.parametrize("opening", ["<li>x", "<p><span>x", "<table><tr><td>x", "<dt>x", "<option>x", "<div>x</p>"])
def test_a_hundred_thousand_unclosed_tags_are_read_in_step(opening):
    from tests._clock import cpu_time

    with cpu_time() as cpu:
        text = html_to_markdown(opening * 100_000)
    assert text.count("x") == 100_000
    assert cpu.took < 20


def test_a_clip_measures_a_nested_page_once(monkeypatch):
    """Each element's whole text was read to weigh it, at every level: 500 KB of nested tags took 23 seconds."""
    from tessellate.core import html_markdown

    read = []
    whole = html_markdown.text_of
    monkeypatch.setattr(html_markdown, "text_of", lambda node: read.append(1) or whole(node))
    got = extract("<div>" * 2000 + "<p>Four words are here." + "<a href='/x'>x</a>" * 50, "https://example.com/")
    assert "Four words are here." in got["markdown"]
    assert len(read) < 200  # the nested pages of 2,000 made over 4,000 before


def test_a_dropped_part_with_tags_left_open_does_not_take_the_page_with_it():
    body = f"<p>Some words that are the whole of the article. {'More to read. ' * 60}</p>"
    page = f"<nav><ul><li>menu<li>more</ul></nav><ul><li class='advert'>buy<li>kept item</ul>{body}"
    got = extract(page, "https://example.com/")["markdown"]
    assert "whole of the article" in got and "kept item" in got
    assert "menu" not in got and "buy" not in got


# A link round blocks.


@pytest.mark.parametrize(
    "page, wanted",
    [
        ('<a href="https://e.example/a"><div>Card title</div></a>', "[Card title](https://e.example/a)"),
        ('<p><a href="https://e.example/a"><div>Card title</div></a></p>', "[Card title](https://e.example/a)"),
        ('<a href="https://e.example/a"><h2>Head</h2><p>One.</p><p>Two.</p></a>',
         "## [Head](https://e.example/a)\n\nOne.\n\nTwo."),
        ('<a href="https://e.example/a"><ul><li>x</li><li>y</li></ul></a>',
         "- x\n- y\n\n[https://e.example/a](https://e.example/a)"),
    ],
)
def test_a_link_round_a_block_keeps_its_address_once(page, wanted):
    assert html_to_markdown(page) == wanted + "\n"


# Cells.


@pytest.mark.parametrize(
    "cell, wanted",
    [
        ("<ul><li>x</li><li>y<ul><li>z</li></ul></li></ul>", "x; y; z"),
        ("<ol><li>x</li><li>y</li></ol>", "x; y"),
        ("<h3>Head</h3><p>text</p>", "Head text"),
        ("<blockquote><p>q</p></blockquote>", "q"),
        ('<ul><li><input type="checkbox" checked> a</li><li><input type="checkbox"> b</li></ul>', "[x] a; [ ] b"),
        ('<ul style="--en-todo:true;"><li style="--en-checked:true;">a</li></ul>', "[x] a"),
        ("- 5", "- 5"),
    ],
)
def test_a_cell_is_one_line_without_marks(cell, wanted):
    page = f"<table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>{cell}</td></tr></table>"
    assert html_to_markdown(page) == f"| A | B |\n| --- | --- |\n| 1 | {wanted} |\n"


def test_a_table_keeps_its_caption():
    page = "<table><caption>Sizes</caption><tr><td>A</td><td>B</td></tr></table>"
    assert html_to_markdown(page) == "Sizes\n\n| A | B |\n| --- | --- |\n"


# Addresses.


@pytest.mark.parametrize(
    "page",
    [
        '<a href="https://ok.example/a) [x](javascript:alert(1)">w</a>',
        '<a href="https://ok.example/a) [x](javascript:alert(1)"><div>w</div></a>',
        '<img src="https://ok.example/a) [x](javascript:alert(1)">',
        '<img src="https://ok.example/a" alt="a](javascript:alert(1)) [b">',
    ],
)
def test_an_address_cannot_open_a_second_link(page):
    for out in (html_to_markdown(page), extract(page, "https://example.com/")["markdown"]):
        assert "](javascript" not in out


def test_a_word_document_address_cannot_open_a_second_link():
    import xml.etree.ElementTree as ET

    from tessellate.core import docview

    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    node = ET.fromstring(f'<w:hyperlink xmlns:w="{w}" xmlns:r="{r}" r:id="1"><w:r><w:t>w</w:t></w:r></w:hyperlink>')
    out = docview._docx_hyperlink(node, {"1": "https://ok.example/a) [x](javascript:alert(1)"}, False)
    assert out.startswith("[w](https://ok.example/a%29") and "](javascript" not in out


def test_safe_address_leaves_nothing_that_ends_a_link():
    from tessellate.core.html_markdown import safe_address

    assert safe_address("https://e.example/a b\t(c)<d>\x00") == "https://e.example/a%20b%09%28c%29%3Cd%3E%00"
    assert safe_address("https://e.example/a?q=1&r=%20#s") == "https://e.example/a?q=1&r=%20#s"
