"""A .docx in the shape Word itself writes: a contents list, captions, references, citations, notes, an index, sources.

Each field is written the way Word leaves it: nested (`PAGEREF` in the contents), over several paragraphs with its end
in one of its own, as `w:fldSimple`, and inside the boxes Word draws round a citation.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

NS = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
)
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
BIB = "http://schemas.openxmlformats.org/officeDocument/2006/bibliography"


def _char(kind: str) -> str:
    return f'<w:r><w:fldChar w:fldCharType="{kind}"/></w:r>'


def _code(instr: str) -> str:
    return f'<w:r><w:instrText xml:space="preserve"> {instr} </w:instrText></w:r>'


def run(text: str) -> str:
    return f'<w:r><w:rPr><w:noProof/></w:rPr><w:t xml:space="preserve">{text}</w:t></w:r>'


def field(instr: str, shown: str) -> str:
    return _char("begin") + _code(instr) + _char("separate") + shown + _char("end")


def para(style: str, inner: str) -> str:
    props = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f'<w:p w:rsidR="00A">{props}{inner}</w:p>'


def box(props: str, inner: str) -> str:
    return f"<w:sdt><w:sdtPr>{props}</w:sdtPr><w:sdtContent>{inner}</w:sdtContent></w:sdt>"


def mark(number: int, name: str, inner: str) -> str:
    return f'<w:bookmarkStart w:id="{number}" w:name="{name}"/>{inner}<w:bookmarkEnd w:id="{number}"/>'


def _contents() -> str:
    def line(anchor: str, words: str, page: str) -> str:
        number = field(f"PAGEREF {anchor} \\h", run(page))
        return f'<w:hyperlink w:anchor="{anchor}">{run(words)}<w:r><w:tab/></w:r>{number}</w:hyperlink>'

    toc = para("TOCHeading", run("Contents"))
    toc += para("TOC1", _char("begin") + _code('TOC \\o "1-3" \\h \\z \\u') + _char("separate") + line("_Toc1", "Introduction", "1"))
    toc += para("TOC1", line("_Toc2", "Method", "2")) + para("", _char("end"))
    figures = para("TableofFigures", field('TOC \\h \\z \\c "Figure"', line("_Toc9", "Figure 1 A tawny owl", "2")))
    return box('<w:docPartObj><w:docPartGallery w:val="Table of Contents"/></w:docPartObj>', toc) + figures


def _body(tracked: str) -> str:
    cited = box('<w:id w:val="-5"/><w:citation/>', field("CITATION Smi20 \\p 12-14 \\l 1033 ", run(" (Smith, 2020, pp. 12-14)")))
    both = box("<w:citation/>", field("CITATION Wor19 \\l 2057  \\m Smi20", run("(World Health Organization, 2019; Smith, 2020)")))
    entry = _char("begin") + _code('XE "birds:owls"') + _char("end")
    note = '<w:r><w:rPr><w:rStyle w:val="FootnoteReference"/></w:rPr><w:footnoteReference w:id="2"/></w:r>'
    there = f'<w:hyperlink w:anchor="_Ref777">{run("the owl")}</w:hyperlink>'
    simple = f'<w:fldSimple w:instr=" SEQ Figure \\* ARABIC ">{run("1")}</w:fldSimple>'
    figure = f'<w:bookmarkStart w:id="9" w:name="_Toc9"/>{mark(1, "_Ref777", run("Figure ") + simple)}{run(" A tawny owl")}<w:bookmarkEnd w:id="9"/>'
    table = mark(4, "_Ref888", run("Table ") + field("SEQ Table \\* ARABIC", run("1"))) + run(": Hours slept")
    sources = para("Bibliography", _char("begin") + _code("BIBLIOGRAPHY") + _char("separate") + run("Smith, J. A. (2020). ..."))
    sources += para("Bibliography", run("World Health Organization. (2019). ...")) + para("", _char("end"))
    return "".join(
        [
            _contents(),
            para("Heading1", mark(2, "_Toc1", run("Introduction"))),
            para(
                "",
                run("Owls") + entry + run(" hunt at night") + cited + run(". As ") + field("REF _Ref777 \\h", run("Figure 1")) + run(" and ")
                + field("REF _Ref888 \\h", run("Table 1")) + run(" or ") + there + run(" show") + note + run(", and more ") + both + run(". Seen on ")
                + field('DATE \\@ "d MMMM yyyy"', run("3 May 2026")) + run(".") + tracked,
            ),
            para("Caption", figure),
            para("Caption", table),
            para("Caption", run("Equation ") + field("SEQ Equation \\* ARABIC", run("1"))),
            para("", field('INDEX \\c "2" \\z "1033"', run("birds"))),
            para("Heading1", run("Bibliography")) + box("<w:bibliography/>", sources),
        ]
    )


SOURCES = (
    f'<b:Sources SelectedStyle="\\MLASeventhEditionOfficeOnline.xsl" StyleName="MLA" Version="7" xmlns:b="{BIB}" xmlns="{BIB}">'
    "<b:Source><b:Tag>Smi20</b:Tag><b:SourceType>JournalArticle</b:SourceType><b:Guid>{A}</b:Guid><b:Author><b:Author><b:NameList><b:Person>"
    "<b:Last>Smith</b:Last><b:Middle>Anne</b:Middle><b:First>Jane</b:First></b:Person></b:NameList></b:Author></b:Author>"
    "<b:Title>Night flight</b:Title><b:JournalName>Birds &amp; Co</b:JournalName><b:Year>2020</b:Year><b:Month>May</b:Month>"
    "<b:Pages>4-9</b:Pages><b:Volume>12</b:Volume><b:Issue>3</b:Issue></b:Source>"
    "<b:Source><b:Tag>Wor19</b:Tag><b:SourceType>InternetSite</b:SourceType><b:Author><b:Author><b:Corporate>World Health Organization"
    "</b:Corporate></b:Author></b:Author><b:Title>Sleep</b:Title><b:InternetSiteTitle>WHO</b:InternetSiteTitle><b:Year>2019</b:Year>"
    "<b:YearAccessed>2026</b:YearAccessed><b:MonthAccessed>12</b:MonthAccessed><b:DayAccessed>1</b:DayAccessed>"
    "<b:URL>https://who.int/sleep</b:URL></b:Source></b:Sources>"
)

#: What those fields are here, from the first line to the last.
LINES = """[TOC]

[List of figures]

# Introduction

Owls%%index: birds, owls%% hunt at night [@Smi20, pp. 12-14]. As [[#^fig-a-tawny-owl]] and [[#^tab-hours-slept]] or [[#^fig-a-tawny-owl|the owl]] show[^1], and more [@Wor19][@Smi20]. Seen on 3 May 2026.

Figure: A tawny owl ^fig-a-tawny-owl

Table: Hours slept ^tab-hours-slept

Equation 1

[Index]

# Bibliography

[@Smi20]: Smith, Jane Anne (2020-05). "Night flight". In Birds & Co, 12(3), 4-9.
[@Wor19]: World Health Organization (2019). "Sleep". WHO. <https://who.int/sleep>. Accessed 2026-12-01.

[^1]: See [this page](https://example.com/p)."""


def _rels(inner: str) -> str:
    return f'<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{inner}</Relationships>'


def write(path: Path, tracked: bool = False) -> Path:
    """The file, with an insertion to accept or reject when `tracked`."""
    added = f'<w:ins w:id="7" w:author="Bo" w:date="2026-10-01T00:00:00Z">{run(" Added.")}</w:ins>' if tracked else ""
    main = "application/vnd.openxmlformats-officedocument.wordprocessingml"
    kinds = {"document": "document.main", "styles": "styles", "footnotes": "footnotes"}
    named = [("Heading1", "heading 1"), ("Caption", "caption"), ("TOCHeading", "TOC Heading"), ("TOC1", "toc 1"), ("Bibliography", "Bibliography")]
    styles = "".join(f'<w:style w:type="paragraph" w:styleId="{key}"><w:name w:val="{name}"/></w:style>' for key, name in named)
    #: Heading 1 as somebody set it in Word's own Styles pane.
    styles = styles.replace('<w:name w:val="heading 1"/>', '<w:name w:val="heading 1"/><w:rPr><w:color w:val="8A3B12"/><w:sz w:val="40"/></w:rPr>')
    note = f'<w:r><w:footnoteRef/></w:r>{run(" See ")}<w:hyperlink r:id="rId1">{run("this page")}</w:hyperlink>{run(".")}'
    parts = {
        "[Content_Types].xml": '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        + "".join(f'<Override PartName="/word/{part}.xml" ContentType="{main}.{kind}+xml"/>' for part, kind in kinds.items())
        + "</Types>",
        "_rels/.rels": _rels(f'<Relationship Id="rId1" Type="{REL}/officeDocument" Target="word/document.xml"/>'),
        "word/document.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:document {NS}><w:body>{_body(added)}<w:sectPr/></w:body></w:document>',
        "word/_rels/document.xml.rels": _rels(
            f'<Relationship Id="rId1" Type="{REL}/styles" Target="styles.xml"/><Relationship Id="rId2" Type="{REL}/footnotes" Target="footnotes.xml"/>'
            f'<Relationship Id="rId3" Type="{REL}/customXml" Target="../customXml/item1.xml"/>'
        ),
        "word/_rels/footnotes.xml.rels": _rels(f'<Relationship Id="rId1" Type="{REL}/hyperlink" Target="https://example.com/p" TargetMode="External"/>'),
        "word/styles.xml": f"<w:styles {NS}>{styles}</w:styles>",
        "word/footnotes.xml": f'<w:footnotes {NS}><w:footnote w:type="separator" w:id="-1">{para("", "<w:r><w:separator/></w:r>")}</w:footnote>'
        f'<w:footnote w:id="2">{para("", note)}</w:footnote></w:footnotes>',
        "customXml/item1.xml": SOURCES,
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, text in parts.items():
            archive.writestr(name, text)
    return path
