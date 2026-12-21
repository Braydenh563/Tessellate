// documents-code-css.js: CSS and HTML completion tables, Emmet expansion and bracket helpers.
// Split out of documents-code.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

// DOC-COMPLETE-BEGIN (tests/test_code_completion.py runs this region in node)
//: The element names of HTML's living standard (and `svg`), which is the test
//: for whether a bare word on its own line is an element being written or a
//: word of the page's text. Emmet itself would expand any word into a tag.
const DOC_HTML_TAGS = new Set((
  "a abbr address area article aside audio b base bdi bdo blockquote body br button canvas caption " +
  "cite code col colgroup data datalist dd del details dfn dialog div dl dt em embed fieldset figcaption " +
  "figure footer form h1 h2 h3 h4 h5 h6 head header hgroup hr html i iframe img input ins kbd label " +
  "legend li link main map mark menu meta meter nav noscript object ol optgroup option output p picture " +
  "pre progress q rp rt ruby s samp script search section select slot small source span strong style " +
  "sub summary sup table tbody td template textarea tfoot th thead time title tr track u ul var video wbr svg"
).split(" "));

//: CSS's named colours, for any property whose value is a colour. Emmet's
//: table gives `color` a `#000` placeholder and no names.
const DOC_CSS_COLORS = (
  "transparent currentcolor aliceblue antiquewhite aqua aquamarine azure beige bisque black " +
  "blanchedalmond blue blueviolet brown burlywood cadetblue chartreuse chocolate coral cornflowerblue " +
  "cornsilk crimson cyan darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey darkkhaki " +
  "darkmagenta darkolivegreen darkorange darkorchid darkred darksalmon darkseagreen darkslateblue " +
  "darkslategray darkslategrey darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue " +
  "firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray green greenyellow " +
  "grey honeydew hotpink indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon " +
  "lightblue lightcoral lightcyan lightgoldenrodyellow lightgray lightgreen lightgrey lightpink " +
  "lightsalmon lightseagreen lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime " +
  "limegreen linen magenta maroon mediumaquamarine mediumblue mediumorchid mediumpurple mediumseagreen " +
  "mediumslateblue mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream mistyrose " +
  "moccasin navajowhite navy oldlace olive olivedrab orange orangered orchid palegoldenrod palegreen " +
  "paleturquoise palevioletred papayawhip peachpuff peru pink plum powderblue purple rebeccapurple red " +
  "rosybrown royalblue saddlebrown salmon sandybrown seagreen seashell sienna silver skyblue slateblue " +
  "slategray slategrey snow springgreen steelblue tan teal thistle tomato turquoise violet wheat white " +
  "whitesmoke yellow yellowgreen"
).split(" ");

//: The properties whose value is, or may begin with, a colour.
const DOC_CSS_COLOR_PROPERTY = /(^|-)color$|^(fill|stroke|background|border(-(top|right|bottom|left))?|outline|text-decoration|column-rule)$/;

//: The four every property takes, offered last.
const DOC_CSS_GLOBALS = ["inherit", "initial", "unset", "revert"];

//: **What Emmet's table is missing, and what in it is dead.** Its rows are
//: the abbreviations it expands, not a reference, so it predates `sticky`,
//: `flow-root` and `fit-content`, has no list at all for `width` or
//: `font-size`, and still carries IE's `hand` cursor and the pre-standard
//: `lr-tb` writing modes. Measured against its 2.4.11 table; each row here is
//: added after that property's own.
const DOC_CSS_VALUES_EXTRA = {
  position: "sticky",
  display: "flow-root",
  cursor: "grab grabbing not-allowed wait progress context-menu copy alias zoom-in zoom-out col-resize row-resize ew-resize ns-resize none",
  overflow: "clip",
  "overflow-x": "clip",
  "overflow-y": "clip",
  "overflow-wrap": "normal break-word anywhere",
  "word-break": "break-word",
  "white-space": "break-spaces",
  "text-align": "start end",
  "font-size": "xx-small x-small small medium large x-large xx-large smaller larger",
  "font-weight": "100 200 300 400 500 600 700 800 900",
  "font-family": "system-ui ui-sans-serif ui-serif ui-monospace",
  "line-height": "normal",
  "writing-mode": "horizontal-tb vertical-rl vertical-lr",
  "object-fit": "fill contain cover none scale-down",
  "object-position": "center top bottom left right",
  "pointer-events": "auto none",
  "user-select": "auto text all",
  "scroll-behavior": "auto smooth",
  isolation: "auto isolate",
  "mix-blend-mode": "normal multiply screen overlay darken lighten difference",
  "place-items": "center start end stretch",
  "place-content": "center start end stretch space-between space-around space-evenly",
  "transition-timing-function": "linear ease ease-in ease-out ease-in-out step-start step-end",
  "transition-property": "all none opacity transform",
  "animation-fill-mode": "none",
  "background-repeat": "repeat",
  "background-size": "auto",
  "background-position": "center top bottom left right",
  "list-style-type": "none",
  "list-style": "none",
  "table-layout": "auto",
  "aspect-ratio": "auto",
  "will-change": "auto transform opacity scroll-position",
  "z-index": "auto",
  flex: "none auto",
  border: "none",
  outline: "none",
  content: "none",
  gap: "normal",
  "row-gap": "normal",
  "column-gap": "normal",
  "grid-template-columns": "none subgrid",
  "grid-template-rows": "none subgrid",
  ...Object.fromEntries(["top", "right", "bottom", "left", "margin", "margin-top", "margin-right", "margin-bottom", "margin-left"].map((p) => [p, "auto"])),
  ...Object.fromEntries(["width", "height", "min-width", "min-height", "inline-size", "block-size"].map((p) => [p, "auto fit-content max-content min-content"])),
  ...Object.fromEntries(["max-width", "max-height"].map((p) => [p, "none fit-content max-content min-content"])),
};

const DOC_CSS_VALUES_DEAD = new Set(["time", "hand", "no-clip", "lr-tb", "lr-bt", "rl-tb", "rl-bt", "tb-rl", "tb-lr", "bt-lr", "bt-rl"]);

//: Emmet's snippet table for "markup" or "stylesheet", resolved once per
//: bundle: it is read on every keystroke that could be an abbreviation.
const docEmmetSnippetCache = new Map();

function docEmmetSnippets(E, type) {
  const cached = docEmmetSnippetCache.get(type);
  if (cached?.E === E) return cached.snippets;
  const snippets = E.resolveConfig({ type }).snippets;
  docEmmetSnippetCache.set(type, { E, snippets });
  return snippets;
}

//: Whether `abbr` reads as an abbreviation someone meant, rather than a word
//: Emmet would happily make a tag of. Markup: it starts with an element name,
//: one of Emmet's own snippet names (`link:css`, `!`), or an operator that
//: only means Emmet (`.card`, `#main`, `(`, `[`, `{`). CSS: one of Emmet's
//: shorthands of two letters or more that expand to a declaration with a
//: value (`df`, `bgc`, `m10`, `p10-20`). A property name being typed (`col`,
//: `pos`, the start of the property it becomes) is left to the language's
//: own list, which does it better, and so is anything Emmet can only turn
//: into an empty `columns: ;`.
function docEmmetIntended(abbr, syntax, E, anywhere = false) {
  if (!abbr || /^\d/.test(abbr)) return false;
  if (syntax === "css" || syntax === "sass" || syntax === "stylus") {
    if (abbr.length < 2 || !/^[a-z]/i.test(abbr)) return false;
    let out = "";
    try {
      out = E.expand(abbr, syntax === "css" ? { type: "stylesheet" } : { type: "stylesheet", syntax });
    } catch {
      return false;
    }
    //: CSS ends in `;`; indented Sass is `name: value`, Stylus `name value`.
    const declaration = { css: /^([a-z-]+): (.+);$/, sass: /^([a-z-]+): (.+)$/, stylus: /^([a-z-]+) (.+)$/ }[syntax].exec(out);
    return Boolean(declaration) && !declaration[1].startsWith(abbr.toLowerCase());
  }
  //: XML has no vocabulary to check a name against, so on typing only an
  //: operator says "Emmet" (`item>name`, `row*3`); Tab on a bare name is a
  //: request and makes the pair.
  if (syntax === "xml") {
    if (!/^[a-zA-Z_]/.test(abbr)) return false;
    return anywhere || /[>+*^[{(]/.test(abbr);
  }
  const snippets = docEmmetSnippets(E, "markup");
  const name = (/^[a-zA-Z][\w-]*(?::[\w-]+)*/.exec(abbr) || [""])[0];
  //: JSX: an HTML element or a component (a capital), never `!`, which is a
  //: whole page and has no place inside a component.
  if (!name) return syntax === "jsx" ? /^[.#([]/.test(abbr) : /^[.#!([{]/.test(abbr);
  if (syntax === "jsx" && /^[A-Z]/.test(name)) return true;
  return DOC_HTML_TAGS.has(name.toLowerCase()) || (syntax === "html" && Object.hasOwn(snippets, name));
}

//: The abbreviation that ends at column `col` of `line`, as `{ abbr, start,
//: end }` in the line's own columns, or null. `end` can pass `col`: the
//: closers `closeBrackets` typed ahead of the caret (`a[href|]`) are part of
//: what was written, and Emmet's `lookAhead` takes them in.
//:
//: **Where, as well as what.** On typing (`anywhere` false) an abbreviation
//: is offered only where markup starts a line or follows a tag (`<p>ul>li`),
//: and in CSS only where a declaration starts; mid-sentence in a paragraph,
//: every "a" and "p" would open a list and Enter would take it. Tab passes
//: `anywhere`, because a Tab on a word is a request.
function docEmmetAt(line, col, syntax, E, anywhere) {
  if (/^[\w$-]/.test(line.slice(col))) return null;
  const css = syntax === "css" || syntax === "sass" || syntax === "stylus";
  let found = null;
  try {
    found = E.extract(line, col, { type: css ? "stylesheet" : "markup", lookAhead: !css });
  } catch {
    return null;
  }
  if (!found || !found.abbreviation) return null;
  const before = line.slice(0, found.start);
  if (!anywhere) {
    const place = css ? /(^|[{;])\s*$/ : /(^|>)\s*$/;
    if (!place.test(before)) return null;
  }
  if (!docEmmetIntended(found.abbreviation, syntax, E, anywhere)) return null;
  return { abbr: found.abbreviation, start: found.start, end: Math.max(found.end, col) };
}

//: An abbreviation's expansion twice over: `preview`, the text as it will
//: read (for the row's detail pane), and `template`, the same text in
//: CodeMirror's snippet syntax so Tab walks Emmet's own stops. Null when
//: Emmet cannot read it. The parser takes `${n}` and `#{n}` as fields and
//: `\{` `\}` as braces, so every brace that is text is escaped first and
//: the fields are written after, from markers no text contains.
//:
//: **A default inside an attribute is text, not a stop.** Emmet's `!` makes
//: the viewport's `device-width` and `1.0` its first two stops, so Enter
//: left `device-width` selected and the title third; nobody writing a page
//: starts there. An empty attribute (`a[href]`) keeps its stop, because
//: that is the thing to fill in.
//:
//: `text`, when given, is what the abbreviation wraps (Wrap with
//: abbreviation): a string goes in whole, an array of lines one per repeat
//: (`ul>li*` makes a list item of each line).
function docEmmetExpansion(E, abbr, syntax, text) {
  const type = syntax === "css" || syntax === "sass" || syntax === "stylus" ? "stylesheet" : "markup";
  const config = type === "markup" ? { type, syntax } : syntax === "css" ? { type } : { type, syntax };
  if (text !== undefined) config.text = text;
  try {
    const preview = E.expand(abbr, config);
    if (!preview.trim()) return null;
    const field = (index, placeholder) => `\u0001${index}\u0002${placeholder || ""}\u0003`;
    const marked = E.expand(abbr, { ...config, options: { "output.field": field } });
    const template = marked
      .replace(/[{}]/g, "\\$&")
      .replace(/\u0001(\d+)\u0002([^\u0003]*)\u0003/g, (_, index, placeholder, offset, whole) => {
        const text = placeholder.replace(/\\?[{}]/g, "");
        const head = whole.slice(0, offset);
        const tag = head.slice(head.lastIndexOf("<"));
        const inValue = type === "markup" && head.lastIndexOf("<") > head.lastIndexOf(">") && tag.split('"').length % 2 === 0;
        if (inValue && text) return text;
        return text ? `\${${index}:${text}}` : `\${${index}}`;
      });
    return { preview, template };
  } catch {
    return null;
  }
}

//: The property a value is being typed for, and the word typed so far, from
//: the text before the caret; null anywhere but a value. Whether the caret
//: is inside a rule at all is the tree's question, asked by the caller.
function docCssValueContext(before) {
  const cut = Math.max(before.lastIndexOf("{"), before.lastIndexOf(";"), before.lastIndexOf("}"));
  const match = /^\s*(-{0,2}[a-zA-Z][\w-]*)\s*:\s*([^:]*)$/.exec(before.slice(cut + 1));
  if (!match) return null;
  return { property: match[1].toLowerCase(), word: /[\w-]*$/.exec(match[2])[0] };
}

//: Property to its keyword values, read once per bundle out of Emmet's CSS
//: table, whose rows are `property:value|value|...` (a row with a field in
//: it, `color:${1:#000}`, is a placeholder and has no keywords to give).
let docCssValueTableCache = null;

function docCssValueTable(E) {
  if (docCssValueTableCache?.E === E) return docCssValueTableCache.table;
  const table = new Map();
  const snippets = E ? docEmmetSnippets(E, "stylesheet") : {};
  for (const row of Object.values(snippets)) {
    const colon = row.indexOf(":");
    if (colon < 1 || row.includes("$")) continue;
    const property = row.slice(0, colon).trim();
    if (!/^[a-z-]+$/.test(property)) continue;
    const values = row.slice(colon + 1).split("|").map((v) => v.trim()).filter((v) => /^[\w-]+$/.test(v));
    if (!values.length) continue;
    const known = table.get(property) || [];
    for (const value of values) if (!known.includes(value)) known.push(value);
    table.set(property, known);
  }
  for (const [property, extra] of Object.entries(DOC_CSS_VALUES_EXTRA)) {
    const known = table.get(property) || [];
    for (const value of extra.split(" ")) if (!known.includes(value)) known.push(value);
    table.set(property, known);
  }
  for (const [property, known] of table) {
    table.set(property, known.filter((v) => !DOC_CSS_VALUES_DEAD.has(v) && !DOC_CSS_GLOBALS.includes(v)));
  }
  docCssValueTableCache = { E, table };
  return table;
}

//: The rows for a property's value: its own keywords first, then colours
//: where it takes one, then the four global keywords, each once.
function docCssValueOptions(property, table) {
  const labels = [...(table.get(property) || [])];
  if (DOC_CSS_COLOR_PROPERTY.test(property)) labels.push(...DOC_CSS_COLORS);
  labels.push(...DOC_CSS_GLOBALS);
  const own = new Set(table.get(property) || []);
  //: Boosts, because the list sorts by match and then by name: a
  //: property's own words first, then `currentcolor` and `transparent`
  //: above the named colours, the global four last.
  const boost = (label) =>
    own.has(label) ? 2 : label === "currentcolor" || label === "transparent" ? 1 : DOC_CSS_GLOBALS.includes(label) ? -2 : 0;
  return [...new Set(labels)].map((label) => ({ label, boost: boost(label) }));
}

//: The ghost text for the chosen row: the rest of `label` after the part of
//: it already typed, or "". Only when the caret ends a word (`after` does
//: not continue it), only when what was typed is the start of `label` from
//: the start of a word (a fuzzy match, `bgc` for `background-color`, has no
//: "rest"), and never for a row of more than one line.
function docGhostSuffix(before, after, label) {
  if (!label || label.includes("\n") || /^[\w$-]/.test(after)) return "";
  for (let k = Math.min(label.length - 1, before.length); k >= 1; k -= 1) {
    const typed = before.slice(before.length - k);
    if (typed.toLowerCase() !== label.slice(0, k).toLowerCase()) continue;
    const prev = before[before.length - k - 1];
    if (prev !== undefined && /[\w$-]/.test(prev) && /[\w$-]/.test(typed[0])) continue;
    return label.slice(k);
  }
  return "";
}

//: Balance, VS Code's "Emmet: Balance": the next selection out from (or in
//: to) `from`..`to`, given the tags around the caret as the matcher lists
//: them (`{ open: [a, b], close: [c, d] }`, innermost first going out,
//: outermost first going in). Each tag offers its content, then itself, so
//: repeated presses step content, element, parent's content, parent. Null
//: at the edge.
function docBalanceRange(tags, from, to, inward) {
  const spans = [];
  for (const tag of tags) {
    const whole = [tag.open[0], (tag.close || tag.open)[1]];
    const inner = tag.close ? [tag.open[1], tag.close[0]] : null;
    if (inward) spans.push(whole, ...(inner ? [inner] : []));
    else spans.push(...(inner ? [inner] : []), whole);
  }
  for (const [a, b] of spans) {
    const grows = a <= from && b >= to && (a < from || b > to);
    const shrinks = a >= from && b <= to && (a > from || b < to);
    if (inward ? shrinks && from !== to : grows) return [a, b];
  }
  return null;
}

//: The text Wrap hands Emmet: lines after the first lose the first line's
//: indentation, because the snippet puts it back (every line of a snippet is
//: indented to the line it starts on) and the wrapped block would otherwise
//: drift one level right each time. An array when the abbreviation repeats
//: without a count (`ul>li*`), so each line becomes one item.
function docEmmetWrapText(text, indent, abbr) {
  const lines = text.split("\n").map((line, i) => (i && line.startsWith(indent) ? line.slice(indent.length) : line));
  return lines.length > 1 && /\*(?!\d)/.test(abbr) ? lines.filter((l) => l.trim()) : lines.join("\n");
}

//: **Rename the matching tag** (VS Code's linked editing): an edit inside
//: one tag's name, made to `oldText` as `fromA`..`toA` becoming `insert`,
//: and the same rename for its partner, as `{ from, to, insert }` in the
//: edited document's positions; null when the edit is not inside a paired
//: tag's name, or makes something that is no longer a name (a space starts
//: the attributes, and the partner is then left alone).
function docTagRename(E, oldText, fromA, toA, insert, xml) {
  let tag = null;
  try {
    tag = E.matchTag(oldText, fromA, { xml });
  } catch {
    return null;
  }
  if (!tag || !tag.close) return null;
  const open = [tag.open[0] + 1, tag.open[0] + 1 + tag.name.length];
  const close = [tag.close[0] + 2, tag.close[0] + 2 + tag.name.length];
  const inside = ([a, b]) => fromA >= a && toA <= b;
  const edited = inside(open) ? open : inside(close) ? close : null;
  if (!edited) return null;
  const name = tag.name.slice(0, fromA - edited[0]) + insert + tag.name.slice(toA - edited[0]);
  if (!/^[\w:.-]*$/.test(name)) return null;
  const partner = edited === open ? close : open;
  const shift = partner[0] > fromA ? insert.length - (toA - fromA) : 0;
  return { from: partner[0] + shift, to: partner[1] + shift, insert: name };
}

//: XML's auto-close, which the stream mode does not have and HTML's and
//: JSX's grammars do: the name of the tag a `>` typed now would open, or
//: null (a self-closing `/>`, a comment, a declaration, a closing tag).
function docXmlOpenedBy(before) {
  const match = /<([A-Za-z_][\w:.-]*)(?:\s[^<>]*)?$/.exec(before);
  return match && !before.endsWith("/") ? match[1] : null;
}

//: The innermost unclosed element at the end of `before`, for `</`: the
//: close it should be finished with, or null.
function docXmlUnclosed(before) {
  const stack = [];
  const tags = /<(\/?)([A-Za-z_][\w:.-]*)(?:\s[^<>]*?)?(\/?)>/g;
  const text = before.replace(/<!--[\s\S]*?-->|<!\[CDATA\[[\s\S]*?\]\]>/g, "");
  let match;
  while ((match = tags.exec(text)) !== null) {
    if (match[3]) continue;
    if (!match[1]) stack.push(match[2]);
    else {
      const at = stack.lastIndexOf(match[2]);
      if (at >= 0) stack.length = at;
    }
  }
  return stack.length ? stack[stack.length - 1] : null;
}

//: A computed colour (`rgb(1, 2, 3)` or `rgba(1, 2, 3, 0.5)`, which is what
//: the browser answers for any colour) as `#rrggbb`, the only form the
//: native picker takes; null for anything else.
function docRgbToHex(rgb) {
  const match = /^rgba?\(\s*(\d+)[\s,]+(\d+)[\s,]+(\d+)/i.exec(rgb || "");
  if (!match) return null;
  return `#${match.slice(1, 4).map((n) => Math.min(255, Number(n)).toString(16).padStart(2, "0")).join("")}`;
}

//: The picker's `#rrggbb`, written back in the form the value was in, as
//: VS Code does: a hex stays hex (its case and its alpha kept), `rgb()` and
//: `rgba()` stay functions (comma or space syntax, the alpha kept); `hsl()`
//: and a named colour become hex, because the picker has no other answer.
function docCssColorFormat(original, hex) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  const hash = /^#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})$/i.exec(original);
  if (hash) {
    const digits = hash[1];
    const alpha = digits.length === 4 ? digits[3].repeat(2) : digits.length === 8 ? digits.slice(6) : "";
    const out = hex + alpha;
    return /[A-F]/.test(digits) && !/[a-f]/.test(digits) ? out.toUpperCase() : out.toLowerCase();
  }
  const fn = /^(rgba?)\(([^)]*)\)$/i.exec(original.trim());
  if (fn) {
    const parts = fn[2].split(/[\s,/]+/).filter(Boolean);
    const alpha = parts[3];
    if (fn[2].includes(",")) return `${fn[1]}(${r}, ${g}, ${b}${alpha ? `, ${alpha}` : ""})`;
    return `${fn[1]}(${r} ${g} ${b}${alpha ? ` / ${alpha}` : ""})`;
  }
  return hex;
}

//: **One line on what a name is for** (INBOX 402, hover docs), written here
//: for this app rather than lifted: the packages ship names but no prose, and
//: the prose VS Code shows is MDN's, under CC-BY-SA, which this AGPL project
//: does not take in quietly. `name|line`, one per row; an element's row
//: says what it is, a property's what it sets, an attribute's what it means.
const DOC_HOVER_HTML = `
a|A link to another page, a place on this one, a file or an address.
abbr|An abbreviation; its title attribute gives the full form.
address|Contact details for the page or the article it is in.
area|A clickable region of an image map.
article|A self-contained piece: a post, a story, a card that stands alone.
aside|Content beside the main flow: a sidebar, a pull quote, notes.
audio|Sound, with the browser's own controls when asked for.
b|Text set apart in bold without extra importance.
base|The base address every relative link on the page resolves against.
bdi|Text whose direction is isolated from the text around it.
bdo|Text whose direction is overridden by its dir attribute.
blockquote|A quotation set as its own block; cite names the source.
body|The page's content: everything that is shown.
br|A line break inside text.
button|A control that does something when pressed.
canvas|A surface drawn on by script.
caption|A table's title.
cite|The title of a creative work.
code|A fragment of computer code.
col|One column of a table, for styling it as a whole.
colgroup|A group of table columns.
data|A value with a machine-readable form in its value attribute.
datalist|Suggested values for an input's list attribute.
dd|The description of a term in a description list.
del|Text that has been removed from the document.
details|A disclosure box that opens and closes; summary is its label.
dfn|The defining instance of a term.
dialog|A dialog box or modal.
div|A generic block container with no meaning of its own.
dl|A description list of terms and their descriptions.
dt|A term in a description list.
em|Stressed text, read with emphasis.
embed|External content from a plugin or another type.
fieldset|A group of form controls, with a legend.
figcaption|The caption of a figure.
figure|Self-contained content, such as an image with its caption.
footer|The footer of the page or of its section.
form|A form whose controls are sent together.
h1|A heading, level 1: the page's title.
h2|A heading, level 2.
h3|A heading, level 3.
h4|A heading, level 4.
h5|A heading, level 5.
h6|A heading, level 6.
head|The page's metadata: title, links, scripts, styles.
header|The introductory part of the page or of its section.
hgroup|A heading with its subtitle or tagline.
hr|A thematic break between paragraphs.
html|The root of the page.
i|Text in an alternate voice, usually italic.
iframe|Another page embedded in this one.
img|An image.
input|A form field; its type decides which kind.
ins|Text that has been added to the document.
kbd|Keyboard input, a key or a chord.
label|The label of a form control.
legend|The caption of a fieldset.
li|An item in a list.
link|A link to an external resource: a stylesheet, an icon, a font.
main|The page's main content, once per page.
map|An image map, with its areas.
mark|Text highlighted for reference.
menu|A list of commands.
meta|Metadata that other elements cannot give: charset, viewport, description.
meter|A measurement within a known range.
nav|A block of navigation links.
noscript|Content shown when scripts are off.
object|An external resource: an image, a page, a plugin.
ol|An ordered, numbered list.
optgroup|A labelled group of options in a select.
option|One choice in a select or a datalist.
output|The result of a calculation or an action.
p|A paragraph.
picture|Several sources for one image, chosen by the browser.
pre|Preformatted text, shown exactly as written.
progress|How far a task has got.
q|A short inline quotation.
rp|Fallback parentheses for a ruby annotation.
rt|The text of a ruby annotation.
ruby|A ruby annotation, for pronunciation of East Asian characters.
s|Text that is no longer accurate or relevant.
samp|Sample output from a program.
script|A script, inline or from its src.
search|A block of search controls.
section|A thematic section of the page, usually with a heading.
select|A drop-down of options.
slot|A placeholder in a web component's shadow tree.
small|Side comments and small print.
source|One media source for picture, audio or video.
span|A generic inline container with no meaning of its own.
strong|Text of strong importance.
style|A stylesheet written in the page.
sub|Subscript.
summary|The label of a details box.
sup|Superscript.
svg|An inline SVG drawing.
table|A table of rows and columns.
tbody|The body rows of a table.
td|A data cell.
template|Markup kept for script to clone, not shown.
textarea|A multi-line text field.
tfoot|The footer rows of a table.
th|A header cell.
thead|The header rows of a table.
time|A date or time, machine-readable in datetime.
title|The page's title, shown in the tab.
tr|A table row.
track|Timed text for audio or video: captions, subtitles.
u|Text with an unarticulated annotation, underlined.
ul|An unordered, bulleted list.
var|A variable in maths or programming.
video|A video, with the browser's own controls when asked for.
wbr|A place a long word may break.
`;

const DOC_HOVER_HTML_ATTRS = `
id|A name unique in the page, for links, labels, CSS and script.
class|Space-separated class names, for CSS and script.
style|CSS for this element alone.
title|Advisory text, shown as a tooltip.
lang|The language of the element's text.
dir|The direction of its text: ltr, rtl or auto.
hidden|Not shown, and not in the accessibility tree.
tabindex|Whether and in which order it takes keyboard focus.
href|The address a link points to.
src|The address of the resource to embed.
alt|Text in place of an image, for when it is not seen.
rel|How the linked resource relates to this page.
target|Where to open the link: _self, _blank, a frame's name.
type|The kind of control, script, button or resource.
name|The name a form control is sent under.
value|The control's current or initial value.
placeholder|A hint shown in an empty field.
disabled|The control cannot be used.
required|The field must be filled before the form is sent.
checked|The checkbox or radio is selected.
for|The id of the control a label is for.
action|Where a form is sent.
method|How a form is sent: get or post.
width|The width, in pixels.
height|The height, in pixels.
charset|The page's character encoding.
content|The value of a meta element.
role|The element's role for assistive technology.
download|Download the link's target instead of opening it.
loading|When to load: eager, or lazy near the viewport.
defer|Run the script after the page is parsed.
async|Run the script as soon as it arrives.
`;

const DOC_HOVER_CSS = `
display|How the box is laid out, and how its children are.
position|How the box is placed: in the flow, relative, absolute, fixed or sticky.
top|The offset from the top edge of the containing block.
right|The offset from the right edge of the containing block.
bottom|The offset from the bottom edge of the containing block.
left|The offset from the left edge of the containing block.
inset|The four offsets at once: top, right, bottom, left.
z-index|The stacking order of a positioned box.
width|The width of the content box, or the border box with border-box sizing.
height|The height of the content box, or the border box with border-box sizing.
min-width|The smallest the width may become.
max-width|The largest the width may become.
min-height|The smallest the height may become.
max-height|The largest the height may become.
margin|The space outside the border, on all four sides.
padding|The space inside the border, on all four sides.
border|The border's width, style and colour at once.
border-radius|How round the corners are.
box-sizing|Whether width and height include the padding and border.
box-shadow|Shadows cast by the box.
overflow|What happens to content bigger than the box.
color|The colour of the text.
background|The background's colour, image, position and repeat at once.
background-color|The colour behind the content.
background-image|An image or a gradient behind the content.
opacity|How opaque the whole element is, from 0 to 1.
font|The font's style, weight, size, line height and family at once.
font-family|The fonts to use, in order of preference.
font-size|The size of the text.
font-weight|How bold the text is.
font-style|Normal, italic or oblique text.
line-height|The height of each line of text.
letter-spacing|Extra space between letters.
text-align|How lines of text are aligned in their box.
text-decoration|Underlines, overlines and strike-throughs.
text-transform|Upper case, lower case or capitalised text.
text-overflow|How text that overflows its box is shown.
white-space|How spaces and line breaks in the text are handled.
word-break|Where lines may break inside words.
vertical-align|How an inline box sits on its line.
cursor|The pointer shown over the element.
visibility|Whether the box is seen, while still taking its space.
flex|How a flex item grows, shrinks and its starting size.
flex-direction|The direction flex items are laid out in.
flex-wrap|Whether flex items wrap onto more lines.
justify-content|How items are spaced along the main axis.
align-items|How items are aligned across the cross axis.
align-self|How this item is aligned across the cross axis.
align-content|How lines of items are spaced across the cross axis.
gap|The space between rows and columns of a flex or grid layout.
grid-template-columns|The columns of a grid and their sizes.
grid-template-rows|The rows of a grid and their sizes.
grid-column|Which grid columns an item spans.
grid-row|Which grid rows an item spans.
grid-area|The grid area an item is placed in.
place-items|align-items and justify-items at once.
transform|Moves, rotates, scales or skews the element.
transition|How changes to properties are animated.
animation|A keyframe animation's name, timing and repetition at once.
object-fit|How an image or video fills its box.
pointer-events|Whether the element can be the target of the pointer.
user-select|Whether its text can be selected.
content|What a ::before or ::after pseudo-element shows.
list-style|The marker of a list item: its type, position and image.
outline|A line drawn outside the border, not taking space.
filter|Visual effects such as blur or brightness.
aspect-ratio|The preferred ratio of width to height.
`;

const docHoverTables = {};

//: The line for `name` of `kind` ("html", "attr" or "css"), or null. A CSS
//: property's line is followed by the keywords it takes, from the same
//: table the value list uses, so the hover and the list cannot disagree.
function docHoverLine(kind, name, valueTable) {
  const source = { html: DOC_HOVER_HTML, attr: DOC_HOVER_HTML_ATTRS, css: DOC_HOVER_CSS }[kind];
  if (!source) return null;
  if (!docHoverTables[kind]) {
    docHoverTables[kind] = new Map(source.trim().split("\n").map((row) => row.split("|")));
  }
  const key = name.toLowerCase();
  const line = docHoverTables[kind].get(key);
  if (kind !== "css") return line || null;
  const values = (valueTable && valueTable.get(key)) || [];
  if (!line && !values.length) return null;
  const shown = values.slice(0, 12).join(", ") + (values.length > 12 ? ", and more" : "");
  return [line, values.length ? `Values: ${shown}.` : ""].filter(Boolean).join("\n");
}
// DOC-COMPLETE-END

//: Where Emmet comes from. Loaded the first time a document it serves is
//: opened, never at boot, as the editor bundle is; like it, the vendor URL
//: carries no `?v=` stamp (the version is the pin in package.json there).
const DOC_EMMET_BUNDLE = "/vendor/emmet/emmet.min.js";

//: The file types Emmet serves, and the dialect for each (INBOX 402). A
//: `.js` file is mounted with JSX, so there it is `className` and only
//: inside JSX; TypeScript is mounted without JSX and gets none. SCSS, Less
//: and SVG are not file types here, so they are not in the list. Sass and
//: Stylus are (L-documents-76): their own Emmet output forms, no braces.
const DOC_EMMET_SYNTAX = { html: "html", css: "css", xml: "xml", js: "jsx", sass: "sass", styl: "stylus" };

//: Fire and forget. The sources read `window.EMMET` when they are asked, so
//: nothing has to be reconfigured when it lands; until then the lists are
//: the language's own, and if it never loads they stay that way.
function docLoadEmmet() {
  if (window.EMMET) return Promise.resolve(true);
  if (docEmmetLoad) return docEmmetLoad;
  docEmmetLoad = new Promise((resolve) => {
    const script = document.createElement("script");
    script.src = DOC_EMMET_BUNDLE;
    script.async = true;
    script.addEventListener("load", () => resolve(true));
    script.addEventListener("error", () => {
      console.warn("Tessellate: the Emmet bundle could not be loaded; completions are the language's own.");
      resolve(false);
    });
    document.head.appendChild(script);
  });
  return docEmmetLoad;
}

//: Whether the caret is where markup's text goes, rather than inside a tag,
//: an attribute, a comment or a doctype. Inside `<script>` and `<style>` the
//: source is not asked at all: it is mounted on HTML's own language data.
function docHtmlTextAt(CM, state, pos) {
  for (let node = CM.language.syntaxTree(state).resolveInner(pos, -1); node; node = node.parent) {
    if (/Tag$|^(TagName|Attribute|AttributeName|AttributeValue|Comment|DoctypeDecl|ProcessingInst)$/.test(node.name)) return false;
  }
  return true;
}

//: The same question in JSX: inside an element's children, and not in a
//: tag, an attribute or a `{...}` expression (which is JavaScript again).
//: Everywhere else in a `.js` file the answer is no, because `a`, `b`, `i`,
//: `p` and `s` are the commonest names in JavaScript and every one is a tag.
function docJsxChildAt(CM, state, pos) {
  for (let node = CM.language.syntaxTree(state).resolveInner(pos, -1); node; node = node.parent) {
    if (/^JSX(OpenTag|CloseTag|SelfClosingTag|Attribute|AttributeValue|Escape|FragmentTag)$/.test(node.name)) return false;
    if (node.name === "JSXElement" || node.name === "JSXFragment") return true;
  }
  return false;
}

//: XML is a stream mode here, with no tree to ask: outside a tag is after
//: the last `>` rather than the last `<`.
function docXmlTextAt(state, pos) {
  const before = state.sliceDoc(Math.max(0, pos - 4000), pos);
  return before.lastIndexOf("<") <= before.lastIndexOf(">");
}

function docEmmetPlace(CM, state, pos, syntax) {
  if (syntax === "css") return docCssInBlock(CM, state, pos);
  //: Indented Sass and Stylus have no highlighter, so no block node: a declaration starts a line (docEmmetAt).
  if (syntax === "sass" || syntax === "stylus") return true;
  if (syntax === "jsx") return docJsxChildAt(CM, state, pos);
  if (syntax === "xml") return docXmlTextAt(state, pos);
  return docHtmlTextAt(CM, state, pos);
}

//: Whether the caret is inside a CSS rule's braces.
function docCssInBlock(CM, state, pos) {
  for (let node = CM.language.syntaxTree(state).resolveInner(pos, -1); node; node = node.parent) {
    if (node.name === "Block") return true;
  }
  return false;
}

// Folded in whole from documents-code-indent.js (one request per file in the bundle); read at run time by `docCodeEditing` (documents-code.js) and `docCodeTools` (documents-code-run.js).
// documents-code-indent.js: the indent of a code document, shown and changed from its status bar (L-documents-1103).
//
// Read at run time by `docCodeEditing` (documents-code.js) and `docCodeTools` (documents-code-run.js), both after the
// documents bundle has loaded, so this file loads with them and adds one name to the shared scope.

//: **The indent, shown and changed per document** (L-documents-1103): VS Code's "Spaces: 4" in the
//: status bar. The file's own indent is read (`docDetectIndent`); a choice made from the button is kept
//: for that document in this browser (one prefs map, the 200 most recent), and Detect drops it.
const docIndent = {
  KEY: "doc-indents",
  read() {
    const map = prefs.json(docIndent.KEY, {});
    return map && typeof map === "object" && !Array.isArray(map) ? map : {};
  },
  unit(type) {
    const chosen = currentDoc?.id ? docIndent.read()[currentDoc.id] : null;
    return chosen === "\t" || /^ {2,8}$/.test(chosen || "") ? chosen : docDetectIndent(currentDoc?.content, type.indent || "  ");
  },
  choose(unit) {
    if (!currentDoc?.id) return;
    const map = docIndent.read();
    delete map[currentDoc.id];
    if (unit) map[currentDoc.id] = unit;
    const keys = Object.keys(map);
    for (const stale of keys.slice(0, Math.max(0, keys.length - 200))) delete map[stale];
    try {
      prefs.set(docIndent.KEY, JSON.stringify(map));
    } catch {
      // Storage blocked or full: the choice holds until the document is opened again.
    }
    docCmSyncCodeTools();
  },
  //: The button's label follows the unit in use; `null` (a prose or plain file) hides it.
  show(unit) {
    const slot = $("doc-indent-slot");
    if (!slot) return unit;
    slot.hidden = unit === null;
    if (unit === null) return unit;
    if (!slot.firstChild) {
      const row = (label, value) => ({ label, run: () => docIndent.choose(value) });
      const wrap = kebabMenu([
        row("ph:arrow-line-right Indent with tabs", "\t"),
        row("ph:text-indent Indent with 2 spaces", "  "),
        row("ph:text-indent Indent with 4 spaces", "    "),
        row("ph:text-indent Indent with 8 spaces", "        "),
        row("ph:magnifying-glass Detect from the file", null),
      ], "Indentation of this document");
      const opener = wrap.querySelector("button");
      opener.id = "doc-indent";
      opener.classList.remove("icon-only", "kebab-opener", "ghost", "small");
      opener.classList.add("doc-statusbar-item", "doc-statusbar-button");
      slot.replaceChildren(wrap);
    }
    const opener = slot.querySelector("#doc-indent");
    setLabel(opener, unit === "\t" ? "Tabs" : `Spaces: ${unit.length}`);
    opener.title = "Indentation: change or detect";
    return unit;
  },
  //: **A closing triple quote steps over the three the opener inserted** (L-documents-1550). CodeMirror inserts `""""""` for
  //: `"""` but only steps over a closer it tracked, so `"""Say hi."""` left two extra quotes. Here with the indent because it is
  //: the same kind of typing help and a method adds no name to the shared scope.
  tripleQuoteStep(CM) {
    return CM.view.EditorView.inputHandler.of((view, from, to, ch) => {
      if (from !== to || (ch !== '"' && ch !== "'")) return false;
      const doc = view.state.doc;
      if (doc.sliceString(from, from + 1) !== ch || doc.length > 200000) return false;
      //: Inside a triple-quoted string = an odd number of triple delimiters before the caret.
      if ((doc.sliceString(0, from).split(ch.repeat(3)).length - 1) % 2 !== 1) return false;
      view.dispatch({ selection: { anchor: from + 1 }, userEvent: "input.type" });
      return true;
    });
  },
};
