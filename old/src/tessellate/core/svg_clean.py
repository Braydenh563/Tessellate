"""Clean an SVG so it can only ever be a picture (L-whiteboard-202).

An SVG is markup, and `/media/` serves from the app's own origin, so a raw one is script running with the
notebook's cookies. The owner's rule (2026-12-20): a board places an SVG **cleaned by default** (it stays sharp),
falls back to a PNG when cleaning fails, and an optional prompt lets the owner trust one and keep the original,
which is still only ever shown as an image and served with a sandbox CSP (`routes_files.get_media`).

The cleaner is an allowlist, not a denylist: an element or attribute not named here is dropped, so a tag nobody
thought of cannot run. It parses with `defusedxml` (entity declarations and external entities refused), drops
every script, `foreignObject`, animation and event handler, keeps a link only when it points inside the file
(`#id`) or is an inline raster picture, and keeps a style rule only when it reaches nothing outside the file.
What it dropped is returned as short words, so the person can be told ("scripts, outside links").

Raises `SvgRefused` for what it will not try to clean (not well-formed, not an SVG, too many elements); the
caller then places a PNG drawn from the file in the browser, which runs no script.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET  # noqa: S405  (serialising only; parsing goes through defusedxml)

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
#: A picture is not a document: past this many elements the file is drawn, not cleaned.
MAX_ELEMENTS = 20_000

_SHAPES = {
    "svg", "g", "defs", "symbol", "use", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon",
    "text", "tspan", "textPath", "title", "desc", "linearGradient", "radialGradient", "stop", "pattern",
    "clipPath", "mask", "marker", "image", "style", "filter", "switch",
}
_FILTER = {
    "feBlend", "feColorMatrix", "feComponentTransfer", "feComposite", "feConvolveMatrix", "feDiffuseLighting",
    "feDisplacementMap", "feDropShadow", "feFlood", "feGaussianBlur", "feMerge", "feMergeNode", "feMorphology",
    "feOffset", "feSpecularLighting", "feTile", "feTurbulence", "feFuncR", "feFuncG", "feFuncB", "feFuncA",
    "feDistantLight", "fePointLight", "feSpotLight",
}
ALLOWED = _SHAPES | _FILTER
#: Dropped with what is inside them, and named when they were there.
_REASON = {
    "script": "scripts", "foreignObject": "embedded web content", "iframe": "embedded web content",
    "object": "embedded web content", "embed": "embedded web content", "animate": "animation", "set": "animation",
    "animateMotion": "animation", "animateTransform": "animation", "animateColor": "animation",
    "feImage": "outside links", "audio": "embedded web content", "video": "embedded web content",
}
_ATTR_NAME = re.compile(r"^[A-Za-z_][-\w.]*$")
_PICTURE_URI = re.compile(r"^data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/=\s]+$")
_OUTSIDE = re.compile(r"url\(\s*(?![\"']?#)|@import|image-set|image\(|\\|/\*|expression\s*\(|javascript:|behavior\s*:|-moz-binding", re.I)


class SvgRefused(ValueError):
    """The file is not something this will try to clean: the caller draws it to a PNG instead."""


def _local(tag: str) -> tuple[str, str]:
    if tag.startswith("{"):
        ns, _, name = tag[1:].partition("}")
        return ns, name
    return "", tag


def _link_ok(value: str, tag: str) -> bool:
    value = value.strip()
    if value.startswith("#"):
        return True
    return tag == "image" and bool(_PICTURE_URI.match(value))


def _clean_attrs(element: ET.Element, name: str, removed: set[str]) -> None:
    for key in list(element.attrib):
        value = element.attrib[key]
        ns, local = _local(key)
        if ns not in ("", XLINK_NS, "http://www.w3.org/XML/1998/namespace"):
            del element.attrib[key]  # an editor's own markup (inkscape:, sodipodi:): harmless, not said
        elif not _ATTR_NAME.match(local):
            del element.attrib[key]
        elif local.lower().startswith("on"):
            del element.attrib[key]
            removed.add("event handlers")
        elif local == "href":
            if not _link_ok(value, name):
                del element.attrib[key]
                removed.add("outside links")
        elif local == "style" or local in ("fill", "stroke", "filter", "clip-path", "mask", "marker-start", "marker-mid", "marker-end", "cursor"):
            if _OUTSIDE.search(value):
                del element.attrib[key]
                removed.add("outside links")
        elif re.search(r"javascript:|data:text|vbscript:", value, re.I):
            del element.attrib[key]
            removed.add("scripts")


def _clean(element: ET.Element, removed: set[str], count: list[int]) -> None:
    for child in list(element):
        count[0] += 1
        if count[0] > MAX_ELEMENTS:
            raise SvgRefused("That SVG has too many parts to clean.")
        ns, name = _local(child.tag) if isinstance(child.tag, str) else ("", "")
        if not isinstance(child.tag, str):
            element.remove(child)  # a comment or processing instruction
            continue
        if ns != SVG_NS:
            element.remove(child)
            continue
        if name in _REASON:
            removed.add(_REASON[name])
            element.remove(child)
            continue
        if name == "a":
            #: A link is not a picture: its children stay, the link goes (and is said).
            removed.add("outside links")
            index = list(element).index(child)
            element.remove(child)
            for offset, grand in enumerate(list(child)):
                element.insert(index + offset, grand)
            _clean(element, removed, count)
            return
        if name not in ALLOWED:
            element.remove(child)
            continue
        if name == "style":
            css = "".join(child.itertext())
            if _OUTSIDE.search(css):
                removed.add("style rules")
                element.remove(child)
                continue
        _clean_attrs(child, name, removed)
        _clean(child, removed, count)


def clean_svg(data: bytes) -> tuple[bytes, list[str]]:
    """The file as a picture and nothing else, and the kinds of thing taken out (empty when it was already clean)."""
    try:
        root = SafeET.fromstring(data)
    except (ET.ParseError, DefusedXmlException, ValueError, RecursionError) as exc:
        raise SvgRefused("That SVG could not be read.") from exc
    ns, name = _local(root.tag)
    if ns != SVG_NS or name != "svg":
        raise SvgRefused("That file is not an SVG picture.")
    removed: set[str] = set()
    _clean_attrs(root, "svg", removed)
    try:
        _clean(root, removed, [0])
    except RecursionError as exc:
        raise SvgRefused("That SVG is nested too deeply.") from exc
    ET.register_namespace("", SVG_NS)
    ET.register_namespace("xlink", XLINK_NS)
    out = ET.tostring(root, encoding="utf-8", xml_declaration=False)
    return out, sorted(removed)


def is_wellformed_svg(data: bytes) -> bool:
    """For a file the person chose to keep as it is: it still has to be one real SVG, with no entity tricks."""
    try:
        root = SafeET.fromstring(data)
    except (ET.ParseError, DefusedXmlException, ValueError, RecursionError):
        return False
    return _local(root.tag) == (SVG_NS, "svg")
