// screensaver-tilings.js: six ways to cover a floor (L-general-4650), for the courtyard and the plaster. `tiling(k, p)`
// gives how far `p` is from the edge of its tile, which of up to four colours the tile has, and a number of its own.
window.screensaverTilings = `
float hash(vec2 p){ return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5453); }
vec3 hexes(vec2 p, bool cubes){ vec2 s = vec2(1.0, 1.7320508); vec2 a = mod(p, s) - s * 0.5, b = mod(p - s * 0.5, s) - s * 0.5;
  vec2 g = dot(a, a) < dot(b, b) ? a : b; vec2 id = p - g; vec2 n = abs(g);
  float d = 0.5 - max(dot(n, vec2(0.5, 0.8660254)), n.x); float r = floor(id.y / 0.8660254 + 0.5); float q = floor(id.x - r * 0.5 + 0.5);
  if (!cubes) return vec3(d, mod(q - r, 3.0), hash(vec2(q, r)));
  float t = mod(atan(g.y, g.x) - 1.5707963, 6.2831853) / 2.0943951; float k = floor(t);
  for (int i = 0; i < 3; i++) { float w = 1.5707963 + float(i) * 2.0943951; vec2 e = vec2(cos(w), sin(w)); if (dot(g, e) > 0.0) d = min(d, abs(g.x * e.y - g.y * e.x)); }
  return vec3(d, k, hash(vec2(q, r) + k * 7.0)); }
vec3 tiling(int k, vec2 p){ vec2 c = floor(p), f = fract(p) - 0.5, a = abs(f); float odd = mod(c.x + c.y, 2.0);
  if (k == 0) return vec3(0.5 - max(a.x, a.y), odd, hash(c));
  if (k == 1) { float cut = a.x + a.y - 0.71; if (cut < 0.0) return vec3(min(-cut * 0.7071, 0.5 - max(a.x, a.y)), odd * 2.0, hash(c)); return vec3(cut * 0.7071, 1.0, hash(floor(p + 0.5) + 9.0)); }
  if (k == 2) return hexes(p * 1.1, false) * vec3(0.9, 1.0, 1.0);
  if (k == 3) { float s = min(max(a.x, a.y), (a.x + a.y) * 0.7071) - 0.345; if (s < 0.0) { float core = 0.17 - length(f); return core > 0.0 ? vec3(core, 3.0, hash(c)) : vec3(min(-s, -core), 2.0, hash(c)); } return vec3(s, a.x > a.y ? 0.0 : 1.0, hash(floor(p + 0.5))); }
  if (k == 4) return hexes(p * 0.95, true);
  float along = (odd > 0.5 ? f.x : f.y) + 0.5; float s = fract(along * 3.0); return vec3(min(min(s, 1.0 - s) / 3.0, 0.5 - max(a.x, a.y)), mod(floor(along * 3.0) + odd, 3.0), hash(c + floor(along * 3.0) * 3.1)); }
`;
