// chat-forks.js: forking a chat and the tree its forks make (L-chat-1654, the
// owner: "the forked-conversation icon and a tree of the forks"). Lazy
// (`LAZY_MODULES.chatForks`): the head's Fork button, its ⋯ row and a sidebar
// row's fork mark fetch it on the first press, never the boot (the gzip cap).

(() => {
  //: The head's Fork button: a copy of the whole chat, opened from its toast.
  //: Moved here from wiring.js, which now only names it (the boot gzip cap).
  async function chatForkNow() {
    if (!chatConv || chatConv.id === null) {
      toast("Nothing to fork yet, ask something first.");
      return;
    }
    try {
      const fork = await apiJson(`/conversations/${chatConv.id}/fork`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      await loadConversationList();
      chatWriteRecord("chatForkUndo", fork);
      toastAction(`Forked to “${fork.title}”.`, "Open it", () => openConversation(fork.id), { go: { open: "conversation", id: fork.id } });
    } catch (error) {
      toast(error.message || voiceLine("failed", "fork this conversation"), true);
    }
  }

  //: What a row says under its name: where the copy was cut, how long it is now, and whether it is put away.
  function chatForkMeta(node, isRoot) {
    const turns = `${node.turns} ${node.turns === 1 ? "turn" : "turns"}`;
    const bits = isRoot ? [turns] : [node.forked_at_turn === null ? "Forked before the first turn" : `Forked after turn ${node.forked_at_turn + 1}`, turns];
    if (node.archived) bits.push("archived");
    return bits.join(" · ");
  }

  //: One `treeitem` per chat, its forks a `group` under it (DESIGN.md: a tree is
  //: `role="tree"` rows with `aria-level`, the Layers tab's shape). The row is the
  //: row recipe: a mark, the name over one meta line, and the open chat marked.
  function chatForkRows(node, level, current, open) {
    const li = document.createElement("li");
    li.setAttribute("role", "treeitem");
    li.setAttribute("aria-level", String(level));
    li.dataset.convId = node.id;
    li.tabIndex = node.id === current ? 0 : -1;
    if (node.id === current) {
      li.classList.add("is-current");
      li.setAttribute("aria-current", "true");
    }
    const row = document.createElement("div");
    row.className = "fork-row";
    const mark = document.createElement("i");
    mark.className = `ph ph-${level === 1 ? "chat-circle" : "git-branch"} fork-mark`;
    mark.setAttribute("aria-hidden", "true");
    const text = document.createElement("span");
    text.className = "fork-text";
    const name = document.createElement("span");
    name.className = "fork-name";
    name.textContent = node.title;
    const meta = document.createElement("span");
    meta.className = "fork-meta muted";
    meta.textContent = node.id === current ? `${chatForkMeta(node, level === 1)} · this chat` : chatForkMeta(node, level === 1);
    text.append(name, meta);
    row.append(mark, text);
    li.append(row);
    li.title = node.id === current ? "The chat you are in" : `Open “${node.title}”`;
    li.addEventListener("click", (event) => {
      if (event.target.closest("li[role=treeitem]") !== li) return;
      open(node.id);
    });
    if (node.children.length) {
      li.setAttribute("aria-expanded", "true");
      const group = document.createElement("ul");
      group.setAttribute("role", "group");
      for (const child of node.children) group.append(chatForkRows(child, level + 1, current, open));
      li.append(group);
    }
    return li;
  }

  //: The tree sheet for the chat `id` (the open chat from the head's ⋯, any chat
  //: from its sidebar mark). Enter or a click opens a chat; the arrows, Home and
  //: End move through the rows in reading order.
  async function openChatForkTree(id) {
    if (id === null || id === undefined) {
      toast("Nothing to show yet, ask something first.");
      return;
    }
    const tree = await apiJson(`/conversations/${id}/forks`).catch((error) => {
      toast(error.message || voiceLine("failed", "read this chat's forks"), true);
      return null;
    });
    if (!tree) return;
    let count = 0;
    const walk = (node) => {
      count += 1;
      node.children.forEach(walk);
    };
    walk(tree.root);
    const sub = count === 1 ? "No forks yet. Fork from the chat's head or from an answer's menu." : `${count} chats, from “${tree.root.title}”.${tree.root.parent_gone ? " The chat it came from was deleted." : ""}`;
    let close = null;
    const open = (convId) => {
      close?.();
      if (convId !== chatConv?.id) openConversation(convId);
    };
    openSheet({
      label: "Forks of this chat",
      sub,
      name: "chat-forks",
      build: (card, closeSheet) => {
        close = closeSheet;
        const list = document.createElement("ul");
        list.className = "fork-tree";
        list.setAttribute("role", "tree");
        list.setAttribute("aria-label", "Forks of this chat");
        list.append(chatForkRows(tree.root, 1, tree.current, open));
        list.addEventListener("keydown", (event) => {
          const rows = [...list.querySelectorAll("li[role=treeitem]")];
          const at = rows.indexOf(document.activeElement);
          if (at < 0) return;
          const to = { ArrowDown: at + 1, ArrowUp: at - 1, Home: 0, End: rows.length - 1 }[event.key];
          if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            open(Number(rows[at].dataset.convId));
          } else if (to !== undefined && rows[to]) {
            event.preventDefault();
            rows[at].tabIndex = -1;
            rows[to].tabIndex = 0;
            rows[to].focus();
          }
        });
        card.append(list);
      },
    });
  }

  //: One export for both (the global-scope ratchet): `chatForks("fork")` or `chatForks("tree", id)`.
  window.chatForks = (action, id) => (action === "fork" ? chatForkNow() : openChatForkTree(id));
})();
