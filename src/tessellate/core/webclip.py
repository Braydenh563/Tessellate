"""The web clipper: one page the person chose, fetched once, kept as a note.

WORLD_CLASS_PLAN D9. The second thing in this app that goes online, after the
web reader, and held to the rules that one set (`search/websearch.py`):

* **Only on an explicit clip, only with the web opt-in on.** The route
  (`api/routes_webclip.py`) refuses before this module is called while
  `web_search_enabled` is off. Nothing here runs on a timer or a guess.
* **Never a probe of this machine or its network.** Every hop, redirects
  included, goes through `core.security.public_addresses` (S5), which refuses
  anything that is not plain http(s), carries credentials, fails to resolve,
  or resolves (any of its answers) to a private, loopback, link-local,
  reserved or metadata address. The connection is then pinned to the address
  that passed, so a second DNS answer cannot walk past the check (the web
  reader's `pin_url` and `PinnedAdapter`, now in `core/privacy_http.py`).
* **Bounded.** `CLIP_MAX_BYTES` and `CLIP_DEADLINE_SECONDS` cap the whole
  fetch, not each socket read: a server that drips a byte a second passes a
  per-read timeout forever and still runs into the deadline here. Past either
  cap the clip is refused, never kept half-read without saying so.
* **Nothing executable survives.** `extract` walks the page with the standard
  library's HTML parser, drops scripts, styles, frames, forms and the page's
  furniture, and writes markdown: text, headings, lists, quotes, code, and
  links with http(s) targets only, made absolute and cleaned of tracking
  parameters. No attribute is carried over, so no handler can be.

It lives in `core` rather than beside the web reader so the privacy receipt
(`core/egress.py`) names it as its own feature: a clip is not a search.
"""

from __future__ import annotations

import base64
import html
import logging
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import requests

from tessellate.core import egress, fetch_deadline, html_markdown
from tessellate.core.privacy_http import PRIVACY_HEADERS, PinnedAdapter, pin_url, strip_tracking
from tessellate.core.security import UnsafeUrl, public_addresses

logger = logging.getLogger("tessellate.webclip")

#: The largest page a clip will read. Well past any article, and small enough
#: that a runaway response (a video served as text/html) is refused quickly.
CLIP_MAX_BYTES = 3_000_000
#: The whole fetch, redirects and body together.
CLIP_DEADLINE_SECONDS = 15.0
#: Per socket operation, inside the deadline above.
CLIP_SOCKET_TIMEOUT = 8
CLIP_MAX_REDIRECTS = 5
#: The longest note a clip makes. A page longer than this is kept to here,
#: and the note says so.
CLIP_MAX_CHARS = 60_000


class ClipRefused(Exception):
    """A clip that will not be made, with a sentence fit to show a person.

    `status` is the HTTP answer the route gives: 400 for an address the app
    will not fetch, 502 for a site that did not answer usefully."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _new_session() -> requests.Session:
    """A one-shot session with the web reader's quiet headers and no cookies.
    A seam for the tests, which replace it with a fake network."""

    session = requests.Session()
    session.headers.update(PRIVACY_HEADERS)
    session.cookies.clear()
    return session


def clean_url(url: str) -> str:
    return strip_tracking((url or "").strip())


def _clip_hop(session, url: str, timeout: float = CLIP_SOCKET_TIMEOUT, accept: str = ""):  # noqa: ANN001
    """One request of the walk: the address checked, the connection pinned to it."""
    try:
        addresses = public_addresses(url)
    except UnsafeUrl as exc:
        # `UnsafeUrl` is a sentence written for a person (core/security.py).
        raise ClipRefused(str(exc)) from exc
    pinned, host_header = pin_url(url, addresses[0])
    parsed = urlparse(pinned)
    if parsed.scheme == "https":
        session.mount(f"https://{parsed.netloc}", PinnedAdapter(urlparse(url).hostname))
    # CodeQL reads this as SSRF, as it does the web reader's: fetching
    # the page the person asked to clip is the feature. The address
    # was checked on this hop and the connection is pinned to it.
    try:
        return session.get(
            pinned,
            headers={"Host": host_header, **({"Accept": accept} if accept else {})},
            timeout=timeout,
            stream=True,
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        raise ClipRefused(f"Couldn't reach {urlparse(url).hostname}.", 502) from exc


def _redirect_url(response, url: str) -> str:  # noqa: ANN001
    """Where a redirect points, checked and made absolute."""
    location = response.headers.get("location", "")
    response.close()
    if not location:
        raise ClipRefused("That page redirected to nowhere.", 502)
    return clean_url(urljoin(url, location))


def check_status(response, url: str) -> None:  # noqa: ANN001
    """Refuse an error status (shared with `core/webimage.py`)."""
    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        raise ClipRefused(
            f"{urlparse(url).hostname} answered {response.status_code}, so there was nothing to clip.",
            502,
        ) from exc


def _check_clippable(response, url: str, kinds: tuple[str, ...] = ("html", "text/plain")) -> None:  # noqa: ANN001
    """Refuse an error status, a non-page or a page declared too large."""
    check_status(response, url)
    content_type = response.headers.get("content-type", "").lower()
    if not any(kind in content_type for kind in kinds):
        response.close()
        raise ClipRefused("That link isn't a web page, so it can't be clipped as text.")
    declared = response.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > CLIP_MAX_BYTES:
        response.close()
        raise ClipRefused("That page is too large to clip.")


def _read_clip_body(response, limit: fetch_deadline.Limit) -> bytes:  # noqa: ANN001
    body = bytearray()
    for chunk in response.iter_content(65536):
        body.extend(chunk)
        if len(body) > CLIP_MAX_BYTES:
            response.close()
            raise ClipRefused("That page is too large to clip.")
        limit.check()
    return bytes(body)


@egress.labelled(lambda url, *a, **k: f"Clipping a page: {egress.short(url, 80)}")
def fetch_page(url: str) -> dict:
    """GET one public page, checking every hop. Returns
    `{"url": final_url, "html": text}` or raises `ClipRefused`."""
    return _walk(url)


@egress.labelled(lambda url, *a, **k: f"Looking up a source: {egress.short(url, 80)}")
def fetch_record(url: str, accept: str) -> str:
    """The text of one record a public address keeps in the media type `accept` (a DOI's, `core/source_lookup.py`)."""
    return _walk(url, accept, ("json",))["html"]


def _walk(url: str, accept: str = "", kinds: tuple[str, ...] = ("html", "text/plain")) -> dict:
    url = clean_url(url)
    session = _new_session()
    try:
        with fetch_deadline.within(CLIP_DEADLINE_SECONDS) as limit:
            for _ in range(CLIP_MAX_REDIRECTS + 1):
                response = _clip_hop(session, url, accept=accept)
                if response.is_redirect or getattr(response, "is_permanent_redirect", False):
                    url = _redirect_url(response, url)
                    continue
                _check_clippable(response, url, kinds)
                body = _read_clip_body(response, limit)
                encoding = response.encoding or "utf-8"
                return {"url": url, "html": body.decode(encoding, errors="replace")}
            raise ClipRefused("That page redirected too many times.", 502)
    except fetch_deadline.TookTooLong as exc:
        raise ClipRefused("That page took too long to arrive.", 502) from exc
    finally:
        session.close()


# --- a page's icon (bookmark cards) -----------------------------------------------

#: The largest icon kept. A favicon is a few KB; anything bigger is a picture, not an icon.
ICON_MAX_BYTES = 40_000
#: An icon is a nicety: it gets a short deadline of its own, not a page's (PR 226 review).
ICON_DEADLINE_SECONDS = 3.0
_ICON_TYPES = {"image/png", "image/x-icon", "image/vnd.microsoft.icon", "image/svg+xml", "image/gif", "image/jpeg", "image/webp"}
_LINK_TAG = re.compile(r"<link\b[^>]*>", re.IGNORECASE)
_ATTR = re.compile(r"""(?<![a-zA-Z-])([a-zA-Z-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")


def page_icon_href(page: str, url: str) -> str:
    """Where a page says its icon is (`<link rel="icon">`, the shortcut and touch-icon spellings),
    made absolute; the site's `/favicon.ico` when it names none. Only the head is read."""
    head = page[:200_000]
    found = ""
    for tag in _LINK_TAG.findall(head):
        attrs = {m.group(1).lower(): (m.group(2) or m.group(3) or m.group(4) or "") for m in _ATTR.finditer(tag)}
        rel = attrs.get("rel", "").lower().split()
        if "icon" in rel and attrs.get("href"):
            found = attrs["href"].strip()
            break
        if "apple-touch-icon" in rel and attrs.get("href") and not found:
            found = attrs["href"].strip()
    return _absolute(url, found or "/favicon.ico")


def _absolute(url: str, href: str) -> str:
    """An address a page's head names, as a web address: "" for `data:`, `javascript:` and the like."""
    target = urljoin(url, html.unescape(href))
    return target if urlparse(target).scheme in ("http", "https") else ""


_META_TAG = re.compile(r"<meta\b[^>]*>", re.IGNORECASE)
#: The picture a page offers whoever links to it, the best word first.
_PICTURE_NAMES = ("og:image:secure_url", "og:image", "og:image:url", "twitter:image", "twitter:image:src")


def page_picture_href(page: str, url: str) -> str:
    """Where a page says its picture is (`og:image`, else Twitter's spelling), made absolute; "" when it offers none."""
    found: dict[str, str] = {}
    for tag in _META_TAG.findall(page[:200_000]):
        attrs = {m.group(1).lower(): (m.group(2) or m.group(3) or m.group(4) or "") for m in _ATTR.finditer(tag)}
        name = (attrs.get("property") or attrs.get("name") or "").strip().lower()
        if name in _PICTURE_NAMES and attrs.get("content", "").strip():
            found.setdefault(name, attrs["content"].strip())
    best = next((found[name] for name in _PICTURE_NAMES if name in found), "")
    return _absolute(url, best) if best else ""


def _icon_data(response, limit: fetch_deadline.Limit) -> str:  # noqa: ANN001
    """The answer as a `data:` address, or "" when it is not a small image."""
    kind = response.headers.get("content-type", "").split(";")[0].strip().lower()
    declared = response.headers.get("content-length", "")
    too_big = declared.isdigit() and int(declared) > ICON_MAX_BYTES
    if response.status_code >= 400 or kind not in _ICON_TYPES or too_big:
        response.close()
        return ""
    body = bytearray()
    for chunk in response.iter_content(8192):
        body.extend(chunk)
        limit.check()
        if len(body) > ICON_MAX_BYTES:
            response.close()
            return ""
    return f"data:{kind};base64,{base64.b64encode(bytes(body)).decode('ascii')}" if body else ""


@egress.labelled(lambda url, *a, **k: f"Fetching a site's icon: {egress.short(url, 80)}")
def fetch_icon(url: str) -> str:
    """The icon at `url` as a `data:` address (so a card shows it with no request to the site),
    or "" when it is not a small image. Every hop is checked like a page's."""
    url = clean_url(url)
    session = _new_session()
    try:
        with fetch_deadline.within(ICON_DEADLINE_SECONDS) as limit:
            for _ in range(CLIP_MAX_REDIRECTS + 1):
                response = _clip_hop(session, url, timeout=ICON_DEADLINE_SECONDS)
                if response.is_redirect or getattr(response, "is_permanent_redirect", False):
                    url = _redirect_url(response, url)
                    continue
                return _icon_data(response, limit)
        return ""
    except fetch_deadline.TookTooLong:
        return ""
    finally:
        session.close()


# --- extraction ---------------------------------------------------------------------

#: Dropped with everything inside them: never text a reader wanted.
_DROP = {
    "script", "style", "noscript", "template", "iframe", "frame", "object", "embed",
    "svg", "canvas", "form", "button", "select", "textarea", "input", "head",
    "nav", "header", "footer", "aside", "dialog", "menu",
}
#: class/id words that mark a container as furniture rather than content.
#: **Containers a class name never drops.** Reported with a screenshot: a
#: Squarespace blog read as one word. Its `<body>` carries dozens of theme
#: classes ("tweak-...-header-...", "header--menu-open"), `_JUNK` read
#: "header" in them, and the whole page went with the body. The page's own
#: frame and its declared content are never chrome, whatever they are named.
_NEVER_JUNK = {"html", "body", "main", "article"}

#: Below this many words the class filter is assumed to have eaten the page,
#: and it is read again without it (`extract`).
_THIN_WORDS = 40

_JUNK = re.compile(
    r"(^|[\s_-])(nav|navigation|menu|sidebar|footer|header|comment|comments|cookie|banner|ad|ads|advert|"
    r"promo|related|share|social|subscribe|newsletter|breadcrumb|toc|popup|modal)([\s_-]|$)",
    re.I,
)


#: The `<meta>` names that fill a clipped note's properties, and which one.
_META_FACTS = {
    "og:site_name": "site",
    "author": "author",
    "article:author": "author",
    "article:published_time": "published",
    "og:article:published_time": "published",
    "datepublished": "published",
    "date": "published",
    "pubdate": "published",
    #: What a journal's page says of its article (Highwire tags, which the scholarly indexes read; Dublin Core).
    "citation_author": "author",
    "dc.creator": "author",
    "citation_publication_date": "published",
    "citation_date": "published",
    "dc.date": "published",
    "citation_journal_title": "journal",
    "citation_volume": "volume",
    "citation_issue": "issue",
    "citation_firstpage": "first",
    "citation_lastpage": "last",
}
#: The longest list of authors kept.
_FACT_LONGEST = 600
_DAY = re.compile(r"(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?!\d)")


def _day(said: str) -> str:
    """The day a page names, as 2015-05-27, or nothing."""
    found = _DAY.match(said)
    return f"{found[1]}-{int(found[2]):02d}-{int(found[3]):02d}" if found else ""


class _Tree(HTMLParser):
    """A forgiving tree of the page: every element that is not dropped, with
    its text. The standard library parser, not a regex, so a `<p>` inside an
    attribute value or a `</script>` in a string cannot fool it."""

    def __init__(self, junk: bool = True) -> None:
        super().__init__(convert_charrefs=True)
        #: Whether class and id names can drop an element (see `extract`).
        self.junk = junk
        self.root = html_markdown.Node("root", {}, None)
        self.cur = self.root
        #: The element being left out, while reading is inside it. It is read as a tree of its own, so
        #: tags left open in it end as they would anywhere and cannot take the rest of the page along.
        self.dropped: html_markdown.Node | None = None
        self.title = ""
        self._in_title = False
        self.og_title = ""
        #: What the page says about itself, for the note's properties.
        self.facts: dict[str, str] = {}
        self.author_key = ""

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        attrs = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            if attrs.get("property", "").lower() == "og:title":
                self.og_title = attrs.get("content", "").strip()
            self._meta_fact(attrs)
        self._go(self.cur.opening(tag))
        if self.dropped is None and (
            tag in _DROP
            or (
                self.junk
                and tag not in _NEVER_JUNK
                and _JUNK.search(f"{attrs.get('class', '')} {attrs.get('id', '')} {attrs.get('role', '')}")
            )
        ):
            if tag not in html_markdown.VOID:
                self.dropped = self.cur = html_markdown.Node(tag, attrs, self.cur)
                self.dropped.holds = True  # what is in it is not a block of the page's
            return
        self.cur = self.cur.add(tag, attrs)

    def _go(self, node: html_markdown.Node) -> None:
        """Read on in `node`; above the element being left out, it is over."""
        self.cur = node
        if self.dropped is not None and node.depth < self.dropped.depth:
            self.dropped = None

    def _meta_fact(self, attrs: dict) -> None:
        """Keep the first site, author and publish date a `<meta>` names."""
        key = (attrs.get("property") or attrs.get("name") or attrs.get("itemprop") or "").lower()
        field = _META_FACTS.get(key)
        value = " ".join(attrs.get("content", "").split())
        if not field or not value:
            return
        if field in self.facts:
            if field == "author" and key == self.author_key:
                self._one_more_author(value)
            return
        if field == "published":
            value = _day(value)
        elif field == "author" and value.lower().startswith(("http://", "https://")):
            value = ""  # article:author is often a profile address, not a name
        if value:
            self._keep_fact(field, key, value)

    def _keep_fact(self, field: str, key: str, value: str) -> None:
        """The first of its kind; an author's kind of tag is remembered, for the ones after it."""
        if field == "author":
            self.author_key = key
        self.facts[field] = value[:_FACT_LONGEST if field == "author" else 120]

    def _one_more_author(self, name: str) -> None:
        """A page with one tag an author names them all; a second kind of author tag only says them again."""
        if name not in self.facts["author"].split("; "):
            self.facts["author"] = f"{self.facts['author']}; {name}"[:_FACT_LONGEST]

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "title":
            self._in_title = False
        self._go(self.cur.close(tag))

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        self.cur.children.append(data)


def _scores(root: html_markdown.Node) -> dict[html_markdown.Node, float]:
    """How much reading each element holds: the text of its own paragraph-like
    children, less what of it is links (a menu is all links). Readability's
    idea, in its smallest form. One pass from the leaves up: measuring each
    element's whole text on its own took 23 seconds on 500 KB of nested tags."""
    scores: dict[html_markdown.Node, float] = {}

    def measure(node: html_markdown.Node) -> tuple[int, int]:
        prose, length, linked = 0, 0, 0
        for child in node.children:
            if isinstance(child, str):
                length += len(child)
                continue
            inside, links = measure(child)
            length += inside
            linked += links
            if child.tag in ("p", "pre", "blockquote", "li"):
                words = len(html_markdown.text_of(child).split())
                prose += words if words >= 4 else 0
        if node.tag == "a":
            linked = length
        scores[node] = prose * (1 - min(0.9, linked / (length or 1)))
        return length, linked

    measure(root)
    return scores


def _elements(node: html_markdown.Node):  # noqa: ANN202
    """Everything in `node`, in the page's order."""
    for child in node.children:
        if isinstance(child, html_markdown.Node):
            yield child
            yield from _elements(child)


def _main(tree: _Tree) -> html_markdown.Node:
    """`<article>`, else `<main>`, else the container with the most prose."""
    scores = _scores(tree.root)
    best, best_score = tree.root, 0.0
    found: dict[str, html_markdown.Node] = {}
    for node in _elements(tree.root):
        if node.tag in ("article", "main"):
            found.setdefault(node.tag, node)
        if scores[node] > best_score:
            best, best_score = node, scores[node]
    for tag in ("article", "main"):
        if tag in found and any(scores[node] > 0 for node in (found[tag], *_elements(found[tag]))):
            return found[tag]
    return best


def _safe_href(href: str, base: str) -> str:
    absolute = urljoin(base, html.unescape(href or "").strip())
    parsed = urlparse(absolute)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        return ""
    return clean_url(absolute)


def _writer(base: str) -> html_markdown.Writer:
    """A clipped page's links are made whole and safe; its pictures stay on its site."""

    def link(href: str) -> str:
        address = _safe_href(href, base)
        # A link to a place on the same page means nothing in a note.
        return "" if "#" in address and address.split("#", 1)[0] == base.split("#", 1)[0] else address

    return html_markdown.Writer(link, lambda attrs: "")


def _descendants(node: html_markdown.Node, tag: str):
    for child in node.children:
        if isinstance(child, html_markdown.Node):
            if child.tag == tag:
                yield child
            else:
                yield from _descendants(child, tag)


def _read(page: str, url: str, junk: bool) -> tuple[_Tree, html_markdown.Node, str]:
    """The parsed page, its main content, and that as markdown."""
    tree = _Tree(junk=junk)
    try:
        tree.feed(page)
        tree.close()
    except Exception:  # noqa: BLE001  # a malformed page is still a page
        logger.debug("_read: a malformed page is still a page", exc_info=True)
    main = _main(tree)
    return tree, main, _writer(url).write(main)


#: What a page can say of itself, which is what a clipped note's properties, a saved link and a citation are filled from.
FACTS = ("site", "author", "published", "journal", "volume")


def place_in(volume: str, issue: str, first: str, last: str = "") -> str:
    """Where in a journal: `12(3), 44-59`, with whatever of it is known."""
    number = f"{volume}({issue})" if volume and issue else volume or issue
    pages = f"{first}-{last}" if first and last and last != first else first
    return ", ".join(part for part in (number, pages) if part)


def _told(facts: dict[str, str]) -> dict[str, str]:
    """`FACTS` from the page's tags: an article's volume, issue and pages are one place."""
    place = place_in(*(facts.get(k, "") for k in ("volume", "issue", "first", "last"))) if facts.get("journal") else ""
    return {k: v for k in FACTS if (v := place if k == "volume" else facts.get(k, ""))}


def extract(page: str, url: str) -> dict:
    """`{"title", "markdown", "words", "facts"}` for a page's main content;
    `facts` holds what the page names of `FACTS`."""
    tree, main, markdown = _read(page, url, junk=True)
    #: A theme can hang a "junk" word on the one wrapper everything sits in
    #: (a `div.site-header-wrapper` around the whole page is common), and the
    #: exemptions above only cover the standard tags. A reading that thin is
    #: taken again without the class filter; the tag filter (nav, header,
    #: footer, aside) still keeps the real chrome out.
    if len(markdown.split()) < _THIN_WORDS:
        loose_tree, loose_main, loose = _read(page, url, junk=False)
        if len(loose.split()) > len(markdown.split()):
            tree, main, markdown = loose_tree, loose_main, loose
    title = " ".join((tree.og_title or tree.title or "").split())
    if not title:
        first = next(_descendants(main, "h1"), None)
        title = " ".join(html_markdown.text_of(first).split()) if first else ""
    if not title:
        title = urlparse(url).hostname or "Clipped page"
    # A page's own h1 repeating the title is the title twice in the note.
    blocks = markdown.split("\n\n")
    names = {title.lower(), tree.og_title.lower()} - {""}
    if blocks and blocks[0].startswith("# ") and blocks[0][2:].strip().lower() in names:
        markdown = "\n\n".join(blocks[1:])
    return {"title": title[:300], "markdown": markdown, "words": len(markdown.split()), "facts": _told(tree.facts)}


def page_facts(page: str) -> dict[str, str]:
    """Only the `FACTS` a page names, for a clip
    whose text was selected by hand (the selection is the body, the page
    still says who wrote it)."""
    tree = _Tree()
    try:
        tree.feed(page)
        tree.close()
    except Exception:  # noqa: BLE001  # a malformed page is still a page
        logger.debug("page facts: the page did not parse to the end; keeping what it named so far", exc_info=True)
    return _told(tree.facts)


def note_properties(extracted: dict, url: str, clipped: str) -> dict[str, str]:
    """The `---` block a clipped note opens with: where it came from, who
    wrote it and when, and the day it was clipped (passed in, so a test holds
    the clock still). Empty values are left out."""
    facts = extracted.get("facts") or {}
    props = {
        "source": url,
        **{k: facts.get(k) or "" for k in FACTS},
        "clipped": clipped,
    }
    return {k: v for k, v in props.items() if v}


def note_content(extracted: dict, url: str) -> str:
    """The note a clip becomes: the title as its heading, where it came from,
    and the page's text."""
    body = extracted["markdown"]
    cut = len(body) > CLIP_MAX_CHARS
    if cut:
        body = body[:CLIP_MAX_CHARS].rsplit("\n\n", 1)[0]
    parts = [f"# {extracted['title']}", f"Source: <{url}>", body or "*The page had no text to keep.*"]
    if cut:
        parts.append("*The page was longer than a note keeps; the rest is at the source.*")
    return "\n\n".join(parts)
