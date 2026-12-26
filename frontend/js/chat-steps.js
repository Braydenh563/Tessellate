// chat-steps.js: a bare /made, /edited or /list in the chat box opens a stepped panel (which type, which period, which word) that
// fills the command line as it goes, with Back and Cancel (L-chat-1110, the owner 2026-10-12). Preloaded with the quickNote bundle.
// No model, nothing fetched: the steps mirror the guides `ai/slash_extra.py` and `ai/slash_more.py` answer a bare command with.
(() => {
  const PERIODS = ["today", "yesterday", "this week", "last week", "this month", "last month"];
  //: One entry per command: its steps in order. `multi` is a set of checkboxes, `lead` the word that joins its step onto the line.
  const CHAT_STEPS = {
    made: [{ ask: "When?", options: PERIODS }],
    edited: [{ ask: "When?", options: PERIODS }],
    list: [
      { ask: "Which kinds?", multi: true, options: ["notes", "documents", "boards", "mind maps", "reminders", "files", "meetings"] },
      { ask: "Edited when?", lead: "edited", options: PERIODS, optional: true },
      { ask: "Holding which word?", lead: "with", free: true, optional: true },
    ],
  };
  const chatSteps = { input: null, el: null, cmd: "", at: 0, picked: [], line: [], dismissed: "" };

  //: The command a draft is, bare: "/made" and nothing else, so a command with its words typed is the person's own.
  function chatStepsBare(text) {
    const found = /^\/(made|edited|list)\s*$/i.exec(text || "");
    return found ? found[1].toLowerCase() : "";
  }

  //: What the line reads after the steps taken so far: "/list notes and documents edited last week".
  function chatStepsLine() {
    const parts = chatSteps.line.filter(Boolean);
    return `/${chatSteps.cmd}${parts.length ? ` ${parts.join(" ")}` : ""}`;
  }

  function chatStepsJoin(list) {
    return list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list.at(-1)}`;
  }

  function chatStepsFill() {
    const { input } = chatSteps;
    input.value = chatStepsLine();
    input.dispatchEvent(new Event("input", { bubbles: true }));
  }

  function chatStepsClose(keepText) {
    chatSteps.el?.classList.add("hidden");
    if (chatSteps.el) chatSteps.el.replaceChildren();
    chatSteps.dismissed = chatSteps.input?.value || "";
    chatSteps.cmd = "";
    if (!keepText && chatSteps.input) {
      chatSteps.input.value = "";
      chatSteps.input.dispatchEvent(new Event("input", { bubbles: true }));
    }
    chatSteps.input?.focus();
  }

  function chatStepsButton(label, run, pressed) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small";
    button.textContent = label;
    if (pressed !== undefined) button.setAttribute("aria-pressed", String(pressed));
    button.addEventListener("click", run);
    return button;
  }

  //: Takes the step's answer onto the line and moves on; the last step ends the panel and leaves the line to send.
  function chatStepsTake(step, words) {
    chatSteps.line[chatSteps.at] = words.length ? [step.lead, chatStepsJoin(words)].filter(Boolean).join(" ") : "";
    chatSteps.at += 1;
    chatStepsFill();
    if (chatSteps.at >= CHAT_STEPS[chatSteps.cmd].length) return chatStepsClose(true);
    chatStepsDraw();
  }

  function chatStepsDraw() {
    const steps = CHAT_STEPS[chatSteps.cmd];
    const step = steps[chatSteps.at];
    const { el } = chatSteps;
    el.replaceChildren();
    const lead = document.createElement("span");
    lead.className = "chat-nudge-text";
    lead.textContent = `${step.ask} (step ${chatSteps.at + 1} of ${steps.length})`;
    const row = document.createElement("div");
    row.className = "chat-steps-row";
    row.setAttribute("role", "group");
    row.setAttribute("aria-label", step.ask);
    if (step.free) {
      const field = document.createElement("input");
      field.type = "text";
      field.className = "chat-steps-word";
      field.setAttribute("aria-label", step.ask);
      //: A phrase goes in quotes so /list reads it as one.
      const take = () => {
        const word = field.value.trim().replace(/"/g, "");
        chatStepsTake(step, word ? [/\s/.test(word) ? `"${word}"` : word] : []);
      };
      field.addEventListener("keydown", (event) => { if (event.key === "Enter") { event.preventDefault(); take(); } });
      row.append(field, chatStepsButton("Done", take));
    } else if (step.multi) {
      const chosen = new Set(chatSteps.picked);
      for (const option of step.options) {
        row.append(chatStepsButton(option, (event) => {
          chosen.has(option) ? chosen.delete(option) : chosen.add(option);
          event.currentTarget.setAttribute("aria-pressed", String(chosen.has(option)));
          chatSteps.picked = step.options.filter((o) => chosen.has(o));
        }, chosen.has(option)));
      }
      row.append(chatStepsButton("Next", () => chatStepsTake(step, chatSteps.picked)));
    } else {
      for (const option of step.options) row.append(chatStepsButton(option, () => chatStepsTake(step, [option])));
      if (step.optional) row.append(chatStepsButton("Skip", () => chatStepsTake(step, [])));
    }
    if (chatSteps.at > 0) {
      row.append(chatStepsButton("Back", () => {
        chatSteps.at -= 1;
        chatSteps.line.length = chatSteps.at;
        chatStepsFill();
        chatStepsDraw();
      }));
    }
    row.append(chatStepsButton("Cancel", () => chatStepsClose(false)));
    el.append(lead, row);
    el.classList.remove("hidden");
  }

  function chatStepsSee() {
    const { input } = chatSteps;
    const cmd = chatStepsBare(input.value);
    //: A line the panel itself filled keeps its steps; anything else the person types ends them.
    if (chatSteps.cmd && input.value === chatStepsLine()) return;
    if (!cmd || input.value === chatSteps.dismissed) {
      if (!cmd) chatSteps.dismissed = "";
      chatSteps.el?.classList.add("hidden");
      chatSteps.cmd = "";
      return;
    }
    Object.assign(chatSteps, { cmd, at: 0, picked: [], line: [] });
    chatStepsDraw();
  }

  function openChatSteps(input) {
    if (chatSteps.input === input) return;
    chatSteps.input = input;
    chatSteps.el = document.createElement("div");
    chatSteps.el.id = "chat-steps";
    chatSteps.el.className = "chat-nudge chat-steps hidden";
    chatSteps.el.setAttribute("role", "region");
    chatSteps.el.setAttribute("aria-label", "Command steps");
    (document.getElementById("chat-nudge") || input.parentElement).after(chatSteps.el);
    input.addEventListener("input", chatStepsSee);
    input.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && chatSteps.cmd) {
        event.stopPropagation();
        chatStepsClose(false);
      }
    }, true);
    chatStepsSee();
  }

  //: The one export: the "/" menu asks it and stays shut over a line the panel answers, or it covers the panel's buttons.
  window.chatStepsOwns = (text) => Boolean(chatStepsBare(text) || (chatSteps.cmd && text === chatStepsLine()));

  //: It opens itself on the chat box's focus (preloaded with the quickNote bundle, app.js).
  document.addEventListener("focusin", (event) => {
    if (event.target.id === "chat-input") openChatSteps(event.target);
  });
  if (document.activeElement?.id === "chat-input") openChatSteps(document.activeElement);
  if (typeof window.__chatStepsTest === "object") Object.assign(window.__chatStepsTest, { bare: chatStepsBare, steps: CHAT_STEPS });
})();
