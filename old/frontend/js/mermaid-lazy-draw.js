//: A document's Read view draws its diagrams near the viewport (L-documents-276). Loads with mermaid-draw.js (the `mermaid` bundle).
//: Ten flowcharts drawn at once were 13 long tasks, 252 ms the worst, at 4x CPU. With `{ lazy: true }` a block holds its room (a
//: placeholder figure, `.md-mermaid-pending`'s height) and is drawn when it comes within a screen of the viewport, one at a time
//: with a task boundary between, so the page never waits on more than one diagram. `mermaidDrawIn.rest` draws what is left (a
//: print or an export needs every picture). A held block has state "held", which `mermaidSoon` (navigation.js) leaves alone.
(() => {
  const plain = window.mermaidDrawIn;
  const held = new Map();
  const yieldTask = () => (globalThis.scheduler?.yield ? scheduler.yield() : new Promise((resolve) => setTimeout(resolve, 0)));

  function drawIn(container, { lazy = false } = {}) {
    if (!lazy || typeof IntersectionObserver !== "function") return plain(container);
    const blocks = [...container.querySelectorAll('.code-block code[data-lang="mermaid"]')].map((c) => c.closest(".code-block"));
    const queue = [];
    let running = null;
    const pump = () => {
      running ||= (async () => {
        while (queue.length) {
          const next = queue.shift();
          if (held.has(next.block) && next.block.isConnected) await draw(next.block, next.figure);
          await yieldTask();
        }
        running = null;
      })();
    };
    const watcher = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        const block = entry.target.mermaidBlock;
        if (!entry.isIntersecting || !held.has(block)) continue;
        watcher.unobserve(entry.target);
        queue.push({ block, figure: entry.target });
      }
      pump();
    }, { rootMargin: "600px 0px" });
    for (const block of blocks) {
      if (block.dataset.mermaidState) continue;
      const figure = document.createElement("figure");
      if (block.dataset.srcLine) figure.dataset.srcLine = block.dataset.srcLine;
      figure.className = "md-mermaid md-mermaid-pending";
      block.before(figure);
      block.dataset.mermaidState = "held";
      held.set(block, figure);
      //: The placeholder is what is watched: the held code block takes no room.
      figure.mermaidBlock = block;
      watcher.observe(figure);
    }
    return Promise.resolve([]);
  }
  function draw(block, figure) {
    held.delete(block);
    return mermaidDrawBlock(block, figure);
  }
  drawIn.rest = () => {
    const rest = [...held].filter(([block]) => block.isConnected);
    held.clear();
    return Promise.all(rest.map(([block, figure]) => mermaidDrawBlock(block, figure)));
  };
  globalThis.mermaidDrawIn = drawIn; // wraps the plain one read above, so it replaces the name
})();
