// atlas-looks.js: the look table, tune segments and the build and retune pass.
// Split out of atlas.js (L-world-class-914): plain top-level functions in the shared global scope, called at run time only; nothing here runs at load.

//: **Two looks of one character** (the design note). The ear tufts and
//: the tail are where they differ (the owner: "masculine: shorter ear
//: tufts and tail; feminine: longer, fuller ear tufts that flow down like
//: hair, a longer, more lustrous tail, lashes"). `ear` is the left tuft
//: (mirrored for the right), `earIn` its inner ear, `earTip` where its
//: star sits, `strand` a wisp that trails down beside the cheek; `tail`
//: the centreline of the tail's flame with its width, its tongues, its
//: stars and its tip. Brows and lashes complete the difference.
const ATLAS_LOOKS = {
  masculine: {
    ear: ATLAS_EAR_L,
    earIn: ATLAS_EAR_IN_L,
    earTip: ATLAS_EAR_TIP_L,
    strand: "",
    //: The crest: four locks swept back, a quarter fuller than drawn (the
    //: owner, round 5: "flowing, voluminous"), over a soft mass that fills
    //: the gaps between them so the crest reads as hair, not streaks.
    //: **Short, swept, his** (INBOX 1696 gg, the owner: "that semicircular
    //: arc or curve on the top of masculine atlas's head looks like female
    //: hair or a tiara"): each lock was a half circle (turning 157 to 203
    //: degrees) curled over the crown and down to y 43 past his jaw, which
    //: at 64 px was one pale arc over the head. Now each rises from inside
    //: the crown and flicks over to his left in a short sweep (under 90
    //: degrees, 14 to 26 long), the tips fanned from above the crown to
    //: above his left ear and the highest at the far side, not a dome over
    //: the middle; the mass under them is smaller, so the tips stand apart.
    locks: [
      { seg: [[25, 12, 27, 6, 34, 1, 44, -1]], w: [7.8, 0.7] },
      { seg: [[28, 11, 32, 5, 41, 2.4, 51, 4]], w: [8.8, 0.8] },
      { seg: [[33, 10.6, 38, 6, 47, 6, 53, 11]], w: [8, 0.8] },
      { seg: [[36, 11.4, 41, 9, 47, 11.6, 50, 17]], w: [6.2, 0.7] },
      { seg: [[27, 11, 32, 5.4, 42, 5, 48, 10]], w: [8, 2], mass: true },
    ],
    head: [
      { seg: [[25, 12, 27, 6.4, 34, 1.4, 43, 0]], w: [7.8, 0.7] },
      { seg: [[28, 11, 32, 5.4, 40, 3, 49.4, 4.6]], w: [8.8, 0.8] },
      { seg: [[33, 10.6, 38, 6.4, 46, 6.4, 51.4, 11]], w: [8, 0.8] },
      { seg: [[36, 11.4, 41, 9.2, 46, 11.6, 48.6, 16]], w: [6.2, 0.7] },
      { seg: [[27, 11, 32, 5.6, 41, 5.2, 47, 10]], w: [8, 2], mass: true },
    ],
    brow: "straight",
    //: One short flick at each eye's outer corner, not her three lashes (INBOX 1607 d).
    lashes: "flick",
    tail: [[31.4, 56.6, 40.6, 61.8, 55, 59.8, 53.6, 71], [53.6, 71, 50.6, 80, 53, 89, 62, 90.4], [62, 90.4, 69.6, 91.4, 72.4, 84.4, 66.6, 80.4]],
    tailWidth: (t) => 3.4 + 4.4 * Math.sin(Math.PI * Math.min(1, 0.25 + 0.85 * t)) - 2 * t * t,
    tailJoin: [35.8, 58.8, 4.2],
    //: His tail waves as hers does (the owner: "both atlas avatars have a
    //: tail as well ... they all need to be dynamically animated").
    tailWave: { t: 0.5, zone: [0.42, 0.58] },
    tailStars: [[46.6, 61.4, 0.45], [54.2, 68.6, 0.35], [51.4, 78.4, 0.5], [55.6, 88.4, 0.35], [65.4, 89.4, 0.45]],
    tailTip: [67, 80.2],
    //: **A star-being, not an animatronic** (round 9, the owner: "it still
    //: looks like a fnaf character"). What read as mechanical: two stiff
    //: pillar legs with round feet, a blocky egg of a torso, straight tube
    //: arms with round paws, a wide fixed stare. Now the torso tapers from
    //: sloped shoulders to a waist and melts (the `waist` fade) into a trail
    //: of nebula wisps, no legs; the arms are slimmer, bend softly at
    //: the elbow and end in small relaxed mittens; the eyes are a size
    //: smaller under a relaxed lid (the CSS); and the body sways gently at
    //: rest. His trail is one thick wisp with thin strands off it (`lowers`,
    //: below): a comet's trail rather than her spectral tail.
    //: **Hair on the head** (round 9, the owner: "have the hair start a
    //: little on the head, not have it look like a bald head with lots of
    //: hair coming from the back"): a short cap swept to his right over the
    //: crown, its hairline cut into two small points; the crest and the
    //: ears rise from it (`atlasHairCap`).
    //: **Hair that frames the face** (INBOX 1607 b): the cap stopped at the
    //: temples with its hairline at 14.2, so 93% of the outline below the
    //: brows met the background (hers 79%): a bare egg. Now the hairline
    //: is at 16 and each side runs on down the temple into a short sideburn,
    //: proud of the cheek to y 26.6 and clear of the eye: 80% bare.
    cap: "M19.3 26.6C18.3 25.6 17.3 23.4 17.4 20.6C17.2 12.4 23.4 6.8 31 6.8C38.6 6.8 44.8 12.4 44.6 20.6C44.7 23.4 43.7 25.6 42.7 26.6C42.4 23.6 42 20.6 40.8 18.6C39.6 16.4 37.8 15 35.6 14.6C35.2 15.8 34.4 16.8 33.2 17.4C33.4 16.6 33.2 15.8 32.8 15.2C31.6 16 29.8 16.6 27.8 16.8C28.1 16 28 15.4 27.6 14.9C25 15.4 22.6 16.6 21.2 18.6C20 20.6 19.6 23.6 19.3 26.6Z",
    legs: false,
    //: The lower body's pose (`.atl-lower`, the CSS) shears and stretches
    //: about the join itself, the middle of the torso's fade into it (INBOX
    //: 615): about the hips below it, a float's lean slid the cloak 0.4
    //: across the join (0.9px at 2.2x, atlas615-join.js).
    lowerPivot: [31, 55.5],
    //: The aura's centre on the figure as drawn (L-world-class-413, atlasaura.js):
    //: at the default 31 it sat 9px left of the standing figure's middle in the
    //: large view (4.5 to 5.1%, past the sweep's 4%) and 6.5px left of the
    //: hanging one; at 33.5, as the feminine look's, both are within 1.5%.
    auraAt: [33.5, 46],
    //: **One snake of a wisp, sub-wisps branching off it** (INBOX 435 (3),
    //: wrapup-0927 item 7; the owner: "on the masculine atlas lower body
    //: looks like a tripod and very straight pencil-y, I was thinking like a
    //: thicker main whispy tail in the middle like a snake and then the
    //: smaller ones on the side", at release "too straight and pointy and
    //: not flowy", then "the side whisps should be thicker and more like
    //: proper sub whisps", "properly and cleanly integrated with the body
    //: and not obviously separate shapes", "the subwhisps look like spider
    //: or centipede legs" and "the bottom body whisps need to fit better to
    //: the full width of the main body and also the middle isnt now really
    //: bigger than the subwhisps"). Round 9 drew three near-straight
    //: streams of one width over a veil cut into two points: five parallel
    //: spikes. Now (`lowerTaper: "wisp"`):
    //: - the main wisp (`main`) leaves the torso as wide as the hips
    //:   (`hip`), flush with the body's flanks, narrows to a trunk (`w`)
    //:   by y 70, swings left, back right and curls in at the tip in one S,
    //:   and ends round, 1.6 across, not in a point;
    //: - two sub-wisps (`side`, -1 the viewer's left), not a mirrored pair:
    //:   each branches from inside the trunk at its own height (y 71 and
    //:   82), half the trunk's width there, and flows down and a little
    //:   out in one arc with no knee to a round tip, the two of different
    //:   lengths, like curls peeling off a plume of smoke, not legs.
    //: All of it is drawn as one silhouette (`spec.trail`, atlasBuild), so
    //: no join shows. Specks are placed along each centreline as [t, r].
    lowerTaper: "wisp",
    //: **His cloak** (INBOX 564): the main wisp worn as a cloak, [width at
    //: the hips, at its fullest, at the hem], in her dress's material
    //: (atlasBuild), the sub-wisps its tatters. Its dust is [t, across, r]
    //: along the cloak, its glints [t, across, size], its motes [dx, dy, r,
    //: glint] about the hem's end.
    cloak: [9.4, 12, 2],
    cloakDust: {
      dust: [[0.34, 0.2, 0.18], [0.4, -0.28, 0.14], [0.47, 0.05, 0.26], [0.53, 0.33, 0.12], [0.58, -0.14, 0.2], [0.64, 0.24, 0.13], [0.7, -0.3, 0.17], [0.77, 0.1, 0.22], [0.83, -0.2, 0.12], [0.9, 0.16, 0.15]],
      glints: [[0.49, -0.16, 0.8], [0.72, 0.2, 0.6]],
      motes: [[-3.4, 2.6, 0.3], [2.8, 3.4, 0.2], [-6.2, -1.2, 0.24], [5.4, -0.6, 0.16], [0.6, 5, 0.18], [-1.6, 4.6, 0.55, 1], [6.6, 2.4, 0.42, 1]],
    },
    //: **Back wisps** (L742, owner 2026-11-12: wisps wrap behind the body): a pair of ribbons that flank the trail and run wholly
    //: behind it (`back: [[0, 1]]`), low so they take the cloak's pose; they are the layer under the body, dimmer and softer.
    wisps: [
      { low: true, seg: [[28, 58, 20.6, 63.4, 18.4, 72, 22.4, 80], [22.4, 80, 26, 87, 22.6, 93, 17.6, 96.4]], back: [[0, 1]], sparkles: [0.3, 0.55, 0.78] },
      { low: true, seg: [[34, 60, 41.4, 66, 43.6, 74.6, 39.6, 82.4], [39.6, 82.4, 36, 89, 39.6, 94.4, 44.6, 97.6]], back: [[0, 1]], sparkles: [0.26, 0.5, 0.74] },
    ],
    lowers: [
      { main: true, seg: [[31, 56, 31, 63.5, 26, 68, 26.4, 75], [26.4, 75, 26.8, 82, 35.6, 83, 35.8, 90], [35.8, 90, 36, 95, 32.4, 98.2, 30.2, 96.2]], w: 8, hip: 10, specks: [[0.3, 0.34], [0.52, 0.3], [0.7, 0.32], [0.86, 0.26]] },
      { side: -1, seg: [[26.4, 71, 25.4, 77.4, 22.6, 82.6, 18.6, 84.4]], w: 3.2, specks: [[0.45, 0.24], [0.8, 0.2]] },
      { side: 1, seg: [[31.6, 82, 34.4, 85.6, 38.4, 90.6, 42.4, 98.6]], w: 2.5, specks: [[0.55, 0.22]] },
    ],
    //: **A V, not an egg** (INBOX 564, the owner: "fix or redesign the male
    //: main body on the atlas avatar instead of just being an oval"): the
    //: torso is widest across the shoulders (18.4 at y 39, where the egg
    //: was widest at the belly) and tapers to the hips (14 at y 55), where
    //: the trail leaves it as wide as they are, like a cloak.
    //: **Young and athletic, 19 to 21, as she is** (INBOX 614, the owner:
    //: "the masculine atlas kinda looks fat", "make the masculine atlas look
    //: hot and 19-21 like the feminine one"): the torso was 15.1 across the
    //: belly at y 51 under 18.6 shoulders, a broad soft column, and the
    //: cloak widened to 18.4 below it. Now defined shoulders 17 across taper
    //: in a V to a 9.5 waist and 9.8 hips (1.8 : 1 : 1.03, where it was 1.5
    //: : 1.2 : 0.8 against the belly; hers is 1.44 : 1 : 1.63), the arms are
    //: slimmer (3.8 to 1.6), the cloak and its tatters narrower (9.8 at the
    //: hips, 12 at its fullest) and the tail slimmer to match
    //: (scratchpad/ui-sweeps/atlas614-build.js).
    //: **A head on shoulders in her proportion** (INBOX 1607 b, the owner:
    //: "the size or shape or smth of the head looks off and a little
    //: creepy"): on 17 across, his head (the same drawing as hers) sat on
    //: shoulders 1.45 times hers, 1.09 heads across where she has 1.59.
    //: The shoulders are 15 across now (0.88 about the middle above y 44),
    //: the head 0.8 (the CSS), 1.31; the V stays at 1.58 to the waist, and
    //: each arm moved in whole by 1 with its root (atlasm1108.js).
    //: **A ball at the shoulder** (INBOX 1607 c, the owner: "the shoulder to
    //: arm join should be smoother"): the flank turns round each arm's pivot
    //: on a circle of 2.2 (T1 23.68 39.93 to T2 23.54 41.77, mirrored), and
    //: the arm starts on the pivot 4.4 across, so its root corners sit on
    //: that circle at every turn and its sides leave it on the tangent: no
    //: step at any angle the acts use (measured 0 to 130 degrees, CHANGELOG 1607).
    torso: "M26.2 35.4C25.3 36.4 24.46 38.53 23.68 39.93C23.36 40.49 23.31 41.17 23.54 41.77C25.09 45.89 26.8 55.4 26 61C28 63.4 34 63.4 36 61C35.2 55.4 36.91 45.89 38.46 41.77C38.69 41.17 38.64 40.49 38.32 39.93C37.54 38.53 36.7 36.4 35.8 35.4Z",
    //: **Arms that hang** (INBOX 564, 567, 568, the owner: "the arms still
    //: look separate and they stick straight out of the body and dont hang
    //: naturally"): from the shoulder the upper arm drops 13 degrees off
    //: vertical to the elbow, which bends 15 degrees, and the forearm falls
    //: back in beside the hip; 4.4 at the shoulder to 1.8 at the wrist,
    //: with a smaller mitten (0.9).
    armL: [[25.6, 41, 24.6, 44, 23.8, 46.6, 23.4, 49.6], [23.4, 49.6, 23, 52.6, 23.2, 55.4, 23.6, 57.8]],
    arm: [[36.4, 41, 37.4, 44, 38.2, 46.6, 38.6, 49.6], [38.6, 49.6, 39, 52.6, 38.8, 55.4, 38.4, 57.8]],
    armWidth: [4.4, 1.6],
    armHands: [-1, 1],
    handScale: 0.9,
    //: Where the right mitten grips a bell or a lantern (`atlasHandProps`).
    propHand: [38.4, 59.6],
  },
  //: **The feminine look** (the owner: "the female designs I gave you are
  //: quite different"): no ear tufts, only a small fin swept back at each
  //: temple; long hair streaming back and down with a constellation
  //: threaded through it; an hourglass figure that flows, below the hips,
  //: into one long spectral tail, with no legs and no feet (round 6, the
  //: owner: "it still has feet and legs. it shouldnt"; INBOX 535, the
  //: Galaxy Seed Sower); the right hand held out sowing star seeds; a
  //: paler, lilac skin (the CSS).
  feminine: {
    //: **Angel's-wing ears** (round 9, the owner: "improve the feminine
    //: ears, make them angelic and fluffy"). Round 6's fins were thin
    //: points that read as horns, and at icon size as two spikes on a
    //: blob. Now each is a small wing swept up and back from the temple:
    //: a smooth leading edge, a trailing edge of four rounded feather tips,
    //: three pale feather lines inside and a soft glow behind, so it reads
    //: as down and light, rounded at every size.
    ear: atlasScalePath("M22.8 11.6C19.8 8.2 15.2 4.4 9.8 3.4C7.6 3 7 6.4 9.2 7.6C6.8 8.6 7.4 11.8 10.4 11.6C8.8 13.6 10.8 15.6 13.8 14.6C13.4 16.8 16.6 18.2 19.4 17C20.4 16.6 20.8 16.2 21.2 15.6L22.8 11.6Z", 0.86, 21.6, 14),
    earFeathers: atlasScalePath("M20.6 13.4C17.4 10.4 14 7.6 10.6 5.6M20.2 14.8C17 13 14 11.6 11.2 10.2M20 15.8C18 15.6 16.2 15.2 14.6 14.2", 0.86, 21.6, 14),
    earGlow: [14.8, 9.6, 8, 7],
    earIn: "",
    earTip: [11.6, 5],
    fin: true,
    strand: "",
    //: **No legs** (`legs: false`: the figure draws none, and the companion
    //: builds no leg layers for this look).
    legs: false,
    //: **The Galaxy Seed Sower's body** (INBOX 535, the owner: "I want the
    //: female bottom half and main body the feminine atlas to be more like
    //: this", with the reference "Female Galaxy Seed Sower (expanded
    //: stance)"). No gown, no ribbons and nothing round the waist: an
    //: hourglass torso (`torso`,
    //: below) whose rounded hips flow, below the hips, into one long, wide
    //: spectral tail sweeping down and out to her right (the viewer's left)
    //: in a big C and curling up to a soft point, as a mermaid's or a
    //: wisp's (`lowers`, `lowerTaper: "sower"`): as wide as the hips where
    //: it leaves them, its inner side shaded the nebula's violet and
    //: speckled with small galaxy sparkles, a pale light along its outer
    //: side. The second, thinner ribbon tail is the comet tail (`tail`),
    //: now rooted at her other hip and curling up the other way. In the
    //: companion the big tail is the `lower` layer, which sways on its
    //: root; each pose shapes it from the group inside (`.atl-lower`, the
    //: CSS), which shears about the join (`lowerPivot`, INBOX 615).
    lowerPivot: [31, 55.5],
    lowerTaper: "sower",
    auraAt: [33.5, 46],
    //: **Astral wisps** (INBOX 535, the owner: "add some ribbon like astral
    //: celestial angelic wisps"): three ribbons of light, one about the
    //: waist, one about the dress, a small one by the held-out shoulder,
    //: each a soft glow under a brighter core and a trail of glints. Fills
    //: only. **They wrap her** (INBOX 554, the owner: "should wrap the body
    //: a bit more instead of all of it sitting in front"): the waist's and
    //: the dress's each leave from behind the body, swing out at one side,
    //: cross in front and go behind again at the other, a shawl round her;
    //: `back` is the runs of t behind, drawn under the body, dimmer and
    //: softer, the rest over it, the two crossing where the ribbon turns at
    //: each side. In the companion they are layers of their own
    //: (`wisps-back`, `wisps`), whose boxes drift on one slow clock. The
    //: two `low` ones take the dress's pose as well.
    wisps: [
      { seg: [[34, 47.4, 28, 45.6, 16, 45.8, 12.6, 50.2], [12.6, 50.2, 10.4, 54.6, 16, 58.6, 26, 58.6], [26, 58.6, 36, 58.6, 46, 56.4, 47.4, 60.2], [47.4, 60.2, 48.4, 63.6, 43, 65.6, 37, 65]], back: [[0, 0.25], [0.75, 1]], sparkles: [0.18, 0.34, 0.47, 0.6, 0.7, 0.86], low: true },
      { seg: [[35, 69, 29, 66.6, 19, 67.4, 16.6, 71.4], [16.6, 71.4, 14.6, 75, 19, 78.4, 27, 77.4], [27, 77.4, 35, 76.4, 40.6, 77.6, 39.4, 81], [39.4, 81, 38.4, 83.6, 33.4, 83.4, 28, 81.6]], back: [[0, 0.25], [0.75, 1]], sparkles: [0.2, 0.36, 0.5, 0.64, 0.72, 0.84], low: true },
      { seg: [[43.4, 31.6, 49.4, 26.4, 56, 29.6, 54.6, 36.4]], sparkles: [] },
    ],
    //: The dress's centreline, from the waist (y 51) down, out to the left
    //: and lifting at its end: INBOX 535's tail, kept (INBOX 559, the owner:
    //: "I prefered closer to the old tooth look ... maybe as a dress").
    //: **The dress is the hips** (INBOX 535, "make sure it actually looks
    //: joined to the body"): the torso fades out below the waist (52 to 58)
    //: and the dress, from the waist down, is as wide as the torso's own
    //: flank at each height (`atlasTune` reads it off the torso's outline),
    //: swelling to the hips and tapering from there to `tip` across, where
    //: it ends in one soft lobe (`width`, `hemTip`, atlasBuild). `dust` is
    //: star dust inside it, irregular, at [t, across, r]; `glints` a few
    //: four-point ones; `motes` the light it dissolves into past its end,
    //: [x, y, r, glint].
    lowers: [
      {
        seg: [[31, 51, 31, 60, 31.6, 69, 28.8, 77.4], [28.8, 77.4, 25.6, 85.4, 16, 90.6, 7, 89.8], [7, 89.8, 2.4, 89.4, -0.8, 87.6, -2.4, 84.6]],
        tip: 4,
        dust: [[0.31, -0.18, 0.2], [0.36, 0.27, 0.13], [0.44, 0.06, 0.28], [0.47, -0.36, 0.12], [0.55, 0.31, 0.17], [0.6, -0.11, 0.22], [0.66, 0.2, 0.12], [0.71, -0.3, 0.16], [0.79, 0.08, 0.24], [0.83, 0.34, 0.12], [0.9, -0.15, 0.15]],
        glints: [[0.5, -0.12, 0.85], [0.74, 0.18, 0.6]],
        motes: [[3.6, 92.2, 0.3], [-1.2, 91.4, 0.18], [-5, 87.8, 0.26], [-5.6, 82.6, 0.16], [-3.4, 79.4, 0.22], [1.4, 93.4, 0.14], [9.4, 92.8, 0.2], [-6.6, 85.6, 0.7, 1], [0.4, 94.2, 0.5, 1], [-4.6, 80.4, 0.45, 1]],
      },
    ],
    //: **The fringe, in strands** (INBOX 550, the owner: "improve ... the
    //: forehead hair"; before it, round 9's "school girl vibes" for a centre
    //: parting and curtains, and INBOX 480's "night cap" for a smooth dome).
    //: INBOX 480's answer stands: parted off centre over her right eye and
    //: swept across the brow to her left, the forehead showing between the
    //: locks. Its locks were notches cut in the cap's own edge, flat wedges
    //: with hard points (the outline turned 161.6 degrees in one 0.1 step,
    //: atlasluster.js). Now the cap stops at a smooth hairline under the
    //: fringe, and the fringe is five locks drawn over it (`fringe`, each
    //: [centreline, root width, tip width]): tapered from a broad root to a
    //: curved, round tip, a darker copy of them under each as their shadow
    //: on the brow, the roots' shade, a highlight band along each curve,
    //: and a few fine flyaway strands off the crown and the temples. The
    //: star is a small ornament pinned at the parting (`browStar`).
    cap: "M17.8 21C17.4 12.4 23.4 6.6 31 6.6C38.8 6.6 44.6 12.4 44.4 20.6C43.4 16.4 41 12.8 37.6 11C33 10.4 26.2 12.4 21.8 16C20.2 17.4 18.8 19 17.8 21Z",
    fringe: [
      { seg: [[37.8, 9.6, 31.6, 8.6, 24.4, 10.4, 20.8, 15.4], [20.8, 15.4, 19, 18, 18.6, 21, 19.6, 23.2]], w: [6.2, 0.5] },
      { seg: [[37.2, 10.2, 31.8, 10.4, 26.4, 12.8, 23.4, 17.6]], w: [5.4, 0.5] },
      { seg: [[37.4, 10.8, 33.6, 11.6, 30.4, 13.8, 29.2, 17.4]], w: [4.4, 0.5] },
      { seg: [[36.8, 11, 34.8, 12.6, 33.8, 14.6, 34.6, 16.6]], w: [2.4, 0.45] },
      { seg: [[38.2, 9.8, 40.8, 10.8, 42.8, 13.6, 43.4, 17.4]], w: [3.4, 0.45] },
    ],
    flyaways: "M36.4 8.6C32.4 6.2 27.4 6.4 24.2 9M41.8 11.2C44.4 12.2 45.8 14.8 45.6 17.8M20.4 14.4C17.8 15.4 16.6 17.8 17 20.4M33.6 12.4C31.8 13.6 31 15.2 31.2 16.6",
    browStar: [39.6, 10.2, 1],
    //: **Her arms hang** (INBOX 567, 568, the owner: "the arms still look
    //: separate and they stick straight out of the body and dont hang
    //: naturally"): the right arm, held out level to sow, now hangs as the
    //: left does, the upper arm 13 degrees off vertical, a 13 degree bend
    //: at the elbow, the forearm falling straight beside the hip; slimmer
    //: (4.2 to 1.9, `armWidth`). A gesture turns it up from there (its mood
    //: angles are the old ones less a right angle, the CSS). The seeds that
    //: hung off this hand at all times are gone (INBOX 1589, the owner: it
    //: "still has starts permanently coming from it"): she casts them from it
    //: now and then, while the arm is her own (`atlasMicroCast`).
    arm: [[35.6, 40.4, 36.6, 43.4, 37.4, 46.6, 37.8, 49.6], [37.8, 49.6, 38.2, 52.6, 38.2, 55, 37.8, 57.2]],
    armL: [[26.4, 40.4, 25.4, 43.4, 24.6, 46.6, 24.2, 49.6], [24.2, 49.6, 23.8, 52.6, 23.8, 55, 24.2, 57.2]],
    armWidth: [4.2, 1.9],
    armPivots: { l: [26.4, 40.6], r: [35.6, 40.6] },
    propHand: [38, 59],
    //: **The hair, drawn full** (the owner, round 5: "flowing, voluminous";
    //: the definitive stand, 63.png, where the hair is a mass the size of
    //: the head rising from the crown and streaming back in thick wavy
    //: locks, and one lock falls forward over the shoulder). Seven locks
    //: fan from the crown, up and back, straight back and down and back,
    //: each with a wave in it, their roots wide enough to overlap; a soft
    //: mass behind them fills what is left; the eighth falls forward past
    //: the left cheek to the shoulder. Nothing streams past x 78, so the
    //: companion's 64px box is overrun by the same margin as the tail.
    //: Round 9 (the owner: "there's a little gap between the large hair
    //: and the ears ... should the hair on the edge there be better
    //: connected to the head and not look like a separate shape"): every
    //: lock's root now starts inside the head, under its outline, so no
    //: lock's flat root end shows as a straight edge beside a wing; the
    //: mass grows from the middle of the head, up over the crown; and each
    //: lock is shaded darker at the scalp fading to its light ends
    //: (`atl-hair-root`), so the whole reads as one mass growing from the
    //: head rather than a slab laid behind it.
    //: **Soft, flowing hair, not a fan of spikes** (INBOX 567, the owner:
    //: "can the female long hair be better redesigned to be more attractive
    //: and beautiful and flowy ... the hair right now makes her look a
    //: little like a punk"). Seven thin locks fanned out from the crown to
    //: points, each its own direction. Now four broad locks (10 to 12 at
    //: the root) sweep up over the crown together and fall down her back in
    //: one S, each ending in a soft curl with a round tip 2.2 or more
    //: across (`roundLocks`); a darker mass behind them carries the volume
    //: down past the shoulder; one fine strand frames the face on the left.
    //: Each lock has a sheen band along its curve (INBOX 550).
    roundLocks: true,
    locks: [
      { seg: [[27, 14, 30, -4, 50, -8, 60, 2], [60, 2, 70, 12, 68, 26, 62, 36], [62, 36, 57, 44, 59, 52, 65, 54]], w: [10, 2.4] },
      { seg: [[29, 12, 36, -5, 56, -2, 63, 10], [63, 10, 70, 24, 64, 38, 60, 48], [60, 48, 57, 56, 60, 63, 65.4, 62.4]], w: [11.5, 2.4] },
      { seg: [[33, 12, 42, 0, 58, 6, 61, 20], [61, 20, 64, 34, 56, 46, 54, 56], [54, 56, 52, 64, 55, 70, 60, 69.4]], w: [11, 2.4] },
      { seg: [[37, 14, 46, 8, 56, 16, 56, 28], [56, 28, 56, 40, 48, 50, 48, 60], [48, 60, 48, 66, 51, 70, 55, 69.6]], w: [9, 2.2] },
      { seg: [[24.6, 17, 19, 21, 16, 30, 18, 38], [18, 38, 20, 46, 17, 52, 13.6, 54]], w: [4.6, 1.4] },
      { seg: [[31, 21, 29, 2, 46, -6, 60, 0], [60, 0, 72, 8, 72, 30, 64, 48], [64, 48, 60, 56, 52, 60, 46, 62]], w: [22, 7], mass: true },
    ],
    head: [
      { seg: [[25.4, 15, 26, 2, 44, -1, 54, 6], [54, 6, 60, 11, 61, 18, 57, 23]], w: [8.6, 2] },
      { seg: [[27, 12.4, 32, -1, 50, 0, 57, 10], [57, 10, 62, 17, 61, 26, 56, 31]], w: [10, 2.2] },
      { seg: [[31, 11.4, 38, -2, 54, 2, 58, 15], [58, 15, 61, 24, 58, 32, 53, 37]], w: [10, 2.2] },
      { seg: [[35.6, 12.6, 43, 3, 54, 8, 56, 20], [56, 20, 58, 29, 55, 36, 50, 40]], w: [8.6, 2] },
      { seg: [[24.6, 17, 19, 21, 16, 30, 18, 38]], w: [4.6, 1.4] },
      { seg: [[31, 20, 29, 2, 44, -6.8, 55, -3], [55, -3, 63, 1, 64, 14, 60, 26]], w: [18, 5], mass: true },
    ],
    hairStars: [[48, -4], [60, 2], [66, 16], [66, 30], [61, 44], [60, 56], [57, 66]],
    //: **An hourglass** (INBOX 535, the reference's "defined feminine
    //: torso"): narrow shoulders (9.2 across where the arms join), a small
    //: chest curve, a clear waist (8.2 at y 51, upright there so the line
    //: has no corner) that flares gently into the hips (13.6 at y 59), and
    //: a round bottom the dress grows from, one continuous
    //: line with no seam. Round 9's lesson stands: no line
    //: anywhere on the chest, its form carried by light alone
    //: (`chestLight`). The five curves keep their roles (two per flank,
    //: one hem), which `atlasTorsoEdge` counts on. The torso fades into the
    //: tail over 62 to 69 (the feminine `waist` mask), below the hips.
    //: **Slender, 19 to 21** (INBOX 563, the owner: "I feel like the hip
    //: makes it look fat"): the hips 13.6 across where they were 17.2, the
    //: waist 8.2 where it was 9.6, the chest a little narrower, a gentle S.
    torso: "M26.4 35.4C23.4 38.8 26.6 44.6 26.9 51C27.1 55 23.8 57.2 24.4 61.6C25 67.6 37 67.6 37.6 61.6C38.2 57.2 34.9 55 35.1 51C35.4 44.6 38.6 38.8 35.6 35.4Z",
    //: [cx, cy, rx, ry] of the glow on each side and of the shade under it.
    chestLight: { glow: [[27.8, 42.6, 3.6, 3], [34.2, 42.6, 3.6, 3]], shade: [[27.9, 45.6, 3.4, 1.8], [34.1, 45.6, 3.4, 1.8]] },
    brow: "arch",
    lashes: true,
    //: The second, thinner ribbon tail (INBOX 535): from her left hip, the
    //: other way from the dress, curling upward. **Longer, finer, and
    //: feathered like her wings** (INBOX 565, the owner: "make the feminine
    //: tail a little longer and flowy, maybe a subtle texture to match the
    //: angel ears"): a fourth curve curls its end in on itself (23%
    //: longer), it thins to 0.7 across at a round tip (2 or more until the
    //: last tenth), filaments run along it as the feathers run along a
    //: wing (`tailFilaments`, fractions of its half-width off the middle),
    //: and its tip wears the wings' soft glow, not the comet's.
    tail: [[33.4, 57.4, 42.4, 62.6, 56.6, 62, 53.6, 74], [53.6, 74, 49.4, 83.4, 53, 92, 62, 92.4], [62, 92.4, 69.6, 92.6, 72, 86, 66.6, 82.6], [66.6, 82.6, 61.4, 79.2, 60.4, 72.6, 64.4, 69.8]],
    tailWidth: (t) => 3.6 + 4.8 * Math.sin(Math.PI * Math.min(1, 0.22 + 0.86 * t)) - 2.9 * t ** 6,
    tailJoin: [37.8, 60.2, 4.6],
    tailRound: true,
    tailFilaments: [-0.42, -0.1, 0.3],
    //: **A wave down her tail** (INBOX 554): in the companion the tail is
    //: drawn twice, its root half and its tip half, the tip turning about
    //: the joint (`t` along the tail) a quarter of a sway behind the root,
    //: so each sway travels down to the tip; across `zone` the two halves
    //: cross-fade (`atlasTailMasks`).
    tailWave: { t: 0.5, zone: [0.42, 0.58] },
    tailStars: [[46.4, 62.4, 0.45], [54.4, 70, 0.35], [50.4, 80.6, 0.5], [54, 90, 0.35], [62.4, 92, 0.45], [69, 87.6, 0.35], [62.8, 77.4, 0.3]],
    tailTip: [64.4, 69.8],
  },
};

//: A run of cubic segments scaled about a root and, from `from` on, turned
//: about that segment's start: the tail's length and curl.
function atlasTuneSegs(segs, root, k, curlDeg, from) {
  const [rx, ry] = root;
  const out = segs.map((seg) => seg.map((v, i) => (i % 2 ? ry + (v - ry) * k : rx + (v - rx) * k)));
  if (curlDeg && out.length > from) {
    const a = (-curlDeg * Math.PI) / 180;
    const [px, py] = [out[from][0], out[from][1]];
    const turn = (x, y) => [px + (x - px) * Math.cos(a) - (y - py) * Math.sin(a), py + (x - px) * Math.sin(a) + (y - py) * Math.cos(a)];
    for (let i = from; i < out.length; i += 1) {
      for (let j = i === from ? 2 : 0; j < 8; j += 2) [out[i][j], out[i][j + 1]] = turn(out[i][j], out[i][j + 1]);
    }
  }
  return out.map((seg) => seg.map((v) => +v.toFixed(2)));
}

//: The glints' sizes along a wisp, so no two neighbours match (INBOX 550).
const ATLAS_GLINT_K = [1.3, 0.55, 0.9, 0.7, 1.1];

//: **Each look is built on its first read** (L-world-class-354): building
//: both at eval was 52 of atlas.js's 86 ms eval task at 4x CPU. `atlasBuild`
//: takes the tune and marks every look stale; `ATLAS_LOOKS.<look>` is a getter
//: (installed below) that builds that look with this tune the first time it
//: is read, and each look is warmed in a task of its own after the eval
//: (`atlasWarmLook`), so a drawing rarely pays for it.
function atlasBuild() {
  atlasBuild.tune = atlasTune();
  atlasBuild.built.clear();
  atlasBuild.gens.clear();
  return atlasBuild.tune;
}

atlasBuild.built = new Set();

//: A look half built, by spec: `drain` resumes it (one part with `slice`, else to the end).
atlasBuild.gens = new Map();

atlasBuild.drain = function (spec, slice) {
  let gen = atlasBuild.gens.get(spec);
  if (!gen) {
    if (atlasBuild.built.has(spec)) return true;
    atlasBuild.gens.set(spec, (gen = atlasBuildLook(spec)));
  }
  for (;;) {
    if (gen.next().done) {
      if (atlasBuild.gens.get(spec) === gen) atlasBuild.gens.delete(spec);
      return true;
    }
    if (slice) return false;
  }
};

//: A generator: it yields between its parts so the warm task can build a look
//: in slices (`atlasBuild.drain`); a read that needs the look runs the rest.
function* atlasBuildLook(spec) {
  atlasBuild.built.add(spec);
  const tune = atlasBuild.tune || (atlasBuild.tune = atlasTune());
  const lock = (l, round) => ({ fill: atlasStem(l.seg, atlasTaper(l.w[0], l.w[1]), { samples: 10, cap: false, round }), light: atlasStemEdge(l.seg, atlasTaper(l.w[0], l.w[1]), 10), mass: !!l.mass });
  const root = [spec.tail[0][0], spec.tail[0][1]];
  const tail = atlasTuneSegs(spec.tail, root, tune.tailLength, tune.tailCurl, spec.tail.length - 1);
  spec.tailPath = atlasStem(tail, spec.tailWidth, { samples: 14, round: !!spec.tailRound });
  spec.tailSegsNow = tail;
  //: Her tail's filaments (INBOX 565): open lines along it at fixed
  //: fractions of its half-width, from a fifth of the way to near the tip.
  spec.tailFilamentPaths = (spec.tailFilaments || []).map((k) => {
    const pts = atlasStemSides(tail, () => 0, 14, (t) => (spec.tailWidth(t) / 2) * k).left;
    const run = pts.slice(Math.round(pts.length * 0.18), Math.round(pts.length * 0.92));
    return `M${atlasFix(run[0][0])} ${atlasFix(run[0][1])}${atlasSmooth(run)}`;
  }).join("");
  spec.streamPath = atlasStem(tail, (t) => spec.tailWidth(t) * 0.26, { samples: 14, shift: (t) => spec.tailWidth(t) * 0.22 * Math.sin(Math.PI * 2.6 * t) });
  spec.silkPath = atlasStem(tail, (t) => spec.tailWidth(t) * 0.24, { samples: 14, shift: (t) => -spec.tailWidth(t) * 0.3 * Math.sin(Math.PI * 2.6 * t + 1.1) });
  //: The stars ride the tail's scale; the tip is the tuned tail's end.
  spec.tailStarsNow = spec.tailStars.map(([x, y, r]) => [+(root[0] + (x - root[0]) * tune.tailLength).toFixed(2), +(root[1] + (y - root[1]) * tune.tailLength).toFixed(2), r]);
  const last = tail[tail.length - 1];
  spec.tailTipNow = [last[6], last[7]];
  yield;
  const n = tune.lockCount > 0 ? Math.round(tune.lockCount) : spec.locks.length;
  spec.lockPaths = spec.locks.slice(0, n).map((l) => lock(l, !!spec.roundLocks));
  spec.headPaths = spec.head.slice(0, n).map((l) => lock(l, !!spec.roundLocks));
  yield;
  //: **Lustre** (INBOX 550): a look with a fringe (the feminine) wears a
  //: highlight band along each lock of the mane, inside its lit edge and
  //: thin at both ends (`sheen`, drawn on its own lock); the masculine none.
  if (spec.fringe) {
    const sheen = (l) => atlasStem(l.seg, (t) => 0.1 + l.w[0] * 0.2 * Math.sin(Math.PI * t) ** 0.8, { samples: 10, round: true, shift: (t) => -atlasTaper(l.w[0], l.w[1])(t) * 0.2 });
    for (const [list, paths] of [[spec.locks, spec.lockPaths], [spec.head, spec.headPaths]]) paths.forEach((p, i) => { if (!p.mass) p.sheen = sheen(list[i]); });
    //: The fringe: each lock from its broad root to a round tip half a
    //: unit across, both ends round (`round`); its shadow a little
    //: wider; its highlight a band thin at both ends on the side the
    //: lock curves away from, the light's side.
    spec.fringePaths = spec.fringe.map(({ seg, w: [a, b] }) => {
      const width = (t) => b + (a - b) * (1 - t ** 1.5);
      const side = seg.at(-1)[6] < seg[0][0] ? 1 : -1;
      const band = (k) => atlasStem(seg, (t) => 0.12 + a * k * Math.sin(Math.PI * t) ** 0.9, { samples: 12, round: true, shift: (t) => side * width(t) * 0.18 });
      return { fill: atlasStem(seg, width, { samples: 12, round: true }), under: atlasStem(seg, (t) => width(t) * 1.12 + 0.2, { samples: 12, round: true }), soft: band(0.3), bright: band(0.12) };
    });
  }
  yield;
  spec.torsoNow = atlasScalePathX(spec.torso || ATLAS_TORSO_PATH, tune.bodyWidth, 31);
  spec.torsoEdgeNow = atlasScalePathX(atlasTorsoEdge(spec.torso || ATLAS_TORSO_PATH), tune.bodyWidth, 31);
  yield;
  if (spec.lowers) {
    atlasBuild.lowers(spec);
  }
  yield;
  if (spec.arm) {
    //: The left arm hangs with the body on its right normal; the right
    //: arm is held out, palm down, the thumb along its upper edge.
    //: Round 6: the same shoulder inside the chest and the same mitten
    //: as the main look, a little slighter (5 to 2.3), not the 3.9 to 1.9
    //: stick with a small knob that the owner's screenshot showed.
    //: Round 9: a look may name its arms' widths, each hand's thumb side
    //: and the mitten's size (the masculine arms hang, both thumbs in).
    const [w0, w1] = spec.armWidth || [5, 2.3];
    const [thumbL, thumbR] = spec.armHands || [-1, -1];
    const k = spec.handScale || 1.05;
    //: The jointed arm (`atlasArmPath`): each arm's two drawn segments,
    //: its width and its hand, for the rig to bend at the elbow and the
    //: wrist. At rest (no bend) it draws exactly `armPaths`.
    spec.armRig = { l: { segs: spec.armL, width: atlasLimbTo(w0, w1), hand: atlasHand(thumbL, k) }, r: { segs: spec.arm, width: atlasLimbTo(w0, w1), hand: atlasHand(thumbR, k) } };
    spec.armPaths = ["l", "r"].map((side) => [side, atlasArmPath(spec.armRig[side], 0, 0)]);
  }
  if (spec.legs === false) spec.legPaths = [];
  yield;
  //: **The astral wisps, tapered and lit** (INBOX 550, the owner of flat
  //: lavender bands with dot sparkles: "improve the whisps"). Each is a
  //: ribbon that swells fast from a fine, round root to 2.95 across a
  //: third of the way along and tapers to a fine, round tip; a glow 2.6
  //: times as wide under it; a lit edge along its outer side; painted
  //: with a gradient of nebula hues along it (`wisp<i>`, the defs) and
  //: faded out at both ends (`wispends`). Its sparkles are four-point
  //: glints in five sizes (`ATLAS_GLINT_K`), each a little off the
  //: centreline, alternately to either side.
  if (spec.wisps) {
    atlasBuild.wisps(spec);
  }
}

//: The lower body (the trail, the cloak or the dress), split from `atlasBuildLook`.
atlasBuild.lowers = (spec) => {
  //: Every wisp starts 6 units higher, straight up inside the torso,
  //: so its root is under the body's fade (the `lowerin` mask) rather
  //: than a flat end showing through it at the waist.
  const rooted = (seg) => {
    const [x, y] = seg[0];
    return [[x, y - 6, x, y - 4, x, y - 2, x, y], ...seg];
  };
  if (spec.lowerTaper === "wisp") {
    //: The masculine trail (`lowers`, above). The main wisp leaves the
    //: torso as wide as the body is at the hips (`hip`, 16 inside the
    //: torso, 14.3 at y 56 where the torso's flanks are 14.4 apart), so
    //: its outline carries straight on from the body's with no pinch at
    //: the waist (the owner: "the bottom body whisps need to fit better
    //: to the full width of the main body"); the flare goes by a
    //: quarter of the way down (y 70), and from there it is a trunk `w`
    //: across tapering evenly to a round tip 1.6 across, twice the width
    //: of each sub-wisp where that one branches ("the middle isnt now
    //: really bigger than the subwhisps"). A sub-wisp is built the same
    //: way at its own width: full where it leaves the main wisp,
    //: tapering evenly to a round tip 0.9 across, from inside the main
    //: wisp so its root is part of the trunk.
    const ease = (a, b, t) => {
      const k = Math.min(1, Math.max(0, (t - a) / (b - a)));
      return k * k * (3 - 2 * k);
    };
    const main = (w, hip) => (t) => 1.6 + (w - 1.6) * (1 - t) ** 0.8 + (hip - w) * (1 - ease(0.28, 0.48, t));
    //: **A cloak** (INBOX 564, "same with the lower body"; the brief: "a
    //: cloak-like trailing form in his register, in the same celestial
    //: material"). With `cloak` [hip, peak, tip] the main wisp is his
    //: cloak: as wide as the torso where it leaves it (y 56, the rooted
    //: run's first quarter is inside the body), swelling to `peak` a
    //: third of the way down as cloth falls away from the hips, then
    //: tapering along the same S to a soft lobe (`hemTip`); the
    //: sub-wisps are its trailing tatters, in the same material.
    const cloak = spec.cloak ? (([hip, peak, tip]) => (t) => {
      const u = Math.max(0, (t - 0.25) / 0.75);
      return u < 0.32 ? hip + (peak - hip) * Math.sin((Math.PI / 2) * (u / 0.32)) : tip + (peak - tip) * ((1 - u) / 0.68) ** 1.2;
    })(spec.cloak) : null;
    const sub = (w) => (t) => 0.9 + (w - 0.9) * (1 - t) ** 0.95;
    const parts = spec.lowers.map(({ main: isMain, side, seg: drawn, w, hip, specks }) => {
      const seg = drawn[0][1] < 62 ? rooted(drawn) : drawn;
      const width = isMain ? cloak || main(w, hip) : sub(w);
      return {
        side: side || 0,
        seg,
        width,
        fill: atlasStem(seg, width, { samples: 14, cap: true, tip: isMain && cloak ? atlasHemTip : null }),
        stream: atlasStem(seg, (t) => width(t) * 0.26, { samples: 14, cap: true, shift: (t) => width(t) * 0.2 * Math.sin(Math.PI * 2.4 * t + 0.4) }),
        //: Specks ride the drawn centreline, at [t, r].
        specks: specks.map(([t, r]) => [...atlasSegsAt(drawn, t).map(atlasFix), r]),
      };
    });
    spec.lowerPaths = parts;
    //: **One silhouette** (the owner: "make sure that they are properly
    //: and cleanly integrated with the body and not obviously separate
    //: shapes"). Each translucent paint is one path holding every
    //: wisp as a subpath: every stem is walked the same way round, so
    //: the nonzero fill paints where they overlap once, and a sub-wisp
    //: grows out of the main wisp with no brighter band, no line and no
    //: change of opacity at the join; drawn as separate paths, the
    //: overlap of two translucent fills showed as a lighter patch where
    //: each branch left the trunk. No veil: a haze round the trail drawn
    //: as a wider shape showed its own edge a unit outside the wisps, a
    //: second outline; and no lit edge is stroked along the main wisp
    //: (it ran across the roots of the branches).
    const join = (key) => parts.map((p) => p[key]).join("");
    if (!cloak) spec.trail = { fill: join("fill"), stream: join("stream"), specks: parts.flatMap((p) => p.specks) };
    else {
      //: Her dress's material (`spec.sower`, drawn by `atlasBody`): the
      //: flow's paint with a nebula in it, two soft sweeps of light for
      //: the cloak's folds, a rim light on its outer side, star dust,
      //: two glints, and past the hem the motes it breaks into; the
      //: whole silhouette one path, so tatter and cloak are one shape.
      const m = parts.find((p, i) => spec.lowers[i].main);
      const at = (t, across) => {
        const [x, y] = atlasSegsAt(m.seg, t);
        const [x1, y1] = atlasSegsAt(m.seg, Math.min(1, t + 0.01));
        const len = Math.hypot(x1 - x, y1 - y) || 1;
        const o = (across * m.width(t)) / 2;
        return [atlasFix(x - ((y1 - y) / len) * o), atlasFix(y + ((x1 - x) / len) * o)];
      };
      const sweep = (t0, t1, from, to, k) => {
        const { segs, at: g } = atlasSegsCut(m.seg, t0, t1);
        return atlasStem(segs, (t) => 0.1 + m.width(g(t)) * k * Math.sin(Math.PI * t) ** 1.2, { samples: 8, round: true, shift: (t) => m.width(g(t)) * (from + (to - from) * t) });
      };
      const [tx, ty] = m.seg.at(-1).slice(6, 8);
      const c = spec.cloakDust;
      spec.sower = {
        fill: join("fill"),
        sheen: sweep(0.3, 0.72, -0.3, 0.22, 0.3) + sweep(0.55, 0.92, 0.26, -0.18, 0.2),
        rim: atlasStem(m.seg.slice(1), (t) => (0.08 + m.width(0.25 + 0.75 * t) * 0.08) * Math.sin(Math.PI * t) ** 0.7, { samples: 16, round: true, shift: (t) => -m.width(0.25 + 0.75 * t) * 0.42 }),
        dust: [...c.dust, ...atlasSpecks.weave()].map(([t, a, r]) => [...at(t, a), r]),
        glints: c.glints.map(([t, a, k]) => [...at(t, a), k]),
        motes: c.motes.map(([x, y, r, g]) => [atlasFix(tx + x), atlasFix(ty + y), r, g]),
        glow: parts.map((p, i) => atlasStem(p.seg, (t) => p.width(t) + 1.3, { samples: 14, cap: true, tip: spec.lowers[i].main ? atlasHemTip : null })).join(""),
      };
    }
  } else if (spec.lowerTaper === "sower") {
    atlasBuild.sower(spec);
  }
};

//: The Seed Sower's dress, split from `atlasBuild.lowers`.
atlasBuild.sower = (spec) => {
  //: The Seed Sower's tail, now a dress (INBOX 535, 559): the hips'
  //: width where it leaves them, eased (no pinch) to a long taper and
  //: a soft lobe `tip` across.
  const [{ seg, tip, dust, glints, motes }] = spec.lowers;
  //: The torso's left flank below the waist (its second curve), as
  //: the half-width at each height, down to the hips' widest.
  const torso = spec.torsoNow.match(/-?[0-9.]+/g).map(Number);
  const flank = [torso.slice(6, 8), torso.slice(8, 10), torso.slice(10, 12), torso.slice(12, 14)];
  const half = [];
  for (let i = 0; i <= 120; i += 1) {
    const u = i / 120;
    const v = 1 - u;
    const k = [v * v * v, 3 * v * v * u, 3 * v * u * u, u * u * u];
    half.push([k.reduce((a, c, j) => a + c * flank[j][1], 0), 31 - k.reduce((a, c, j) => a + c * flank[j][0], 0)]);
  }
  const widest = half.reduce((a, b) => (b[1] > a[1] ? b : a));
  const hipAt = (y) => {
    for (let i = 1; i < half.length; i += 1) {
      if (half[i][0] >= y) {
        const [y0, h0] = half[i - 1];
        const [y1, h1] = half[i];
        return 2 * (h0 + ((h1 - h0) * (y - y0)) / Math.max(1e-6, y1 - y0));
      }
    }
    return 2 * widest[1];
  };
  let tHip = 0;
  for (let i = 0; i <= 400; i += 1) {
    if (atlasSegsAt(seg, i / 400)[1] >= widest[0]) {
      tHip = i / 400;
      break;
    }
  }
  const w = 2 * widest[1];
  const width = (t) => (t <= tHip ? hipAt(atlasSegsAt(seg, t)[1]) : tip + (w - tip) * ((1 - t) / (1 - tHip)) ** 1.15);
  //: **A dress, not a tooth** (INBOX 554, the owner: "the lower body
  //: still looks too sharp like a tooth"; 559). The tooth was its end:
  //: `cap`'s arc bulges inward (`atlasStem`), a notch with two horns.
  //: Now the end is one soft lobe a little longer than it is wide,
  //: a little fuller on the side it curls from, leaving each side
  //: along it, so nothing on the outline is a corner; and the last
  //: third of the dress dissolves into light (`hemfade`, the defs).
  const hemTip = atlasHemTip;
  //: A point `across` of the half-width off the centreline at `t`.
  const at = (t, across) => {
    const [x, y] = atlasSegsAt(seg, t);
    const [x1, y1] = atlasSegsAt(seg, Math.min(1, t + 0.01));
    const len = Math.hypot(x1 - x, y1 - y) || 1;
    const o = (across * width(t)) / 2;
    return [atlasFix(x - ((y1 - y) / len) * o), atlasFix(y + ((x1 - x) / len) * o)];
  };
  //: A fold's light (INBOX 559: "one or two broad, soft, diagonal sheen
  //: sweeps ... never parallel stripes"): a broad band over part of
  //: the dress, thin at both ends, that crosses it from one side to
  //: the other along the way.
  const sweep = (t0, t1, from, to, k) => {
    const { segs, at: g } = atlasSegsCut(seg, t0, t1);
    return atlasStem(segs, (t) => 0.1 + width(g(t)) * k * Math.sin(Math.PI * t) ** 1.2, { samples: 8, round: true, shift: (t) => width(g(t)) * (from + (to - from) * t) });
  };
  //: The shape test reads the stem as built (`seg`, `width`).
  spec.lowerPaths = [{ side: 0, seg, width, specks: [] }];
  spec.sower = {
    fill: atlasStem(seg, width, { samples: 18, round: true, tip: hemTip }),
    sheen: sweep(0.18, 0.7, 0.3, -0.26, 0.34) + sweep(0.48, 0.9, -0.24, 0.22, 0.22),
    //: A rim light on the outer side only (a stem's negative shift is
    //: the side away from its bend), thin at both ends.
    rim: atlasStem(seg, (t) => (0.08 + width(t) * 0.09) * Math.sin(Math.PI * t) ** 0.7, { samples: 18, round: true, shift: (t) => -width(t) * 0.42 }),
    dust: [...dust, ...atlasSpecks.weave()].map(([t, a, r]) => [...at(t, a), r]),
    glints: glints.map(([t, a, k]) => [...at(t, a), k]),
    motes,
    width,
    seg,
    tipAt: seg[seg.length - 1].slice(6, 8),
    //: The body's edge glow carried down the dress: the stroke's 0.65
    //: outside the torso's flank, as a fill 1.3 wider, round its end.
    glow: atlasStem(seg, (t) => width(t) + 1.3, { samples: 18, round: true, tip: hemTip }),
  };
};

//: The wisps' ribbons, pieces and glints, split from `atlasBuildLook`.
atlasBuild.wisps = (spec) => {
  const ribbon = (t) => 0.45 + 2.5 * Math.sin(Math.PI * t ** 0.65) ** 1.2;
  const lit = (t) => 0.1 + 0.36 * Math.sin(Math.PI * t ** 0.65) ** 1.2;
  //: One run of a wisp, `t0` to `t1`, its widths those of the whole.
  const piece = (seg, t0, t1) => {
    const { segs, at } = atlasSegsCut(seg, t0, t1);
    const k = Math.max(4, Math.round(16 / segs.length));
    return {
      core: atlasStem(segs, (t) => ribbon(at(t)), { samples: k, round: true }),
      glow: atlasStem(segs, (t) => ribbon(at(t)) * 2.6 + 0.6, { samples: k, round: true }),
      edge: atlasStem(segs, (t) => lit(at(t)), { samples: k, round: true, shift: (t) => (ribbon(at(t)) - lit(at(t))) / 2 }),
    };
  };
  spec.wispPaths = spec.wisps.map(({ seg, sparkles, low, back = [] }) => {
    const front = [];
    let from = 0;
    for (const [a, b] of back) {
      if (a > from) front.push([from, a]);
      from = b;
    }
    if (from < 1) front.push([from, 1]);
    const behind = (t) => back.some(([a, b]) => t >= a && t <= b);
    return {
      low: !!low,
      front: front.map(([a, b]) => piece(seg, a, b)),
      back: back.map(([a, b]) => piece(seg, a, b)),
      glints: sparkles.map((t, i) => {
        const [x, y] = atlasSegsAt(seg, t);
        const [x1, y1] = atlasSegsAt(seg, Math.min(1, t + 0.01));
        const len = Math.hypot(x1 - x, y1 - y) || 1;
        const off = (i % 2 ? -1 : 1) * ribbon(t) * 0.22;
        return [atlasFix(x - ((y1 - y) / len) * off), atlasFix(y + ((x1 - x) / len) * off), ATLAS_GLINT_K[i % ATLAS_GLINT_K.length], behind(t)];
      }),
    };
  });
};

//: Scales a hand-drawn path's x about a centre line (the torso's width).
function atlasScalePathX(d, k, cx) {
  return d.replace(/([MCLQ])([^MCLQZ]*)/g, (m, cmd, body) => {
    const n = body.trim().split(/[\s,]+/).map(Number);
    return cmd + n.map((v, i) => +(i % 2 ? v : cx + (v - cx) * k).toFixed(2)).join(" ");
  });
}

function atlasRetune(next) {
  if (typeof window !== "undefined") window.ATLAS_TUNE = { ...(window.ATLAS_TUNE || {}), ...(next || {}), colours: { ...(window.ATLAS_TUNE?.colours || {}), ...(next?.colours || {}) } };
  const tune = atlasBuild();
  //: A gradient's colours resolve on the shared defs, not on the drawing.
  for (const host of document.querySelectorAll("svg.atl-defs")) {
    for (const key of ATLAS_TUNE_COLOURS) host.style.setProperty(`--atl-${key}`, tune.colours[key] || "");
  }
  atlasRepaint();
  return tune;
}

for (const [name, spec] of Object.entries(ATLAS_LOOKS)) {
  Object.defineProperty(ATLAS_LOOKS, name, {
    enumerable: true,
    get() {
      atlasBuild.drain(spec);
      return spec;
    },
  });
  //: One part per task: the whole look in one was 55 to 66 ms at 4x CPU.
  setTimeout(function atlasWarmLook() {
    if (!atlasBuild.drain(spec, true)) setTimeout(atlasWarmLook, 0);
  }, 0);
}

atlasBuild();
