// settings-controls-lan.js: LAN access, the memory settings pane.
// Split out of settings-controls.js (L-world-class-914): wrapped, sharing `window.SettingsControlsKit` (`SC`) with its siblings, loaded after it in the `settingsControls` bundle (lazy-entries.js), in the order that list gives.

(() => {
  const SC = window.SettingsControlsKit;
  const { wire } = SC;
  //: The network pane's state line and certificate facts, lazy with the listeners that
  //: also call them (settings-panes.js reaches them through the settingsControls stubs).
  function renderLanState(state) {
    const box = $("account-allow-lan");
    const line = $("account-lan-state");
    if (!box || !line) return;
    box.checked = !!state.allow_lan;
    const addresses = (state.addresses || []).filter(Boolean);
    let icon = "ph:info";
    let words = "";
    if (state.restart_required) {
      icon = "ph:arrow-clockwise";
      words = state.allow_lan
        ? "Restart the app to let other devices in."
        : "Restart the app to close it to other devices.";
    } else if (state.other_devices) {
      icon = "ph:wifi-high";
      //: The address is its own block below (INBOX 867, the owner: "can this
      //: be better styled and easier to read??"), not a run-on sentence.
      words = addresses.length
        ? "Other devices on this network can open it, with your password, at:"
        : "Other devices can open the app at this computer's network address.";
    } else if (!state.allow_lan && state.switched_off) {
      //: The 14-day rule (lantrust.UNUSED_DAYS): said here as well as in the
      //: bell, since this is where a person goes to turn it back on.
      words = `Turned itself off on ${state.switched_off}: no other device opened the app for ${state.unused_days || 14} days.`;
    }
    line.classList.toggle("hidden", !words);
    if (words) setLabel(line, `${icon} ${words}`);
    renderLanTrust(state);
    renderAddressNames(state);
    renderCalendarFeed(state);
    $("account-lan-restart")?.classList.toggle("hidden", !state.restart_required);
    //: The certificate the network is served with (core/lancert.py), shown
    //: while the switch is on so a phone's one-time warning can be checked.
    const cert = $("account-lan-cert");
    if (cert) {
      const shown = Boolean(state.allow_lan && state.certificate);
      cert.classList.toggle("hidden", !shown);
      $("account-lan-fingerprint").textContent = shown ? state.certificate.fingerprint : "";
      //: The names it vouches for and when it ends: "wrong name" on a phone
      //: is read off these against the address in the phone's bar.
      $("account-lan-cert-names").textContent = shown
        ? `Names on it: ${(state.certificate.names || []).join(", ")}`
        : "";
      $("account-lan-cert-expiry").textContent = shown ? `Expires ${state.certificate.expires}` : "";
      $("account-lan-authority").textContent = shown ? state.certificate.authority_fingerprint || "" : "";
    }
  }

  //: **The address as a QR code** (WORLD_CLASS_PLAN "Placed from Brief 40" fix
  //: 2): typing `https://192.168.x.y:8443` on a phone is the step people get
  //: wrong, and a phone's camera opens a QR code. Drawn by the server
  //: (`GET /privacy/lan-qr.svg`, core/qrsvg.py, only for an address it shows),
  //: fetched with the session header and shown from a blob. Which address is
  //: open is kept, so a repaint of the block (a state refresh) draws it again.
  const settingsControlState = {
    lanQrShown: "",
    themePreviewTimer: 0,
    signInPoll: 0,
  };
  async function showLanQr(holder, address, button, open, caption = "Point the phone's camera at it to open this address.") {
    holder.querySelector(".lan-qr")?.remove();
    holder.querySelectorAll("[data-lan-qr]").forEach((other) => other.setAttribute("aria-expanded", "false"));
    button.setAttribute("aria-expanded", String(open));
    settingsControlState.lanQrShown = open ? address : "";
    if (!open) return;
    let blob;
    try {
      //: The trust page answers only while this window is open (core/lanserve.py).
      if (address.startsWith("http://")) await api("/auth/lan-trust-page", { method: "POST", silent: true });
      blob = await (await api(`/privacy/lan-qr.svg?address=${encodeURIComponent(address)}`, { silent: true })).blob();
    } catch (error) {
      toast(voiceLine("failed", "draw the QR code", error.message), true);
      button.setAttribute("aria-expanded", "false");
      settingsControlState.lanQrShown = "";
      return;
    }
    if (!button.isConnected || button.getAttribute("aria-expanded") !== "true") return;
    const figure = document.createElement("figure");
    figure.className = "lan-qr";
    const img = document.createElement("img");
    img.src = URL.createObjectURL(blob);
    img.alt = `QR code for ${address}`;
    img.addEventListener("load", () => URL.revokeObjectURL(img.src), { once: true });
    const note = document.createElement("figcaption");
    note.className = "muted text-sm";
    note.textContent = caption;
    figure.append(img, note);
    holder.querySelector(".lan-address-main")?.after(figure);
  }

  //: **Where a phone opens the notebook** (INBOX 867): one address, the one on
  //: the network's own interface, large and monospaced with Copy, and the rest
  //: folded under "Other addresses" (IPv6 last, virtual adapters already left
  //: out by the server, `netbind.order_addresses`). Settings, Other devices and
  //: the privacy receipt draw the same block from the same state.
  function renderLanAddresses(holder, state) {
    if (!holder) return;
    lazyScript("/css/lan-lazy.css");
    const addresses = (state.addresses || []).filter(Boolean);
    holder.replaceChildren();
    holder.classList.toggle("hidden", !addresses.length);
    if (!addresses.length) return;
    const [first, ...rest] = addresses;
    const main = document.createElement("div");
    main.className = "lan-address-main";
    const value = document.createElement("code");
    value.className = "lan-address";
    value.textContent = first;
    const copy = smallButton("ph:copy Copy", "Copy this address", () => copyToClipboard(first, copy));
    const qr = smallButton("ph:qr-code QR code", "Show a QR code the phone's camera opens", () =>
      showLanQr(holder, first, qr, qr.getAttribute("aria-expanded") !== "true"));
    qr.setAttribute("aria-expanded", "false");
    qr.dataset.lanQr = "address";
    main.append(value, copy, qr);
    //: Brief 40: a QR code to the plain-http `/lan/trust` page, where the phone
    //: installs the certificate once and every later visit has no warning.
    const trustUrl = (state.trust_urls || [])[0];
    let trustQr = null;
    if (trustUrl) {
      trustQr = smallButton("ph:certificate Phone setup QR code", "Show a QR code to the page where a phone installs this notebook's certificate", () =>
        showLanQr(holder, trustUrl, trustQr, trustQr.getAttribute("aria-expanded") !== "true",
          "Point the phone's camera at it: the page has the certificate and the steps. It answers for fifteen minutes."));
      trustQr.setAttribute("aria-expanded", "false");
      trustQr.dataset.lanQr = "trust";
      main.append(trustQr);
    }
    holder.appendChild(main);
    if (settingsControlState.lanQrShown === first) showLanQr(holder, first, qr, true);
    else if (trustQr && settingsControlState.lanQrShown === trustUrl) trustQr.click();
    if (!rest.length) return;
    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "ghost disclosure-row lan-address-more";
    toggle.setAttribute("aria-expanded", "false");
    setLabel(toggle, `ph:caret-right Other addresses (${rest.length})`);
    const list = document.createElement("ul");
    list.className = "lan-address-list hidden";
    list.id = `${holder.id}-more`;
    toggle.setAttribute("aria-controls", list.id);
    for (const address of rest) {
      const li = document.createElement("li");
      const code = document.createElement("code");
      code.className = "lan-address-small";
      code.textContent = address;
      li.appendChild(code);
      list.appendChild(li);
    }
    toggle.addEventListener("click", () => {
      const open = toggle.getAttribute("aria-expanded") !== "true";
      toggle.setAttribute("aria-expanded", String(open));
      list.classList.toggle("hidden", !open);
    });
    holder.append(toggle, list);
  }

  //: The Windows firewall line (OPEN ledger 315 and 316): the server sends it
  //: only on Windows with the switch on, so everywhere else this stays hidden.
  function renderLanFirewall(state) {
    const holder = $("account-lan-firewall");
    if (!holder) return;
    const command = state.firewall?.command || "";
    holder.classList.toggle("hidden", !command);
    $("account-lan-firewall-command").textContent = command;
    const copy = $("account-lan-firewall-copy");
    copy.onclick = () => copyToClipboard(command, copy);
  }

  const LAN_HELD_REASONS = {
    new_network: "it is not a network you allowed",
    unknown_network: "this network could not be identified",
    public_network: "Windows calls this network public",
    untrusted_network: "you stopped trusting it",
    no_network: "this computer is not on a network",
  };

  function lanListRow(title, facts, actions) {
    const li = document.createElement("li");
    //: Its actions stay on screen (lan-lazy.css): an `.entry-list` hides a
    //: row's actions until hover, which left a blank where they wait and
    //: nothing at all to a finger.
    li.className = "lan-network-row";
    const row = document.createElement("div");
    row.className = "entry-meta";
    const name = document.createElement("strong");
    name.textContent = title;
    row.append(name, rowActions(actions, `More for ${title}`));
    const detail = document.createElement("p");
    detail.className = "muted task-detail";
    detail.textContent = facts.filter(Boolean).join(" · ");
    li.append(row, detail);
    return li;
  }

  //: **Open sessions** (L-general-138): each one's device and last use, an End
  //: button on the others, and how long an idle one lasts. The count alone
  //: ("47") could not say whose they were or when they would go.
  async function renderSessions() {
    const list = $("account-sessions");
    if (!list) return;
    const state = await apiJson("/auth/sessions").catch(() => null);
    if (!state) return;
    const reload = async (path, options) => {
      try {
        await apiJson(path, options);
      } catch (error) {
        toast(error.message, true);
      }
      renderAccount().catch(() => {});
    };
    list.replaceChildren(
      ...state.sessions.map((row) =>
        lanListRow(
          row.current ? `${row.device} (this session)` : row.device,
          [row.where, `last used ${relativeTime(new Date(row.last_used_at * 1000).toISOString())}`],
          row.current
            ? []
            : [{ label: "End", title: "Sign this session out", danger: true, run: () => reload("/auth/sessions/end", { method: "POST", body: JSON.stringify({ id: row.id }) }) }]
        )
      )
    );
    keepRowsShort(list, 6); // this one and the five used last
    const hours = state.idle_minutes % 60 === 0 ? nounCount(state.idle_minutes / 60, "hour") : nounCount(state.idle_minutes, "minute");
    $("account-sessions-note").textContent = `A session ends after ${hours} without use, and after ${nounCount(state.max_days, "day")} however busy it is. A new browser profile starts its own session.`;
  }

  function lanEmptyRow(words) {
    const li = document.createElement("li");
    li.className = "muted empty-line";
    li.textContent = words;
    return li;
  }

  async function lanCall(path, options) {
    try {
      renderLanState(await apiJson(path, options));
    } catch (error) {
      toast(error.message, true);
    }
  }

  //: The held notice, the address block, the two overrides and the three lists.
  function renderLanTrust(state) {
    const held = $("account-lan-held");
    if (!held) return;
    held.classList.toggle("hidden", !state.held);
    if (state.held) {
      const where = state.network?.network?.label || "this network";
      setLabel(
        $("account-lan-held-text"),
        `ph:shield-warning Other devices can't open the notebook on ${where}: ${LAN_HELD_REASONS[state.held] || "it is not allowed"}.`
      );
    }
    renderLanAddresses($("account-lan-addresses"), state.other_devices ? state : { addresses: [] });
    renderLanFirewall(state);
    const trust = $("account-lan-trust");
    trust.classList.toggle("hidden", !state.allow_lan);
    $("account-lan-ask").checked = state.ask_new_devices !== false;
    $("account-lan-any").checked = state.any_network === true;
    $("account-lan-plain").checked = state.plain_http === true;
    //: Brief 40: "connection was lost" with a number beside it.
    const refused = state.failed_handshakes || 0;
    $("account-lan-handshakes").textContent = refused
      ? `${refused} secure connection${refused === 1 ? "" : "s"} refused by a device since the app started. A phone that has not installed the certificate does this.`
      : "";
    const pending = state.pending || [];
    $("account-lan-pending-wrap").classList.toggle("hidden", !pending.length);
    $("account-lan-pending").replaceChildren(
      ...pending.map((device) =>
        lanListRow(device.name, [device.address, "gave the right password"], [
          { label: "Allow", title: "Let this device sign in", run: () => lanCall(`/auth/lan-devices/${encodeURIComponent(device.id)}/allow`, { method: "POST" }) },
          { label: "Deny", title: "Do not let it in", danger: true, run: () => lanCall(`/auth/lan-devices/${encodeURIComponent(device.id)}/deny`, { method: "POST" }) },
        ])
      )
    );
    const devices = state.devices || [];
    $("account-lan-devices").replaceChildren(
      ...(devices.length
        ? devices.map((device) =>
            lanListRow(device.name, [device.address, device.last_seen && `last seen ${device.last_seen}`, device.added && `allowed ${device.added}`], [
              { label: "Remove", title: "Sign it out; it asks again next time", danger: true, run: () => lanCall(`/auth/lan-devices/${encodeURIComponent(device.id)}`, { method: "DELETE" }) },
            ])
          )
        : [lanEmptyRow("None yet. A phone is added when you allow its first sign-in.")])
    );
    const rows = lanNetworkRows(state, renderLanState);
    $("account-lan-networks").replaceChildren(
      ...(rows.trusted.length ? rows.trusted : [lanEmptyRow("None yet. Turning other devices on trusts the network you are on.")])
    );
    $("account-lan-untrusted-wrap").classList.toggle("hidden", !rows.untrusted.length);
    $("account-lan-untrusted").replaceChildren(...rows.untrusted);
  }

  //: **Trusted and untrusted networks, as rows** (INBOX 896), for Settings and
  //: the status bar's panel; `paint(state)` redraws whichever asked. Trust is
  //: a loosening, so it asks for the password (the server also refuses it from
  //: another device); Stop trusting and Forget only ever let fewer in.
  function lanNetworkRows(state, paint) {
    const send = async (path, options) => {
      try {
        paint(await apiJson(path, options));
      } catch (error) {
        toast(error.message, true);
      }
    };
    const here = state.current_network || "";
    //: A row starts with a capital ("Network with router 192.168.0.1"); the
    //: label itself stays lower case for the sentences it sits inside.
    const name = (network) => {
      const label = network.label.charAt(0).toUpperCase() + network.label.slice(1);
      return network.key === here ? `${label} (this network)` : label;
    };
    const path = (network, verb = "") => `/auth/lan-networks/${encodeURIComponent(network.key)}${verb && `/${verb}`}`;
    const forget = (network) => ({
      label: "Forget",
      title: "Forget this network",
      description: "Take it off both lists; it comes back untrusted if the app sees it again",
      danger: true,
      run: () => send(path(network), { method: "DELETE" }),
    });
    const trusted = (state.networks || []).map((network) =>
      lanListRow(name(network), [network.subnet, network.added && `trusted ${network.added}`], [
        { label: "Stop trusting", title: "Stop trusting this network", description: "Keep other devices out on this network", run: () => send(path(network, "untrust"), { method: "POST" }) },
        forget(network),
      ])
    );
    const untrusted = (state.untrusted || []).map((network) =>
      lanListRow(name(network), [network.subnet, network.blocked ? "you stopped trusting it" : network.added && `seen ${network.added}`], [
        { label: "Trust", title: "Trust this network", description: "Let other devices in on this network; asks for your password", run: () => lanTrustNetwork(network, paint) },
        forget(network),
      ])
    );
    return { trusted, untrusted };
  }

  async function lanTrustNetwork(network, paint) {
    let reply = null;
    const done = await askPasswordPrompt({
      title: `Trust ${network.label}`,
      message: "Enter your password to let devices on this network open the app. It is remembered for next time.",
      submitLabel: "Trust",
      submit: async (password) => {
        reply = await apiJson(`/auth/lan-networks/${encodeURIComponent(network.key)}/trust`, {
          method: "POST",
          body: JSON.stringify({ current_password: password }),
          ownsAuthErrors: true,
        });
        return reply;
      },
    });
    if (done && reply) {
      paint(reply);
      toast(`${network.label} is trusted. Other devices there can open the app with your password.`);
    }
  }

  //: A looser setting asks for the password, like the switch; a safer one
  //: does not (routes_auth `set_lan_option`).
  async function setLanOption(box, name, looser) {
    const wanted = box.checked;
    box.checked = !wanted;
    if (!looser(wanted)) return lanCall("/auth/lan-options", { method: "POST", body: JSON.stringify({ name, enabled: wanted }) });
    let reply = null;
    const done = await askPasswordPrompt({
      title: name === "any_network" ? "Allow on any network" : name === "plain_http" ? "Allow plain http" : "Stop asking about new devices",
      message: "Enter your password to change how other devices get in.",
      submitLabel: "Change",
      submit: async (password) => {
        reply = await apiJson("/auth/lan-options", {
          method: "POST",
          body: JSON.stringify({ name, enabled: wanted, current_password: password }),
          ownsAuthErrors: true,
        });
        return reply;
      },
    });
    if (done && reply) renderLanState(reply);
  }

  wire("account-lan-ask").addEventListener("change", (event) => setLanOption(event.target, "ask_new_devices", (on) => !on));
  wire("account-lan-any").addEventListener("change", (event) => setLanOption(event.target, "any_network", (on) => on));
  wire("account-lan-plain").addEventListener("change", (event) => setLanOption(event.target, "plain_http", (on) => on));

  wire("account-lan-allow-here").addEventListener("click", () => lanAllowHere(renderLanState));

  //: Allow on this network (`/auth/lan-networks/allow`), password first:
  //: Settings' button, and the status bar panel's Trust this network for a
  //: network the app has not listed yet (INBOX 896).
  async function lanAllowHere(paint) {
    let reply = null;
    const done = await askPasswordPrompt({
      title: "Trust this network",
      message: "Enter your password to let devices on this network open the app. It is remembered for next time.",
      submitLabel: "Trust",
      submit: async (password) => {
        reply = await apiJson("/auth/lan-networks/allow", {
          method: "POST",
          body: JSON.stringify({ current_password: password }),
          ownsAuthErrors: true,
        });
        return reply;
      },
    });
    if (done && reply) {
      paint(reply);
      toast("Other devices can open the app on this network now.");
    }
  }

  //: **The calendar link** (L-general-7806): this space's reminders at an address a calendar app
  //: follows. Shown while network access is on; the server answers it only then.
  function renderCalendarFeed(state) {
    const box = $("account-feed");
    if (!box) return;
    box.classList.toggle("hidden", !state.allow_lan);
    if (!state.allow_lan) return;
    const draw = (now) => {
      const base = (state.addresses || []).filter(Boolean)[0] || location.origin;
      const url = now.on ? base + now.path : "";
      const value = $("account-feed-url");
      value.textContent = url;
      value.classList.toggle("hidden", !url);
      $("account-feed-make").textContent = url ? "New link" : "Make link";
      $("account-feed-make").title = url ? "Stops the link in use" : "";
      const copy = $("account-feed-copy");
      copy.classList.toggle("hidden", !url);
      copy.onclick = () => copyToClipboard(url, copy);
      $("account-feed-off").classList.toggle("hidden", !url);
    };
    //: A link is one space's, and the app is often on All spaces: the space is picked here.
    const pick = $("account-feed-space");
    const ask = async (method) => {
      const asked = pick.value;
      try {
        const now = await apiJson("/reminders/feed", { method, headers: { "X-Workspace-ID": asked }, silent: true });
        if (pick.value === asked) draw(now); // a slow reply never shows one space's link under another's name
      } catch (error) {
        toast(error.message, true);
      }
    };
    $("account-feed-make").onclick = () => ask("POST");
    $("account-feed-off").onclick = () => ask("DELETE");
    pick.onchange = () => ask("GET");
    apiJson("/spaces", { silent: true }).then((spaces) => {
      const open = spaces.filter((space) => !space.is_private);
      const kept = pick.value || activeSpaceId();
      pick.replaceChildren(...open.map((space) => new Option(space.name, space.id)));
      pick.value = open.some((space) => space.id === kept) ? kept : open[0]?.id;
      ask("GET");
    }).catch((error) => toast(error.message, true));
  }

  //: **Address names** (the owner, "customise the domain name"): the short
  //: `<name>.localhost` the window opens and the domains a reverse proxy uses.
  //: Both live in the LAN reply (`names`); a new domain asks for the password.
  function renderAddressNames(state) {
    const names = state?.names;
    const label = $("account-local-name");
    const domains = $("account-domains");
    if (!names || !label || !domains) return;
    const envLabel = names.local_name_env || "";
    label.value = envLabel || names.local_name || "";
    label.disabled = !!envLabel;
    const envNote = $("account-local-name-env");
    envNote.classList.toggle("hidden", !envLabel);
    envNote.textContent = envLabel ? `Set by TESSELLATE_LOCAL_NAME (${envLabel}); change it there.` : "";
    domains.value = (names.allowed_hosts || []).join(", ");
    domains.dataset.saved = (names.allowed_hosts || []).join(",");
    const fromEnv = names.allowed_hosts_env || [];
    const domainNote = $("account-domains-env");
    domainNote.classList.toggle("hidden", !fromEnv.length);
    $("account-names-reset").disabled = !domains.value && (!!envLabel || !label.value);
    domainNote.textContent = fromEnv.length ? `Also set by TESSELLATE_ALLOWED_HOSTS: ${fromEnv.join(", ")}.` : "";
  }

  async function saveAddressNames() {
    const label = $("account-local-name");
    const domains = $("account-domains");
    const status = $("account-names-status");
    const wanted = (domains.value || "").split(/[,;\s]+/).filter(Boolean);
    const body = { local_name: label.disabled ? "" : label.value.trim(), allowed_hosts: wanted };
    // A domain not already saved loosens the host guard, so it asks for the password.
    const saved = (domains.dataset.saved || "").split(",");
    const added = wanted.some((name) => !saved.includes(name.toLowerCase()));
    const send = (extra) => apiJson("/auth/address-names", { method: "POST", body: JSON.stringify({ ...body, ...extra }), ownsAuthErrors: true, silent: true });
    try {
      let reply = null;
      if (added) {
        const done = await askPasswordPrompt({
          title: "Add a domain name",
          message: "Enter your password to let the app answer to this domain.",
          submitLabel: "Add",
          submit: async (password) => (reply = await send({ current_password: password })),
        });
        if (!done || !reply) return;
      } else {
        reply = await send({});
      }
      renderLanState(reply);
      status.textContent = "Saved.";
      return true;
    } catch (error) {
      status.textContent = "";
      toast(error.message, true); // a 4xx (bad name, wrong password) shows plain; a fault gets Report this
    }
  }

  wire("account-names-save").addEventListener("click", saveAddressNames);

  //: No names of your own: the app is back at tessellate.localhost, and no domain is accepted. Undo puts
  //: the fields back and saves them, asking for the password where a domain needs it.
  async function resetAddressNames() {
    const [label, domains] = [$("account-local-name"), $("account-domains")];
    const items = [];
    if (!label.disabled && label.value.trim()) items.push({ key: "name", label: "Short name on this computer", detail: label.value.trim() });
    if (domains.value.trim()) items.push({ key: "domains", label: "Domain names for a reverse proxy", detail: domains.value.trim() });
    const picked = await askReset("Reset the address names", items, { same: "There are no names of your own." });
    if (!picked) return;
    const was = [label.value, domains.value];
    if (picked.includes("name")) label.value = "";
    if (picked.includes("domains")) domains.value = "";
    if (!(await saveAddressNames())) return;
    $("account-names-status").textContent = "";
    const undo = () => {
      if (!label.disabled) label.value = was[0];
      domains.value = was[1];
      saveAddressNames();
    };
    toast("Address names are back to the default.", false, { action: ["Undo", undo] });
  }
  wire("account-names-reset").addEventListener("click", resetAddressNames);

  async function renderLanAccess() {
    if (!$("account-allow-lan")) return;
    try {
      renderLanState(await apiJson("/auth/lan-access", { silent: true }));
    } catch {
      $("account-lan-state").classList.add("hidden");
    }
  }

  //: Settings, General, Microphone (UI_MODERNISATION V2): drawn by the
  //: recorder's bundle, so the two copies are one set of controls.
  onSurface("settings-general", () => {
    ensureModule("meetings").then((ok) => {
      if (ok && $("mic-settings-controls")) micControlsInto($("mic-settings-controls"));
    });
  });

  //: Moved from navigation.js (boot) on 2026-10-11 for the boot scripts' gzip
  //: ratchet: Settings is its only door, and `renderMemorySettings` is a stand-in
  //: (app.js `LAZY_ENTRY_POINTS.settingsControls`) until this file is in.
  // --- what the AI remembers (ROADMAP §39B) ------------------------------------------
  //
  // The list `save_user_preference` writes into, and the only place the user can
  // see it. Worth the screen: this tool's output becomes part of the model's own
  // system prompt on every later turn, so without this the assistant's behaviour
  // could change permanently for a reason nobody could look up, edit or undo.
  //
  // The budget line is not decoration. Only active preferences reach the model,
  // newest first, and only until the character budget runs out, so a long list
  // quietly stops including its oldest entries. Saying so beats letting someone
  // wonder why the rule they saved first is being ignored.
  //: The three tiers (L-chat-845): where a memory sits decides when the AI reads it. A move undoes from the undo bar.
  const MEMORY_TIERS = [
    ["core", "ph:push-pin Always in the prompt", "Carried on every turn, inside the character budget"],
    ["recall", "ph:magnifying-glass Recalled when it applies", "Carried only on a turn whose question shares a word with it"],
    ["archive", "ph:archive Keep, never send", "Kept here and never sent to Atlas"],
  ];
  function memoryTierItems(pref, redraw) {
    const move = (tier, name) => async () => {
      const moved = await apiJson(`/memory/${pref.id}`, { method: "PATCH", body: JSON.stringify({ tier }) }).catch((error) => toast(error.message || voiceLine("failed", "move that"), true));
      if (!moved) return;
      pushRequestUndo(`Moved a memory to ${name}`, `/memory/${pref.id}`, "PATCH", { tier: pref.tier }, { tier }, redraw);
      redraw();
    };
    return MEMORY_TIERS.map(([tier, label, title]) => ({ label, title, radio: true, current: pref.tier === tier, run: move(tier, label.replace(/^ph:\S+ /, "")) }));
  }
  //: Where a line came from, on every row (L-chat-847), and when it is used if that is not always: the date stays in the tooltip.
  function memoryOrigin(pref) {
    const origin = document.createElement("span");
    origin.className = "memory-proposed-tag";
    const kept = pref.tier === "core" ? "" : MEMORY_TIERS.find(([tier]) => tier === pref.tier)?.[1].replace(/^ph:\S+ /, "");
    origin.textContent = [pref.provenance, kept, !pref.active ? "Off" : pref.tier === "core" && !pref.sent ? "Not in use, no room" : ""].filter(Boolean).join(" · ");
    return origin;
  }
  function memoryBudgetLine(data) {
    const live = data.preferences.filter((p) => p.active && !p.proposed);
    const count = (tier) => live.filter((p) => p.tier === tier).length;
    if (!live.length) return "";
    const sent = live.filter((p) => p.sent).length;
    const parts = [`${sent} always in the prompt (about ${data.in_prompt} of ${data.budget_chars} characters)`];
    if (count("core") > sent) parts.push(`${count("core") - sent} not in use, no room (the newest are kept)`);
    if (count("recall")) parts.push(`${count("recall")} recalled when a question applies`);
    if (count("archive")) parts.push(`${count("archive")} archived, never sent`);
    return `${parts.join(", ")}.`;
  }

  //: A memory row's presses stay together at the row's end (DESIGN.md "A row in a Settings list").
  const memoryActions = (...presses) => {
    const box = Object.assign(document.createElement("span"), { className: "memory-actions" });
    box.append(...presses.filter(Boolean));
    return box;
  };

  async function renderMemorySettings() {
    const list = $("memory-list");
    const empty = $("memory-empty");
    const budget = $("memory-budget");
    if (!list) return;
    drawConfirmed();

    //: Placeholders while the first answer is on its way, so a slow disk never
    //: reads as "nothing saved yet" (DESIGN.md's list recipe; only into an
    //: empty list, so a refresh never covers rows already there).
    showSkeletons(list, 3);
    const data = await apiJson("/memory").catch(() => null);
    clearSkeletons(list);
    if (!data) {
      budget.textContent = "";
      SC.listFailed(list, "what Atlas remembers", renderMemorySettings);
      return;
    }

    budget.textContent = memoryBudgetLine(data);
    empty.classList.toggle("hidden", data.preferences.length > 0);

    // Pending suggestions first. They are the only rows that need an answer,
    // and a proposal buried below thirty settled ones is a proposal nobody
    // sees: which was the whole complaint about the silent version of this
    // feature. Order is otherwise unchanged (newest first, from the API).
    const ordered = [
      ...data.preferences.filter((p) => p.proposed),
      ...data.preferences.filter((p) => !p.proposed),
    ];

    rowEdit.fill(
      list,
      ordered.map((pref) => {
        const row = rowEdit.row(document.createElement("div"), pref.id);
        row.className = "memory-row" + (pref.proposed ? " is-proposed" : pref.active ? "" : " is-off");

        const text = Object.assign(document.createElement("span"), { className: "memory-text", textContent: pref.content });
        text.title = pref.created_at
          ? `Saved ${whenText(new Date(pref.created_at))}`
          : "";

        // A suggestion is a question, not a switch someone flipped: it gets
        // yes/no rather than on/off, and it is not in the prompt either way
        // until it is answered.
        if (pref.proposed) {
          const tag = document.createElement("span");
          tag.className = "memory-proposed-tag";
          //: The server says who proposed it (an outside program, or a turn that read outside text), L-chat-355.
          setLabel(tag, `ph:sparkle ${pref.source_label || "Suggested by Atlas"}`);

          const answer = async (accept) => {
            await apiJson(`/memory/${pref.id}/answer`, {
              method: "POST",
              body: JSON.stringify({ accept }),
            }).catch((error) => toast(error.message || voiceLine("failed", "save that answer"), true));
            renderMemorySettings();
          };
          const yes = document.createElement("button");
          yes.type = "button";
          yes.className = "small";
          yes.textContent = "Remember it";
          yes.addEventListener("click", () => answer(true));

          const no = document.createElement("button");
          no.type = "button";
          no.className = "ghost small";
          no.textContent = "No thanks";
          no.addEventListener("click", () => answer(false));

          row.append(text, tag, memoryActions(yes, no));
          return row;
        }

        const toggle = async () => {
          const flipped = await apiJson(`/memory/${pref.id}`, {
            method: "PATCH",
            body: JSON.stringify({ active: !pref.active }),
          }).catch((error) => toast(error.message || voiceLine("failed", "change that"), true));
          if (flipped) {
            pushRequestUndo(pref.active ? "Turned a memory off" : "Turned a memory on", `/memory/${pref.id}`, "PATCH", { active: pref.active }, { active: !pref.active }, () => renderMemorySettings());
          }
          renderMemorySettings();
        };

        //: Edit is the button and the rest wait behind it (DESIGN.md's row actions): a red Forget on every row was a wall of them.
        const told = SC.toldActions(pref, row, renderMemorySettings);
        const acts = [
          ...told.first,
          { label: pref.active ? "ph:pause Turn off" : "ph:play Turn on", title: pref.active ? "Keep it, and stop using it" : "Use it again", run: toggle },
          ...memoryTierItems(pref, renderMemorySettings),
          told.last,
        ];
        row.append(text, memoryOrigin(pref), rowActions(acts, `More for: ${pref.content.slice(0, 40)}`));
        return row;
      })
    );
  }

  //: **Confirmed patterns, their own group** (CHAT_PLAN B9, the owner: "also
  //: is there a way to edit or managed confirmed patterns??"): each Patterns
  //: line the person confirmed, its sentence, the day and the notes behind it
  //: (each opens its note), with the Patterns line's own menu (`rowActions`).
  //: Local, not a global: the shared scope only goes down (row 37a).
  //: Confirmed patterns (CHAT_PLAN B9), built on first draw rather than shipped
  //: in the page (the boot document's element cap, tests/test_boot_diet3.py).
  function confirmedHost() {
    const found = $("memory-confirmed-list");
    const section = $("memory-list")?.closest(".settings-group");
    if (found || !section) return found;
    const group = section.appendChild(document.createElement("div"));
    const head = group.appendChild(document.createElement("h4"));
    head.className = "setting-subhead";
    head.textContent = "Confirmed patterns";
    const host = group.appendChild(document.createElement("ul"));
    host.id = "memory-confirmed-list";
    host.className = "entry-list";
    const empty = group.appendChild(document.createElement("p"));
    empty.id = "memory-confirmed-empty";
    empty.className = "muted empty-line hidden";
    empty.textContent = "None yet. Confirm a line in Tidy's Patterns and it is listed here.";
    return host;
  }
  //: The list is paged (200 a page); every page is read, so a long list is not cut at the first one without a word.
  async function confirmedPages() {
    const items = [];
    let total = Infinity;
    while (items.length < total) {
      const page = await apiJson(`/insights/confirmed?limit=200&offset=${items.length}`);
      if (!page?.items?.length) break;
      items.push(...page.items);
      total = Number.isFinite(page.total) ? page.total : items.length;
    }
    return { items, total: items.length };
  }
  //: A list that could not be read says so in its own place, with Try again (DESIGN, States).
  SC.listFailed = (list, what, retry) => {
    const failed = document.createElement("li");
    failed.className = "empty-state";
    list.replaceChildren(failed);
    surfaceFailed(failed, what, retry);
  };

  async function drawConfirmed() {
    const host = confirmedHost();
    if (!host) return;
    showSkeletons(host, 2, "li");
    //: `lazyScript` answers false on a failed load; either failure is said,
    //: never shown as "None yet" (the review).
    const [data, ready] = await Promise.all([confirmedPages().catch(() => null), lazyScript("/js/status-late.js").then(() => lazyScript("/js/confirmed-patterns.js"))]);
    clearSkeletons(host);
    const empty = $("memory-confirmed-empty");
    if (empty) {
      empty.dataset.none ??= empty.textContent.trim();
      empty.textContent = empty.dataset.none;
      empty.classList.toggle("hidden", !data || !ready || data.items.length > 0);
    }
    if (!data || !ready) return SC.listFailed(host, "your confirmed patterns", drawConfirmed);
    host.replaceChildren(
      ...data.items.map((item) => {
        const li = document.createElement("li");
        //: No kind chip, so no head column: `learned-row-solo` drops the 10rem the other rows give it (L-ui-modernisation-306).
        li.className = "entry-item learned-row learned-row-solo";
        const text = li.appendChild(document.createElement("p"));
        text.className = "learned-text";
        text.textContent = item.sentence;
        const meta = li.appendChild(document.createElement("p"));
        meta.className = "muted learned-meta";
        const on = item.confirmed_on ? new Date(`${item.confirmed_on}T12:00:00`) : null;
        //: Day then month, as the line itself says it ("as you told me on 5 November").
        meta.append(on ? `Confirmed ${on.getDate()} ${on.toLocaleDateString(undefined, { month: "long" })}` : "Confirmed by you");
        if (item.subject) meta.append(`, about ${item.subject}`);
        const notes = item.notes || [];
        notes.slice(0, 5).forEach((note, i) => {
          meta.append(i ? ", " : `. From ${notes.length === 1 ? "a note" : `${notes.length} notes`}: `);
          //: A word in a sentence that does something is a `.linklike` button, not an `<a href="#">` (DESIGN.md, Plain).
          const open = meta.appendChild(document.createElement("button"));
          open.type = "button";
          open.className = "linklike";
          open.textContent = noteNamePlain(note.title) || "Untitled note";
          open.addEventListener("click", () => {
            closeSettingsModal();
            flashEntry(note.id);
          });
        });
        if (notes.length > 5) meta.append(`, and ${notes.length - 5} more`);
        const acts = rowActions(confirmedPatternItems(item, drawConfirmed), "More for this pattern");
        acts.classList.add("learned-acts");
        li.append(acts);
        return li;
      })
    );
  }

  Object.assign(window, { renderSessions, lanAllowHere, lanEmptyRow, lanNetworkRows, lanTrustNetwork, renderLanAccess, renderLanAddresses, renderLanState, renderMemorySettings, settingsControlState });
})();
