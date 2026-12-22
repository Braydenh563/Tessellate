// icon-picker.js: the one icon and emoji picker (MINDMAP_PLAN.md decisions
// 43 to 46; INBOX 642, the owner: "an emoji and icon widget library which can
// be dragged and placed in the whiteboard and mindmap and which are also
// available in text editors and formatting toolbars").
//
// One lazy module, fetched with its stylesheet on first use by
// `pickIconOrEmoji` (editor.js), so every surface that offers an icon or an emoji opens
// the same panel: a map topic's icon slot, the board's and the map's Insert
// menu (a placed sticker), the note and document formatting toolbars and the
// "/" menu. Taken from Photoshop's Glyphs panel (search, a Recent row) and
// Miro's icon panel (drag a tile onto the canvas).
//
// Its anatomy, from the recipe index's own rows:
//
//   - the popover shell (`.help-popover`, placed by `placeHelpPopover`,
//     lifted to <body>), with a dialog head and its X;
//   - a `.search-field` that filters as you type, over names and categories;
//   - a `.tabs-line` of two under the head, Emoji and Icons, when a surface offers both;
//   - one `role="listbox"` grid of `role="option"` tiles under group heads,
//     Recent first (this device, twenty: a per-person convenience, so local
//     storage, and the panel draws correctly without it).
//
// **Nothing is fetched.** The icons are the vendored Phosphor font's names,
// read off its own stylesheet (`/vendor/phosphor/style.css`, already loaded at
// boot), so there is no second list to keep in step with the font. The emoji
// are every one Unicode has up to emoji 15.0 (1,870), with CLDR's names and
// keywords, GitHub's `:shortcode:` names and the five skin tones: the vendored
// table `/vendor/emoji/emoji.json` (`scripts/build_emoji_data.py`, emojibase,
// MIT), fetched when this file loads, never at boot (L-ui-modernisation-1375).
//
// **Keys:** arrows move through the grid (Up and Down by a row), Home and End,
// Enter or Space picks, Escape closes and hands focus back to whatever opened
// it; typing a letter in the grid goes back to the search field. **Drag:**
// every tile carries its glyph as plain text (a drop into any text box inserts
// it: an emoji as itself, an icon as `:ph-name:`) and as
// `application/x-memorymap-icon`, which the board and the map read.
//

(() => {
  //: **Japanese emoticons** (kaomoji; INBOX 904 B81). `[name, text, aliases]`,
  //: an array rather than the symbols' space and equals delimited strings,
  //: because the faces are made of commas, equals signs and backslashes.
  //: Names are what the tile says; the aliases are the words people type.
  const ICON_KAOMOJI = [
    ["shrug", "¯\\_(ツ)_/¯", "idk dunno whatever meh who knows"],
    ["table flip", "(╯°□°)╯︵ ┻━┻", "flip table rage angry mad"],
    ["table back", "┬─┬ ノ( ゜-゜ノ)", "put table back calm unflip"],
    ["rage flip", "(ノಠ益ಠ)ノ彡┻━┻", "table flip furious angry mad"],
    ["happy", "(＾▽＾)", "smile glad cheerful pleased"],
    ["big smile", "(≧▽≦)", "happy grin laugh delighted"],
    ["cheer", "\\(^o^)/", "yay hooray happy celebrate arms up"],
    ["yay", "ヽ(>∀<☆)ノ", "happy excited celebrate cheer"],
    ["cute", "(｡◕‿◕｡)", "sweet happy kawaii smile"],
    ["wink", "(^_~)", "joke flirt"],
    ["blush", "(*/ω＼)", "shy embarrassed bashful"],
    ["love", "(♡´▽`♡)", "heart hearts crush adore"],
    ["hug", "(づ｡◕‿‿◕｡)づ", "hugs cuddle embrace comfort"],
    ["crying", "(T_T)", "cry sad tears sob upset"],
    ["sobbing", "(╥﹏╥)", "cry crying sad tears heartbroken"],
    ["sad", "(︶︹︺)", "unhappy down blue upset"],
    ["angry", "(｀Д´)", "mad furious rage upset annoyed"],
    ["disapproval", "ಠ_ಠ", "disapprove stare judging unimpressed look"],
    ["facepalm", "(－‸ლ)", "oh no ugh fail embarrassed"],
    ["surprised", "Σ(°ロ°)", "shock shocked gasp omg wow"],
    ["confused", "(°ー°〃)", "puzzled what huh unsure"],
    ["worried", "(；一_一)", "nervous anxious uneasy concerned"],
    ["nervous", "(°▽°;)", "sweat awkward anxious oops"],
    ["tired", "(´-ω-`)", "sleepy exhausted weary"],
    ["sleeping", "(－_－) zzZ", "sleep sleepy nap zzz tired"],
    ["bow", "m(_ _)m", "sorry thanks thank you apologise respect please"],
    ["salute", "(￣^￣)ゞ", "yes sir ok roger"],
    ["thumbs up", "(b ᵔ▽ᵔ)b", "good great ok approve like"],
    ["wave", "(￣▽￣)ノ", "hello hi bye goodbye"],
    ["pointing", "(☞ﾟヮﾟ)☞", "you this that point"],
    ["dancing", "♪(┌・。・)┌", "dance music party"],
    ["running away", "ε=ε=┏( ・_・)┛", "run flee escape leave"],
    ["lenny face", "( ͡° ͜ʖ ͡°)", "lenny smirk cheeky"],
    ["cool", "(⌐■_■)", "sunglasses shades chill"],
    ["bear", "ʕ•ᴥ•ʔ", "animal teddy cute"],
    ["cat", "(=^･ω･^=)", "kitty kitten neko animal"],
    ["magic", "(ﾉ◕ヮ◕)ﾉ*:･ﾟ✧", "sparkle sparkles wand wizard"],
  ];

  //: This file's only mutable state, one object (the global-scope ratchet): the
  //: emoji table once fetched (`data`), the groups parsed from it, the icon and
  //: symbol groups likewise, and the open panel.
  const iconPickerState = { data: null, loading: null, emojiGroups: null, symbolGroups: null, phGroups: null, open: null };

  //: **The emoji table, fetched once** (128 KB, 41 KB on the wire, then the service
  //: worker's copy). Asked for when this file loads, so it is usually in by the
  //: time the panel has opened; a failed fetch (the file gone) is asked again next time.
  iconPickerState.loadEmoji = () => {
    iconPickerState.loading ||= api("/vendor/emoji/emoji.json", { silent: true })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((data) => {
        iconPickerState.data = data;
      })
      .catch(() => {
        iconPickerState.loading = null;
      });
    return iconPickerState.loading;
  };

  //: `[shortcode, glyph]` pairs for the document editor's completion, GitHub's
  //: names from the table's fourth column. A window property, because
  //: documents-prose.js is a different script that may run before this lazy one is
  //: in. Null until the table has come: the caller asks again at its next keystroke.
  window.iconShortcodes = () => {
    if (!iconPickerState.data) {
      iconPickerState.loadEmoji();
      return null;
    }
    if (!iconPickerState.shortcodes) {
      iconPickerState.shortcodes = [];
      for (const group of iconPickerState.data.groups) {
        for (const [glyph, , , codes] of group.items) {
          for (const code of (codes || "").split(" ").filter(Boolean)) iconPickerState.shortcodes.push([code, glyph]);
        }
      }
    }
    return iconPickerState.shortcodes;
  };

  //: **The symbols tab** (INBOX 1544): characters a keyboard does not have, in
  //: groups, `[key, heading, "name=glyph name=glyph ..."]`. A pick
  //: is the character itself (`kind: "symbol"`, inserted as text). A property of
  //: `iconPickerState`, not new names in the shared scope. Accented letters, units,
  //: Roman numerals, box drawing and the "More" groups (L-ui-modernisation-1380)
  //: are named from Unicode's own names, lower case.
  iconPickerState.symbolSource = [
    ["arrows", "Arrows",
      "left_arrow=\u{2190} right_arrow=\u{2192} up_arrow=\u{2191} down_arrow=\u{2193} " +
      "left_right_arrow=\u{2194} up_down_arrow=\u{2195} double_right_arrow=\u{21D2} " +
      "double_left_arrow=\u{21D0} double_left_right_arrow=\u{21D4} north_east_arrow=\u{2197} " +
      "south_east_arrow=\u{2198} south_west_arrow=\u{2199} north_west_arrow=\u{2196} return_arrow=\u{21B5} " +
      "clockwise_arrow=\u{21BB} anticlockwise_arrow=\u{21BA} long_right_arrow=\u{27F6} maps_to=\u{21A6} " +
      "heavy_right_arrow=\u{279C} triangle_right=\u{25B6} triangle_left=\u{25C0} triangle_up=\u{25B2} " +
      "triangle_down=\u{25BC} "],
    ["arrows_more", "More arrows",
      "up_double_arrow=\u{21D1} down_double_arrow=\u{21D3} right_arrow_over_left_arrow=\u{21C4} " +
      "left_arrow_over_right_arrow=\u{21C6} up_arrow_left_of_down_arrow=\u{21C5} " +
      "left_arrow_with_hook=\u{21A9} right_arrow_with_hook=\u{21AA} " +
      "arrow_pointing_right_then_curving_up=\u{2934} arrow_pointing_right_then_curving_down=\u{2935} " +
      "anticlockwise_top_semicircle_arrow=\u{21B6} clockwise_top_semicircle_arrow=\u{21B7} " +
      "long_left_arrow=\u{27F5} long_left_right_arrow=\u{27F7} long_left_double_arrow=\u{27F8} " +
      "long_right_double_arrow=\u{27F9} long_left_right_double_arrow=\u{27FA} " +
      "left_two_headed_arrow=\u{219E} right_two_headed_arrow=\u{21A0} left_arrow_from_bar=\u{21A4} " +
      "up_arrow_from_bar=\u{21A5} down_arrow_from_bar=\u{21A7} left_arrow_to_bar=\u{21E4} " +
      "up_arrow_with_double_stroke=\u{21DE} down_arrow_with_double_stroke=\u{21DF} " +
      "heavy_wide_headed_right_arrow=\u{2794} triangle_headed_right_arrow=\u{279D} " +
      "heavy_triangle_headed_right_arrow=\u{279E} black_right_arrow=\u{27A1} left_black_arrow=\u{2B05} " +
      "up_black_arrow=\u{2B06} down_black_arrow=\u{2B07} north_east_black_arrow=\u{2B08} " +
      "north_west_black_arrow=\u{2B09} south_east_black_arrow=\u{2B0A} south_west_black_arrow=\u{2B0B} "],
    ["math", "Maths",
      "plus_minus=\u{B1} multiplication=\u{D7} division=\u{F7} minus=\u{2212} not_equal=\u{2260} " +
      "approximately_equal=\u{2248} identical_to=\u{2261} less_or_equal=\u{2264} greater_or_equal=\u{2265} " +
      "much_less=\u{226A} much_greater=\u{226B} infinity=\u{221E} square_root=\u{221A} cube_root=\u{221B} " +
      "sum=\u{2211} product=\u{220F} integral=\u{222B} partial_derivative=\u{2202} nabla=\u{2207} " +
      "increment=\u{2206} element_of=\u{2208} not_element_of=\u{2209} subset=\u{2282} union=\u{222A} " +
      "intersection=\u{2229} for_all=\u{2200} there_exists=\u{2203} empty_set=\u{2205} therefore=\u{2234} " +
      "because=\u{2235} proportional_to=\u{221D} logical_and=\u{2227} logical_or=\u{2228} not=\u{AC} " +
      "perpendicular=\u{22A5} angle=\u{2220} parallel=\u{2225} degree=\u{B0} prime=\u{2032} " +
      "double_prime=\u{2033} "],
    ["math_more", "More maths",
      "minus_or_plus_sign=\u{2213} ring_operator=\u{2218} bullet_operator=\u{2219} " +
      "dot_operator=\u{22C5} superset_of=\u{2283} subset_of_or_equal_to=\u{2286} " +
      "superset_of_or_equal_to=\u{2287} not_a_subset_of=\u{2284} not_a_superset_of=\u{2285} " +
      "contains_as_member=\u{220B} does_not_contain_as_member=\u{220C} set_minus=\u{2216} " +
      "circled_plus=\u{2295} circled_minus=\u{2296} circled_times=\u{2297} " +
      "circled_division_slash=\u{2298} circled_dot_operator=\u{2299} right_tack=\u{22A2} " +
      "left_tack=\u{22A3} down_tack=\u{22A4} true=\u{22A8} contour_integral=\u{222E} " +
      "double_integral=\u{222C} triple_integral=\u{222D} surface_integral=\u{222F} " +
      "approximately_equal_to=\u{2245} asymptotically_equal_to=\u{2243} not_almost_equal_to=\u{2249} " +
      "not_identical_to=\u{2262} precedes=\u{227A} succeeds=\u{227B} precedes_or_equal_to=\u{227C} " +
      "succeeds_or_equal_to=\u{227D} left_ceiling=\u{2308} right_ceiling=\u{2309} left_floor=\u{230A} " +
      "right_floor=\u{230B} mathematical_left_angle_bracket=\u{27E8} " +
      "mathematical_right_angle_bracket=\u{27E9} double_struck_capital_n=\u{2115} " +
      "double_struck_capital_z=\u{2124} double_struck_capital_q=\u{211A} " +
      "double_struck_capital_r=\u{211D} double_struck_capital_c=\u{2102} " +
      "double_struck_capital_p=\u{2119} alef_symbol=\u{2135} planck_constant_over_two_pi=\u{210F} " +
      "divides=\u{2223} does_not_divide=\u{2224} end_of_proof=\u{220E} measured_angle=\u{2221} " +
      "spherical_angle=\u{2222} right_triangle=\u{22BF} right_angle_with_arc=\u{22BE} "],
    ["greek", "Greek",
      "alpha=\u{3B1} beta=\u{3B2} gamma=\u{3B3} delta=\u{3B4} epsilon=\u{3B5} zeta=\u{3B6} eta=\u{3B7} " +
      "theta=\u{3B8} iota=\u{3B9} kappa=\u{3BA} lambda=\u{3BB} mu=\u{3BC} nu=\u{3BD} xi=\u{3BE} " +
      "omicron=\u{3BF} pi=\u{3C0} rho=\u{3C1} sigma=\u{3C3} tau=\u{3C4} upsilon=\u{3C5} phi=\u{3C6} " +
      "chi=\u{3C7} psi=\u{3C8} omega=\u{3C9} capital_gamma=\u{393} capital_delta=\u{394} " +
      "capital_theta=\u{398} capital_lambda=\u{39B} capital_xi=\u{39E} capital_pi=\u{3A0} " +
      "capital_sigma=\u{3A3} capital_phi=\u{3A6} capital_psi=\u{3A8} capital_omega=\u{3A9} "],
    ["accents", "Accented letters",
      "a_with_grave=\u{E0} a_with_acute=\u{E1} a_with_circumflex=\u{E2} a_with_tilde=\u{E3} " +
      "a_with_diaeresis=\u{E4} a_with_ring_above=\u{E5} a_with_macron=\u{101} a_with_breve=\u{103} " +
      "a_with_ogonek=\u{105} ae=\u{E6} c_with_cedilla=\u{E7} c_with_acute=\u{107} c_with_caron=\u{10D} " +
      "d_with_caron=\u{10F} e_with_grave=\u{E8} e_with_acute=\u{E9} e_with_circumflex=\u{EA} " +
      "e_with_diaeresis=\u{EB} e_with_macron=\u{113} e_with_dot_above=\u{117} e_with_ogonek=\u{119} " +
      "e_with_caron=\u{11B} g_with_breve=\u{11F} i_with_grave=\u{EC} i_with_acute=\u{ED} " +
      "i_with_circumflex=\u{EE} i_with_diaeresis=\u{EF} i_with_macron=\u{12B} i_with_ogonek=\u{12F} " +
      "dotless_i=\u{131} l_with_stroke=\u{142} n_with_tilde=\u{F1} n_with_acute=\u{144} " +
      "n_with_caron=\u{148} o_with_grave=\u{F2} o_with_acute=\u{F3} o_with_circumflex=\u{F4} " +
      "o_with_tilde=\u{F5} o_with_diaeresis=\u{F6} o_with_stroke=\u{F8} o_with_macron=\u{14D} " +
      "o_with_double_acute=\u{151} oe=\u{153} r_with_acute=\u{155} r_with_caron=\u{159} " +
      "s_with_acute=\u{15B} s_with_caron=\u{161} s_with_cedilla=\u{15F} sharp_s=\u{DF} " +
      "t_with_caron=\u{165} u_with_grave=\u{F9} u_with_acute=\u{FA} u_with_circumflex=\u{FB} " +
      "u_with_diaeresis=\u{FC} u_with_macron=\u{16B} u_with_ring_above=\u{16F} " +
      "u_with_double_acute=\u{171} u_with_ogonek=\u{173} y_with_acute=\u{FD} y_with_diaeresis=\u{FF} " +
      "z_with_acute=\u{17A} z_with_dot_above=\u{17C} z_with_caron=\u{17E} capital_a_with_grave=\u{C0} " +
      "capital_a_with_acute=\u{C1} capital_a_with_circumflex=\u{C2} capital_a_with_tilde=\u{C3} " +
      "capital_a_with_diaeresis=\u{C4} capital_a_with_ring_above=\u{C5} capital_a_with_macron=\u{100} " +
      "capital_a_with_breve=\u{102} capital_a_with_ogonek=\u{104} capital_ae=\u{C6} " +
      "capital_c_with_cedilla=\u{C7} capital_c_with_acute=\u{106} capital_c_with_caron=\u{10C} " +
      "capital_d_with_caron=\u{10E} capital_e_with_grave=\u{C8} capital_e_with_acute=\u{C9} " +
      "capital_e_with_circumflex=\u{CA} capital_e_with_diaeresis=\u{CB} capital_e_with_macron=\u{112} " +
      "capital_e_with_dot_above=\u{116} capital_e_with_ogonek=\u{118} capital_e_with_caron=\u{11A} " +
      "capital_g_with_breve=\u{11E} capital_i_with_grave=\u{CC} capital_i_with_acute=\u{CD} " +
      "capital_i_with_circumflex=\u{CE} capital_i_with_diaeresis=\u{CF} capital_i_with_macron=\u{12A} " +
      "capital_i_with_ogonek=\u{12E} capital_l_with_stroke=\u{141} capital_n_with_tilde=\u{D1} " +
      "capital_n_with_acute=\u{143} capital_n_with_caron=\u{147} capital_o_with_grave=\u{D2} " +
      "capital_o_with_acute=\u{D3} capital_o_with_circumflex=\u{D4} capital_o_with_tilde=\u{D5} " +
      "capital_o_with_diaeresis=\u{D6} capital_o_with_stroke=\u{D8} capital_o_with_macron=\u{14C} " +
      "capital_o_with_double_acute=\u{150} capital_oe=\u{152} capital_r_with_acute=\u{154} " +
      "capital_r_with_caron=\u{158} capital_s_with_acute=\u{15A} capital_s_with_caron=\u{160} " +
      "capital_s_with_cedilla=\u{15E} capital_t_with_caron=\u{164} capital_u_with_grave=\u{D9} " +
      "capital_u_with_acute=\u{DA} capital_u_with_circumflex=\u{DB} capital_u_with_diaeresis=\u{DC} " +
      "capital_u_with_macron=\u{16A} capital_u_with_ring_above=\u{16E} " +
      "capital_u_with_double_acute=\u{170} capital_u_with_ogonek=\u{172} capital_y_with_acute=\u{DD} " +
      "capital_y_with_diaeresis=\u{178} capital_z_with_acute=\u{179} capital_z_with_dot_above=\u{17B} " +
      "capital_z_with_caron=\u{17D} eth=\u{F0} thorn=\u{FE} capital_eth=\u{D0} capital_thorn=\u{DE} "],
    ["currency", "Currency",
      "euro=\u{20AC} pound=\u{A3} yen=\u{A5} cent=\u{A2} dollar=\u{24} rupee=\u{20B9} won=\u{20A9} " +
      "ruble=\u{20BD} lira=\u{20BA} franc=\u{20A3} bitcoin=\u{20BF} generic_currency=\u{A4} "],
    ["units", "Units and letterlike",
      "degree_celsius=\u{2103} degree_fahrenheit=\u{2109} micro_sign=\u{B5} inverted_ohm_sign=\u{2127} " +
      "script_small_l=\u{2113} estimated_symbol=\u{212E} sound_recording_copyright=\u{2117} " +
      "service_mark=\u{2120} telephone_sign=\u{2121} information_source=\u{2139} aktieselskab=\u{214D} " +
      "square_mm=\u{339C} square_cm=\u{339D} square_km=\u{339E} square_kg=\u{338F} square_mg=\u{338E} " +
      "square_m_squared=\u{33A1} square_cc=\u{33C4} "],
    ["writing", "Writing marks",
      "en_dash=\u{2013} em_dash=\u{2014} ellipsis=\u{2026} bullet=\u{2022} middle_dot=\u{B7} section=\u{A7} " +
      "pilcrow=\u{B6} dagger=\u{2020} double_dagger=\u{2021} copyright=\u{A9} registered=\u{AE} " +
      "trademark=\u{2122} per_mille=\u{2030} numero=\u{2116} left_double_quote=\u{201C} " +
      "right_double_quote=\u{201D} left_single_quote=\u{2018} right_single_quote=\u{2019} " +
      "left_guillemet=\u{AB} right_guillemet=\u{BB} inverted_question_mark=\u{BF} " +
      "inverted_exclamation_mark=\u{A1} feminine_ordinal=\u{AA} masculine_ordinal=\u{BA} "],
    ["fractions", "Fractions and scripts",
      "one_half=\u{BD} one_third=\u{2153} two_thirds=\u{2154} one_quarter=\u{BC} three_quarters=\u{BE} " +
      "one_fifth=\u{2155} one_eighth=\u{215B} superscript_one=\u{B9} superscript_two=\u{B2} " +
      "superscript_three=\u{B3} superscript_n=\u{207F} subscript_zero=\u{2080} subscript_one=\u{2081} " +
      "subscript_two=\u{2082} "],
    ["scripts", "Superscripts and subscripts",
      "superscript_zero=\u{2070} superscript_latin_small_letter_i=\u{2071} superscript_four=\u{2074} " +
      "superscript_five=\u{2075} superscript_six=\u{2076} superscript_seven=\u{2077} " +
      "superscript_eight=\u{2078} superscript_nine=\u{2079} superscript_plus_sign=\u{207A} " +
      "superscript_minus=\u{207B} superscript_equals_sign=\u{207C} " +
      "superscript_left_parenthesis=\u{207D} superscript_right_parenthesis=\u{207E} " +
      "subscript_three=\u{2083} subscript_four=\u{2084} subscript_five=\u{2085} subscript_six=\u{2086} " +
      "subscript_seven=\u{2087} subscript_eight=\u{2088} subscript_nine=\u{2089} " +
      "subscript_plus_sign=\u{208A} subscript_minus=\u{208B} subscript_equals_sign=\u{208C} " +
      "subscript_left_parenthesis=\u{208D} subscript_right_parenthesis=\u{208E} " +
      "latin_subscript_small_letter_a=\u{2090} latin_subscript_small_letter_e=\u{2091} " +
      "latin_subscript_small_letter_o=\u{2092} latin_subscript_small_letter_x=\u{2093} " +
      "latin_subscript_small_letter_n=\u{2099} latin_subscript_small_letter_m=\u{2098} " +
      "latin_subscript_small_letter_k=\u{2096} latin_subscript_small_letter_l=\u{2097} " +
      "latin_subscript_small_letter_p=\u{209A} latin_subscript_small_letter_s=\u{209B} " +
      "latin_subscript_small_letter_t=\u{209C} "],
    ["roman", "Roman numerals",
      "roman_numeral_one=\u{2160} roman_numeral_two=\u{2161} roman_numeral_three=\u{2162} " +
      "roman_numeral_four=\u{2163} roman_numeral_five=\u{2164} roman_numeral_six=\u{2165} " +
      "roman_numeral_seven=\u{2166} roman_numeral_eight=\u{2167} roman_numeral_nine=\u{2168} " +
      "roman_numeral_ten=\u{2169} roman_numeral_eleven=\u{216A} roman_numeral_twelve=\u{216B} " +
      "roman_numeral_fifty=\u{216C} roman_numeral_one_hundred=\u{216D} " +
      "roman_numeral_five_hundred=\u{216E} roman_numeral_one_thousand=\u{216F} " +
      "small_roman_numeral_one=\u{2170} small_roman_numeral_two=\u{2171} " +
      "small_roman_numeral_three=\u{2172} small_roman_numeral_four=\u{2173} " +
      "small_roman_numeral_five=\u{2174} small_roman_numeral_six=\u{2175} " +
      "small_roman_numeral_seven=\u{2176} small_roman_numeral_eight=\u{2177} " +
      "small_roman_numeral_nine=\u{2178} small_roman_numeral_ten=\u{2179} " +
      "small_roman_numeral_eleven=\u{217A} small_roman_numeral_twelve=\u{217B} "],
    ["marks", "Marks and shapes",
      "check_mark=\u{2713} heavy_check_mark=\u{2714} cross_mark=\u{2717} heavy_cross_mark=\u{2718} " +
      "empty_box=\u{2610} checked_box=\u{2611} crossed_box=\u{2612} black_star=\u{2605} white_star=\u{2606} " +
      "black_circle=\u{25CF} white_circle=\u{25CB} black_square=\u{25A0} white_square=\u{25A1} " +
      "black_diamond=\u{25C6} white_diamond=\u{25C7} black_heart=\u{2665} spade=\u{2660} club=\u{2663} " +
      "diamond_suit=\u{2666} music_note=\u{266A} beamed_notes=\u{266B} sharp=\u{266F} flat=\u{266D} " +
      "natural=\u{266E} "],
    ["shapes_more", "More shapes",
      "black_small_square=\u{25AA} white_small_square=\u{25AB} black_rectangle=\u{25AC} " +
      "white_rectangle=\u{25AD} black_vertical_rectangle=\u{25AE} white_vertical_rectangle=\u{25AF} " +
      "black_parallelogram=\u{25B0} white_parallelogram=\u{25B1} " +
      "white_diamond_containing_black_small_diamond=\u{25C8} fisheye=\u{25C9} lozenge=\u{25CA} " +
      "dotted_circle=\u{25CC} circle_with_vertical_fill=\u{25CD} bullseye=\u{25CE} " +
      "circle_with_left_half_black=\u{25D0} circle_with_right_half_black=\u{25D1} " +
      "circle_with_lower_half_black=\u{25D2} circle_with_upper_half_black=\u{25D3} " +
      "circle_with_upper_right_quadrant_black=\u{25D4} " +
      "circle_with_all_but_upper_left_quadrant_black=\u{25D5} black_lower_right_triangle=\u{25E2} " +
      "black_lower_left_triangle=\u{25E3} black_upper_left_triangle=\u{25E4} " +
      "black_upper_right_triangle=\u{25E5} white_bullet=\u{25E6} large_circle=\u{25EF} " +
      "white_medium_square=\u{25FB} black_medium_square=\u{25FC} white_medium_small_square=\u{25FD} " +
      "black_medium_small_square=\u{25FE} black_four_pointed_star=\u{2726} " +
      "white_four_pointed_star=\u{2727} stress_outlined_white_star=\u{2729} " +
      "circled_white_star=\u{272A} open_centre_black_star=\u{272B} black_centre_white_star=\u{272C} " +
      "outlined_black_star=\u{272D} heavy_outlined_black_star=\u{272E} pinwheel_star=\u{272F} " +
      "shadowed_white_star=\u{2730} black_diamond_minus_white_x=\u{2756} " +
      "shadowed_white_circle=\u{274D} lower_right_drop_shadowed_white_square=\u{274F} " +
      "upper_right_drop_shadowed_white_square=\u{2750} lower_right_shadowed_white_square=\u{2751} " +
      "upper_right_shadowed_white_square=\u{2752} "],
    ["box", "Box drawing and blocks",
      "light_horizontal=\u{2500} light_vertical=\u{2502} light_down_and_right=\u{250C} " +
      "light_down_and_left=\u{2510} light_up_and_right=\u{2514} light_up_and_left=\u{2518} " +
      "light_vertical_and_right=\u{251C} light_vertical_and_left=\u{2524} " +
      "light_down_and_horizontal=\u{252C} light_up_and_horizontal=\u{2534} " +
      "light_vertical_and_horizontal=\u{253C} heavy_horizontal=\u{2501} heavy_vertical=\u{2503} " +
      "heavy_down_and_right=\u{250F} heavy_down_and_left=\u{2513} heavy_up_and_right=\u{2517} " +
      "heavy_up_and_left=\u{251B} heavy_vertical_and_right=\u{2523} heavy_vertical_and_left=\u{252B} " +
      "heavy_down_and_horizontal=\u{2533} heavy_up_and_horizontal=\u{253B} " +
      "heavy_vertical_and_horizontal=\u{254B} double_horizontal=\u{2550} double_vertical=\u{2551} " +
      "double_down_and_right=\u{2554} double_down_and_left=\u{2557} double_up_and_right=\u{255A} " +
      "double_up_and_left=\u{255D} double_vertical_and_right=\u{2560} " +
      "double_vertical_and_left=\u{2563} double_down_and_horizontal=\u{2566} " +
      "double_up_and_horizontal=\u{2569} double_vertical_and_horizontal=\u{256C} " +
      "light_arc_down_and_right=\u{256D} light_arc_down_and_left=\u{256E} " +
      "light_arc_up_and_left=\u{256F} light_arc_up_and_right=\u{2570} " +
      "light_diagonal_upper_right_to_lower_left=\u{2571} " +
      "light_diagonal_upper_left_to_lower_right=\u{2572} light_diagonal_cross=\u{2573} " +
      "light_shade=\u{2591} medium_shade=\u{2592} dark_shade=\u{2593} full_block=\u{2588} " +
      "upper_half_block=\u{2580} lower_half_block=\u{2584} left_half_block=\u{258C} " +
      "right_half_block=\u{2590} quadrant_lower_left=\u{2596} quadrant_lower_right=\u{2597} " +
      "quadrant_upper_left=\u{2598} quadrant_upper_right=\u{259D} "],
    ["keys", "Keyboard keys",
      "command=\u{2318} option=\u{2325} shift=\u{21E7} enter=\u{23CE} escape=\u{238B} tab=\u{21E5} " +
      "backspace=\u{232B} delete=\u{2326} caps_lock=\u{21EA} "],
  ];

  iconPickerState.symbols = () => {
    iconPickerState.symbolGroups ||= iconPickerState.symbolSource.map(([key, label, source]) => ({
      key,
      label,
      items: source.split(" ").filter(Boolean).map((pair) => {
        const at = pair.indexOf("=");
        return { kind: "symbol", value: pair.slice(at + 1), name: pair.slice(0, at).replace(/_/g, " ") };
      }),
    }));
    return iconPickerState.symbolGroups;
  };

  //: The text a search reads for one tile: its name, its keywords and shortcodes
  //: (`aliases`) and its group, lower case.
  function iconPickerHay(choice, groupLabel) {
    return `${choice.name} ${choice.aliases || ""} ${groupLabel}`.toLowerCase();
  }

  //: The colon list's order (`docEmojiMatches`): the name that is what was typed, then the shortest that
  //: starts with it, so "fire" and Enter is the flame and not the firefighter (audit b2).
  iconPickerState.rank = (found, query) => {
    const first = query.split(/\s+/)[0];
    const tier = (c) => (c.name === query ? 0 : c.name.startsWith(first) ? 1 : 2);
    return found.sort((a, b) => tier(a) - tier(b) || (tier(a) === 1 ? a.name.length - b.name.length : 0));
  };

  //: **Skin tones** (L-ui-modernisation-1376): 0 is the default yellow, 1 to 5 the
  //: Fitzpatrick modifiers U+1F3FB to U+1F3FF. A row's `tones` is 1 when the tone
  //: goes after its first code point (in place of a variation selector), or the
  //: five glyphs themselves when it does not (two people holding hands).
  const ICON_PICKER_TONE_KEY = "icon-picker-tone";
  iconPickerState.tone = () => Math.max(0, Math.min(5, Number(prefs.get(ICON_PICKER_TONE_KEY)) || 0));
  iconPickerState.toned = (glyph, tones, tone) => {
    if (!tone || !tones) return glyph;
    if (Array.isArray(tones)) return tones[tone - 1] || glyph;
    const points = [...glyph];
    const rest = points.slice(1);
    if (rest[0]?.codePointAt(0) === 0xfe0f) rest.shift();
    return points[0] + String.fromCodePoint(0x1f3fa + tone) + rest.join("");
  };

  //: The emoji groups, from the table, then the Japanese emoticons. Empty until the
  //: table has come (the panel says so and draws again when it does).
  function iconPickerEmojiGroups() {
    if (!iconPickerState.emojiGroups && iconPickerState.data) {
      iconPickerState.emojiGroups = iconPickerState.data.groups.map(({ key, label, items }) => ({
        key,
        label,
        items: items.map(([value, name, words, codes, tones]) => ({
          kind: "emoji",
          value,
          name,
          aliases: `${words || ""} ${(codes || "").replace(/_/g, " ")}`,
          tones: tones || null,
        })),
      }));
      //: Last: a long face is a wide tile (`wide`), and a pick is inserted as text.
      iconPickerState.emojiGroups.push({
        key: "kaomoji",
        label: "Japanese emoticons",
        items: ICON_KAOMOJI.map(([name, value, aliases]) => ({ kind: "emoji", value, name, aliases, wide: true })),
      });
    }
    return iconPickerState.emojiGroups || [];
  }

  //: Recent picks, newest first, on this device (`prefs`, wrapped): the kind, the
  //: glyph as picked (a toned hand keeps its tone) and its name, nothing more.
  const ICON_PICKER_RECENT_KEY = "icon-picker-recent";
  const ICON_PICKER_RECENT_MAX = 20;

  function iconPickerRecent() {
    const list = prefs.json(ICON_PICKER_RECENT_KEY, []);
    return list.filter((r) => r && (r.kind === "emoji" || r.kind === "icon" || r.kind === "symbol") && typeof r.value === "string").slice(0, ICON_PICKER_RECENT_MAX);
  }

  function iconPickerRemember(choice) {
    const kept = { kind: choice.kind, value: choice.value, name: choice.name };
    const list = [kept, ...iconPickerRecent().filter((r) => !(r.kind === choice.kind && r.value === choice.value))];
    try {
      prefs.set(ICON_PICKER_RECENT_KEY, JSON.stringify(list.slice(0, ICON_PICKER_RECENT_MAX)));
    } catch {
      // Private mode: nothing remembered, the panel still works.
    }
  }

  //: How many tiles a group draws while browsing, before its "Show all".
  const ICON_PICKER_PAGE = 48;

  //: **The first screenful is drawn in the open, the rest in slices** (INBOX 1726, the owner's log: "input 736ms on
  //: documents: pointerup on button in #doc-toolbar" around the first icon-picker load). All 429 emoji tiles then were
  //: made and laid out in one go: one task of 200 to 250ms at 4x CPU. `now` is how many tiles each group draws at
  //: once (`first`, nine rows in all: what the panel shows before any scroll) and `later` the slices that follow,
  //: `[group, from, to]` in document order and never across a group. A field of `iconPickerState`, not a new name
  //: in the shared scope.
  iconPickerState.slices = (counts, first = 72, slice = 48) => {
    let left = first;
    const now = counts.map((n) => {
      const k = Math.min(n, left);
      left -= k;
      return k;
    });
    const later = [];
    counts.forEach((n, g) => {
      for (let from = now[g]; from < n; from += slice) later.push([g, from, Math.min(n, from + slice)]);
    });
    return { now, later };
  };

  //: What a choice is as text, for a drop into a text box or an insert: an
  //: emoji is itself, an icon the token the reading view draws (decision 46).
  function iconPickerText(choice) {
    return choice.kind === "icon" ? `:ph-${choice.value}:` : choice.value;
  }

  //: A tile's glyph element: the emoji as text, the icon as Phosphor's `<i>`.
  function iconPickerGlyph(choice) {
    const glyph = document.createElement(choice.kind === "icon" ? "i" : "span");
    if (choice.kind !== "icon") {
      glyph.className = choice.wide ? "icon-picker-emoji icon-picker-kaomoji" : "icon-picker-emoji";
      glyph.textContent = choice.value;
    } else {
      glyph.className = `ph ph-${choice.value}`;
    }
    glyph.setAttribute("aria-hidden", "true");
    return glyph;
  }

  //: The choice being dragged right now: `dragover` cannot read the data a
  //: drag carries, so the outside-press check asks this. Only this file reads
  //: it, so it is not on `window` (ranked row 37a, the global names ratchet).
  const iconPickerDrag = { choice: null };

  function closeIconPicker() {
    iconPickerState.open?.close();
  }

  //: **Opens the picker** beside `anchor`. `onPick({kind, value, name})` is called
  //: with the chosen glyph: `kind` is `emoji`, `icon` or `symbol`, `value` the glyph
  //: (an emoji in the chosen skin tone) or the Phosphor name. `modes` limits the tabs; `keepOpen` leaves the
  //: panel up after a pick (a board placing several stickers); `title` heads it.
  //: Returns `{close, panel}` at once; the pick only ever comes through `onPick`.
  function iconPickerSearch(kinds) {
    const field = document.createElement("div");
    field.className = "search-field";
    const lens = document.createElement("i");
    lens.className = "ph ph-magnifying-glass search-field-icon";
    lens.setAttribute("aria-hidden", "true");
    const search = document.createElement("input");
    search.type = "search";
    search.className = "search-field-input";
    search.autocomplete = "off";
    //: Named for what the panel offers: a board's two tabs say "emoji and icons".
    const offered = kinds.length > 2 ? "emoji, icons and symbols" : kinds.includes("symbol") ? "symbols" : "emoji and icons";
    search.placeholder = `Search ${offered}`;
    search.setAttribute("aria-label", `Search ${offered}`);
    field.append(lens, search);
    return { field, search };
  }

  //: **The kind is a tab strip under the head, never a pill** (INBOX 715, the
  //: owner: "i dont like pills like that in popups"): DESIGN.md's "a popup
  //: chooses a kind" row, the arrows and Home and End walking it.
  function iconPickerTabs(kinds, getCurrent, onMode) {
    const tabs = document.createElement("div");
    tabs.className = "tabs-line popup-kinds icon-picker-modes";
    tabs.setAttribute("role", "tablist");
    tabs.setAttribute("aria-label", "Emoji, icons or symbols");
    for (const [kind, label] of [["emoji", "Emoji"], ["icon", "Icons"], ["symbol", "Symbols"]]) {
      if (!kinds.includes(kind)) continue;
      const b = document.createElement("button");
      b.type = "button";
      b.setAttribute("role", "tab");
      b.dataset.mode = kind;
      b.textContent = label;
      b.addEventListener("click", () => onMode(kind, null));
      tabs.appendChild(b);
    }
    tabs.addEventListener("keydown", (e) => {
      const all = [...tabs.children];
      const at = all.findIndex((b) => b.dataset.mode === getCurrent());
      const to = { ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: all.length - 1 }[e.key];
      if (to === undefined) return;
      e.preventDefault();
      const b = all[(to + all.length) % all.length];
      onMode(b.dataset.mode, b);
    });
    return tabs;
  }

  //: The head's '?' (DESIGN.md "help longer than one line"): what search reads, the tone, Recent, a drag.
  function iconPickerHelp() {
    const help = smallButton("ph:question", "About this picker", null);
    help.setAttribute("data-help-for", "icon-picker-help");
    help.setAttribute("aria-controls", "icon-picker-help");
    help.setAttribute("aria-expanded", "false");
    const helpBody = document.createElement("div");
    helpBody.className = "help-body hidden";
    helpBody.id = "icon-picker-help";
    helpBody.setAttribute("role", "dialog");
    helpBody.setAttribute("aria-label", "About this picker");
    for (const line of [
      "Search by name, by a word that goes with it (party finds the popper), or by its shortcode without the colons.",
      "Skin tone, on the Emoji tab, applies to people and hands and is remembered on this device.",
      "Recent keeps your last twenty picks. Drag a tile into any text box or onto a board.",
    ]) {
      const para = document.createElement("p");
      para.textContent = line;
      helpBody.appendChild(para);
    }
    return { help, helpBody };
  }

  //: **Skin tone** (L-ui-modernisation-1376): six swatches under the search, a raised hand in
  //: each tone, on the Emoji tab only. A radio group (DESIGN.md "a picker chooses a skin tone"):
  //: the arrows walk it and choose as they go, remembered on this device.
  function iconPickerTones(getTone, onTone) {
    const tones = document.createElement("div");
    tones.className = "icon-picker-tones";
    tones.setAttribute("role", "radiogroup");
    tones.setAttribute("aria-label", "Skin tone");
    const hand = String.fromCodePoint(0x270b);
    ["Default", "Light", "Medium light", "Medium", "Medium dark", "Dark"].forEach((label, i) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "icon-picker-tone";
      b.setAttribute("role", "radio");
      b.setAttribute("aria-label", `${label} skin tone`);
      b.title = `${label} skin tone`;
      b.textContent = iconPickerState.toned(hand, 1, i);
      tones.appendChild(b);
    });
    const setTone = (i, { focus = false } = {}) => {
      try {
        prefs.set(ICON_PICKER_TONE_KEY, String(i));
      } catch {
        // Private mode: this panel keeps the tone, the next one starts plain.
      }
      onTone(i);
      if (focus) tones.children[i].focus();
    };
    tones.addEventListener("click", (e) => {
      const b = e.target.closest(".icon-picker-tone");
      if (b) setTone([...tones.children].indexOf(b));
    });
    tones.addEventListener("keydown", (e) => {
      const tone = getTone();
      const to = { ArrowRight: tone + 1, ArrowDown: tone + 1, ArrowLeft: tone - 1, ArrowUp: tone - 1, Home: 0, End: 5 }[e.key];
      if (to === undefined) return;
      e.preventDefault();
      setTone((to + 6) % 6, { focus: true });
    });
    return tones;
  }

  function openIconPicker({ anchor = null, onPick = null, modes = ["emoji", "icon"], mode = null, keepOpen = false, title = "Emoji and icons" } = {}) {
    closeIconPicker();
    const kinds = modes.filter((m) => m === "emoji" || m === "icon" || m === "symbol");
    let current = kinds.includes(mode) ? mode : kinds[0] || "emoji";
    let query = "";
    const expanded = new Set();
    const returnFocus = document.activeElement;

    const panel = document.createElement("div");
    panel.className = "help-popover icon-picker";
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", title);
    const close = () => {
      if (!panel.isConnected) return;
      document.removeEventListener("pointerdown", outside, true);
      panel.remove();
      //: Its '?' popover sits in <body> while open (wireHelpPopover): it goes with the panel.
      helpBody.remove();
      if (iconPickerState.open?.panel === panel) iconPickerState.open = null;
    };
    //: Focus goes back to what opened it, or, when that sat in a menu that has
    //: closed since, to the menu's own button: never to the page body.
    const closeAndReturn = () => {
      close();
      let back = returnFocus?.isConnected && returnFocus !== document.body ? returnFocus : anchor;
      if (!back?.isConnected) back = null;
      if (back && !back.getClientRects().length) {
        let toggle = null;
        for (let el = back.parentElement; el && !toggle; el = el.parentElement) {
          const named = el.id ? document.querySelector(`[aria-controls="${CSS.escape(el.id)}"]`) : null;
          if (named?.getClientRects().length) toggle = named;
        }
        back = toggle;
      }
      back?.focus({ preventScroll: true });
    };
    const head = dialogHead(title, closeAndReturn);
    const { help, helpBody } = iconPickerHelp();
    //: In the head's actions, before the X, with the X's own classes so the two match.
    const x = head.querySelector("button");
    help.className = x.className;
    x.before(help);

    const { field, search } = iconPickerSearch(kinds);
    const tabs = iconPickerTabs(kinds, () => current, (kind, button) => {
      current = kind;
      draw();
      (button || search).focus({ preventScroll: true });
    });

    const list = document.createElement("div");
    list.className = "icon-picker-list";
    list.setAttribute("role", "listbox");
    list.setAttribute("aria-label", title);
    list.tabIndex = 0;
    const status = document.createElement("p");
    status.className = "muted icon-picker-hint";
    status.setAttribute("aria-live", "polite");

    let tone = iconPickerState.tone();
    const tones = iconPickerTones(() => tone, (i) => {
      tone = i;
      draw();
    });

    panel.append(head, helpBody);
    if (tabs.children.length > 1) panel.append(tabs);
    panel.append(field, tones, list, status);

    let tiles = [];
    let active = -1;
    let idSeq = 0;
    const setActive = (at, { scroll = true } = {}) => {
      if (!tiles.length) return;
      active = Math.max(0, Math.min(tiles.length - 1, at));
      tiles.forEach((t, i) => t.classList.toggle("active", i === active));
      const tile = tiles[active];
      list.setAttribute("aria-activedescendant", tile.id);
      status.textContent = tile.dataset.name;
      if (scroll) tile.scrollIntoView({ block: "nearest" });
    };
    const pick = (choice) => {
      iconPickerRemember(choice);
      if (!keepOpen) closeAndReturn();
      onPick?.({ kind: choice.kind, value: choice.value, name: choice.name });
    };
    const tile = (choice) => {
      const el = document.createElement("div");
      el.className = "icon-picker-tile";
      el.id = `icon-picker-tile-${++idSeq}`;
      el.setAttribute("role", "option");
      el.setAttribute("aria-label", choice.name);
      el.title = choice.name;
      el.dataset.name = choice.name;
      el.draggable = true;
      //: A toned emoji is drawn and picked in the chosen tone; its name stays the plain one.
      el._choice = tone && choice.tones ? { ...choice, value: iconPickerState.toned(choice.value, choice.tones, tone) } : choice;
      if (choice.wide) el.classList.add("icon-picker-tile-wide");
      el.appendChild(iconPickerGlyph(el._choice));
      return el;
    };
    const groupHead = (text) => {
      const h = document.createElement("div");
      h.className = "icon-picker-group";
      h.setAttribute("role", "presentation");
      h.textContent = text;
      return h;
    };
    const grid = () => {
      const g = document.createElement("div");
      g.className = "icon-picker-grid";
      g.setAttribute("role", "presentation");
      return g;
    };
    //: The slices still to draw (INBOX 1726), one a turn while the thread is idle. A redraw bumps `drawn`, which drops
    //: them; a key that walks the tiles draws the rest first, so Home, End and the arrows see every tile.
    let pending = [];
    let drawn = 0;
    const fillSoon = (turn) => {
      (window.requestIdleCallback || ((fn) => setTimeout(fn, 50)))(() => {
        if (turn !== drawn || !panel.isConnected) return;
        pending.shift()?.();
        if (pending.length) fillSoon(turn);
      }, { timeout: 150 });
    };
    const finishDraw = () => {
      drawn += 1;
      while (pending.length) pending.shift()();
    };
    const draw = () => {
      drawn += 1;
      for (const b of tabs.children) {
        b.setAttribute("aria-selected", String(b.dataset.mode === current));
        b.tabIndex = b.dataset.mode === current ? 0 : -1;
      }
      tones.hidden = current !== "emoji";
      [...tones.children].forEach((b, i) => {
        b.setAttribute("aria-checked", String(i === tone));
        b.tabIndex = i === tone ? 0 : -1;
      });
      const groups = { emoji: iconPickerEmojiGroups, icon: () => openIconPicker.iconGroups(iconPickerState), symbol: iconPickerState.symbols }[current]();
      const q = query.trim().toLowerCase();
      const parts = [];
      const specs = [];
      tiles = [];
      //: A group is its head, its grid (empty here) and its "Show all"; the tiles go in below, a screenful now and
      //: the rest in slices, so the markup and the order of `tiles` are the same either way.
      const addGroup = (label, items, key) => {
        if (!items.length) return;
        parts.push(groupHead(label));
        const g = grid();
        const shown = q || expanded.has(key) ? items : items.slice(0, ICON_PICKER_PAGE);
        specs.push({ g, shown });
        parts.push(g);
        if (shown.length < items.length) {
          const more = smallButton(`ph:caret-down Show all ${items.length}`, `Show every one in ${label}`, () => {
            expanded.add(key);
            draw();
          });
          more.classList.add("icon-picker-more", "quiet");
          parts.push(more);
        }
      };
      if (q) {
        //: Every word must match the name or the group, so "red heart" finds
        //: the heart and not every red thing.
        const words = q.split(/\s+/).filter(Boolean);
        const found = [];
        for (const group of groups) {
          for (const choice of group.items) {
            const hay = iconPickerHay(choice, group.label);
            if (words.every((w) => hay.includes(w))) found.push(choice);
          }
        }
        addGroup(`${found.length} found`, iconPickerState.rank(found, q).slice(0, 240), "found");
        if (!found.length) {
          const none = document.createElement("p");
          none.className = "muted icon-picker-empty empty-line";
          none.textContent = `No ${current} by that name.${kinds.length > 1 ? " Try another tab." : ""}`;
          parts.push(none);
        }
      } else {
        const recent = iconPickerRecent().filter((r) => r.kind === current).map((r) => {
          const all = groups.flatMap((g) => g.items);
          return all.find((c) => c.value === r.value) || { ...r, name: r.name || r.value.replace(/-/g, " ") };
        });
        addGroup("Recent", recent, "recent");
        for (const group of groups) addGroup(group.label, group.items, group.key);
      }
      const plan = iconPickerState.slices(specs.map((x) => x.shown.length));
      const fill = (spec, from, to) => {
        const frag = document.createDocumentFragment();
        for (const choice of spec.shown.slice(from, to)) {
          const t = tile(choice);
          tiles.push(t);
          frag.appendChild(t);
        }
        spec.g.appendChild(frag);
      };
      specs.forEach((spec, i) => fill(spec, 0, plan.now[i]));
      pending = plan.later.map(([i, from, to]) => () => fill(specs[i], from, to));
      const waiting = current === "emoji" && !iconPickerState.data;
      if (waiting) {
        parts.unshift(loadingLine("Loading emoji"));
      }
      list.replaceChildren(...parts);
      if (pending.length) fillSoon(drawn);
      active = -1;
      list.removeAttribute("aria-activedescendant");
      status.textContent = tiles.length ? "Arrows to move, Enter to choose, or drag one where it goes." : "";
      //: The table is still on its way: draw again when it lands, if this panel is still on the Emoji tab.
      if (waiting) {
        iconPickerState.loadEmoji().then(() => {
          if (panel.isConnected && current === "emoji" && iconPickerState.data) draw();
        });
      }
    };

    //: The number of tiles in one row, read off the layout rather than assumed.
    const rowLength = () => {
      const first = tiles[0];
      if (!first) return 1;
      const top = first.offsetTop;
      let n = 0;
      while (n < tiles.length && tiles[n].offsetTop === top && tiles[n].parentElement === first.parentElement) n += 1;
      return Math.max(1, n);
    };

    search.addEventListener("input", () => {
      query = search.value;
      draw();
    });
    search.addEventListener("keydown", (event) => {
      if (event.key === "ArrowDown" && tiles.length) {
        event.preventDefault();
        list.focus({ preventScroll: true });
        setActive(0);
      } else if (event.key === "Enter" && tiles.length) {
        event.preventDefault();
        pick(tiles[active >= 0 ? active : 0]._choice);
      }
    });
    list.addEventListener("focus", () => {
      if (active < 0) setActive(0, { scroll: false });
    });
    list.addEventListener("keydown", (event) => {
      if (pending.length && ["ArrowRight", "ArrowLeft", "ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) finishDraw();
      const across = rowLength();
      const moves = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: across, ArrowUp: -across };
      if (event.key in moves) {
        event.preventDefault();
        if (event.key === "ArrowUp" && active < across) {
          search.focus({ preventScroll: true });
          return;
        }
        setActive(active + moves[event.key]);
      } else if (event.key === "Home" || event.key === "End") {
        event.preventDefault();
        setActive(event.key === "Home" ? 0 : tiles.length - 1);
      } else if ((event.key === "Enter" || event.key === " ") && active >= 0) {
        event.preventDefault();
        pick(tiles[active]._choice);
      } else if (event.key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
        search.focus({ preventScroll: true });
      }
    });
    list.addEventListener("click", (event) => {
      const t = event.target.closest(".icon-picker-tile");
      if (t) pick(t._choice);
    });
    list.addEventListener("dragstart", (event) => {
      const t = event.target.closest(".icon-picker-tile");
      if (!t) return;
      const choice = t._choice;
      event.dataTransfer.setData("text/plain", iconPickerText(choice));
      event.dataTransfer.setData("application/x-memorymap-icon", JSON.stringify({ kind: choice.kind, value: choice.value }));
      event.dataTransfer.effectAllowed = "copy";
      iconPickerDrag.choice = choice;
      iconPickerRemember(choice);
    });
    list.addEventListener("dragend", () => {
      iconPickerDrag.choice = null;
    });
    //: **No key leaves the panel.** It is a dialog: an Enter that picked a
    //: tile must not go on to the canvas behind it, where Enter adds a topic
    //: (measured: one pick by Enter on a map made two empty topics).
    panel.addEventListener("keydown", (event) => {
      event.stopPropagation();
      if (event.key === "Escape") {
        event.preventDefault();
        closeAndReturn();
      }
    });
    //: Outside a press closes it, unless a drag from it is under way.
    const outside = (event) => {
      if (panel.contains(event.target) || helpBody.contains(event.target) || anchor?.contains?.(event.target) || iconPickerDrag.choice) return;
      close();
    };
    document.addEventListener("pointerdown", outside, true);

    window.uiSettlingUntil = performance.now() + 400;
    //: The anchor's box is read after the frame, not in the press: a press that has just written (the composer
    //: foot's pointerup) made this one read lay the whole page out inside the handler (189ms of the 196ms at
    //: 4x, INBOX 1716). A hidden anchor reads as empty then too, which is the centred case below.
    draw();
    document.body.appendChild(panel);
    initHelpToggles(panel);
    //: Placed and focused after the frame that lays the panel out, hidden until then: its
    //: tiles are laid out by that frame, not inside the press that asked, where placing it
    //: and focusing the search forced the layout of every tile (861ms at 4x, INBOX 1534).
    panel.style.visibility = "hidden";
    afterFrames(() => setTimeout(() => {
      if (!panel.isConnected) return;
      const rect = anchor?.isConnected ? anchor.getBoundingClientRect() : null;
      //: An anchor that is not on screen (inside a menu that closed as it was
      //: pressed) has no place to hang from: the middle of the window instead.
      if (rect && (rect.width || rect.height)) placeHelpPopover(panel, anchor);
      else panel.classList.add("popover-centred");
      panel.style.visibility = "";
      search.focus({ preventScroll: true });
    }), 1);
    //: **The focus stays put while the panel settles.** On a first use an
    //: editor behind it can mount and take the focus a frame later (measured:
    //: the note composer's CodeMirror, 127ms after the search field had it, so
    //: the next letters typed went into the note). For a moment after opening,
    //: focus that lands outside the open panel comes back; any press outside
    //: closes the panel first, so nobody's own move is undone.
    const openedAt = performance.now();
    const keepFocus = (event) => {
      if (!panel.isConnected || performance.now() - openedAt > 800) {
        document.removeEventListener("focusin", keepFocus, true);
        return;
      }
      if (!panel.contains(event.target)) search.focus({ preventScroll: true });
    };
    document.addEventListener("focusin", keepFocus, true);
    iconPickerState.open = { panel, close };
    return { close, panel };
  }

  iconPickerState.loadEmoji();

  //: The file's whole surface: what other files and the stand-ins call (ranked row 37a).
  Object.assign(window, { openIconPicker });
})();
