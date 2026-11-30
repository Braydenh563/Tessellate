// reply-kit.js, part 2: the calculator's TeX reader (an equation's TeX read as the sum Work out reads, and the reverse). Shares the ReplyKit object with reply-kit.js.
(() => {
  const Kit = window.ReplyKit;


  // CALC-TEX-BEGIN
  const calcTex = {
    //: An equation's TeX as the sum Work out reads ("\frac{1}{2}+3" to
    //: "((1)/(2))+3"), or null when it is not made of numbers and the signs the
    //: evaluator reads (a letter, a root, a symbol), so a number-free equation
    //: shows no value.
    toSum(tex) {
      let sum = String(tex || "").replace(/\\left|\\right/g, "").replace(/\\[,;: ]/g, " ");
      sum = sum.replace(/\\cdot|\\times/g, "*").replace(/\\div/g, "/").replace(/\\%/g, "%");
      //: The innermost fraction first, so a nested one unwinds from the inside.
      for (let i = 0; i < 8 && sum.includes("\\frac"); i++) sum = sum.replace(/\\frac\{([^{}]*)\}\{([^{}]*)\}/g, "(($1)/($2))");
      sum = sum.replace(/\^\{([^{}]*)\}/g, "^($1)").replace(/\{/g, "(").replace(/\}/g, ")");
      const plain = /^[0-9+\-*/^().,%\s]+$/.test(sum) && /\d/.test(sum);
      return plain && /[+\-*/^%]/.test(sum.replace(/^\s*-/, "")) ? sum.trim() : null;
    },

    //: Whether a typed sum is still being written: it ends in a sign, a joining word ("5 km to") or has a bracket not yet closed. Such a sum is not an error yet (INBOX 1579).
    pending(text) {
      const sum = String(text || "").trim();
      if (!sum) return false;
      const open = (sum.match(/\(/g) || []).length > (sum.match(/\)/g) || []).length;
      return open || /[-+*/×÷^(√∛]$/.test(sum) || /\b(?:of|to|in|into|as|from|plus|minus|times|over|by|and|per|sin|cos|tan|asin|acos|atan|sinh|cosh|tanh|ln|log|sqrt|cbrt|exp|abs)$/i.test(sum);
    },

    //: **The sum as typeset maths, as it is typed** (INBOX 1579): `12*(3+4)` as 12 × (3 + 4), `2^10` with a raised 10, `sqrt(16)` under a root, `pi` as π, `sin(30)` upright, words in text. It reads whatever is typed, unfinished or not, and never throws: a sign with nothing after it leaves an empty box, not a failure. The raw text stays in the field; this is only what is drawn under it. Returns TeX, "" for nothing.
    live(text) {
      const names = {
        sin: "\\sin", cos: "\\cos", tan: "\\tan", sinh: "\\sinh", cosh: "\\cosh", tanh: "\\tanh", ln: "\\ln", log: "\\log", lg: "\\lg", exp: "\\exp",
        asin: "\\arcsin", arcsin: "\\arcsin", acos: "\\arccos", arccos: "\\arccos", atan: "\\arctan", arctan: "\\arctan", log2: "\\log_{2}", log10: "\\log_{10}",
      };
      const consts = { pi: "\\pi", π: "\\pi", tau: "\\tau", τ: "\\tau", e: "e" };
      //: The empty box the math renderer draws where a sign has nothing after it yet.
      const slot = "\u25a1";
      //: The bracket that opens at `from`: its inside and where it ends (a bracket never closed runs to the end).
      const inside = (s, from) => {
        let depth = 0;
        for (let j = from; j < s.length; j++) {
          if (s[j] === "(") depth++;
          else if (s[j] === ")" && !--depth) return [s.slice(from + 1, j), j + 1];
        }
        return [s.slice(from + 1), s.length];
      };
      //: What a root or a power takes: a bracket, or the number or name right after it.
      const operand = (s, at) => {
        if (s[at] === "(") {
          const [body, end] = inside(s, at);
          return [walk(body) || slot, end];
        }
        const m = /^(?:-?\d[\d.]*|[A-Za-z]+|[πτ])/.exec(s.slice(at));
        if (!m) return [slot, at];
        const w = m[0].toLowerCase();
        return [w in consts ? consts[w] : m[0], at + m[0].length];
      };
      const known = (w) => w in names || w in consts || w === "sqrt" || w === "cbrt";
      const walk = (s) => {
        let out = "";
        let word = "";
        const flush = () => {
          if (word) out += `${out ? "\\;" : ""}\\text{${word}}\\;`;
          word = "";
        };
        for (let i = 0; i < s.length; ) {
          const c = s[i];
          const rest = s.slice(i);
          let m;
          if (/\s/.test(c)) i++;
          else if ((m = /^[A-Za-z]+[0-9]{0,2}|^[πτ]/.exec(rest))) {
            //: A whole word, or a name with figures run on ("log10", "e2"); never the front of a longer word ("tangent").
            let w = m[0].toLowerCase();
            if (!known(w)) w = w.replace(/[0-9]+$/, "");
            if (!known(w)) {
              word += `${word ? " " : ""}${m[0]}`;
              i += m[0].length;
              continue;
            }
            flush();
            i += w.length;
            if (w === "sqrt" || w === "cbrt") {
              const [body, end] = operand(s, i);
              out += w === "cbrt" ? `\\sqrt[3]{${body}}` : `\\sqrt{${body}}`;
              i = end;
            } else out += w in names ? `${names[w]} ` : consts[w];
          } else {
            flush();
            i++;
            if (/\d|\./.test(c)) {
              const n = /^(?:\d[\d,]*\.?\d*|\.\d+)/.exec(rest)?.[0] || c;
              out += n.replace(/,/g, "");
              i += n.length - 1;
            } else if ("*×·⋅".includes(c)) out += " \\times ";
            else if ("/÷".includes(c)) out += " \\div ";
            else if (c === "−" || c === "-") out += "−";
            else if ("+=()!".includes(c)) out += c;
            else if (c === "%") out += "\\%";
            else if (c === "²" || c === "³") out += c === "²" ? "^{2}" : "^{3}";
            else if (c === "°") out += "^{\\circ}";
            else if (c === "^") {
              const [body, end] = operand(s, i);
              out += `^{${body}}`;
              i = end;
            } else if (c === "√" || c === "∛") {
              const [body, end] = operand(s, i);
              out += c === "∛" ? `\\sqrt[3]{${body}}` : `\\sqrt{${body}}`;
              i = end;
            } else if (/[^\x00-\x7f]/.test(c)) out += `\\text{${c}}`;
          }
        }
        flush();
        return out.replace(/(?:\\;)+$/, "").trim();
      };
      return walk(String(text || ""));
    },

    //: A worked-out sum as an equation to write: "12 * (3 + 4)" and "84" to
    //: "12 \times (3 + 4) = 84"; words ("15% of 80", "5 km to miles") stay words
    //: in `\text`.
    toTex(input, figure) {
      const escapes = { "%": "\\%", $: "\\$", "&": "\\&", "#": "\\#", _: "\\_", "{": "\\{", "}": "\\}", "\\": "\\textbackslash{}", "^": "\\^{}", "~": "\\~{}" };
      const words = (text) => `\\text{${text.replace(/[%$&#_{}\\^~]/g, (c) => escapes[c])}}`;
      const side = (text) => {
        if (!/^[0-9+\-*/^().,%\s×÷]+$/.test(text) || !/\d/.test(text)) return words(text);
        const group = String.raw`(\d[\d.,]*|\([^()]*\))`;
        const bare = (part) => (part.startsWith("(") ? part.slice(1, -1) : part);
        return text
          .replace(/\s*[*×]\s*/g, () => " \\times ")
          .replace(new RegExp(`${group}\\s*[/÷]\\s*${group}`, "g"), (_all, top, bottom) => `\\frac{${bare(top)}}{${bare(bottom)}}`)
          .replace(/\s*[/÷]\s*/g, " \\div ")
          .replace(new RegExp(String.raw`\^\s*(-?\d[\d.,]*|\([^()]*\))`, "g"), (_all, power) => `^{${bare(power)}}`)
          .replace(/%/g, "\\%")
          .trim();
      };
      return `${side(String(input || "").trim())} = ${side(String(figure || "").trim())}`;
    },
  };

  //: **The scientific reader** (INBOX 1579): a sum with functions, constants and a factorial, read by a small
  //: tokenizer and a recursive descent, never `eval` or `Function`. `evaluate(text, {angle})` answers
  //: `{value, angled}` or throws an `Error` whose `.sci` is true: `.notMath` when the text is not a sum at all
  //: (words, units: the server's reader gets it) and a message otherwise ("divide by zero").
  calcTex.sci = {
    functions: {
      sin: "trig", cos: "trig", tan: "trig", asin: "arc", acos: "arc", atan: "arc",
      sinh: Math.sinh, cosh: Math.cosh, tanh: Math.tanh,
      ln: Math.log, log: Math.log10, log2: Math.log2, lg: Math.log10, sqrt: Math.sqrt, cbrt: Math.cbrt,
      abs: Math.abs, exp: Math.exp, floor: Math.floor, ceil: Math.ceil, round: Math.round,
    },
    aliases: { arcsin: "asin", arccos: "acos", arctan: "atan", log10: "log", "√": "sqrt", "∛": "cbrt" },
    constants: { pi: Math.PI, π: Math.PI, e: Math.E, tau: 2 * Math.PI, τ: 2 * Math.PI },

    tokens(text) {
      const out = [];
      const src = String(text).replace(/(\d),(?=\d{3}\b)/g, "$1").replace(/²/g, "^2").replace(/³/g, "^3").replace(/[−–]/g, "-").replace(/[×·⋅]/g, "*").replace(/÷/g, "/");
      const bad = (words, notMath) => Object.assign(new Error(words), { sci: true, notMath });
      for (let i = 0; i < src.length; ) {
        const c = src[i];
        if (/\s/.test(c)) i++;
        else if (/[0-9.]/.test(c)) {
          const m = /^(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+(?![\w]))?/.exec(src.slice(i));
          if (!m) throw bad("A number is not finished.", false);
          out.push({ n: Number(m[0]) });
          i += m[0].length;
        } else if (/[a-zA-Zπτ√∛]/.test(c)) {
          const word = /^(?:[a-zA-Z]+[0-9]{0,2}|[πτ√∛])/.exec(src.slice(i))[0];
          const sci = calcTex.sci;
          const known = (w) => w in sci.functions || w in sci.aliases || w in sci.constants;
          //: A word may run into what follows ("sin30", "sinpi"): the longest known name first.
          let cut = word.length;
          while (cut > 0 && !known(word.slice(0, cut).toLowerCase())) cut--;
          if (!cut) throw bad("Not a sum.", true);
          const low = word.slice(0, cut).toLowerCase();
          out.push(low in sci.constants ? { n: sci.constants[low], c: true } : { f: sci.aliases[low] || low });
          i += cut;
        } else if ("+-*/^()!%".includes(c)) {
          out.push({ op: c });
          i++;
        } else throw bad("Not a sum.", true);
      }
      return out;
    },

    evaluate(text, { angle = "deg" } = {}) {
      const sci = calcTex.sci;
      const tokens = sci.tokens(text);
      const bad = (words) => Object.assign(new Error(words), { sci: true });
      let at = 0;
      let angled = false;
      const peek = () => tokens[at];
      const isOp = (...ops) => peek()?.op !== undefined && ops.includes(peek().op);
      const starts = (t) => t && (t.n !== undefined || t.f !== undefined || t.op === "(");
      //: What may follow a value with no sign between ("2pi", "3(4)", "2sin(30)"); two plain numbers side by side are not a product.
      const joins = (t) => t && (t.c || t.f !== undefined || t.op === "(");
      const toRad = (x) => (angle === "deg" ? (x * Math.PI) / 180 : x);
      const fromRad = (x) => (angle === "deg" ? (x * 180) / Math.PI : x);
      const fact = (x) => {
        if (!Number.isInteger(x) || x < 0 || x > 170) throw bad("A factorial needs a whole number from 0 to 170.");
        let r = 1;
        for (let k = 2; k <= x; k++) r *= k;
        return r;
      };
      const apply = (name, x) => {
        const f = sci.functions[name];
        if (!f) throw bad(`${name} is not a function here.`);
        if (f === "trig") {
          angled = true;
          const r = toRad(x);
          if (name === "tan" && Math.abs(Math.cos(r)) < 1e-12) throw bad("tan is undefined there.");
          const v = Math[name](r);
          return Math.abs(v) < 1e-12 ? 0 : v;
        }
        if (f === "arc") {
          angled = true;
          if (Math.abs(x) > 1 && name !== "atan") throw bad(`${name} needs a number from -1 to 1.`);
          return fromRad(Math[name](x));
        }
        if ((name === "ln" || name === "log" || name === "log2" || name === "lg") && x <= 0) throw bad("A logarithm needs a number above 0.");
        if (name === "sqrt" && x < 0) throw bad("There is no real square root of a negative number.");
        return f(x);
      };
      const primary = () => {
        const t = tokens[at++];
        if (!t) throw bad("The sum is not finished.");
        if (t.n !== undefined) return t.n;
        if (t.f) {
          //: A function takes its bracket, or the one number, constant or function after it ("sin 30", "sqrt16").
          if (isOp("(")) return apply(t.f, primary());
          if (starts(peek()) && !isOp("(")) return apply(t.f, postfix(true));
          throw bad(`${t.f} needs a number after it.`);
        }
        if (t.op === "(") {
          const v = expr();
          if (!isOp(")")) throw bad("A bracket is not closed.");
          at++;
          return v;
        }
        throw bad(t.op === ")" ? "A bracket closes with none open." : "The sum is not finished.");
      };
      const postfix = (bare = false) => {
        let v = primary();
        while (true) {
          if (isOp("!")) {
            at++;
            v = fact(v);
          } else if (!bare && isOp("%") && !starts(tokens[at + 1])) {
            at++;
            v /= 100;
          } else return v;
        }
      };
      const power = () => {
        const base = postfix();
        if (!isOp("^")) return base;
        at++;
        return base ** unary();
      };
      const unary = () => {
        if (isOp("-")) return (at++, -unary());
        if (isOp("+")) return (at++, unary());
        return power();
      };
      const term = () => {
        let v = unary();
        while (true) {
          if (isOp("*")) (at++, (v *= unary()));
          else if (isOp("/")) {
            at++;
            const d = unary();
            if (d === 0) throw bad("Cannot divide by zero.");
            v /= d;
          } else if (isOp("%") && starts(tokens[at + 1])) {
            at++;
            const d = unary();
            if (d === 0) throw bad("Cannot divide by zero.");
            v %= d;
          } else if (joins(peek())) v *= unary();
          else return v;
        }
      };
      const expr = () => {
        let v = term();
        while (isOp("+", "-")) v = tokens[at++].op === "+" ? v + term() : v - term();
        return v;
      };
      if (!tokens.length) throw Object.assign(new Error("Nothing to work out."), { sci: true, notMath: true });
      const value = expr();
      if (at < tokens.length) throw bad(tokens[at].op === ")" ? "A bracket closes with none open." : "Put a sign between the numbers.");
      if (!Number.isFinite(value)) throw bad("That is too large to show.");
      return { value, angled };
    },

    //: A value in the words the server's reader uses: twelve significant figures, no float dust ("0.1 + 0.2" is 0.3), commas by thousands.
    format(value) {
      const v = Number(value.toPrecision(12));
      if (Math.abs(v) >= 1e15 || (v !== 0 && Math.abs(v) < 1e-6)) return String(v).replace("e+", "e");
      return v.toLocaleString("en-GB", { maximumFractionDigits: 12 });
    },
  };

  //: **What a history keeps** (INBOX 1541): newest first, twenty rows, a row told from another by its `key` (the words of a sum, the TeX of an equation). `replacing` is the key of a row being edited: the new row takes its place in the list rather than joining the top, and a row that is gone just adds.
  calcTex.log = {
    max: 20,
    add(list, entry, replacing = "") {
      const at = replacing ? list.findIndex((row) => row.key === replacing) : -1;
      const rest = list.filter((row) => row.key !== entry.key && row.key !== replacing);
      if (at < 0) return [entry, ...rest].slice(0, calcTex.log.max);
      rest.splice(list.slice(0, at).filter((row) => row.key !== entry.key && row.key !== replacing).length, 0, entry);
      return rest.slice(0, calcTex.log.max);
    },
    remove: (list, key) => list.filter((row) => row.key !== key),
    //: What was stored, as a list of rows: anything else (a hand-edited value, an older shape) is no history.
    clean: (raw) => (Array.isArray(raw) ? raw.filter((row) => row && typeof row.key === "string" && row.key).slice(0, calcTex.log.max) : []),
  };
  // CALC-TEX-END
  Object.assign(Kit, { calcTex });
})();
