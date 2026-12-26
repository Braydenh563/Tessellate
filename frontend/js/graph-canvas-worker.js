// Tessellate: the graph canvas, the worker's side (graph-canvas.js and its siblings).
//
// Starting `graph-worker.js`, the messages that go to it, its ticks and its end, and
// the positions kept between visits.

(() => {
  const GC = window.GraphCanvasKit;
  const { GC_GLIDE_MAX_MS, GC_GLIDE_MIN_MS, GC_MAX_RADIUS, gcAimNodes, gcAutoFitDone, gcCurvedLinks, gcDrawHeld, gcGlideFinish, gcRequestDraw, gcSetAutoFitDone, gcStill, gcTab, gcTickDraw, gcTickSettles } = GC;

  // --- the worker ------------------------------------------------------------------

  function gcPost(message, s = gcTab) {
    if (s.worker) s.worker.postMessage(message);
  }

  function gcStop(s = gcTab) {
    gcPost({ type: "stop" }, s);
    //: Leaving the tab lets the Galaxy's or the Brain's graphics memory go (graph-3d.js); a redraw on the tab keeps it.
    if (s.solid) Promise.resolve().then(() => document.body.dataset.tab !== "graph" && s.solid?.leave());
  }

  //: What the worker's forces are tuned by, read fresh from the controls'
  //: stored values. Sent with every `init`, and again on its own when a switch
  //: the forces depend on changes without a rebuild (Curved links).
  function gcWorkerParams(s = gcTab) {
    return {
      gravity: prefs.number("graph-gravity", 50, { min: 0, max: 100 }),
      spread: prefs.number("graph-spread", 50, { min: 0, max: 100 }),
      linkForce: Number(prefs.get("graph-link-force", null) || 50),
      lengthByScore: prefs.get("graph-length-score", null) !== "0",
      //: The tab's map only: a local map of one note's neighbours is
      //: arranged by its links, and a ring of category places would pull
      //: three notes apart.
      groupBy: s.size === "full" && prefs.get("graph-group", null) !== "0",
      //: Unlinked notes take a seat on a ring round the cluster (the worker's
      //: `orbitForce`); a local map has none to seat.
      orbit: s.size === "full",
      //: The lines the worker keeps clear of dots are the lines drawn
      //: (`clearanceForce`, INBOX 693): curved or straight.
      curved: gcCurvedLinks(s),
      //: Tidy spacing (INBOX 1529): keep dots off the lines, off by default.
      tidy: prefs.get("graph-tidy", null) === "1",
      //: How the force layout arranges itself (INBOX 693, `#graph-shape`; the
      //: worker's `SHAPES`).
      shape: gcShape(s),
    };
  }

  //: The Shape control's value: the tab's own, remembered; a pane beside a
  //: note is always Organic, the shape a neighbourhood of a few notes reads in.
  const GC_SHAPES = ["organic", "clusters", "galaxy"];

  function gcShape(s = gcTab) {
    if (s.size !== "full") return "organic";
    if (window.graphPeople?.on) return graphPeople.grouped ? "clusters" : "organic";
    const saved = prefs.get("graph-shape", null);
    return GC_SHAPES.includes(saved) ? saved : "organic";
  }

  //: **Reshuffle layout** (INBOX 692, the owner: "can you add a resuffle
  //: button or feature to the graph to rearrange how the graph sits on the
  //: main force view??"). A new seed for the worker (`reshuffle` there: the
  //: categories dealt round in a new order, every unpinned note sent to a new
  //: start near its category's new place, drawn moving rather than jumping,
  //: then the layout settles from full heat), and the camera framed on the
  //: result the way a first open frames it: once as it cools, once at rest
  //: (the tick handler's two fits, `gcStartWorker`), because the person
  //: asked for a new picture and should see all of it. Only the force
  //: layout: a tree, radial or arc layout is computed, not settled, and has
  //: nothing to shuffle. Returns whether it did anything.
  function gcReshuffle(s = gcTab) {
    if (s.tree || !s.worker || !s.nodes.length) return false;
    s.layoutSeed = 1 + Math.floor(Math.random() * 0x7ffffffe);
    s.settledSig = null;
    s.userZoomed = false;
    s.fittedOnce = true;
    gcSetAutoFitDone(s, false);
    gcPost(
      {
        type: "reshuffle",
        seed: s.layoutSeed,
        animate: !gcStill(),
        still: gcStill(),
      },
      s
    );
    return true;
  }

  //: `viewSeed`, when the caller is restoring a saved view, is
  //: `{alpha, freezeIds}`: the alpha to hand the worker's `init` (0 to start at
  //: rest, the decision above) and which node ids to freeze right after init
  //: so they hold still while `alpha: 1` places the notes that have no saved
  //: spot. `null` (every other caller) is the unchanged "alpha 1, nothing
  //: frozen" behaviour.
  //: The heat an update starts from: the worker's `DRAG_ALPHA`.
  const GC_UPDATE_ALPHA = 0.3;

  //: **A few new notes on a settled map do not settle it again** (perf 1031 row
  //: 19, GR5: one note added to a 2,000-note map kept the layout running for
  //: 15.8 s, 46 long tasks, because a note with no place made the whole map "not
  //: placed" and so heated from 1). The notes already there are held where they
  //: stand (the saved view's own `freezeIds` and thaw), the new ones start beside
  //: their links (`gcSeedBesideNeighbours`) and relax from a low heat.
  const GC_MINIMAP_MS = 1200;

  const GC_ADD_ALPHA = 0.05;

  const GC_ADD_MAX = 8;

  //: From a map big enough to have a shape (it was 200: at 60 notes one new note moved the rest a median 111 px, L-graph-101).
  const GC_ADD_MIN_NOTES = 10;

  //: What the worker's forces depend on, apart from the notes themselves.
  function gcForcesKey(s) {
    return JSON.stringify([gcWorkerParams(s), s.layoutSeed || 0, document.documentElement.dataset.perf === "on"]);
  }

  //: The ids to hold when only a few notes are new, else null.
  function gcAdditionHolds(s, nodes, prior, viewPositions) {
    if (s.tree || viewPositions || prior.size < GC_ADD_MIN_NOTES || s.lastForces !== gcForcesKey(s)) return null;
    const added = nodes.filter((n) => !prior.has(n.id) || !Number.isFinite(prior.get(n.id).x));
    if (!added.length || added.length > GC_ADD_MAX || added.length >= nodes.length) return null;
    return nodes.filter((n) => prior.has(n.id) && n.fx == null).map((n) => n.id);
  }

  //: **A Force map is returned to, not rebuilt from what replaced it** (audit
  //: b3: Tree and back threw every note a median 423 units, and a note added
  //: while Tree showed left the columns in Force, saved, for good). Its spots
  //: are kept under the forces they were settled with while another layout or
  //: shape is drawn. Returns null on an ordinary render, else `{at}`: where to
  //: put the notes (null: lay out afresh, never from the other layout's spots).
  function gcForceReturn(s, prior) {
    const was = s.drawn;
    if (was?.kind === "force" && prior.size) {
      (s.kept ||= new Map()).set(s.lastForces, Object.fromEntries([...prior].filter(([, at]) => Number.isFinite(at.x) && Number.isFinite(at.y))));
    }
    if (s.layoutKind !== "force" || !was || (was.kind === "force" && was.shape === gcShape(s))) return null;
    return { at: s.kept?.get(gcForcesKey(s)) || gcCachedPositions(s) };
  }

  //: A tick that only says what a layout's glide is already heading for must not cut it short.
  function gcAtAim(s, positions, count) {
    for (let i = 0; i < count; i++) {
      const node = s.nodes[i];
      if (Math.abs((node._toX ?? node.x) - positions[i * 2]) > 1 || Math.abs((node._toY ?? node.y) - positions[i * 2 + 1]) > 1) return false;
    }
    return true;
  }

  //: **The layout worker is asked for before the map's data** (GR1 1101). A
  //: dedicated worker's script is loaded through tasks on this thread, so one
  //: started after the data waited behind the first frames: 2,000 notes at 4x
  //: CPU, 20 to 22 s from `new Worker` to the worker hearing `init` (22 ms on an
  //: idle page). Started while the data is on its way, it is there for the init.
  //: An error before `gcStartWorker` binds its handlers is kept, not lost.
  function gcSpawnWorker(s = gcTab) {
    if (s.worker) return;
    // Version-stamped for the same reason index.html's script tags are
    // (tests/test_asset_cache_busting.py): a desktop wrapper with its own
    // cache can otherwise go on running yesterday's worker forever, and a
    // stale worker is invisible, nothing logs, the map just behaves like the
    // build before last. The stamp is the worker file's own, from the map
    // the served page carries (`lazyAssetStamp`, app.js).
    //: The tab's map takes the worker its bundle's load started (`ensureModule`, L-general-87).
    const early = s === gcTab ? ensureModule.graphWorker : null;
    ensureModule.graphWorker = early ? null : ensureModule.graphWorker;
    s.worker = early || new Worker(`/js/graph-worker.js${lazyAssetStamp("/js/graph-worker.js")}`);
    if (early?.failed) s.workerFailed = true;
    s.worker.onerror = () => {
      s.workerFailed = true;
    };
  }

  function gcStartWorker(nodes, edges, world, s = gcTab, viewSeed = null) {
    if (!s.worker?.onmessage) {
      gcSpawnWorker(s);
      s.worker.onmessage = (event) => {
        const message = event.data || {};
        //: A message from a simulation that no longer matches what is on screen
        //: is dropped whole, buffer included: handing a stale buffer back would
        //: decrement an `inFlight` count that the newer `init` has already
        //: reset, and the worker allocates a replacement for nothing worse than
        //: one skipped frame's worth of pool.
        if (message.epoch !== s.epoch) return;
        if (message.type === "tick") {
          gcOnWorkerTick(s, message);
        } else if (message.type === "frame") {
          gcFrameIntro(s, message.positions, message.start);
        } else if (message.type === "end") {
          gcOnWorkerEnd(s);
        }
      };
      s.worker.onerror = () => {
        // A worker that will not start must not take the map with it: the nodes
        // already have positions (inherited, pinned or spiral), so the canvas
        // still draws a static graph.
        gcRequestDraw(s);
        GC.gcReveal(s);
      };
      if (s.workerFailed) s.worker.onerror();
    }
    //: **A map that was fitted is fitted again when a new layout of it rests**: the notes come to rest where
    //: the forces put them, up to 360 px from where they were, and the camera stayed (1,101 px down on 801).
    s.fitAgainAtEnd = s.size === "full" && gcAutoFitDone(s) && !s.userZoomed && graphAutoFitOn();
    s.fittedOnce = false;
    s.intro = false;
    s.ticksSeen = 0;
    s.fitTicks = -1;
    //: Hidden until the first fit (the owner, 2026-10-07: "the crazy starting
    //: zoom in on the graph before it fits"): the first frames drew at the
    //: default camera. Shown at that fit, or after 4 s whatever happens (a
    //: worker that fails reveals at once, `onerror`). It was 1.5 s, which a
    //: busy machine's first open (the worker script and d3 fetched, the
    //: layout warmed) overran, revealing the default camera.
    //: **Only a canvas that has shown nothing yet** (the owner, round 2:
    //: "I just change views or reset it and it just suddenly changes or
    //: disappears and reappears"). A new layout, a return to the tab, Refresh
    //: or a saved view starts from the map on screen and moves from there.
    const reframe = !gcAutoFitDone(s);
    if (reframe && s.canvas && !s.shown) {
      s.canvas.style.opacity = "0";
      setTimeout(() => GC.gcReveal(s), 4000);
    }
    const hidden = s.canvas?.style.opacity === "0";
    const init = gcWorkerInit(nodes, edges, world, s, viewSeed, reframe, hidden);
    //: **A layout that already settled is held, not settled again** (INBOX
    //: 424c/d). Every visit to the Graph tab refetched the map and restarted
    //: the simulation at full heat from the positions it had already come to
    //: rest in, so each visit paid a whole settle for a picture that ended up
    //: where it started: measured at 4x CPU on a 400-note, 1,200-link graph,
    //: about 7s of main-thread work in the eight seconds after arriving, and
    //: the map visibly shuffling the whole time. The signature is everything
    //: the worker's answer depends on apart from where the notes start (which
    //: notes, their pins and sizes, every line, the forces, the world); when
    //: it is the signature of the layout that last came to rest, and every
    //: note is starting from where that layout left it (`holdIfSettled`, from
    //: the render), the layout starts at rest, exactly the way a restored
    //: view does. Anything that changes an input changes the signature, and
    //: that render heats the layout as it always did.
    const sig = JSON.stringify([
      init.perf,
      //: Not the radius (audit G4): the Size rule only changes how big a dot is drawn, and
      //: a settled map stays where it is rather than re-laying out (12 s at 2,000 notes).
      //: The new radii still reach the worker in `init`, for the next drag or real change.
      init.nodes.map((n) => [n.id, n.fx, n.fy]),
      init.edges.map((e) => [e.source, e.target, e.kind, e.score, e.curated]),
      init.params,
      world,
    ]);
    if (init.alpha && viewSeed?.holdIfSettled && s.settledSig === sig) init.alpha = 0;
    //: **An update moves the map from where it is** (Brief 100 (a)): a filter,
    //: a hidden category or a deleted note, every note still there already
    //: placed and the forces unchanged, reheats as a drag does rather than
    //: from full heat, which shuffled the whole map for one note's change.
    const forces = gcForcesKey(s);
    if (init.alpha === 1 && viewSeed?.holdIfSettled && s.lastForces === forces) init.alpha = GC_UPDATE_ALPHA;
    s.lastForces = forces;
    s.layoutSig = sig;
    s.settledSig = null;
    gcPost(init, s);
    // Freeze the view's own notes *after* init, so the worker reads their
    // current (just-seeded) x/y as the position to hold, exactly the "freeze
    // holds where a note already is" contract `freeze` has for a drag.
    if (viewSeed && viewSeed.freezeIds && viewSeed.freezeIds.length) {
      gcPost({ type: "freeze", ids: viewSeed.freezeIds }, s);
      s._viewRestorePending = true;
    }
  }

  function gcOnWorkerTick(s, message) {
    s.ticksSeen = (s.ticksSeen || 0) + 1;
    s.alpha = message.alpha;
    s.ticks = message.ticks || 0;
    s.tickMs = message.tickMs || 0;
    s.layoutRunning = message.running !== false;
    const positions = message.positions;
    const count = Math.min(s.nodes.length, positions.length / 2);
    if (s.gliding && s.glideMs && gcAtAim(s, positions, count)) {
      s.worker.postMessage({ type: "recycle", buffer: positions.buffer }, [positions.buffer]);
      return;
    }
    //: **Drawn between ticks, not at them** (INBOX 586, "the graph is a
    //: little jittery when nodes move around or adjust position"). The
    //: worker steps on its own timer (16 ms, or as long as a tick took on
    //: a big map) and the canvas paints on the display's: the two beat,
    //: so a note moved two steps in one frame, none in the next, one in
    //: the one after. Each tick is now kept with the one before it, and a
    //: frame draws the point between them that its time says
    //: (`gcGlideStep`): the motion one tick interval late, at an even
    //: speed across the frames in between.
    //: How long a glide lasts is the interval ticks have been arriving
    //: at, smoothed (a timer's few milliseconds of jitter would otherwise
    //: make every glide a different speed), and a gap after the layout was
    //: at rest is not an interval at all.
    const now = performance.now();
    const gap = s.lastTickAt && now - s.lastTickAt < GC_GLIDE_MAX_MS * 2 ? now - s.lastTickAt : null;
    s.lastTickAt = now;
    if (gap !== null) {
      const smoothed = s.tickGap ? s.tickGap * 0.8 + gap * 0.2 : gap;
      s.tickGap = Math.min(GC_GLIDE_MAX_MS, Math.max(GC_GLIDE_MIN_MS, smoothed));
    }
    const drift = gcAimNodes(s, positions, count);
    s.glideFrom = now;
    s.glideMs = 0;
    s.gliding = true;
    if (gcTickSettles(s)) gcGlideFinish(s);
    // The positions moved, so the hit-test index is stale. Marked here
    // rather than at the end of every draw: a settled map redraws on
    // hover without anything having moved, and rebuilding a 2,000-point
    // quadtree per pointermove for nothing is a millisecond a frame.
    s.quadtreeDirty = true;
    gcTickDraw(s, now, drift);
    gcFitOnTick(s, message);
    // Hand the buffer back so the worker can reuse it (see its `pool`).
    s.worker.postMessage({ type: "recycle", buffer: positions.buffer }, [positions.buffer]);
    //: By the clock, not by the tick count: a tick is 16 ms on a small map
    //: and 80 on a big one, so one paint in eight was eight a second on one
    //: and one a second on the other, each rewriting up to 700 dots and 700
    //: lines. The map at rest paints it again (`end`).
    if (s.size === "full" && now - (s.minimapAt || 0) >= GC_MINIMAP_MS) {
      s.minimapAt = now;
      graphMinimapQueuePaint();
    }
  }

  function gcFitOnTick(s, message) {
    // **Framed twice: once straight away, once when it settles.**
    //
    // The SVG renderer framed the map exactly once, when the simulation
    // cooled below alpha 0.08, about 110 ticks. Measured on the 2,000-note
    // fixture in this sandbox, a tick costs ~80 ms, so that is nine seconds
    // of watching a graph whose notes are mostly outside the frame at
    // zoom 1, with no way to know that is what you are looking at. The
    // first tick is framed immediately instead, so the map is *visible*
    // from the first moment, and the settle re-frames it once the layout
    // has actually decided its shape.
    //
    // The second fit is skipped if the user has zoomed or panned in the
    // meantime: recentring the camera out from under someone who has
    // deliberately gone to look at something is the reported bug
    // `graphAutoFitDone` exists for, and an early fit must not reintroduce
    // it by making the late fit unconditional.
    //: The warm-up's playback (`frame`, below) is framed already: the
    //: fits wait for the live layout, which starts where it ends.
    if (!message.intro) s.intro = false;
    if (!gcAutoFitDone(s) && s.nodes.length && !s.intro && !s.tree) {
      if (!s.fittedOnce) {
        s.fittedOnce = true;
        //: Instant (INBOX 738): a glide from the default camera is the
        //: zoomed-in first frames the hiding exists to keep off screen.
        //: And framed on where this tick put the notes, not where the
        //: glide has them: `x`/`y` are still the starting spiral until
        //: the next paint, which is what the first fit used to frame
        //: (k 2.5, the clamp, on 60 notes).
        gcGlideFinish(s);
        fitGraphToView(s.svg, s.zoom, s.nodes, s.dims.w, s.dims.h, true);
        s.fitTicks = s.ticksSeen;
        GC.gcRevealAfterBalance(s);
      } else if (message.alpha < 0.08) {
        gcSetAutoFitDone(s, true);
        if (!s.userZoomed) {
          fitGraphToView(s.svg, s.zoom, s.nodes, s.dims.w, s.dims.h);
          //: The layout keeps drifting between alpha 0.08 and rest, so
          //: this frame could end lopsided: a wide empty band along one
          //: edge (owner, 0.3.31: "the graph auto size leaves quite a bit
          //: of a gap at the bottom"). One more fit at "end", below.
          s.fitAgainAtEnd = true;
        }
      }
    }
  }

  //: The settle's fit. **A costly map is framed by its balance alone** (L-graph-82): the 500 ms glide and
  //: then the balance's own move were two cameras, each a reseat, a fade and a full redraw of 320 to 420 ms
  //: at 4x CPU on 2,000 notes; `gcBalanceFit` frames the dots and their names in one move. So is a map balanced once
  //: already: framed again from the names' last reach, it moved and was then moved back (2026-12-26).
  function gcFitAtEnd(s) {
    if (s.tree) return; // a tree-kind layout frames itself (`frameTree`); a force run that outlived the switch must not refit it (L-graph-94)
    if (s.size === "full" && (GC.gcTickSnaps(s) || s.fitOver?.kind === s.layoutKind)) {
      s.fitCheck = 1;
      gcRequestDraw(s);
    } else fitGraphToView(s.svg, s.zoom, s.nodes, s.dims.w, s.dims.h);
  }

  function gcOnWorkerEnd(s) {
    s.layoutRunning = false;
    //: At rest is where the last tick said: the glide is finished here,
    //: not by the next paint, so the fit below frames the final shape.
    gcGlideFinish(s);
    gcDrawHeld(s);
    //: What just came to rest, so the next render of exactly these
    //: inputs can hold it instead of settling it again (`gcStartWorker`).
    s.settledSig = s.layoutSig;
    gcSavePositions(s);
    //: Links drawn as hairlines while moving (`gcSetStroke`) are true at rest.
    if (s.hairDrawn) gcRequestDraw(s);
    if (s.size === "full") graphMinimapQueuePaint();
    GC.gcZoomFloor(s);
    if (!gcAutoFitDone(s) && s.nodes.length) {
      gcSetAutoFitDone(s, true);
      //: Nothing moved since the first fit (the settled map as the one
      //: frame, less motion): framing it again from the guess undid its
      //: balance, a hop just after the cut-in.
      if (s.ticksSeen !== s.fitTicks) gcFitAtEnd(s);
    } else if (s.fitAgainAtEnd && !s.userZoomed && s.nodes.length) {
      gcFitAtEnd(s);
    }
    s.fitAgainAtEnd = false;
    if (!s.revealAfterFit) GC.gcReveal(s);
    // GRAPH_PLAN Phase 5: the settle a restored view's unplaced notes
    // forced is over, so the notes it held still (`viewSeed.freezeIds`,
    // below) are released the same way a drag's freeze is: `thaw`, no
    // alpha change, so releasing them does not itself start another
    // settle.
    if (s._viewRestorePending) {
      s._viewRestorePending = false;
      gcPost({ type: "thaw" }, s);
    }
  }

  function gcWorkerInit(nodes, edges, world, s, viewSeed, reframe, hidden) {
    //: **A saved view's notes are held from the first step** (claim #238): the
    //: `freeze` below arrived after `init`, and an init that warmed (a view
    //: re-picks its layout, which clears the fit, so `reframe`) stepped every
    //: note 450ms before the hold landed: 726px off the saved spots once a
    //: note had been added since. Held in the init itself now, with no warm-up
    //: and no intro for a restore.
    const held = new Set(viewSeed?.freezeIds || []);
    const restoring = Boolean(viewSeed?.restore || viewSeed?.addition);
    const init = {
      type: "init",
      epoch: s.epoch,
      // Performance mode (settings.js): the physics yields twice as long
      // between ticks, half the CPU for a layout that converges a little later.
      perf: document.documentElement.dataset.perf === "on",
      still: gcStill(),
      nodes: nodes.map((n) => ({
        id: n.id,
        x: n.x,
        y: n.y,
        fx: n.fx == null ? null : n.fx,
        fy: n.fy == null ? null : n.fy,
        held: held.has(n.id),
        r: n.r,
        group: n.category || "",
      })),
      edges: edges.map((e) => ({
        source: e.source.id != null ? e.source.id : e.source,
        target: e.target.id != null ? e.target.id : e.target,
        kind: e.kind,
        //: A link somebody gave a reason for sits a little closer (the worker's
        //: `KIND_LENGTH`).
        curated: e.kind === "link" && Boolean(e.reason),
        //: A similarity line's score or a deduced link's confidence, for
        //: Length by similarity. The worker was never sent it, so that switch
        //: changed nothing on this renderer (INBOX 412, measured).
        score: typeof e.score === "number" ? e.score : typeof e.reason_confidence === "number" ? e.reason_confidence : null,
      })),
      params: gcWorkerParams(s),
      //: The arrangement a Reshuffle dealt (`gcReshuffle`), kept by every
      //: re-render after it; 0 is the default map. Not in the hold signature
      //: below: a reshuffle is already the settled layout it describes.
      seed: s.layoutSeed || 0,
      world,
      // GRAPH_PLAN Phase 5, "positions on a saved view": 0 starts the layout
      // at rest instead of relaxing it (see the decision on `viewSeed` above),
      // 1 is every other caller's unchanged behaviour.
      alpha: viewSeed ? viewSeed.alpha : 1,
      //: Step the layout out of its starting spiral before the first post
      //: (the worker's `WARM_MS`) whenever the map is framed again, so the
      //: frame is set on where it ends.
      warm: reframe && !restoring && !(viewSeed && viewSeed.alpha === 0),
      //: And then play those steps back, framed on where they end (the
      //: worker's `INTRO_HOLD`), unless the reader asked for less motion: they
      //: get the settled map at once, as before.
      intro: !gcStill() && !restoring,
      //: Behind the first fade the playback starts near the settled map
      //: (the worker's `BLOOM`); on a map already showing, from where its
      //: notes stand.
      bloom: hidden,
    };
    return init;
  }

  //: **The camera is framed on where the warm-up ends, before it is played**
  //: (the worker's `intro`, INBOX 775): the notes then move into a frame that
  //: already holds them, rather than the frame chasing the notes (INBOX 738's
  //: zoomed-in start). Instant, and the map is shown here.
  //: **The map opens where it was left** (Brief 100 (a); INBOX 864, and the
  //: owner 2026-10-11: "there is still no smooth transition loading up the app
  //: nd viewing the graph, it kinda just appears"). Measured before
  //: (`load.js`, 200 notes, the app loading onto Graph): the canvas waited
  //: hidden, came in at 0.8 opacity in one frame, and the spiral then spread
  //: from 241 to 630 px wide in four frames. The settled positions are kept in
  //: this browser, for the layout and the forces they were settled under, and
  //: a page's first draw starts from them the way a saved view does
  //: (`graphApplyView`): every note they know holds, a note they do not is
  //: placed by the settle with the rest held, and the first fit frames the
  //: picture the reader last saw. A per-viewer convenience only: an empty,
  //: stale or blocked store gives the warm-up as before.
  const GC_POS_KEY = "graphPositions";

  const GC_POS_MAX = 5000;

  function gcPositionsSig(s) {
    return JSON.stringify([s.layoutSeed || 0, gcWorkerParams(s)]);
  }

  function gcSavePositions(s) {
    if (s.size !== "full" || s.tree || graphFocusModeId || !s.nodes.length || s.nodes.length > GC_POS_MAX) return;
    const at = {};
    for (const node of s.nodes) {
      if (Number.isFinite(node.x) && Number.isFinite(node.y)) at[node.id] = [Math.round(node.x), Math.round(node.y)];
    }
    try {
      prefs.set(GC_POS_KEY, JSON.stringify({ sig: gcPositionsSig(s), at }));
    } catch (e) {
      // A full or blocked store costs only the next open's head start.
    }
  }

  function gcCachedPositions(s) {
    if (s.size !== "full" || graphFocusModeId) return null;
    try {
      const kept = prefs.json(GC_POS_KEY, null);
      if (!kept || kept.sig !== gcPositionsSig(s) || !kept.at) return null;
      const out = {};
      for (const [id, xy] of Object.entries(kept.at)) {
        if (Array.isArray(xy) && Number.isFinite(xy[0]) && Number.isFinite(xy[1])) out[id] = { x: xy[0], y: xy[1] };
      }
      return out;
    } catch (e) {
      return null;
    }
  }

  function gcFrameIntro(s, positions, start) {
    if (gcAutoFitDone(s) || !s.nodes.length || positions.length < s.nodes.length * 2) return;
    s.fittedOnce = true;
    s.intro = true;
    //: The playback's first frame is where the notes are drawn from the
    //: reveal on: a glide from where the canvas last had them (the starting
    //: spiral, behind the fade) was a 327 px jump in its first frame.
    if (start && start.length >= s.nodes.length * 2) {
      s.nodes.forEach((node, i) => {
        if (node === s.dragNode) return;
        node.x = start[i * 2];
        node.y = start[i * 2 + 1];
        node._toX = undefined;
        node._toY = undefined;
      });
      s.gliding = false;
      s.glideMs = 0;
      s.quadtreeDirty = true;
      gcRequestDraw(s);
    }
    const target = s.nodes.map((node, i) => ({ x: positions[i * 2], y: positions[i * 2 + 1], r: node.r }));
    //: Instant behind the fade of a first open; on a map already showing, the
    //: camera eases to the new frame while the notes move.
    fitGraphToView(s.svg, s.zoom, target, s.dims.w, s.dims.h, s.canvas?.style.opacity === "0");
    GC.gcReveal(s);
  }

  //: The world the simulation solves in, a square whose side grows with
  //: sqrt(count). Carried over from the SVG renderer along with the reason it is
  //: square and count-based rather than a multiple of the frame: a graph box is
  //: wide and short, so multiplying the frame gave a few hundred pixels of
  //: vertical room and the layout settled against the walls into a lattice,
  //: reported as "the graph nodes are like locked into a box".
  function gcWorldFor(count, width, height, chrome = 0) {
    const perNode = 2 * (GC_MAX_RADIUS + 28);
    // 1.25, not 1.6. The world is the wall a reheated layout cannot push past,
    // and it was sized for a simulation whose span grew like sqrt(count) with
    // nothing holding it in; the worker now scales its repulsion and its centre
    // force by the note count (`densityScale`/`centreScale` in graph-worker.js),
    // so the natural spread is a good deal smaller than the room this used to
    // reserve and the gap between the two was somewhere a node could wander to
    // and be lost.
    //: **Where it bites, measured rather than asserted**
    //: (`scratchpad/ui-sweeps/graphtouch.js`, which reads this function at three
    //: counts and two widths). This line used to say "measured at 35 and 300
    //: notes this changes nothing at all: both are under the viewport floor
    //: below", and the floor is not one number: it is 2531 on a 1440 desktop map
    //: and 1168 on a 390 phone. At 35 notes the floor decides at both widths
    //: (680 here against 2531 and 1168), so the change really is neutral there.
    //: At 300 it decides only on the desktop: the count term is 1992, under the
    //: desktop floor and over the phone's, so on a phone this constant shrank
    //: the world from 2550 to 1992, by 22%, which is the direction it was
    //: changed for and a smaller screen is where a lost node is hardest to find.
    //: Above about five hundred notes it decides at every width.
    const roomy = Math.sqrt(Math.max(count, 1)) * perNode * 1.25;
    const side = Math.max(roomy, width * 1.8, height * 1.8);
    return {
      left: (width - side) / 2,
      top: (height - side) / 2,
      right: (width - side) / 2 + side,
      bottom: (height - side) / 2 + side,
      //: The map's shape, for the worker's centring pull (`tuning`): a portrait
      //: map gets a portrait layout (INBOX 430).
      aspect: width > 0 && height > 0 ? height / width : 1,
      //: The shape the settled map is drawn out to (`frameStretch`): the canvas less the dock above and the key below.
      //: A constant, not the boxes read: what is open must not change the layout or restart it.
      frame: width > 0 && height > 0 ? Math.max(height * 0.6, height - chrome) / width : 0,
    };
  }

  Object.assign(GC, { GC_ADD_ALPHA, gcAdditionHolds, gcCachedPositions, gcForceReturn, gcPost, gcReshuffle, gcShape, gcSpawnWorker, gcStartWorker, gcStop, gcWorkerParams, gcWorldFor });
  Object.assign(window, { gcPost, gcReshuffle, gcStop, gcWorkerParams });
})();
