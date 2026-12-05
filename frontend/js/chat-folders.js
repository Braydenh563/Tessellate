// chat-folders.js: the chat sidebar's folders (L-chat-300). Lazy, fetched with the chat list (`loadConversationList`).
//
// A folder is a row above its chats: a press folds it, its ⋯ renames or deletes it, and a chat dragged onto it is filed in it. A chat
// dragged onto another unfiled chat makes a new folder holding both, its name field open. The head's folder-plus button makes an empty
// one. The keyboard and touch way to every one of these is the chat's own menu, "Move to folder" (`ChatOrder.move`), which also opens
// the manager. The list is sorted by the view, so a drop is always on a row, never between two: there is no insertion point to find.

(() => {
  lazyScript("/css/chat-folders-lazy.css");

  const CLOSED = "chatFoldersClosed";
  const MIME = "application/x-tessellate-chat";
  //: The chat being dragged, read by every target (a browser hides the data until the drop).
  let dragging = null;

  const closedSet = () => new Set(prefs.json(CLOSED, []));
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const post = (path, body) => apiJson(path, { method: "POST", body: JSON.stringify(body) });

  //: The folders the server knows (kept empty ones too), or null when it cannot be read.
  async function foldersLoad() {
    try {
      return (await apiJson("/chat-folders")).folders;
    } catch {
      return null;
    }
  }

  //: Put a chat in a folder, or out ("" is none); the same write and Undo as the picker's.
  async function fileChat(chat, folder) {
    if ((chat.folder || "") === folder) return;
    chatWriteRecord("chatFolderUndo", chat.id, chat.folder || "", folder);
    await apiJson(`/conversations/${chat.id}/folder`, { method: "PUT", body: JSON.stringify({ folder }) });
    await loadConversationList();
  }

  //: A folder made at once (the + button, or a drop of one chat on another); its name field opens so it can be named.
  async function makeFolder(chats = []) {
    const made = await post("/chat-folders", { unique: true, chat_ids: chats.map((c) => c.id) });
    const before = chats.map((c) => [c.id, c.folder || ""]);
    const undo = async () => {
      for (const [id, folder] of before) await apiJson(`/conversations/${id}/folder`, { method: "PUT", body: JSON.stringify({ folder }) });
      await post("/chat-folders/delete", { name: made.name, chats: "keep" });
      loadConversationList();
    };
    const redo = async () => {
      await post("/chat-folders", { name: made.name, chat_ids: chats.map((c) => c.id) });
      loadConversationList();
    };
    offerUndo(chats.length ? "Grouped chats in a folder" : "Made a folder", chats.length ? `Grouped in “${made.name}”.` : `Made “${made.name}”.`, undo, redo);
    await loadConversationList();
    renameInline(made.name);
  }

  //: The name field in place of the folder's name: Enter or leaving keeps it, Escape does not.
  function renameInline(name) {
    const row = [...document.querySelectorAll("#conversation-list li.conv-folder")].find((li) => li.dataset.folder === name);
    const label = row?.querySelector(".conv-folder-name");
    if (!label) return;
    const input = document.createElement("input");
    input.type = "text";
    input.className = "conv-folder-input";
    input.value = name;
    input.maxLength = 60;
    input.setAttribute("aria-label", `Name for the folder ${name}`);
    let done = false;
    const finish = async (keep) => {
      if (done) return;
      done = true;
      const next = input.value.replace(/\s+/g, " ").trim();
      if (!keep || !next || next === name) return void (input.replaceWith(label));
      try {
        await renameFolder(name, next);
      } catch (error) {
        toast(error.message, true);
        input.replaceWith(label);
      }
    };
    input.addEventListener("keydown", (event) => {
      event.stopPropagation();
      if (event.key === "Enter") finish(true);
      else if (event.key === "Escape") finish(false);
    });
    input.addEventListener("blur", () => finish(true));
    input.addEventListener("click", (event) => event.stopPropagation());
    label.replaceWith(input);
    input.focus();
    input.select();
  }

  async function renameFolder(name, to) {
    const out = await post("/chat-folders/rename", { name, to });
    const back = async () => (await post("/chat-folders/rename", { name: out.name, to: name }), loadConversationList());
    const again = async () => (await post("/chat-folders/rename", { name, to: out.name }), loadConversationList());
    offerUndo(`Renamed the folder to “${out.name}”`, `Renamed to “${out.name}”.`, back, again);
    await loadConversationList();
  }

  //: What deleting asks: keep the chats, or take them too. Resolves "keep", "delete" or null.
  function deleteChoice(name, count) {
    return new Promise((resolve) => {
      const overlay = document.createElement("div");
      overlay.className = "modal-overlay confirm-overlay";
      overlay.setAttribute("role", "dialog");
      overlay.setAttribute("aria-modal", "true");
      const card = document.createElement("div");
      card.className = "card modal-card confirm-card";
      const text = document.createElement("p");
      text.className = "confirm-text";
      const body = document.createElement("span");
      body.textContent = `It holds ${plural(count, "chat", "chats")}. Delete the folder only to keep ${count === 1 ? "it" : "them"}, or delete ${count === 1 ? "it" : "them"} with the folder. Undo brings either back.`;
      text.appendChild(body);
      const row = document.createElement("div");
      row.className = "row confirm-actions chat-folder-choices";
      const returnFocus = document.activeElement;
      let settled = false;
      const close = (answer) => {
        if (settled) return;
        settled = true;
        document.removeEventListener("keydown", onKey, true);
        overlay.remove();
        returnFocus?.focus?.();
        resolve(answer);
      };
      const onKey = (event) => {
        if (event.key !== "Escape") return;
        event.stopPropagation();
        close(null);
      };
      const cancel = smallButton("Cancel", "Leave the folder as it is", () => close(null));
      const keep = smallButton("Delete folder only", "The folder goes, its chats stay in your list", () => close("keep"));
      const both = smallButton(`Delete folder and ${count === 1 ? "its chat" : "its chats"}`, "The folder and every chat in it", () => close("delete"), false);
      both.classList.add("danger");
      row.append(cancel, keep, both);
      //: The `.dialog-head` recipe (the title, the icon X last), so the panel can be moved like the rest.
      const head = dialogHead(`Delete the folder “${name}”?`, () => close(null));
      head.querySelector("h2").id = "chat-folder-delete-name";
      overlay.setAttribute("aria-labelledby", "chat-folder-delete-name");
      card.append(head, text, row);
      overlay.appendChild(card);
      wireBackdropClose(overlay, () => close(null));
      document.addEventListener("keydown", onKey, true);
      confirmDialog.host().appendChild(overlay);
      cancel.focus();
    });
  }

  async function deleteFolder(name, count) {
    const choice = count ? await deleteChoice(name, count) : "keep";
    if (!choice) return;
    const out = await post("/chat-folders/delete", { name, chats: choice });
    const gone = new Set(out.restore.map((row) => row.id));
    if (gone.has(chatConv.id)) newChatConversation();
    const undo = async () => {
      for (const row of out.restore) await post("/conversations/restore", row);
      await post("/chat-folders", { name, chat_ids: out.moved });
      loadConversationList();
    };
    const redo = async () => (await post("/chat-folders/delete", { name, chats: choice }), loadConversationList());
    const said = choice === "delete" && out.restore.length ? `Deleted “${name}” and ${plural(out.restore.length, "chat", "chats")}.` : `Deleted the folder “${name}”.`;
    offerUndo(`Deleted the folder “${name}”`, said, undo, redo);
    await loadConversationList();
  }

  //: The ⋯ menu of one folder.
  function folderMenuItems(folder) {
    return [
      makeMenuItem("ph:pencil-simple Rename", "Rename this folder", () => renameInline(folder.name)),
      makeMenuItem("ph:trash Delete folder", "Delete this folder, and choose what happens to its chats", () => deleteFolder(folder.name, folder.count)),
    ];
  }

  //: Where a drop on this row would land, as a class on it while a chat is over it.
  function dropTarget(li, accepts, onDrop) {
    li.addEventListener("dragover", (event) => {
      if (!dragging || !accepts(dragging)) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = "move";
      li.classList.add("conv-drop");
    });
    li.addEventListener("dragleave", (event) => {
      if (!li.contains(event.relatedTarget)) li.classList.remove("conv-drop");
    });
    li.addEventListener("drop", (event) => {
      li.classList.remove("conv-drop");
      if (!dragging || !accepts(dragging)) return;
      event.preventDefault();
      const chat = dragging;
      dragging = null;
      onDrop(chat).catch((error) => toast(error.message, true));
    });
  }

  //: A chat row made draggable, and a target: onto an unfiled chat it makes a folder of the two; onto a filed one it joins that folder.
  function wireRow(li, conversation) {
    li.draggable = true;
    li.addEventListener("dragstart", (event) => {
      dragging = conversation;
      event.dataTransfer.setData(MIME, String(conversation.id));
      event.dataTransfer.setData("text/plain", conversation.title);
      event.dataTransfer.effectAllowed = "move";
      li.classList.add("conv-dragging");
    });
    li.addEventListener("dragend", () => {
      dragging = null;
      li.classList.remove("conv-dragging");
      document.querySelectorAll("#conversation-list .conv-drop").forEach((el) => el.classList.remove("conv-drop"));
    });
    dropTarget(
      li,
      (chat) => chat.id !== conversation.id && (!conversation.folder || (chat.folder || "") !== conversation.folder),
      (chat) => (conversation.folder ? fileChat(chat, conversation.folder) : makeFolder([conversation, chat]))
    );
  }

  //: The folder row: fold button (chevron, folder, name, count) and the ⋯ menu; a drop on it files the chat.
  function folderRow(folder, open) {
    const li = document.createElement("li");
    li.className = "conv-folder";
    li.dataset.folder = folder.name;
    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "conv-folder-toggle";
    toggle.setAttribute("aria-expanded", open ? "true" : "false");
    toggle.title = open ? "Fold this folder" : "Open this folder";
    const name = document.createElement("span");
    name.className = "conv-folder-name";
    name.textContent = folder.name;
    const count = document.createElement("span");
    count.className = "conv-folder-count muted";
    count.textContent = String(folder.count);
    toggle.append(Object.assign(document.createElement("i"), { className: `ph ${open ? "ph-caret-down" : "ph-caret-right"}` }), Object.assign(document.createElement("i"), { className: "ph ph-folder" }), name, count);
    toggle.querySelectorAll("i").forEach((glyph) => glyph.setAttribute("aria-hidden", "true"));
    toggle.addEventListener("click", () => {
      const shut = closedSet();
      if (open) shut.add(folder.name);
      else shut.delete(folder.name);
      prefs.set(CLOSED, JSON.stringify([...shut]));
      loadConversationList();
    });
    toggle.addEventListener("dblclick", () => renameInline(folder.name));
    const actions = document.createElement("span");
    actions.className = "entry-actions";
    actions.appendChild(kebabMenu(folderMenuItems(folder), `Actions for the folder ${folder.name}`, { vertical: true }));
    li.append(toggle, actions);
    dropTarget(li, (chat) => (chat.folder || "") !== folder.name, (chat) => fileChat(chat, folder.name));
    return li;
  }

  //: Draw the folders at the top of the list, each with its chats under it unless folded. `rowOf` is the list's own keyed row.
  function draw(list, folders, members, rowOf) {
    const shut = closedSet();
    for (const folder of folders) {
      const open = !shut.has(folder.name);
      list.appendChild(folderRow(folder, open));
      if (open) for (const chat of members.get(folder.name) || []) list.appendChild(rowOf(chat, true));
    }
    if (list.dataset.dropWired) return;
    list.dataset.dropWired = "1";
    //: A drop on the list's own empty space takes a chat out of its folder.
    list.addEventListener("dragover", (event) => {
      if (event.target !== list || !dragging?.folder) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = "move";
    });
    list.addEventListener("drop", (event) => {
      if (event.target !== list || !dragging?.folder) return;
      event.preventDefault();
      const chat = dragging;
      dragging = null;
      fileChat(chat, "").catch((error) => toast(error.message, true));
    });
  }

  //: The head's new-folder button, beside the new-chat one.
  function mount() {
    if (document.getElementById("chat-new-folder")) return;
    const head = document.querySelector("#chat-sidebar .sidebar-head-actions");
    if (!head) return;
    const button = smallButton("ph:folder-plus", "New folder: group chats together", () => makeFolder().catch((error) => toast(error.message, true)));
    button.id = "chat-new-folder";
    button.classList.add("icon-only");
    button.setAttribute("aria-label", "New folder");
    head.insertBefore(button, document.getElementById("chat-new"));
  }

  //: Manage folders: every folder with Rename and Delete, and a way to make one.
  async function manage() {
    const shell = pickerDialog({ title: "Manage folders", about: "Rename or delete a folder, or make a new one.", placeholder: "Find a folder", searchLabel: "Find a folder" });
    let folders = (await foldersLoad()) || [];
    const paint = () => {
      const needle = shell.search.value.trim().toLowerCase();
      shell.list.replaceChildren();
      const add = document.createElement("li");
      add.className = "chat-folder-manage-add";
      add.appendChild(smallButton("ph:folder-plus New folder", "Make an empty folder", async () => {
        shell.close(null);
        await makeFolder();
      }));
      shell.list.appendChild(add);
      const shown = folders.filter((f) => !needle || f.name.toLowerCase().includes(needle));
      if (!shown.length) {
        const none = document.createElement("li");
        none.className = "muted chat-folder-manage-none";
        none.textContent = needle ? "No folder matches." : "No folders yet.";
        shell.list.appendChild(none);
      }
      for (const folder of shown) {
        const li = document.createElement("li");
        li.className = "chat-folder-manage-row";
        const label = document.createElement("span");
        label.className = "chat-folder-manage-name";
        label.textContent = folder.name;
        const meta = document.createElement("span");
        meta.className = "muted";
        meta.textContent = plural(folder.count, "chat", "chats");
        const rename = smallButton("ph:pencil-simple", `Rename ${folder.name}`, async () => {
          const next = await promptTitle("Rename this folder", folder.name);
          if (!next || next === folder.name) return;
          try {
            await renameFolder(folder.name, next);
            folders = (await foldersLoad()) || folders;
            paint();
          } catch (error) {
            toast(error.message, true);
          }
        });
        rename.setAttribute("aria-label", `Rename ${folder.name}`);
        const remove = smallButton("ph:trash", `Delete ${folder.name}`, async () => {
          await deleteFolder(folder.name, folder.count);
          folders = (await foldersLoad()) || folders;
          paint();
        });
        remove.setAttribute("aria-label", `Delete ${folder.name}`);
        li.append(label, meta, rename, remove);
        shell.list.appendChild(li);
      }
    };
    shell.search.addEventListener("input", paint);
    paint();
    shell.open(() => {});
  }

  window.ChatFolders = { load: foldersLoad, draw, wireRow, mount, make: makeFolder, manage, file: fileChat };
})();
