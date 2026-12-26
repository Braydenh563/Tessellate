// chat-copy.js: Copy chat and Save chat (L-chat-3658), behind the ⋯ menu, the palette and /copy, /save.
// The words come from the stored conversation, or from the turns held in memory for a private or unsaved chat,
// never from the bubbles on screen: a long chat draws only its last turns.
(() => {
  const PREF = "tessellate.chatCopy";

  function prefsRead() {
    const kept = prefs.json(PREF, {}) || {};
    return { thinking: kept.thinking !== false, sources: kept.sources !== false, format: kept.format === "text" ? "text" : "md" };
  }

  const prefsWrite = (value) => prefs.setJSON(PREF, value);

  const stamp = (iso) => {
    const at = iso ? new Date(iso) : null;
    if (!at || Number.isNaN(at.getTime())) return "";
    const two = (n) => String(n).padStart(2, "0");
    return `${at.getFullYear()}-${two(at.getMonth() + 1)}-${two(at.getDate())} ${two(at.getHours())}:${two(at.getMinutes())}`;
  };

  //: The turns of a private or unsaved chat, shaped as the stored messages are.
  function fromMemory(turns) {
    const out = [];
    for (const turn of turns) {
      const kept = turn.kept || {};
      out.push({ role: "user", content: turn.question, at: kept.at, attachments: turn.cards || [] });
      out.push({ ...kept, role: "assistant", content: turn.answer });
    }
    return out;
  }

  function thinkingOf(message) {
    const steps = (message.steps || []).filter((step) => step.kind === "thinking").map((step) => step.text);
    return (steps.length ? steps.join("\n\n") : message.thinking || "").trim();
  }

  function speaker(message) {
    const by = message.by || {};
    const model = message.stats?.model || by.model || "";
    const who = message.persona || message.assistant || "Assistant";
    if (by.composed) return `${who} (${appName.low("withoutModel")})`;
    return model ? `${who} (${model})` : who;
  }

  //: Pure, so it is tested without a page. `sourcesOf(message)` answers [{label, snippet}].
  function chatCopyText(messages, { title, thinking, sources, format, isPrivate, assistant, sourcesOf }) {
    const md = format !== "text";
    const quote = (text) => text.split("\n").map((line) => (line ? `> ${line}` : ">")).join("\n");
    const indent = (text) => text.split("\n").map((line) => (line ? `    ${line}` : "")).join("\n");
    const block = (name, text) => (md ? quote(`**${name}**\n\n${text}`) : `${name}:\n${indent(text)}\nEnd of ${name.toLowerCase()}.`);
    const head = (who, at) => {
      const line = [who, stamp(at)].filter(Boolean).join(", ");
      return md ? `## ${line}` : `--- ${line} ---`;
    };
    const parts = [md ? `# ${title}` : title];
    if (isPrivate) parts.push("From a private chat.");
    let noThinking = false;
    let noSources = false;
    for (const message of messages) {
      if (message.role === "user") {
        const names = (message.attachments || []).map((a) => a.name).filter(Boolean);
        parts.push(head("You", message.at), message.content || "");
        if (names.length) parts.push(`Attached: ${names.join(", ")}`);
        continue;
      }
      parts.push(head(speaker({ ...message, assistant }), message.at));
      if (thinking) {
        const thought = thinkingOf(message);
        if (thought) parts.push(block("Thinking", thought));
        else noThinking = true;
      }
      const tools = (message.tools || []).map((t) => t.label || t.name).filter(Boolean);
      if (tools.length) parts.push(tools.map((t) => `Tool: ${t}`).join("\n"));
      if (message.content) parts.push(message.content);
      if (message.stopped) parts.push(md ? "*Stopped before it finished.*" : "(Stopped before it finished.)");
      if (sources) {
        const rows = sourcesOf(message);
        if (rows.length) {
          const list = rows.map((r, i) => `${i + 1}. ${r.label}${r.snippet ? `: "${r.snippet}"` : ""}`).join("\n");
          parts.push(md ? `**Sources**\n\n${list}` : `Sources:\n${indent(list)}`);
        } else noSources = true;
      }
    }
    if (noThinking) parts.push("Some answers have no thinking kept: the model gave none, or the chat is older.");
    if (noSources) parts.push("Some answers have no sources: they drew on none, or the chat is older.");
    return `${parts.filter(Boolean).join("\n\n")}\n`;
  }

  async function messagesNow() {
    if (chatConv.id !== null && !chatConv.private) return (await apiJson(`/conversations/${chatConv.id}`)).messages;
    return fromMemory(chatConv.turns);
  }

  //: The rows the Sources panel would list for a saved answer.
  function sourcesOf(message) {
    const tools = message.tools || [];
    return chatSourcesFrom({
      meta: { raw_results: message.raw_results || [], connected_ids: message.connected_ids, match_info: message.match_info },
      toolEvents: tools,
      touched: tools.flatMap((t) => t.touched || []),
      sentences: message.sentence_grounding,
      composed: Boolean(message.by?.composed),
    });
  }

  async function openChatCopy(verb = "copy") {
    if (chatConv.id === null && !chatConv.turns.length) return toast("There is nothing to copy or save yet.", "info");
    const chosen = prefsRead();
    const overlay = document.createElement("div");
    overlay.className = "modal-overlay confirm-overlay";
    overlay.setAttribute("role", "dialog");
    overlay.setAttribute("aria-modal", "true");
    overlay.setAttribute("aria-labelledby", "chat-copy-title");
    const card = document.createElement("div");
    card.className = "card modal-card confirm-card chat-copy-card";
    const heading = document.createElement("h3");
    heading.id = "chat-copy-title";
    heading.textContent = "Copy or save this chat";
    card.appendChild(heading);
    if (chatConv.private) {
      const warn = document.createElement("p");
      warn.className = "muted";
      warn.textContent = "This chat is private. A copy or file leaves the private space, where the app cannot remove it.";
      card.appendChild(warn);
    }
    const tick = (words, on, changed) => {
      const label = document.createElement("label");
      label.className = "checkbox-label";
      const box = document.createElement("input");
      box.type = "checkbox";
      box.checked = on;
      box.addEventListener("change", () => {
        changed(box.checked);
        prefsWrite(chosen);
      });
      const caption = document.createElement("span");
      caption.textContent = words;
      label.append(box, caption);
      card.appendChild(label);
    };
    tick("Include thinking", chosen.thinking, (on) => (chosen.thinking = on));
    tick("Include sources", chosen.sources, (on) => (chosen.sources = on));
    tick("Plain text instead of Markdown", chosen.format === "text", (on) => (chosen.format = on ? "text" : "md"));

    const { close, open } = dialogLife(overlay);
    //: Read as the dialog opens: Safari refuses a clipboard write that a fetch holds back from its press.
    let reading = null;
    const read = () => (reading ||= messagesNow().catch((error) => {
      reading = null;
      throw error;
    }));
    read().catch(() => {}); // a press reads again and says what went wrong
    const build = async () => {
      const messages = await read();
      const title = ($("chat-title")?.textContent || "Chat").trim();
      const isPrivate = Boolean(chatConv.private);
      const text = chatCopyText(messages, { ...chosen, title, isPrivate, assistant: aiNameNow(), sourcesOf });
      return { title, text };
    };
    const act = async (which) => {
      try {
        const { title, text } = await build();
        if (which === "copy" && !(await copyToClipboard(text))) return;
        if (which === "save") {
          const ext = chosen.format === "text" ? "txt" : "md";
          const type = chosen.format === "text" ? "text/plain" : "text/markdown";
          await saveFile(saveFile.picture.name(title, ext, "Chat"), new Blob([text], { type }));
        }
        close();
        if (which === "copy") toast("Chat copied.");
      } catch (error) {
        toast(error.message || voiceLine("failed", which === "copy" ? "copy this chat" : "save this chat"), true);
      }
    };
    const row = document.createElement("div");
    row.className = "row confirm-actions";
    const copy = smallButton("Copy", "Copy the chat to the clipboard", () => act("copy"), verb !== "copy");
    const save = smallButton("Save", "Save the chat as a file", () => act("save"), verb !== "save");
    row.append(smallButton("Cancel", "Cancel", () => close()), ...(verb === "copy" ? [save, copy] : [copy, save]));
    card.appendChild(row);
    overlay.appendChild(card);
    open(confirmDialog.host());
    (verb === "save" ? save : copy).focus();
  }

  openChatCopy.text = chatCopyText;
  openChatCopy.fromMemory = fromMemory;
  //: A property of the door in chat.js: one name in the shared scope.
  chatCopyDoor.open = openChatCopy;
})();
