//: A flood of output is thinned where it is made (audit b3): 200,000 messages kept the app's tab busy for 19 seconds, and
//: an endless print loop starved the timer that stops a run. Each fifth of a second the first `keep` lines go straight up,
//: then only the newest `keep` are held, and `skip` says how many fell between, so the panel's count stays true.
//: Every other message, an uncaught error among them, sends the held lines first.
function mmLimit(send) {
  var keep = 250;
  var clock = Date.now;
  var later = setTimeout.bind(self), never = clearTimeout.bind(self);
  var start = 0, sent = 0, held = [], at = 0, cut = 0, timer = 0;
  function flush() {
    if (timer) never(timer);
    var rows = held, from = at, lost = cut;
    held = []; at = cut = sent = start = timer = 0;
    if (lost) send({ t: "skip", n: lost });
    for (var i = 0; i < rows.length; i++) send(rows[(from + i) % rows.length]);
  }
  function post(m) {
    if (m.t !== "log" || m.uncaught) { flush(); send(m); return; }
    var now = clock();
    if (now - start > 200) { flush(); start = now; }
    if (sent < keep) { sent += 1; send(m); return; }
    if (held.length < keep) held.push(m);
    else { held[at] = m; at = (at + 1) % keep; cut += 1; }
    if (!timer) timer = later(flush, 200);
  }
  post.flush = flush;
  return post;
}
