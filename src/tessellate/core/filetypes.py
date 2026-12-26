"""What kind of file a document is, and what that changes.

A document used to be markdown and only markdown. Asked for directly: the
editor should handle code as well, with "code lines as well as language
detection and ctrl + / commenting or equivalent as well as indenting and
dedenting", the type should be changeable, and a new document should be
creatable "of any filetype though it should default to md".

So a document now carries a `file_type`, a bare extension without the dot
("md", "py", "sql"), and this module is the one place that says what each one
means. It is deliberately small data rather than a class hierarchy: everything
that varies by type is a label, a comment token, an indent width and whether
the preview button does anything.

**The frontend needs this same table**, because indenting and comment-toggling
happen on keystrokes and cannot wait for a round trip. It is served by
`GET /documents/file-types` rather than duplicated into `app.js`, a second
copy is a second thing to update, and the failure mode of them disagreeing is
Ctrl+/ inserting the wrong comment marker into someone's file.
"""

from __future__ import annotations

from dataclasses import dataclass

from tessellate.core import runtable

from tessellate.core.validation_copy import Said

#: What a document is when nobody has said otherwise. Markdown, by direct
#: instruction: this app is a notebook first, and every document that existed
#: before file types did is one of these.
DEFAULT_FILE_TYPE = "md"


@dataclass(frozen=True)
class FileType:
    """One selectable document type.

    `line_comment` is what Ctrl+/ inserts. `block_comment` is the fallback for
    the handful of types that have no line-comment form at all, HTML, XML,
    CSS: where toggling a line means wrapping it rather than prefixing it,
    and a prefix would produce a file that no longer parses.

    `indent` is a string, not a width: a tab-indented language wants a real
    tab, and storing "how many spaces" makes that unrepresentable.
    """

    ext: str
    label: str
    line_comment: str = ""
    block_comment: tuple[str, str] | None = None
    indent: str = "  "
    #: Whether the rendered-preview pane means anything for this type. Only
    #: markdown renders; showing a Preview button that produces a wall of
    #: escaped source for a .py file is a control that lies about what it does.
    previewable: bool = False
    #: Which heading the picker lists it under (INBOX 1482): the table is
    #: ordered so each group is one run, and the picker draws a heading
    #: wherever this changes. "Documents" is what you write in, "Data" is
    #: structured text, "Code" is everything with a language mode.
    group: str = "Code"
    #: A Phosphor glyph name, drawn at the row's start. The bundled font has
    #: a file glyph for the common languages; the rest share `file-code`.
    icon: str = "file-code"


#: Ordered as it is offered in the picker: the notebook's own formats first,
#: then prose, then the code types alphabetically by label. Not sorted
#: programmatically: "the ones you will actually pick" is not alphabetical,
#: and a picker whose first entry is ".c" for a note-taking app is wrong.
FILE_TYPES: tuple[FileType, ...] = (
    FileType("md", "Markdown", line_comment="", block_comment=("<!-- ", " -->"), previewable=True, group="Documents", icon="file-md"),
    FileType("txt", "Plain text", group="Documents", icon="file-txt"),
    #: 1546 D5: a Mermaid diagram is a document, so history, versions, search, links, the
    #: bin and export come with it. Not `previewable` (that is markdown's); the editor
    #: draws its picture beside the source itself (documents.js `docViewAllowed`).
    FileType("mmd", "Diagram", line_comment="%%", group="Documents", icon="flow-arrow"),
    FileType("csv", "CSV", line_comment="#", group="Data", icon="file-csv"),
    FileType("json", "JSON", line_comment="//", group="Data", icon="brackets-curly"),
    FileType("yaml", "YAML", line_comment="#", group="Data", icon="list-bullets"),
    FileType("toml", "TOML", line_comment="#", group="Data", icon="sliders-horizontal"),
    FileType("ini", "INI", line_comment=";", group="Data", icon="file-ini"),
    FileType("xml", "XML", line_comment="", block_comment=("<!-- ", " -->"), group="Data", icon="brackets-angle"),
    FileType("bash", "Bash", line_comment="#", icon="terminal-window"),
    FileType("c", "C", line_comment="//", block_comment=("/* ", " */"), indent="    ", icon="file-c"),
    FileType("cpp", "C++", line_comment="//", block_comment=("/* ", " */"), indent="    ", icon="file-cpp"),
    FileType("cs", "C#", line_comment="//", block_comment=("/* ", " */"), indent="    ", icon="file-c-sharp"),
    FileType("css", "CSS", line_comment="", block_comment=("/* ", " */"), icon="file-css"),
    #: A patch has no comment syntax: a line starting `#` is context to `git
    #: apply`, so Ctrl+/ inserts nothing rather than corrupting the hunk.
    FileType("diff", "Diff", icon="git-diff"),
    #: No extension at all: `normalise("Dockerfile")` lowercases the whole
    #: name, which is this key.
    FileType("dockerfile", "Dockerfile", line_comment="#", icon="package"),
    FileType("go", "Go", line_comment="//", indent="\t"),
    FileType("html", "HTML", line_comment="", block_comment=("<!-- ", " -->"), icon="file-html"),
    FileType("java", "Java", line_comment="//", indent="    ", icon="coffee"),
    FileType("js", "JavaScript", line_comment="//", block_comment=("/* ", " */"), icon="file-js"),
    FileType("kt", "Kotlin", line_comment="//", indent="    "),
    #: L-documents-290: source files that used to import as plain prose. Coloured since L-documents-2127 (Makefile, Environment file and Vue borrow a neighbour's mode), GraphQL alone is plain monospace;
    #: each is a code file: its lines, its comment key and its indent are right.
    FileType("lua", "Lua", line_comment="--", indent="  "),
    FileType("makefile", "Makefile", line_comment="#", indent="\t", icon="package"),
    FileType("pl", "Perl", line_comment="#", indent="    "),
    FileType("ps1", "PowerShell", line_comment="#", indent="    ", icon="terminal-window"),
    FileType("proto", "Protocol Buffers", line_comment="//", indent="  "),
    FileType("scala", "Scala", line_comment="//", block_comment=("/* ", " */"), indent="  "),
    FileType("graphql", "GraphQL", line_comment="#", indent="  "),
    FileType("vue", "Vue", line_comment="", block_comment=("<!-- ", " -->"), indent="  ", icon="file-html"),
    FileType("env", "Environment file", line_comment="#", indent=""),
    FileType("php", "PHP", line_comment="//", indent="    "),
    FileType("py", "Python", line_comment="#", indent="    ", icon="file-py"),
    FileType("r", "R", line_comment="#"),
    FileType("rb", "Ruby", line_comment="#", icon="diamond"),
    FileType("rs", "Rust", line_comment="//", indent="    ", icon="file-rs"),
    FileType("sql", "SQL", line_comment="--", block_comment=("/* ", " */"), indent="    ", icon="file-sql"),
    #: Brief 69 (D6): an SVG previews in the run panel; it edits as XML.
    FileType("svg", "SVG", line_comment="", block_comment=("<!-- ", " -->"), icon="file-svg"),
    #: Indented Sass and Stylus: no braces, so Emmet's `sass` and `stylus` forms (coloured by CodeMirror's sass and stylus modes since L-documents-2127).
    FileType("sass", "Sass", line_comment="//", indent="  "),
    FileType("styl", "Stylus", line_comment="//", indent="  "),
    FileType("swift", "Swift", line_comment="//", indent="    "),
    FileType("ts", "TypeScript", line_comment="//", block_comment=("/* ", " */"), icon="file-ts"),
    FileType("vbs", "VBScript", line_comment="'", indent="    "),
    FileType("vb", "Visual Basic", line_comment="'", indent="    "),
)

_BY_EXT = {ft.ext: ft for ft in FILE_TYPES}

#: Extensions that are really another type's file. Kept apart from FILE_TYPES
#: so the picker offers one entry per language rather than five spellings of
#: the same one, while `normalise` still accepts whatever a filename carried.
ALIASES = {
    "markdown": "md",
    "text": "txt",
    "log": "txt",
    "tsv": "csv",
    "yml": "yaml",
    "cfg": "ini",
    "sh": "bash",
    "zsh": "bash",
    "h": "c",
    "hpp": "cpp",
    "cc": "cpp",
    "mjs": "js",
    "cjs": "js",
    "jsx": "js",
    "tsx": "ts",
    "htm": "html",
    "scss": "css",
    #: Less and SCSS open as CSS (braces and semicolons, so their rules,
    #: comments and Emmet shorthands work). Indented Sass and Stylus are types
    #: of their own (L-documents-76): Emmet writes them without braces.
    "less": "css",
    "stylus": "styl",
    "patch": "diff",
    "mts": "ts",
    "cts": "ts",
    "ipynb": "json",
    "gql": "graphql",
    "mk": "makefile",
    "psm1": "ps1",
    "pm": "pl",
}


def spellings(ext: str) -> frozenset[str]:
    """Every extension that names this type: its own and its aliases (`tsx` for `ts`)."""
    return frozenset({ext, *(a for a, target in ALIASES.items() if target == ext)})


def normalise(value: str | None) -> str:
    """Any spelling of a type into a known one, or the default.

    Accepts a bare extension, one with a leading dot, or a whole filename, 
    all three turn up: the picker sends "py", an import sends ".py", and a
    filename is what a drag-and-drop has. Unknown types fall back to the
    default rather than raising, because the alternative is a document that
    cannot be opened because of a field describing how to open it.
    """
    return _resolve(value) or DEFAULT_FILE_TYPE


def _resolve(value: str | None) -> str | None:
    """The known extension a spelling names, or None for an unknown one."""
    text = (value or "").strip().lower()
    if not text:
        return None
    if "." in text:
        text = text.rsplit(".", 1)[-1]
    text = ALIASES.get(text, text)
    return text if text in _BY_EXT else None


def require(value: str) -> str:
    """`normalise`, but an unknown type raises ValueError naming the valid ones.

    A request that sets a type must not have it coerced to markdown unseen
    (audit 1031 DC8: `exe` and `../../etc` both became `md`)."""
    known = _resolve(value)
    if known is None:
        raise Said(f"Unknown file type. Use one of: {', '.join(sorted(_BY_EXT))}.")
    return known


def is_code(value: str | None) -> bool:
    """A file the Library names by its lines and shows as source: not the
    rendered markdown and not a diagram (the one rule `docSizeText` draws)."""
    ft = get(value)
    return not ft.previewable and ft.ext != "mmd"


#: **How long a document may be, by what it is** (L-documents-291). Prose is the one cap the app always had;
#: a code file is its own, larger limit, because real source files pass 500,000 characters (a bundled script, a
#: data module) and the editor holds them. The client mirrors both in `documents-file-kind.js`
#: (`DOC_MAX_CHARS`); `tests/test_document_limits_291.py` keeps the two equal.
MAX_PROSE_CHARS = 500_000
MAX_CODE_CHARS = 2_000_000


def max_chars(value: str | None) -> int:
    """The most characters a document of this type may hold: the code limit for what `is_code` names."""
    return MAX_CODE_CHARS if is_code(value) else MAX_PROSE_CHARS


def code_lines(content: str | None) -> int:
    """Lines as the status bar counts them: a last newline ends a line."""
    text = content or ""
    return text.count("\n") + (0 if text.endswith("\n") else 1) if text else 0


def code_preview(content: str | None, limit: int = 240, rows: int = 6) -> str:
    """The first lines of a file as written (newlines, indentation and comment
    marks kept), for a card drawn in monospace. Blank lines at the top go."""
    lines = (content or "").lstrip("\n").split("\n")[:rows]
    text = "\n".join(line.rstrip() for line in lines).rstrip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def get(value: str | None) -> FileType:
    """The FileType for any spelling, never None."""
    return _BY_EXT[normalise(value)]


def as_dicts() -> list[dict]:
    """The whole table, for the frontend. Order preserved: the picker's
    order is a decision (see FILE_TYPES) and sorting it client-side would
    quietly undo it."""
    return [
        {
            "ext": ft.ext,
            "label": ft.label,
            "line_comment": ft.line_comment,
            "block_comment": list(ft.block_comment) if ft.block_comment else None,
            "indent": ft.indent,
            "previewable": ft.previewable,
            "group": ft.group,
            "icon": ft.icon,
            "run": runtable.row(ft.ext),
        }
        for ft in FILE_TYPES
    ]
