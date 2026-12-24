"""One picture from a link, for a map topic (MINDMAP gap 8).

The clipper's rules, unchanged (`core/webclip.py`): every hop, redirects
included, goes through `public_addresses` and is pinned to the address that
passed, so a private, loopback or metadata address is never requested. What is
new is only what is kept: a raster picture (PNG, JPEG, GIF, WebP, AVIF, BMP)
under `IMAGE_MAX_BYTES`. SVG is refused on purpose: `/media/` serves from the
app's own origin and an SVG is markup that can run script.
"""

from __future__ import annotations

import base64
import io

from tessellate.core import egress, fetch_deadline, webclip

#: A picture, not a video or a poster scan: past this the link is refused.
IMAGE_MAX_BYTES = 10_000_000

_SUFFIX = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/avif": ".avif",
    "image/bmp": ".bmp",
}


def _check(response, url: str) -> str:  # noqa: ANN001
    """The suffix the answer's type earns, or a refusal with a sentence."""
    webclip.check_status(response, url)
    kind = response.headers.get("content-type", "").split(";")[0].strip().lower()
    if kind not in _SUFFIX:
        response.close()
        raise webclip.ClipRefused("That link isn't a picture the map can keep (PNG, JPEG, GIF, WebP, AVIF or BMP).")
    declared = response.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > IMAGE_MAX_BYTES:
        response.close()
        raise webclip.ClipRefused("That picture is too large to keep.")
    return _SUFFIX[kind]


def _sniffed(body: bytes) -> str | None:
    """The suffix the bytes themselves say, or None. The header is the
    server's word; an HTML page or a script sent as `image/png` would
    otherwise be stored and served from the app's own origin."""
    if body.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if body.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if body[:6] in (b"GIF87a", b"GIF89a"):
        return ".gif"
    if body[:4] == b"RIFF" and body[8:12] == b"WEBP":
        return ".webp"
    if body[4:8] == b"ftyp" and body[8:12] in (b"avif", b"avis"):
        return ".avif"
    if body[:2] == b"BM":
        return ".bmp"
    return None


def _read(response, limit: fetch_deadline.Limit) -> bytes:  # noqa: ANN001
    body = bytearray()
    for chunk in response.iter_content(65536):
        body.extend(chunk)
        if len(body) > IMAGE_MAX_BYTES:
            response.close()
            raise webclip.ClipRefused("That picture is too large to keep.")
        limit.check()
    return bytes(body)


@egress.labelled(lambda url, *a, **k: f"Fetching a topic's picture: {egress.short(url, 80)}")
def fetch_image(url: str) -> dict:
    """GET one public picture, checking every hop. Returns
    `{"url", "body", "suffix"}` or raises `ClipRefused`."""
    return _fetch(url)


#: A bookmark's cover: as wide as its pane draws it on a dense screen, and a picture's worth of the notebook, not a poster's.
COVER_WIDTH = 720
COVER_MAX_CHARS = 160_000
#: A nicety, like the icon: the fetch someone waits for does not hang on it.
COVER_DEADLINE_SECONDS = 6.0


@egress.labelled(lambda url, *a, **k: f"Fetching a page's picture: {egress.short(url, 80)}")
def fetch_cover(url: str) -> str:
    """The picture at `url` as a small `data:` address (L-library-4300), or "" when it is not one that can be kept."""
    try:
        got = _fetch(url, COVER_DEADLINE_SECONDS)
    except webclip.ClipRefused:
        return ""
    kind, body = _smaller(got["suffix"], got["body"])
    data = f"data:{kind};base64,{base64.b64encode(body).decode('ascii')}" if body else ""
    return data if len(data) <= COVER_MAX_CHARS else ""


def _smaller(suffix: str, body: bytes) -> tuple[str, bytes]:
    """The picture at `COVER_WIDTH`, as a JPEG. Pillow is optional: without it a picture is kept as it came, if it is small."""
    kind = next(name for name, end in _SUFFIX.items() if end == suffix)
    try:
        from PIL import Image
    except ImportError:
        return kind, body
    try:
        with Image.open(io.BytesIO(body)) as picture:
            if picture.width * picture.height > 50_000_000:
                return kind, b""
            flat = picture.convert("RGBA")
            flat.thumbnail((COVER_WIDTH, COVER_WIDTH * 2))
            page = Image.new("RGB", flat.size, "white")
            page.paste(flat, mask=flat.getchannel("A"))
            out = io.BytesIO()
            page.save(out, "JPEG", quality=78, optimize=True)
            return "image/jpeg", out.getvalue()
    except Exception:  # noqa: BLE001 - a picture that will not open is no cover, whatever Pillow calls it
        return kind, b""


def _fetch(url: str, seconds: float | None = None) -> dict:
    url = webclip.clean_url(url)
    session = webclip._new_session()
    try:
        with fetch_deadline.within(seconds or webclip.CLIP_DEADLINE_SECONDS) as limit:
            for _ in range(webclip.CLIP_MAX_REDIRECTS + 1):
                response = webclip._clip_hop(session, url)
                if response.is_redirect or getattr(response, "is_permanent_redirect", False):
                    url = webclip._redirect_url(response, url)
                    continue
                suffix = _check(response, url)
                body = _read(response, limit)
                if _sniffed(body) != suffix:
                    raise webclip.ClipRefused("That link isn't a picture the map can keep (PNG, JPEG, GIF, WebP, AVIF or BMP).")
                return {"url": url, "body": body, "suffix": suffix}
            raise webclip.ClipRefused("That link redirected too many times.", 502)
    except fetch_deadline.TookTooLong as exc:
        raise webclip.ClipRefused("That picture took too long to arrive.", 502) from exc
    finally:
        session.close()
