// reply-ranking.js: a ranked count as cards under its answer (L-chat-717), the stream's `panel` event
// `ranking` (`api/chat_ranking.stats_ranking`), the same with a model or none (CHAT_PLAN decision 75).
// Lazy, in the replyKit bundle after reply-kit.js, with reply-kit-lazy.css: registered on `ReplyKit.panels`.
(() => {
  const Kit = window.ReplyKit;
  if (!Kit) return;

  //: A ranked count as cards (L-chat-717): each category or tag with its count, its share as a meter and
  //: its newest note's date; a card is a button that opens that name's notes (the owner: "show it like
  //: cards, not a list of words"). Names are set as text.
  function rankingPanel(event) {
    const rows = Array.isArray(event.rows) ? event.rows.slice(0, 12) : [];
    if (!rows.length) return null;
    const { panel } = Kit.replyPanelShell("reply-ranking", event.title || "Most notes", "ph:ranking");
    const grid = document.createElement("div");
    grid.className = "reply-stat-grid";
    for (const row of rows) {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "reply-stat reply-rank";
      const top = document.createElement("span");
      top.className = "reply-stat-top";
      const count = document.createElement("strong");
      count.className = "reply-stat-value";
      count.textContent = Number(row.count || 0).toLocaleString();
      top.appendChild(count);
      const name = document.createElement("span");
      name.className = "reply-stat-label";
      name.textContent = row.label;
      card.append(top, name);
      const share = Math.round((row.share || 0) * 100);
      card.appendChild(Kit.replyMeter(row.share || 0, `${share}% of your notes`));
      const when = row.newest ? new Date(`${row.newest}T00:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }) : "";
      if (when) {
        const line = document.createElement("span");
        line.className = "muted reply-stat-line";
        line.textContent = `newest ${when}`;
        card.appendChild(line);
      }
      card.setAttribute("aria-label", `${row.label}: ${nounCount(row.count, "note")}, ${share}%${when ? `, newest ${when}` : ""}. Open them`);
      card.addEventListener("click", () => {
        if (event.by === "tags") filterNotesByTag(row.label);
        else showCategoryNotes(row.label, { clearSearch: true });
      });
      grid.appendChild(card);
    }
    panel.appendChild(grid);
    Kit.replyFillMeters(panel);
    return panel;
  }

  Kit.panels = { ...(Kit.panels || {}), ranking: rankingPanel };
})();
