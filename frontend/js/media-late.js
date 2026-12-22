// media-late.js: functions of media.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

(() => {
  //: **The microphone as chosen** (UI_MODERNISATION V2, INBOX 828: "noise
  //: supression, voice enhancement, audio input devices ... need to be
  //: managable"): the device and the browser's own three cleanups, kept on
  //: this computer, asked for by every recorder (dictation, a voice note, a
  //: meeting, live captions). `ideal`, not `exact`: a microphone unplugged
  //: since falls back to the default rather than refusing to record.
  function micAudioConstraints() {
    const device = prefs.get("micDevice", "");
    return {
      ...(device ? { deviceId: { ideal: device } } : {}),
      noiseSuppression: prefs.bool("micNoise", true),
      echoCancellation: prefs.bool("micEcho", true),
      autoGainControl: prefs.bool("micGain", true),
    };
  }

  // Live mic-level ring on a recording button, driven off the same MediaStream
  // the recorder already opened, no extra permission, no extra stream.
  // Returns a stop() that tears down the AudioContext; callers must invoke it
  // before the stream's tracks are stopped.
  // A small scrolling bar meter, Voice-Memos-style: five bars, oldest sample on
  // the left, newest on the right, each redrawn from the analyser at ~15fps, 
  // full 60fps would reshuffle the bars faster than a glance can read as a
  // wave. The plain ring this replaced was a single number's worth of signal
  // and, worse, was drawn in --warn-soft: a token pre-mixed pale enough that on
  // a near-white modal card it was measured, by screenshot, as functionally
  // invisible: that's what "no animation" on the meeting recorder turned out
  // to be. --recording-ring (a solid --warn mixed at capture time, defined
  // alongside button.recording below) replaced it there and is reused here.
  const MIC_BAR_COUNT = 5;
  const MIC_BAR_SAMPLE_EVERY = 4; // frames between bar updates, ~15fps at 60fps rAF
  // getByteFrequencyData's 128 bins (at fftSize=256) span the full 0-22kHz
  // range, but speech energy sits almost entirely under ~5.5kHz. Averaging
  // every bin, the previous behaviour, mixed a real voice signal with ~100
  // near-silent high-frequency bins and diluted it to a fraction of what a
  // human ear perceives as "there's sound". Restricting the average to the
  // low bins reflects what's actually in a voice.
  const MIC_BAR_SPEECH_BIN_FRACTION = 0.25;
  // Reported live as "the bars don't show even at minimum sound pick-up":
  // at a 0.12 floor, a 14px bar renders under 2px tall, not subtle, just
  // below what's visible. 0.12 was chosen to read as "listening, not
  // frozen" (see below) but never accounted for how few pixels that scale
  // actually leaves. Raised so the resting state itself is visible.
  const MIC_BAR_MIN_SCALE = 0.3;

  function startMicLevelMeter(stream, button) {
    let ctx;
    try {
      ctx = new (window.AudioContext || window.webkitAudioContext)();
    } catch {
      return () => {}; // no Web Audio support, recording still works, just no meter
    }
    const source = ctx.createMediaStreamSource(stream);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 256;
    source.connect(analyser);
    const data = new Uint8Array(analyser.frequencyBinCount);
    const speechBinCount = Math.round(data.length * MIC_BAR_SPEECH_BIN_FRACTION);
    button.classList.add("live-level");

    const bars = document.createElement("span");
    bars.className = "mic-bars";
    bars.setAttribute("aria-hidden", "true");
    const barEls = Array.from({ length: MIC_BAR_COUNT }, () => {
      const bar = document.createElement("span");
      bar.className = "mic-bar";
      bars.appendChild(bar);
      return bar;
    });
    button.appendChild(bars);
    const history = new Array(MIC_BAR_COUNT).fill(0);

    let tickCount = 0;
    let frame = null;
    let stopped = false;

    function startLoop() {
      if (stopped) return;
      frame = requestAnimationFrame(function tick() {
        if (stopped) return;
        analyser.getByteFrequencyData(data);
        let sum = 0;
        for (let i = 0; i < speechBinCount; i++) sum += data[i];
        const avg = sum / speechBinCount;
        if (tickCount % MIC_BAR_SAMPLE_EVERY === 0) {
          // sqrt, not linear: ordinary speaking volume sits low in the raw
          // 0-255 range, and a linear map leaves it barely above the resting
          // floor. The square root curve lifts quiet-to-moderate signal
          // (where a voice actually lives) without letting loud input clip.
          history.push(Math.sqrt(avg / 255));
          history.shift();
          history.forEach((level, i) => {
            // A silent bar never fully flattens, Voice Memos' own resting bars
            // read as "listening", a flat line reads as "frozen".
            barEls[i].style.setProperty("--bar-scale", Math.max(level, MIC_BAR_MIN_SCALE).toFixed(3));
          });
        }
        tickCount++;
        frame = requestAnimationFrame(tick);
      });
    }

    // Some browsers (including Chrome on Windows) create AudioContext suspended
    // even inside a click handler. The analyser returns all-zero until the
    // context is actually running. Wait for resume() to resolve rather than
    // firing the loop immediately and reading silence on the first N frames.
    // A small additional delay lets the OS audio stack fully open the device.
    ctx.resume().then(() => {
      setTimeout(startLoop, 150);
    }).catch(() => {
      // resume() failed: start anyway; if it's really suspended the bars just
      // stay at their floor scale, which is still visible and shows the button
      // is in recording state.
      setTimeout(startLoop, 150);
    });

    return () => {
      stopped = true;
      if (frame !== null) cancelAnimationFrame(frame);
      button.classList.remove("live-level");
      bars.remove();
      source.disconnect();
      ctx.close().catch(() => {});
    };
  }

  Object.assign(window, { micAudioConstraints, startMicLevelMeter });
})();
