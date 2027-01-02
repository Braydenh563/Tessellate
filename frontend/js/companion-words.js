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
    build: { slim: "skinny|thin|slender|lanky|skinny build", sturdy: "strong|muscular|muscly|buff|burly|stocky|broad", round: "chubby|plump|tubby|chunky|fat|curvy" },
    mood: { happy: "smiling|cheerful|joyful|smile|big smile|huge smile|little smile|small smile|grin|big grin", angry: "grumpy|cross", calm: "peaceful|chill", sleepy: "tired", love: "in love|loving", evil: "villain", cool: "cool", cute: "kawaii|adorable" },
  };
  //: A colour said before one of these is that thing's colour; "clothes" and the like are the garment's without choosing one.
  const COLOUR_OF = { kind: "coat", outfit: "outfittone", hat: "hattone", hair: "hairtone", bottoms: "bottomtone", neck: "extratone", back: "extratone", hand: "handtone" };
  const LOOSE = { outfittone: "clothes|outfit|top|clothing", hairtone: "hair|haired", eyetone: "eyes|eyed", bottomtone: "legs|bottoms", hattone: "headwear", skin: "skin|skinned", handtone: "something" };
  const COLOURS = { black: "charcoal", gray: "grey", gold: "mustard", golden: "mustard", yellow: "mustard", navy: "blue", violet: "purple", beige: "sand", tan: "sand", turquoise: "teal", crimson: "red", scarlet: "red", white: "cream", silver: "grey", lime: "green", peach: "coral", burgundy: "wine", maroon: "wine", ginger: "orange" };
  const HAIR_COLOURS = { yellow: "blond", gold: "blond", golden: "blond", orange: "copper", grey: "silver", gray: "silver", charcoal: "black", wine: "red", violet: "purple" };
  const HAIR_ONLY = { blonde: "blond", blond: "blond", brunette: "brown", redhead: "copper", ginger: "copper" };
  //: How big it stands, one of the companion's own sizes (`NMB_SIZES`): said of the whole figure, never of a thing ("a big hat").
  const SIZES = { small: "small|smaller|tiny|little|mini|teeny|wee|miniature|pocket sized", medium: "medium|normal sized|medium sized", large: "big|bigger|large|larger|huge|giant|enormous|massive" };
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

  //: **"No", "without" and "not"** take the next thing off, past an "a", a colour or a word or two ("not a very tall hat"); "or", and an "and"
  //: after "without", carry it on to the one after ("without a hat or glasses").
  const NOT = /^(no|not|without|never|nor|neither|isnt|arent|doesnt|dont|remove|lose|minus|ditch|drop)$/;
  const FILLER = /^(a|an|the|any|his|her|its|their|my|wearing|wear|have|having|with|is|be|too|very|so|really|kind|of|give|it|them|me)$/;
  //: Words that only name a part, so they mean something only when it is taken off, and words that say on their own that a part is bare.
  const NAMED = { costume: "costume|fancy dress|dressed up", shoes: "shoe|footwear", beard: "facial hair", eyewear: "eyewear", neck: "jewellery|jewelry", marks: "tattoo|make up|makeup|mark", hand: "anything in hand" };
  const BARE = { shoes: "barefoot|bare feet", hair: "bald|bald head", beard: "clean shaven", hand: "empty handed|empty hands|holding nothing" };
  //: The words for any one of a kind of thing.
  const ANY = { hat: "hat", eyewear: "glasses", beard: "beard", bottoms: "trousers" };
  //: "The hat", "her red hat": the one it has on.
  const isTheirs = (words, at) => THE.test(words[isColour(words[at - 1]) ? at - 2 : at - 1]);
  const wornPart = (worn, part) => {
    const value = { ...K.NM_COSTUMES[worn.costume], ...worn }[part];
    return value === "none" ? "" : value;
  };
  const THING_OF = Object.fromEntries(Object.entries(COLOUR_OF).slice(1, 5).map(([thing, tone]) => [tone, thing]));
  const partIn = (list, phrase) => Object.keys(list).find((part) => list[part].split("|").includes(phrase));
  const singular = (phrase) => {
    const known = (one) => sayings().has(one) || partIn(NAMED, one) || partIn(BARE, one);
    return [phrase, phrase.replace(/s$/, "")].find(known) || "";
  };

  //: The longest saying that starts here: `[how many words, the saying]`.
  function longestAt(words, at) {
    for (let size = Math.min(4, words.length - at); size; size -= 1) {
      const phrase = singular(words.slice(at, at + size).join(" "));
      if (phrase) return [size, phrase];
    }
    return [0, ""];
  }

  //: Where the words a size is said of stop ("bigger with a hat"), and the words that mean the figure itself ("a tiny one").
  const ENDS = /^(with|wearing|in|on|holding|riding|and|but|than|please|now|again|too|for|of|to|as|give|add|put|who|that|which|whose|like|has|have|having)$/;
  const FIGURE = /^(it|he|she|they|this|that|who|which|one|version|figure|character|companion|creature|buddy|friend|avatar|animal|thing)$/;
  const ofFigure = (rows) => Boolean(rows?.length) && rows.every(([part]) => /^(kind|costume|look|build|mood)$/.test(part));
  const THE = /^(the|his|her|its|their|my)$/;
  //: The noun a size after it is said of: "the ears are big", "make the ears bigger", "her hair is long and big".
  const ADVERB = "(?:too|very|so|really|much|be|to|look|a)";
  const SAID_OF = new RegExp(
    "(?:^| )(?:(\\S+) (?:(?:that|who|which) )?(?:is|are|looks?|should|could|must|needs?)" +
      `|(?:the|his|her|its|their|my) (?!${ADVERB}(?: |$))(\\S+))(?: (?:${ADVERB}|\\S+ and))*$`,
  );

  //: Whose size it is, from the thing it is said of: `whole` for the figure's own, `single` for a part that comes in one
  //: size, `missed` for a thing no part draws.
  const sizeOwner = (thing, rows, words = thing) => {
    if (FIGURE.test(thing) || ofFigure(rows)) return { whole: true };
    return rows && rows.some(([part]) => part !== "colour") ? { single: thing } : { missed: words };
  };

  //: The words after a size, up to where its phrase stops ("bigger and a hat": the hat is another thing): the ones no part
  //: knows, or the owner of the first that one does.
  function sizeWordsAfter(left, at) {
    const from = left[at] === "and" ? at + 1 : at;
    if (from > at && (THE.test(left[from]) || /^an?$/.test(left[from]))) return { phrase: [] };
    const phrase = [];
    for (let i = from; i < left.length && !ENDS.test(left[i]); i += 1) {
      if (FILLER.test(left[i]) || isColour(left[i]) || partIn(SIZES, left[i])) continue;
      const [took, named] = longestAt(left, i);
      if (took || FIGURE.test(left[i])) return { owner: sizeOwner(named || left[i], sayings().get(named), [...phrase, left[i]].join(" ")) };
      phrase.push(left[i]);
    }
    return { phrase };
  }

  //: What the size word before `at` is said of. An ear or a nose has no part, and "large ears" made the whole figure large
  //: (a review of L-general-8500).
  function sizeSaidOf(left, at) {
    const { phrase, owner } = sizeWordsAfter(left, at);
    if (owner) return owner;
    const [, isOf, theirs] = SAID_OF.exec(left.slice(0, at).join(" ")) || [];
    const tail = left[at - 1] || "";
    const known = sayings().get(singular(tail));
    //: "A cat, big and fluffy", "her ears are big and floppy": of what was named before it. Else of the words after: "a girl with big floppy ears".
    const before = isOf || (left[at] === "and" && (theirs || FIGURE.test(tail) || ofFigure(known)));
    if (phrase.length && !before) return { missed: phrase.slice(0, 3).join(" ") };
    const thing = isOf || theirs || (known ? tail : "it");
    return sizeOwner(thing, sayings().get(singular(thing)));
  }

  //: The size words taken out, and the size they give: none of a thing worn or held ("a big hat"), nor after a "not".
  //: `missed`: the sizes asked of something no part draws, and `single`: the parts asked to change size, both to be said back.
  function sizeOut(words) {
    let size = "";
    const left = [...words];
    const [missed, single] = [[], []];
    for (let at = 0; at < left.length; at += 1) {
      const long = partIn(SIZES, left.slice(at, at + 2).join(" "));
      const one = long || partIn(SIZES, left[at]);
      if (!one || longestAt(left, at)[0] > 1 || left.slice(Math.max(0, at - 3), at).some((word) => NOT.test(word))) continue;
      const word = left.splice(at, long ? 2 : 1).join(" ");
      const whose = sizeSaidOf(left, at);
      if (whose.whole) size ||= one;
      else if (whose.single) single.push(whose.single);
      else missed.push(`${word} ${whose.missed}`);
      at -= 1;
    }
    return { size, sized: size ? [size] : [], missed, single, words: left };
  }

  //: What a saying takes off: a costume or a kind goes as itself (never a hat with it), a look is neutral again, the rest is without.
  function takenOff(phrase, colour, no) {
    const rows = sayings().get(phrase) || [[partIn(NAMED, phrase) || partIn(BARE, phrase)]];
    const whole = rows.filter(([part, value]) => value && value !== "person" && (part === "costume" || part === "kind"));
    const off = (whole.length ? whole : rows.filter(([, value]) => value !== "person")).map(([part, value]) => {
      const tone = part === "colour" ? value : COLOUR_OF[part];
      //: "not red hair" is another colour of hair; "no red hat" is no hat.
      if (tone && colour && no === "not") return [tone, "none"];
      const thing = part === "colour" ? THING_OF[value] || value : part;
      return [thing, { kind: "person", look: "neutral" }[thing] || "none"];
    });
    return Object.fromEntries(off);
  }

  //: "Not angry", "not a fox", "no hat": how a thing taken off is said back.
  function withoutWord(off, phrase, spoken) {
    if (off.mood || /tone$/.test(Object.keys(off)[0])) return `not ${phrase}`;
    if ((off.costume && phrase !== "costume") || off.kind || off.look) return `not ${"aeiou".includes(phrase[0]) ? "an" : "a"} ${phrase}`;
    return `no ${spoken}`;
  }

  function isColour(word) {
    return Boolean(COLOURS[word]) || ["outfittone", "hairtone", "eyetone", "skin"].some((part) => optionsOf(part).includes(word));
  }

  //: Whether a "no" said before this word still holds after it.
  function stillNot(not, words, next, took) {
    if (took) return words[next] === "or" || words[next] === "nor" || (not.word === "without" && words[next] === "and");
    const word = words[next - 1];
    if (/^(but|just|only|sure)$/.test(word)) return false;
    if (!FILLER.test(word) && !/^(or|and)$/.test(word)) not.left -= 1;
    return not.left > 0;
  }

  //: "Take the hat off", "get rid of the hat": said before it. "Hat off": said after.
  const startsNot = (words, at) => {
    if (NOT.test(words[at])) return words[at];
    if (words[at] === "get" && words[at + 1] === "rid") return "no";
    return words[at] === "take" && words.slice(at + 1, at + 6).includes("off") ? "no" : "";
  };
  const endsNot = (words, next) => (/^(off|gone|away)$/.test(words[next]) ? { word: "no", left: 0 } : null);
  //: Ways of talking that hold a part's word and mean none: "I would love a cat", "a hat would be cool".
  //: **How a size is asked for in talk, put plainly**: "a little bigger" is bigger, not little; "less big" and "too big" are
  //: smaller; "not so small, bigger" is one wish. Without this each gave the opposite size, or none.
  const SMALL = "small|little|tiny|mini|teeny|wee", LARGE = "big|large|huge|giant|enormous|massive";
  const MORE = "(?=(?:bigger|larger|smaller)\\b)";
  const PLAIN_SIZES = [
    [new RegExp(`\\b(?:less|(?<!not )too) (?:${LARGE})\\b`, "g"), "smaller"],
    [new RegExp(`\\b(?:less|(?<!not )too) (?:${SMALL})\\b`, "g"), "bigger"],
    [new RegExp(`\\b(?:not|isnt) (?:(?:so|too|as|that|quite) )?(?:${SMALL}|${LARGE}) (?:(?:but|and|make (?:it|him|her|them)) )*${MORE}`, "g"), ""],
    [new RegExp(`\\b(?:just )?(?:a )?(?:little|tiny|wee|tad|touch|bit|slightly)(?: bit)? ${MORE}`, "g"), ""],
  ];
  const plainSizes = (text) => PLAIN_SIZES.reduce((now, [from, to]) => now.replace(from, to), text);
  const TALK = /\b(i|we|id|would|you|really|also) (really )?(love|like)\b|\bwould (be|look) (so |really |very )?\w+|\b(a )?(little|tiny|wee) bit\b/g;

  //: A colour with nothing named is for the whole of it.
  function wholeColour(word, say) {
    const whole = word && colourFor("coat", word);
    if (whole) say(whole);
    return whole;
  }

  //: `{ style, said, size, missed, single }`: the parts the words ask for ("none" for one taken off), and what was understood, in the order it was said.
  //: "The hat" is the one it has on (`worn`, a style), whichever that is: "make the hat red" put a bucket hat over the crown.
  function nameMarkFromWords(text, worn = {}) {
    const { size, sized, missed, single, words } = sizeOut(plainSizes(plainOf(text)).replace(TALK, " ").split(" ").filter(Boolean));
    const [style, said] = [{}, sized];
    let colour = "";
    //: The colour's place in the last thing said, for "make the raincoat pink".
    let last = null;
    let not = null;
    const off = {};
    const say = (word) => said.includes(word) || said.push(word);
    //: The colour goes with its thing when it is said back ("pink umbrella"); hair and eyes say theirs with their own colour.
    const paint = (slot, phrase) => {
      const tone = colourFor(slot, colour);
      keep(slot, tone);
      const at = said.indexOf(phrase);
      if (at >= 0 && tone && style[slot] === tone && slot !== "hairtone") said[at] = `${K.nmWord(tone)} ${phrase}`;
    };
    const keep = (part, value) => {
      //: What is asked for wins over what was taken off before it: "not a fox, a cat".
      if ((style[part] && !off[part]) || !value) return;
      delete off[part];
      style[part] = value;
      const word = K.nmWord(value) + ({ hairtone: " hair", eyetone: " eyes", skin: " skin" }[part] || "");
      if (/^(hair|eye)tone$|^(?!look$|coat$|.*tone$)/.test(part) && value !== "person") say(word);
    };
    const wear = (phrase, theirs) => {
      const bare = partIn(BARE, phrase);
      if (bare) return takeOff(phrase, phrase);
      for (const [part, picked] of sayings().get(phrase) || []) {
        const value = (theirs && ANY[part] === phrase && wornPart(worn, part)) || picked;
        const slot = part === "colour" ? value : COLOUR_OF[part];
        if (part !== "colour") keep(part, value);
        const thing = slot && value !== "person" ? [slot, part === "colour" ? "" : K.nmWord(value)] : null;
        if (colour && thing) paint(...thing);
        last = thing || last;
      }
    };
    const takeOff = (phrase, spoken) => {
      const gone = takenOff(phrase, colour, not?.word);
      for (const [part, value] of Object.entries(gone)) if (!style[part]) style[part] = off[part] = value;
      say(not ? withoutWord(gone, /tone$/.test(Object.keys(gone)[0]) ? `${colour} ${phrase}` : phrase, spoken) : spoken);
    };
    const hairOnly = (word) => {
      if (!not) return keep("hairtone", HAIR_ONLY[word]);
      if (!style.hairtone) style.hairtone = off.hairtone = "none";
      say(`not ${word}`);
      not = null;
    };
    for (let at = 0; at < words.length; ) {
      const [took, phrase] = longestAt(words, at);
      const word = words[at];
      if (took < 2 && startsNot(words, at)) not = { word: startsNot(words, at), left: 3 };
      //: Said of a person, not of a thing: the hair, whatever comes next.
      else if (HAIR_ONLY[word]) hairOnly(word);
      else if (isColour(word) && took < 2) colour = word;
      else {
        if (took) not ||= endsNot(words, at + took);
        if (not && took) takeOff(phrase, words.slice(at, at + took).join(" "));
        else wear(phrase, isTheirs(words, at));
        if (not && !stillNot(not, words, at + (took || 1), took)) not = null;
        if (took) colour = "";
        at += Math.max(0, took - 1);
      }
      at += 1;
    }
    const left = not ? "" : colour;
    if (left && last) paint(...last);
    const whole = last ? "" : wholeColour(left, say);
    //: A kind said beside a costume wears it ("a fox knight"), and a person's words choose a person only when nothing else did.
    if (style.kind === "person" && K.NM_COSTUMES[style.costume]) delete style.kind;
    return { style, said, ...(size && { size }), ...(missed.length && { missed }), ...(single.length && { single }), ...(whole && { whole }) };
  }

  //: **Said whole, it is a new figure** (L-general-8500, a blind tester: "a cosy cat with round glasses and a scarf" kept the last one's
  //: wizard hat, beard and cloak, and hid the scarf). Naming what it is starts afresh; "make it a dragon" or "turn her into a fox" changes this one.
  const CHANGING = /\b(make|turn|change|swap|give|add|put|keep|now|instead|still|remove|take|into|same|him|her|it|them|me|its)\b/;
  //: "The fox needs a hat" and "my cat is too small" speak of the one that is there.
  const OF_THIS_ONE = /^(the|my|this|that|your)\b.*\b(should|needs?|wants?|could|must|(is|are|looks?) too)\b/;
  const nameMarkIsNew = (text, style) => Boolean(style.kind && style.kind !== "none") && ![CHANGING, OF_THIS_ONE].some((one) => one.test(plainOf(text)));

  //: **Onto a style that is there already**: only the parts the words name change. A costume is its own clothes, so it takes the place of the
  //: picked parts it brings; what it does not bring stays.
  function nameMarkPutOn(style, words) {
    const out = { ...style };
    for (const part of Object.keys(K.NM_COSTUMES[words.costume] || {})) delete out[part];
    Object.assign(out, words);
    //: "Holding something pink" with empty hands is something to hold.
    if (words.handtone && words.handtone !== "none" && !out.hand && !K.NM_COSTUMES[out.costume]?.hand) out.hand = "balloon";
    for (const part of Object.keys(out)) if (out[part] === "none" && /tone$|^(skin|costume)$/.test(part)) delete out[part];
    return out;
  }

  Object.assign(K, { nameMarkFromWords, nameMarkIsNew, nameMarkPutOn, nameMarkSayings: sayings });
})();
