// documents-code-check.js: the syntax check and lint source, code snippets, p5 and Python stdlib names and the JS member sources.
// Split out of documents-code.js (L-world-class-914): wrapped whole, exporting what the other code files call; called at run time only,
// nothing here runs at load.
(() => {

  //: Mirrors `syntaxcheck.MAX_CHARS`: past it the server answers 422, so the
  //: request is not made.
  const DOC_CHECK_MAX_CHARS = 200000;

  //: Languages whose grammar in the bundle is a Lezer grammar with honest
  //: error recovery, so an error node means the text does not parse.
  const DOC_CHECK_TREE = new Set(["js", "ts", "css"]);

  //: A 1-based line and column from a checker, as the offsets CodeMirror
  //: underlines. The range runs to the end of the word at that column, so the
  //: underline sits under the token that is wrong rather than under one letter
  //: of it; at the end of a line it takes the last character instead, because
  //: an empty range draws no underline at all.
  function docDiagnosticRange(doc, lineNo, col) {
    const line = doc.line(Math.max(1, Math.min(lineNo, doc.lines)));
    let from = Math.min(line.from + Math.max(0, col - 1), line.to);
    const rest = doc.sliceString(from, line.to);
    const word = /^[\w$]+|^\S/.exec(rest);
    let to = from + (word ? word[0].length : 0);
    if (to === from && from > line.from) from -= 1;
    if (to === from && from < doc.length) to = from + 1;
    return { from, to: Math.min(to, doc.length) };
  }

  // DOC-JSON-BEGIN (tests/test_syntax_check.py runs this region in node)
  //: **Where a JSON text stops being JSON**, as an offset and a sentence.
  //:
  //: `JSON.parse` says whether, and is the fast path, but not reliably where:
  //: measured in this build of Chromium, a trailing comma before `}` throws
  //: `Unexpected token '}', ..."b": \n}" is not valid JSON` with no position at
  //: all, so the underline had nowhere to go. This walks the grammar once, only
  //: after `JSON.parse` has already failed, and stops at the first character
  //: that cannot continue it. Recursion is bounded by the text's own nesting,
  //: which the size of a document caps.
  function docJsonErrorAt(text) {
    let i = 0;
    const fail = (message) => {
      throw { at: i, message };
    };
    const ws = () => {
      while (i < text.length && " \t\n\r".includes(text[i])) i += 1;
    };
    const literal = (word) => {
      if (text.startsWith(word, i)) i += word.length;
      else fail("Expected a value");
    };
    const string = () => {
      i += 1;
      while (i < text.length) {
        const ch = text[i];
        if (ch === '"') {
          i += 1;
          return;
        }
        if (ch === "\\") {
          i += 1;
          if (!'"\\/bfnrtu'.includes(text[i] || "")) fail("Not a valid escape in a string");
          if (text[i] === "u" && !/^[0-9a-fA-F]{4}$/.test(text.slice(i + 1, i + 5))) {
            fail("A \\u escape needs four hex digits");
          }
        } else if (ch === "\n") fail("A string cannot run onto the next line");
        else if (ch < " ") fail("A control character has to be escaped in a string");
        i += 1;
      }
      fail("This string is never closed");
    };
    const number = () => {
      const match = /^-?(0|[1-9]\d*)(\.\d+)?([eE][+-]?\d+)?/.exec(text.slice(i, i + 400));
      if (!match) fail("Expected a value");
      i += match[0].length;
    };
    const value = () => {
      ws();
      const ch = text[i];
      if (ch === "{") return object();
      if (ch === "[") return array();
      if (ch === '"') return string();
      if (ch === "t") return literal("true");
      if (ch === "f") return literal("false");
      if (ch === "n") return literal("null");
      if (ch === "-" || (ch >= "0" && ch <= "9")) return number();
      return fail(i >= text.length ? "The text ends where a value was expected" : "Expected a value");
    };
    //: A comma with nothing after it is marked itself, where its fix is offered.
    const dangling = (comma) => ((i = comma), fail("A comma with nothing after it"));
    const object = () => {
      let comma = -1;
      i += 1;
      ws();
      if (text[i] === "}") {
        i += 1;
        return;
      }
      for (;;) {
        ws();
        if (text[i] !== '"') {
          if (text[i] === "}") dangling(comma);
          fail("Expected a property name in double quotes");
        }
        string();
        ws();
        if (text[i] !== ":") fail("Expected a colon after the property name");
        i += 1;
        value();
        ws();
        if (text[i] === ",") {
          comma = i;
          i += 1;
          continue;
        }
        if (text[i] === "}") {
          i += 1;
          return;
        }
        fail("Expected a comma or a closing brace");
      }
    };
    const array = () => {
      let comma = -1;
      i += 1;
      ws();
      if (text[i] === "]") {
        i += 1;
        return;
      }
      for (;;) {
        ws();
        if (text[i] === "]") dangling(comma);
        value();
        ws();
        if (text[i] === ",") {
          comma = i;
          i += 1;
          continue;
        }
        if (text[i] === "]") {
          i += 1;
          return;
        }
        fail("Expected a comma or a closing bracket");
      }
    };
    try {
      value();
      ws();
      if (i < text.length) fail("There is more text after the value");
      return null;
    } catch (error) {
      if (error && typeof error.at === "number") return error;
      throw error;
    }
  }

  // DOC-JSON-END

  //: JSON, checked in the browser: `JSON.parse` says whether, and
  //: `docJsonErrorAt` says where. If the two ever disagree the error goes on
  //: the last character of the text with the engine's own words, which is
  //: still true and still somewhere a person can find.
  function docJsonDiagnostics(doc) {
    const text = doc.toString();
    if (!text.trim()) return [];
    try {
      JSON.parse(text);
      return [];
    } catch (error) {
      const found = docJsonErrorAt(text);
      let offset = found ? found.at : text.trimEnd().length - 1;
      offset = Math.max(0, Math.min(offset, doc.length));
      const line = doc.lineAt(offset);
      const range = docDiagnosticRange(doc, line.number, offset - line.from + 1);
      const message = found ? found.message : String(error.message || "Not valid JSON");
      return [{ ...range, severity: "error", message }];
    }
  }

  //: JavaScript, TypeScript and CSS, from the parse tree. The whole document is
  //: parsed first (`ensureSyntaxTree`, with a time budget) because the tree the
  //: highlighter keeps may stop at the viewport, and an error below it would
  //: otherwise appear only when scrolled to. One diagnostic per line: a single
  //: missing bracket can leave several error nodes on one line, and five
  //: underlines for one mistake reads as five mistakes.
  function docTreeDiagnostics(CM, state) {
    const tree =
      CM.language.ensureSyntaxTree(state, state.doc.length, 200) || CM.language.syntaxTree(state);
    const found = [];
    const lines = new Set();
    const plain = state.facet(CM.language.language)?.name === "javascript"; //: TypeScript has functions with no body (an overload), JavaScript none.
    tree.iterate({
      enter: (node) => {
        const bare = plain && /^(Function|Method)Declaration$/.test(node.name) && !node.node.getChild("Block");
        if (!(node.type.isError || bare) || found.length >= 50) return;
        //: The CSS grammar cannot read a one-letter address: `url(x)` is an error node, `url(ab)` is not (L-general-3255).
        if (node.to - node.from === 1 && node.node.parent?.name === "CallLiteral" && state.doc.sliceString(node.to, node.to + 1) === ")") return;
        const line = state.doc.lineAt(node.from);
        if (lines.has(line.number)) return;
        lines.add(line.number);
        const text = state.doc.sliceString(node.from, Math.min(node.to, node.from + 24)).trim();
        const range = docDiagnosticRange(state.doc, line.number, node.from - line.from + 1);
        found.push({
          ...range,
          severity: "error",
          message: bare ? "This function has no body" : text ? `Unexpected “${text.split("\n")[0]}”` : "Something is missing here",
        });
      },
    });
    return found;
  }

  //: A misspelt CSS property parses; the lazy small lint asks the browser for its names.
  const docCssUnknown = async (CM, state, ext) =>
    ext === "css" && (await lazyScript("/js/documents-code-lint.js")) ? DOC_LINT_CONFIG.codeLint.css(CM, state) : [];

  //: HTML's check (Brief 71, for the Problems tab): a closing tag that closes
  //: nothing open here, and an unclosed element that HTML does not close by
  //: itself. A void element, or one whose end tag is optional, is not one.
  function docHtmlDiagnostics(CM, state) {
    const tree = CM.language.ensureSyntaxTree(state, state.doc.length, 200) || CM.language.syntaxTree(state);
    const found = [];
    const at = (from, severity, message) => {
      const line = state.doc.lineAt(from);
      found.push({ ...docDiagnosticRange(state.doc, line.number, from - line.from + 1), severity, message });
    };
    tree.iterate({
      enter: (node) => {
        if (found.length >= 50) return false;
        if (node.name === "MismatchedCloseTag") {
          at(node.from, "error", `\u201c${state.doc.sliceString(node.from, Math.min(node.to, node.from + 40))}\u201d closes nothing that is open here`);
          return;
        }
        if (node.name !== "Element") return;
        const open = node.node.firstChild;
        const last = node.node.lastChild;
        if (!open || open.name !== "OpenTag" || (last && last.name === "CloseTag")) return;
        const tag = open.getChild("TagName");
        const name = tag ? state.doc.sliceString(tag.from, tag.to).toLowerCase() : "";
        if (!name || DOC_HTML_VOID.has(name) || DOC_HTML_OPTIONAL.has(name)) return;
        at(open.from, "warning", `<${name}> is never closed`);
      },
    });
    return found;
  }

  //: The server's checkers. Resolves to `[]` on any failure: an editor that
  //: underlines nothing because the check could not run is honest, one that
  //: underlines the wrong thing is not.
  async function docRemoteDiagnostics(ext, doc) {
    const text = doc.toString();
    if (!text.trim() || text.length > DOC_CHECK_MAX_CHARS) return [];
    let found;
    try {
      const response = await api("/documents/check-syntax", {
        method: "POST",
        body: JSON.stringify({ language: ext, text }),
        silent: true,
        readOnly: true,
      });
      found = await response.json();
    } catch (error) {
      //: The route answers 400 only for a language it has no checker for, so the
      //: status says it; the sentence is for a person, not for this code to read.
      if (error && error.status === 400) DOC_CHECK_REMOTE.delete(ext);
      return [];
    }
    return (Array.isArray(found) ? found : []).map((d) => ({
      ...docDiagnosticRange(doc, d.line, d.col),
      severity: ["error", "warning", "info"].includes(d.severity) ? d.severity : "error",
      message: String(d.message || "Syntax error"),
    }));
  }

  //: The one lint source, dispatching on the open file's type at the moment it
  //: runs rather than when the extension was built, so a type change between
  //: two checks is answered by the new type.
  //:
  //: **With the fixes attached** (the quick fixes, further down this file).
  //: Each checker's diagnostics carry the fixes that follow from them as
  //: CodeMirror actions, which the hover card draws as buttons and Alt+Enter
  //: lists at the caret. For the languages no checker here parses (C, Java, Go,
  //: Rust and the rest of `DOC_CHECK_SCAN`) the structure scan is the check: a
  //: bracket that closes nothing, one never closed, a string or a comment left
  //: open. For JavaScript, TypeScript and CSS the tree still decides *whether*
  //: there is an error and the scan is asked only then, for *which bracket*
  //: and how to fix it, so a construct the scan does not know (a regex it
  //: misreads) can never underline valid code. And for every code type, a note
  //: where the indentation mixes tabs and spaces.
  function docCodeLintSource(CM) {
    return async (view) => {
      const type = docFileType();
      const ext = type.ext;
      const state = view.state;
      const text = docStr(state.doc);
      const unit = type.indent || "  ";
      let found = [];
      //: What a Run would stop on (sucrase, the TypeScript pass) and the tree called clean: its
      //: "(line:col)" is the underline (L310). Loaded with the run scripts on the first such check.
      const sucraseFound = async () => {
        try {
          if (!(await ensureModule("run"))) return [];
          const sucrase = await runVendorScript("/vendor/sucrase/sucrase.min.js", "SUCRASE");
          sucrase.transform(text, { transforms: ["typescript"], production: true });
        } catch (error) {
          const where = /^(.*?)\s*\((\d+):(\d+)\)$/.exec(String(error?.message || ""));
          if (!where) return [];
          return [{ ...docDiagnosticRange(state.doc, Number(where[2]), Number(where[3])), severity: "error", source: "TypeScript", message: where[1] }];
        }
        return [];
      };
      if (ext === "json") {
        found = docJsonDiagnostics(state.doc);
        //: A valid file with a "$schema" key (a cheap gate; the piece reads the tree to be sure) is checked against that library schema (documents-json-schema.js, lazy).
        if (!found.length && /"\$schema"\s*:/.test(text) && (await lazyScript("/js/documents-json-schema.js"))) {
          //: A schema that cannot be read says so, rather than passing the file as checked.
          try {
            found = await DOC_LINT_CONFIG.jsonSchema.diagnostics(CM, state);
          } catch {
            found = [{ from: 0, to: 0, severity: "info", source: "Schema", message: "Couldn't read the schema, so the keys were not checked." }];
          }
        }
        if (found.length && found[0].source !== "Schema") {
          const fixes = docJsonFixes(text, docJsonErrorAt(text), unit);
          found = found.map((d) => ({
            ...d,
            actions: fixes.map((fix) => ({
              name: fix.name,
              apply: (v, from) => docApplyCodeFix(v, "json", "json", fix.name, from),
            })),
          }));
        }
      } else if (DOC_CHECK_TREE.has(ext)) {
        found = docTreeDiagnostics(CM, state);
        await docCodeLintSource.yieldTask();
        if (!found.length && ext === "ts") found = await sucraseFound();
        //: A tree with no error: the small lint (documents-code-lint.js, lazy) for the mistakes that parse.
        if (!found.length && (ext === "js" || ext === "ts") && (await lazyScript("/js/documents-code-lint.js"))) found = DOC_LINT_CONFIG.codeLint.js(CM, state);
        if (found.length && !(ext === "js" && docTreeHasJsx(CM, state))) {
          const scanned = docCodeFixes(text, ext, unit);
          if (scanned.length) found = docCodeActions("scan", scanned);
        }
      } else if (ext === "html") {
        found = docHtmlDiagnostics(CM, state);
      } else if (DOC_CHECK_REMOTE.has(ext)) {
        found = await docRemoteDiagnostics(ext, state.doc);
        if (ext === "py") {
          //: The compiler's "expected ':'" has one fix, and it is certain.
          found = found.map((d) => {
            //: Case-blind: `syntaxcheck.py` capitalises the compiler's words.
            if (!/expected ':'/i.test(d.message)) return d;
            const fix = docPythonColonFix(text, state.doc.lineAt(d.from).number);
            if (!fix) return d;
            return { ...d, actions: [{ name: fix.name, apply: (v, from) => docApplyCodeFix(v, "py-colon", "", fix.name, from) }] };
          });
          //: The file compiles: Ruff, when its extra is installed (documents-code-lint.js, lazy), for what compiles and is still wrong.
          if (!found.length && (await lazyScript("/js/documents-code-lint.js"))) found = await DOC_LINT_CONFIG.codeLint.py(CM, state);
        }
      } else if (DOC_CHECK_SCAN.has(ext)) {
        found = docCodeActions("scan", docCodeFixes(text, ext, unit));
      }
      //: The indent check in a task of its own: the parse check and the small lint above were one long
      //: task with it after the typing paused (L-documents-213: 223 ms at 4x in a 465,000-character file).
      //: CodeMirror drops the answer if the text changed meanwhile.
      await docCodeLintSource.yieldTask();
      return found.concat(await docCssUnknown(CM, state, ext), docCodeActions("indent-mix", docIndentMixFixes(text, unit, state.tabSize, ext)), docRunTestDiagnostics(state));
    };
  }

  //: One task's end: the rest of a lint pass runs after whatever the page has queued (a key, a frame).
  docCodeLintSource.yieldTask = () => new Promise((resolve) => setTimeout(resolve, 0));

  //: The languages the structure scan checks, because nothing else in the
  //: bundle or on the server parses them. Shell, Ruby, TOML's neighbours and
  //: the rest are left out: their quoting and bracket rules are loose enough
  //: (a shell `case` pattern's lone `)`) that a scan would underline valid
  //: files, and an underline under valid code teaches a reader to ignore them.
  const DOC_CHECK_SCAN = new Set(["c", "cpp", "cs", "java", "kt", "go", "rs", "swift", "php", "r", "sql"]);

  //: The words each language reserves, for the languages whose grammar in the
  //: bundle brings no completions of its own. JavaScript, TypeScript, Python,
  //: CSS and HTML are absent on purpose: their CodeMirror packages already
  //: complete keywords, snippets and the names in scope at the caret, which is
  //: better than a flat list, so this adds nothing there.
  const DOC_CODE_KEYWORDS = {
    go: "break case chan const continue default defer else fallthrough for func go goto if import interface map package range return select struct switch type var nil true false append cap close copy delete len make new panic print println recover string int int64 float64 bool byte rune error",
    rs: "as async await break const continue crate dyn else enum extern false fn for if impl in let loop match mod move mut pub ref return self Self static struct super trait true type unsafe use where while Some None Ok Err Vec String Option Result Box println",
    c: "auto break case char const continue default do double else enum extern float for goto if inline int long register return short signed sizeof static struct switch typedef union unsigned void volatile while NULL include define printf malloc free",
    cpp: "auto bool break case catch char class const constexpr continue default delete do double else enum explicit false float for friend if inline int long namespace new nullptr operator private protected public return short static struct switch template this throw true try typedef typename using virtual void while std vector string include",
    cs: "abstract as async await base bool break case catch class const continue decimal default delegate do double else enum event false finally float for foreach get if int interface internal is lock long namespace new null object out override private protected public readonly ref return set static string struct switch this throw true try using var virtual void while",
    java: "abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for if implements import instanceof int interface long new null package private protected public return short static super switch this throw throws true false try void while String System",
    kt: "as break class continue do else false for fun if in interface is null object package return super this throw true try typealias val var when while companion data override private public internal open sealed suspend println",
    rb: "alias and begin break case class def defined do else elsif end ensure false for if in module next nil not or redo rescue retry return self super then true undef unless until when while yield puts require attr_accessor",
    swift: "associatedtype class deinit enum extension func import init inout internal let operator private protocol public static struct subscript typealias var break case continue default defer do else fallthrough for guard if in repeat return switch where while as false is nil self Self super throw throws true try print",
    r: "if else repeat while function for in next break TRUE FALSE NULL Inf NaN NA library return print list",
    php: "abstract and array as break callable case catch class clone const continue declare default do echo else elseif empty extends final finally fn for foreach function global if implements include instanceof interface isset list match namespace new or print private protected public readonly require return static switch throw trait try unset use var while yield true false null",
    sql: "select from where and or not insert into values update set delete create table drop alter add column index primary key foreign references join left right inner outer on group by order having limit offset as distinct union all null is in like between case when then else end count sum avg min max",
    bash: "if then else elif fi case esac for while until do done in function select time return exit export local readonly echo printf read cd pwd source shift set unset true false",
    json: "true false null",
    yaml: "true false null",
    toml: "true false",
  };

  //: Keywords, then every name already written in the document, through
  //: `completeFromList`. The names are read at the moment the list is asked
  //: for, so a function defined a second ago is offered, and the word being
  //: typed is left out so the list never offers you what you have already got.
  //:
  //: **One function, kept, and it is not a style point.** The completion engine
  //: tells a source it is still waiting on from a new one by identity, and the
  //: language-data callback below runs on every transaction: returning a fresh
  //: closure each time made every keystroke a new source, the answer to the
  //: last one was thrown away as stale, and the list sat at "pending" forever
  //: (measured: `completionStatus` read "pending" 800ms after typing "hel",
  //: while the same source called by hand returned fifty options).
  //: **Snippets, per language** (INBOX 404): the short words VS Code expands
  //: into a statement's whole shape, through the same completion list, Enter
  //: or Tab to take, Tab to walk the stops. `[label, detail, template]`, the
  //: template in CodeMirror's snippet syntax (`${name}` a stop, `${}` the
  //: last), a tab at a line's start being one indent unit of the file's own.
  //: JavaScript, TypeScript and Python already have the packages' own set
  //: (function, for, if, try, class, import); these add what they lack.
  const DOC_CODE_SNIPPETS = {
    java: [
      ["main", "public static void main", "public static void main(String[] args) {\n\t${}\n}"],
      ["sout", "System.out.println", "System.out.println(${});"],
      ["fori", "for loop with an index", "for (int ${i} = 0; ${i} < ${n}; ${i}++) {\n\t${}\n}"],
      ["foreach", "for each item", "for (${Type} ${item} : ${items}) {\n\t${}\n}"],
      ["if", "if block", "if (${condition}) {\n\t${}\n}"],
      ["ifelse", "if, else", "if (${condition}) {\n\t${}\n} else {\n\t\n}"],
      ["while", "while loop", "while (${condition}) {\n\t${}\n}"],
      ["try", "try, catch", "try {\n\t${}\n} catch (${Exception} ${e}) {\n\t\n}"],
      ["class", "class", "public class ${Name} {\n\t${}\n}"],
      ["switch", "switch", "switch (${value}) {\n\tcase ${a}:\n\t\t${}\n\t\tbreak;\n\tdefault:\n\t\tbreak;\n}"],
    ],
    cs: [
      ["svm", "static void Main", "static void Main(string[] args)\n{\n\t${}\n}"],
      ["cw", "Console.WriteLine", "Console.WriteLine(${});"],
      ["prop", "property", "public ${int} ${Name} { get; set; }"],
      ["ctor", "constructor", "public ${Name}()\n{\n\t${}\n}"],
      ["for", "for loop", "for (int ${i} = 0; ${i} < ${n}; ${i}++)\n{\n\t${}\n}"],
      ["foreach", "foreach", "foreach (var ${item} in ${items})\n{\n\t${}\n}"],
      ["if", "if block", "if (${condition})\n{\n\t${}\n}"],
      ["while", "while loop", "while (${condition})\n{\n\t${}\n}"],
      ["try", "try, catch", "try\n{\n\t${}\n}\ncatch (${Exception} ${e})\n{\n\t\n}"],
      ["class", "class", "public class ${Name}\n{\n\t${}\n}"],
    ],
    c: [
      ["main", "int main", "int main(void) {\n\t${}\n\treturn 0;\n}"],
      ["include", "#include", "#include <${stdio.h}>"],
      ["printf", "printf", "printf(\"${}\\n\");"],
      ["for", "for loop", "for (int ${i} = 0; ${i} < ${n}; ${i}++) {\n\t${}\n}"],
      ["if", "if block", "if (${condition}) {\n\t${}\n}"],
      ["while", "while loop", "while (${condition}) {\n\t${}\n}"],
      ["struct", "struct", "struct ${name} {\n\t${}\n};"],
    ],
    cpp: [
      ["main", "int main", "int main() {\n\t${}\n\treturn 0;\n}"],
      ["include", "#include", "#include <${iostream}>"],
      ["cout", "std::cout", "std::cout << ${} << std::endl;"],
      ["for", "for loop", "for (int ${i} = 0; ${i} < ${n}; ++${i}) {\n\t${}\n}"],
      ["forr", "range for", "for (auto& ${item} : ${items}) {\n\t${}\n}"],
      ["if", "if block", "if (${condition}) {\n\t${}\n}"],
      ["while", "while loop", "while (${condition}) {\n\t${}\n}"],
      ["class", "class", "class ${Name} {\npublic:\n\t${Name}();\n\t${}\n};"],
      ["struct", "struct", "struct ${Name} {\n\t${}\n};"],
    ],
    go: [
      ["main", "package main", "package main\n\nimport \"fmt\"\n\nfunc main() {\n\t${}\n}"],
      ["func", "function", "func ${name}(${params}) ${error} {\n\t${}\n}"],
      ["fp", "fmt.Println", "fmt.Println(${})"],
      ["for", "for loop", "for ${i} := 0; ${i} < ${n}; ${i}++ {\n\t${}\n}"],
      ["forr", "for range", "for ${_}, ${v} := range ${items} {\n\t${}\n}"],
      ["if", "if block", "if ${condition} {\n\t${}\n}"],
      ["iferr", "if err != nil", "if err != nil {\n\treturn ${err}\n}"],
      ["struct", "struct type", "type ${Name} struct {\n\t${}\n}"],
    ],
    rs: [
      ["main", "fn main", "fn main() {\n\t${}\n}"],
      ["fn", "function", "fn ${name}(${params}) -> ${Type} {\n\t${}\n}"],
      ["println", "println!", "println!(\"${}\");"],
      ["for", "for loop", "for ${item} in ${items} {\n\t${}\n}"],
      ["if", "if block", "if ${condition} {\n\t${}\n}"],
      ["match", "match", "match ${value} {\n\t${pattern} => ${},\n\t_ => {}\n}"],
      ["struct", "struct", "struct ${Name} {\n\t${}\n}"],
      ["impl", "impl block", "impl ${Name} {\n\t${}\n}"],
    ],
    kt: [
      ["main", "fun main", "fun main() {\n\t${}\n}"],
      ["fun", "function", "fun ${name}(${params}): ${Unit} {\n\t${}\n}"],
      ["println", "println", "println(${})"],
      ["for", "for loop", "for (${item} in ${items}) {\n\t${}\n}"],
      ["if", "if block", "if (${condition}) {\n\t${}\n}"],
      ["when", "when", "when (${value}) {\n\t${a} -> ${}\n\telse -> {}\n}"],
      ["class", "class", "class ${Name} {\n\t${}\n}"],
    ],
    swift: [
      ["func", "function", "func ${name}(${params}) -> ${Void} {\n\t${}\n}"],
      ["print", "print", "print(${})"],
      ["for", "for loop", "for ${item} in ${items} {\n\t${}\n}"],
      ["if", "if block", "if ${condition} {\n\t${}\n}"],
      ["guard", "guard", "guard ${condition} else {\n\treturn${}\n}"],
      ["struct", "struct", "struct ${Name} {\n\t${}\n}"],
      ["class", "class", "class ${Name} {\n\t${}\n}"],
    ],
    rb: [
      ["def", "method", "def ${name}(${params})\n\t${}\nend"],
      ["class", "class", "class ${Name}\n\t${}\nend"],
      ["each", "each block", "${items}.each do |${item}|\n\t${}\nend"],
      ["if", "if block", "if ${condition}\n\t${}\nend"],
      ["puts", "puts", "puts ${}"],
    ],
    php: [
      ["function", "function", "function ${name}(${params}) {\n\t${}\n}"],
      ["foreach", "foreach", "foreach (${$items} as ${$item}) {\n\t${}\n}"],
      ["if", "if block", "if (${condition}) {\n\t${}\n}"],
      ["class", "class", "class ${Name} {\n\t${}\n}"],
      ["echo", "echo", "echo ${};"],
    ],
    r: [
      ["function", "function", "${name} <- function(${params}) {\n\t${}\n}"],
      ["for", "for loop", "for (${i} in ${seq}) {\n\t${}\n}"],
      ["if", "if block", "if (${condition}) {\n\t${}\n}"],
    ],
    sql: [
      ["sel", "SELECT ... FROM", "SELECT ${*} FROM ${table};"],
      ["selw", "SELECT ... WHERE", "SELECT ${*} FROM ${table} WHERE ${condition};"],
      ["ins", "INSERT INTO", "INSERT INTO ${table} (${columns}) VALUES (${values});"],
      ["upd", "UPDATE ... SET", "UPDATE ${table} SET ${column} = ${value} WHERE ${condition};"],
      ["del", "DELETE FROM", "DELETE FROM ${table} WHERE ${condition};"],
      ["ct", "CREATE TABLE", "CREATE TABLE ${name} (\n\t${id} INTEGER PRIMARY KEY,\n\t${}\n);"],
      ["join", "JOIN ... ON", "JOIN ${table} ON ${a} = ${b}"],
    ],
    bash: [
      ["shebang", "#!/usr/bin/env bash", "#!/usr/bin/env bash\nset -euo pipefail\n${}"],
      ["if", "if block", "if [ ${condition} ]; then\n\t${}\nfi"],
      ["for", "for loop", "for ${item} in ${items}; do\n\t${}\ndone"],
      ["while", "while loop", "while ${condition}; do\n\t${}\ndone"],
      ["func", "function", "${name}() {\n\t${}\n}"],
      ["case", "case", "case ${value} in\n\t${pattern})\n\t\t${}\n\t\t;;\n\t*)\n\t\t;;\nesac"],
    ],
    py: [
      ["main", "if __name__ == \"__main__\"", "if __name__ == \"__main__\":\n\t${main()}"],
      ["with", "with block", "with ${open(path)} as ${f}:\n\t${}"],
      ["adef", "async def", "async def ${name}(${params}):\n\t${}"],
      ["elif", "elif", "elif ${condition}:\n\t${}"],
    ],
    js: [
      ["log", "console.log", "console.log(${});"],
      ["arrow", "arrow function", "const ${name} = (${params}) => {\n\t${}\n};"],
      ["afn", "async function", "async function ${name}(${params}) {\n\t${}\n}"],
      ["switch", "switch", "switch (${value}) {\n\tcase ${a}:\n\t\t${}\n\t\tbreak;\n\tdefault:\n\t\tbreak;\n}"],
    ],
  };

  DOC_CODE_SNIPPETS.ts = DOC_CODE_SNIPPETS.js;

  //: The snippet rows for a file type, built once per type (the engine tells
  //: options apart by identity too, and a list rebuilt per keystroke resets
  //: the chosen row). Above the keywords, so `for` offers the loop's shape
  //: before the bare word.
  const docCodeSnippetCache = new Map();

  function docCodeSnippetOptions(CM, ext) {
    if (docCodeSnippetCache.has(ext)) return docCodeSnippetCache.get(ext);
    const options = (DOC_CODE_SNIPPETS[ext] || []).map(([label, detail, template]) =>
      CM.autocomplete.snippetCompletion(template, { label, detail, type: "keyword", boost: 1 })
    );
    docCodeSnippetCache.set(ext, options);
    return options;
  }

  //: **p5.js names in a sketch** (OPEN 1139): a JavaScript document that
  //: defines `setup` or `draw` (run-core.js's test for a sketch) is offered the
  //: vendored p5.min.js's most used names with their arguments. Written here
  //: rather than read out of the 1 MB bundle while typing;
  //: tests/test_code_documents.py checks every name is in that bundle.
  const DOC_P5_SKETCH = /\bfunction\s+(?:setup|draw)\s*\(/;

  const DOC_P5_NAMES = [
    ["createCanvas", "(w, h)"], ["resizeCanvas", "(w, h)"], ["background", "(colour)"], ["clear", "()"],
    ["fill", "(colour)"], ["noFill", "()"], ["stroke", "(colour)"], ["noStroke", "()"], ["strokeWeight", "(weight)"],
    ["colorMode", "(mode, max)"], ["color", "(r, g, b, a)"], ["lerpColor", "(from, to, amount)"],
    ["ellipse", "(x, y, w, h)"], ["circle", "(x, y, d)"], ["rect", "(x, y, w, h)"], ["square", "(x, y, s)"],
    ["line", "(x1, y1, x2, y2)"], ["point", "(x, y)"], ["triangle", "(x1, y1, x2, y2, x3, y3)"],
    ["quad", "(x1, y1, x2, y2, x3, y3, x4, y4)"], ["arc", "(x, y, w, h, start, stop)"],
    ["beginShape", "()"], ["vertex", "(x, y)"], ["endShape", "(CLOSE)"],
    ["text", "(str, x, y)"], ["textSize", "(size)"], ["textAlign", "(horizontal, vertical)"], ["textFont", "(font)"],
    ["push", "()"], ["pop", "()"], ["translate", "(x, y)"], ["rotate", "(angle)"], ["scale", "(s)"], ["angleMode", "(DEGREES)"],
    ["random", "(min, max)"], ["randomSeed", "(seed)"], ["noise", "(x, y)"], ["map", "(value, start1, stop1, start2, stop2)"],
    ["constrain", "(n, low, high)"], ["dist", "(x1, y1, x2, y2)"], ["lerp", "(start, stop, amount)"],
    ["radians", "(degrees)"], ["degrees", "(radians)"],
    ["frameRate", "(fps)"], ["noLoop", "()"], ["loop", "()"], ["redraw", "()"], ["millis", "()"],
    ["createVector", "(x, y)"], ["loadImage", "(path)"], ["image", "(img, x, y, w, h)"],
    ["imageMode", "(CENTER)"], ["rectMode", "(CENTER)"], ["ellipseMode", "(CORNER)"], ["keyIsDown", "(keyCode)"],
    ["width", ""], ["height", ""], ["mouseX", ""], ["mouseY", ""], ["pmouseX", ""], ["pmouseY", ""],
    ["mouseIsPressed", ""], ["keyIsPressed", ""], ["key", ""], ["keyCode", ""], ["frameCount", ""],
    ["windowWidth", ""], ["windowHeight", ""], ["PI", ""], ["TWO_PI", ""], ["HALF_PI", ""],
    ["CENTER", ""], ["CORNER", ""], ["CLOSE", ""], ["DEGREES", ""], ["RADIANS", ""],
    ["preload", "()"], ["windowResized", "()"], ["mousePressed", "()"], ["mouseReleased", "()"],
    ["mouseDragged", "()"], ["keyPressed", "()"], ["keyReleased", "()"],
  ];

  function docP5Source() {
    const options = DOC_P5_NAMES.map(([label, args]) => ({
      label,
      type: args ? "function" : /^[A-Z_]+$/.test(label) ? "constant" : "variable",
      detail: args ? `${args} p5` : "p5",
      boost: 1,
    }));
    //: **Remembered per rope node** (L-documents-2581): the check runs on every completion
    //: query, and testing the whole text built a 10,000-line string again on each key.
    //: CodeMirror shares untouched nodes between edits, so only the edited path is read.
    //: A leaf ends on a line break, so `function` and `setup` split over one is missed.
    const seen = new WeakMap();
    const sketch = (text) => {
      let found = seen.get(text);
      if (found === undefined) {
        found = text.children ? text.children.some(sketch) : DOC_P5_SKETCH.test(text.toString());
        seen.set(text, found);
      }
      return found;
    };
    return (context) => {
      if (context.matchBefore(/\.\w*$/)) return null;
      const word = context.matchBefore(/[A-Za-z_]\w*/);
      if (!word || (word.from === word.to && !context.explicit)) return null;
      if (!sketch(context.state.doc)) return null;
      return { from: word.from, options, validFor: /^\w*$/ };
    };
  }

  function docNativeSnippets(CM, ext) {
    if (!docNativeSnippetCache) {
      const quiet = ["String", "FormatString", "TemplateString", "Comment", "LineComment", "BlockComment", "RegExp"];
      //: Never after a dot: `math.` is a member, not the start of a statement.
      const source = (key) => {
        const list = CM.autocomplete.ifNotIn(quiet, CM.autocomplete.completeFromList(docCodeSnippetOptions(CM, key)));
        return (context) => (context.matchBefore(/\.\w*$/) ? null : list(context));
      };
      //: The names a script starts from; their members follow the dot (`docJsMemberSource`).
      const globals = CM.autocomplete.completeFromList(`${Object.keys(DOC_JS_MEMBERS).join(" ")} document window fetch setTimeout setInterval Promise Map Set Date`.split(" ").map((label) => ({ label, type: "variable", boost: -1 })));
      docNativeSnippetCache = {
        py: [
          CM.python.pythonLanguage.data.of({ autocomplete: source("py") }),
          CM.python.pythonLanguage.data.of({ autocomplete: CM.autocomplete.ifNotIn(quiet, docPyStdlibSource(CM)) }),
        ],
        js: [
          CM.javascript.javascriptLanguage.data.of({ autocomplete: source("js") }),
          CM.javascript.javascriptLanguage.data.of({ autocomplete: CM.autocomplete.ifNotIn(quiet, (context) => (context.matchBefore(/\.\w*$/) ? null : globals(context))) }),
          CM.javascript.javascriptLanguage.data.of({ autocomplete: CM.autocomplete.ifNotIn(quiet, docP5Source()) }),
          CM.javascript.javascriptLanguage.data.of({ autocomplete: CM.autocomplete.ifNotIn(quiet, docJsMemberSource()) }),
        ],
      };
    }
    if (ext === "py") return docNativeSnippetCache.py;
    if (ext === "js" || ext === "ts") return docNativeSnippetCache.js;
    return [];
  }

  function docPyStdlibTable() {
    if (!docPyStdlibLoad) {
      docPyStdlibLoad = api("/vendor/python-stdlib/stdlib.json", { silent: true })
        .then((response) => response.json())
        .then((table) => table?.modules || {})
        .catch(() => {
          docPyStdlibLoad = null;
          return {};
        });
    }
    return docPyStdlibLoad;
  }

  //: The file's module names: alias to module, from its import lines.
  function docPyImports(text) {
    const found = new Map();
    for (const m of String(text).matchAll(/^[ \t]*import[ \t]+([^\n#]+)/gm)) {
      for (const part of m[1].split(",")) {
        const [, mod, alias] = /^\s*([\w.]+)(?:\s+as\s+(\w+))?\s*$/.exec(part) || [];
        if (mod) found.set(alias || mod, mod);
      }
    }
    for (const m of String(text).matchAll(/^[ \t]*from[ \t]+([\w.]+)[ \t]+import[ \t]+\(?([^\n#)]+)/gm)) {
      for (const part of m[2].split(",")) {
        const [, name, alias] = /^\s*(\w+)(?:\s+as\s+(\w+))?\s*$/.exec(part) || [];
        if (name) found.set(alias || name, `${m[1]}.${name}`);
      }
    }
    return found;
  }

  //: The rows for `name.` (or `a.b.`) in a file, or null.
  function docPyStdlibRows(modules, imports, dotted) {
    const head = dotted.split(".")[0];
    const base = imports.get(head);
    if (!base) return null;
    const full = [base, ...dotted.split(".").slice(1)].join(".");
    const rows = modules[full];
    if (!rows) return null;
    //: A submodule is a name after the dot too (`os.path`), and the table keeps it as a module of its own.
    const listed = new Set(rows.map((row) => row[0]));
    const under = Object.keys(modules)
      .filter((key) => key.startsWith(`${full}.`))
      .map((key) => key.slice(full.length + 1))
      .filter((name) => !name.includes(".") && !listed.has(name));
    return rows.concat(under.map((name) => [name, "namespace", "", ""]));
  }

  function docPyStdlibSource(CM) {
    return async (context) => {
      const before = context.matchBefore(/[A-Za-z_][\w]*(?:\.[A-Za-z_][\w]*)*\.\w*/);
      if (!before) return null;
      const dot = before.text.lastIndexOf(".");
      const modules = await docPyStdlibTable();
      const rows = docPyStdlibRows(modules, docPyImports(docStr(context.state.doc)), before.text.slice(0, dot));
      if (!rows) return null;
      const type = { function: "function", class: "class", constant: "constant", namespace: "namespace" };
      return {
        from: before.from + dot + 1,
        validFor: /^\w*$/,
        options: rows.map(([label, kind, signature, doc]) => ({
          label,
          //: Constants after the names a person types (1031 CE1: `os.pa` listed
          //: P_ALL and O_PATH above `path`, every row alike at a boost of 2).
          boost: kind === "constant" ? -1 : 2,
          type: type[kind] || "variable",
          detail: signature ? signature.slice(label.length) : "",
          info: doc || undefined,
        })),
      };
    };
  }

  //: **Members after a dot, in JavaScript and TypeScript** (1031 CE1: `console.l`
  //: offered nothing). The browser's own globals by name, an object literal the
  //: file declares by its keys, and for any other receiver the methods an array,
  //: a string or a promise share, below the rest.
  const DOC_JS_MEMBERS = {
    console: "log warn error info debug table dir time timeEnd assert count group groupEnd trace clear",
    Math: "abs ceil floor round trunc sign sqrt cbrt pow exp log log2 log10 min max random sin cos tan atan atan2 hypot PI E",
    JSON: "parse stringify",
    Object: "keys values entries assign freeze fromEntries create defineProperty getPrototypeOf",
    Array: "isArray from of",
    Number: "isInteger isFinite isNaN parseFloat parseInt MAX_SAFE_INTEGER EPSILON",
    String: "fromCharCode raw",
    Promise: "all allSettled race resolve reject any",
    Date: "now parse UTC",
    document: "querySelector querySelectorAll getElementById createElement addEventListener body title",
    window: "addEventListener setTimeout setInterval fetch localStorage location innerWidth innerHeight requestAnimationFrame",
    localStorage: "getItem setItem removeItem clear",
  };

  const DOC_JS_COMMON_MEMBERS = "map filter reduce forEach find findIndex some every includes join slice splice push pop shift unshift sort reverse indexOf length concat flat flatMap split trim toUpperCase toLowerCase replace replaceAll startsWith endsWith padStart padEnd then catch finally";

  //: The keys of `const name = { a: 1, b() {} }` in the file, or an empty list.
  function docJsObjectKeys(text, name) {
    const body = new RegExp(`\\b(?:const|let|var)\\s+${name}\\s*=\\s*\\{([^}]*)\\}`).exec(text)?.[1] || "";
    return [...body.matchAll(/(?:^|,)\s*(\w+)\s*[:(]/g)].map((m) => m[1]);
  }

  function docJsMemberSource() {
    //: What an array has, for a receiver declared as an array literal (L-documents-295): not the string and promise names.
    const arrayMembers = "map filter reduce reduceRight forEach find findIndex findLast some every includes join slice splice push pop shift unshift sort reverse indexOf lastIndexOf length concat flat flatMap fill keys values entries at";
    //: True for `const name = [` in the file.
    const isArrayLiteral = (text, name) => new RegExp(`\\b(?:const|let|var)\\s+${name}\\s*=\\s*\\[`).test(text);
    return (context) => {
      const ext = docFileType().ext;
      if (ext !== "js" && ext !== "ts") return null;
      const before = context.matchBefore(/(?:[A-Za-z_$][\w$]*|[)\]])\??\.[\w$]*$/);
      if (!before) return null;
      const dot = before.text.lastIndexOf(".");
      const receiver = before.text.slice(0, dot).replace(/\?$/, "");
      const text = docStr(context.state.doc);
      const own = /^[\w$]+$/.test(receiver) ? docJsObjectKeys(text, receiver) : [];
      const listed = (DOC_JS_MEMBERS[receiver] || "").split(" ").filter(Boolean);
      const rows = (names, boost, detail) => names.map((label) => ({ label, boost, detail, type: /^[A-Z_0-9]+$/.test(label) ? "constant" : "method" }));
      const array = !own.length && !listed.length && /^[\w$]+$/.test(receiver) && isArrayLiteral(text, receiver);
      const options = own.length || listed.length
        ? [...rows(own, 3, "this file"), ...rows(listed, 2, receiver)]
        : array
          ? rows(arrayMembers.split(" "), 2, "array")
          : rows(DOC_JS_COMMON_MEMBERS.split(" "), -2, "array, string or promise");
      return { from: before.from + dot + 1, validFor: /^[\w$]*$/, options };
    };
  }

  //: The names a file uses, scanned once per document version (the editor's text
  //: object is the same until it changes), with how many times each shows.
  const docNameScans = new WeakMap();

  //: The checks' timing, and no hover card of findings while a pointer menu
  //: is open (OPEN 1089): the menu is what the pointer is on, and prose
  //: documents already hold their own finding cards back the same way
  //: (`docOpenSuggestFor`).
  const DOC_LINT_CONFIG = {
    //: How long typing has to pause before a check runs: a half-typed line is not underlined while it is being typed.
    delay: 750,
    tooltipFilter: (diagnostics) => (docPointerMenuOpen() ? [] : diagnostics),
  };
  Object.assign(window, {
    DOC_CHECK_MAX_CHARS, DOC_CHECK_TREE, DOC_CODE_KEYWORDS, DOC_CODE_SNIPPETS, DOC_LINT_CONFIG, docCodeLintSource, docCodeSnippetOptions,
    docJsonErrorAt, docNameScans, docNativeSnippets, docPyImports, docPyStdlibRows, docPyStdlibTable, docTreeDiagnostics,
  });
})();
