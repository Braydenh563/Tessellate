// avatars-acts.js: the companion's sizes, acts, spells, moods and kinds
// Carved out of avatars.js (L-world-class-914): one wrapped closure that shares `window.AvatarKit` with its siblings.
(() => {
  const K = window.AvatarKit;
  const { NMB_CURVE, isAtlasSeed } = K;
  // --- the companion ----------------------------------------------------------
  //: **A character, not a disc, with somewhere to be on every page** (INBOX
  //: 425 b; the owner: "is there a way to make the corner companion more
  //: lifelike and less a circle just chilling somewhere on the screen?? give
  //: it life", and "set areas are assigned as possible areas for a companion
  //: to sit or chill around while not being in the way on every interface and
  //: page ... hang from a top bar, sit on a bottom bar, walk a top a feature
  //: ... just so I dont move it to one area, and then it is annoying for it
  //: to be there on another page").
  //:
  //: - **The body.** nameMark's face is the head, unchanged; under it a small
  //:   body in the face's own two colours (`nameMarkBuddyBody`): a torso in
  //:   the ground colour, hands in the head's, arms that hang, wave or hold
  //:   on, and legs that stand, dangle or kick.
  //: - **Perches.** Per tab, a short list of named places measured from the
  //:   interface as it is now (`nameMarkBuddyPerches`): sitting on the bottom
  //:   bar, hanging from the top bar's lower edge, standing on a dock or on a
  //:   card's top edge. Each is checked against every control it must never
  //:   cover (`NAME_MARK_BUDDY_NEVER_COVER`, measured with
  //:   getBoundingClientRect), then scored against the text it would hide,
  //:   and the tab's own order of preference breaks the tie. Its pose follows
  //:   the perch.
  //: - **Your spot, per tab.** Dragged somewhere on a tab, it stays there on
  //:   that tab (`nm-buddy-spots`, per tab); the other tabs keep choosing.
  //:   Dropped just above a surface it lands on it; dropped under the top bar
  //:   it hangs from it.
  //: - **Life, with one timer.** Between behaviours nothing runs: one
  //:   `setTimeout` at a time picks the next (look around, blink, glance at
  //:   the pointer, stretch, hop, kick its legs, swing, a yawn when you have
  //:   been idle a while, sleep after three minutes), and each is a class the
  //:   CSS acts out on transforms. The app's events cue the rest: typing near
  //:   it makes it watch, a chat turn makes it think, a saved note makes it
  //:   cheer. Nothing runs while the window is hidden or the app is locked,
  //:   and reduced motion or Avatar animation Off keeps it still: it simply
  //:   appears at its perch.
  const NMB_W = 64;
  const NMB_H = 92;
  const NMB_HEAD = 52;
  //: Where the body meets a ledge, from the top of its box: sitting puts the
  //: seat on the edge, standing the soles, hanging the tops of the hands (the
  //: middle of them, 5, left half of each behind the bar: L-general-8510).
  const NMB_SEAT = 72;
  const NMB_FEET = 90;
  const NMB_GRIP = 0;
  //: Hanging, the character drops this far below its box's top (the CSS's
  //: `top: 12px` on `.nm-buddy-char`) so its arms show between the ledge and
  //: its head; the hands are drawn this far above the drawing's top.
  const NMB_DROP = 12;
  const NMB_GUTTER = 12;
  //: Away from the keyboard: drowsy at three minutes, asleep at eight.
  const NMB_DROWSY_MS = 3 * 60 * 1000;
  const NMB_SLEEP_MS = 8 * 60 * 1000;
  const NMB_YAWN_MS = 45 * 1000;

  //: What it must never stand in front of. Controls by role and by kind, the
  //: chat's composer, the floating buttons that share its corners, toasts,
  //: dialogs and open menus.
  const NAME_MARK_BUDDY_NEVER_COVER = [
    "a[href]", "button", "input:not([type='hidden'])", "select", "textarea", "summary", "label",
    "[role='button']", "[role='tab']", "[role='link']", "[role='menuitem']", "[role='option']",
    "[role='switch']", "[role='slider']", "[role='checkbox']", "[contenteditable='true']",
    ".cm-editor", ".dock-fab", ".scroll-top.visible", ".chat-jump-latest:not(.hidden)",
    ".toast", ".modal-card", ".action-menu", "video", "iframe",
  ].join(", ");

  //: The order each tab prefers its perches in **for a visit** (INBOX 1674: a resting cat
  //: takes the window's hang and bar first, `nmb.restOrder`). **The page's own panels
  //: first, on every tab** (round 7, INBOX 430, the owner: "perch and ride
  //: on UI elements on every tab and scroll with them, as it does on the
  //: Dashboard"). Measured before (companiontabs.js, 1440 by 900, a fresh
  //: visit): every tab put it on a window bar, hanging from the top one on
  //: the dashboard, notes and chat, standing on the bottom one on the other
  //: five, where it never moved with the page. A card, a dock or the
  //: underside of a panel is something to ride; the window's bars are the
  //: fallback when every panel is full of controls or words. The toolbar
  //: (`dock`) leads where the page is one big canvas (the graph) or a list
  //: under a toolbar (notes, the library, documents).
  const NAME_MARK_BUDDY_ORDER = {
    dashboard: ["card", "dock", "under", "hang", "bar"],
    notes: ["dock", "card", "under", "hang", "bar"],
    chat: ["dock", "card", "under", "hang", "bar"],
    graph: ["dock", "card", "bar", "hang"],
    library: ["dock", "card", "under", "hang", "bar"],
    documents: ["dock", "card", "under", "bar", "hang"],
    timeline: ["card", "dock", "under", "bar", "hang"],
    reminders: ["card", "under", "dock", "hang", "bar"],
  };

  //: **Its behaviours, as a small game AI** (the owner: "more diverse
  //: movement and actions, maybe they hang from the roof like a sloth or
  //: with one hand or from their feet, maybe they are shy and hiding with
  //: their eyes peeking behind some ui panels ... just like a game ai").
  //: A weighted pick, one decision every 4 to 12 seconds from the one timer:
  //: `ms` is how long a behaviour runs, `w` its base weight, `cool` how long
  //: before it may run again, `poses` where it makes sense (`legs: "out"`
  //: only with its legs over the edge, `edge: "top"` only on a panel's top
  //: edge, which is what it hides behind to peek). `nameMarkBuddyDecide`
  //: multiplies the weights by the moment: how long since you last did
  //: anything, the hour, what the app just did, and the character's own mood
  //: and species (`NAME_MARK_BUDDY_MOODS`, `NAME_MARK_BUDDY_KINDS`). A weight
  //: of 0 is a behaviour only an event starts.
  const NAME_MARK_BUDDY_ACTS = {
    blink: { ms: 700, w: 3, cool: 5000, poses: ["stand", "sit", "hang", "float", "lean"] },
    look: { ms: 2600, w: 3, cool: 12000, poses: ["stand", "sit", "hang", "float", "lean"] },
    turn: { ms: 3400, w: 2, cool: 14000, poses: ["stand", "sit", "float", "lean"] },
    glance: { ms: 1800, w: 2, cool: 8000, poses: ["stand", "sit", "hang", "float", "lean"] },
    stretch: { ms: 1600, w: 1, cool: 45000, poses: ["stand", "sit", "float"] },
    yawn: { ms: 2200, w: 0, cool: 40000, poses: ["stand", "sit", "hang", "float", "lean"] },
    nap: { ms: 30000, w: 0, cool: 150000, poses: ["stand", "sit", "hang", "float", "lean"] },
    hop: { ms: 800, w: 0.5, cool: 20000, poses: ["stand", "float"] },
    wave: { ms: 2600, w: 1, cool: 30000, poses: ["stand", "sit", "float", "lean"] },
    scratch: { ms: 3200, w: 1, cool: 30000, poses: ["stand", "sit", "hang", "lean"] },
    dangle: { ms: 6000, w: 5, cool: 5000, poses: ["sit"], legs: "out" },
    kick: { ms: 1600, w: 2, cool: 12000, poses: ["sit"], legs: "out" },
    peek: { ms: 14000, w: 2, cool: 70000, poses: ["sit", "stand"], edge: "top" },
    //: The same hiding from a panel's SIDE edge, leaning on it: it slides sideways behind the panel, eyes over the edge.
    peekside: { ms: 12000, w: 1.5, cool: 70000, poses: ["lean"], edge: "side" },
    swing: { ms: 2600, w: 3, cool: 8000, poses: ["hang"] },
    sloth: { ms: 9000, w: 2, cool: 30000, poses: ["hang"] },
    onehand: { ms: 4200, w: 2, cool: 20000, poses: ["hang"] },
    feet: { ms: 7000, w: 1, cool: 45000, poses: ["hang"] },
    emerge: { ms: 800, w: 0, cool: 0, poses: ["sit", "stand", "lean"] },
    //: **Peeking down from under a bar** (the owner: "is there a peak half
    //: hidden animation for the companion like with the bottom bar for the top
    //: bar as well?"). The mirror of `peek`: hanging from the top bar (or a
    //: panel's underside), it pulls itself up out of sight behind the edge,
    //: turns over there, and lets its head down under the edge upside down,
    //: eyes first, and stays so; `peekback` takes it up and down again to hang.
    //: Everything above the edge is clipped (the CSS, `nmb-act-peekdown`), so
    //: what is hidden is behind the bar, not over it.
    peekdown: { ms: 9000, w: 1.5, cool: 60000, poses: ["hang"] },
    peekback: { ms: 1500, w: 0, cool: 0, poses: ["hang"] },
    //: **Settling in with a thing of its own** (the owner, 2026-09-27: "new
    //: companion states with simple props, for example lying down and
    //: sleeping, reading, sitting on a beanbag, pulling out a chair and
    //: sitting, face palming, and other gestures, each with smooth transitions
    //: in and out"). Each prop is drawn once, in the companion's own box, and
    //: shown by its act's class (`nameMarkBuddyScene`, the CSS's `.nms-*`):
    //: it eases in, the body eases into it after, and on the way out the body
    //: gets up first and the prop goes after (`nmb-unwind`). Only on a flat
    //: place (standing on a card or a bar) for the ones that need the floor.
    lie: { ms: 26000, w: 0.8, cool: 240000, poses: ["stand"] },
    read: { ms: 20000, w: 1, cool: 150000, poses: ["stand", "sit", "float"] },
    beanbag: { ms: 22000, w: 0.8, cool: 200000, poses: ["stand"] },
    chair: { ms: 20000, w: 0.8, cool: 200000, poses: ["stand"] },
    facepalm: { ms: 2600, w: 0.5, cool: 90000, poses: ["stand", "sit", "float", "lean"] },
    shrug: { ms: 1900, w: 0.8, cool: 60000, poses: ["stand", "sit", "float", "lean"] },
    tilt: { ms: 5000, w: 1.5, cool: 25000, poses: ["stand", "sit", "float"] },
    cheer: { ms: 1300, w: 0, cool: 0, poses: ["stand", "sit", "hang", "float", "lean"] },
    startle: { ms: 700, w: 0, cool: 0, poses: ["stand", "sit", "hang", "float", "lean"] },
    land: { ms: 450, w: 0, cool: 0, poses: ["stand", "sit", "float"] },
    shift: { ms: 1800, w: 2, cool: 9000, poses: ["stand", "sit", "lean"] },
    wake: { ms: 1400, w: 0, cool: 0, poses: ["stand", "sit", "hang", "float", "lean"] },
    bell: { ms: 3000, w: 0, cool: 0, poses: ["stand", "sit", "hang", "float", "lean"] },
    carry: { ms: 2400, w: 0, cool: 0, poses: ["stand", "sit", "hang", "float", "lean"] },
    lantern: { ms: 3000, w: 0, cool: 0, poses: ["stand", "sit", "hang", "float", "lean"] },
    hide: { ms: 3600, w: 0, cool: 0, poses: ["stand", "sit", "hang", "float", "lean"] },
    wiggle: { ms: 1400, w: 0, cool: 0, poses: ["stand", "sit", "hang", "float", "lean"] },
    //: Pleased with a piece of work the app finished (`nameMarkBuddyWork`).
    nod: { ms: 1200, w: 0, cool: 0, poses: ["stand", "sit", "hang", "float", "lean"] },
    //: **Small things a body does** (INBOX 1429, the owner: "more varied
    //: biological actions", "a companion, not something that distracts"): quiet,
    //: on the body alone, in the lazy sheet that comes with companion-travel.js
    //: (`lazy`: not picked until it is here).
    shake: { ms: 1200, w: 1, cool: 90000, poses: ["stand", "sit", "float"], lazy: true, generated: true },
    groom: { ms: 3200, w: 1.5, cool: 70000, poses: ["stand", "sit"], lazy: true, generated: true },
    sniff: { ms: 2400, w: 1, cool: 60000, poses: ["stand", "float"], lazy: true, generated: true },
    sigh: { ms: 2800, w: 1.5, cool: 60000, poses: ["stand", "sit", "float", "lean"], lazy: true },
    //: What this figure can do that no other can: Thor's lightning, a ghost fading (`nmb.micro.trick`, avatars-micro.js, which draws it).
    trick: { ms: 2800, w: 1.2, cool: 150000, poses: ["stand", "sit", "float"], generated: true },
  };

  //: The sudden or large acts the calm budget holds back
  //: (`nameMarkBuddyCalmAllows`), and the acts with no face of their own
  //: (`nameMarkBuddyAct` eases a face back only after the others).
  const NMB_LOUD_ACTS = ["glide", "climb", "hop", "wave", "cheer", "startle", "wiggle", "kick", "swing", "stretch", "facepalm", "shrug", "scratch", "peekdown", "onehand", "feet", "carry", "lantern", "pushups", "weights", "dance", "game", "trick"];
  const NMB_LOUD_GAP_MS = 75000;
  const NMB_FACELESS_ACTS = ["blink", "look", "glance", "turn", "land", "shift", "emerge", "shake", "groom", "sniff", "sigh", "trick"];

  //: **At rest, a stance of its own** (INBOX 430, the owner: "more stances,
  //: with Atlas's masculine and feminine looks each getting their own (e.g.
  //: arms folded or a hand on the hip for masculine, a sway or clasped hands
  //: for feminine), used at rest"). Long, quiet acts, only standing or
  //: floating, only for Atlas and only in the look named: the arms ease into
  //: them (the pose transition) and out again when the act ends, and the sway
  //: is the figure's box on the compositor. **Hands on the hips, not arms
  //: folded** (INBOX 1402, the owner: "a bored or grumpy gangster with its
  //: facial expressions and arm positioning"): folded across the chest for
  //: 16s at a time was the sulk; both hands to the hips is the same at-ease
  //: stance, open.
  const NMB_STANCES = {
    hips: { ms: 16000, w: 1.4, cool: 40000, poses: ["stand", "float"], look: "masculine" },
    hip: { ms: 14000, w: 1.4, cool: 40000, poses: ["stand"], look: "masculine" },
    clasp: { ms: 16000, w: 1.4, cool: 40000, poses: ["stand", "float"], look: "feminine" },
    sway: { ms: 14000, w: 1.4, cool: 40000, poses: ["stand", "float"], look: "feminine" },
  };
  Object.assign(NAME_MARK_BUDDY_ACTS, NMB_STANCES);
  //: **Atlas's own acts** (Brief 88, the owner: "more behaviours and
  //: actions especially for atlas"). Three were drawn for it in round 3
  //: (`nmb-act-juggle`, `-map`, `-meditate`: their arms, props and loops are
  //: in the CSS, and the rig knows them as gestures) and never given a row
  //: here, so nothing ever played them. Now it juggles three of its stars,
  //: reads its star map, and floats cross-legged a while; only Atlas.
  const NMB_ATLAS_ACTS = {
    juggle: { ms: 5400, w: 1.2, cool: 90000, poses: ["stand", "float"], atlas: true },
    map: { ms: 6000, w: 1, cool: 120000, poses: ["stand", "sit", "float"], atlas: true },
    meditate: { ms: 12000, w: 0.8, cool: 180000, poses: ["float"], atlas: true },
    //: Three still ones (L-general-8500), started by an event (a weight of 0 stays 0): a thank-you bow, a hand to the ear, a contented bask.
    bow: { ms: 2200, w: 0, cool: 600000, poses: ["stand", "float"], atlas: true },
    listen: { ms: 3000, w: 0.3, cool: 240000, poses: ["stand", "sit", "float"], atlas: true },
    bask: { ms: 5000, w: 0, cool: 300000, poses: ["stand", "float"], atlas: true },
  };
  Object.assign(NAME_MARK_BUDDY_ACTS, NMB_ATLAS_ACTS);
  //: **The desk's doings, now the app's too** (INBOX 1696 v, the owner: "I want
  //: the desktop companion to be just as good as the in-app one and vice
  //: versa"; the catalogue's `act.*` rows, `docs/roadmap/agent-remaining/atlascat-1108.md`
  //: Batch D). Each is a pose of its own, not a generic one: the eyes on the
  //: prop, the arms holding or moving it over several beats, a lean, the tail
  //: and the face set for it (atlas-lazy.css, `atl-ds-*`); the props are
  //: drawn in the rig (`atlasHandProps.desk`). Each is built on both sides, so the
  //: catalogue sets its length (the middle of the desk's range: minutes for
  //: tea, fishing, a nap) and weight (`nmb.cat.apply`) and its loops run until
  //: it ends; the picker's weighted choice and the never-the-last-five rule
  //: apply as to every act. Only Atlas.
  Object.assign(NAME_MARK_BUDDY_ACTS, {
    pushups: { ms: 11000, w: 0.8, cool: 180000, poses: ["stand"], atlas: true, desk: true },
    weights: { ms: 11000, w: 0.8, cool: 180000, poses: ["stand"], atlas: true, desk: true },
    tea: { ms: 141000, w: 1.2, cool: 300000, poses: ["stand", "sit"], atlas: true, desk: true },
    snack: { ms: 8000, w: 2, cool: 120000, poses: ["stand", "sit"], atlas: true, desk: true },
    fish: { ms: 255000, w: 1.2, cool: 600000, poses: ["stand", "sit"], atlas: true, desk: true },
    journal: { ms: 190000, w: 1.2, cool: 420000, poses: ["stand", "sit"], atlas: true, desk: true },
    stars: { ms: 213000, w: 1.2, cool: 480000, poses: ["stand", "sit"], atlas: true, desk: true },
    blanket: { ms: 270000, w: 1.2, cool: 600000, poses: ["stand", "sit"], atlas: true, desk: true },
    plant: { ms: 140000, w: 1, cool: 480000, poses: ["stand"], atlas: true, desk: true },
    puzzle: { ms: 7000, w: 1.5, cool: 150000, poses: ["stand", "sit"], atlas: true, desk: true },
    //: Batch D3: the desk's short gestures, 1 to 4 s each, no prop (`atl-ds-*` in atlas-lazy.css): a nod along (`agree`: the
    //: idle one; `nod` stays the app's thanks for finished work), a little dance, posing proud, a look down, tiptoeing.
    agree: { ms: 1200, w: 2, cool: 60000, poses: ["stand", "sit"], atlas: true, desk: true },
    dance: { ms: 3600, w: 1, cool: 120000, poses: ["stand"], atlas: true, desk: true },
    proud: { ms: 2500, w: 1, cool: 90000, poses: ["stand"], atlas: true, desk: true },
    lookdown: { ms: 2500, w: 2, cool: 60000, poses: ["stand", "sit"], atlas: true, desk: true },
    tiptoe: { ms: 2600, w: 2, cool: 60000, poses: ["stand"], atlas: true, desk: true },
    //: INBOX 1710, 1711: a sneeze, a hiccup, a hug round itself and a foot tap, each the desk's too (`atl-ds-*`, atlas-lazy.css).
    sneeze: { ms: 1300, w: 0.8, cool: 240000, poses: ["stand"], atlas: true, desk: true },
    hiccup: { ms: 3000, w: 0.6, cool: 300000, poses: ["stand"], atlas: true, desk: true },
    hug: { ms: 4500, w: 1, cool: 150000, poses: ["stand", "sit"], atlas: true, desk: true },
    tap: { ms: 3000, w: 1.5, cool: 120000, poses: ["stand"], atlas: true, desk: true },
    //: INBOX 1710, 1711: chasing a firefly, a little star pile counted, a nap curled on a note card and a wave at the pointer, each the desk's too.
    firefly: { ms: 4500, w: 1.2, cool: 240000, poses: ["stand"], atlas: true, desk: true },
    starpile: { ms: 6000, w: 1, cool: 240000, poses: ["stand", "sit"], atlas: true, desk: true },
    cardnap: { ms: 9000, w: 0.8, cool: 300000, poses: ["sit"], atlas: true, desk: true },
    wavepointer: { ms: 2400, w: 1.2, cool: 150000, poses: ["stand"], atlas: true, desk: true },
    //: L-general-743: a shudder that settles, a rub of the eyes and a nod-off with a start awake, each the desk's too (`atl-ds-*`, atlas-lazy.css).
    shudder: { ms: 1800, w: 0.3, cool: 300000, poses: ["stand"], atlas: true, desk: true },
    rubeyes: { ms: 2200, w: 0.3, cool: 240000, poses: ["stand", "sit"], atlas: true, desk: true },
    nodoff: { ms: 4000, w: 0.25, cool: 300000, poses: ["stand", "sit"], atlas: true, desk: true },
    //: E5 (OPEN.md Tier E): the desk's dinner, bubbles and knitting; the hour weights come from the catalogue (`day`).
    dinner: { ms: 25000, w: 3, cool: 420000, poses: ["stand", "sit"], atlas: true, desk: true },
    bubbles: { ms: 9500, w: 1.2, cool: 180000, poses: ["stand"], atlas: true, desk: true },
    knit: { ms: 45000, w: 1, cool: 420000, poses: ["stand", "sit"], atlas: true, desk: true },
    //: L178: the catalogue's idle acts neither companion had (`act.cloud_pillow` and the rest); the hour weights are its `day`.
    cloudpillow: { ms: 30000, w: 1.2, cool: 360000, poses: ["stand", "sit"], atlas: true, desk: true },
    plane: { ms: 5000, w: 1.2, cool: 180000, poses: ["stand"], atlas: true, desk: true },
    conduct: { ms: 6000, w: 1, cool: 200000, poses: ["stand"], atlas: true, desk: true },
    sketch: { ms: 30000, w: 1, cool: 360000, poses: ["stand", "sit"], atlas: true, desk: true },
    kneel: { ms: 5000, w: 1, cool: 180000, poses: ["stand"], atlas: true, desk: true },
    leanedge: { ms: 16000, w: 1.5, cool: 240000, poses: ["stand"], atlas: true, desk: true },
    tailchase: { ms: 3200, w: 1.2, cool: 180000, poses: ["stand"], atlas: true, desk: true },
    tailstretch: { ms: 3000, w: 1.5, cool: 150000, poses: ["stand"], atlas: true, desk: true },
    balance: { ms: 6000, w: 1, cool: 240000, poses: ["stand"], atlas: true, desk: true },
    skyfloat: { ms: 24000, w: 1, cool: 360000, poses: ["stand"], atlas: true, desk: true },
    //: Batch D4: the desk's small projects: a daydream (a thought bubble), pacing, making up a game (sparks), tinkering
    //: (a gear and a spanner) and dusting off (motes). The daydream is quiet and long; the game is loud.
    daydream: { ms: 35000, w: 1.5, cool: 300000, poses: ["stand", "sit"], atlas: true, desk: true },
    pace: { ms: 4000, w: 1.5, cool: 90000, poses: ["stand"], atlas: true, desk: true },
    game: { ms: 3000, w: 1.5, cool: 120000, poses: ["stand"], atlas: true, desk: true },
    tinker: { ms: 4000, w: 1.5, cool: 120000, poses: ["stand", "sit"], atlas: true, desk: true },
    dust: { ms: 1250, w: 1, cool: 90000, poses: ["stand"], atlas: true, desk: true },
  });
  //: **Presence spells in the app** (L152 A4, the desk's `presence.SPELLS`, `tests/test_presence_spells_app_l152.py` holds the
  //: two together): the quiet long ones (tea, a journal, fishing, the stars, a blanket nap, knitting, a plant) suit an hour
  //: span, last a few minutes within a range and are likelier in their moods (x1.6), as on the desk. `spell` is the desk's name
  //: for it, `hours` is [from, to) wrapping midnight, `sec` the least and most seconds. The app's `read` stays its short look
  //: at a book and `map` its short look at a map; the desk's reading and map spells have no counterpart here.
  const NMB_SPELLS = {
    tea: { spell: "tea", hours: [5, 16], sec: [120, 270], moods: ["sleepy", "content"] },
    journal: { spell: "doodle", hours: [9, 20], sec: [120, 360], moods: ["curious", "happy"] },
    fish: { spell: "fish", hours: [14, 22], sec: [180, 480], moods: ["sleepy", "bored"] },
    stars: { spell: "stars", hours: [19, 4], sec: [150, 420], moods: ["curious", "sleepy"] },
    blanket: { spell: "doze", hours: [21, 6], sec: [180, 480], moods: ["sleepy"] },
    knit: { spell: "knit", hours: [13, 22], sec: [120, 300], moods: ["content", "curious"] },
    plant: { spell: "plant", hours: [0, 24], sec: [100, 220], moods: ["happy", "proud"] },
  };
  //: The weight factor a spell has at this hour and mood: 0 out of its hours, 1.6 in one of its moods, else 1.
  function nameMarkBuddySpellFactor(act, hour, mood) {
    const sp = NMB_SPELLS[act];
    if (!sp) return 1;
    const [from, to] = sp.hours;
    const inside = from < to ? hour >= from && hour < to : hour >= from || hour < to;
    return !inside ? 0 : sp.moods.includes(mood) ? 1.6 : 1;
  }
  //: How long this one lasts (ms), anywhere in the spell's range.
  function nameMarkBuddySpellMs(act, roll = Math.random()) {
    const [lo, hi] = NMB_SPELLS[act].sec;
    return Math.round((lo + (hi - lo) * roll) * 1000);
  }
  //: **A thrown companion drops what it holds** (L145, the desk's `extras.GRABBED`, `props.TIP_PROPS`): the acts whose prop is in
  //: its hands. Grabbed in one of them, the prop lies tipped over beside it for `NMB_THROW.tip` once it has landed
  //: (`companionThrowTip`, companion-throw.js; `nmb-tip-<act>` in atlas-lazy.css), then goes.
  const NMB_TIP_ACTS = ["tea", "snack", "fish", "journal", "plant", "dinner", "bubbles", "weights", "tinker"];
  //: **More ways to be somewhere** (INBOX 1681, the owner: "positions like how
  //: atlas and regular companions look sitting or crouching down, lying down,
  //: floating, walking, gliding, lounging, climbing, hanging, resting"). Each is
  //: an act of the decide pick above, in the poses it suits, with three drawn
  //: variants (`NMB_VARIANTS`, `data-variant`, never the last): a crouch (a squat,
  //: weight on one foot, arms round the knees), a lounge on a seat (propped on a
  //: hand, a knee up, chin on a hand), a rest (weight shifted, arms behind the
  //: head, hands behind the back), a glide and a drift in the air (streamlined,
  //: arms out, banking; legs crossed, knees tucked, on its back) and a climb
  //: while hanging (a reach, the other reach, a pull-up). In the lazy sheet
  //: that comes with companion-travel.js (`lazy`); the CSS poses its limbs and
  //: Atlas's lower body takes a pose of its own (`ATLAS_LOWER_STATES`).
  Object.assign(NAME_MARK_BUDDY_ACTS, {
    crouch: { ms: 8000, w: 1.2, cool: 60000, poses: ["stand"], lazy: true },
    lounge: { ms: 14000, w: 1.6, cool: 70000, poses: ["sit"], lazy: true },
    rest: { ms: 11000, w: 1.6, cool: 50000, poses: ["sit", "stand", "lean"], lazy: true },
    glide: { ms: 6000, w: 1.4, cool: 50000, poses: ["float"], lazy: true },
    drift: { ms: 12000, w: 1.4, cool: 60000, poses: ["float"], lazy: true },
    climb: { ms: 5200, w: 1.5, cool: 40000, poses: ["hang"], lazy: true },
  });

  //: **Behaviour** (INBOX 430, L-general-3388): Calm (the default) makes only these unprompted, and only while you
  //: are about; Still, none; a kept Fewer, the gestures a third as likely; Lively, as they were. What you start (a poke, a cheer at a
  //: streak, a reaction) is never reduced: those have no weight here.
  const NMB_QUIET_ACTS = ["blink", "look", "glance", "turn", "yawn", "nap", "dangle", "shift", "tilt", "lounge", "rest", "drift", "journal", "stars", "blanket", "cardnap", "daydream", "knit", ...Object.keys(NMB_STANCES)];
  //: **Each of its doings can be turned off** (the owner, 2026-09-27: "Every
  //: companion feature must be togglable in Settings"). Appearance >
  //: Companion > What it does (`mountBuddyActivities`): one switch a row, kept
  //: in this browser as the list of the ones turned off. A row may stand for a
  //: few acts that are one idea (its hanging tricks). What is off is never
  //: picked on its own; a cue that asks for it (a bell, a saved note) still
  //: plays, since that is it answering you.
  const NMB_ACTIVITIES = [
    ["wave", "Wave", ["wave"]],
    ["hop", "Hop and stretch", ["hop", "stretch"]],
    ["peek", "Peek from behind a panel", ["peek", "peekside"]],
    ["peekdown", "Peek down from under the top bar", ["peekdown"]],
    ["legs", "Swing its legs over an edge", ["dangle", "kick"]],
    ["hang", "Hanging tricks", ["swing", "sloth", "onehand", "feet"]],
    ["stances", "Stances at rest", Object.keys(NMB_STANCES)],
    ["poses", "Settle into other poses (crouch, lounge, rest, drift)", ["crouch", "lounge", "rest", "drift"]],
    ["glide", "Glide through the air and climb while hanging", ["glide", "climb"]],
    ["atlas", "Atlas juggles stars, reads its map, meditates, bows, listens and basks", [...Object.keys(NMB_ATLAS_ACTS), "toss"]],
    ["desk", "Atlas and your companion do the desk companion's routines: workouts, tea, dinner, fishing, a journal, knitting, bubbles, a paper plane, a sketch, a nap, a plant, a puzzle, small gestures and projects", Object.keys(NAME_MARK_BUDDY_ACTS).filter((act) => NAME_MARK_BUDDY_ACTS[act].desk)],
    ["trick", "Do a trick of its own (sparks from a wand, a ghost fading, a splash)", ["trick"]],
    ["think", "Stop to think, or sigh", ["ponder", "sigh"]],
    ["lie", "Lie down for a nap", ["lie"]],
    ["read", "Read a book", ["read"]],
    ["beanbag", "Sink into a beanbag", ["beanbag"]],
    ["chair", "Pull up a chair", ["chair"]],
    ["facepalm", "Face palm", ["facepalm"]],
    ["shrug", "Shrug", ["shrug"]],
    ["tilt", "Lean to one side now and then", ["tilt"]],
    ["emotes", "Little emotes (a question mark, a sparkle, a sweat drop)", ["emote"]],
    ["nightcap", "A night cap when it naps", ["nightcap"]],
    ["ride", "Ride something to get somewhere far (a broom, a board, a wave, by who it is)", ["ride"]],
    ["wander", "Wander off now and then, and come back", ["wander"]],
    ["come", "Come over to you after a few minutes apart", ["come"]],
    ["afield", "Go out for a while now and then", ["afield"]],
    ["rub", "Lean into a rub or a pat, giggle at a tickle, sneeze at a boop (the pointer on it)", ["rub", "tickle", "boop", "pat"]],
    ["flip", "Turn upside down when shaken while carried, twirl at a fast swipe", ["flip", "twirl"]],
    ["remark", "Say something from your notes now and then", ["remark"]],
    ["habits", "Little habits and reactions (a search that finds nothing, a fast pointer, a long carry)", ["habits"]],
  ];
  //: **Tea, the stars and knitting on the plain figures too** (L-chat-915): these three also have a prop of their own on the
  //: generated figures and the one made from the person's name mark (`nmp-mug`, `nmp-skyline`, `nmp-knitting`,
  //: avatars-draw-held.js), so `plain` lifts the Atlas-only gate for them; the weights are the same table's.
  for (const act of ["tea", "stars", "knit"]) NAME_MARK_BUDDY_ACTS[act].plain = true;
  function nameMarkBuddyActivitiesOff() {
    try {
      return new Set((prefs.get("avatar-buddy-acts-off", null) || "").split(",").filter(Boolean));
    } catch (e) {
      return new Set();
    }
  }
  function nameMarkBuddyActOff(act, off = nameMarkBuddyActivitiesOff()) {
    return NMB_ACTIVITIES.some(([key, , acts]) => off.has(key) && acts.includes(act));
  }
  //: What the CSS needs to know of the switches (the night cap is a style).
  function nameMarkBuddyToggles(buddy) {
    buddy.classList.toggle("nmb-cap-off", nameMarkBuddyActOff("nightcap"));
  }
  //: Plays one emote by its head: popped up, drifted and faded, the
  //: compositor's. Not for Atlas (its own are its drawing's), not when still,
  //: not when switched off.
  function nameMarkBuddyEmote(kind) {
    const buddy = document.getElementById("nm-buddy");
    const box = buddy?.querySelector(".nmb-emote");
    if (!box || typeof box.animate !== "function" || nameMarkBuddyStill() || nameMarkBuddyActOff("emote")) return;
    if (isAtlasSeed(buddy.dataset.seed || "") || reducedMotionWanted()) return;
    const el = K.nameMarkBuddyEmoteDraw(kind);
    if (!el) return;
    //: One sign at a time: a new one takes the last one's place.
    box.replaceChildren(el);
    el.animate([
      { opacity: 0, transform: "translate(0, 4px) scale(0.6)" },
      { opacity: 1, transform: "translate(0, 0) scale(1.1)", offset: 0.18 },
      { opacity: 1, transform: "translate(1px, -3px) scale(1)", offset: 0.4 },
      { opacity: 1, transform: "translate(2px, -7px) scale(1)", offset: 0.8 },
      { opacity: 0, transform: "translate(3px, -10px) scale(0.95)" },
    ], { duration: 1600, easing: NMB_CURVE.out }).finished.then(() => el.remove(), () => el.remove());
  }

  //: How it behaves (Settings, Companion): "calm" (the default, the owner, 2026-12-22), "normal" (Lively) or "off" (Still).
  //: "fewer", the default before it, is kept for whoever chose it.
  function nameMarkBuddyActions() {
    try {
      return prefs.get("avatar-buddy-actions", null) || "calm";
    } catch (e) {
      return "calm";
    }
  }
  //: **Calm or Still and left alone, it rests** (L-general-3388: on an untouched page it read the layout 2,400 times in 50 s):
  //: no act, no pacer beat, and one look at its perch a minute. Input, a reaction or its large view ends it.
  const NMB_REST_AFTER_MS = 5000;
  function nameMarkBuddyAtRest(now = Date.now()) {
    return ["calm", "off"].includes(nameMarkBuddyActions()) && !nmb.visit && now - nmb.lastInput > NMB_REST_AFTER_MS;
  }

  //: How a character's mood leans its choices (multipliers on the weights).
  const NAME_MARK_BUDDY_MOODS = {
    sleepy: { yawn: 3, nap: 3, sloth: 3, hop: 0.3 },
    sick: { yawn: 2, nap: 2, hop: 0.3, kick: 0.5 },
    drunk: { sloth: 2, swing: 2, hop: 0.5 },
    excited: { hop: 2.5, wave: 2, kick: 2 },
    happy: { hop: 1.5, wave: 1.5, dangle: 1.5 },
    laughing: { hop: 2, kick: 2 },
    cute: { wave: 2, peek: 1.5, peekdown: 1.5, dangle: 1.5 },
    uwu: { wave: 2, peek: 2 },
    love: { wave: 2, glance: 2 },
    nervous: { peek: 3, peekdown: 2.5, look: 2, hop: 0.5 },
    sad: { peek: 2, nap: 1.5, hop: 0.3 },
    confused: { look: 2, scratch: 3 },
    sly: { peek: 2.5, peekdown: 2, feet: 2, onehand: 2 },
    evil: { peek: 2, feet: 2.5 },
    cool: { onehand: 2.5, feet: 1.5, turn: 2 },
    dramatic: { stretch: 2.5, wave: 2 },
    starstruck: { hop: 2, glance: 2 },
    serious: { hop: 0.4, kick: 0.5 },
    unimpressed: { turn: 2, yawn: 2 },
    hungry: { scratch: 1.5, look: 1.5 },
  };

  //: And its species.
  const NAME_MARK_BUDDY_KINDS = {
    sloth: { sloth: 5, nap: 2, hop: 0.2 },
    monkey: { onehand: 3, feet: 2, swing: 2 },
    bat: { feet: 6 },
    cat: { stretch: 3, nap: 2, peek: 2 },
    owl: { look: 3 },
    bunny: { hop: 3 },
    frog: { hop: 3 },
    koala: { sloth: 3, nap: 2 },
    hedgehog: { peek: 3 },
    mouse: { peek: 3 },
    ghost: { peek: 2 },
    //: The wider wardrobe's kinds (L-general-8500): each leans to what its animal, or its story, is known for.
    dog: { wave: 2, sniff: 3, hop: 1.5 },
    fox: { peek: 2, stretch: 1.5, trick: 1.3 },
    redpanda: { lounge: 2, scratch: 2, nap: 1.5 },
    otter: { lounge: 2, nap: 1.5, trick: 1.5, wave: 1.5 },
    seal: { lounge: 3, wave: 2, nap: 1.5 },
    turtle: { look: 2, rest: 2, hop: 0.2, peek: 2 },
    squirrel: { look: 2.5, scratch: 2, hop: 2 },
    fennec: { look: 2.5, tilt: 2, peek: 2 },
    snowleopard: { stretch: 3, lounge: 2, peek: 1.5 },
    parrot: { wave: 2, tilt: 3, look: 2 },
    robot: { ponder: 2, look: 2, yawn: 0.2, sigh: 0.3, trick: 1.6 },
    mushroom: { rest: 2.5, sigh: 1.5, trick: 1.5 },
    cactus: { rest: 2, hop: 0.3, stretch: 2 },
    cloud: { drift: 3, sigh: 2, trick: 2 },
    jellyfish: { drift: 3, sway: 2, trick: 1.6 },
    snowman: { wave: 2, rest: 1.5, trick: 1.6 },
    pumpkin: { peek: 2.5, trick: 2 },
    slime: { hop: 2, lounge: 2, trick: 2 },
    forestspirit: { look: 2, rest: 2, daydream: 2 },
    voltling: { hop: 2, kick: 2, trick: 2.2 },
    emberling: { hop: 1.6, wave: 1.6, trick: 2 },
    leafling: { daydream: 2, rest: 1.6, trick: 1.6 },
    tideling: { hop: 1.6, dangle: 2, trick: 2 },
    dragon: { stretch: 2, nap: 1.5, trick: 2 },
    phoenix: { stretch: 2.5, trick: 2 },
    unicorn: { hop: 1.5, turn: 2, trick: 1.8 },
    anubis: { turn: 2, look: 2, hop: 0.4 },
    kitsune: { peek: 2, turn: 2, trick: 2 },
    griffin: { stretch: 2.5, look: 2, turn: 1.5 },
    oni: { kick: 2, facepalm: 2, trick: 2 },
    jackalope: { hop: 3, look: 2 },
    golem: { rest: 3, hop: 0.2, sigh: 1.5, trick: 1.5 },
    faun: { hop: 2, dangle: 2, wave: 1.5 },
    pegasus: { stretch: 2.5, hop: 1.5, trick: 1.6 },
    moonrabbit: { hop: 2.5, stars: 2, trick: 1.6 },
    kraken: { peek: 3, trick: 1.8 },
  };
  //: What a costume brings out, on top of the kind under it: the clothes make the habits.
  const NAME_MARK_BUDDY_COSTUMES = {
    wizardpupil: { read: 3, trick: 2 }, oldwizard: { read: 2.5, ponder: 2.5, trick: 2 }, merlin: { ponder: 2.5, stars: 2, trick: 2 }, monstertrainer: { look: 2, hop: 1.6, trick: 1.6 },
    villageninja: { peek: 3, trick: 2.2 }, strawhatpirate: { hop: 2, look: 2 }, moonguardian: { turn: 2, stars: 2, trick: 2 }, goldenfighter: { stretch: 3, kick: 2, trick: 2 },
    starknight: { ponder: 2, rest: 2, trick: 2 }, starpilot: { stars: 2, look: 2 }, timetraveller: { look: 2, ponder: 2, trick: 1.8 }, wallscout: { look: 3, stretch: 1.5 },
    detective: { look: 2.5, ponder: 3, trick: 1.8 }, maskedhero: { peek: 2, stretch: 2, trick: 1.8 }, smalltraveller: { sigh: 1.5, look: 2, rest: 1.5 }, spiritcleaner: { sigh: 1.6, look: 1.6 },
    vampirecount: { feet: 4, turn: 2, yawn: 0.6, trick: 2 }, snowqueen: { turn: 2, trick: 2.2 }, zeus: { trick: 2.4, turn: 1.6 }, athena: { ponder: 2.5, read: 2 }, poseidon: { trick: 2.2 },
    aphrodite: { turn: 2, wave: 2, trick: 1.8 }, thor: { stretch: 2, trick: 2.4 }, odin: { ponder: 3, look: 1.6 }, loki: { peek: 3, shrug: 2, trick: 2.4 }, valkyrie: { stretch: 2, look: 2 },
    anubisgod: { look: 2, turn: 2 }, pharaoh: { lounge: 2.5, turn: 2 }, medusagorgon: { glance: 2.5, trick: 1.8 }, monkeyking: { hop: 2.5, onehand: 2, trick: 2 }, foxspirit: { turn: 2, peek: 2, trick: 2 },
    samurai: { rest: 2.5, look: 1.6 }, kingarthur: { stretch: 1.8, wave: 1.6 }, robinhood: { peek: 2, look: 2, dangle: 2 }, cleopatra: { lounge: 3, turn: 2 }, genielamp: { drift: 2, wave: 2, trick: 2.4 },
    astronaut: { drift: 3, stars: 3, trick: 1.6 }, scientist: { ponder: 3, trick: 2, scratch: 2 }, chef: { trick: 2, wave: 1.5 }, gardener: { look: 1.5, stretch: 2, trick: 2 }, painter: { ponder: 2, trick: 2 },
    builder: { stretch: 2, trick: 1.8 }, graduate: { read: 2.5, hop: 1.6 }, rainyday: { hop: 2, trick: 2 }, footballer: { hop: 2, kick: 3, stretch: 2, trick: 2 }, rockstar: { kick: 2, turn: 2, trick: 2.4 },
  };
  Object.assign(K, { nameMarkBuddyAtRest, NAME_MARK_BUDDY_ACTS, NAME_MARK_BUDDY_COSTUMES, NAME_MARK_BUDDY_KINDS, NAME_MARK_BUDDY_MOODS, NAME_MARK_BUDDY_NEVER_COVER, NAME_MARK_BUDDY_ORDER, NMB_DROP, NMB_DROWSY_MS, NMB_FACELESS_ACTS, NMB_FEET, NMB_GRIP, NMB_GUTTER, NMB_H, NMB_HEAD, NMB_LOUD_ACTS, NMB_LOUD_GAP_MS, NMB_QUIET_ACTS, NMB_SEAT, NMB_SLEEP_MS, NMB_SPELLS, NMB_STANCES, NMB_TIP_ACTS, NMB_W, NMB_YAWN_MS, nameMarkBuddyActOff, nameMarkBuddyActions, nameMarkBuddyActivitiesOff, nameMarkBuddyEmote, nameMarkBuddySpellFactor, nameMarkBuddySpellMs, nameMarkBuddyToggles });
  Object.assign(window, { NAME_MARK_BUDDY_ACTS, NMB_ACTIVITIES, NMB_FACELESS_ACTS, NMB_FEET, NMB_GRIP, NMB_GUTTER, NMB_H, NMB_HEAD, NMB_LOUD_ACTS, NMB_LOUD_GAP_MS, NMB_SEAT, NMB_W, nameMarkBuddyActOff, nameMarkBuddyActions, nameMarkBuddyActivitiesOff, nameMarkBuddyToggles });
})();
