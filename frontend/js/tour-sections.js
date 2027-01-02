// tour-sections.js: the section and step table the guided tour plays, out of tour.js (L-world-class-914 size cap).
// Classic script, wrapped; loads right before tour.js, sharing the `window.TourKit` kit.

(() => {
  window.TourKit = window.TourKit || { state: {} };
  const kit = window.TourKit;

  // The sections, in the order the whole tour plays them. Each step is:
  //
  //   target  a CSS selector for the real element the card points at
  //   side    where the card would like to sit; it flips and clamps if it
  //           cannot fit there, and never covers the element
  //   title   three or four words
  //   text    one sentence, sentence case, no exclamation marks
  //   tab     the tab that has to be showing for the target to be visible
  //   notes   the Notes sub-tab ("capture", "browse", "writing-room", "ask")
  //           the target lives in
  //   or      a second selector, used when `target` is not on screen at this
  //           window size because the control has moved behind another one
  //           (on a phone Settings and Timeline live in More)
  //   orText  what the card says when it is pointing at `or` instead, which
  //           has to say where the control went, or the card describes a gear
  //           while lighting up a button labelled More
  //   library a Library sub-tab (its `data-target`) to press first
  //   wb      where the Boards & maps sub-tab has to be: "landing" (the list of
  //           boards), "board" or "map" (the newest one of that kind, opened;
  //           the tour never makes one, see `tourContext`)
  //   settings  the Settings section to open; the modal stays open between
  //           two steps that both name one, and closes for any other step
  //   unless  a name in TOUR_NEEDS, with `unlessText`: the words the card
  //           says instead when that is false of this notebook
  //   need    a name in TOUR_NEEDS: the step is kept only when that is true
  //           of this notebook when its section starts (a card's menu needs a
  //           card, a map's controls need a map)
  //   media   a media query the window must match for the step to be in the
  //           run at all, for a control that only exists on one side of a
  //           breakpoint (the chat list is a sidebar on a laptop and a button
  //           in the dock on a phone)
  //
  //: **Every main feature has a section, and a section walks INTO it** (the
  //: owner, 2026-09-23: "If I want to do the other sections of the tour, I have
  //: to go into the help settings and click the other tour section buttons, and
  //: they dont guide me through the other main features"). The old four
  //: sections pointed at the Graph, Timeline and Library *tab buttons* and said
  //: what was behind them; each section here opens the feature and points at
  //: three to five of its own controls, one sentence each. They are played one
  //: after the other: the last card of a section offers the next one by name,
  //: so no run ever needs Settings to find the rest.
  const TOUR_SECTIONS = [
    {
      id: "basics",
      label: "The basics",
      blurb: "Where everything lives, and what is running",
      steps: [
        {
          target: "#tab-bar",
          side: "bottom",
          title: "Your tabs",
          text: "Every part of Tessellate is one of these. Notes is where you write, the others read what you wrote.",
          media: "(min-width: 600px)",
        },
        {
          target: "#phone-tab-dock",
          side: "top",
          title: "Your tabs",
          text: "Notes is where you write, and the others read what you wrote. The rest of Tessellate is under More.",
          media: "(max-width: 599.98px)",
        },
        {
          target: "#space-switcher-btn",
          side: "bottom",
          title: "Spaces",
          text: "A space is a separate notebook, work and home for instance, and this says which one you are looking at.",
        },
        {
          target: "#ai-status",
          side: "top",
          title: "Atlas, on this computer",
          text: "This mark says what the local model is doing. It runs on this computer, so your notes are never sent away to be read.",
        },
        {
          target: "#settings-btn",
          side: "bottom",
          title: "Settings",
          text: "Themes, the model, backups and this tour again all live behind the gear.",
          or: "#phone-more-btn",
          orText: "Settings is in More on a small screen: themes, the model, backups and this tour again.",
        },
      ],
    },
    {
      id: "dashboard",
      label: "Dashboard",
      blurb: "Today at a glance, and your own widgets",
      steps: [
        {
          target: "#dash-hero",
          side: "bottom",
          tab: "dashboard",
          title: "Your dashboard",
          text: "This is where Tessellate opens: a greeting, a new note and today at a glance.",
        },
        {
          target: "#dash-find",
          side: "bottom",
          tab: "dashboard",
          title: "Find anything",
          text: "Search your notes, documents, files and the app itself from one box.",
        },
        {
          target: "#dash-grid > .dash-widget:not(.dash-hidden) > .row",
          side: "bottom",
          tab: "dashboard",
          title: "Widgets",
          //: The first widget's title row, not the widget or the grid: the grid is
          //: every widget at once (2,684px tall at 390), and one widget filled with
          //: notes is taller than the window too (CI sweeps-b on b833bff4), so no
          //: side had room and the card covered its own cut-out. The head is one line.
          text: "Each card is a widget. Customise lets you add, move and remove them.",
          or: "#dash-customise",
          orText: "With no widgets shown, Customise adds them back, and moves and removes them.",
        },
      ],
    },
    {
      id: "notes",
      label: "Notes",
      blurb: "Capture, your notes, writing with Atlas and asking",
      steps: [
        {
          target: "#entry-content",
          side: "bottom",
          tab: "notes",
          notes: "capture",
          title: "Capture a thought",
          text: "Type anything here: a thought, a list, a link. Two square brackets point at another note.",
        },
        {
          target: "#save-btn",
          side: "top",
          tab: "notes",
          notes: "capture",
          title: "Save it",
          text: "Save files the note, and Atlas picks its category unless you set one.",
        },
        {
          target: "#note-search",
          side: "bottom",
          tab: "notes",
          notes: "browse",
          title: "Your notes",
          text: "Every note you have saved is listed here. Type to filter the list as you go.",
          //: A new notebook has no search box, and the step was dropped (L-ui-modernisation-3245).
          or: "#empty-message",
          orText: "Every note you save is listed here, with a box to filter the list as you go.",
        },
        {
          target: "#draft-thoughts",
          side: "right",
          tab: "notes",
          notes: "writing-room",
          title: "Writing room",
          text: "Put rough thoughts here, in any order, and Atlas drafts them into finished writing.",
        },
        {
          target: "#question",
          side: "bottom",
          tab: "notes",
          notes: "ask",
          title: "Ask your notes",
          text: "Ask a question and the answer comes from your own notes, with the ones it used.",
        },
      ],
    },
    {
      id: "chat",
      label: "Chat",
      blurb: "Conversations with Atlas about your notes",
      steps: [
        {
          target: "#chat-input",
          side: "top",
          tab: "chat",
          title: "Ask anything",
          text: "Type a question here, about your notes, the app or anything else. Atlas names the notes it read.",
        },
        {
          target: "#chat-mode-seg",
          side: "top",
          tab: "chat",
          title: "Ask or act",
          text: "Ask only reads. Agent mode can also tag, link and organise, and asks before changing a note.",
        },
        {
          target: "#chat-voice-slot",
          side: "top",
          tab: "chat",
          //: Under 600 the pill moves into the composer's More panel (`dockChatTools`), closed while the tour runs.
          media: "(min-width: 600px)",
          title: "Persona and length",
          text: "Pick who answers and how long the answers are.",
        },
        {
          target: "#conversation-list",
          side: "right",
          tab: "chat",
          //: 820, not 600: from 600 to 819.98 (and on any coarse pointer) the
          //: chat sidebar is a sheet parked off screen at x -243 until its hinge
          //: is pressed, so there is nothing here to point at (700x900 planned
          //: 4 and showed 3: `scratchpad/ui-sweeps/tour.js`).
          media: "(min-width: 820px) and (pointer: fine)",
          title: "Your conversations",
          text: "Every chat is kept here. Pick one to carry on where you left off.",
        },
        {
          target: ".phone-sidebar-opener[aria-controls=chat-sidebar]",
          side: "bottom",
          tab: "chat",
          media: "(max-width: 599.98px)",
          title: "Your conversations",
          text: "This opens every chat you have had. Pick one to carry on where you left off.",
        },
      ],
    },
    {
      id: "graph",
      label: "Graph",
      blurb: "A map of how your notes connect",
      steps: [
        {
          target: "#graph-zoom",
          side: "left",
          tab: "graph",
          title: "Moving around",
          text: "Drag the map to move, zoom here or with the wheel, and click a note to open it.",
        },
        {
          target: "#graph-search",
          side: "bottom",
          tab: "graph",
          title: "Highlight notes",
          text: "Type a word and the notes that match it light up on the map.",
        },
        {
          target: "#graph-options-toggle",
          side: "bottom",
          tab: "graph",
          title: "Display options",
          text: "Options set the layout, colours, how notes pull together and what the map shows. Trace is here too.",
        },
      ],
    },
    {
      id: "library",
      label: "Library",
      blurb: "Everything you have made, in one place",
      steps: [
        {
          target: "#library-subtabs",
          side: "bottom",
          tab: "library",
          library: "library-view-documents",
          title: "One place for everything",
          text: "All, documents, boards and maps, images and files each have a sub-tab here.",
        },
        {
          target: "#library-search",
          side: "bottom",
          tab: "library",
          library: "library-view-documents",
          title: "Search the library",
          text: "Find anything you have kept by a word in it.",
        },
        {
          target: "#library-grid .library-card-menu > button",
          side: "left",
          tab: "library",
          library: "library-view-documents",
          need: "entries",
          title: "A card's menu",
          text: "Every card has one: open it, chat about it, export it or put it away.",
        },
        {
          target: "#library-new-doc",
          side: "bottom",
          tab: "library",
          library: "library-view-documents",
          title: "Make something new",
          text: "Create starts a new note, document, board or mind map.",
          or: "#library-empty-create",
          orText: "With nothing here yet, Create starts your first note, document, board or mind map.",
        },
        {
          target: "#library-subtab-docs",
          side: "bottom",
          tab: "library",
          library: "library-view-documents",
          title: "Documents",
          text: "Long pieces of writing live here, and each one opens in its own editor.",
        },
      ],
    },
    {
      id: "boards",
      label: "Boards",
      blurb: "Free canvases for cards, sketches and shapes",
      steps: [
        {
          target: "#wb-boards-new-menu",
          side: "bottom",
          tab: "library",
          library: "library-view-whiteboard",
          wb: "landing",
          title: "New board",
          text: "New starts an empty canvas; its arrow holds mind maps and templates. Your boards and maps are listed below.",
        },
        {
          target: "#wb-tool-group",
          side: "top",
          tab: "library",
          library: "library-view-whiteboard",
          wb: "board",
          title: "The tools",
          text: "Select, pan, draw, and add shapes and pictures from this rail.",
          or: "#wb-tools-opener",
          orText: "On a small screen this button opens the tools: select, pan, draw, shapes and pictures.",
        },
        {
          target: "#wb-add-note",
          side: "bottom",
          tab: "library",
          library: "library-view-whiteboard",
          wb: "board",
          // The phone's top bar hides this button (07-whiteboard-misc.css,
          // max-width 599.98px), so the step left the run only when reached
          // and the count went from 4 to 3 (tour.js sweep at 390).
          media: "(min-width: 600px)",
          title: "Notes on a board",
          //: The button reads Sidebar now (shapes, icons, frames, notes, layers).
          text: "Sidebar opens your notes beside the board, so you can drag any note on as a card.",
          //: Below 600 the Sidebar button is gone and Insert's All shapes row is
          //: the way in (WHITEBOARD_PLAN decision 39); without this the card was
          //: dropped mid-section on a phone (4 planned, 3 shown at 390x844).
          or: '#wb-topbar [aria-controls="wb-insert-menu"]',
          orText: "On a small screen Insert puts a note from your library on the board as a card.",
        },
        {
          target: "#wb-back-to-boards",
          side: "bottom",
          tab: "library",
          library: "library-view-whiteboard",
          wb: "board",
          title: "Back to the list",
          text: "This goes back to every board and mind map you have made.",
        },
      ],
    },
    {
      id: "maps",
      label: "Mind maps",
      blurb: "Ideas that branch out from one centre",
      steps: [
        {
          target: "#wb-boards-new-menu",
          side: "bottom",
          tab: "library",
          library: "library-view-whiteboard",
          wb: "landing",
          title: "New mind map",
          text: "New's arrow, then Mind map, starts from one idea. Inside it, Tab adds a branch and Enter adds one beside it.",
          //: Said instead when the notebook has no map yet (INBOX 426 y): the
          //: map's own cards are dropped from the run then, and this card is
          //: the one that says why and what to press.
          unless: "map",
          unlessText: "You have no mind map yet. New's arrow, then Mind map, starts one from a central idea; its tools show then.",
        },
        {
          target: "#wb-map-add-root",
          side: "top",
          tab: "library",
          library: "library-view-whiteboard",
          wb: "map",
          need: "map",
          media: "(min-width: 600px)",
          title: "Add a topic",
          text: "This adds a new top-level topic beside the ones the map already has.",
        },
        {
          target: "#wb-map-focus-here",
          side: "top",
          tab: "library",
          library: "library-view-whiteboard",
          wb: "map",
          need: "map",
          media: "(min-width: 600px)",
          title: "Focus on a branch",
          text: "This shows the selected branch and its neighbours, and hides the rest.",
        },
        {
          target: "#wb-map-tidy",
          side: "top",
          tab: "library",
          library: "library-view-whiteboard",
          wb: "map",
          need: "map",
          media: "(min-width: 600px)",
          title: "Tidy the layout",
          text: "This lays every topic you have not pinned out again, neatly.",
        },
        {
          // Below 600 the map's rail is one button that opens it as a sheet.
          target: "#wb-tools-opener",
          side: "top",
          tab: "library",
          library: "library-view-whiteboard",
          wb: "map",
          need: "map",
          media: "(max-width: 599.98px)",
          title: "The map's tools",
          text: "This opens the map's tools: add a topic, focus on one branch, or tidy the layout.",
        },
      ],
    },
    {
      id: "timeline",
      label: "Timeline",
      blurb: "Your notebook in the order it happened",
      steps: [
        {
          target: "#timeline-view-seg",
          side: "bottom",
          tab: "timeline",
          title: "Feed or table",
          text: "Read your notebook as a feed, day by day, or as a table you can sort.",
          // Below 1100 the dock folds this switch into Options (app.js,
          // `foldDockArrange`); Options also groups by time, so its own card
          // is left to the wide window.
          or: "#timeline-options-menu",
          orText: "On a smaller window Options holds the feed or table switch, and groups the timeline by day, week or month.",
        },
        {
          target: "#timeline-kinds-menu",
          side: "bottom",
          tab: "timeline",
          title: "Choose the kinds",
          text: "Kinds picks what is shown: notes, boards, documents and reminders.",
        },
        {
          target: "#timeline-options-menu",
          side: "bottom",
          tab: "timeline",
          // Below 1100 the view switch folds into Options, and the card before
          // this one already points there (its `or`).
          media: "(min-width: 1100px)",
          title: "Group by time",
          text: "Options groups the timeline by day, week, month or year.",
        },
        {
          target: "#timeline-jump-today",
          side: "bottom",
          tab: "timeline",
          need: "entries", // an empty timeline has no day to jump back to, so no button
          title: "Back to today",
          text: "Today scrolls the timeline back to now.",
          // An empty timeline has no Today button, and the step was dropped mid-section ("3 of 4", then gone).
          or: "#timeline-options-menu",
          orText: "Once the timeline has entries, a Today button joins this bar and scrolls back to now.",
        },
      ],
    },
    {
      id: "reminders",
      label: "Reminders",
      blurb: "Things to be told about later",
      steps: [
        {
          target: "#reminder-magic",
          side: "bottom",
          tab: "reminders",
          title: "Say it in words",
          text: "Type a sentence such as “call mum tomorrow evening” and the time is read from it.",
          // Below 1100 the form is a sheet that New reminder opens (app.js,
          // `openReminderCompose`), so the card points at the door to it.
          or: "#reminders-new",
          orText: "Add a reminder opens the form: type one as a sentence and the time is read from it.",
        },
        {
          target: "#reminder-presets-menu",
          side: "bottom",
          tab: "reminders",
          media: "(min-width: 1100px)",
          title: "Quick set",
          text: "Quick set picks a common time, in an hour or tonight, in one press.",
        },
        {
          target: "#reminder-filter",
          side: "top",
          tab: "reminders",
          title: "Your reminders",
          text: "Everything you have set is listed below. These show what is open, done or all of it.",
        },
        {
          target: "#reminder-view-calendar",
          side: "bottom",
          tab: "reminders",
          title: "Calendar",
          text: "The Timeline's calendar with only your reminders, where one drags to another day.",
          // Below 600 it is a row of the ⋯ (`foldDockActions`).
          or: "#reminders-more-menu",
          orText: "More holds Calendar on a smaller window.",
        },
      ],
    },
    {
      id: "settings",
      label: "Settings",
      blurb: "Appearance, the model and help",
      steps: [
        {
          target: "#settings-search",
          side: "right",
          settings: "appearance",
          title: "Search settings",
          text: "Type what you are after and the matching settings are found for you.",
        },
        {
          target: "#settings-nav-appearance",
          side: "right",
          media: "(min-width: 820px)",
          settings: "appearance",
          title: "Appearance",
          text: "Themes, colours, fonts and the look of every surface.",
        },
        {
          target: "#avatar-buddy-row",
          side: "left",
          settings: "appearance",
          title: "A companion",
          text: "Turn on a small character that keeps its own place and reacts to what you do.",
        },
        {
          target: "#settings-nav-models",
          side: "right",
          media: "(min-width: 820px)",
          settings: "models",
          title: "Models",
          text: "Which local model Atlas runs on, and how to connect one.",
        },
        {
          target: "#settings-nav-help",
          side: "right",
          media: "(min-width: 820px)",
          settings: "help",
          title: "Help and this tour",
          text: "Guides, the welcome and every part of this tour, whenever you want them again.",
        },
        {
          // Below 820 the section list is this one picker (the strip is hidden).
          target: "#settings-nav .settings-jump",
          side: "bottom",
          settings: "appearance",
          media: "(max-width: 819.98px)",
          title: "Every section",
          text: "Pick a section here: Appearance for the look, Models for Atlas, Help for this tour again.",
        },
      ],
    },
    {
      id: "status",
      label: "Status bar",
      blurb: "What the app is doing, and what you can reach from any tab",
      steps: [
        {
          target: "#ai-status",
          side: "top",
          title: "The local model",
          text: "Says whether the model on this computer is ready, working or off. Your notes work without it.",
        },
        {
          target: "#status-more",
          side: "top",
          title: "The rest",
          text: "Commands, the agent, the Guide and the tray are in here. One comes out beside it while it has something to say.",
          or: "#phone-more-btn",
          orText: "The agent and the Guide are in More on a small screen, from any tab.",
        },
        {
          target: "#status-find",
          side: "top",
          title: "Find",
          text: "Search every note, document and file you keep, and the app itself.",
        },
      ],
    },
  ];
  //: **Left part way, taken up where it was left** (L-ui-modernisation-3005: left at step 2 of 4, it began at 1
  //: again). The step is kept as its section and its place in it, which a phone and a desktop both have; it is
  //: taken up by a run of that section, or of the whole tour. Finishing forgets it, and Back reaches the start.
  function tourRemember(run, finished) {
    const at = !finished && run.index && run.steps[run.index]?.sectionId;
    try {
      prefs.set("tourAt", at ? `${at}:${run.index - run.steps.findIndex((s) => s.sectionId === at)}` : "");
    } catch {}
  }

  function tourResumeAt(steps, sectionId) {
    const [at, nth] = String(prefs.get("tourAt", "") || "").split(":");
    if (!at || (sectionId && sectionId !== at && sectionId !== TOUR_SECTIONS[0].id)) return 0;
    const first = steps.findIndex((s) => s.sectionId === at);
    if (first < 0) return 0;
    const inSection = steps.filter((s) => s.sectionId === at).length;
    return first + Math.min(Number(nth) || 0, inSection - 1);
  }

  Object.assign(kit, { TOUR_SECTIONS, tourRemember, tourResumeAt });
})();
