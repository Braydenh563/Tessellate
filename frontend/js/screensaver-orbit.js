// screensaver-orbit.js: Above the Earth (the owner, 2026-12-26: "designs, styles, views, optimisations, fluidity, accuracy,
// more depth"). A station's round window, and the Earth going by under it. The day lies where it lies now: the sun and the
// moon are worked out for this minute, and the land, the sea's shelves and the towns are Natural Earth's
// (vendor/natural-earth). The globe, its air and the window are one pass of one shader; the clouds are made once.
// The Earth's own axes: x out of the equator at Greenwich, y at 90 degrees east, z out of the north pole; its radius is 1.
(() => {
  const P = screensaverPaint;
  const { TAU, clamp, ease } = P;
  const L = P.life;
  const DAY = 86400000;
  const rad = (deg) => deg * Math.PI / 180;

  // --- where the sun and the moon stand (the Astronomical Almanac's short series: a hundredth of a degree, a third of one) ---
  //: The point of the Earth a body is straight over, from its place along the ecliptic and off it.
  function under(along, off, days) {
    const lean = rad(23.439 - 0.0000004 * days);
    const [x, y, z] = [Math.cos(off) * Math.cos(along), Math.cos(off) * Math.sin(along), Math.sin(off)];
    const [east, north] = [y * Math.cos(lean) - z * Math.sin(lean), y * Math.sin(lean) + z * Math.cos(lean)];
    const turned = starTurn(days);
    return { lat: Math.asin(north), lon: Math.atan2(Math.sin(Math.atan2(east, x) - turned), Math.cos(Math.atan2(east, x) - turned)), along };
  }
  //: How far the Earth has turned under the stars.
  const starTurn = (days) => ((18.697374558 + 24.06570982441908 * days) % 24) / 24 * TAU;
  const daysAt = (ms) => ms / DAY - 10957.5;
  function sunAt(ms) {
    const n = daysAt(ms);
    const g = rad(357.528 + 0.9856003 * n);
    return under(rad(280.46 + 0.9856474 * n + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)), 0, n);
  }
  function moonAt(ms) {
    const n = daysAt(ms);
    const T = n / 36525;
    const s = (at, by) => Math.sin(rad(at + by * T));
    const along = 218.32 + 481267.881 * T + 6.29 * s(135, 477198.87) - 1.27 * s(259.3, -413335.36) + 0.66 * s(235.7, 890534.22) + 0.21 *
      s(269.9, 954397.74) - 0.19 * s(357.5, 35999.05) - 0.11 * s(186.5, 966404.03);
    const off = 5.13 * s(93.3, 483202.02) + 0.28 * s(228.2, 960400.89) - 0.28 * s(318.3, 6003.15) - 0.17 * s(217.6, -407332.21);
    const at = under(rad(along), rad(off), n);
    //: Its age as a share of its month, 0 new and 0.5 full: how far it is ahead of the sun.
    at.age = ((((at.along - sunAt(ms).along) / TAU) % 1) + 1) % 1;
    return at;
  }
  //: Into `out`: the way from the middle of the Earth to that place.
  function toward(lat, lon, out) {
    out[0] = Math.cos(lat) * Math.cos(lon);
    out[1] = Math.cos(lat) * Math.sin(lon);
    out[2] = Math.sin(lat);
    return out;
  }
  P.orbitSums = { sunAt, moonAt, starTurn: (ms) => starTurn(daysAt(ms)) };

  // --- the clouds, made once: a whole Earth of them ---
  //: Red is the cloud that throws a shadow, green the thin high kind. A storm is noise turned round its middle, the way
  //: the wind goes round one in its half of the world; few clouds over the dry belts, many over the equator and the far south.
  const CLOUDS_FS = `in vec2 uv; out vec4 o; uniform float seed;
float h(vec3 p){ p = fract(p * vec3(0.1031, 0.103, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
float n3(vec3 p){ vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
return mix(mix(mix(h(i), h(i + vec3(1,0,0)), f.x), mix(h(i + vec3(0,1,0)), h(i + vec3(1,1,0)), f.x), f.y),
    mix(mix(h(i + vec3(0,0,1)), h(i + vec3(1,0,1)), f.x), mix(h(i + vec3(0,1,1)), h(i + vec3(1,1,1)), f.x), f.y), f.z); }
float fbm(vec3 p, int n){ float s = 0.0, a = 0.5, all = 0.0; for (int i = 0; i < n; i++) { s += a * n3(p); all += a; a *= 0.56; p = p * 2.07 + 7.3;
} return s / all; }
void main(){
  float lon = (uv.x - 0.5) * 6.2831853, lat = (0.5 - uv.y) * 3.14159265; vec3 p = vec3(cos(lat) * cos(lon), cos(lat) * sin(lon), sin(lat));
  vec3 q = p; float storm = 0.0;
  for (int i = 0; i < 16; i++) { float k = float(i) + seed; float side = i % 2 == 0 ? 1.0 : -1.0;
  float la = side * (i < 12 ? 0.62 + 0.42 * h(vec3(k, 1.0, 2.0)) : 0.22 + 0.14 * h(vec3(k, 1.0, 2.0))), lo = 6.2831853 * h(vec3(k, 3.0, 5.0));
  vec3 c = vec3(cos(la) * cos(lo), cos(la) * sin(lo), sin(la)); float wide = i < 12 ? 0.13 + 0.14 * h(vec3(k, 7.0, 1.0)) : 0.07;
  float d = length(q - c) / wide; if (d > 2.6) continue;
  float a = side * 4.6 * exp(-d * 1.5) * smoothstep(2.6, 1.5, d); q = q * cos(a) + cross(c, q) * sin(a) + c * dot(c, q) * (1.0 - cos(a));
  storm += exp(-d * d * 0.9) * smoothstep(0.0, 0.16, d) * (i < 12 ? 0.17 : 0.3); }
  vec3 w = vec3(fbm(q * 2.6 + seed, 3), fbm(q * 2.6 + seed + 11.0, 3), fbm(q * 2.6 + seed + 23.0, 3)) - 0.5;
  vec3 s = (q + w * 0.55) * vec3(1.0, 1.0, 1.7);
  float big = fbm(s * 3.1 + seed, 3), mid = fbm(s * 8.0 + seed, 5), fine = fbm(q * 46.0 + w * 9.0, 4);
  float al = abs(lat); float wet = 0.13 * exp(-pow((lat - 0.1) / 0.14, 2.0)) - 0.13 * exp(-pow((al - 0.4) / 0.2, 2.0)) + 0.12 *
    exp(-pow((al - 0.96) / 0.26, 2.0)) - 0.05 * smoothstep(1.2, 1.5, al);
  float v = big * 0.52 + mid * 0.48 + wet + storm; float thick = smoothstep(0.53, 0.78, v + (fine - 0.5) * 0.3);
  float cells = smoothstep(0.55, 0.8, fbm(q * 78.0, 3)) * smoothstep(0.38, 0.52, big + wet) * 0.6;
  float thin = smoothstep(0.46, 0.8, fbm((q + w * 1.3) * vec3(5.0, 5.0, 15.0) + 40.0, 5) + wet * 0.7);
  o = vec4(max(thick, cells * (1.0 - thick)), thin, fine, 1.0); }`;

  // --- the Earth, its air, the sky behind and the window round it ---
  const EARTH_FS = `in vec2 uv; in vec2 at; out vec4 o; uniform sampler2D noise, ground, masks, clouds;
uniform vec3 eye, ahead, right, over, sun, moon, inside; uniform vec4 bolt, bolt2, glass, back; uniform float time, drift, lens, lamp, moonlight,
  north; uniform vec2 mid, turn; uniform float stars, pix;
const float PI = 3.14159265;
vec3 air(float m){ return mix(mix(vec3(0.5, 0.13, 0.03), vec3(0.62, 0.42, 0.3), smoothstep(-0.16, 0.04, m)), vec3(0.2, 0.46, 1.0), smoothstep(-0.02, 0.3, m)); }
vec2 place(vec3 n){ return vec2(atan(n.y, n.x) / (2.0 * PI) + 0.5, 0.5 - asin(clamp(n.z, -1.0, 1.0)) / PI); }
float curtain(vec3 p, float h, float l){ vec3 pole = vec3(0.048, -0.154, 0.987) * sign(p.z); vec3 n = normalize(p);
float c = dot(n, pole), gate = smoothstep(0.0, -0.2, dot(n, sun)); if (c < 0.845 || c > 0.985 || gate <= 0.0) return 0.0;
vec3 e = normalize(cross(pole, vec3(1.0, 0.0, 0.0))); float a = atan(dot(p, cross(pole, e)), dot(p, e)) / (2.0 * PI);
vec4 slow = textureLod(noise, vec2(a * 2.0, time * 0.0012), max(0.0, l - 4.0));
float w = slow.r - 0.5, w2 = textureLod(noise, vec2(a * 9.0 + time * 0.0009, 0.4), max(0.0, l - 2.0)).g - 0.5, r = acos(c) - 0.345 - w * 0.13 - w2 * 0.028;
float fold = exp(-abs(r) * mix(150.0, 60.0, h)) + 0.55 * exp(-abs(r - 0.035 - w2 * 0.05) * 120.0); if (fold < 0.02) return 0.0;
vec4 ray = textureLod(noise, vec2(a * 41.0 + w * 2.0, time * 0.009 + 0.2), max(0.0, l));
return fold * (0.3 + 0.7 * smoothstep(0.3, 0.72, ray.r * 0.6 + ray.g * 0.4)) * smoothstep(0.3, 0.58, slow.g) * gate; }
vec3 northern(vec3 d, float b, float cc){ vec3 s = vec3(0.0);
float even = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
for (int i = 0; i < 5; i++) { float h = (float(i) + even) / 5.0; float R = 1.014 + 0.03 * h; float q = b * b - cc + R * R - 1.0;
if (q < 0.0) continue; float away = -b - sqrt(q); vec3 p = eye + d * away; if (abs(p.z) < 0.72) continue;
s += curtain(p, h, log2(away * pix * 4.4e3 * (1.0 + 0.3 / max(sqrt(q), 0.05)))) * mix(vec3(0.08, 0.95, 0.42), vec3(0.5, 0.12, 0.42), h * h) *
      (1.0 - 0.62 * h) * 0.35; } return s; }
float h3(vec3 p){ p = fract(p * vec3(0.1031, 0.103, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
//: The stars too small to be sprites, and the Milky Way where it is: both go round with the sky.
vec3 space(vec3 e){ vec3 d = vec3(e.x * turn.x - e.y * turn.y, e.y * turn.x + e.x * turn.y, e.z); const vec3 pole = vec3(-0.868, -0.198, 0.456),
  heart = vec3(-0.055, -0.873, -0.484);
  float g = dot(d, pole), along = atan(dot(d, cross(pole, heart)), dot(d, heart)); float bulge = exp(-along * along * 0.9);
  vec2 q = vec2(along * 0.32, g * 0.62);
  float n = texture(noise, q).r * 0.5 + texture(noise, q * 3.1).g * 0.3 + texture(noise, q * 8.3).b * 0.2;
  float rift = smoothstep(0.4, 0.66, texture(noise, q * vec2(1.6, 2.4) + 0.31).r * 0.65 + n * 0.35) * exp(-g * g * 190.0);
  float band = exp(-g * g * mix(80.0, 30.0, bulge)) * (0.3 + 0.95 * bulge) * smoothstep(0.24, 0.78, n) * (1.0 - 0.85 * rift);
  vec3 p = d * 120.0, i = floor(p); float k = h3(i); vec3 c = normalize(i + 0.3 + 0.4 * vec3(h3(i + 7.0), h3(i + 13.0), h3(i + 29.0))) * 120.0;
  float one = k > 0.86 - 0.22 * band ? smoothstep(0.17, 0.03, length(p - c)) * pow(h3(i + 3.0), 3.0) : 0.0;
  return vec3(0.0005, 0.0007, 0.0015) + (mix(vec3(0.018, 0.023, 0.038), vec3(0.038, 0.035, 0.04), bulge * 0.8) * band + vec3(0.5, 0.54, 0.62) * one) * stars; }
vec3 sky(vec3 d, float b, float cc){
  float s = dot(d, sun); vec3 c = space(d) * (1.0 - 0.96 * smoothstep(0.75, 0.985, s)); float low = sqrt(max(0.0, cc + 1.0 - b * b)) - 1.0;
  if (b > 0.0) low = 1.0;
  vec3 n = normalize(eye - d * b); float m = dot(n, sun);
  float lit = smoothstep(-0.2, 0.1, m); float thick = exp(-low * 62.0), near = exp(-low * 210.0);
  vec3 blue = mix(vec3(0.05, 0.2, 0.85), vec3(0.42, 0.72, 1.0), near);
  vec3 dusk = mix(vec3(0.03, 0.12, 0.5), vec3(1.0, 0.36, 0.08), smoothstep(0.12, 0.85, exp(-low * 130.0)));
  c *= 1.0 - 0.9 * near; c += mix(dusk * 0.8, blue, smoothstep(-0.06, 0.16, m)) * thick * lit * (0.75 + 1.8 * pow(max(s, 0.0), 14.0));
  c += vec3(0.045, 0.1, 0.05) * exp(-pow((low - 0.0165) * 300.0, 2.0)) * 0.2 + vec3(0.01, 0.02, 0.05) * near * (0.5 + moonlight);
  float seen = smoothstep(0.0, 0.012, low); vec3 hot = mix(vec3(1.0, 0.42, 0.13), vec3(1.0, 0.95, 0.88), smoothstep(0.0, 0.05, low));
  float off = acos(clamp(s, -1.0, 1.0)); c += hot * seen * (smoothstep(0.0135, 0.0115, off) * 30.0 + exp(-off * 60.0) * 2.4) + seen *
    (hot * vec3(0.75, 0.86, 1.1) * exp(-off * 13.0) * 0.26 + vec3(0.03, 0.045, 0.08) * exp(-off * 3.4));
  return c; }
vec3 earth(vec3 d, float b, float disc){
  float away = -b - sqrt(disc); vec3 n = eye + d * away; vec2 g = place(n); float v = clamp(g.y, 0.002, 0.998);
  float flat_ = sqrt(max(1.0 - n.z * n.z, 0.0004)); float m = dot(n, sun), look = -dot(n, d);
  vec3 east = vec3(-n.y, n.x, 0.0) / flat_, up = cross(n, east);
  //: How fine a picture this pixel asks for, worked out and not measured: a difference between neighbours jumps at the date line.
  float foot = log2(away * pix / sqrt(max(look, 0.02)) / (2.0 * PI)), lm = max(0.0, foot + 11.0),
    lc = max(0.0, foot + log2(float(textureSize(clouds, 0).x))), ln = foot + log2(float(textureSize(noise, 0).x));
  float rough = textureLod(masks, vec2(g.x, v * 0.4), min(lm, 2.0)).r; float w = clamp(exp2(foot + 11.0) * 0.3, 0.05, 0.45);
  float land = smoothstep(0.5 - w, 0.5 + w, rough);
  vec4 speck = textureLod(noise, g * vec2(48.0, 24.0), max(0.0, ln + 5.6)), grain = textureLod(noise, g * vec2(170.0, 85.0), max(0.0, ln + 7.4));
  float close_ = smoothstep(0.1, 0.42, look); speck = mix(vec4(0.5), speck, close_); grain = mix(vec4(0.5), grain, close_);
  vec3 soil = pow(textureLod(ground, vec2(g.x, v), lm).rgb, vec3(2.2)) * (0.68 + 0.36 * grain.r + 0.28 * speck.g);
  float lat = asin(n.z) + (speck.g - 0.5) * 0.16; float snow = smoothstep(0.0, 0.09, lat - north) * land; soil = mix(soil, vec3(0.72, 0.76, 0.82), snow * 0.86);
  float ice = smoothstep(0.0, 0.05, lat - north - 0.34) + smoothstep(0.0, 0.05, -lat - 1.12 - (north - 1.09) * 0.25);
  float shelf = textureLod(masks, vec2(g.x, 0.801 + v * 0.198), min(lm, 3.0)).r;
  vec3 sea = mix(vec3(0.004, 0.016, 0.05), vec3(0.012, 0.075, 0.13), shelf * shelf) + vec3(0.0, 0.05, 0.05) * smoothstep(0.72, 1.0, shelf) +
    vec3(0.0, 0.004, 0.008) * speck.b;
  sea = mix(sea, vec3(0.5, 0.6, 0.68) * (0.7 + 0.5 * speck.r), clamp(ice, 0.0, 1.0) * (0.55 + 0.4 * grain.g)); vec3 c = mix(sea, soil, land);
  vec2 cu = vec2(g.x + drift + (grain.b - 0.5) * 0.0008 / flat_, 1.0 - v + (grain.a - 0.5) * 0.0011);
  vec2 to = vec2(dot(sun, east) / flat_ * 0.5, dot(sun, up)) / PI * 0.0085 / max(m, 0.22);
  vec4 cl = textureLod(clouds, cu, lc); vec4 cs = textureLod(clouds, cu + to, lc); float edge = (grain.r - 0.5) * 0.34 + (speck.r - 0.5) * 0.24;
  float close = smoothstep(0.08, 0.8, cl.r + edge * 0.8 * (1.0 - abs(cl.r * 2.0 - 1.0)));
  float cover = clamp(close * 0.94 + cl.g * 0.26, 0.0, 1.0); float shade = clamp(cs.r * 0.85 + cs.g * 0.12, 0.0, 1.0);
  float day = max(m, 0.0); vec3 light = mix(vec3(0.92, 0.5, 0.3), vec3(1.0, 0.965, 0.9), smoothstep(0.0, 0.3, m)) * smoothstep(-0.04, 0.16, m) *
    (day * 1.05 + 0.02);
  vec3 r = c * light * 1.7 * (1.0 - 0.72 * shade * smoothstep(0.02, 0.2, m)); float wet = (1.0 - land) * (1.0 - clamp(ice, 0.0, 1.0));
  vec3 wave = normalize(n + east * (speck.r - 0.5 + (grain.g - 0.5) * 0.8) * 0.13 + up * (speck.g - 0.5 + (grain.r - 0.5) * 0.8) * 0.13);
  float shine = max(dot(reflect(d, wave), sun), 0.0), fres = 0.03 + 0.97 * pow(1.0 - max(look, 0.0), 5.0);
  r += light * wet * (pow(shine, 260.0) * 3.2 + pow(shine, 40.0) * 0.9 + pow(shine, 9.0) * 0.12) * (0.5 + 2.2 * fres) * (1.0 - 0.6 * shade);
  float relief = clamp(1.04 + (cl.r - cs.r) * 1.3 - 0.16 * cl.r * cs.r + (cl.b - 0.5) * 0.85 + (grain.r - 0.5) * 0.22, 0.42, 1.4);
  vec3 top = light * relief * 0.86 + vec3(0.02, 0.035, 0.07) * smoothstep(-0.05, 0.2, m); r = mix(r, top, cover);
  float dark = smoothstep(0.03, -0.14, m); if (dark > 0.0) {
    float town = textureLod(masks, vec2(g.x, 0.401 + v * 0.398), min(lm, 3.0)).r;
    float lit = town * (0.3 + 0.7 * town) * (0.25 + 1.9 * grain.a * grain.a + 0.5 * speck.b) * land;
    vec3 lamps = mix(vec3(1.0, 0.5, 0.17), vec3(1.0, 0.86, 0.62), smoothstep(0.25, 0.95, town)) * lit * 1.7 + vec3(1.0, 0.45, 0.14) * town * 0.05;
    float moony = max(dot(n, moon), 0.0) * moonlight; r += dark * ((dot(c, vec3(0.3, 0.5, 0.2)) * vec3(0.24, 0.32, 0.5) + vec3(0.002, 0.004, 0.009)) *
      (0.04 + 0.2 * moony) * (1.0 - cover) + vec3(0.32, 0.42, 0.62) * cover * (0.012 + 0.05 * moony) * (0.6 + 0.5 * relief) + lamps * (1.0 - 0.86 * close));
    r += wet * dark * moonlight * vec3(0.3, 0.38, 0.5) * pow(max(dot(reflect(d, wave), moon), 0.0), 60.0) * 0.35 * (1.0 - cover);
    vec3 f = n - bolt.xyz, f2 = n - bolt2.xyz; r += vec3(0.62, 0.72, 1.0) * (0.15 + cover * relief) * (bolt.w * exp(-dot(f, f) * 2600.0) + bolt2.w *
      exp(-dot(f2, f2) * 1500.0)) * 2.4; }
  float path = 1.0 / (max(look, 0.0) + 0.09); float haze = 1.0 - exp(-0.062 * path); float lit = smoothstep(-0.2, 0.16, m);
  r *= mix(vec3(1.0), exp(-vec3(0.012, 0.03, 0.075) * path), 0.9);
  float s = max(dot(d, sun), 0.0); r += air(m) * haze * lit * (0.44 + 1.4 * pow(s, 10.0)) * (0.3 + 0.7 * smoothstep(-0.1, 0.4, m));
  r += vec3(0.01, 0.02, 0.05) * haze * (0.6 + moonlight) * dark; return r; }
//: The station's own side: a deep frame, its seal and ring of bolts, padded cloth beyond; lit by the Earth from below and one lamp.
vec3 cabin(vec2 q, float r){
  float e = r - glass.z, a = atan(q.y, q.x); vec2 way = q / r; float g = texture(noise, at * 0.004).r, f = texture(noise, at * 0.021).g,
    turned = texture(noise, vec2(r * 0.03, a * 0.02)).r;
  float bevel = smoothstep(11.0, 13.0, e), plate = smoothstep(45.0, 47.5, e), lip = smoothstep(107.0, 109.5, e), cloth = smoothstep(121.0, 123.5, e);
  vec3 c = mix(vec3(0.012), vec3(0.27, 0.28, 0.29) * (0.9 + 0.2 * turned), bevel); float slope = mix((e - 6.0) / 9.0, -0.85, bevel);
  c = mix(c, vec3(0.4, 0.41, 0.42) * (0.92 + 0.16 * turned), plate); slope = mix(slope, -0.06, plate);
  float k = floor(a / 0.19635) * 0.19635 + 0.098175; vec2 b = q - vec2(cos(k), sin(k)) * (glass.z + 77.0); float br = length(b);
  c *= 1.0 - 0.5 * smoothstep(19.0, 11.0, br); float bolt_ = smoothstep(13.2, 11.8, br); if (bolt_ > 0.0) { float dome = smoothstep(8.0, 12.5, br);
  way = mix(way, b / 12.5, bolt_ * dome); slope = mix(slope, dome * 0.9, bolt_); float ca = cos(k * 7.0), sa = sin(k * 7.0);
  vec2 h = abs(vec2(b.x * ca + b.y * sa, b.y * ca - b.x * sa));
  c = mix(c, vec3(0.46) * (1.0 - 0.84 * smoothstep(5.8, 4.6, max(h.x * 0.866 + h.y * 0.5, h.y))), bolt_); }
  c = mix(c, vec3(0.36, 0.37, 0.38), lip); slope = mix(slope, 0.9, lip);
  if (cloth > 0.0) { vec2 cell = vec2((e - 122.0) / 168.0, a * 3.183), t = abs(fract(cell) - 0.5) * 2.0;
  float seam = max(pow(t.x, 7.0), pow(t.y, 7.0)); way = mix(way, mix(way, vec2(0.0, -1.0), 0.4), cloth);
  slope = mix(slope, (fract(cell.x) - 0.5) * seam * 1.6, cloth);
  c = mix(c, vec3(0.42, 0.4, 0.37) * (0.86 + 0.22 * f) * (1.0 - 0.72 * smoothstep(0.72, 1.0, seam)) *
      (0.5 + 0.5 * smoothstep(0.0, 34.0, e - 122.0)), cloth); }
  vec3 n = normalize(vec3(way * slope, 1.0)), up = normalize(vec3(-q / glass.z * 1.1 + vec2(0.0, 0.35), 0.32)),
    warm = normalize(vec3(-0.5, -0.75, 0.55)); float near = exp(-max(e, 0.0) * 0.0052);
  return c * inside * (0.1 + 1.25 * max(dot(n, up), 0.0)) * near + c * vec3(1.0, 0.74, 0.5) * lamp * (0.25 + 0.75 * max(dot(n, warm), 0.0)) * (0.7 + 0.3 * g)
    + inside * 0.4 * pow(max(dot(n, normalize(up + vec3(0.0, 0.0, 1.0))), 0.0), 26.0) * near * bevel * (1.0 - cloth); }
void main(){
  vec2 q = at - glass.xy; float r = length(q); vec3 c;
  if (r > glass.z + 1.0) c = cabin(q, r); else {
    vec2 s = (at - mid) / lens; vec3 d = normalize(ahead + right * s.x - over * s.y); float b = dot(eye, d), cc = dot(eye, eye) - 1.0, disc = b * b - cc;
    if (disc > 0.0 && b < 0.0) { c = earth(d, b, disc); float rim = smoothstep(0.0, 0.0035, disc); if (rim < 1.0) c = mix(sky(d, b, cc), c, rim);
    } else c = sky(d, b, cc);
    c += northern(d, b, cc);
    float depth = length(at - back.xy) - back.z; float wall = smoothstep(-1.5, 1.5, depth); if (depth > -60.0) {
      float k = clamp(depth / max(1.0, glass.z - back.z), 0.0, 1.0); vec2 f = -normalize(q);
      c = mix(c * (1.0 - 0.5 * smoothstep(-60.0, 0.0, depth)), inside * vec3(0.17, 0.175, 0.18) *
      (0.25 + 0.9 * max(dot(f, vec2(0.0, 0.8)) * -1.0, 0.0)) * (0.35 + 0.65 * (1.0 - k)) + vec3(0.02, 0.015, 0.01) * lamp, wall); }
    float pane = (1.0 - wall) * smoothstep(0.35, 1.0, r / glass.z);
    float smear = texture(noise, vec2(at.x * 0.0011 + at.y * 0.0004, at.y * 0.0026)).b;
    c += (vec3(1.0, 0.72, 0.46) * lamp * 0.007 + inside * 0.006) * pane * (0.4 + smear);
    if (r > glass.z - 1.0) c = mix(c, cabin(q, r), smoothstep(-1.0, 1.0, r - glass.z)); }
  c = 1.0 - exp(-c * 1.55); c = pow(c, vec3(1.0 / 2.2)); c = mix(c, c * c * (3.0 - 2.0 * c), 0.35);
  o = vec4(c + (texture(noise, at * 0.0039).a - 0.5) * 0.011, 1.0); }`;

  // --- what floats in here: each on a card of its own, about its middle ---
  const CARD = 256;
  const round = (ctx, x, y, w, h, r, fill) => P.shape(ctx, fill, () => ctx.roundRect(x, y, w, h, r));
  const across = (ctx, x, w, colour, sides = [0.55, 1.15, 1, 0.5]) => {
    const g = ctx.createLinearGradient(x, 0, x + w, 0);
    sides.forEach((by, i) => g.addColorStop(i / (sides.length - 1), P.css(P.tone(colour, by))));
    return g;
  };
  const THINGS = {
    pen(ctx) {
      round(ctx, -8, -96, 16, 150, 6, across(ctx, -8, 16, [62, 88, 128]));
      round(ctx, -9, -34, 18, 7, 2, across(ctx, -9, 18, [206, 190, 150]));
      round(ctx, 5, -92, 5, 56, 2, across(ctx, 5, 5, [214, 200, 164]));
      P.shape(ctx, across(ctx, -8, 16, [196, 188, 172]), () => { ctx.moveTo(-8, 54); ctx.lineTo(8, 54); ctx.lineTo(1.6, 92); ctx.lineTo(-1.6, 92); });
    },
    book(ctx, roll) {
      round(ctx, -74, -96, 148, 192, 9, P.css([112, 58, 50]));
      round(ctx, -68, -90, 138, 180, 6, P.css([232, 224, 204]));
      round(ctx, -76, -98, 144, 192, 9, across(ctx, -76, 144, [164, 82, 66], [0.72, 0.96, 1.06, 1]));
      for (let i = 0; i < 90; i += 1) P.disc(ctx, roll.of(-72, 64), roll.of(-94, 90), roll.of(0.6, 1.8), P.css([92, 40, 34], 0.25));
      P.line(ctx, [[-56, -96], [-56, 92]], 2, P.css([92, 42, 36], 0.8));
      round(ctx, -30, -58, 74, 40, 4, P.css([236, 224, 196]));
      for (const y of [-44, -33]) P.line(ctx, [[-20, y], [y === -44 ? 34 : 18, y]], 2.4, P.css([120, 104, 88]));
      round(ctx, 44, -98, 9, 192, 1, P.css([58, 40, 44]));
    },
    //: Tea, as it is drunk up here: in a pouch, through a straw with a clip.
    tea(ctx) {
      P.line(ctx, [[8, -66], [14, -92], [30, -112]], 7, P.css([226, 232, 234]));
      round(ctx, 6, -90, 16, 11, 3, P.css([196, 84, 66]));
      const g = ctx.createLinearGradient(-58, 0, 58, 0);
      const foil = [[0, [150, 156, 164]], [0.18, [222, 226, 230]], [0.5, [186, 192, 200]], [0.78, [232, 236, 238]], [1, [138, 144, 152]]];
      for (const [at, c] of foil) g.addColorStop(at, P.css(c));
      P.shape(ctx, g, () => {
        ctx.moveTo(-50, -66);
        ctx.lineTo(50, -66);
        ctx.quadraticCurveTo(66, 10, 52, 90);
        ctx.lineTo(-52, 90);
        ctx.quadraticCurveTo(-66, 10, -50, -66);
      });
      for (const y of [-60, 82]) P.line(ctx, [[-49, y], [49, y]], 3, P.css([112, 118, 126], 0.6));
      round(ctx, -36, -30, 72, 74, 6, P.css([238, 230, 210]));
      P.shape(ctx, P.css([104, 134, 82]), () => { ctx.moveTo(0, -20); ctx.bezierCurveTo(24, -6, 18, 18, 0, 26); ctx.bezierCurveTo(-18, 18, -24, -6, 0, -20); });
      P.line(ctx, [[0, -14], [0, 34]], 2, P.css([226, 220, 196]));
    },
    //: A plant that does not know which way is up, in its ball of glass.
    plant(ctx, roll) {
      const glass = ctx.createRadialGradient(-20, -26, 20, 0, 0, 94);
      for (const [at, a] of [[0, 0.05], [0.8, 0.1], [1, 0.42]]) glass.addColorStop(at, P.css([196, 226, 238], a));
      P.disc(ctx, 0, 0, 94, glass);
      ctx.save();
      ctx.beginPath();
      ctx.arc(0, 0, 90, 0, TAU);
      ctx.clip();
      for (let i = 0; i < 260; i += 1) {
        const x = roll.of(-92, 92);
        const y = 44 + 20 * (x / 92) ** 2 + roll() ** 1.4 * 52;
        P.disc(ctx, x, y, roll.of(4, 9), P.css(P.tone(y > 66 ? [74, 62, 44] : [84, 116, 58], roll.of(0.6, 1.35))));
      }
      //: Three stems, each with its leaves in pairs, smaller to the tip.
      for (const [x, lean, tall] of [[-14, -0.62, 84], [6, 0.12, 112], [22, 0.75, 74]]) {
        const at = (k) => [x + Math.sin(lean * k * 1.6) * tall * k, 50 - tall * k * Math.cos(lean * k * 0.9)];
        P.line(ctx, L.list(9, (i) => at(i / 8)), 3.4, P.css([92, 112, 58]));
        for (let i = 2; i < 9; i += 1) {
          const [px, py] = at(i / 8);
          const long = 21 - i * 1.5;
          for (const side of i === 8 ? [0] : [-1, 1]) {
            ctx.save();
            ctx.translate(px, py);
            ctx.rotate(lean * i / 8 + side * (1.12 - i * 0.05) + roll.near(0.16));
            P.shape(ctx, P.css(P.tone([112, 158, 84], (side < 0 ? 1.18 : 0.84) * roll.of(0.92, 1.1))), () => {
              ctx.moveTo(0, 0);
              ctx.quadraticCurveTo(long * 0.42, -long * 0.55, 0, -long * 1.25);
              ctx.quadraticCurveTo(-long * 0.42, -long * 0.55, 0, 0);
            });
            P.line(ctx, [[0, 0], [0, -long]], 1.1, P.css([206, 226, 168], 0.5));
            ctx.restore();
          }
        }
      }
      ctx.restore();
      ctx.lineWidth = 2.5;
      ctx.strokeStyle = P.css([220, 238, 246], 0.6);
      ctx.beginPath();
      ctx.arc(0, 0, 93, 0, TAU);
      ctx.stroke();
      P.line(ctx, L.list(9, (i) => [Math.cos(3.6 + i * 0.1) * 80, Math.sin(3.6 + i * 0.1) * 80]), 7, P.css([255, 255, 255], 0.6));
      P.disc(ctx, 56, 56, 6, P.css([255, 255, 255], 0.35), 3, -0.8);
    },
    //: A drop of water, a ball like everything that is let be: the world upside down in it.
    drop(ctx) {
      const g = ctx.createRadialGradient(-16, -20, 4, 0, 0, 62);
      const water = [[0, [236, 248, 255], 0.75], [0.35, [120, 176, 214], 0.34], [0.8, [70, 120, 176], 0.4], [1, [220, 240, 252], 0.9]];
      for (const [at, c, a] of water) g.addColorStop(at, P.css(c, a));
      P.disc(ctx, 0, 0, 62, g);
      P.disc(ctx, 14, 24, 30, P.css([190, 224, 246], 0.35), 13, -0.4);
      P.disc(ctx, -22, -26, 9, P.css([255, 255, 255], 0.95), 6, -0.7);
    },
  };
  const NAMES = [...Object.keys(THINGS), "moon"];
  const COLUMNS = 3;
  const cellOf = (name) => {
    const i = NAMES.indexOf(name);
    const [w, h, pad] = [COLUMNS, Math.ceil(NAMES.length / COLUMNS), 0.004];
    return [i % w / w + pad, Math.floor(i / w) / h + pad, (i % w + 1) / w - pad, (Math.floor(i / w) + 1) / h - pad];
  };
  const CELL = Object.fromEntries(NAMES.map((name) => [name, cellOf(name)]));

  // --- the pictures it is read from ---
  const HOME = "/vendor/natural-earth";
  let maps = null;
  async function fetched() {
    maps ??= await Promise.all(["ground", "masks"].map(async (name) => {
      //: A bitmap, decoded away from the page: an `Image` was decoded again as the card took it, 300 ms at a quarter of the speed.
      const asked = await api(`${HOME}/${name}.webp`, { silent: true });
      return createImageBitmap(await asked.blob());
    }));
  }

  const TURN_S = 26 * 60; // once round, where a station takes an hour and a half
  const LEAN = rad(51.6); // how far north and south it comes
  const STRIPS = 4;
  const [EARTHSHINE, AT_NIGHT, BY_DAY] = [[0.72, 0.86, 1], [0.47, 0.44, 0.45], [0.36, 0.44, 0.52]]; // the light in here
  const RUSH = 48; // a chosen hour is kept by letting the days run on, so the Earth turns under it
  const CARD_TIME = Date.UTC(2026, 5, 10, 7, 30); // the cards in Settings are the same whenever they are made
  const YEAR = { spring: 79, summer: 172, autumn: 266, winter: 355 }; // the day of the year a chosen season stands at

  //: What a start keeps, and what the shader is told: filled again each time, never made again.
  function stateOf(roll, home) {
    const S = {
      at: roll() * TAU, start: home, drift: roll(), phase: roll() * 90, seed: Math.floor(roll() * 500), held: null,
      ground: [0, 0, 1], heading: [1, 0, 0], sun: [1, 0, 0], moon: [0, 1, 0], sway: [0, 0], age: 0, tint: [1, 1, 1],
      stars: L.list(430, (i) => {
        const [z, a] = [roll.of(-1, 1), roll() * TAU];
        const f = Math.sqrt(1 - z * z);
        const s = i < 16 ? roll.of(13, 22) : i < 110 ? roll.of(5, 8) : roll.of(2.6, 4.6);
        const c = roll.pick([[1, 0.93, 0.82], [0.86, 0.92, 1], [1, 1, 1], [1, 0.84, 0.7]]);
        return { d: [f * Math.cos(a), f * Math.sin(a), z], s, b: roll.of(0.35, 1.1), c };
      }),
      storms: [0, 1].map(() => ({ at: roll.of(2, 12), long: 0, beat: 0 })),
    };
    Object.assign(S, { pictures: {}, cards: {}, near: {} });
    const u = {
      eye: [0, 0, 2], ahead: [1, 0, 0], right: [0, 1, 0], over: [0, 0, 1], sun: S.sun, moon: S.moon, inside: [0, 0, 0], bolt: [0, 0, 0, 0], bolt2: [0, 0, 0, 0],
      glass: [800, 500, 860, 0], back: [800, 500, 820, 0], mid: [800, 500], drift: 0, lens: 1100, lamp: 0.1, moonlight: 0, north: 1, turn: [1, 0],
      stars: 1, pix: 0.001,
    };
    return { S, u };
  }

  const cross = (a, b, out) => {
    const [x, y, z] = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    out[0] = x; out[1] = y; out[2] = z;
    return out;
  };
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const unit = (a) => { const l = Math.hypot(a[0], a[1], a[2]); a[0] /= l; a[1] /= l; a[2] /= l; return a; };

  // --- the way it goes ---
  function wayOf(kit, S) {
    const { rec, run } = kit;
    const now = new Date();
    const from = run.small ? CARD_TIME : null;
    //: The minute outside. A season asked for is this year's; a part of the day asked for lets the days run.
    const part = rec.colours === "night" ? "night" : rec.hour;
    const kept = ["dawn", "day", "dusk", "night"].includes(part);
    function minute(t) {
      let ms = S.held?.ms ?? from ?? Date.now();
      if (YEAR[rec.year]) ms = Date.UTC(now.getUTCFullYear(), 0, YEAR[rec.year]) + (ms % DAY);
      return part === "auto" || (!kept && part !== "passing") ? ms : ms + t * RUSH * 1000;
    }
    //: Where it is over and which way it goes. At a chosen hour it keeps to the places where it is that
    //: hour now, and looks to where the sun is.
    function fly(t, sun) {
      const { ground: g, heading: f } = S;
      if (S.held?.lat !== undefined || kept) {
        const swing = t * 0.0045 + S.at;
        const lat = S.held?.lat ?? rad(8 + 34 * Math.sin(swing));
        //: At dawn and dusk where the sun is on the edge of the Earth, whatever the season; else by the clock.
        const edge = Math.acos(clamp((-0.02 - Math.sin(lat) * Math.sin(sun.lat)) / (Math.cos(lat) * Math.cos(sun.lat)), -1, 1));
        const past = { dawn: -edge, dusk: edge }[part] ?? rad((kit.world.hour - 12) * 15);
        const lon = S.held?.lon ?? sun.lon + past;
        toward(lat, lon, g);
        const [go, way] = [S.held?.way ?? (part === "dawn" ? 1 : -1), S.held ? 0 : 0.6 * Math.cos(swing)];
        f[0] = -Math.sin(lon) * go - Math.sin(lat) * Math.cos(lon) * way;
        f[1] = Math.cos(lon) * go - Math.sin(lat) * Math.sin(lon) * way;
        f[2] = Math.cos(lat) * way;
        unit(f);
        return;
      }
      const a = S.at + t / TURN_S * TAU;
      //: The Earth turns under the way it goes, so each time round is over other lands.
      const node = S.start - Math.atan2(Math.sin(S.at + 0.3) * Math.cos(LEAN), Math.cos(S.at + 0.3)) - t / TURN_S * rad(24);
      const [c, s, cn, sn, cl, sl] = [Math.cos(a), Math.sin(a), Math.cos(node), Math.sin(node), Math.cos(LEAN), Math.sin(LEAN)];
      g[0] = c * cn - s * cl * sn; g[1] = c * sn + s * cl * cn; g[2] = s * sl;
      f[0] = -s * cn - c * cl * sn; f[1] = -s * sn + c * cl * cn; f[2] = c * sl;
    }
    return { minute, fly };
  }

  // --- the head at the window ---
  function headOf(kit, S, u) {
    const { run } = kit;
    const p = [0, 0, 0];
    //: The head moves a little, and what is near moves most.
    function lean(t) {
      const still = run.quiet ? 0 : 1;
      S.sway[0] = still * (16 * Math.sin(t * 0.11 + S.phase) + 7 * Math.sin(t * 0.27));
      S.sway[1] = still * (11 * Math.sin(t * 0.083 + S.phase * 2) + 4 * Math.sin(t * 0.31));
    }
    //: The window and the lens for this view.
    function sit(w) {
      const wide = Math.max(w * 0.484, 532);
      u.glass[0] = w / 2 + S.sway[0]; u.glass[1] = 500 + S.sway[1]; u.glass[2] = wide;
      u.back[0] = w / 2 + S.sway[0] * 0.45; u.back[1] = 500 + S.sway[1] * 0.45; u.back[2] = wide - 26;
      u.mid[0] = w / 2;
      u.pix = 1000 / kit.back.canvas.height / u.lens;
    }
    function look(t, w) {
      const { ground: g, heading: f } = S;
      const tall = clamp((1000 - w) / 540);
      const far = S.held?.far ?? 0.44 + 0.2 * Math.sin(t * 0.011 + S.phase) + 0.42 * tall;
      const yaw = S.held?.yaw ?? 0.42 * Math.sin(t * 0.013 + S.phase * 3);
      const roll_ = S.held?.roll ?? 0.2 + 0.07 * Math.sin(t * 0.017);
      const dip = Math.acos(1 / (1 + far));
      const pitch = dip + (S.held?.down ?? 0.15 - 0.03 * tall);
      const side = cross(f, g, p);
      const { eye, ahead, right, over } = u;
      const [cy, sy, cp, sp, cr, sr] = [Math.cos(yaw), Math.sin(yaw), Math.cos(pitch), Math.sin(pitch), Math.cos(roll_), Math.sin(roll_)];
      for (let i = 0; i < 3; i += 1) {
        const fore = f[i] * cy + side[i] * sy;
        const beside = side[i] * cy - f[i] * sy;
        const up = fore * sp + g[i] * cp;
        eye[i] = g[i] * (1 + far);
        ahead[i] = fore * cp - g[i] * sp;
        right[i] = beside * cr + up * sr;
        over[i] = up * cr - beside * sr;
      }
    }
    //: Where a far thing is seen, into `spot`; false when the Earth, the frame or the back of the head hides it.
    const spot = [0, 0, 0];
    function seen(d) {
      const ahead = dot(d, u.ahead);
      if (ahead < 0.2) return false;
      spot[0] = u.mid[0] + dot(d, u.right) / ahead * u.lens;
      spot[1] = u.mid[1] - dot(d, u.over) / ahead * u.lens;
      if (Math.hypot(spot[0] - u.back[0], spot[1] - u.back[1]) > u.back[2] - 6) return false;
      const b = dot(d, u.eye);
      const low = Math.sqrt(Math.max(0, dot(u.eye, u.eye) - b * b)) - 1;
      spot[2] = b > 0 ? 1 : ease(0.012, 0.06, low);
      return spot[2] > 0.01;
    }
    return { lean, sit, look, seen, spot };
  }

  //: Lightning: a storm somewhere in the dark below flickers for a while, then another one.
  function stormsOf({ roll, run }, S, u) {
    function lightning(t) {
      S.storms.forEach((one, i) => {
        const out = i ? u.bolt2 : u.bolt;
        if (t > one.at + one.long) {
          one.at = t + roll.of(4, 22);
          one.long = roll.of(4, 11);
          one.beat = roll() * 50;
          const [a, d] = [roll() * TAU, roll.of(0.05, 0.42)];
          for (let k = 0; k < 3; k += 1) out[k] = S.ground[k] + u.ahead[k] * 0.35 + (u.right[k] * Math.cos(a) + S.heading[k] * Math.sin(a)) * d;
          unit(out);
        }
        const k = t - one.at;
        out[3] = k < 0 || run.quiet ? 0 : Math.max(0, Math.sin(k * 23 + one.beat) * Math.sin(k * 7.3 + one.beat) * Math.sin(k * 1.9 + one.beat)) ** 3 * 2.2;
      });
    }
    return lightning;
  }

  // --- without a graphics card's own words: the same Earth, small, a few times a second ---
  function flatOf(kit, u) {
    const SMALL = [400, 250];
    let plain = null;
    function flatEarth(ctx, _, box) {
      const [w, h] = [box[2], box[3]];
      plain ??= (() => {
        const made = P.cloth(...SMALL);
        const read = (image, wide, high) => {
          const c = P.cloth(wide, high, 1, { willReadFrequently: true });
          c.ctx.drawImage(image, 0, 0, wide, high);
          return c.ctx.getImageData(0, 0, wide, high).data;
        };
        return { ...made, data: made.ctx.createImageData(...SMALL), ground: read(maps[0], 1024, 512), masks: read(maps[1], 1024, 1280), at: -9 };
      })();
      if (Math.abs(kit.t - plain.at) > 0.24 || kit.run.quiet) {
        plain.at = kit.t;
        shadeFlat(w, h);
        plain.ctx.putImageData(plain.data, 0, 0);
      }
      ctx.imageSmoothingQuality = "high";
      ctx.drawImage(plain.canvas, 0, 0, w, h);
      const { glass } = u;
      P.shape(ctx, P.css([34, 35, 38]), () => { ctx.rect(0, 0, w, h); ctx.arc(glass[0], glass[1], glass[2], 0, TAU, true); });
      for (const [r, thick, c] of [[6, 14, [8, 8, 9]], [30, 34, [74, 78, 84]], [76, 56, [92, 95, 100]], [114, 12, [58, 60, 64]]]) {
        ctx.lineWidth = thick;
        ctx.strokeStyle = P.css(c);
        ctx.beginPath();
        ctx.arc(glass[0], glass[1], glass[2] + r, 0, TAU);
        ctx.stroke();
      }
      for (let i = 0; i < 32; i += 1) {
        const [a, r] = [(i + 0.5) * TAU / 32, glass[2] + 77];
        P.disc(ctx, glass[0] + Math.cos(a) * r, glass[1] + Math.sin(a) * r, 10, P.css([128, 132, 138]));
      }
    }
    function shadeFlat(w, h) {
      const { data } = plain.data;
      const { eye, ahead, right, over, sun, lens, mid } = u;
      const cc = dot(eye, eye) - 1;
      for (let y = 0, i = 0; y < SMALL[1]; y += 1) {
        for (let x = 0; x < SMALL[0]; x += 1, i += 4) {
          const [sx, sy] = [((x + 0.5) / SMALL[0] * w - mid[0]) / lens, ((y + 0.5) / SMALL[1] * h - mid[1]) / lens];
          let [dx, dy, dz] = [ahead[0] + right[0] * sx - over[0] * sy, ahead[1] + right[1] * sx - over[1] * sy, ahead[2] + right[2] * sx - over[2] * sy];
          const l = Math.hypot(dx, dy, dz);
          dx /= l; dy /= l; dz /= l;
          const b = eye[0] * dx + eye[1] * dy + eye[2] * dz;
          const disc = b * b - cc;
          let [r, g, bl] = [3, 4, 9];
          if (disc > 0 && b < 0) {
            const far = -b - Math.sqrt(disc);
            const [nx, ny, nz] = [eye[0] + dx * far, eye[1] + dy * far, eye[2] + dz * far];
            const col = Math.min(1023, Math.floor((Math.atan2(ny, nx) / TAU + 0.5) * 1024));
            const row = Math.min(511, Math.floor((0.5 - Math.asin(clamp(nz, -1, 1)) / Math.PI) * 512));
            const at = (row * 1024 + col) * 4;
            const land = plain.masks[at] / 255;
            const m = nx * sun[0] + ny * sun[1] + nz * sun[2];
            const day = ease(-0.06, 0.45, m);
            const town = plain.masks[((row + 512) * 1024 + col) * 4] * (1 - ease(-0.14, 0.02, m)) * land;
            const haze = 1 - Math.exp(-0.07 / (0.09 - (nx * dx + ny * dy + nz * dz)));
            r = (plain.ground[at] * 0.72 * land + 10 * (1 - land)) * day + town + 90 * haze * day;
            g = (plain.ground[at + 1] * 0.7 * land + 30 * (1 - land)) * day + town * 0.7 + 150 * haze * day;
            bl = (plain.ground[at + 2] * 0.6 * land + 58 * (1 - land)) * day + town * 0.35 + 235 * haze * day + 10;
          } else if (b < 0) {
            const low = Math.sqrt(cc + 1 - b * b) - 1;
            const m = ((eye[0] - dx * b) * sun[0] + (eye[1] - dy * b) * sun[1] + (eye[2] - dz * b) * sun[2]) / (1 + low);
            const lit = Math.exp(-low * 60) * ease(-0.2, 0.15, m);
            r += 90 * lit; g += 160 * lit; bl += 246 * lit;
          }
          data[i] = r; data[i + 1] = g; data[i + 2] = bl; data[i + 3] = 255;
        }
      }
    }
    return flatEarth;
  }

  // --- what is out there ---
  function outsideOf(kit, S, u, minute, fly, head) {
    const { cells } = kit;
    const { sit, look, seen, spot } = head;
    const [lightning, plain, p] = [stormsOf(kit, S, u), flatOf(kit, u), [0, 0, 0]];
    //: Everything out there for one picture of it, which is then drawn a strip a frame: nothing in it moves a point in that time.
    function outside() {
      const [t, w, ms] = [S.now, kit.size[0], minute(S.now)];
      const [sun, moon] = [sunAt(ms), moonAt(ms)];
      toward(sun.lat, sun.lon, S.sun);
      toward(moon.lat, moon.lon, S.moon);
      fly(t, sun);
      sit(w);
      look(t, w);
      lightning(t);
      S.age = moon.age;
      u.moonlight = 0.5 - 0.5 * Math.cos(moon.age * TAU);
      u.north = rad(62 + sun.lat / rad(23.44) * 14);
      u.drift = S.drift + t * 0.00006;
      const turned = P.orbitSums.starTurn(ms);
      u.turn[0] = Math.cos(turned);
      u.turn[1] = Math.sin(turned);
      //: How much light the Earth throws in: what is ahead and below, by day.
      S.day = ease(-0.12, 0.5, (dot(S.ground, S.sun) * 2 + dot(S.heading, S.sun)) / 2.4);
      u.lamp = 0.16 - 0.1 * S.day;
      u.stars = 1 - 0.8 * S.day;
      for (let i = 0; i < 3; i += 1) {
        u.inside[i] = EARTHSHINE[i] * (0.035 + 0.46 * S.day);
        S.tint[i] = AT_NIGHT[i] + S.day * BY_DAY[i];
      }
    }
    const strip = (box) => kit.back.draw("orbit", EARTH_FS, u, box, S.pictures, plain);
    //: What is far beyond it, over the picture when it is whole.
    function far() {
      const { back: stage, sheet } = kit;
      const [ct, st] = u.turn;
      const lit = 1 - 0.62 * S.day;
      for (const one of S.stars) {
        const [x, y, z] = one.d;
        p[0] = x * ct + y * st; p[1] = y * ct - x * st; p[2] = z;
        if (seen(p)) stage.sprite(sheet, one.s > 9 ? cells.star : cells.glow, spot[0], spot[1], one.s, one.s, 0, one.c, one.b * lit * spot[2], 1);
      }
      moonlit(stage, kit, S.age);
    }

    //: The clouds of this start, drawn once and kept (again when the card has lost them).
    function clouded(stage) {
      if (stage.kind !== "gl" || S.sky?.drawn) return;
      const wide = kit.layer.dataset.drawn === "software" ? 2048 : 4096;
      S.sky = stage.target("clouds", wide, wide / 2);
      const back = stage.at;
      stage.into(S.sky);
      S.sky.drawn = stage.draw("orbit-clouds", CLOUDS_FS, { seed: S.seed });
      stage.into(back);
      stage.round(S.sky);
    }
    //: The moon where it is, its bright side to the sun; three times its size, as an eye makes it.
    function moonlit(stage, k, age) {
      if (!seen(S.moon)) return;
      const [x, y, there] = spot;
      const along = dot(S.sun, S.moon);
      const [dx, dy] = [dot(S.sun, u.right) - along * dot(S.moon, u.right), -(dot(S.sun, u.over) - along * dot(S.moon, u.over))];
      S.cards.picture = k.pictures.cards;
      stage.sprite(k.sheet, cells.glow, x, y, 150, 150, 0, [0.7, 0.8, 1], 0.2 * u.moonlight * there, 1);
      stage.sprite(S.cards, CELL.moon, x, y, 46, 46, Math.atan2(dy, dx) + (age > 0.5 ? Math.PI : 0), [1, 1, 1], there, 0);
    }
    return { outside, strip, far, clouded };
  }

  // --- what floats in here with it ---
  function looseOf({ roll, run }, S) {
    //: What floats, how near (more than 1: nearer than the companion), where it keeps to as shares of the view, how big.
    const loose = [
      { name: "plant", x: 0.13, y: 0.24, s: 150, near: 0.75, turn: 0.05, own: 0.4 },
      { name: "book", x: 0.86, y: 0.7, s: 176, near: 0.85, turn: 0.06, own: 1.2 },
      { name: "drop", x: 0.3, y: 0.86, s: 34, near: 0.7, turn: 0.2, own: 2 },
      { name: "drop", x: 0.335, y: 0.9, s: 20, near: 0.72, turn: 0.2, own: 5 },
      { name: "tea", x: 0.7, y: 0.9, s: 200, near: 1.5, turn: 0.07, own: 2.6, front: true },
      { name: "pen", x: 0.06, y: 0.8, s: 230, near: 1.8, turn: 0.09, own: 4, front: true },
    ].map((one) => ({ ...one, p: roll() * 60 }));
    function afloat(stage, sheet, front, t, w) {
      const still = run.quiet ? 0 : 1;
      const small = clamp(w / 1100, 0.62, 1);
      for (const one of loose) {
        if (Boolean(one.front) !== front) continue;
        const x = one.x * w + S.sway[0] * one.near * 1.6 + still * 26 * one.near * Math.sin(t * 0.061 + one.p);
        const y = one.y * 1000 + S.sway[1] * one.near * 1.6 + still * 20 * one.near * Math.sin(t * 0.047 + one.p * 2);
        const turned = one.own + still * (t * one.turn * 0.5 + 0.3 * Math.sin(t * 0.05 + one.p));
        stage.sprite(sheet, CELL[one.name], x, y, one.s * small, one.s * small, turned, S.tint, 1);
      }
    }
    return afloat;
  }

  //: What floats, each in its own cell, and the moon as old as it is.
  function cardsInto(ctx, dice, age) {
    Object.values(THINGS).forEach((draw, i) => {
      ctx.save();
      ctx.translate((i % COLUMNS + 0.5) * CARD, (Math.floor(i / COLUMNS) + 0.5) * CARD);
      draw(ctx, dice);
      ctx.restore();
    });
    const i = NAMES.indexOf("moon");
    ctx.drawImage(P.moon(age, 90), i % COLUMNS * CARD + 20, Math.floor(i / COLUMNS) * CARD + 20, CARD - 40, CARD - 40);
  }

  screensaverPlaces.orbit = (kit) => {
    const { roll, run } = kit;
    //: By the clock's own zone, so that it comes over where you are first.
    const { S, u } = stateOf(roll, rad(-new Date().getTimezoneOffset() / 4));
    const { minute, fly } = wayOf(kit, S);
    const head = headOf(kit, S, u);
    const { outside, strip, far, clouded } = outsideOf(kit, S, u, minute, fly, head);
    const afloat = looseOf(kit, S);
    const float = { y: 0, size: 1, tilt: 0 };
    //: It does not walk: the air carries it, and every place there is something to do at is where it is.
    const here = (id, acts, weight, more) => ({ id, get x() { return kit.guest ? kit.guest.x : 0; }, secs: [30, 80], acts, when: () => weight, ...more });
    const anchor = (w) => (w < 900 ? w * 0.34 : w * 0.24);
    return {
      line: 1000, S, u, world: { sky: ["clear"] },
      camera: () => {},
      light: () => ({ amb: S.tint, key: [0, 0, 0], air: [0, 0, 0], rim: [0, 1, 0], rimC: [0, 0, 0], season: [0, 0, 0, 0] }),
      start: () => ({ x: anchor(kit.size[0]) }),
      ground: () => float,
      lightOn: () => S.tint,
      spots: [
        here("watch", ["look", "daydream"], 3, { pose: "sit" }), here("sketch", ["sketch", "journal"], 1.6, { pose: "sit" }),
        here("read", ["read", "puzzle"], 1.4, { pose: "sit" }),
        here("tea", ["tea", "daydream"], 1.4, { pose: "sit" }), here("doze", ["nap", "yawn"], 0.8), here("stretch", ["stretch", "wave", "look"], 1),
      ],
      paint(k) {
        [S.ground_, S.masks] = maps.map((image) => k.back.round(k.back.picture(image)));
        S.sky = null;
        const cards = (ctx, dice) => cardsInto(ctx, dice, moonAt(minute(k.t)).age);
        const size = [CARD * COLUMNS, CARD * Math.ceil(NAMES.length / COLUMNS), cards];
        return [["cards", ...size], ["cardsFront", ...size, { front: true }]];
      },
      frame(k, t) {
        const { back: stage, size: [w] } = k;
        head.lean(t);
        clouded(stage);
        [S.now, S.pictures.ground, S.pictures.masks, S.pictures.clouds] = [t, S.ground_, S.masks, S.sky];
        stage.turns("orbit", run.quiet ? 1 : STRIPS, outside, strip, far);
        S.cards.picture = k.pictures.cards;
        afloat(stage, S.cards, false, t, w);
        const g = k.guest;
        if (g) {
          const still = run.quiet ? 0 : 1;
          g.x = anchor(w) + S.sway[0] * 1.2 + still * 34 * Math.sin(t * 0.037 + S.phase);
          float.y = (w < 900 ? 860 : 830) + S.sway[1] * 1.2 + still * 18 * Math.sin(t * 0.21);
          float.tilt = 0.1 + still * 0.13 * Math.sin(t * 0.09 + S.phase);
          float.size = w < 900 ? 0.95 : 1.12;
        }
      },
      fore(k, t) {
        S.near.picture = k.pictures.cardsFront;
        afloat(k.front, S.near, true, t, k.size[0]);
      },
    };
  };
  screensaverPlaces.orbit.files = fetched;
})();
