//: **The tree wraps a long list of notes into columns to follow the canvas** (L-graph-100: 36 notes
//: at 1440x900 were one column, 15% of the width at k 0.45 and 4px dots). `d3.tree` lays the levels
//: left to right and every note of a category in one column; a wide canvas has no use for that
//: height. Here each category whose notes have no replies is wrapped into 1..n columns (filled top
//: to bottom), and the column count is the one whose drawing fits the canvas at the largest zoom, so
//: a wide canvas gets a wide tree and a tall one stays a single column. Pure maths over the d3
//: hierarchy: `gcLayouts.treeWrap.layout(laid, width, height, row, col)`.
window.gcLayouts.treeWrap = (() => {
  const LEAF_COL = 180; // world px between wrapped columns: a name plus the dot beside the next
  const LABEL = 140; // room the last column's names take to the right of its dots
  const flatKids = (cat) => (cat.children && cat.children.length > 1 && cat.children.every((k) => !k.children) ? cat.children : null);
  const extent = (cat) => {
    let lo = cat.x, hi = cat.x;
    cat.each((p) => { lo = Math.min(lo, p.x); hi = Math.max(hi, p.x); });
    return [lo, hi];
  };
  const rowsFor = (n, cols) => Math.ceil(n / Math.min(cols, n));
  function plan(cats, cols, row) {
    let total = 0;
    for (const cat of cats) {
      const kids = flatKids(cat);
      total += (kids ? rowsFor(kids.length, cols) * row : extent(cat)[1] - extent(cat)[0] + row) + row;
    }
    return total - row;
  }
  function layout(laid, width, height, row, col) {
    d3.tree().nodeSize([Math.max(24, row), col])(laid);
    const cats = laid.children || [];
    const widest = Math.max(0, ...cats.map((c) => flatKids(c)?.length || 0));
    if (!cats.length || widest < 2) return laid;
    const leafCol = LEAF_COL * (col / 235);
    let best = 1, bestScale = -1;
    for (let cols = 1; cols <= widest; cols += 1) {
      const w = 2 * col + (Math.min(cols, widest) - 1) * leafCol + LABEL;
      const scale = Math.min(width / w, height / (plan(cats, cols, row) + row));
      if (scale > bestScale * 1.02) { best = cols; bestScale = scale; }
    }
    if (best < 2) return laid;
    let top = 0;
    for (const cat of cats) {
      const kids = flatKids(cat);
      if (kids) {
        const rows = rowsFor(kids.length, best);
        kids.forEach((kid, i) => {
          kid.x = top + (i % rows + 0.5) * row;
          kid.y += Math.floor(i / rows) * leafCol;
        });
        cat.x = top + (rows * row) / 2;
        top += rows * row + row;
      } else {
        const [lo, hi] = extent(cat);
        cat.each((p) => { p.x += top - lo + row / 2; });
        top += hi - lo + row + row;
      }
    }
    laid.x = (cats[0].x + cats[cats.length - 1].x) / 2;
    return laid;
  }
  return { layout };
})();
