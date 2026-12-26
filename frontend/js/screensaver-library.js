// screensaver-library.js: Old library. Two storeys of books with a gallery round them, a fire at the end of the room, chairs
// that have been sat in, a cat, and all the evening to read. (It was a hall without an end first, with pages adrift in it, and
// that was unsettling: so it is lit, it is lived in, and it ends at a window.) The room is a true one. Every dot is a line of
// sight followed until it meets something: a column, the rail, the front of a case and then the books in it, the jamb of a
// window and then the weather. How wide and high it is, how it is roofed, what window it ends at, who furnished it and where
// the cat is: another room every time.
(() => {
  const P = screensaverPaint;
  const L = screensaverPaint.life;
  const { css, tone, mix, ease } = P;
  const { SIZES, chandelier, furnished, looked, painters } = P.library;
  //: Metres; the eye is at about nought. FLOOR, under the gallery and on it, where the vault begins, and one bay.
  const [FLOOR, UNDER, DECK, SPRING, BAY] = [-1.5, 1.12, 1.27, 3.2, 3];
  const [END, WALK, LENS] = [BAY * 4, 0.95, 0.8];
  const f = (v) => v.toFixed(3);
  const HALL_FS = `in vec2 at; out vec4 o; uniform sampler2D noise, shelf, stone; uniform vec2 view, eye, look, room; uniform vec3 lampC, skyTop, skyLow, wood, rugC, rugD; uniform float time, go, windows, night, lamps, sunX, weather, gable, weaveN, roofN, ladder, ladders;
const float FL = ${f(FLOOR)}, UN = ${f(UNDER)}, DK = ${f(DECK)}, SP = ${f(SPRING)}, BAY = ${f(BAY)}, END = ${f(END)}, MT = -0.12;
float hash(float n){ return fract(sin(n * 91.7 + 3.1) * 4371.3); }
float line(float d, float w, float px){ return smoothstep(w + px, w - px, d); }
vec3 outside(vec2 q, float t){ vec3 c = mix(skyLow, skyTop, smoothstep(-0.2, 1.9, q.y)); float cl = texture(noise, q * vec2(0.07, 0.16) + vec2(t * 0.0016, 0.3)).r; float wet = min(weather, 1.0);
  c = mix(c, skyLow * 1.12, smoothstep(0.5, 0.78, cl) * 0.6); vec2 m = q - vec2(sunX, 1.35); c += (1.0 - wet * 0.8) * mix(vec3(0.5, 0.4, 0.2), vec3(0.5, 0.52, 0.5), night) * (smoothstep(0.17, 0.15, length(m)) + 0.35 * exp(-dot(m, m) * 5.0));
  c = mix(c, vec3(dot(c, vec3(0.33))) * 0.92, wet * 0.45); float white = step(1.5, weather) * mix(0.75, 0.4, night); float g = texture(noise, q * vec2(0.5, 1.3)).r;
  float h1 = 0.42 + 0.2 * texture(noise, vec2(q.x * 0.07 + 0.2, 0.7)).r, h2 = 0.16 + 0.34 * texture(noise, vec2(q.x * 0.13 + 0.6, 0.2)).r, h3 = -0.12 + 0.5 * texture(noise, vec2(q.x * 0.33 + 0.1, 0.45)).r;
  c = mix(c, mix(mix(skyTop, vec3(0.3, 0.44, 0.34), 0.5) * mix(1.0, 0.7, night), vec3(0.86, 0.9, 0.96), white), smoothstep(0.02, -0.02, q.y - h1)); c = mix(c, mix(mix(vec3(0.3, 0.44, 0.27), vec3(0.05, 0.09, 0.13), night), vec3(0.93, 0.95, 1.0), white) * (0.85 + 0.3 * g), smoothstep(0.02, -0.02, q.y - h2));
  c = mix(c, mix(mix(vec3(0.13, 0.25, 0.14), vec3(0.03, 0.055, 0.075), night), vec3(0.7, 0.76, 0.84), white * 0.7) * (0.7 + 0.6 * g), smoothstep(0.05, -0.05, q.y - h3 - 0.1 * g));
  if (weather > 1.5) for (int i = 0; i < 2; i++) { vec2 e = q * (5.0 + 4.0 * float(i)) + vec2(sin(t * 0.3 + float(i)) * 0.4, t * 0.5); vec2 id = floor(e); float r = hash(id.x * 7.0 + id.y * 3.0); c += 0.5 * smoothstep(0.12, 0.05, length(fract(e) - vec2(0.2 + 0.6 * r, 0.5))) * step(0.45, r); }
  else if (weather > 0.5) { vec2 e = vec2(q.x * 16.0 + q.y * 1.2, q.y * 1.5 + t * 2.6); float r = hash(floor(e.x) * 5.0 + floor(e.y + hash(floor(e.x))) * 11.0); c += 0.13 * step(0.6, r) * smoothstep(0.16, 0.02, abs(fract(e.x) - 0.5)); }
  return c; }
float arch(vec2 a, float foot){ return a.y > 0.0 ? length(a) : max(abs(a.x), -a.y - foot); }
bool glazed(float bay, float side, float up){ return hash(bay * 2.0 + side * 1.3 + up * 17.0 + windows * 40.0) < windows * mix(1.0, 0.6, up); }
//: A bookcase looked into: q is where the sight meets its front (along, up), r goes on from there (along, up, in). It is a case:
//: the boards stand forward of the books, and one is seen past the other from the side.
vec3 bookcase(vec2 q, vec3 r, float foot, float tall, float rows, float plinth, float px, float seed, out float lit){
  lit = 1.0; float v = q.y - foot; vec3 grain = wood * (0.84 + 0.32 * texture(noise, vec2(q.x * 0.35, q.y * 2.2)).r); float cw = BAY * 0.25;
  if (v < plinth) { vec2 d = vec2(abs(fract(q.x / cw) - 0.5) * cw, abs(v - plinth * 0.5)); float in1 = min(cw * 0.5 - 0.075 - d.x, plinth * 0.5 - 0.075 - d.y); lit = 1.0 - 0.45 * line(abs(in1), 0.012, px) + 0.25 * line(abs(in1 - 0.022), 0.008, px); lit *= mix(1.0, 0.88, step(0.0, in1)); vec2 kn = vec2(d.x - cw * 0.5 + 0.11, v - plinth * 0.62); return mix(grain, vec3(0.9, 0.66, 0.34), line(length(kn), 0.018, px)); }
  if (v > tall - 0.12) { float w = (v - tall + 0.12) / 0.12; lit = 0.7 + 0.55 * smoothstep(0.0, 1.0, abs(fract(w * 2.0) - 0.4)) + 0.2 * step(0.85, w); return grain; }
  float rh = (tall - 0.12 - plinth) / rows; float row = floor((v - plinth) / rh); vec2 c = vec2(fract(q.x / cw), fract((v - plinth) / rh)); vec2 e = (0.5 - abs(c - 0.5)) * vec2(cw, rh);
  float face = max(line(e.x, 0.024, px), line(e.y, 0.013, px)); float tb = 0.1 / max(r.z, 0.02); float ty = (r.y > 0.0 ? 1.0 - c.y : c.y) * rh / max(abs(r.y), 0.0001), tx = (r.x > 0.0 ? 1.0 - c.x : c.x) * cw / max(abs(r.x), 0.0001);
  vec3 back; float k; if (tb < min(tx, ty)) { vec2 g = c + r.xy * tb / vec2(cw, rh); float shelfN = floor(hash(seed + row * 3.0 + floor(q.x / cw) * 7.0) * 8.0); back = textureLod(shelf, vec2((floor(hash(seed + floor(q.x / cw) + row) * 8.0) + clamp(g.x, 0.02, 0.98)) * 0.125, (shelfN + 1.0 - clamp(g.y, 0.02, 0.98)) * 0.125), clamp(log2(px * 330.0), 0.0, 3.0)).rgb * 1.12; k = (0.42 + 0.58 * smoothstep(0.0, 0.42, 1.0 - g.y)) * (0.6 + 0.4 * smoothstep(0.0, 0.1, min(g.x, 1.0 - g.x))); }
  else { back = grain; k = tx < ty ? 0.42 : r.y > 0.0 ? 0.3 : 0.62; }
  lit = mix(k, 1.0, face); return mix(back, grain, face); }
//: What the weather lets in: an arch cut deep in the wall, its bars, and the country past them.
vec3 casement(vec2 a, vec3 r, float rad, float foot, float px, float side, out float own){
  vec2 b = a + r.xy * 0.3 / max(r.z, 0.05); float d = arch(b, foot); own = 0.0; if (d > rad) return mix(vec3(0.84, 0.76, 0.64), skyLow, 0.35) * (b.y < -foot ? 1.1 : 0.72);
  float bars = max(max(line(abs(b.x), 0.022, px), line(abs(abs(b.x) - rad * 0.5), 0.012, px)), max(line(abs(fract(b.y * 2.4) - 0.5) / 2.4, 0.012, px), line(rad - d, 0.035, px))); own = 1.0 - bars; return mix(outside(vec2(b.x * 0.8 + side * 2.0, b.y + 0.55), time), wood * 0.8, bars); }
vec3 gableEnd(vec2 a, float px){ float r, bars;
  if (gable < 0.5) { r = arch(a, 0.62); bars = max(max(line(abs(abs(a.x) - 0.38), 0.022, px), line(abs(a.y), 0.028, px)), line(abs(r - 0.72), 0.022, px) * step(0.0, a.y)); if (a.y > 0.72) bars = max(bars, line(abs(a.x), 0.018, px)); }
  else if (gable < 1.5) { a.y -= 0.2; r = length(a); float w = abs(fract(atan(a.y, a.x) * 1.273) - 0.5) * r * 0.785; bars = max(line(abs(r - 0.42), 0.026, px), line(w, 0.02, px) * step(0.42, r)); bars = max(bars, line(abs(r - 0.8), 0.014, px)); }
  else { vec2 b = vec2(abs(a.x) - 0.66, a.y - 0.25); r = arch(b, 1.1) + 0.6; if (b.y < 0.0) r = max(abs(b.x), -b.y - 1.1 + 0.53) + 0.6; bars = max(line(abs(b.x), 0.02, px), line(abs(fract(b.y * 2.0) - 0.5) * 0.5, 0.016, px)); }
  return vec3(r, bars, a.y); }
void main(){
  vec2 p = (at - view * 0.5) / view.y; vec3 rd = normalize(vec3(p.x + look.x, -p.y + look.y, ${LENS})); vec3 ro = vec3(eye, go); float s = rd.x < 0.0 ? -1.0 : 1.0; float ax = max(abs(rd.x), 0.0001);
  float W = room.x, E = room.x - ${f(WALK)}; float t = 1e5; int m = 0; vec3 n = vec3(0.0); float k;
  if (rd.y < 0.0) { t = (FL - ro.y) / rd.y; m = 1; n = vec3(0.0, 1.0, 0.0); }
  k = (W - s * ro.x) / ax; if (k < t) { t = k; m = 2; n = vec3(-s, 0.0, 0.0); }
  if (m == 2 && ro.y + rd.y * t > SP) { float q = W / room.y; vec2 r = vec2(rd.x, rd.y * q), e = vec2(ro.x, (ro.y - SP) * q); float a = dot(r, r), b = dot(e, r), c = dot(e, e) - W * W; t = (-b + sqrt(max(b * b - a * c, 0.0))) / a; m = 6; vec3 h = ro + rd * t; n = -normalize(vec3(h.x, (h.y - SP) * q * q, 0.0)); }
  k = (END - go) / max(rd.z, 0.01); if (k < t) { t = k; m = 7; n = vec3(0.0, 0.0, -1.0); }
  if (rd.y > 0.0) { k = (UN - ro.y) / rd.y; if (k < t && abs(ro.x + rd.x * k) > E) { t = k; m = 5; n = vec3(0.0, -1.0, 0.0); } }
  float cover = 0.0; float tr = (E - s * ro.x) / ax; if (tr < t) { float y = ro.y + rd.y * tr, z = go + rd.z * tr; float px = tr * 0.0011 / ax;
    if (y > UN && y < DK) { t = tr; m = 3; n = vec3(-s, 0.0, 0.0); }
    else if (y > DK && y < DK + 0.86) { float v = y - DK; float u = (fract(z * 6.5) - 0.5) / 6.5; float turn = 0.014 + 0.012 * pow(abs(sin(v * 9.5)), 3.0); cover = max(line(abs(u), turn, px), max(line(abs(v - 0.8), 0.045, px), line(abs(v - 0.06), 0.03, px))); } }
  if (rd.y < 0.0) { k = (MT + 0.07 - ro.y) / rd.y; float z = go + rd.z * k; if (k < t && z > END - 0.64 && abs(ro.x + rd.x * k) < 1.42) { t = k; m = 9; n = vec3(0.0, 1.0, 0.0); } }
  k = (END - 0.64 - go) / max(rd.z, 0.01); { vec2 h = ro.xy + rd.xy * k; if (k < t && abs(h.x) < 1.42 && h.y > MT && h.y < MT + 0.07) { t = k; m = 9; n = vec3(0.0, 0.0, -1.0); } }
  k = (END - 0.5 - go) / max(rd.z, 0.01); { vec2 h = ro.xy + rd.xy * k; if (k < t && abs(h.x) < 1.25 && h.y < MT) { t = k; m = 8; n = vec3(0.0, 0.0, -1.0); } }
  for (int i = 0; i < 5; i++) { vec2 oc = vec2(ro.x - s * E, go - float(i) * BAY); float a = dot(rd.xz, rd.xz), b = dot(oc, rd.xz); float y = ro.y - rd.y * b / a; float rad = y < UN ? 0.085 + 0.045 * smoothstep(FL + 0.3, FL + 0.24, y) + 0.05 * smoothstep(UN - 0.22, UN - 0.02, y) : 0.055 + 0.04 * smoothstep(SP - 0.3, SP, y); float d = b * b - a * (dot(oc, oc) - rad * rad); if (d < 0.0) continue; k = (-b - sqrt(d)) / a; if (k > 0.2 && k < t && y < SP + 0.1) { t = k; m = 10; vec3 h = ro + rd * k; n = vec3((h.x - s * E) / rad, 0.0, (h.z - float(i) * BAY) / rad); cover = k < tr ? 0.0 : cover; } }
  for (int i = 0; i < 2; i++) { float up = float(i), lo = mix(FL, DK, up), top = mix(UN - 0.16, SP - 0.24, up); k = (W - 0.1 - 0.2 * (top - ro.y) - s * ro.x) / max(ax - 0.2 * rd.y, 0.001); vec3 h = ro + rd * k; if (k > t || k < 0.0 || h.y < lo || h.y > top + 0.12) continue;
    float b = floor(h.z / BAY), r = hash(b * 3.0 + s * 1.7 + up * 9.0 + ladder); if (r > ladders || glazed(b, s, up)) continue; float u = h.z - b * BAY - 0.35 - 1.7 * fract(r * 37.0), px = k * 0.0011 / ax; if (u < -0.03 || u > 0.47) continue; float g = max(line(min(abs(u), abs(u - 0.44)), 0.024, px), line(abs(fract((h.y - lo) * 3.4) - 0.5) / 3.4, 0.015, px)); if (g > 0.5) { t = k; m = 11; n = vec3(-s, 0.0, 0.0); if (k < tr) cover = 0.0; } }
  if (cover > 0.5) { t = tr; m = 4; n = vec3(-s, 0.0, 0.0); }
  vec3 hit = ro + rd * t; float z = hit.z; float bay = floor(z / BAY); float u = fract(z / BAY); float px = t * 0.0011 / max(abs(dot(n, rd)), 0.12); vec3 base = wood; vec3 glow = vec3(0.0); float shade = 1.0; float own = 0.0; float gloss = 0.0;
  if (m == 1) {
    { vec2 w = vec2(hit.x, z) * 0.25; base = textureGrad(stone, vec2(fract(w.x), 0.02 + 0.96 * abs(fract(w.y * 0.5) * 2.0 - 1.0)), dFdx(w), dFdy(w)).rgb; } gloss = 1.0; float far = END - z; vec2 q = abs(vec2(hit.x, z - 7.2)) - vec2(1.5, 3.3); float d = max(q.x, q.y); float weave = 0.82 + 0.3 * texture(noise, vec2(hit.x, z) * 1.7).a;
    vec2 g = abs(fract(vec2(hit.x, z - 7.2) * 0.72 + 0.5) - 0.5); float gem = weaveN < 0.5 ? abs(g.x + g.y - 0.26) * 3.0 : weaveN < 1.5 ? abs(length(g) - 0.24) * 4.0 : abs(fract((z + abs(fract(hit.x * 2.0) - 0.5) * 0.4) * 1.5) - 0.5); gem = max(line(gem, 0.2, px * 2.0), line(length(g), 0.07, px) * step(weaveN, 1.5));
    vec3 rug = mix(rugC, rugD, max(max(line(abs(d + 0.16), 0.045, px), line(abs(d + 0.27), 0.012, px)), max(gem * 0.6 * line(d, -0.32, px), line(abs(fract((hit.x + z) * 5.0) - 0.5) * 0.2, 0.03, px) * line(abs(d + 0.075), 0.03, px) * 0.8))); float on = line(d, 0.0, px); shade = 1.0 - 0.35 * (1.0 - on) * smoothstep(0.1, 0.0, d); base = mix(base, rug * weave, on); gloss = 1.0 - on;
    float fr = step(0.0, abs(q.y)) * line(abs(q.y - 0.05), 0.045, px) * step(q.x, 0.0) * line(abs(fract(hit.x * 26.0) - 0.5), 0.3, px * 20.0); base = mix(base, rugD * 0.9, fr);
    if (far < 1.3 && abs(hit.x) < 1.6) { base = vec3(0.5, 0.46, 0.42) * (0.8 + 0.4 * texture(noise, vec2(hit.x, z) * 0.6).r) * (1.0 - 0.35 * line(abs(fract(hit.x * 1.25) - 0.5) * 0.8, 0.012, px)); gloss = 0.3; }
    shade *= 0.5 + 0.5 * smoothstep(0.0, 0.7, W - abs(hit.x)); for (int i = 0; i < 2; i++) { vec2 c = vec2(abs(hit.x) - E, z - (bay + float(i)) * BAY); shade *= 1.0 - 0.5 * exp(-dot(c, c) * 22.0); }
  } else if (m == 2) {
    float up = step(DK, hit.y); vec3 r = vec3(rd.z * -s, rd.y, ax); vec2 q = vec2(-s * z, hit.y); vec2 a = vec2((u - 0.5) * BAY * -s, hit.y - mix(0.1, 2.22, up)); float rad = mix(0.86, 0.78, up);
    if (glazed(bay, s, up)) { float d = arch(a, mix(0.75, 0.6, up)); float moul = d - rad; base = wood * (0.9 + 0.25 * texture(noise, vec2(z * 0.4, hit.y * 2.0)).r); shade = 1.0 + 0.3 * line(abs(moul - 0.05), 0.02, px) - 0.35 * line(abs(moul - 0.09), 0.012, px); vec2 pn = abs(vec2(a.x, hit.y - mix(-1.18, 1.44, up))) - vec2(1.15, 0.11); shade -= 0.35 * line(abs(max(pn.x, pn.y)), 0.01, px); if (d < rad) { base = casement(a, r, rad, mix(0.75, 0.6, up), px, s, own); }
      float w = abs(a.x) - 0.72 - 0.05 * cos(hit.y * 1.6); if (up < 0.5 && w > 0.0 && w < 0.34 && hit.y < 0.98 && hit.y > -1.42) { float fold = sin(w * 74.0 + hit.y * 0.8); base = mix(rugC, wood, 0.12) * (0.95 + 0.3 * fold); own = 0.0; shade = 1.0 - 0.3 * smoothstep(0.7, 0.98, hit.y); base = mix(base, rugD, line(abs(hit.y + 0.45), 0.035, px)); } if (up < 0.5) base = mix(base, vec3(0.8, 0.6, 0.3), line(abs(hit.y - 1.0), 0.016, px) * step(abs(a.x), 1.18)); }
    else base = up > 0.5 ? bookcase(q, r, DK, SP - DK, 6.0, 0.0, px, bay * 5.0 + s + 30.0, shade) : bookcase(q, r, FL, UN - FL, 6.0, 0.48, px, bay * 5.0 + s, shade);
    if (own == 0.0 && !glazed(bay, s, up)) { float rail = abs(hit.y - mix(UN - 0.16, SP - 0.24, up)); base = mix(base, vec3(0.86, 0.64, 0.32), line(rail, 0.016, px)); shade = mix(shade, 0.9, line(rail, 0.016, px)) * (1.0 - 0.35 * line(abs(rail - 0.03), 0.014, px)); }
    float post = min(u, 1.0 - u) * BAY; if (post < 0.13) { base = wood * 1.05; own = 0.0; shade = 0.75 + 0.35 * smoothstep(0.0, 0.03, abs(fract(post * 14.0) - 0.5)); } shade *= up > 0.5 ? 1.0 : 0.55 + 0.45 * smoothstep(0.0, 0.5, UN - hit.y); shade *= 0.7 + 0.3 * smoothstep(0.0, 0.35, hit.y - mix(FL, DK, up));
  } else if (m == 3) { float v = (hit.y - UN) / (DK - UN); base = wood * 1.15 * (0.85 + 0.3 * texture(noise, vec2(z * 0.4, v * 0.3)).r); shade = 0.75 + 0.4 * smoothstep(0.2, 0.9, v) - 0.4 * line(abs(v - 0.3), 0.05, px * 6.0); float dent = line(abs(fract(z * 9.0) - 0.5) , 0.28, px * 9.0) * step(v, 0.22); shade += 0.35 * dent; base = mix(base, vec3(0.86, 0.64, 0.32), line(abs(v - 0.62), 0.045, px * 6.0) * 0.8); }
  else if (m == 4) { float v = hit.y - DK; base = wood * 1.3; shade = 0.8 + 0.4 * smoothstep(0.76, 0.84, v); }
  else if (m == 5) { vec2 c = vec2(abs(hit.x) - E, u * BAY); vec2 e = min(c, vec2(${f(WALK)}, BAY) - c); e.y = min(e.y, abs(fract(c.y / 0.75 + 0.5) - 0.5) * 0.75); float d = min(e.x, e.y); base = wood * 0.95; shade = 0.75 - 0.25 * line(d, 0.09, px) + 0.35 * line(abs(d - 0.09), 0.012, px); }
  else if (m == 6) {
    float q = W / room.y; float a = atan(hit.x, (hit.y - SP) * q) / 3.1416 + 0.5; vec2 g = vec2(a * 9.0, z / BAY * 4.0); vec2 e = (0.5 - abs(fract(g) - 0.5)) * vec2(W * 0.36, BAY * 0.25); float d = min(e.x, e.y); float rib = line(min(u, 1.0 - u) * BAY, 0.11, px);
    float frame = line(d, 0.055, px); float bev = line(abs(d - 0.075), 0.02, px); vec3 field = roofN < 0.5 ? mix(vec3(0.9, 0.83, 0.7), wood, 0.12) : roofN < 1.5 ? vec3(0.1, 0.17, 0.32) : wood * 0.72; vec3 beam = roofN < 0.5 ? vec3(0.95, 0.88, 0.76) : wood * 1.1; vec2 c = (fract(g) - 0.5) * vec2(W * 0.36, BAY * 0.25); float an = atan(c.y, c.x), ln = length(c); float star = line(ln, 0.035 + 0.05 * pow(abs(cos(an * 2.0)), 6.0), px);
    base = mix(field, vec3(0.92, 0.7, 0.36), star * (roofN < 1.5 ? 0.9 : 0.4)); base = mix(base, beam, max(frame, rib)); base = mix(base, vec3(0.9, 0.7, 0.4), bev * 0.55 * (1.0 - rib)); shade = mix(0.72 + 0.28 * smoothstep(0.06, 0.2, d), 1.0, max(frame, rib)) * (1.0 - 0.3 * smoothstep(0.09, 0.12, min(u, 1.0 - u) * BAY) * smoothstep(0.24, 0.12, min(u, 1.0 - u) * BAY));
  } else if (m == 7) {
    vec3 r = vec3(rd.x, rd.y, rd.z); vec2 a = vec2(hit.x, hit.y - 1.95);
    if (abs(hit.x) > 1.62 && hit.y < SP) { float up = step(DK, hit.y); base = up > 0.5 ? bookcase(vec2(hit.x + 1.12, hit.y), r, DK, SP - DK, 6.0, 0.0, px, 71.0 + s, shade) : bookcase(vec2(hit.x + 1.12, hit.y), r, FL, UN - FL, 6.0, 0.48, px, 83.0 + s, shade); if (abs(hit.x) < 1.72) { base = wood * 1.1; shade = 1.0; } }
    else { base = mix(wood, vec3(0.86, 0.74, 0.58), 0.5) * (0.95 + 0.1 * texture(noise, hit.xy * 0.4).r); vec2 pn = abs(hit.xy - vec2(0.0, 0.42)); float fr = max(pn.x - 0.62, pn.y - 0.4); vec3 g = gableEnd(a + rd.xy * 0.3 / rd.z, px); float d0 = gableEnd(a, px).x;
      shade = 1.0 - 0.25 * smoothstep(0.14, 0.0, fr) * step(0.0, fr); if (fr < 0.0) { base = vec3(0.88, 0.66, 0.34); shade = 0.8 + 0.4 * smoothstep(0.0, 0.03, abs(fr + 0.04)); } if (fr < -0.075) { vec2 q = hit.xy - vec2(0.0, 0.42); float g2 = texture(noise, q * 0.8 + 0.3).r; base = mix(vec3(0.86, 0.72, 0.5), vec3(0.42, 0.52, 0.56), smoothstep(-0.05, 0.3, q.y)); base = mix(base, vec3(0.24, 0.3, 0.24), smoothstep(0.02, -0.02, q.y - 0.02 - 0.16 * g2)); base = mix(base, vec3(0.5, 0.42, 0.24), smoothstep(0.02, -0.02, q.y + 0.2 - 0.1 * texture(noise, q * 0.5).g)); base = mix(base, vec3(0.94, 0.86, 0.62), line(length(q - vec2(0.18, 0.17)), 0.045, px)); shade = 0.95; }
      if (d0 < 1.27) { base = wood * 1.15; shade = 0.8 + 0.4 * smoothstep(0.0, 0.05, abs(d0 - 1.2)); } if (d0 < 1.12) { if (g.x > 1.12) { base = mix(vec3(0.84, 0.76, 0.64), skyLow, 0.35); shade = 0.8; } else { own = 1.0 - g.y; base = mix(outside(vec2(a.x, a.y + 0.55), time), wood * 0.8, g.y); } } }
  } else if (m == 8) {
    vec2 h = vec2(hit.x, hit.y - FL); vec2 st = vec2(h.x * 2.2 + 0.5 * mod(floor(h.y * 4.6), 2.0), h.y * 4.6); vec2 j = (0.5 - abs(fract(st) - 0.5)) / vec2(2.2, 4.6); float jd = min(j.x, j.y); base = vec3(0.62, 0.56, 0.49) * (0.8 + 0.28 * hash(floor(st.x) * 3.0 + floor(st.y) * 7.0)) * (0.86 + 0.3 * texture(noise, h * 0.7).r); shade = 1.0 - 0.45 * line(jd, 0.008, px) + 0.14 * line(abs(jd - 0.02), 0.008, px);
    float mo = max(abs(h.x) - 0.66, h.y - 0.94 + h.x * h.x * 0.42); if (mo < 0.09) { base = vec3(0.72, 0.65, 0.56); shade = 1.0 - 0.4 * line(abs(mo - 0.085), 0.01, px) - 0.3 * line(abs(fract(atan(h.x, h.y - 0.1) * 4.0) - 0.5) * 0.25, 0.012, px); }
    if (mo < 0.0) { vec2 b = h + rd.xy * 0.42 / rd.z, e = h + rd.xy * 0.2 / rd.z; vec2 bk = vec2(b.x * 5.0 + 0.5 * mod(floor(b.y * 11.0), 2.0), b.y * 11.0); base = vec3(0.3, 0.13, 0.08) * (1.0 - 0.5 * line(min(abs(fract(bk.x) - 0.5) * 0.2, abs(fract(bk.y) - 0.5) * 0.09), 0.006, px)); own = 1.0; float near = exp(-dot(e - vec2(0.0, 0.2), e - vec2(0.0, 0.2)) * 7.0); base *= 0.25 + 1.6 * near;
      float fl = texture(noise, vec2(e.x * 0.5, e.y * 0.3 - time * 0.17)).r * 0.65 + texture(noise, vec2(e.x * 1.1 + 0.4, e.y * 0.6 - time * 0.29)).g * 0.35; float up = 0.12 + fl * 1.12 * (1.0 - pow(abs(e.x) / 0.52, 2.0)) - e.y; glow = vec3(1.0, 0.46, 0.13) * smoothstep(0.0, 0.2, up) + vec3(0.5, 0.42, 0.2) * smoothstep(0.2, 0.5, up) + vec3(0.2, 0.07, 0.02);
      for (int i = 0; i < 3; i++) { vec2 c = e - vec2(float(i - 1) * 0.2, i == 1 ? 0.2 : 0.1); c.y += c.x * (float(i) - 1.0) * 0.25; float lg = max(abs(c.x) - 0.3, abs(c.y) - 0.055); float on = line(lg, 0.0, 0.012); vec3 ember = vec3(0.12, 0.06, 0.04) + vec3(1.0, 0.3, 0.06) * smoothstep(0.55, 0.8, texture(noise, c * vec2(1.2, 2.6) + float(i) * 0.3 + time * 0.006).r) + vec3(0.7, 0.25, 0.05) * smoothstep(0.02, 0.055, c.y); glow = mix(glow, ember, on * 0.85); base *= 1.0 - on; } }
  } else if (m == 9) { base = wood * 1.35; shade = n.y > 0.5 ? 1.0 : 0.85; }
  else if (m == 10) { base = wood * 1.12 * (0.85 + 0.3 * texture(noise, vec2(n.x * 0.2, hit.y * 0.3)).r); float ring = min(min(abs(hit.y - FL - 0.27), abs(hit.y - UN + 0.24)), abs(hit.y - SP + 0.32)); shade = 0.85 + 0.35 * line(ring, 0.02, px); base = mix(base, vec3(0.88, 0.66, 0.34), line(ring, 0.016, px) * 0.8); }
  else if (m == 11) { base = wood * 1.7; shade = 0.9; }
  vec3 lt = mix(vec3(0.98, 0.95, 0.9), vec3(0.32, 0.29, 0.32), night) * (n.y < -0.5 ? 0.8 : 1.0);
  for (int i = 0; i < 3; i++) { vec3 d = vec3(0.0, 2.05, 4.5 + float(i) * BAY) - hit; float r2 = dot(d, d); lt += lampC * lamps * (0.3 + max(dot(n, d) / sqrt(r2), 0.0)) * 2.5 / (1.3 + r2); }
  { vec3 d = vec3(s * (W - 0.5), 0.86, (bay + 0.5) * BAY) - hit; float r2 = dot(d, d); if (hit.y < DK) lt += lampC * lamps * (0.4 + 0.6 * max(dot(n, d) / sqrt(r2), 0.0)) * 0.42 / (0.22 + r2); }
  vec3 fd = vec3(0.0, -0.95, END - 0.75) - hit; float fr2 = dot(fd, fd); float flick = 0.92 + 0.08 * sin(time * 3.1) * sin(time * 1.7); lt += vec3(1.0, 0.5, 0.19) * flick * (0.2 + max(dot(n, fd) / sqrt(fr2), 0.0)) * 2.9 / (1.3 + fr2);
  if (m == 1 && weather < 0.5) { float sd = sunX < 0.0 ? -1.0 : 1.0; float reach = W - sd * hit.x; vec2 w = vec2((fract((z + reach * 0.3) / BAY) - 0.5) * BAY, FL + reach * 0.62 - 0.1); float d = arch(w, 0.75); if (glazed(floor((z + reach * 0.3) / BAY), sd, 0.0)) { float in1 = smoothstep(0.86, 0.76, d) * (1.0 - 0.7 * max(smoothstep(0.07, 0.02, abs(w.x)), max(smoothstep(0.06, 0.02, abs(abs(w.x) - 0.43)), smoothstep(0.06, 0.02, abs(fract(w.y * 2.4) - 0.5) / 2.4)))); lt += in1 * mix(vec3(1.0, 0.86, 0.6) * 1.1, vec3(0.3, 0.42, 0.7) * 0.75, night); } }
  vec3 c = mix(base * lt * shade, base * (m == 8 ? 1.0 : mix(1.0, 0.85, night)), own) + glow;
  if (gloss > 0.0) { vec3 rf = reflect(rd, n); float fres = 0.25 + 0.75 * pow(1.0 - max(dot(-rd, n), 0.0), 3.0); float gr = 0.75 + 0.5 * texture(noise, vec2(hit.x * 1.4, z * 0.2)).r; vec3 w = normalize(vec3(0.0, 1.95, END) - hit); vec3 sp = vec3(1.0, 0.5, 0.18) * flick * pow(max(dot(normalize(fd), rf), 0.0), 42.0) + skyLow * mix(0.55, 0.3, night) * pow(max(dot(w, rf), 0.0), 60.0); for (int i = 0; i < 3; i++) sp += lampC * lamps * 0.5 * pow(max(dot(normalize(vec3(0.0, 2.05, 4.5 + float(i) * BAY) - hit), rf), 0.0), 110.0); c += sp * fres * gr * gloss * 0.62; }
  c = mix(c, lampC * mix(0.52, 0.2, night), 0.1 * smoothstep(3.0, 12.0, t) * (1.0 - own)); vec2 e = p / vec2(view.x / view.y, 1.0); c = c / (1.0 + 0.18 * c) * 1.12; o = vec4(c * (1.0 - 0.26 * dot(e, e)), 1.0); }`;

  const WOODS = [
    { wood: [0.46, 0.28, 0.17], books: [[132, 52, 44], [58, 82, 74], [150, 112, 60], [62, 66, 100], [112, 74, 52]], lamp: [1, 0.66, 0.34] },
    { wood: [0.3, 0.22, 0.2], books: [[86, 96, 120], [146, 130, 98], [96, 56, 72], [62, 92, 96], [176, 150, 104]], lamp: [1, 0.72, 0.42] },
    { wood: [0.5, 0.38, 0.24], books: [[72, 98, 70], [168, 128, 68], [142, 74, 50], [204, 182, 140], [70, 78, 92]], lamp: [1, 0.76, 0.46] },
  ];
  //: Two bays of shelves side by side: books upright, a few leaning, some on their sides, a gap, a jar.
  const shelves = (own) => (ctx, roll, w, h) => {
    const timber = own.wood.map((v) => v * 255);
    ctx.fillStyle = css(tone(timber, 0.24));
    ctx.fillRect(0, 0, w, h);
    const rows = 8;
    const high = h / rows;
    for (let r = 0; r < rows; r += 1) {
      const foot = (r + 1) * high - 7;
      for (let x = 4; x < w - 8;) {
        const what = roll();
        if (what < 0.03) { x += roll.of(16, 46); continue; }
        if (what < 0.06) { const wide = roll.of(40, 60); for (let i = 0; i < 3; i += 1) { ctx.fillStyle = css(tone(roll.pick(own.books), roll.of(0.7, 1.2))); ctx.fillRect(x + roll.of(0, 5), foot - (i + 1) * 10, wide - 6, 9); } x += wide + 3; continue; }
        const [thick, tall, colour] = [roll.of(7, 17), high * roll.of(0.58, 0.84), tone(roll.pick(own.books), roll.of(0.62, 1.24))];
        ctx.save();
        ctx.translate(x, foot);
        if (what > 0.965) { ctx.rotate(0.16); x += 9; }
        const g = ctx.createLinearGradient(0, 0, thick, 0);
        g.addColorStop(0, css(tone(colour, 0.7))); g.addColorStop(0.35, css(tone(colour, 1.24))); g.addColorStop(1, css(tone(colour, 0.6)));
        ctx.fillStyle = g;
        ctx.fillRect(0, -tall, thick - 0.8, tall);
        ctx.fillStyle = css([226, 190, 120], 0.75);
        if (roll() < 0.6) { ctx.fillRect(1.4, -tall * 0.82, thick - 3.6, 1.6); ctx.fillRect(1.4, -tall * 0.2, thick - 3.6, 1.6); }
        if (roll() < 0.3) ctx.fillRect(2, -tall * 0.66, thick - 4.8, tall * 0.16);
        ctx.restore();
        x += thick;
      }
      ctx.fillStyle = css(tone(timber, 1.02));
      ctx.fillRect(0, foot, w, 7);
      ctx.fillStyle = "rgba(0,0,0,0.42)";
      ctx.fillRect(0, r * high, w, high * 0.13);
    }
  };
  //: Boards for the floor, waxed.
  const floor = (own) => (ctx, roll, w, h) => P.boards(ctx, 0, 0, w, h, { colour: own.wood.map((v) => v * 215), roll, wide: w / 8 });

  const RUGS = [[[0.55, 0.2, 0.17], [0.86, 0.68, 0.42]], [[0.2, 0.34, 0.38], [0.84, 0.74, 0.54]], [[0.42, 0.27, 0.38], [0.86, 0.72, 0.6]], [[0.3, 0.38, 0.25], [0.88, 0.78, 0.52]], [[0.74, 0.62, 0.46], [0.46, 0.24, 0.2]]];
  function pictures(own, look, things) {
    const draws = painters(look);
    return [
      ["shelf", 1024, 512, shelves(own), { share: 1 }], ["stone", 256, 256, floor(own), { share: 1 }],
      ...[...new Set(things.map(([name]) => name))].map((name) => [name, SIZES[name][0], SIZES[name][1], draws[name], { share: 1.4 }]),
      ["lamp", 260, 164, chandelier, { share: 1.4 }],
    ];
  }
  //: Without a graphics card's shader: the same room, its books in strips along the walls as far as the window and the fire.
  function flat(ctx, k, { S, own, values, seen }) {
    const [w, h] = k.size;
    const byte = (c, by = 1) => css(c.map((v) => v * by * 255));
    const [wide, back] = [values.room[0], END - S.go];
    const [a, b] = [seen(k, -wide, SPRING, back), seen(k, wide, FLOOR, back)];
    const quad = (points, colour) => { ctx.fillStyle = colour; ctx.beginPath(); for (const one of points) ctx.lineTo(...one); ctx.fill(); };
    quad([[0, 0], [w, 0], [b[0], a[1]], [a[0], a[1]]], byte([0.8, 0.7, 0.56], 0.7));
    quad([[0, h], [w, h], [b[0], b[1]], [a[0], b[1]]], byte(own.wood, 1.1));
    quad([[w * 0.2, h], [w * 0.8, h], [mix(a[0], b[0], 0.72), b[1]], [mix(a[0], b[0], 0.28), b[1]]], byte(values.rugC));
    const shelf = k.pictures.shelf;
    for (const side of [-1, 1]) for (let i = 0; i < 48; i += 1) {
      const [near, far] = [seen(k, side * wide, SPRING, END * 0.022 + (back - END * 0.022) * (i / 48) ** 2), seen(k, side * wide, SPRING, END * 0.022 + (back - END * 0.022) * ((i + 1) / 48) ** 2)];
      const x = Math.min(near[0], far[0]);
      const u = (((i / 48) ** 2) * 1.5) % 0.98;
      ctx.drawImage(shelf.source, u * shelf.width, 0, shelf.width * 0.015, shelf.height, x, far[1], Math.abs(near[0] - far[0]) + 1, far[2] * (SPRING - FLOOR));
    }
    ctx.drawImage(shelf.source, a[0], seen(k, 0, SPRING, back)[1], b[0] - a[0], b[2] * (SPRING - FLOOR));
    const [x, y, s] = seen(k, 0, 1.95, back);
    ctx.fillStyle = byte(own.wood, 1.2);
    ctx.fillRect(x - s * 1.4, a[1], s * 2.8, b[1] - a[1]);
    //: The gallery: its deck in the way of the shelves behind, near to far.
    for (const side of [-1, 1]) { const edge = side * (wide - WALK); const at = [[edge, UNDER, 0.6], [edge, UNDER, back], [edge, DECK, back], [edge, DECK, 0.6]].map((one) => seen(k, ...one)); quad(at, byte(own.wood, 1.5)); quad([seen(k, edge, UNDER, 0.6), at[1], seen(k, side * wide, UNDER, back), seen(k, side * wide, UNDER, 0.6)], byte(own.wood, 0.6)); }
    P.shape(ctx, byte(values.skyLow), () => { ctx.arc(x, y, s * 1.1, Math.PI, 0); ctx.rect(x - s * 1.1, y, s * 2.2, s * 0.1); });
    P.shape(ctx, byte([1, 0.55, 0.2]), () => ctx.rect(x - s * 0.5, b[1] - s * 0.7, s, s * 0.7));
  }
  function outsideNow(roll, dark, dusk) {
    const weather = roll.pick([0, 0, 0, 1, 2]);
    return {
      weather, sunX: roll.near(0.6), night: dark ? (dusk ? 0.6 : 1) : 0,
      skyTop: dusk ? [0.44, 0.42, 0.66] : dark ? [0.07, 0.11, 0.27] : [0.44, 0.67, 0.9], skyLow: dusk ? [1, 0.68, 0.46] : dark ? [0.2, 0.27, 0.47] : [0.9, 0.93, 0.92],
    };
  }

  screensaverPlaces.library = (kit) => {
    const { roll, cells } = kit;
    const own = roll.pick(WOODS);
    const dark = P.darkly(kit, true);
    const look = looked(roll);
    const [rugC, rugD] = roll.pick(RUGS);
    const room = [roll.of(3.1, 3.7), roll.of(1, 1.8)];
    const S = {
      go: 0.6, eye: [0, 0], look: [0, 0], p: roll() * 400, things: furnished(roll, room[0], WALK),
      motes: L.list(kit.run.behind ? 20 : 46, () => ({ x: roll.near(2.3), y: roll.of(-1.1, 2.1), z: roll.of(3.4, 11), p: roll() * 9 })),
    };
    const values = {
      view: kit.size, eye: S.eye, look: S.look, room, lampC: own.lamp, wood: own.wood, rugC, rugD, go: 0, windows: roll.pick([0.34, 0.5, 0.67]) + roll() * 0.01, lamps: dark ? 1.25 : 0.6,
      gable: Math.floor(roll() * 3), weaveN: Math.floor(roll() * 3), roofN: Math.floor(roll() * 3), ladder: roll.of(0, 40), ladders: roll.of(0.3, 0.62), ...outsideNow(roll, dark, ["dusk", "dawn"].includes(kit.rec.hour)),
    };
    const shade = dark ? [0.76, 0.62, 0.52] : [0.96, 0.92, 0.86];
    //: Where a point of the room is on the screen, and how big a metre is there.
    function seen(k, x, y, z) {
      const s = LENS / Math.max(0.4, z) * k.size[1];
      return [k.size[0] / 2 + (x - S.eye[0]) * s - S.look[0] * k.size[1], k.size[1] / 2 - (y - S.eye[1]) * s + S.look[1] * k.size[1], s];
    }
    const whole = [0, 0, 1, 1];
    function lamps(stage, k) {
      for (let i = 2; i >= 0; i -= 1) {
        const [x, y, s] = seen(k, 0, 2.05, 4.5 + i * BAY - S.go);
        stage.sprite(k.sheet, cells.glow, x, y, s * 2.4, s * 1.7, 0, own.lamp, 0.3 * values.lamps, 1);
        stage.sprite({ picture: k.pictures.lamp, name: "lamp" }, whole, x, y - s * 0.24, s * 1.3, s * 0.82, 0, [1, 1, 1], 1);
      }
    }
    //: Two candles over the fire.
    function candles(stage, k, t) {
      for (const side of [-1, 1]) for (const [dx, tall] of [[1.16, 0.2], [1, 0.13]]) {
        const [x, y, s] = seen(k, side * dx, -0.05 + tall, END - 0.5 - S.go);
        stage.sprite(k.sheet, cells.disc, x, y + s * tall / 2, s * 0.035, s * tall, 0, [0.95, 0.88, 0.76], 1);
        stage.sprite(k.sheet, cells.glow, x, y - s * 0.03, s * 0.5, s * 0.5, 0, own.lamp, 0.4 + 0.06 * Math.sin(t * 5 + side + dx * 9), 1);
        stage.sprite(k.sheet, cells.glow, x, y - s * 0.035, s * 0.05, s * 0.11, 0, [1, 0.92, 0.7], 1, 1);
      }
    }
    //: The tall clock tells the real time, and its weight swings.
    function told(stage, k, x, y, m, t) {
      const now = new Date();
      const mins = now.getHours() * 60 + now.getMinutes();
      for (const [turn, long, wide] of [[mins / 720, 0.075, 0.018], [mins / 60, 0.115, 0.012]]) {
        const a = turn * P.TAU;
        stage.sprite(k.sheet, cells.disc, x + Math.sin(a) * long * m * 0.5, y - Math.cos(a) * long * m * 0.5, wide * m, long * m, a, [0.2, 0.13, 0.1], 1);
      }
      stage.sprite(k.sheet, cells.disc, x + Math.sin(t * Math.PI) * 0.055 * m, y + 1.12 * m, 0.11 * m, 0.11 * m, 0, [0.86, 0.66, 0.34], 1);
    }
    //: The cup is still warm.
    function steam(stage, k, x, y, m, t) {
      for (let i = 0; i < 4; i += 1) { const u = (t * 0.16 + i / 4) % 1; stage.sprite(k.sheet, cells.glow, x + Math.sin(u * 5 + i * 2 + t * 0.3) * m * 0.035, y - u * m * 0.42, m * (0.07 + u * 0.13), m * (0.12 + u * 0.1), 0, [0.9, 0.88, 0.86], 0.2 * Math.sin(u * Math.PI)); }
    }
    function furnish(stage, k, t) {
      for (const [name, x, z, up, way] of S.things) {
        const [sx, sy, s] = seen(k, x, FLOOR + up, z - S.go);
        const [wide, high, tall] = SIZES[name];
        const size = tall * s * (name === "cat" ? 1 + 0.025 * Math.sin(t * 1.3) : 1);
        stage.sprite(k.sheet, cells.glow, sx, sy, size * wide / high * 1.25, s * 0.3, 0, [0.05, 0.02, 0.02], 0.55);
        const rock = name === "rocker" ? Math.sin(t * 1.25) * 0.035 : 0; // about where it stands
        stage.sprite({ picture: k.pictures[name], name }, whole, sx + Math.sin(rock) * size * 0.47, sy - size * 0.47, way * size * wide / high, size, rock, shade, 1);
        if (name === "table") stage.sprite(k.sheet, cells.glow, sx - s * 0.1, sy - size * 0.72, s * 1.3, s * 1.2, 0, own.lamp, 0.5 * values.lamps, 1);
        if (name === "standing") stage.sprite(k.sheet, cells.glow, sx, sy - size * 0.82, s * 2.2, s * 2, 0, own.lamp, 0.5 * values.lamps, 1);
        if (name === "desk") steam(stage, k, sx + way * s * 0.28, sy - size * 0.68, s, t);
        if (name === "desk") stage.sprite(k.sheet, cells.glow, sx + way * s * 0.6, sy - size * 0.7, s * 1.5, s * 1.2, 0, [0.9, 1, 0.66], 0.42 * values.lamps, 1);
        if (name === "clock") told(stage, k, sx, sy - size * 0.83, s, t);
      }
    }
    return {
      world: false, line: 620, S,
      //: Somebody taking the room in: across to one wall and back to the other, a few steps nearer the fire, and now and then
      //: up on their toes. Slower than breathing, always round again to where it began, and half as far behind a page.
      camera(k) {
        const t = k.t + S.p;
        const far = kit.run.behind ? 0.5 : 1;
        const rise = ease(0.2, 1, Math.sin(t * 0.029 + 1)) * far;
        S.go = values.go = 1.7 + 0.9 * Math.sin(t * 0.043);
        S.eye[0] = Math.sin(t * 0.061) * 0.85 * far;
        S.eye[1] = 0.1 + Math.sin(t * 0.06) * 0.05 + rise * 0.62; // never as high as the gallery floor: it is only made to be seen from under
        S.look[0] = Math.sin(t * 0.061 + 0.5) * 0.3 * far;
        S.look[1] = -rise * 0.1;
      },
      light: () => ({ amb: [1, 1, 1], key: [0, 0, 0], air: own.wood, rim: [0, 1, 0], rimC: [0, 0, 0], season: [0, 0, 0, 0] }),
      paint: () => pictures(own, look, S.things),
      frame(k, t) {
        const { back: stage, pictures: pic } = k;
        values.view = k.size;
        stage.draw("hall", HALL_FS, values, undefined, { shelf: pic.shelf, stone: pic.stone }, (ctx) => flat(ctx, k, { S, own, values, seen }));
        const [fx, fy, fs] = seen(k, 0, -1.05, END - 0.6 - S.go);
        stage.sprite(k.sheet, cells.glow, fx, fy, fs * 4.4, fs * 3, 0, [1, 0.55, 0.24], (dark ? 0.42 : 0.24) * (0.92 + 0.08 * Math.sin(t * 2.3)), 1);
        candles(stage, k, t);
        lamps(stage, k);
        furnish(stage, k, t);
        for (const one of S.motes) {
          const deep = one.z - S.go;
          const [x, y, s] = seen(k, one.x + Math.sin(t * 0.08 + one.p) * 0.3, one.y + Math.sin(t * 0.11 + one.p * 3) * 0.24, deep);
          stage.sprite(k.sheet, cells.glow, x, y, s * 0.035, s * 0.035, 0, own.lamp, 0.42 * ease(0.8, 2, deep) * (0.6 + 0.4 * Math.sin(t * 0.4 + one.p)), 1);
        }
      },
    };
  };
})();
