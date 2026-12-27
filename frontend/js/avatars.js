// avatars.js: the generated faces. `nameMood` reads a name for what the
// face should be (mood, creature, costume, hands, limbs, hair, style) and
// `nameMark` draws it as an SVG; the CSS motion is in characters-lazy.css.
//
// Split out of app.js on 2026-09-24, when the faces themselves took the
// gzipped app.js over tests/test_static_compression.py's bound (762,903
// bytes): a whole surface of its own, which is the answer that test's comment
// asks for rather than a raised number.
//
// Loaded straight after app.js (see index.html), before every other boot
// file, so anything that paints a face at boot finds it. Its top level only
// declares tables and functions; app.js, settings.js and the lazy bundles
// call `nameMark`/`nameMood` only from functions, never at parse time.

//: **What a name says about the face it gets** (the owner: "would it be funny
//: if ... the application detects the intent or mood from the name ... like
//: I have personas called 'overly dramatic narrator', and 'depressed
//: wizard'", then "most people wont do that ... if I put in the word
//: pandaSushi101, what would that generate"). `nameMood` reads a name in
//: four layers, most specific first, and `nameMark` draws what it found:
//:
//: 1. **Words.** A mood word ("depressed", "grumpy", "dramatic") or a noun
//:    that carries one ("coffee" is wired, "moon" is sleepy, "sushi" is
//:    hungry), an animal ("panda" draws a panda), and a costume ("wizard"
//:    is a hat, "academic" is glasses). camelCase, digits and underscores
//:    split a handle into words, so "pandaSushi101" is panda, sushi, 101;
//:    and a name typed as one lower-case run is scanned for the longer
//:    keywords (four letters and up) inside it, so "pandasushi" reads the
//:    same. A keyword of three letters only ever matches a whole word:
//:    "mad" is a mood and "Madison" is a name, "cat" is an animal and
//:    "education" is not a cat. A prefix (the `*`) only ever stands on four
//:    letters or more, for the same reason ("Sadie" is not sad).
//: 2. **Intensity.** "overly", "very", "extremely" and their friends turn the
//:    face up (a bigger gasp, steeper brows, a second tear).
//: 3. **How it is typed.** ALL CAPS shouts; "!" is excited, "?" confused,
//:    "..." sleepy; emoticons and emoji say what they say; a few numbers
//:    mean something to the people who type them (666, 007, 404, 1337).
//: 4. **Nothing at all.** A personality drawn from the name's own hash, so
//:    "Alice" is always the same Alice: a plain face a quarter of the time,
//:    otherwise a friendly one (happy, calm, a little excited, cute). Never
//:    a costume or an animal: those only come from a word, so a seeded face
//:    never claims something about a name that the name did not say.
//:
//: **The design rules** (the owner, 2026-09-24: "refine the avatar
//: generation as it is still a little messy and I'm not happy with what is
//: generated when I put in my name 'Brayden' or 'Sushicraft563,
//: SushiLord'"). Each is enforced here or in `drawCharacter`, and pinned by
//: tests/test_name_mood.py:
//:
//: - **A plain first name is a character, not a costume.** One hairstyle,
//:   a friendly face, no animal, nothing held, and two traits from the
//:   hash (headwear, eyewear, a small accent, attitude, facial hair), each
//:   from its own family (the owner, after the first clean defaults: "they
//:   look a bit too mundane now ... more character, less stock").
//: - **Presentation is the person's choice.** Masculine, feminine or
//:   neutral comes from Profile, Your look for your own name and Settings,
//:   Appearance, Face looks for every other; never from the name, first
//:   name or any word in it. It picks the hair set, brow weight, jaw and
//:   cheeks, lashes and whether facial hair is on offer.
//: - **Words drive at most two visual cues**, chosen by salience: a species
//:   first, then what is worn and held in the order the name says it, then
//:   food. "Sushicraft563" holds a pickaxe with sushi in its hair;
//:   "SushiLord" wears a crown and holds sushi. Numbers only nudge the
//:   seeded variety (they are in the hash); the few that mean something
//:   (666, 404) lean the mood and add nothing to wear.
//: - **A hard budget**: one head item, one face item, one held item, one
//:   body item. A second claim on a slot loses to the first; accessories
//:   only fill a slot the words left free. Nothing is drawn over the eyes
//:   but eyewear, and a flavour ("wink", "cooked") is drawn only when it
//:   does not fight the mood for the same features, one at most.
//: - **A curated palette** (`NM_CHAR_PAIRS`): each character's body, hair and
//:   clothes come from one of a few pairs chosen to sit together, each
//:   checked for contrast on the light and the dark page.
//: - **Readable at 28px**: the head-only mark at that size and under draws
//:   the face and at most one cue that breaks the outline.
//:
//: All local, all instant, nothing stored: the reading is a pure function of
//: the name, pinned by tests/test_name_mood.py.
//
// **Carved into siblings** (L-world-class-914, 2026-11-30): this file keeps the own-face choices (`avatars-mood.js` has the lexicon and `nameMood`,
// the creature and face tables, the title and keyboard of a mark) and makes `window.AvatarKit`, the one object the
// `avatars-*.js` files after it share. Each sibling is its own closure; a name another file needs is published on the
// kit at the foot of the file that owns it, and the files that load later read it from there. The load order is
// the order of the `characters` bundle (lazy-entries.js) and of desktop-companion.html.
(() => {
  //: The one object the character files share: `window.AvatarKit`. `st` holds the state that more than one file reads or writes;
  //: every other shared name is published by the file that owns it (`Object.assign(K, ...)` at its foot) and read by the files after it.
  window.AvatarKit = {
    st: {
      nameMarkSerial: 0,
      nameCharacterExpression: "",
      nmbCoverCache: null,
      nameMarkBuddyTextCache: new WeakMap(),
      nameMarkBuddyIndex: null,
    },
  };
  const K = window.AvatarKit;
  const kst = K.st;
  //: **One curve table for the companion's motion** (Brief 34, L183): every Web Animation the companion, Atlas and
  //: their travel, throw and menu files start names its ease here, not a literal, so a joint, a hop and a landing
  //: share the same few curves (18 literals became 13 names; `settle` is the `--ease-in-out` token). `blend` is the
  //: ease into an act: shorter than the 480ms blend out, so a quick one (a hop, 800ms) still reads as itself.
  const NMB_CURVE = {
    blend: 300,
    inOut: "ease-in-out",
    out: "ease-out",
    in: "ease-in",
    linear: "linear",
    settle: "cubic-bezier(0.4, 0, 0.2, 1)",
    fall: "cubic-bezier(0.55, 0, 1, 0.45)",
    rise: "cubic-bezier(0, 0.55, 0.45, 1)",
    apex: "cubic-bezier(0.6, 0, 0.8, 0.6)",
    launch: "cubic-bezier(0.2, 0.8, 0.4, 1)",
    arrive: "cubic-bezier(0.3, 0, 0.25, 1)",
    glide: "cubic-bezier(0.25, 0.5, 0.25, 1)",
    swing: "cubic-bezier(0.3, 0, 0.7, 1)",
    hop: "cubic-bezier(0.3, 0.2, 0.4, 1)",
    //: L-chat-273: the lower body's springs (`ATLAS_LOWER_STATES` names one per pose), its 18 literals folded into five,
    //: faintest overshoot to the snap; each pose lands within about 10 percent of its old settle and overshoot.
    spring: "cubic-bezier(0.2, 1.05, 0.45, 1)",
    sway: "cubic-bezier(0.2, 1.3, 0.4, 1)",
    flick: "cubic-bezier(0.2, 1.6, 0.35, 1)",
    pop: "cubic-bezier(0.2, 1.74, 0.36, 1)",
    snap: "cubic-bezier(0.2, 1.95, 0.35, 1)",
  };
  //: **Your own face, your way** (the owner: "what if i dont like how the
  //: avatar it looks on my name??"). The profile saves a `variant` (which take
  //: on the name; each Shuffle moves it on) and per-part overrides. They apply
  //: to the person's own name only (`userMarkSeed`, app.js), so renaming keeps
  //: the choices and every other name keeps its own reading.
  //: `null` means "what is saved" (`prefsCache.avatar_style`); the profile's
  //: controls set a draft while the form is unsaved.
  let nameMarkOwn = null;
  const NAME_MARK_HAT_KINDS = ["hat", "chefhat", "cowboy", "partyhat", "crown", "tiara", "tricorn", "cap", "beanie", "flowercrown", "bandana", "headband"];
  const NAME_MARK_EYEWEAR_KINDS = ["glasses", "squareglasses", "monocle", "goggles", "threed", "starglasses", "heartglasses", "visor", "shades"];

  //: The slots a character has room for, one thing each (see the budget in
  //: `nameMood`): what sits on the head, what sits on the face, what the
  //: hand holds, and what the body wears.
  const NAME_MARK_HEAD_KINDS = [...NAME_MARK_HAT_KINDS, "halo", "horns", "antenna", "headphones", "helmet", "bow", "sushiclip", "flowerclip", "hood"];
  const NAME_MARK_FACE_KINDS = [...NAME_MARK_EYEWEAR_KINDS, "eyepatch", "ninjamask", "rednose", "moustache", "beard", "fangs", "stubble", "earrings", "lipstick", "shortbeard"];
  const NAME_MARK_FOODS = ["sushi", "pizza", "donut"];
  //: The hair styles, skins and hair colours by name (drawn from
  //: `NM_HAIR_STYLES`, `NM_CHAR_SKINS` and `NM_CHAR_HAIR_TONES` below), and
  //: the first styles' names, which a saved Profile choice may still carry.
  const NAME_MARK_HAIR_KINDS = ["crop", "sweep", "quiff", "curtains", "messy", "curls", "wavy", "long", "waves", "bob", "bun", "ponytail", "locs", "undercut", "spiky", "mohawk", "fringe", "slick", "longcurls", "buzzline"];
  const NAME_MARK_HAIR_ALIASES = { short: "crop", curly: "curls", buns: "bun", buzz: "buzzline", pigtails: "ponytail" };
  const NAME_MARK_SKIN_KINDS = ["porcelain", "fair", "peach", "tan", "olive", "brown", "deep"];
  const NAME_MARK_HAIR_TONE_KINDS = ["black", "espresso", "brown", "chestnut", "auburn", "copper", "honey", "blond", "platinum"];

  function nameMarkSlot(kind, key) {
    if (kind === "animal") return "species";
    if (kind === "hand") return "held";
    if (kind === "prop" || kind === "accessory") return NAME_MARK_FACE_KINDS.includes(key) ? "face" : "head";
    return "body";
  }

  function setOwnNameMarkStyle(style) {
    nameMarkOwn = style && typeof style === "object" ? { ...style } : {};
  }

  //: **A saved style as it may be drawn now** (INBOX 426 w, 73.png and
  //: 90.png): each part only if it is one of the part's options today (or
  //: "none", or an old hair name the drawing still reads), so a part since
  //: taken out (the rude gesture) is left to the name instead of leaving its
  //: picker empty. The server drops retired parts too (`_clean_avatar_style`
  //: in routes_settings.py); this is the same for anything kept on this
  //: computer, and for a list that changes before the server's does.
  function nameMarkStyleClean(style) {
    const out = {};
    if (!style || typeof style !== "object") return out;
    const variant = Number(style.variant);
    if (Number.isFinite(variant) && variant > 0) out.variant = Math.floor(variant) % 10000;
    if (style.set === "fresh") out.set = "fresh";
    let parts;
    try {
      parts = PROFILE_LOOK_PARTS;
    } catch (e) {
      //: Read before the part lists are defined (a face drawn while this
      //: file is still loading): as it was saved.
      return { ...style };
    }
    for (const [key, , options] of parts) {
      const value = style[key];
      if (typeof value !== "string" || !value) continue;
      //: Skin and hair colour may also be a colour of the person's own (`#rrggbb`).
      const tonal = key === "skin" || key === "hairtone";
      const allowed = (value === "none" && !tonal) || options().includes(value) || (tonal && hexRgb.six(value)) || (key === "hair" && NAME_MARK_HAIR_ALIASES[value]);
      if (allowed) out[key] = value;
    }
    return out;
  }

  function ownNameMarkStyle() {
    return nameMarkStyleClean(nameMarkOwn ?? ((typeof prefsCache !== "undefined" && prefsCache?.avatar_style) || {}));
  }

  //: A style tried on for one drawing (a gallery tile, the builder's preview), whoever the name is.
  let nameMarkTried = null;
  function nameMarkTryOn(style, draw) {
    nameMarkTried = nameMarkStyleClean(style);
    try {
      return draw();
    } finally {
      nameMarkTried = null;
    }
  }

  function nameMarkOwnFor(name) {
    const lower = String(name || "").trim().toLowerCase();
    if (nameMarkTried) return { ...nameMarkTried };
    if (typeof userMarkSeed === "function") {
      const own = String(userMarkSeed() || "").trim().toLowerCase();
      if (own && lower === own) return ownNameMarkStyle();
    }
    //: Your own companion's name wears the parts you chose for it, and only
    //: while it is your companion (`nameMarkBuddyCustom`).
    if (lower && typeof appearancePref === "function" && appearancePref("avatar-buddy", "off") === "custom") {
      const custom = nameMarkBuddyCustom();
      if (lower === custom.name.toLowerCase()) return { ...custom.style };
    }
    return null;
  }

  //: **A companion of your own** (INBOX 426 e, the owner: "add the ability to
  //: make a custom companion that isnt based off your name"). Any name, and
  //: the same parts as Your look (look, mood, hair, skin, clothes, headwear,
  //: eyewear, what it holds), each "From its name" until you choose; kept as
  //: `avatar-buddy-custom`, and with your other settings, so another browser has it too.
  let nameMarkBuddyCustomCache = null;
  //: Forget the read copy, after another file wrote `avatar-buddy-custom`.
  //: The next sync draws the companion again: the seed it was drawn from goes too.
  function nameMarkBuddyCustomReset() {
    nameMarkBuddyCustomCache = null;
    delete document.getElementById("nm-buddy")?.dataset.seed;
  }
  function nameMarkBuddyCustom() {
    if (nameMarkBuddyCustomCache) return nameMarkBuddyCustomCache;
    let saved = {};
    try {
      saved = prefs.json("avatar-buddy-custom", {}) || {};
    } catch (e) {
      saved = {};
    }
    const name = String(saved.name || "").trim().slice(0, 40) || "Buddy";
    nameMarkBuddyCustomCache = { name, style: nameMarkStyleClean(saved.style) };
    return nameMarkBuddyCustomCache;
  }

  //: The look a generated face takes when its name gives no cue: null for
  //: Neutral (stored as "mixed"), or one of the two.
  function nameMarkLookLean() {
    const lean = typeof appearancePref === "function" ? appearancePref("face-look", "mixed") : "mixed";
    return lean === "feminine" || lean === "masculine" ? lean : null;
  }

  //: How each mood draws: eyes, brows, mouth, and the small things around a
  //: face that carry the joke (a tear, a sweat drop, a "zz", a vein). An
  //: intense reading swaps in the louder mouth and adds the louder extras.
  const NAME_MARK_FACES = {
    happy: { eyes: "happy", mouth: "smile", loud: "grin", extras: ["blush"] },
    excited: { eyes: "sparkle", brows: "raised", mouth: "grin", extras: ["blush"], louder: ["spark"] },
    sad: { eyes: "glossy", brows: "sad", mouth: "frown", extras: ["tear"], louder: ["tear2"] },
    angry: { eyes: "narrow", brows: "angry", mouth: "frown", loud: "teeth", louder: ["vein"] },
    dramatic: { eyes: "wide", brows: "dramatic", mouth: "gasp", louder: ["tear", "spark"] },
    surprised: { eyes: "wide", brows: "raised", mouth: "o", louder: ["sweat"] },
    sleepy: { eyes: "closed", mouth: "yawn", extras: ["zz"] },
    nervous: { eyes: "dot", brows: "sad", mouth: "wavy", extras: ["sweat"], louder: ["sweat2"] },
    sly: { eyes: "narrow", brows: "sly", mouth: "smirk" },
    calm: { eyes: "content", mouth: "smile" },
    serious: { eyes: "dot", brows: "flat", mouth: "flat" },
    confused: { eyes: "mismatch", brows: "confused", mouth: "wavy", extras: ["question"] },
    hungry: { eyes: "sparkle", mouth: "yum", extras: ["blush"], loud: "tongue", louder: ["drool"] },
    cool: { eyes: "shades", mouth: "smirk" },
    love: { eyes: "heart", mouth: "smile", extras: ["blush"], louder: ["heart"] },
    laughing: { eyes: "squeeze", mouth: "grin", extras: ["tear", "tear2"], louder: ["spark"] },
    unimpressed: { eyes: "halflid", brows: "flat", mouth: "flat" },
    dizzy: { eyes: "spiral", mouth: "wavy", extras: ["stars"] },
    uwu: { eyes: "closed", mouth: "cat", extras: ["blush"], louder: ["heart"] },
    evil: { eyes: "evil", brows: "angry", mouth: "evil", extras: ["glint"], louder: ["glint2"] },
    sick: { eyes: "halflid", brows: "sad", mouth: "wavy", extras: ["greenblush", "thermometer"] },
    dead: { eyes: "x", mouth: "tongue" },
    starstruck: { eyes: "star", brows: "raised", mouth: "grin", extras: ["spark"] },
    cute: { eyes: "sparkle", mouth: "cat", extras: ["blush"], louder: ["heart"] },
    drunk: { eyes: "halflid", mouth: "smirk", extras: ["blush", "bubble"] },
    greedy: { eyes: "dollar", mouth: "grin", extras: ["spark"] },
  };

  //: **Each character's own way of wearing a mood** (round 7, INBOX 430,
  //: the owner: "generated faces vary expression slightly per character").
  //: Every face in one mood drew the same eyes, brows and mouth, so a room of
  //: happy characters smiled one smile. Now, per mood, a few near neighbours
  //: of each part, and each character favours one of them for good (its
  //: seed and the mood choose, `nameMarkLean`): one is happy with a cat's
  //: mouth and content eyes, another with a grin and sparkling ones. The
  //: first of each list is the table's own; `null` keeps the face's own.
  //: Only the parts listed vary; the extras (a tear, a "zz") stay the mood's.
  const NAME_MARK_FACE_LEANS = {
    happy: { eyes: ["happy", "content", "sparkle"], mouth: ["smile", "cat", "grin"], brows: [null, null, "raised"] },
    excited: { eyes: ["sparkle", "star", "wide"], mouth: ["grin", "toothy"] },
    sad: { eyes: ["glossy", "halflid"], mouth: ["frown", "wavy"] },
    angry: { eyes: ["narrow", "halflid"], mouth: ["frown", "teeth", "flat"] },
    surprised: { eyes: ["wide", "round"], mouth: ["o", "gasp"], brows: ["raised", "dramatic"] },
    sleepy: { eyes: ["closed", "halflid"], mouth: ["yawn", "o"] },
    nervous: { eyes: ["dot", "wide"], mouth: ["wavy", "flat"], brows: ["sad", "raised"] },
    sly: { eyes: ["narrow", "halflid"], mouth: ["smirk", "lopsided"], brows: ["sly", "flat"] },
    calm: { eyes: ["content", "round", "happy"], mouth: ["smile", "cat"] },
    serious: { eyes: ["dot", "narrow"], brows: ["flat", "angry"] },
    confused: { mouth: ["wavy", "o", "lopsided"] },
    love: { eyes: ["heart", "happy"], mouth: ["smile", "cat"] },
    laughing: { eyes: ["squeeze", "happy"], mouth: ["grin", "toothy"] },
    unimpressed: { eyes: ["halflid", "dot"], mouth: ["flat", "smirk"] },
    cute: { eyes: ["sparkle", "happy"], mouth: ["cat", "smile"] },
  };
  //: The face for `mood` as the character with hash `lean` wears it: the
  //: mood's own, with each listed part swapped for the one this character
  //: favours. The pick mixes the name's hash with the mood's and the part's
  //: names (FNV-1a), so a character's choices for one mood say nothing of
  //: its choices for another, and the colour rolls are untouched.
  function nameMarkLean(face, mood, lean) {
    const options = NAME_MARK_FACE_LEANS[mood];
    if (!options || !face) return face;
    const out = { ...face };
    for (const [part, list] of Object.entries(options)) {
      let h = lean >>> 0;
      for (const ch of `${mood}:${part}`) h = Math.imul(h ^ ch.charCodeAt(0), 16777619) >>> 0;
      h ^= h >>> 15;
      h = Math.imul(h, 0x2c1b3c6d) >>> 0;
      h ^= h >>> 12;
      const pick = list[h % list.length];
      if (pick) out[part] = pick;
    }
    return out;
  }

  //: The creatures a name can ask for. `head` fixes the head's colour where
  //: the animal has one (a panda is white, a fox is orange); the others keep
  //: the name's own colour pair, so two cats still differ.
  const NAME_MARK_CREATURES = {
    panda: { head: "#f5f4ef", ears: "round", ear: "#2b2a28", patches: "#2b2a28" },
    bear: { head: "#9c755f", ears: "round", muzzle: "#d9b38c" },
    koala: { head: "#757671", ears: "round", earSize: 4.6, inner: "#f3c6cf", nose: true },
    mouse: { head: "#b9b9b3", ears: "round", earSize: 5, inner: "#ff9da7" },
    monkey: { head: "#9c755f", ears: "side", muzzle: "#e8c9a4" },
    cat: { ears: "pointy", mouth: "cat", whiskers: true },
    fox: { head: "#f28e2c", ears: "pointy", mouth: "cat", muzzle: "#f5f4ef" },
    wolf: { head: "#8e9aa6", ears: "pointy", mouth: "cat", muzzle: "#dfe3e8" },
    tiger: { head: "#f28e2c", ears: "round", stripes: true, mouth: "cat", whiskers: true },
    lion: { head: "#edc949", mane: "#b0703a", ears: "round", mouth: "cat" },
    bunny: { ears: "long", inner: "#ff9da7", mouth: "cat" },
    dog: { head: "#d9b38c", ears: "floppy", ear: "#9c755f", nose: true },
    frog: { head: "#59a14f", eyesUp: true },
    pig: { head: "#ff9da7", ears: "pointy", snout: "#f07a8e" },
    owl: { head: "#9c755f", ears: "tufts", rings: "#f5f4ef", beak: "#f28e2c" },
    chick: { head: "#edc949", beak: "#f28e2c", tuft: true, limbs: "feet", foot: "#f28e2c" },
    penguin: { head: "#2b2a28", mask: "#f5f4ef", beak: "#f28e2c", limbs: "feet", foot: "#f28e2c" },
    ghost: { head: "#f5f4ef", shape: "ghost" },
    alien: { head: "#8cd17d", eyes: "alien", antenna: true },
    octopus: { head: "#af7aa1", limbs: "tentacles" },
    bird: { beak: "#f28e2c", tuft: true, wing: "bird", limbs: "wings-feather" },
    duck: { head: "#f5f4ef", bill: "#f28e2c", limbs: "feet", foot: "#f28e2c", tuft: true },
    hamster: { head: "#e8b27a", ears: "round", earSize: 3, inner: "#ff9da7", cheeks: "#f7dcc2" },
    sheep: { head: "#4a4441", wool: "#f5f4ef", ears: "side", ear: "#4a4441" },
    cow: { head: "#f5f4ef", spots: "#2b2a28", snout: "#ffb3c1", ears: "side", ear: "#f5f4ef", smallHorns: "#e8dcc0" },
    deer: { head: "#b0703a", ears: "pointy", antlers: "#6b4a2f", muzzle: "#e8c9a4", nose: true },
    unicorn: { head: "#f5f4ef", ears: "pointy", unihorn: true, mane: "rainbow" },
    dragon: { head: "#59a14f", smallHorns: "#e8dcc0", wing: "dragon", limbs: "wings-bat", nostrils: true },
    dino: { head: "#8cd17d", spikes: "#59a14f", nostrils: true },
    shark: { head: "#7a8fa6", fin: true, muzzle: "#f5f4ef", mouth: "evil" },
    snake: { head: "#59a14f", tongue: true, scales: true },
    axolotl: { head: "#ff9da7", gills: "#e8364f" },
    crab: { head: "#e15759" },
    raccoon: { head: "#8e9aa6", ears: "pointy", bandit: "#2b2a28", muzzle: "#f5f4ef" },
    hedgehog: { head: "#d9b38c", quills: "#6b4a2f", nose: true },
    sloth: { head: "#9c755f", patches: "#5a4030", muzzle: "#d9b38c" },
    capybara: { head: "#a0714f", ears: "round", earSize: 2.4, muzzle: "#8a5f40", nose: true },
    bee: { head: "#edc949", beeStripes: true, antennae: true, wing: "bee", limbs: "wings-bug" },
    mermaid: { human: true, hairFixed: "waves", hairTone: "#3fb8a8", shell: true, limbs: "tail" },
    elf: { human: true, sideEars: 1 },
    goblin: { head: "#8cd17d", sideEars: 1.6, nose: true },
    troll: { head: "#7fa06a", tusks: true, bigNose: true, sideEars: 0.8 },
    gnome: { human: true, gnomeHat: true, beard: "#f5f4ef", bigNose: true },
    genie: { head: "#59a9e8", topknot: "#2b2a28", earrings: true },
    mummy: { head: "#d8d0bc", bandages: true },
    zombie: { head: "#9bb58a", stitches: true },
    minotaur: { head: "#8a5a2b", bullHorns: true, noseRing: true, muzzle: "#b0703a" },
    medusa: { head: "#8cd17d", snakeHair: "#3f7f3a" },
    cyclops: { head: "#7b6aa1", oneEye: true },
    phoenix: { head: "#f28e2c", beak: "#edc949", flameCrest: true, wing: "phoenix", limbs: "wings-feather" },
    yeti: { head: "#f5f4ef", wool: "#e8eef5", mask: "#9fb8d0" },
    bat: { head: "#7a6a82", ears: "pointy", limbs: "wings-bat", wing: "bat", inner: "#ff9da7" },
  };

  //: Which colour pairs (`NM_CHAR_PAIRS`) each mood leans to, when the name
  //: said the mood out loud (a seeded mood keeps the name's own pair):
  //: grumpy is coral, gloomy is sky, sick is mint.
  const NAME_MARK_MOOD_GROUNDS = {
    happy: [4, 0, 5], excited: [4, 5, 0], sad: [1, 7, 3], angry: [5], dramatic: [3, 6, 5],
    surprised: [4, 1, 7], sleepy: [3, 1], nervous: [2, 7, 4], sly: [3, 2], calm: [2, 7, 1],
    serious: [1, 3], confused: [7, 3, 2], hungry: [0, 4, 5], cool: [1, 7], love: [6, 5],
    laughing: [4, 0], unimpressed: [1, 3], dizzy: [7, 3, 6], uwu: [6, 3], evil: [3, 5],
    sick: [2], dead: [3, 1], starstruck: [4, 6], cute: [6, 0, 3], drunk: [5, 6], greedy: [4, 2],
  };

  //: A sentence for the tooltip: what the mark was read as, so the joke can be
  //: found by hovering ("Very dramatic face", "Hungry panda").
  const NAME_MARK_MOOD_WORDS = {
    angry: "grumpy", love: "smitten", sly: "sly", cool: "cool", drunk: "tipsy", greedy: "money-eyed",
  };
  const NAME_MARK_PROP_WORDS = {
    hat: "a wizard hat", chefhat: "a chef's hat", glasses: "glasses", eyepatch: "an eyepatch",
    crown: "a crown", halo: "a halo", horns: "horns", antenna: "an antenna",
    moustache: "a moustache", headphones: "headphones", fangs: "fangs", rednose: "a clown nose",
    cowboy: "a cowboy hat", partyhat: "a party hat", ninjamask: "a ninja mask", helmet: "a space helmet",
    sushiclip: "sushi in its hair", tricorn: "a pirate hat", tiara: "a tiara", monocle: "a monocle",
    shades: "shades", hood: "a hood", beanie: "a beanie", cap: "a cap",
  };

  const NAME_MARK_HAND_WORDS = {
    thumbsup: "giving a thumbs up", peace: "throwing a peace sign",
    wave: "waving", beer: "with a beer", wine: "with a glass of wine", mug: "with a hot drink",
    sword: "with a sword", magnifier: "with a magnifying glass", mic: "with a microphone",
    book: "with a book", phone: "on their phone", flower: "with a flower", pizza: "with pizza",
    donut: "with a donut", balloon: "with a balloon", tableflip: "flipping a table",
    controller: "with a controller", pickaxe: "with a pickaxe", axe: "with an axe", hammer: "with a hammer",
    blaster: "with a blaster", bow: "with a bow and arrow", wand: "with a wand", fishingrod: "with a fishing rod",
    paintbrush: "with a paintbrush", spear: "with a spear", trident: "with a trident", sushi: "with sushi",
  };

  function nameMarkTitle(reading) {
    if (!reading.mood && !reading.animal && !reading.props.length && !reading.mutant && !reading.flavours?.length && !reading.hand) return "";
    const mood = reading.mood ? NAME_MARK_MOOD_WORDS[reading.mood] || reading.mood : "";
    const mutant = reading.mutant;
    const creatureWord = mutant
      ? mutant.eyes === 1 ? "cyclops" : mutant.eyes === 3 ? "three-eyed critter" : "critter"
      : "face";
    const words = [reading.intense && mood ? "very" : "", mood, K.nmWord(reading.animal) || creatureWord].filter(Boolean);
    const props = reading.props.map((prop) => NAME_MARK_PROP_WORDS[prop]).filter(Boolean);
    const tail = props.length ? ` with ${props.join(" and ")}` : "";
    const doing = { wink: "winking", scream: "screaming", doomed: "sweating", blush: "blushing" };
    const flavours = (reading.flavours || []).map((flavour) => doing[flavour]).filter(Boolean);
    const also = flavours.length
      ? `, ${flavours.length > 1 ? `${flavours.slice(0, -1).join(", ")} and ${flavours.at(-1)}` : flavours[0]}`
      : "";
    const hand = reading.hand ? `, ${NAME_MARK_HAND_WORDS[reading.hand] || K.nmHeldWord(reading.hand)}` : "";
    const dressed = reading.costume ? `, dressed as ${K.nmWord(reading.costume)}` : "";
    const text = `${words.join(" ")}${tail}${dressed}${also}${hand}`;
    return text.charAt(0).toUpperCase() + text.slice(1);
  }

  //: **A mark generated from a name** (INBOX 405, then 409, then the owner's
  //: "make the avatars, their generation and use very impressive ... funny
  //: ... cute ... can they be animated as a togglable option"). The same name
  //: always draws the same mark, with nothing stored: a hash of the name seeds
  //: the geometry, and `nameMood` reads the name for what the face should be.
  //:
  //: The base is the "beam" idea from boring-avatars (the idea, not its code):
  //: a rounded head in one colour set at an angle over a ground in another,
  //: moved by the seed. Measured by `scratchpad/ui-sweeps/namemarks.js` (23
  //: everyday names at 40px): the closest pair differs in 19.1% of pixels and
  //: the mean pair in 71.9% (the floor is 15%). On top of it
  //: sit the reading's face (nineteen moods, each with its own eyes, brows,
  //: mouth and extras), a creature when the name names one (nineteen, from
  //: ears and patches to a ghost's hem), a costume when it names one (ten),
  //: flavours stacked on top (a wink, a scream, a sweat), and for a name that
  //: makes no sense, a mutant with one, two or three eyes.
  //:
  //: Motion is CSS only, keyed off classes set here: the eyes blink, the face
  //: breathes, and each mood has its own move (the tear falls, the "zz"
  //: drifts, the vein throbs, an excited face bounces). Settings, Appearance >
  //: Avatar animation chooses off, on hover, or always; reduced motion wins.
  //: Each mark starts its loop at its own point (`--nm-delay`, from the seed),
  //: so a list of faces does not blink in unison.
  //:
  //: Colours are one of `NM_CHAR_PAIRS` (body, hair and cloth chosen to sit
  //: together), or a creature's fixed coat. The features are ink or white by the head's own luminance, so
  //: a face never vanishes into a light head. Decorative (`aria-hidden`): the
  //: name beside it is what a screen reader says; the `<title>` is for a
  //: pointer's tooltip.
  //: The next face's id number, for a face drawn in another file (atlas.js): the counter stays here.
  function nameMarkNextSerial() {
    kst.nameMarkSerial += 1;
    return kst.nameMarkSerial;
  }

  //: **Only faces on screen move.** In "Always" mode a long persona list or
  //: chat would otherwise animate every face in it, seen or not (the owner:
  //: "make sure all the avatar ... animations and rendering are very light
  //: weight"). One shared observer marks the visible ones, and the CSS only
  //: animates a marked face. Hover mode needs none of this: a hovered face is
  //: on screen by definition.
  let nameMarkObserver = null;
  //: The same faces as `[data-nm-on]`, kept as a set so the pointer-follow
  //: frame below reads them without a document-wide `querySelectorAll` per
  //: frame (INBOX 424: that query was the largest cost of a graph drag).
  const nameMarkOnScreen = new Set();
  function watchNameMark(svg) {
    //: Faces under 28px (a chat bubble's corner mark, a picker's glyph) are
    //: never watched: no always-on loop, no pointer-follow. At that size the
    //: motion is noise and a long chat has hundreds of them (the owner: "i
    //: dont think the really small faces on the message bubble corners should
    //: move even if it is selected as that might be too heavy"). Hover still
    //: wakes one.
    if ((Number(svg.dataset.nmSize || svg.getAttribute("width")) || 0) < 28) return;
    if (typeof IntersectionObserver !== "function") {
      svg.dataset.nmOn = "";
      nameMarkOnScreen.add(svg);
      nameMarkKeyboard(svg);
      return;
    }
    if (!nameMarkObserver) {
      nameMarkObserver = new IntersectionObserver((entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) nameMarkOnScreen.add(entry.target);
          else nameMarkOnScreen.delete(entry.target);
          if (entry.isIntersecting) entry.target.dataset.nmOn = "";
          else delete entry.target.dataset.nmOn;
          if (entry.isIntersecting) nameMarkKeyboard(entry.target);
          if (entry.isIntersecting && (Number(entry.target.dataset.nmSize || entry.target.getAttribute("width")) || 0) >= K.NM_IDLE_MIN) nameMarkIdleWake();
          if (!entry.target.isConnected) nameMarkObserver.unobserve(entry.target);
        }
      });
    }
    nameMarkObserver.observe(svg);
  }

  //: **Avatar animation "on hover"**: the row the pointer is over (or the
  //: mark itself) wakes the marks inside it, as `[data-nm-hover]` on each.
  //: Not a `:hover` rule: Chrome keeps one invalidation set for `:hover`, and
  //: the figure classes such a rule reaches joined it, so every hover over
  //: the companion's face restyled the whole figure (L-ui-modernisation-367).
  const NM_HOVER_ROWS = "li, .msg, button, label, [role='option'], .nm-atlas";
  const nameMarkHovered = new Set();
  function nameMarkHoverRows(e) {
    const on = new Set();
    if (document.documentElement.dataset.avatarMotion === "hover") {
      for (let row = e.target instanceof Element ? e.target.closest(NM_HOVER_ROWS) : null; row; row = row.parentElement?.closest(NM_HOVER_ROWS)) {
        if (row.matches(".nm-atlas")) on.add(row);
        for (const mark of row.querySelectorAll(".nm-atlas")) on.add(mark);
      }
    }
    for (const mark of nameMarkHovered) if (!on.has(mark)) delete mark.dataset.nmHover;
    for (const mark of on) if (!nameMarkHovered.has(mark)) mark.dataset.nmHover = "";
    nameMarkHovered.clear();
    for (const mark of on) nameMarkHovered.add(mark);
  }
  document.addEventListener("pointerover", nameMarkHoverRows, { passive: true });
  document.documentElement.addEventListener("pointerleave", nameMarkHoverRows, { passive: true });

  //: **A face you can reach from the keyboard** (INBOX 425 h): one that is not
  //: inside a control takes a tab stop and says what Enter does; one inside a
  //: control (the Settings head button) stays the control's decoration.
  function nameMarkKeyboard(face) {
    if (face.dataset.nmKb) return;
    face.dataset.nmKb = "1";
    //: The welcome is a modal card whose face is its greeting: a tab stop
    //: there would open the large view over it (audit 1031 Z15).
    if (!face.isConnected || face.closest("button, a, [role='button'], label, select, summary, #nm-buddy, .nm-viewer, #onboarding-overlay")) return;
    face.tabIndex = 0;
    face.setAttribute("role", "button");
    face.removeAttribute("aria-hidden");
    face.setAttribute("aria-label", `${face.dataset.nmSeed || "Atlas"}: open the large view`);
  }
  Object.assign(K, { NAME_MARK_CREATURES, NAME_MARK_EYEWEAR_KINDS, NAME_MARK_FACES, NAME_MARK_FACE_KINDS, NAME_MARK_FOODS, NAME_MARK_HAIR_ALIASES, NAME_MARK_HAIR_KINDS, NAME_MARK_HAIR_TONE_KINDS, NAME_MARK_HAT_KINDS, NAME_MARK_HEAD_KINDS, NAME_MARK_MOOD_GROUNDS, NAME_MARK_SKIN_KINDS, NMB_CURVE, nameMarkBuddyCustom, nameMarkLean, nameMarkLookLean, nameMarkOnScreen, nameMarkOwnFor, nameMarkSlot, nameMarkTryOn, nameMarkTitle, ownNameMarkStyle, watchNameMark });
  Object.assign(window, { NMB_CURVE, nameMarkBuddyCustom, nameMarkBuddyCustomReset, nameMarkNextSerial, nameMarkOwnFor, nameMarkTitle, ownNameMarkStyle, setOwnNameMarkStyle, watchNameMark });
})();
