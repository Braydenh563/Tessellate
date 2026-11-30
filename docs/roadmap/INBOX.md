# Inbox: things the owner dropped in while work was in flight

**How this file is used (the interrupt rule).** Anything the owner sends
while a step is in progress (a bug, a screenshot, a request, an opinion,
a usage figure) is appended here verbatim with the time, and NOT acted on
until the step in hand has passed its gate and is committed. Then, at that
boundary only, the inbox is triaged in one pass:

1. A bug in something built this session goes next (it is cheaper now).
2. A bug elsewhere becomes a LEDGER row (`python scripts/ledger.py add`)
   with the owner's words, scheduled by impact.
3. A feature or design request becomes a LEDGER row, or a row in the plan it
   belongs to; it is never built ad hoc. INBOX is intake only: a triaged item
   becomes a LEDGER row or HISTORY.
4. An opinion or a decision is recorded in the plan it affects and
   followed from then on.
5. "X% usage" means commit and push now, then continue more tersely.

Each item is moved out of this file when it has a home, with one line in
the report saying where it went. The point: the owner's pile after a usage
reset is processed as a batch at a boundary, the step that was in flight is
finished to standard first, and the goals in HANDOVER's "Now" line are
never lost to the smaller stuff.

## What is actually open, 2026-09-14

The 2026-09-09 to 2026-09-13 batches (110, 111, 114, 174, 176, 177, 180)
are in HISTORY's "INBOX resolved" with every sub-report marked; the three
residues they left are owned elsewhere: the graph agent popup redesign
(GRAPH_PLAN Phase 6, built: its "Built, Phase 6" block), the mind map ring (MINDMAP_PLAN "Decisions made,
2026-09-13 night", the mapux agent), and the second batch's five
not-reproduced visuals (BACKLOG, "Reported, not reproduced"). Everything
below is open work from the night of 2026-09-13 and the morning after,
with its owner named in the entry.

## Open items



### 2026-11-30 ~14:00Z: owner report, Windows desktop, build 0.7.0, dark theme

1. Companion cut (rows L-ui-modernisation-253, 254, 255; the brief called them 209 to 211), three bottom-left crops: a dark band about 30px tall (#1a1a1a-ish on a #262626-ish page) runs full width directly above the bottom status row with the jobs chip "1 run"; Atlas sits on the band and her lower half is hidden behind it. Shot 1: perch frame (blue ring, ~190px), band cuts ring and body at one line, purple swish at top. Shot 2: full-body pose, white orbit swirls, legs and lower swirls cut. Shot 3: no frame, only head and swish above the band. A small pink circle sits ~90px above (maybe 254's pink patch).
2. Lag lines: "input 1528ms on dashboard: pointerout on button#dash-find", "input 1136ms pointerout on div.dock.dash-dock", "frame 1474ms on dashboard: atlas-life.js step 29ms; atlas-motion.js atlasRigLook 22ms (forced layout 21ms)", "frame 229ms avatars.js release 87ms (forced layout 77ms)" after pointerup on button.nm-buddy-face, "frame 277ms on graph: settings-models.js onload 15ms" opening Settings.
