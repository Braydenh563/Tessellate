// companion-words.js: a character from a few words ("a red panda in a yellow raincoat"), with no model (L-general-8500)
// Loaded with the builder. The parts' own words come from their one list (`nmWord`); here are only the other ways to say them.
(() => {
  const K = window.AvatarKit;
  //: The famous ones a person may name bring the type, drawn our own way (avatars-costumes.js): no one's character, only a nod.
  const COSTUME_SAYINGS = {
    wizardpupil: "harry potter|hogwarts|hermione|ron weasley|gryffindor|slytherin|ravenclaw|hufflepuff|wizard school|witch school|young wizard", oldwizard: "gandalf|dumbledore|old wizard|wizard|sorcerer|sorceress",
    monstertrainer: "pokemon|pokemon trainer|ash ketchum|digimon|trainer", villageninja: "naruto|sasuke|kakashi|ninja|shinobi", strawhatpirate: "one piece|luffy|straw hat luffy|pirate",
    moonguardian: "sailor moon|magical girl", goldenfighter: "dragon ball|goku|vegeta|saiyan|super saiyan", starknight: "star wars|jedi|luke skywalker|obi wan|sith|space knight", starpilot: "star trek|space pilot|mandalorian",
    timetraveller: "doctor who|time lord|steampunk", wallscout: "attack on titan|eren|levi ackerman|demon slayer|tanjiro", detective: "sherlock|sherlock holmes|poirot", maskedhero: "superman|batman|spider man|spiderman|wonder woman|marvel|avengers|superhero|super hero",
    smalltraveller: "hobbit|frodo|bilbo|lord of the rings|samwise", spiritcleaner: "spirited away|ghibli|studio ghibli|chihiro", vampirecount: "dracula|vampire|twilight", snowqueen: "elsa|frozen|ice queen|narnia",
    zeus: "jupiter|greek god", athena: "minerva|greek goddess", poseidon: "neptune|percy jackson|sea god", aphrodite: "venus", thor: "norse god|thunder god", odin: "wotan", loki: "trickster god", valkyrie: "viking|norse warrior|shieldmaiden",
    anubisgod: "egyptian god", pharaoh: "tutankhamun|egyptian king|ramses", medusagorgon: "gorgon", monkeyking: "sun wukong|wukong|journey to the west", foxspirit: "kitsune|inari", samurai: "ronin|shogun|mulan", kingarthur: "king|knight|camelot|lancelot", merlin: "druid",
    robinhood: "archer|katniss|legolas", cleopatra: "egyptian queen", genielamp: "aladdin|genie", astronaut: "spaceman|cosmonaut|nasa", scientist: "doctor|professor|chemist", chef: "cook|baker", gardener: "farmer", painter: "artist", builder: "construction worker", graduate: "student|scholar",
    rainyday: "rain", footballer: "soccer player|football player|sporty", rockstar: "punk|guitarist|musician|rocker",
  };
  const PART_SAYINGS = {
    kind: { voltling: "pikachu|electric critter|spark critter|voltling", emberling: "charmander|fire critter|flame critter|emberling", leafling: "bulbasaur|plant critter|leaf critter|leafling", tideling: "squirtle|water critter|tideling", forestspirit: "totoro|tree spirit|groot|wood spirit", kitsune: "nine tailed fox|fox spirit", bunny: "rabbit", dog: "puppy|pup", cat: "kitty", pig: "piglet", chick: "chicken", octopus: "squid", snake: "serpent", jellyfish: "jelly fish", robot: "android|droid", mushroom: "toadstool|toad", oni: "ogre|demon", faun: "satyr", pegasus: "winged horse", person: "human|girl|boy|woman|man|lady|guy" },
    look: { feminine: "girl|woman|lady|feminine|princess|queen", masculine: "boy|man|guy|masculine|prince" },
    outfit: { tee: "t shirt|tshirt|shirt", sweater: "sweater|jersey", collar: "smart shirt|office", lab: "labcoat", vest: "vest", stripes: "striped shirt|stripy top|stripes", dungarees: "overalls", armour: "armor", kit: "football shirt", coat: "trench coat|coat|jacket", gi: "karate|judo", tunic: "medieval", gown: "ball gown", raincoat: "rain coat|mac" },
    hat: { hat: "wizards hat|witch hat|pointy hat", tricorn: "pirates hat", hijab: "head covering", helmet: "helmet", goldcrown: "big crown", bucket: "hat", hood: "hooded" },
    eyewear: { shades: "sunglasses|sun glasses", glasses: "specs|spectacles|round glasses", eyepatch: "eye patch", starglasses: "star glasses", heartglasses: "heart glasses", threed: "3d glasses" },
    hair: { afro: "afro hair", buzzline: "buzz cut|shaved head", crop: "short hair", long: "long hair", curls: "curly hair|curly", longcurls: "long curly hair", wavy: "wavy hair", flare: "anime hair", bun: "hair bun", mohawk: "mohican", locs: "dreadlocks|dreads" },
    beard: { moustache: "mustache", longbeard: "big beard" }, marks: { bolt: "lightning scar|lightning bolt mark", vitiligo: "skin patches" }, ears: { hoops: "hoop earrings|earrings", studs: "stud earrings", drops: "drop earrings", hearingaid: "hearing aid" },
    neck: { pearls: "pearl necklace", pendant: "necklace", lanyard: "name badge" }, back: { cape: "cloak", angel: "angel wings|wings|angel", fairy: "fairy wings|fairy", butterfly: "butterfly wings", bat: "bat wings", dragon: "dragon wings", shell: "turtle shell", backpack: "rucksack|bag" },
    bottoms: { trousers: "pants|jeans", skirt: "short skirt" }, shoes: { trainers: "sneakers", wellies: "wellington boots|rain boots|gumboots", skates: "roller skates", pumps: "heels|high heels", dress: "smart shoes" }, build: { slim: "thin|skinny", sturdy: "strong|muscular|buff", round: "chubby|plump|tubby" },
    hand: { mug: "coffee|tea|cup of tea|mug", boba: "boba tea", lightblade: "lightsaber|light sabre|lightsabre|light saber", thunderbolt: "lightning", lamp: "lamp", plant: "plant", monsterball: "pokeball|poke ball", basketball: "basket ball", football: "soccer ball|ball", teddy: "teddy bear|plush", laptop: "computer", throwingstar: "shuriken", kitten: "pet cat", controller: "gamepad|video game|gamer", mic: "singing|singer" },
    mood: { happy: "smiling|cheerful|joyful", angry: "grumpy|cross", calm: "peaceful|chill", sleepy: "tired", love: "in love|loving", evil: "villain", cool: "cool", cute: "kawaii|adorable" },
  };
  //: A colour said before one of these is that thing's colour; "clothes" and the like are the garment's without choosing one.
  const COLOUR_OF = { outfit: "outfittone", hat: "hattone", hair: "hairtone", bottoms: "bottomtone", neck: "extratone", back: "extratone" };
  const LOOSE = { outfittone: "clothes|outfit|top|clothing", hairtone: "hair|haired", eyetone: "eyes|eyed", bottomtone: "legs|bottoms", hattone: "headwear", skin: "skin|skinned" };
  const COLOURS = { gray: "grey", gold: "mustard", golden: "mustard", yellow: "mustard", navy: "blue", violet: "purple", beige: "sand", tan: "sand", turquoise: "teal", crimson: "red", scarlet: "red", white: "cream", silver: "grey", lime: "green", peach: "coral", burgundy: "wine", maroon: "wine", ginger: "orange" };
  const HAIR_COLOURS = { yellow: "blond", gold: "blond", golden: "blond", orange: "copper", grey: "silver", gray: "silver", charcoal: "black", wine: "red", violet: "purple" };
  const HAIR_ONLY = { blonde: "blond", blond: "blond", brunette: "brown", redhead: "copper", ginger: "copper" };
  const plainOf = (text) => String(text || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f'’]/g, "").replace(/\([^)]*\)/g, " ").replace(/[^a-z0-9]+/g, " ").trim();

  //: Every saying, one table built at the first use: "yellow raincoat" is looked up as words, longest first.
  function sayings() {
    if (sayings.table) return sayings.table;
    const table = new Map();
    const add = (text, part, value) => {
      const word = plainOf(text);
      if (word && !table.has(word)) table.set(word, []);
      if (word && !table.get(word).some((one) => one[0] === part)) table.get(word).push([part, value]);
    };
    for (const [value, text] of Object.entries(COSTUME_SAYINGS)) for (const one of text.split("|")) add(one, "costume", value);
    for (const [part, values] of Object.entries(PART_SAYINGS)) for (const [value, text] of Object.entries(values)) for (const one of text.split("|")) add(one, part, value);
    for (const [part, text] of Object.entries(LOOSE)) for (const one of text.split("|")) add(one, "colour", part);
    const own = PROFILE_LOOK_PARTS.filter(([key]) => !/tone$|^(skin|sleeves|eyes)$/.test(key));
    for (const [key, , options] of own) for (const value of options()) if (!table.has(plainOf(K.nmWord(value)))) add(K.nmWord(value), key, value);
    return (sayings.table = table);
  }

  const optionsOf = (part) => PROFILE_LOOK_PARTS.find(([key]) => key === part)[2]();
  function colourFor(part, word) {
    const known = optionsOf(part);
    const turned = part === "hairtone" ? HAIR_COLOURS[word] : null;
    return [turned, word, COLOURS[word]].find((one) => one && known.includes(one)) || "";
  }

  //: `{ style, said }`: the parts the words ask for, and what was understood, in the order it was said.
  function nameMarkFromWords(text) {
    const table = sayings();
    const words = plainOf(text).split(" ").filter(Boolean);
    const [style, said] = [{}, []];
    let colour = "";
    const keep = (part, value) => {
      if (style[part] || !value) return;
      style[part] = value;
      const word = K.nmWord(value) + ({ hairtone: " hair", eyetone: " eyes", skin: " skin" }[part] || "");
      if (/^(hair|eye)tone$|^(?!look$|.*tone$)/.test(part) && value !== "person" && !said.includes(word)) said.push(word);
    };
    const singular = (phrase) => (table.has(phrase) ? phrase : phrase.replace(/s$/, ""));
    for (let at = 0; at < words.length; ) {
      let size = Math.min(4, words.length - at);
      while (size && !table.has(singular(words.slice(at, at + size).join(" ")))) size -= 1;
      const word = words[at];
      const isColour = [...optionsOf("outfittone"), ...optionsOf("hairtone"), ...optionsOf("eyetone"), ...optionsOf("skin"), ...Object.keys(COLOURS)].includes(word);
      //: Said of a person, not of a thing: the hair, whatever comes next.
      if (HAIR_ONLY[word]) {
        keep("hairtone", HAIR_ONLY[word]);
        at += 1;
        continue;
      }
      if (isColour && size < 2) {
        colour = word;
        at += 1;
        continue;
      }
      for (const [part, value] of size ? table.get(singular(words.slice(at, at + size).join(" "))) : []) {
        const slot = part === "colour" ? value : COLOUR_OF[part];
        if (part !== "colour") keep(part, value);
        if (colour && slot) keep(slot, colourFor(slot, colour));
      }
      if (size) colour = "";
      at += size || 1;
    }
    //: A kind said beside a costume wears it ("a fox knight"), and a person's words choose a person only when nothing else did.
    if (style.kind === "person" && style.costume) delete style.kind;
    return { style, said };
  }

  Object.assign(K, { nameMarkFromWords, nameMarkSayings: sayings });
})();
