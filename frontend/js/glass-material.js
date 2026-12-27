// glass-material.js: which of the four kinds of glass is showing (`data-glass-kind`, css/glass-material-lazy.css).
// Lazy: it comes with the bars while glass is on, and with Settings for its ready-made glasses.

//: Thick is the glass the app starts with. A kind is an opacity and a blur, the two dials Settings has always kept, so nothing new is stored and a person's own
//: values stand: the material follows the kind their dials are nearest to. `ground` is the background strength a
//: ready-made glass asks for (`glassLookSet`, settings-controls-appearance.js).
appearancePref.glasses = {
  thick: { "glass-opacity": APPEARANCE_DEFAULTS["glass-opacity"], "glass-blur": APPEARANCE_DEFAULTS["glass-blur"] },
  frosted: { "glass-opacity": "70", "glass-blur": "24", ground: 40 },
  light: { "glass-opacity": "35", "glass-blur": "8", ground: 60 },
  clear: { "glass-opacity": "5", "glass-blur": "0", ground: 100 },
};

{
  //: `opacity` 0 to 100 and `blur` in px, as the dials give them. Each dial counts against its own range (100 and 30).
  const kindOf = (opacity, blur) => {
    const far = (look) => Math.hypot((opacity - look["glass-opacity"]) / 100, (blur - look["glass-blur"]) / 30);
    return Object.keys(appearancePref.glasses).reduce((a, b) => (far(appearancePref.glasses[b]) < far(appearancePref.glasses[a]) ? b : a));
  };
  const root = document.documentElement;
  const read = () => {
    const opacity = Number(root.style.getPropertyValue("--glass-opacity") || 1) * 100;
    const kind = kindOf(opacity, parseFloat(root.style.getPropertyValue("--glass-blur") || "14"));
    if (root.dataset.glassKind !== kind) root.dataset.glassKind = kind;
  };
  //: `applyAppearance` and a dragged slider both write the root's style; only that is watched.
  new MutationObserver(read).observe(root, { attributes: true, attributeFilter: ["style"] });
  read();
}
