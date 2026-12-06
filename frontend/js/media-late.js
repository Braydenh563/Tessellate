// media-late.js: functions of media.js that only lazy files call (L-general-153: boot bytes in functions nothing runs before a gesture).
// Moved out for the boot gzip budget; listed first in every bundle (lazy-entries.js, app.js) that carries one of their callers.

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
