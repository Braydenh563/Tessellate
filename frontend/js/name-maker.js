// name-maker.js: a random name for the field beside the button (the owner, 2026-12-26; L-general-8500): your own name in
// Profile and on the welcome, your companion, a companion you save, a persona. No model and no network.
// Lazy: fetched at the first press of a `[data-name-for]` button.
(() => {
  //: One space-separated list a kind of name. Given names come from many places and none leans one way: the picker does not know who asks.
  const words = (text) => text.split(" ");
  const GIVEN = words("Alex Amari Ari Ash Avery Bay Blake Casey Cleo Dara Devon Eden Ellis Emery Finley Frankie Hana Harper Hayden Imani Indigo Isa Jamie Jesse Jo Jules Kai Kei Kiran Lee Lennox Lior Marlowe Mika Morgan Nico Nikita Noor Oakley Quinn Ravi Reese Remy Rio Robin Rowan Sage Sam Sasha Shay Sidney Sol Tal Taylor Toni Uma Yuki Zuri");
  const SURNAMES = words("Ashdown Bellweather Calloway Drummond Everly Fairbourne Greenwood Hollis Ingram Kestrel Larkspur Merriweather Northcott Okafor Pemberley Quill Ravenna Sato Thackeray Underhill Vale Winterbourne Yarrow");
  const QUALITIES = words("Quiet Curious Clever Bright Gentle Patient Merry Bold Steady Wandering Thoughtful Sunny");
  const CREATURES = words("Otter Heron Badger Fox Owl Hare Raven Lynx Turtle Panda Sparrow Bear");
  const PET = words("Biscuit Pickle Waffle Mochi Pebble Button Noodle Pudding Clementine Tofu Marbles Sprout Pippin Crumpet Juniper Maple Dumpling Peanut Ziggy Bramble Toffee Nutmeg Widget Figaro Tansy Bobbin Muffin Poppy Dibble Truffle");
  //: What a companion's own kind suggests, one name in two of the time; every other kind draws from the pet names.
  const THEMES = [
    ["octopus duck shark axolotl crab seal turtle jellyfish tideling kraken penguin otter mermaid frog", "Coral Ripple Puddle Bubbles Marina Splash Kelp Tidepool Barnacle Lagoon Driftwood Captain-Brine"],
    ["dragon phoenix emberling oni dino", "Ember Cinder Blaze Sparky Scorch Kindle Saffron Smoulder Singe Flicker Ashling Paprika"],
    ["leafling forestspirit mushroom cactus pumpkin deer faun jackalope hedgehog squirrel", "Moss Fern Acorn Clover Thistle Bracken Hazel Willow Sorrel Twig Conker Toadstool"],
    ["cloud snowman yeti pegasus unicorn moonrabbit griffin bird owl parrot bat voltling", "Nimbus Zephyr Luna Comet Drizzle Skylark Aurora Gust Halo Stratus Bolt Snowdrop"],
    ["ghost zombie mummy medusa cyclops anubis golem minotaur goblin troll genie", "Boo Mortimer Crypta Gloom Wisp Barnaby Rattles Umbra Hex Grimsby Cobweb Boulder"],
    ["robot alien slime", "Gizmo Sprocket Cog Bleep Orbit Pixel Zorp Dynamo Ratchet Quark Blip Vector"],
  ].map(([kinds, names]) => [words(kinds), words(names)]);
  const TITLES = words("Brave Bold Small Sleepy Great Wise Hungry Curious Magnificent Mild");
  const FIRST = words("Bi Bo Dee Fi Jo Ka Lu Mi Mo Ni Pi Po Ro Ta Tu Wi Zu");
  const LAST = words("bble bo dget kka lo mba mble nk nzo ppy ri sko tti xie zz");
  const ROLES = words("Captain Professor Coach Doctor Chef Detective Sergeant Librarian Auntie Uncle");
  const TRADES = words("Quill Marlow Inkwell Thistlewood Penhallow Fable Brisk Candour Footnote Margin Sterling Whimsy");

  const MADE = {
    person: (pick) => pick([() => pick(GIVEN), () => pick(GIVEN), () => `${pick(GIVEN)} ${pick(SURNAMES)}`, () => `${pick(QUALITIES)} ${pick(CREATURES)}`])(),
    companion: (pick, about) => {
      const theme = THEMES.find(([kinds]) => kinds.includes(about))?.[1];
      const name = pick([theme || PET, PET, theme || PET, null]);
      const first = name ? pick(name).replace("-", " ") : pick(FIRST) + pick(LAST);
      return pick([0, 1, 2, 3, 4]) || first.includes(" ") ? first : `${first} the ${pick(TITLES)}`;
    },
    persona: (pick) => `${pick(ROLES)} ${pick(TRADES)}`,
  };

  //: The last names given, so a press never gives one back at once; `avoid` is what is taken (the saved companions).
  const given = [];
  function make(kind, { about = "", avoid = [], max = 60, random = Math.random } = {}) {
    const pick = (list) => list[Math.floor(random() * list.length)];
    const taken = new Set([...given, ...avoid].map((name) => name.toLowerCase()));
    let name = "";
    for (let tries = 0; tries < 40; tries += 1) {
      name = MADE[kind](pick, about);
      if (name.length <= max && !taken.has(name.toLowerCase())) break;
    }
    given.push(name);
    if (given.length > 16) given.shift();
    return name;
  }

  //: As typing does: the field's own listeners save it, preview it and redraw the face read from it.
  function put(input, name) {
    input.value = name;
    for (const type of ["input", "change"]) input.dispatchEvent(new Event(type, { bubbles: true }));
  }

  //: A name the person typed is one press of Undo away; one of ours is not worth a notice, nor is a field whose own save offers Undo (`saves`).
  function fill(button, { about, avoid, saves } = {}) {
    const input = document.getElementById(button.dataset.nameFor);
    if (!input) return;
    const was = input.value.trim();
    const typed = was && !given.includes(was);
    const name = make(button.dataset.nameKind, { about, avoid, max: input.maxLength > 0 ? input.maxLength : 60 });
    put(input, name);
    announce(name);
    if (typed && !saves) toast(`“${was}” is now “${name}”.`, false, { action: ["Undo", () => put(document.getElementById(button.dataset.nameFor) || input, was)] });
  }

  SURFACES.nameMaker = { make, fill };
})();
