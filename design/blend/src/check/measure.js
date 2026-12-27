//: One page, measured where it stands (live.js: `k <size> js:<this file>`): contrast, targets, sideways scroll, words cut or
//: touching the edge of their box. Prints only what is wrong, then one line of totals.
(() => {
  const phone = innerWidth < 600, want = phone ? 44 : 32, out = [];
  const seen = (e) => { const r = e.getBoundingClientRect(); return r.width > 2 && r.height > 2 && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth && e.checkVisibility({ opacityProperty: true, visibilityProperty: true }); };
  const name = (e) => `${e.tagName.toLowerCase()}${e.id ? "#" + e.id : ""}.${[...e.classList].slice(0, 3).join(".")} "${(e.getAttribute("aria-label") || e.textContent || e.title || "").trim().replace(/\s+/g, " ").slice(0, 26)}"`;
  const cv = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
  const memo = {};
  const rgba = (c) => memo[c] ||= (cv.clearRect(0, 0, 1, 1), (cv.fillStyle = c), cv.fillRect(0, 0, 1, 1), [...cv.getImageData(0, 0, 1, 1).data].map((v, i) => (i < 3 ? v : v / 255)));
  const over = (a, b) => [0, 1, 2].map((i) => a[i] * a[3] + b[i] * (1 - a[3]));
  const ground = (e) => { const stack = []; for (let n = e; n; n = n.parentElement) { const s = getComputedStyle(n); if (s.backgroundImage.includes("url") || s.backgroundImage.includes("gradient")) return null; const c = rgba(s.backgroundColor); if (c[3]) stack.push(c); if (c[3] > 0.99) break; } return stack.reverse().reduce((b, c) => over(c, b), [255, 255, 255]); };
  const lum = (c) => c.slice(0, 3).map((v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((t, v, i) => t + v * [0.2126, 0.7152, 0.0722][i], 0);
  const all = [...document.body.querySelectorAll("*")].filter(seen);
  let words = 0, least = 21, ctl = 0;
  for (const e of all) {
    const s = getComputedStyle(e), r = e.getBoundingClientRect();
    if ([...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()) || e.matches("i.ph")) {
      const g = ground(e);
      if (g && !e.closest(":disabled,[aria-disabled=true]")) {
        const k = [lum(over(rgba(s.color), g)), lum(g)].sort((a, b) => b - a), ratio = (k[0] + 0.05) / (k[1] + 0.05), big = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.6 && s.fontWeight >= 600) || e.matches("i.ph");
        words++; if (!e.matches("i.ph")) least = Math.min(least, ratio);
        if (ratio < (big ? 3 : 4.5)) out.push(`contrast ${ratio.toFixed(2)} ${name(e)}`);
      }
      if (!e.matches("i.ph") && s.overflowX !== "visible" && e.scrollWidth > e.clientWidth + 1 && !/auto|scroll/.test(s.overflowX)) out.push(`cut ${e.scrollWidth}>${e.clientWidth} ${name(e)}`);
      if (parseFloat(s.fontSize) < 13 && !e.matches("i.ph")) out.push(`small ${s.fontSize} ${name(e)}`);
    }
    if (e.matches("button,a[href],input,select,textarea,[role=button],[role=tab],[role=menuitem],summary") && !e.closest(".cm-content, #doc-preview p, #doc-preview li") && e.type !== "hidden") {
      ctl++;
      const b = getComputedStyle(e, "::before"), a = getComputedStyle(e, "::after"), hit = (p) => (p.content !== "none" && p.position === "absolute" ? [parseFloat(p.width) || 0, parseFloat(p.height) || 0] : [0, 0]);
      const label = e.closest("label")?.getBoundingClientRect(), w = Math.max(r.width, hit(b)[0], hit(a)[0], label?.width || 0), h = Math.max(r.height, hit(b)[1], hit(a)[1], label?.height || 0);
      if (Math.min(w, h) < want - 0.6) out.push(`target ${Math.round(w)}x${Math.round(h)} ${name(e)}`);
      if (!(e.getAttribute("aria-label") || e.getAttribute("aria-labelledby") || e.textContent.trim() || e.title || e.labels?.length || e.placeholder)) out.push(`nameless ${name(e)}`);
    }
    if (r.right > innerWidth + 1 && s.position !== "fixed" && !e.parentElement.closest("[style*=translate]")) { let p = e.parentElement, ok = false; for (; p && p !== document.body; p = p.parentElement) if (/auto|scroll|hidden|clip/.test(getComputedStyle(p).overflowX)) { ok = true; break; } if (!ok) out.push(`out ${Math.round(r.right)}>${innerWidth} ${name(e)}`); }
  }
  const lines = [...new Set(out)];
  return `${innerWidth}x${innerHeight} ${document.documentElement.dataset.mode} ${document.body.dataset.tab}: ${lines.length} wrong; ${words} texts, least ${least.toFixed(2)}; ${ctl} controls; sideways ${document.scrollingElement.scrollWidth - innerWidth}\n${lines.slice(0, 40).join("\n")}\n`;
})()
