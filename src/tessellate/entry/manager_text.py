"""The words of a note: private-note reading, titles, plain labels, Markdown stripping and the [[link]] text helpers.

Moved whole out of `entry/manager.py` (audit K24, BK11), unchanged. A layer below `entry/manager.py`, which imports it; it imports nothing from there. Callers import these names from here.
"""

from __future__ import annotations

import re
from types import SimpleNamespace
from typing import TYPE_CHECKING

from tessellate.core import first_line, task_line
from tessellate.core.lookahead import Ahead

if TYPE_CHECKING:
    # An annotation only: the composer reads a note's words through this file, and
    # importing the models here cost its first answer 0.4 s of SQLAlchemy.
    from tessellate.core.database import Entry

#: A `/media/<filename>` in text. Here, not in `core/media_gc.py` (which
#: reads it from here): that module imports this one, and the old lazy import
#: back made an import cycle.
MEDIA_NAME_RE = re.compile(r"/media/([A-Za-z0-9][A-Za-z0-9._-]{0,119})")


# --- private notes -----------------------------------------------------------
# Encryption lives behind these two helpers so every read and write goes
# through the same place. Scattering encrypt/decrypt calls across the routes is
# how a path gets missed and a note is stored in the clear.


def readable_content(entry: Entry) -> str:
    """The note's text, decrypting it if it's private and the vault is open.

    A locked vault returns a placeholder rather than raising: a private note
    must not break the notes list, the graph, or an export for everything else.
    """
    from tessellate.core import crypto, vault

    if not crypto.is_encrypted(entry.content):
        return entry.content
    key = vault.key()
    if key is None:
        return "Private note: unlock to read it."
    try:
        return crypto.decrypt(key, entry.content)
    except crypto.DecryptionError:
        # Kept deliberately non-fatal. The stored bytes are still there, so a
        # key problem is recoverable; crashing the list is not.
        return "This private note couldn't be decrypted."


def readable(content: str) -> str:
    """Decrypt stored content for display, the same way a note itself is.

    `readable_content` reads one attribute, so an event's stored
    content can borrow it without a row to hang it on."""
    return readable_content(SimpleNamespace(content=content or ""))


def _heading_text(stripped: str) -> str | None:
    r"""The text of a leading Markdown heading (1-6 `#`, then a required
    space/tab, then the title), a `#` three paragraphs into a long note is
    a section break, not what the note is *called*, so this only ever looks
    at one already-stripped line. Requires the space after the hashes, so
    "#recipe" (a tag someone typed at the very top) is never mistaken for a
    heading.

    Hand-rolled instead of a `^#{1,6}[ \t]+(\S.*)$` regex: CodeQL flagged
    that shape as a polynomial-ReDoS risk on note content, which is as
    uncontrolled as input gets in this app. This scan is a single linear
    pass with no backtracking.
    """
    n = 0
    while n < len(stripped) and n < 6 and stripped[n] == "#":
        n += 1
    if n == 0 or n >= len(stripped) or stripped[n] not in " \t":
        return None
    text = stripped[n:].lstrip(" \t")
    if not text or text[0].isspace():
        return None
    return text


def _md_links(text: str, image: bool) -> str:
    """`![alt](src)` removed, or `[text](src)` reduced to its text.

    What `!\\[[^\\]]*\\]\\([^)]*\\)` and `\\[([^\\]]*)\\]\\([^)]*\\)` did, with
    the same answers, but linear: those scanned to the end of the line from
    every unclosed `[`, so a first line of `[[[[...` (a note's own text, a
    paste) took 0.3 to 0.8 s at 20 KB (final scan, 2026-10-06). The next `]`
    and the next `)` are looked up through `Ahead`, which remembers its last
    hit, so each is found once per stretch rather than once per `[`.
    """
    opener = "![" if image else "["
    size = len(text)
    close, paren = Ahead(text, r"\]"), Ahead(text, r"\)")
    out: list[str] = []
    done = scan = 0
    while True:
        start = text.find(opener, scan)
        if start < 0:
            break
        mid = close.first(start + len(opener))
        if text.startswith("](", mid):
            end = paren.first(mid + 2)
            if end < size:
                out.append(text[done:start])
                if not image:
                    out.append(text[start + 1 : mid])
                done = scan = end + 1
                continue
        scan = start + 1
    out.append(text[done:])
    return "".join(out)


UNTITLED = "Untitled note"
#: A callout's own opening line, `> [!tip] Remember`: the tag is scaffolding, the words after it are the note's.
_CALLOUT = re.compile(r"^\s{0,3}>\s*\[!\w+\]\s*")


def display_title(content: str, limit: int = 60) -> str:
    """What a note is called wherever it is listed, exported or drawn (L-general-1020): its own `# Heading`,
    else its first line with words in it, as plain words, cut at `limit` with an ellipsis; "Untitled note"
    when it has none. One rule, so a note with no heading reads the same in the list, the graph, a table
    and the file an export names."""
    from tessellate.entry.properties import strip as strip_properties

    own = extract_title(content)
    text = (own and plain_label(own, 10_000)) or next(
        (words for line in strip_bidi(unpictured(strip_properties(content or ""))).splitlines() if (words := plain_label(_CALLOUT.sub("", line), 10_000))), ""
    )
    if not text:
        return UNTITLED
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def plain_label(content: str, limit: int = 80) -> str:
    """A note's first line as a *person* would read it, for a chip or a card.

    Reported directly: "the used in note links dont render inline md", a
    usage chip in the Library's file gallery read
    `# Leafeon Pokemon image test ![WallpaperEngineOv…`, because the label was
    the raw first line of markdown. A chip is one line of plain text in a
    pill; it cannot render markdown and should not try, so the markup is
    removed rather than displayed.

    Deliberately small and regex-only: this is a label, not a document render.
    Images lose their alt text entirely (an image is not what the note *says*),
    links keep their text, and the usual inline emphasis/code markers go.
    """
    from tessellate.entry.properties import strip as strip_properties

    #: KG4: a note opening with properties is named by what follows them.
    text = unpictured(strip_properties(content or "")).strip()
    if not text:
        return ""
    first = ""
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        first = stripped
        break
    first = re.sub(r"^#{1,6}\s*", "", first)          # heading markers
    first = re.sub(r"^[-*+]\s+(?:\[[ xX]\](?:\s+|$))?|^>\s*", "", first)  # list bullet (and its box) / quote
    first = _md_links(first, image=True)               # images, alt and all
    #: **Before the markdown link rule, because that one cannot see this.**
    #: `[text](url)` needs the `(url)` to match, so `[[a wiki link]]` fell
    #: straight through it and every chip for a note whose first line links
    #: to another note read `[[The roof quote]]`, brackets and all. Found
    #: while building the references row (INBOX 246), where four of the five
    #: source labels were wiki links and every one of them showed its
    #: brackets. Same rule as the markdown link below: the link keeps its
    #: text, because the text is what the note says.
    first = wiki_plain(first)
    first = _md_links(first, image=False)              # links keep their text
    first = re.sub(r"[*_`~]{1,3}", "", first)          # emphasis, code, strike
    first = re.sub(r"\s+", " ", first).strip()
    return first[:limit]


#: A picture or a file shown in place: `![[harbour.png|360|left]]`, `![Harbour|360](/media/x.png)`. A diagram's embed has no ending and is not one.
PICTURE = re.compile(
    r"!\[\[([^\]\n|#]{1,300}\.\w{2,5}(?:\|[^\]\n]{0,200})?)(?:#[^\]\n]{0,200})?\]\]|!\[([^\]\n]{0,200})\]\([^)\n]{1,500}\)"
)
FILE_SHOWN = re.compile(r"!\[\[([^\]\n|#]{1,300}\.\w{2,5}(?:\|[^\]\n]{0,200})?)(?:#[^\]\n]{0,200})?\]\]")


def said_mid_sentence(text: str) -> str:
    """A picture written between words ("Pack and ![[beach.png]].") keeps its name there, or the sentence reads "Pack and .";
    one at the start of a line is left for `unpictured` to drop."""

    def word(m: re.Match) -> str:
        said = _picture_words(next((g for g in m.groups() if g), ""))
        return re.sub(r"\.\w{2,5}$", "", said.rpartition("/")[2])

    return _MID_WORDS.sub(lambda m: m[1] + word(FILE_SHOWN.fullmatch(m[2])), text) if "![" in (text or "") else text


def unpictured(text: str, pattern: re.Pattern[str] = FILE_SHOWN) -> str:
    """`text` without the pictures written into it, for a name or a preview: a note titled
    `![[harbour.png|360|left]] Harbour walk` is called "Harbour walk" in every list and notice.
    Text that is only a picture is called what the picture is (its caption, else its file)."""
    if "![" not in (text or ""):
        return text
    words = pattern.sub(" ", text)
    if words.strip(" \t\n#>*-"):
        return re.sub(r"(?<=\S)[ \t]{2,}", " ", words).lstrip(" \t")
    return pattern.sub(lambda m: _picture_words(next((g for g in m.groups() if g), "")), text)


_MID_WORDS = re.compile(rf"(\w[ \t]+)({FILE_SHOWN.pattern})", FILE_SHOWN.flags)


def extract_title(content: str) -> str | None:
    """A note's own title, if it wrote one, its first line, when that line
    is a Markdown heading. Not a stored field: there is nothing to fall out
    of sync with the content, and "editing the title" is just editing that
    line, the same as any other (asked for directly, and simpler than a
    second input box fighting the single-box capture flow this app is built
    around).
    """
    from tessellate.entry.properties import strip as strip_properties

    for line in strip_bidi(strip_properties(content or "")).splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        text = _heading_text(stripped)
        return unpictured(text, PICTURE).strip() or None if text else None
    return None


def _first_content_line(content: str) -> int | None:
    """Index of the first non-blank line, or None if there isn't one."""
    lines = content.splitlines()
    for i, line in enumerate(lines):
        if line.strip():
            return i
    return None


def _split_block(content: str) -> tuple[str, str]:
    """`(properties block, body)`: a title lives in the body, never in the
    block (KG4), so editing one must leave the block where it is."""
    from tessellate.entry.properties import block_end

    end = block_end(content or "")
    return (content or "")[:end], (content or "")[end:]


def named(content: str) -> str:
    """What a card or a board calls some text: its own heading, else its first line; "" for none."""
    return extract_title(content) or first_line.of(content)


def apply_title(content: str, title: str) -> str:
    """Set (or replace) a note's title: its first line, as a heading.
    Prepends a new heading line if the note doesn't have one yet; replaces
    the existing one otherwise, so generating a title for a note that
    already has one swaps it rather than stacking two. A note that opens
    with properties gets its heading after them."""
    block, body = _split_block(content or "")
    lines = body.splitlines()
    i = _first_content_line(body)
    heading = f"# {title}"
    if i is not None and (old := _heading_text(lines[i].strip())) is not None:
        #: A title is read without its pictures, so a rename must not lose them: they stay on the side they were on.
        kept = [] if "![" in title else [m.group(0) for m in PICTURE.finditer(old)]
        if kept:
            shown = " ".join(kept)
            heading = f"# {shown} {title}" if old.startswith("![") else f"# {title} {shown}"
        lines[i] = heading
        return block + "\n".join(lines)
    return block + (heading if not body else f"{heading}\n{body}")


def remove_title(content: str) -> str:
    """Take a note's title back out, asked for directly, it's just the
    leading heading line, so removing it is removing that line (and one
    blank line right after it, so the body doesn't start with a gap). A
    note with no title is returned unchanged; properties stay as written.
    """
    block, body = _split_block(content or "")
    lines = body.splitlines()
    i = _first_content_line(body)
    if i is None or _heading_text(lines[i].strip()) is None:
        return content
    del lines[i]
    if i < len(lines) and not lines[i].strip():
        del lines[i]
    return block + "\n".join(lines)


#: Inline markdown markers, matched with their content so stripping keeps
#: the words. An image or link becomes its alt/link text, the URL is never
#: captured, only whichever group actually matched ("first non-None group
#: wins", same trick every alternative here relies on). Originally lived
#: only in routes_graph.py (graph node labels); routes_library.py's Library
#: title/preview needed the identical fix, an image-only note (a sketch,
#: most often, but any note whose whole content is a pasted image works the
#: same way) read as literal `![sketch](/media/...)` there too, one surface
#: at a time, until this was factored out to stop that from happening a
#: third time somewhere else.
_INLINE_MD = re.compile(
    r"\*\*([^*\n]{1,500})\*\*|\*([^*\n]{1,500})\*|__([^_\n]{1,500})__"
    r"|_([^_\n]{1,500})_|~~([^~\n]{1,500})~~|`([^`\n]{1,500})`"
    r"|!\[([^\]\n]{0,200})\]\((?:[^)\n]{1,500})\)"
    r"|\[([^\]\n]{1,200})\]\((?:[^)\n]{1,500})\)"
    # A board text run, `{{size=24 ink=red|words}}` (notes-list.js `MD_RUN`).
    r"|\{\{(?:(?:size|font|ink|hl)=[a-z0-9]{1,12} ?){1,4}\|([^}\n]{1,500})\}\}"
)


#: A line that starts a block of its own: a heading, a list item, a quote, a
#: table row.
_BLOCK_LINE = re.compile(r"^(?:#{1,6}\s|[-*+]\s|\d+[.)]\s|>|\|)")
#: A block that already ends its sentence needs no separator after it.
_BLOCK_ENDED = re.compile(r"[.!?:;,…·)\]\"'”’]$")


def join_blocks(text: str, strip=lambda line: line, limit: int | None = None) -> str:
    """A note's or document's lines as one line of prose, its blocks kept apart.

    INBOX 464: a preview that joins every line with a space reads a heading
    and the list under it as one run-on sentence, "Goals Ship the notebook
    redesign Cut travel spend by 15% Risks The hiring freeze...". A boundary
    between blocks (a heading, a list item, a quote, or a blank line) whose
    first half ends without a stop gets the app's dot separator, the one the
    facts lines use; a block that ends its own sentence is followed by a
    space. Lines inside one paragraph (hard-wrapped prose) are joined with a
    space, so an imported file wrapped at 80 columns does not grow dots in
    the middle of its sentences. `strip` cleans one line (its markers) after
    its kind is read; `limit` stops reading once that many characters are
    in, so a long document is not walked to its end for a 240-char preview.
    """
    out: list[str] = []
    size = 0
    gap = prev_block = False
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            gap = True
            continue
        block = bool(_BLOCK_LINE.match(line))
        line = strip(line).strip()
        if not line:
            continue
        if out:
            boundary = gap or block or prev_block
            out.append(" · " if boundary and not _BLOCK_ENDED.search(out[-1]) else " ")
        out.append(line)
        size += len(line)
        gap, prev_block = False, block
        if limit is not None and size > limit:
            break
    return "".join(out)


#: The marks a line opens with, and a drawn table's or code fence's own lines.
_LINE_MARKS = re.compile(rf"^(?:#{{1,6}}(?:[ \t]|$)|>[ \t]?|(?:[-*+]|\d{{1,3}}[.)])(?:[ \t]{task_line.BOX})?(?:[ \t]|$)|\|)+")


def bare_line(line: str) -> str:
    """One line's own words: its heading, list, box or quote marks off, its links and emphasis read."""
    return strip_inline_markdown(wiki_plain(_LINE_MARKS.sub("", line.strip()))).strip()


#: A picture's `|` options in its alt (`![A river|300|right](url)`): a width in
#: pixels (or `300x200`) and left, centre or right. Not words.
_IMAGE_OPTION = re.compile(r"\d{1,4}(?:x\d{1,4})?|left|centre|center|right|wrap", re.IGNORECASE)
_IMAGE_ALT_GROUP = 7  # the `!\[(...)\]` group of _INLINE_MD


def _picture_words(alt: str) -> str:
    """A picture's alt as the words it says: the caption written after its
    options when there is one, else its name (image-layout.js
    `imageOptionsFromAlt`, so the preview and the picture agree)."""
    name, *rest = alt.split("|")
    caption = [p.strip() for p in rest if p.strip() and not _IMAGE_OPTION.fullmatch(p.strip())]
    return " ".join(caption) or name.strip()


#: `![[Title]]`: a diagram written into a document (documents-mermaid.js). Not a block embed (`#^id`) and not a file (`.png`).
_EMBED = re.compile(r"!\[\[([^\]\n|#]{1,300})\]\]")


def readable_embeds(text: str) -> str:
    """An embed of a note, board or diagram as its title for a preview (dgbt-1109 12: the Library printed
    "!Diagram 2026-11-09 19:11"). The title alone: the text cannot say which of the three it names. A picture is left alone."""

    def label(m: re.Match) -> str:
        title = m.group(1).strip(" \t")
        return m.group(0) if not title or re.search(r"\.\w{2,5}$", title) else title

    return _EMBED.sub(label, text)


def strip_inline_markdown(text: str) -> str:
    """A note's text as plain words: bold/italic/strike/code markers gone,
    an image or link reduced to its alt/link text (a picture's width and
    alignment dropped). Markers only: block structure (headings,
    blockquotes, wiki-links) is each caller's own concern, since callers
    disagree on what to do with those."""

    def plain(m: re.Match) -> str:
        if m.lastindex != _IMAGE_ALT_GROUP:
            return next(g for g in m.groups() if g is not None)
        #: A picture written right against words ("a picture.![pic.png](u)") would run its name into them
        #: ("picture.pic.png"): its words keep a space from a neighbour that is not already one.
        words = _picture_words(m.group(m.lastindex))
        before = text[m.start() - 1 : m.start()] if m.start() else " "
        after = text[m.end() : m.end() + 1] or " "
        return (" " if words and not before.isspace() else "") + words + (" " if words and not after.isspace() else "")

    return _INLINE_MD.sub(plain, text)


def content_for_entry(entry: Entry, text: str) -> str | None:
    """`text` (from a past version) in the form this note stores its text in
    now: ciphertext when it is private, plain when it is not. None when that
    needs the vault and it is locked. A version written while the note was in
    the other state would otherwise put ciphertext in a note anyone reads, or
    plain text in a private one."""
    from tessellate.core import crypto, vault

    if bool(entry.is_private) == crypto.is_encrypted(text):
        return text
    key = vault.key()
    if key is None:
        return None
    return crypto.encrypt(key, text) if entry.is_private else crypto.decrypt(key, text)


WIKI_LINK = re.compile(r"\[\[([^\[\]]{1,120})\]\]")


def wiki_target(inner: str) -> str:
    """The note a `[[Target|Shown]]` names: the part before the first `|`.

    The part after the bar is only what is drawn. One definition, because
    several readers (`sync_wiki_links`, a document's backlinks, a note's
    references row) each used to decide for themselves and gave different
    answers for the same text.
    """
    return (inner or "").split("|", 1)[0].strip()


#: `#^id` names a block, which is not words; a `#` against a word names a part ("C# notes" and "Issue #12" do not).
_BLOCK_PART = re.compile(r"(?<=[^\s#])#\^[A-Za-z0-9-]+$")
_PART = re.compile(r"(?<=[^\s#])#(?=[^\s#])")


def wiki_shown(inner: str) -> str:
    """The words a `[[Target|Shown]]` draws: the part after the bar, else the target, its part after it."""
    target, bar, shown = (inner or "").partition("|")
    said = shown.strip() if bar else ""
    return said or _PART.sub(" > ", _BLOCK_PART.sub("", target.strip()).removeprefix("#"))


#: Bidi embedding, override and isolate controls: they reorder what follows on
#: screen, so a label could read differently from the note (audit 1029 N20).
_BIDI_CONTROLS = re.compile("[\u202a-\u202e\u2066-\u2069]")


def strip_bidi(text: str) -> str:
    """`text` without bidi controls, for anything shown as a label."""
    return _BIDI_CONTROLS.sub("", text or "")


#: A note, board, map or section shown in place (`unpictured` has taken the pictures and files).
_SHOWN_IN_PLACE = re.compile(r"!\[\[([^\]\n|]{1,300})(?:\|([^\]\n]{0,200}))?\]\]")


def _embed_name(match: re.Match) -> str:
    """What an embed is called (L-ui-modernisation-9200): the words after its bar unless they are a width, else its
    target without a block's id (shell-reminders.js `wikiLinks.unpictured`)."""
    alias = (match.group(2) or "").strip()
    return alias if alias and not alias.isdigit() else match.group(1).split("#^")[0].strip()


def embeds_named(text: str) -> str:
    """`text` with each `![[embed]]` as the name of what it shows, never the raw mark."""
    return _SHOWN_IN_PLACE.sub(_embed_name, text)


def embed_only(line: str) -> str | None:
    """What a line that is only an embed of a note, board or section is called; None for any other line, pictures and files included."""
    line = line.strip()
    return embeds_named(line) if _SHOWN_IN_PLACE.fullmatch(line) and not FILE_SHOWN.fullmatch(line) else None


def wiki_plain(text: str) -> str:
    """Some text with each `[[link]]` and `![[embed]]` replaced by the words it
    draws, bidi controls dropped (it builds previews)."""
    text = embeds_named(unpictured(strip_bidi(text)))
    return WIKI_LINK.sub(lambda match: wiki_shown(match.group(1)), text)


def preview(text: str, length: int = 60) -> str:
    """A short, readable version of a note for link chips and lists.

    The [[link]] syntax is scaffolding rather than content, so a preview shows
    the words without the brackets, seeing "[[bread proving]]" on a link chip
    that already means "linked to bread proving" is just noise.
    """
    from tessellate.entry.properties import strip as strip_properties

    plain = strip_inline_markdown(wiki_plain(strip_properties(text or "").lstrip()))
    return plain if len(plain) <= length else plain[: length - 1] + "…"
