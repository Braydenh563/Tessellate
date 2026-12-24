"""Each way an SVG can run script or call out is dropped on its own (L-whiteboard-202).

`test_wb_svg_202.py` feeds one document with every vector at once; a vector that slips through
is hidden there by the others still being gone. Here each is a document of its own, so the
failing line names the vector.
"""

from __future__ import annotations

import re

import pytest

from tessellate.core import svg_clean

NS = 'xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"'


def _doc(inner: str, root_attrs: str = "") -> bytes:
    return f'<svg {NS} width="10" height="10" {root_attrs}>{inner}<rect width="4" height="4"/></svg>'.encode()


VECTORS = {
    "script element": _doc("<script>alert(1)</script>"),
    "script in cdata": _doc("<script><![CDATA[alert(1)]]></script>"),
    "script with the svg prefix": (
        '<svg:svg xmlns:svg="http://www.w3.org/2000/svg" width="1" height="1"><svg:script>alert(1)</svg:script></svg:svg>'.encode()
    ),
    "foreignObject": _doc("<foreignObject width='5' height='5'><div xmlns='http://www.w3.org/1999/xhtml'>x</div></foreignObject>"),
    "iframe": _doc("<iframe xmlns='http://www.w3.org/1999/xhtml' src='https://example.com'/>"),
    "onload on the root": _doc("", 'onload="alert(1)"'),
    "onclick": _doc('<rect width="3" height="3" onclick="alert(1)"/>'),
    "onmouseover in capitals": _doc('<rect width="3" height="3" ONMOUSEOVER="alert(1)"/>'),
    "onbegin on an animation": _doc('<animate attributeName="x" to="1" onbegin="alert(1)"/>'),
    "javascript href": _doc('<a href="javascript:alert(1)"><rect width="3" height="3"/></a>'),
    "javascript xlink href": _doc('<a xlink:href="javascript:alert(1)"><rect width="3" height="3"/></a>'),
    "javascript href after whitespace": _doc('<a href="  java\tscript:alert(1)"><rect width="3" height="3"/></a>'),
    "external image href": _doc('<image href="https://example.com/p.png" width="1" height="1"/>'),
    "protocol-relative image href": _doc('<image href="//example.com/p.png" width="1" height="1"/>'),
    "external use href": _doc('<use href="https://example.com/a.svg#x"/>'),
    "external link": _doc('<a href="https://example.com"><rect width="3" height="3"/></a>'),
    "svg data uri": _doc('<image href="data:image/svg+xml;base64,PHN2Zy8+" width="1" height="1"/>'),
    "style url to the web": _doc("<style>rect{fill:url(https://example.com/x)}</style>"),
    "style import": _doc("<style>@import url(https://example.com/a.css);</style>"),
    "style attribute url": _doc('<rect width="3" height="3" style="fill:url(https://example.com/x)"/>'),
    "style expression": _doc('<rect width="3" height="3" style="width:expression(alert(1))"/>'),
    "feImage": _doc('<filter id="f"><feImage href="https://example.com/p.png"/></filter>'),
    "animation set": _doc('<set attributeName="href" to="javascript:alert(1)"/>'),
}


def _kept(raw: bytes) -> str:
    try:
        return svg_clean.clean_svg(raw)[0].decode()
    except svg_clean.SvgRefused:
        return ""  # refused outright is safe: the caller places a PNG


@pytest.mark.parametrize("name", sorted(VECTORS))
def test_a_vector_does_not_survive_cleaning(name: str) -> None:
    kept = _kept(VECTORS[name])
    low = kept.lower()
    assert "alert" not in low
    assert "example.com" not in low
    assert "script" not in re.sub(r"[\s\"']", "", low).replace("scriptions", "")
    assert "foreignobject" not in low and "<iframe" not in low
    assert not re.search(r"\son\w+\s*=", low)
    assert "javascript:" not in re.sub(r"\s", "", low)
    assert "<animate" not in low and "<set" not in low
    assert "data:image/svg" not in low
    assert "expression(" not in low and "@import" not in low
