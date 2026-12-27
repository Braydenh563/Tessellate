// things-in-find.js: what a page says beside a search's count. The Library and the Timeline both load it.
// Classic script, wrapped; hangs off `thingKind` (things.js), whose names it uses.

(() => {
  //: **A page counts its own kinds and says where the rest is** (L-general-10653): "5 reminders in Find", or "9 more in
  //: Find" with the kinds in its title. `elsewhere` is the route's `{kind: how many}`; `more` is how many Find has beyond
  //: the page when that is more than the kinds alone (the Timeline's other days). Null when Find has nothing further.
  const inFind = (words, elsewhere = {}, more = 0) => {
    const kinds = Object.entries(elsewhere || {}).filter(([kind, n]) => n && thingKind(kind)).sort((a, b) => b[1] - a[1]);
    const named = kinds.reduce((sum, [, n]) => sum + n, 0);
    const count = Math.max(named, more);
    if (!words || !count) return null;
    const say = ([kind, n]) => nounCount(n, thingKind(kind).one, thingKind(kind).many);
    const only = kinds.length === 1 && count === named;
    const rest = count > named ? [`${(count - named).toLocaleString()} from other days or hidden kinds`] : [];
    const button = document.createElement("button");
    button.type = "button";
    button.className = "ghost small things-in-find";
    setLabel(button, `ph:magnifying-glass ${only ? say(kinds[0]) : `${count.toLocaleString()} more`} in Find`);
    button.title = only ? "Search everything for these words" : [...kinds.map(say), ...rest].join(", ");
    //: "5 reminders in Find" opens on the reminders: on every kind, the five were behind 158 other things.
    button.addEventListener("click", () => openFinder(words, { kind: only ? kinds[0][0] : "" }));
    return button;
  };

  const says = (text) => Object.assign(document.createElement("span"), { className: "muted search-says", textContent: text });

  //: The row's own part: how a slip was read, in Find's words, then what else Find has. `body` is the route's answer; a
  //: search that got none passes `{ retry }`, and says so: a count beside it read as the answer.
  thingKind.beside = (words, body, more = 0) => {
    if (!words || !body) return [];
    if (body.retry) return [says("The search did not finish"), smallButton("ph:arrow-clockwise Try again", "Search again", body.retry)];
    return [...(body.notices || []).map(says), body.corrected ? says(`Showing results for “${body.corrected}”`) : null, inFind(words, body.elsewhere, more)].filter(Boolean);
  };
})();
