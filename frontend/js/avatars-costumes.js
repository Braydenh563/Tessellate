// avatars-costumes.js: what goes together on a generated character: costumes, and the outfits a new Shuffle makes
// L-general-8500. A costume is a set of the parts in avatars-parts.js under one name; a part you pick yourself always wins over it.
(() => {
  const K = window.AvatarKit;
  const { NM_BACK, NM_BACK_WINGS, NM_BEARDS, NM_BOTTOMS, NM_BUILDS, NM_EAR_THINGS, NM_EYES, NM_EYE_TONES, NM_MARKS, NM_NECK, NM_SHOES, NM_SLEEVES, NM_TONES, NM_WEAR } = K;
  const NM_OUTFIT_KINDS = ["tee", "hoodie", "scoop", "collar", "sweater", "blazer", "suit", "dress", ...Object.keys(NM_WEAR)];
  const tones = Object.keys(NM_TONES);
  //: The parts beside the first ones (look, mood, hair, skin, clothes, headwear, eyewear, holding), and what each may be.
  const NM_NEW_PARTS = {
    kind: () => ["person", ...Object.keys(K.NAME_MARK_CREATURES)], costume: () => Object.keys(NM_COSTUMES), build: () => Object.keys(NM_BUILDS), eyes: () => NM_EYES, eyetone: () => Object.keys(NM_EYE_TONES),
    beard: () => Object.keys(NM_BEARDS), marks: () => Object.keys(NM_MARKS), ears: () => Object.keys(NM_EAR_THINGS), neck: () => Object.keys(NM_NECK), back: () => [...Object.keys(NM_BACK), ...NM_BACK_WINGS],
    coat: () => tones, outfittone: () => tones, hattone: () => tones, bottomtone: () => tones, extratone: () => tones, handtone: () => tones,
    sleeves: () => NM_SLEEVES, bottoms: () => Object.keys(NM_BOTTOMS), shoes: () => Object.keys(NM_SHOES),
  };

  //: **Costumes.** Myth and folklore are drawn as themselves; the ones a book, a film or a cartoon brings to mind are the type, never the
  //: character: a pupil of wizardry in a striped scarf, not anyone's face, badge or name. The face and hair stay the person's own unless the
  //: costume is its hair.
  const NM_COSTUMES = {
    // Stories and screens.
    wizardpupil: { outfit: "robe", outfittone: "charcoal", extratone: "wine", neck: "stripescarf", hand: "wand", bottoms: "trousers", bottomtone: "charcoal", shoes: "dress" },
    oldwizard: { outfit: "robe", outfittone: "blue", extratone: "mustard", hat: "hat", hattone: "blue", hair: "long", hairtone: "white", beard: "longbeard", eyewear: "halfmoon", hand: "staff", shoes: "slippers" },
    monstertrainer: { outfit: "varsity", outfittone: "teal", extratone: "orange", hat: "cap", hattone: "orange", back: "backpack", hand: "monsterball", bottoms: "trousers", bottomtone: "charcoal", shoes: "trainers" },
    villageninja: { outfit: "vest", outfittone: "olive", extratone: "orange", hat: "plateband", hattone: "blue", sleeves: "none", hand: "throwingstar", bottoms: "trousers", bottomtone: "blue", shoes: "sandals", hair: "spiky" },
    strawhatpirate: { outfit: "stripes", outfittone: "cream", extratone: "teal", hat: "strawhat", hattone: "teal", bottoms: "shorts", bottomtone: "blue", shoes: "sandals", hand: "scroll", marks: "plaster" },
    moonguardian: { outfit: "sailor", extratone: "purple", hat: "moonband", hair: "spacebuns", bottoms: "skirt", bottomtone: "purple", hand: "wandmoon", neck: "choker", shoes: "boots", eyes: "sparkle" },
    goldenfighter: { outfit: "gi", outfittone: "teal", extratone: "mustard", hair: "flare", hairtone: "blond", hand: "none", sleeves: "none", bottoms: "trousers", bottomtone: "teal", shoes: "boots", mood: "serious" },
    starknight: { outfit: "tunic", outfittone: "sand", extratone: "brown", sleeves: "wide", back: "cape", hand: "lightblade", bottoms: "trousers", bottomtone: "brown", shoes: "boots" },
    starpilot: { outfit: "spacesuit", extratone: "orange", hat: "helmet", hand: "none", back: "jetpack", bottoms: "trousers", bottomtone: "cream", shoes: "boots" },
    timetraveller: { outfit: "coat", outfittone: "brown", extratone: "blue", neck: "bowtie", hat: "tophat", hattone: "wine", hand: "key", bottoms: "trousers", bottomtone: "charcoal", shoes: "trainers" },
    wallscout: { outfit: "cardigan", outfittone: "sand", extratone: "forest", back: "cape", hand: "katana", bottoms: "leggings", bottomtone: "cream", shoes: "boots", mood: "serious" },
    detective: { outfit: "coat", outfittone: "sand", extratone: "brown", hat: "deerstalker", hand: "magnifier", neck: "scarf", bottoms: "trousers", bottomtone: "brown", shoes: "dress" },
    maskedhero: { outfit: "hero", outfittone: "blue", extratone: "red", back: "cape", eyewear: "eyemask", hattone: "red", hand: "none", bottoms: "leggings", bottomtone: "blue", shoes: "boots" },
    smalltraveller: { outfit: "tunic", outfittone: "forest", extratone: "mustard", sleeves: "wide", neck: "scarf", hair: "curls", back: "cape", hand: "lamp", bottoms: "trousers", bottomtone: "brown", shoes: "none", build: "round" },
    spiritcleaner: { outfit: "kimono", outfittone: "coral", extratone: "wine", hair: "ponytail", hairtone: "brown", hand: "lamp", shoes: "sandals" },
    vampirecount: { outfit: "suit", extratone: "red", back: "cape", hair: "slick", hairtone: "black", skin: "porcelain", hand: "wine", bottoms: "trousers", bottomtone: "charcoal", shoes: "dress", mood: "sly", eyetone: "red", eyes: "halflid" },
    snowqueen: { outfit: "gown", outfittone: "sky", extratone: "cream", hat: "tiara", back: "cape", hair: "braids", hairtone: "platinum", hand: "none", shoes: "pumps" },
    // Myths and legends.
    zeus: { outfit: "toga", extratone: "purple", hat: "laurel", hair: "waves", hairtone: "white", beard: "longbeard", hand: "thunderbolt", shoes: "sandals", build: "sturdy" },
    athena: { outfit: "chiton", extratone: "blue", hat: "crestedhelm", hattone: "blue", hand: "shield", shoes: "sandals" },
    poseidon: { outfit: "toga", extratone: "teal", hat: "goldcrown", hair: "longcurls", hairtone: "teal", beard: "beard", hand: "trident", shoes: "sandals", build: "sturdy" },
    aphrodite: { outfit: "chiton", extratone: "pink", hat: "flowercrown", hair: "longcurls", hairtone: "copper", hand: "flower", neck: "pearls", shoes: "sandals" },
    thor: { outfit: "armour", extratone: "red", hat: "wingedhelm", back: "cape", hair: "long", hairtone: "blond", beard: "shortbeard", hand: "hammer", bottoms: "trousers", bottomtone: "charcoal", shoes: "boots", build: "sturdy" },
    odin: { outfit: "coat", outfittone: "charcoal", extratone: "blue", hat: "feathercap", hattone: "charcoal", eyewear: "eyepatch", hair: "long", hairtone: "silver", beard: "longbeard", hand: "spear", back: "cape", shoes: "boots" },
    loki: { outfit: "tunic", outfittone: "forest", extratone: "mustard", hat: "hornedhelm", back: "cape", hair: "long", hairtone: "black", hand: "cards", sleeves: "long", bottoms: "trousers", bottomtone: "charcoal", shoes: "boots", mood: "sly" },
    valkyrie: { outfit: "armour", extratone: "blue", hat: "wingedhelm", back: "angel", hair: "braids", hairtone: "blond", hand: "spear", bottoms: "skirt", bottomtone: "blue", shoes: "boots" },
    anubisgod: { kind: "anubis", outfit: "none", neck: "goldcollar", bottoms: "kilt", bottomtone: "cream", extratone: "teal", hand: "crook", shoes: "sandals" },
    pharaoh: { outfit: "none", neck: "goldcollar", hat: "nemes", hattone: "blue", bottoms: "kilt", bottomtone: "cream", hand: "ankh", shoes: "sandals", eyes: "almond" },
    medusagorgon: { kind: "medusa", outfit: "chiton", extratone: "green", neck: "pendant", hand: "none", shoes: "sandals", eyes: "cat", eyetone: "green" },
    monkeyking: { kind: "monkey", outfit: "gi", outfittone: "mustard", extratone: "red", hat: "monkeyband", neck: "bandana", hand: "goldstaff", bottoms: "trousers", bottomtone: "red", shoes: "boots" },
    foxspirit: { kind: "kitsune", outfit: "kimono", outfittone: "red", extratone: "cream", hand: "lamp", shoes: "sandals" },
    samurai: { outfit: "armour", outfittone: "wine", extratone: "mustard", hat: "kabuto", hattone: "wine", hand: "katana", bottoms: "trousers", bottomtone: "charcoal", shoes: "sandals", mood: "serious" },
    kingarthur: { outfit: "armour", extratone: "blue", hat: "goldcrown", back: "cape", hand: "sword", beard: "shortbeard", bottoms: "trousers", bottomtone: "charcoal", shoes: "boots" },
    merlin: { outfit: "robe", outfittone: "purple", extratone: "mustard", hat: "hat", hattone: "purple", hair: "long", hairtone: "silver", beard: "longbeard", hand: "book", shoes: "slippers" },
    robinhood: { outfit: "tunic", outfittone: "green", extratone: "brown", hat: "feathercap", hattone: "green", back: "quiver", hand: "bow", sleeves: "long", bottoms: "leggings", bottomtone: "brown", shoes: "boots" },
    cleopatra: { outfit: "gown", outfittone: "cream", extratone: "mustard", neck: "goldcollar", hair: "hime", hairtone: "black", hat: "circlet", hand: "none", eyes: "almond", shoes: "sandals" },
    genielamp: { kind: "genie", outfit: "vest", outfittone: "purple", extratone: "mustard", hand: "lamp" },
    // Everyday heroes.
    astronaut: { outfit: "spacesuit", extratone: "blue", hat: "helmet", hand: "none", bottoms: "trousers", bottomtone: "cream", shoes: "boots" },
    scientist: { outfit: "lab", extratone: "teal", eyewear: "goggles", neck: "lanyard", hand: "none", bottoms: "trousers", bottomtone: "charcoal", shoes: "trainers" },
    chef: { outfit: "apron", outfittone: "red", extratone: "cream", hat: "chefhat", hand: "none", bottoms: "trousers", bottomtone: "charcoal", shoes: "dress" },
    gardener: { outfit: "dungarees", outfittone: "forest", extratone: "cream", hat: "strawhat", hattone: "green", hand: "plant", shoes: "wellies" },
    painter: { outfit: "stripes", outfittone: "cream", extratone: "blue", hat: "beret", hattone: "red", hand: "paintbrush", bottoms: "trousers", bottomtone: "charcoal", shoes: "dress" },
    builder: { outfit: "flannel", outfittone: "orange", extratone: "charcoal", hat: "hardhat", hand: "hammer", bottoms: "trousers", bottomtone: "blue", shoes: "boots" },
    graduate: { outfit: "robe", outfittone: "charcoal", extratone: "blue", hat: "gradcap", hand: "scroll", shoes: "dress" },
    rainyday: { outfit: "raincoat", outfittone: "mustard", extratone: "blue", hat: "bucket", hattone: "mustard", hand: "umbrella", shoes: "wellies" },
    footballer: { outfit: "kit", outfittone: "red", extratone: "cream", hat: "none", hand: "football", bottoms: "shorts", bottomtone: "cream", shoes: "trainers" },
    rockstar: { outfit: "vest", outfittone: "charcoal", extratone: "red", hair: "mullet", eyewear: "aviators", hand: "guitar", neck: "choker", bottoms: "leggings", bottomtone: "charcoal", shoes: "boots" },
  };

  //: **Each part's own words**, for the pickers, the gallery and the sentence under a face: only those that are not already one plain word.
  const NM_WORDS = {
    hat: "wizard hat", chefhat: "chef's hat", partyhat: "party hat", flowercrown: "flower crown", tricorn: "pirate hat",
    squareglasses: "square glasses", threed: "3D glasses", starglasses: "star shades", heartglasses: "heart shades", visor: "cyber visor",
    thumbsup: "thumbs up", mug: "hot drink", fishingrod: "fishing rod", tableflip: "table flip",
    tee: "T-shirt", scoop: "scoop neck", collar: "shirt and tie", sweater: "jumper", uwu: "uwu",
    crop: "textured crop", sweep: "side-swept fringe", quiff: "soft quiff", messy: "tousled", curls: "short curls",
    wavy: "wavy, to the chin", long: "long and straight", waves: "long waves",
    longcurls: "long curls", buzzline: "buzz with a line", spacebuns: "space buns", twintails: "twin tails", halfup: "half up", hime: "straight with a fringe", shag: "wolf cut", fauxhawk: "faux hawk", flare: "tall spikes",
    chiton: "Greek gown", gi: "martial arts suit", kit: "sports kit", lab: "lab coat", spacesuit: "space suit", hero: "hero suit", varsity: "varsity jacket", vest: "waistcoat", sailor: "sailor suit", turtleneck: "polo neck", stripes: "striped top", flannel: "checked shirt", apron: "apron", coat: "long coat",
    longskirt: "long skirt", dress: "dress", bucket: "bucket hat", tophat: "top hat", strawhat: "straw hat", hardhat: "hard hat", catears: "cat ears", bunnyears: "bunny ears", gradcap: "graduation cap", feathercap: "feathered hat", wingedhelm: "winged helmet", hornedhelm: "horned helmet",
    crestedhelm: "crested helmet", laurel: "laurel wreath", plateband: "ninja headband", kabuto: "samurai helmet", nemes: "pharaoh's headdress", goldcrown: "jewelled crown", monkeyband: "golden headband", moonband: "moon tiara", helmet: "space helmet", cateye: "cat-eye glasses", halfmoon: "half-moon glasses", eyemask: "hero mask",
    scouter: "eye scanner", ninjamask: "ninja mask", rednose: "red nose", shortbeard: "short beard", longbeard: "long beard", handlebar: "handlebar moustache", warpaint: "war paint", thirdeye: "third eye", bolt: "lightning mark", tribal: "ink marks", hearts: "heart cheeks", stars: "star cheeks",
    hearingaid: "hearing aids", halflid: "half closed", button: "button", cat: "cat", stripescarf: "striped scarf", bowtie: "bow tie", goldcollar: "gold collar", jetpack: "jet pack", icecream: "ice cream", boba: "bubble tea", lightblade: "blade of light", monsterball: "capture ball", goldstaff: "golden staff",
    throwingstar: "throwing star", wandmoon: "moon wand", lamp: "lantern", plant: "pot plant", redpanda: "red panda", snowleopard: "snow leopard", forestspirit: "forest spirit", moonrabbit: "moon rabbit", kitsune: "nine-tailed fox", voltling: "voltling (spark critter)", emberling: "emberling (flame critter)",
    leafling: "leafling (sprout critter)", tideling: "tideling (water critter)", wide: "wide",
    wizardpupil: "wizard school pupil", oldwizard: "grey-bearded wizard", monstertrainer: "monster trainer", villageninja: "hidden village ninja", strawhatpirate: "straw hat pirate", moonguardian: "moon guardian", goldenfighter: "golden fighter", starknight: "star knight", starpilot: "star pilot", timetraveller: "time traveller",
    wallscout: "wall scout", detective: "great detective", maskedhero: "masked hero", smalltraveller: "small traveller", spiritcleaner: "bathhouse helper", vampirecount: "vampire count", snowqueen: "snow queen", zeus: "Zeus", athena: "Athena", poseidon: "Poseidon", aphrodite: "Aphrodite", thor: "Thor", odin: "Odin", loki: "Loki",
    anubis: "anubis", anubisgod: "Anubis", medusagorgon: "Medusa", monkeyking: "Monkey King", foxspirit: "fox spirit", kingarthur: "King Arthur", merlin: "Merlin", robinhood: "Robin Hood", cleopatra: "Cleopatra", genielamp: "genie of the lamp", rainyday: "rainy day", rockstar: "rock star",
  };
  const nmWord = (key) => NM_WORDS[key] || String(key || "");
  function nmTitle(key) {
    const word = nmWord(key);
    return word.charAt(0).toUpperCase() + word.slice(1);
  }

  // --- a new Shuffle --------------------------------------------------------------
  //: **These lists are what "fresh" means in a saved style, so they are fixed:** a figure keeps only its number, and one word more here would
  //: dress it anew. More to roll from is a new set with its own name and its own lists (`tests/test_saved_figures_8500.py` holds the rolls).
  //: Colours that go together: the clothes, the legs, the hat, the rest.
  const PALETTES = [
    ["cream", "charcoal", "coral", "coral"], ["teal", "sand", "mustard", "mustard"], ["mustard", "blue", "cream", "wine"], ["coral", "cream", "teal", "teal"], ["blue", "sand", "cream", "orange"], ["wine", "charcoal", "cream", "mustard"],
    ["forest", "sand", "mustard", "cream"], ["pink", "cream", "wine", "wine"], ["lilac", "charcoal", "purple", "cream"], ["sky", "blue", "cream", "coral"], ["orange", "charcoal", "teal", "cream"], ["grey", "wine", "wine", "mustard"],
    ["mint", "brown", "cream", "coral"], ["charcoal", "olive", "olive", "orange"], ["red", "blue", "cream", "cream"], ["olive", "brown", "sand", "red"],
  ];
  //: What goes together, by the sort of day it is: every list is alternatives, and "" is without.
  const THEMES = [
    { outfit: ["tee", "stripes", "hoodie"], bottoms: ["trousers", "shorts", "skirt"], shoes: ["trainers", "trainers", "sandals"], hat: ["", "cap", "bucket", "headphones"], extra: ["hand:boba", "hand:phone", "back:backpack", "hand:skateboard"] },
    { outfit: ["cardigan", "sweater", "turtleneck"], bottoms: ["trousers", "longskirt", "skirt"], shoes: ["dress", "boots", "slippers"], hat: ["", "beret", "beanie"], extra: ["neck:scarf", "hand:mug", "hand:book", "eyewear:glasses", "hand:kitten"] },
    { outfit: ["coat", "raincoat"], bottoms: ["trousers", "leggings"], shoes: ["boots", "wellies"], hat: ["", "bucket", "beanie", "beret"], extra: ["neck:scarf", "hand:umbrella", "neck:stripescarf", "hand:lamp"] },
    { outfit: ["dungarees", "flannel", "apron"], bottoms: ["trousers"], shoes: ["wellies", "boots", "trainers"], hat: ["", "strawhat", "headscarf"], extra: ["hand:plant", "hand:flower", "neck:bandana", "hand:kitten"] },
    { outfit: ["varsity", "kit"], bottoms: ["shorts", "trousers", "leggings"], shoes: ["trainers", "skates"], hat: ["", "cap", "headband"], extra: ["hand:football", "hand:basketball", "neck:medal", "hand:trophy", "hand:pompom"] },
    { outfit: ["vest", "tee", "flannel"], bottoms: ["leggings", "trousers"], shoes: ["boots"], hat: ["", "beanie", "bandana"], extra: ["hand:guitar", "eyewear:aviators", "neck:choker", "hand:mic", "ears:hoops"] },
    { outfit: ["collar", "blazer", "suit", "vest"], bottoms: ["trousers"], shoes: ["dress"], hat: ["", "tophat", "beret"], extra: ["neck:bowtie", "neck:tie", "eyewear:squareglasses", "hand:letter", "hand:laptop"] },
    { outfit: ["dress", "gown", "scoop"], bottoms: ["longskirt", "skirt"], shoes: ["pumps", "sandals"], hat: ["", "flowercrown", "strawhat", "tiara"], extra: ["neck:pearls", "ears:drops", "hand:flower", "neck:pendant"] },
    { outfit: ["tunic", "vest"], bottoms: ["leggings", "trousers"], shoes: ["boots"], hat: ["", "feathercap", "circlet"], extra: ["back:cape", "hand:staff", "back:quiver", "hand:lute", "hand:scroll", "hand:telescope"] },
    { outfit: ["kimono", "gi"], bottoms: ["trousers"], shoes: ["sandals"], hat: ["", "", "headband"], extra: ["hand:lamp", "hand:scroll", "hand:umbrella", "back:kite"] },
    { outfit: ["lab", "turtleneck"], bottoms: ["trousers", "longskirt"], shoes: ["dress", "trainers"], hat: ["", ""], extra: ["eyewear:glasses", "eyewear:goggles", "neck:lanyard", "hand:laptop", "hand:telescope"] },
    { outfit: ["stripes", "tee"], bottoms: ["shorts"], shoes: ["sandals", "skates"], hat: ["strawhat", "bucket", "", "cap"], extra: ["hand:icecream", "hand:camera", "neck:garland", "eyewear:cateye", "eyewear:shades"] },
  ];
  const ANIMALS = ["cat", "fox", "bear", "bunny", "dog", "frog", "panda", "otter", "redpanda", "squirrel", "fennec", "penguin", "owl", "robot", "slime", "mushroom", "leafling", "voltling", "emberling", "tideling", "kitsune", "forestspirit", "moonrabbit", "cloud"].filter((kind) => K.NAME_MARK_CREATURES[kind]);
  //: Kinds whose own drawing is the point: they are given something to hold, not clothes.
  const UNDRESSED = ["robot", "slime", "mushroom", "cloud", "forestspirit", "voltling", "emberling", "tideling", "leafling", "snowman", "pumpkin", "cactus", "jellyfish"];
  const HAIR = {
    feminine: ["long", "waves", "bob", "bun", "ponytail", "longcurls", "curtains", "fringe", "wavy", "locs", "afro", "puffs", "spacebuns", "braids", "twintails", "pixie", "halfup", "hime", "cornrows"],
    masculine: ["crop", "sweep", "quiff", "messy", "undercut", "spiky", "mohawk", "slick", "buzzline", "curls", "locs", "afro", "topknot", "bowl", "shag", "mullet", "fauxhawk", "cornrows"],
    neutral: ["crop", "sweep", "curtains", "messy", "curls", "wavy", "locs", "undercut", "fringe", "afro", "pixie", "bowl", "shag", "topknot", "puffs", "cornrows", "mullet", "halfup"],
  };
  const DYED = ["pink", "teal", "blue", "purple", "green", "red", "silver"];

  const filled = (style) => Object.fromEntries(Object.entries(style).filter(([, value]) => value));

  function rollOf(text) {
    let h = 2166136261;
    for (const ch of text) h = Math.imul(h ^ ch.codePointAt(0), 16777619) >>> 0;
    return (n) => {
      h = Math.imul(h ^ (h >>> 15), 2246822507) >>> 0;
      h = Math.imul(h ^ (h >>> 13), 3266489917) >>> 0;
      h = (h ^ (h >>> 16)) >>> 0;
      return h % n;
    };
  }

  //: One whole outfit from one roll: a sort of day, a palette, one or two things besides. What the name's words said (`said`) is left to them.
  function freshLook(raw, own, said) {
    const roll = rollOf(`${raw.toLowerCase()}:${own.variant || 0}`);
    const one = (list) => list[roll(list.length)];
    const theme = one(THEMES);
    const [outfittone, bottomtone, hattone, extratone] = one(PALETTES);
    const look = ["feminine", "masculine", "neutral"].includes(own.look) ? own.look : said.look || "neutral";
    const creature = !own.kind && !said.animal && roll(100) < 22 ? one(ANIMALS) : "";
    const animal = own.kind && own.kind !== "person" ? own.kind : said.animal || creature;
    const hair = one(HAIR[look] || HAIR.neutral);
    const hat = one(theme.hat);
    const out = {
      kind: creature, outfit: one(theme.outfit), outfittone, bottoms: one(theme.bottoms), bottomtone, shoes: one(theme.shoes), hat, hattone, extratone, hair,
      eyes: one(["", "", "round", "round", "sparkle", "almond", "beady"]), eyetone: one(["brown", "brown", "hazel", "green", "blue", "grey", "amber"]),
      hairtone: roll(9) === 0 ? one(DYED) : "", build: one(["", "", "slim", "sturdy", "round"]), marks: one(["", "", "", "freckles", "blush", "mole", "vitiligo"]),
      beard: look === "masculine" && roll(5) < 2 ? one(["stubble", "shortbeard", "moustache", "goatee", "beard"]) : "none",
    };
    const extras = [...theme.extra];
    for (let left = 1 + roll(2); left > 0; left -= 1) {
      const [part, value] = extras.splice(roll(extras.length), 1)[0].split(":");
      out[part] ||= value;
    }
    leaveAlone(out, { animal, bare: UNDRESSED.includes(animal) || roll(3) === 0, said });
    return filled(out);
  }

  //: What the roll may not have: a creature wears its own face, some wear nothing, and the words of the name keep what they asked for.
  function leaveAlone(out, { animal, bare, said }) {
    if (animal) for (const part of ["eyes", "eyetone", "hair", "hairtone", "marks", "beard", "ears", "eyewear", "shoes", "bottoms", "build"]) delete out[part];
    if (animal && bare) for (const part of ["outfit", "outfittone", "hat"]) delete out[part];
    const words = said.props.filter((prop) => !(said.style.traits || []).includes(prop));
    if (words.some((prop) => K.NAME_MARK_HEAD_KINDS.includes(prop))) delete out.hat;
    if (words.some((prop) => K.NAME_MARK_FACE_KINDS.includes(prop))) delete out.eyewear;
    if (said.hand) delete out.hand;
    if (said.cues.some((cue) => NM_OUTFIT_KINDS.includes(cue))) delete out.outfit;
  }

  //: **A saved style with its costume put on and its Shuffle filled in**; a part the person picked stays theirs. The last answer is kept, since
  //: one figure asks many times a second while it moves.
  let last = { key: null, style: null };
  function nameMarkDressed(own, raw) {
    if (!own || !(own.costume || own.set)) return own;
    const key = `${raw}\n${JSON.stringify(own)}`;
    if (last.key === key) return last.style;
    const costume = NM_COSTUMES[own.costume];
    const rolled = own.set === "fresh" ? freshLook(raw, { ...costume, ...filled(own) }, K.nameMood(raw, { plain: true })) : null;
    //: In a costume a Shuffle turns the person inside it: the face and the hair, never a second set of clothes.
    if (costume && rolled) for (const part of Object.keys(rolled)) if (!["eyes", "eyetone", "hair", "hairtone", "marks", "beard", "build"].includes(part)) delete rolled[part];
    last = { key, style: { ...rolled, ...costume, ...filled(own) } };
    return last.style;
  }

  //: The new parts onto a reading, after the first ones.
  function nameMarkWear(result, own) {
    const { style } = result;
    for (const [part, options] of Object.entries(NM_NEW_PARTS)) {
      const value = own[part];
      if (!value || !options().includes(value)) continue;
      result.wears = true;
      if (!["kind", "costume", "beard", "marks", "eyes"].includes(part)) style[part] = value;
    }
    if (own.set) result.wears = true;
    if (NM_COSTUMES[own.costume]) result.costume = own.costume;
    result.wears ||= Boolean(NM_WEAR[own.outfit]);
    result.clad = Boolean(own.outfit && own.outfit !== "none");
    if (own.eyes && own.eyes !== "none") style.eyePick = own.eyes;
    if (own.kind || own.costume || own.set) {
      //: What the name's hash put on for a plain day gives way to the set.
      const rolled = style.traits || [];
      result.props = result.props.filter((prop) => !rolled.includes(prop) || prop === own.hat || prop === own.eyewear);
      style.accessories = style.accessories.filter((one) => !rolled.includes(one));
      style.features = style.features.filter((one) => !rolled.includes(one) || !["earring", "plaster", "scar"].includes(one));
    }
    if (own.kind) {
      result.animal = own.kind === "person" ? null : own.kind;
      result.mutant = result.limbs = result.wing = null;
    }
    if (NM_BACK_WINGS.includes(own.back)) result.wing = own.back;
    if (own.back === "none") Object.assign(result, { wing: null, unwinged: true });
    if (own.marks) style.features = style.features.filter((one) => !NM_MARKS[one]);
    if (typeof NM_MARKS[own.marks] === "string") style.features.push(own.marks);
    else if (own.marks) style.marks = own.marks;
    if (own.beard) style.accessories = style.accessories.filter((one) => !NM_BEARDS[one]);
    if (typeof NM_BEARDS[own.beard] === "string") style.accessories.push(own.beard);
    else if (own.beard) style.beard = own.beard;
  }

  function pick(value, known) {
    if (value === "none") return "none";
    return known.includes(value) ? value : "";
  }

  function pickHeadAndFace(result, own) {
    for (const [key, kinds, slot] of [["hat", K.NAME_MARK_HAT_KINDS.concat(K.NM_HATS_KNOWN), K.NAME_MARK_HEAD_KINDS], ["eyewear", K.NAME_MARK_EYEWEAR_KINDS.concat(K.NM_FACEWEAR_KNOWN), K.NAME_MARK_FACE_KINDS]]) {
      const chosen = pick(own[key], kinds);
      if (!chosen) continue;
      //: "None" is none: the cool mood's shades come off too.
      if (key === "eyewear" && chosen === "none") result.style.noShades = true;
      result.props = result.props.filter((prop) => !slot.includes(prop));
      result.style.accessories = result.style.accessories.filter((one) => !slot.includes(one));
      if (chosen !== "none") result.props.push(chosen);
    }
  }

  //: The person's own overrides, last, so they win over every reading.
  //: A key the drawing code does not know is ignored rather than drawn.
  //: The budget's one-per-slot still holds: a chosen hat replaces whatever
  //: else sat on the head, chosen eyewear whatever sat on the face.
  //: A saved skin or hair colour: a named tone, or one of the person's own (`#rrggbb`); anything else is left to the name.
  const nameMarkTone = (value, kinds) => (value !== "none" && (hexRgb.six(value) || kinds.includes(value)) ? value : "");

  function nameMarkPicks(result, own) {
    const mood = pick(own.mood, Object.keys(K.NAME_MOOD_LEXICON.moods).concat(["dizzy", "uwu", "laughing", "unimpressed"]));
    if (mood) result.mood = mood === "none" ? null : mood;
    const hair = pick(own.hair, K.NAME_MARK_HAIR_KINDS.concat(Object.keys(K.NAME_MARK_HAIR_ALIASES)));
    if (hair) result.style.hair = hair === "none" ? null : K.NAME_MARK_HAIR_ALIASES[hair] || hair;
    const skin = nameMarkTone(own.skin, K.NAME_MARK_SKIN_KINDS);
    if (skin) result.style.skin = skin;
    const tone = nameMarkTone(own.hairtone, K.NAME_MARK_HAIR_TONE_KINDS);
    if (tone) result.style.hairTone = tone;
    const outfit = pick(own.outfit, NM_OUTFIT_KINDS);
    if (outfit) result.style.outfit = outfit === "none" ? null : outfit;
    pickHeadAndFace(result, own);
    const hand = pick(own.hand, K.nmHandKinds());
    if (hand) result.hand = hand === "none" ? null : hand;
    nameMarkWear(result, own);
  }

  //: The next Shuffle of a saved style: its picks stay, and everything else is dressed anew.
  function nameMarkShuffled(style, by = 1) {
    return { ...style, variant: ((Number(style?.variant) || 0) + by) % 10000, set: "fresh" };
  }

  //: "with a lantern", "with cards": the first things have words of their own (avatars.js), the rest are named.
  function nmHeldWord(kind) {
    const word = nmWord(kind);
    if (kind === "cards") return `with ${word}`;
    return `with ${"aeiou".includes(word[0]) ? "an" : "a"} ${word}`;
  }

  Object.assign(K, { NM_COSTUMES, NM_NEW_PARTS, NM_OUTFIT_KINDS, nameMarkDressed, nameMarkPicks, nameMarkShuffled, nmHeldWord, nmTitle, nmWord });
})();
