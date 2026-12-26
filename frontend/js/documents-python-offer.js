// documents-python-offer.js: a document that holds Python is offered as Python,
// once (L-documents-8501).
//
// Pasted or typed code lands in a Markdown document, where it has no colours,
// no checks and no Run. The offer is two buttons in the status bar's empty
// room, so the page does not move for it (L-documents-1545 took a banner out of
// there): Treat as Python is the file type menu's own change, with its Undo, and
// Run's output then docks under the code. Either answer is remembered for that
// document, so it is asked once.

(() => {
  const OFFER_KEY = "doc-python-asked";

  // DOC-PYTHON-PURE-START
  //: Lines only Python writes. Prose has "import tax" and "for a while", so each is whole-line.
  const PY_SURE = [
    /^\s*(?:async\s+)?def \w+\(.*\)?.*[:,(]$/,
    /^\s*class \w+(?:\(.*\))?:$/,
    /^import [\w.]+(?: as \w+)?(?:, ?[\w.]+(?: as \w+)?)*$/,
    /^from [\w.]+ import (?:\(|\*|\w+(?: as \w+)?(?:, ?\w+(?: as \w+)?)*,?)$/,
    /^\s*(?:for \w+(?:, ?\w+)* in .+|while .+|(?:el)?if .+|else|try|except(?: .+)?|finally|with .+ as \w+):$/,
    /^\s*print\(.*\)$/,
  ];
  //: Lines Python shares with other languages: they count towards the whole, and prove nothing alone.
  const PY_FITS = [
    /^\s*#/, /^\s*@\w[\w.]*(?:\(.*\))?$/, /^\s*(?:return|yield|raise|assert|pass|break|continue|del|global|await)\b[^.]*(?:\.\w[^.]*)*$/,
    /^\s*[\w.[\]"', ]+\s*(?::\s*[\w.[\], |]+)?\s*(?:[-+*/%]|\*\*|\/\/)?=\s*\S/, /^\s*[\w.]+\(.*\)?,?$/, /^\s*[)\]}]+[,:)\]}.\w()]*$/, /^\s+[^\s].*[,([{]$/, /^\s+["'\w].*["')\]}]$/,
  ];
  const PY_NOT = [/^\s*(?:const|let|var|function|public|private|#include|package|fn|func)\b/, /[;{]\s*$/, /^\s*(?:```|~~~|\||>|[-*+] |\[[ xX]\] )/];

  //: Whether the whole text is a Python file: two lines or more, one that only Python writes, and nine lines in
  //: ten that fit. A page of prose with one fenced block is prose, and so is a list. The first 200 lines answer.
  function docHoldsPython(text) {
    const code = String(text || "").slice(0, 20000).replace(/("""|''')[\s\S]*?(?:\1|$)/g, '""');
    const lines = code.split("\n").map((line) => line.replace(/(?<=\S)\s+#\s.*$/, "").trimEnd()).filter((line) => line.trim()).slice(0, 200);
    if (lines.length < 2) return false;
    let sure = 0;
    let fits = 0;
    for (const line of lines) {
      if (PY_NOT.some((re) => re.test(line))) continue;
      if (PY_SURE.some((re) => re.test(line))) sure += 1;
      else if (line.trim() !== '""' && !PY_FITS.some((re) => re.test(line))) continue;
      fits += 1;
    }
    return sure > 0 && fits / lines.length >= 0.9;
  }
  // DOC-PYTHON-PURE-END

  const asked = () => prefs.json(OFFER_KEY, []);

  function answered(id) {
    prefs.setJSON(OFFER_KEY, [...asked().filter((one) => one !== id), id].slice(-200));
    place(false);
  }

  function offer() {
    const host = Object.assign(document.createElement("span"), { id: "doc-python-offer", className: "doc-python-offer" });
    host.setAttribute("role", "group");
    host.setAttribute("aria-label", "This reads as Python");
    const yes = smallButton("ph:file-py Treat as Python", "Colours, checks and Run, with the output under the code", async () => {
      answered(currentDoc.id);
      await docTypeState.choose("py");
      docCmView?.focus();
    });
    yes.classList.add("doc-statusbar-item", "doc-statusbar-button");
    const no = smallButton("ph:x", "Keep it as it is", () => {
      answered(currentDoc.id);
      docCmView?.focus();
    });
    host.append(yes, no);
    return host;
  }

  function place(show) {
    const there = $("doc-python-offer");
    if (!show) there?.remove();
    else if (!there) $("doc-statusbar")?.querySelector(".doc-statusbar-spacer")?.before(offer());
  }

  function look() {
    const doc = currentDoc;
    if (!doc || !["md", "txt"].includes(docFileType().ext) || asked().includes(doc.id)) return place(false);
    place(/\.py$/i.test($("doc-title").value.trim()) || docHoldsPython(docText()));
  }

  document.addEventListener("doc-shown", look);
  document.addEventListener("doc-saved", look);
})();
